"""Run one assigned specialist and commit its file-backed handoff."""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable, Mapping
from dataclasses import asdict, dataclass
from functools import partial
from pathlib import Path
from typing import Any

from pace.agents.director.rounds import _unique_strings
from pace.artifacts.workspace import (
    _write_json_atomic,
    _write_text_atomic,
    public_artifact_path,
    write_public_json,
    work_ref,
)
from pace.contracts.research.memory import binding as memory_binding
from pace.contracts.research.memory import check_binding, read_json, enabled, repair_route_references
from pace.contracts.research.director_protocol import SPECIALIST_ROLES, DirectorDecision
from pace.contracts.research.progress import author_progress
from pace.runtime.json_values import load_model_json, unwrap_json_response
from pace.runtime.prompts import render_prompt_template, research_graph_mode
from pace.runtime.semantic import (
    ArtifactCallHandle,
    begin_artifact_call,
    commit_artifact_call_failure,
    commit_artifact_call_success,
)

SPECIALIST_STAGE = "DIRECTOR_LED_SPECIALIST"


@dataclass(frozen=True, slots=True)
class SpecialistAdapterResult:
    """Terminal runtime handoff for one specialist call."""

    agent_id: str
    status: str
    call_id: str = ""
    deliverable_ref: str = ""
    failure_class: str = ""
    reason_code: str = ""
    diagnostics_ref: str = ""
    response_ref: str = ""


def build_default_specialist_handlers(
    *,
    llm: Any,
    workdir: Path,
    survey_llm: Any,
) -> dict[str, Callable[..., dict[str, Any]]]:
    from pace.agents.rci.assignment import build_rci_handler

    director_plans = research_graph_mode(workdir) == "methods"
    handlers: dict[str, Callable[..., dict[str, Any]]] = {
        agent: partial(run_specialist, agent_id=agent, workdir=workdir,
                       llm=survey_llm if agent == "survey" else llm)
        for agent in SPECIALIST_ROLES if agent != "planner" or not director_plans
    }
    handlers["rci"] = build_rci_handler(llm=llm, workdir=workdir)
    return handlers


def run_specialist(
    *,
    llm: Any,
    workdir: Path,
    prompt: str,
    agent_id: str,
    input_refs: Iterable[str] = (),
    round_index: int = 1,
    decision: DirectorDecision | None = None,
    context: Mapping[str, Any] | None = None,
    output_ref: str = "",
    prompt_ref: str = "",
    on_accept: Callable[[dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    """Only the explicitly assigned file can fulfill this dispatch."""
    agent_id = str(agent_id or "").strip()
    try:
        if agent_id == "planner" and research_graph_mode(workdir) == "methods":
            raise ValueError("The Director plans this turn directly")
        if agent_id not in SPECIALIST_ROLES:
            raise ValueError(f"Unknown ordinary specialist: {agent_id}")
    except ValueError as exc:
        return asdict(SpecialistAdapterResult(
            agent_id=agent_id,
            status="INTERFACE_FAILED",
            failure_class="HOST_INTERFACE",
            reason_code="specialist_id_invalid",
            diagnostics_ref="",
        )) | {"message": str(exc)}

    root = Path(workdir)
    reading_refs = _unique_strings(input_refs)
    round_index = int(round_index or 1)
    context = context or {}
    metadata = {
        "agent_id": agent_id,
        "round_index": round_index,
        "task_id": str(context.get("task_id") or f"round-{round_index:04d}"),
        "prompt_ref": prompt_ref,
        "target_contract_id": str(context.get("target_contract_id") or ""),
        "input_refs": list(reading_refs),
    }
    if decision is not None:
        metadata["decision"] = decision.to_json()
    if agent_id == "survey":
        metadata["external_retrieval_enabled"] = bool(getattr(llm, "web_search", False))
        prompt += render_prompt_template(
            "survey/retrieval.md", workdir=root,
            status="enabled" if metadata["external_retrieval_enabled"] else "disabled",
        )

    def fail(
        reason: str, message: str, *, call: ArtifactCallHandle | None = None, failure_class: str = "INTERFACE",
    ) -> dict[str, Any]:
        ref = f"{work_ref(root)}/round{max(1, round_index)}/specialist_failure.json"
        host_failure = failure_class == "INTERFACE"
        result = asdict(SpecialistAdapterResult(
            agent_id=agent_id, status="INTERFACE_FAILED",
            call_id=call.call_id if call else "",
            failure_class="HOST_INTERFACE" if host_failure else failure_class,
            reason_code=reason, diagnostics_ref=ref,
        ))
        write_public_json(root, ref, {
            "schema_version": "director_led_specialist_failure/v1",
            "agent_id": agent_id, "status": "INTERFACE_FAILED" if host_failure else "FAILED",
            "failure_class": result["failure_class"], "reason_code": reason, "message": message,
            "call_id": result["call_id"], "authority": "SEARCH_CONTEXT_ONLY",
        }, "specialist failure path")
        if call:
            commit_artifact_call_failure(
                call, workdir=root, failure_class=failure_class, retry_class=call.retry_class or "NONE",
                diagnostics_ref=ref, metadata=dict(metadata),
            )
        return result

    requested_ref = str(output_ref or context.get("output_ref") or "").strip()
    if not requested_ref:
        return fail("specialist_output_ref_missing", "Host assignment did not provide an explicit output_ref")
    try:
        destination = public_artifact_path(root, requested_ref, "specialist output ref")
    except (OSError, ValueError) as exc:
        return fail("specialist_output_path_invalid", str(exc))
    metadata["output_ref"] = requested_ref
    from pace.agents.director.context import task_context, validate_research_delivery

    frozen = task_context(root, requested_ref)
    metadata["archive_refs"] = frozen.get("archive_refs", [])
    from pace.runtime.prompts import standard_research

    single_candidate = agent_id == "prover" and standard_research(root)
    sidecars = {
        "planner": ("route_relations.json", "revision.json", "memory_note.md"),
        "survey": ("source_manifest.json", "memory_note.md"),
        "framer": ("memory_note.md",),
    }
    metadata["output_refs"] = [
        requested_ref,
        *(str(Path(requested_ref).with_name(name)) for name in sidecars.get(agent_id, ())),
    ]
    metadata["output_dirs"] = [] if single_candidate else [str((destination.parent / "findings").relative_to(root))]
    if agent_id == "survey":
        metadata["output_dirs"].append(str((destination.parent / "sources").relative_to(root)))
    author_delivery = destination.with_name("author_delivery.json")
    if destination.exists() and not author_delivery.is_file():
        return fail("specialist_output_already_exists", f"required output path already exists: {requested_ref}")

    call_name = f"director_led_{agent_id}_{max(1, round_index):02d}"
    memory_enabled = enabled(root)
    base_ref = read_json(root, frozen["route_context"]["ref"])["route"].get("ref", "") if frozen and agent_id == "planner" else ""
    patch = destination.with_name("revision.json")
    saved_revision = None
    rendered_revision = None

    def checkpoint_author(handle: ArtifactCallHandle) -> None:
        nonlocal saved_revision, rendered_revision
        if not validate_specialist_output(destination, allow_json=agent_id == "framer"):
            delivered = {"manuscript": memory_binding(root, requested_ref)}
        elif base_ref and patch.is_file() and not destination.exists():
            from pace.runtime.text_revisions import render_revision

            patch_ref = patch.relative_to(root).as_posix()
            try:
                version = memory_binding(root, patch_ref)
                rendered_revision = render_revision(root, patch_ref, base_ref=base_ref)
            except (OSError, ValueError, KeyError, TypeError):
                return  # The ordinary Planner validation reports the invalid patch.
            saved_revision = version
            delivered = {"revision": version}
        else:
            return
        _write_json_atomic(author_delivery, {"handle": asdict(handle), **delivered})

    try:
        if author_delivery.is_file():
            saved = json.loads(author_delivery.read_text())
            saved_revision = saved.get("revision")
            delivery = saved_revision or saved["manuscript"]
            expected = patch.relative_to(root).as_posix() if saved_revision else requested_ref
            if delivery["ref"] != expected:
                raise ValueError("saved author delivery belongs to another task")
            check_binding(root, delivery)
            handle = ArtifactCallHandle(**saved["handle"])
        else:
            handle = begin_artifact_call(
                llm,
                str(prompt or ""),
                workdir=root,
                call_name=call_name,
                role=SPECIALIST_ROLES[agent_id],
                stage=SPECIALIST_STAGE,
                input_refs=reading_refs,
                metadata=metadata,
                on_transport_success=checkpoint_author if memory_enabled else None,
            )
    except Exception as exc:  # transport boundary: turn provider exceptions into a result
        return fail("specialist_transport_exception", f"{type(exc).__name__}: {exc}")

    if handle.transport_status != "SUCCESS":
        return fail("specialist_transport_failed", handle.error_code or "specialist transport failed", call=handle)

    if agent_id == "planner" and (
        saved_revision or (patch.is_file() and base_ref and not destination.is_file())
    ):
        from pace.runtime.text_revisions import render_revision

        try:
            patch_ref = patch.relative_to(root).as_posix()
            if not base_ref or (root / base_ref).resolve() == destination.resolve():
                raise ValueError("revision requires a separate frozen base")
            rendered = (
                rendered_revision
                if rendered_revision is not None
                else render_revision(root, patch_ref, base_ref=base_ref)
            )
            if not destination.exists():
                _write_text_atomic(destination, rendered)
            elif destination.read_text(encoding="utf-8") != rendered:
                raise ValueError("materialized Planner route differs from its saved revision")
            metadata["revision_base_ref"] = base_ref
        except (OSError, ValueError, KeyError, TypeError) as exc:
            return fail("route_revision_invalid", str(exc), call=handle, failure_class="REPRESENTATION")
    problem = validate_specialist_output(destination, allow_json=agent_id == "framer")
    if problem:
        return fail("specialist_output_missing_or_invalid", problem, call=handle)

    if memory_enabled and (saved_revision is not None or not author_delivery.is_file()):
        _write_json_atomic(
            author_delivery,
            {"handle": asdict(handle), "manuscript": memory_binding(root, requested_ref),
             **({"revision": saved_revision} if saved_revision else {})},
        )
    if agent_id == "planner" and frozen:
        from pace.agents.planner import build_delivery_instructions

        result_stub = {"agent_id": agent_id, "deliverable_ref": requested_ref}
        assignment_ref = str(destination.parent.relative_to(root) / "assignment/task.json")
        relations_ref = str(Path(requested_ref).with_name("route_relations.json"))
        defaults = {"route_ref": requested_ref, "branch_id": frozen["branch_id"]} if standard_research(root) else {}
        if defaults:
            from pace.orchestrator.memory import RESEARCH_INDEX_REF

            snapshot = next((b for b in frozen["bindings"] if b.get("source_ref") == RESEARCH_INDEX_REF), None)
            if snapshot:
                defaults["registered"] = read_json(root, snapshot["ref"])["obligations"]
            elif (not base_ref and frozen["obligation_ids"] == ["target"]
                  and getattr(decision, "next_step_kind", "") == "INITIAL_PLAN"):
                defaults["initial_target"] = True

        def validate_relations():
            if not (root / relations_ref).is_file() and metadata.get("revision_base_ref"):
                flag = json.loads(patch.read_text()).get("relations_unchanged", False)
                if flag is True or (defaults and flag == "true"):
                    _write_json_atomic(root / relations_ref, {
                        "schema_version": "route_relations/v1", "change_ref": requested_ref, "obligations": [],
                    })
                elif flag is not False and not (defaults and flag == "false"):
                    raise ValueError("/relations_unchanged: expected a Boolean. Supply route_relations.json with the intended obligations.")
            repair_route_references(root, relations_ref, **defaults)
            validate_research_delivery(root, result_stub, assignment_ref)

        try:
            validate_relations()
        except (ValueError, OSError, KeyError, TypeError) as exc:
            # One bounded correction of sidecars; never repeat the mathematical author.
            repair_refs = [relations_ref]
            repair_metadata = {k: v for k, v in metadata.items() if k != "prompt_ref"}
            repair_archive = [
                ref
                for ref in _unique_strings((*frozen["required_refs"], frozen["route_context"]["ref"]))
                if ref not in (requested_ref, assignment_ref, relations_ref)
            ]
            repair = begin_artifact_call(
                llm,
                render_prompt_template(
                    "shared/handoff_correction.md",
                    workdir=root,
                    repair_refs=repair_refs,
                    manuscript_ref=requested_ref,
                    diagnostics=str(exc),
                    delivery=build_delivery_instructions(root, requested_ref, frozen),
                ),
                workdir=root,
                call_name=call_name + "_handoff_correction",
                role="research_handoff_correction",
                stage=SPECIALIST_STAGE,
                input_refs=(requested_ref, assignment_ref),
                metadata={
                    **repair_metadata,
                    "parent_call_id": handle.call_id,
                    "read_scope": "declared",
                    "archive_refs": repair_archive,
                    "protected_input_refs": reading_refs,
                    "output_refs": repair_refs,
                    "output_dirs": [],
                },
            )
            try:
                if repair.transport_status != "SUCCESS":
                    raise ValueError(repair.error_code)
                check_binding(root, json.loads(author_delivery.read_text())["manuscript"])
                validate_relations()
            except (ValueError, OSError, KeyError, TypeError) as repair_error:
                return fail("research_handoff_invalid", str(repair_error), call=repair, failure_class="REPRESENTATION")
            commit_artifact_call_success(
                repair, workdir=root, artifact_ref=requested_ref, metadata=metadata
            )
    response_ref = handle.response_ref
    result = asdict(SpecialistAdapterResult(
        agent_id=agent_id,
        status="SUCCEEDED",
        call_id=handle.call_id,
        deliverable_ref=requested_ref,
        response_ref=response_ref,
    ))
    if agent_id == "research" and response_ref:
        try:
            response, _ = load_model_json(unwrap_json_response((root / response_ref).read_text(encoding="utf-8")))
        except (OSError, ValueError):
            response = None
        progress = author_progress(response)
        if progress:
            result["progress_by_ref"] = {requested_ref: progress}
    published = [] if single_candidate else [
        path.relative_to(root).as_posix()
        for path in sorted((destination.parent / "findings").glob("*.md"))
        if path.is_file()
    ]
    memory_draft = destination.with_name("memory_note.md")
    if not single_candidate and memory_draft.is_file():
        published.append(memory_draft.relative_to(root).as_posix())
    if agent_id == "survey":
        result["external_retrieval_enabled"] = metadata["external_retrieval_enabled"]
        published.extend(
            path.relative_to(root).as_posix()
            for path in sorted((destination.parent / "sources").rglob("*"))
            if path.is_file()
        )
    if published:
        result["published_refs"] = published
    # Persist the caller's validated handoff before publishing call success.
    # A later call-record/display failure must not cause a completed proof or
    # Survey to run again merely because the adapter did not return normally.
    if on_accept is not None:
        on_accept(result)
    commit_artifact_call_success(handle, workdir=root, artifact_ref=requested_ref, metadata=metadata)
    return result


def validate_specialist_output(path: Path, *, allow_json: bool = False) -> str:
    """Return an interface diagnostic unless ``path`` is a real text artifact."""

    candidate = Path(path)
    if not candidate.is_file():
        return "model did not create the required specialist output file"
    try:
        text = candidate.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError) as exc:
        return f"cannot read specialist output as UTF-8 text: {type(exc).__name__}: {exc}"
    if not text:
        return "required specialist output file is empty"
    # A structured control response is not a mathematical deliverable.  Do
    # not accept it merely because the transport also returned response text.
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        return ""
    if isinstance(parsed, (dict, list)) and not allow_json:
        return "required specialist output cannot be a control JSON response"
    return ""


__all__ = [
    "SPECIALIST_STAGE",
    "SpecialistAdapterResult",
    "build_default_specialist_handlers",
    "run_specialist",
    "validate_specialist_output",
]
