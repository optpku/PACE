"""Planner role: fixed instructions, current task assembly and execution."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pace.agents.director.context import task_context
from pace.agents.prompt_composer import (
    build_specialist_assembly,
    compact_planner,
    delivery_instruction,
    specialist_instructions,
)
from pace.runtime.prompts import render_prompt_template, scope_aware_dispatch, standard_research


def build_instructions(
    *, workdir: Path, resources: Path, mode: str | None = None
) -> str:
    return specialist_instructions(
        workdir=workdir,
        role="PLANNER",
        resources=resources,
        role_ref="planner/role.md",
    )


def build_prompt(
    *,
    workdir: Path,
    decision: Any,
    target_contract_id: str,
    output_ref: str,
    manifest_ref: str,
):
    extra_inputs, extra_task, revision_ref = (), "", ""
    from pace.contracts.research.memory import read_json

    frozen = task_context(workdir, output_ref)
    base = read_json(workdir, frozen["route_context"]["ref"])["route"].get("ref", "") if frozen else ""
    # Frozen older work orders encoded the kind of REPLAN in their prose.
    scoped = scope_aware_dispatch(workdir)
    purpose = decision.next_step_kind
    local_revision = purpose == "REVISE_ROUTE" or (
        purpose in ("", "REPLAN") and decision.prompt_brief.startswith("REVISE_ROUTE")
    )
    if local_revision and base:
        extra_inputs = (base,)
        revision_ref = str(Path(output_ref).parent / "revision.json")
        extra_task = render_prompt_template(
            "planner/revision.md",
            workdir=workdir,
            base_ref=base,
            patch_ref=revision_ref,
        )
    delivery = build_delivery_instructions(workdir, output_ref, frozen, revision=bool(revision_ref))
    if scoped:
        delivery += f"\nAssigned DAG operation: {decision.next_step_kind}."
    return build_specialist_assembly(
        frozen=frozen,
        workdir=workdir,
        decision=decision,
        target_contract_id=target_contract_id,
        output_ref=output_ref,
        manifest_ref=manifest_ref,
        role_ref="planner/role.md",
        extra_inputs=extra_inputs,
        extra_task=extra_task,
        delivery_task=delivery,
        revision_ref=revision_ref,
    )



def build_delivery_instructions(
    workdir: Path, output_ref: str, frozen: dict, *, revision: bool = False
) -> str:
    common = "" if compact_planner(workdir, "planner") else delivery_instruction(workdir, frozen)
    if not frozen:
        return common
    if revision:
        common += (
            "\nIf the dependencies and obligation scopes stay unchanged, set "
            "relations_unchanged=true in revision.json. The Host then writes "
            "the empty relation update, and you can skip the following file instruction.\n"
        )
    if standard_research(workdir):
        from pace.contracts.research.memory import (
            ROOT_ROUTE_GUIDANCE,
            ROUTE_CLAIM_FIELDS, ROUTE_OBLIGATION_SCHEMA, ROUTE_RELATIONS_SCHEMA, ROUTE_SOURCE_FIELDS,
        )

        optional = [key for key in ROUTE_OBLIGATION_SCHEMA["properties"]
                    if key not in ROUTE_OBLIGATION_SCHEMA["required"]]
        common += (
            "\n\nroute_relations.json accepts " + ", ".join(ROUTE_RELATIONS_SCHEMA["properties"]) + ". "
            "For a new or redefined obligation write " + ", ".join(ROUTE_CLAIM_FIELDS) + ". "
            "The Host can fill " + ", ".join(ROUTE_SOURCE_FIELDS) + ". "
            "The optional node fields are " + ", ".join(optional) + ". " + ROOT_ROUTE_GUIDANCE
        )
        return render_prompt_template(
            "planner/relations.md", workdir=workdir, common=common, folder=Path(output_ref).parent
        )
    route = {
        "schema_version": "route_relations/v1",
        "change_ref": output_ref,
        "obligations": [],
    }
    return render_prompt_template(
        "planner/delivery.md",
        workdir=workdir,
        common=common,
        folder=Path(output_ref).parent,
        envelope=json.dumps(route),
    )
