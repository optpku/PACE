"""Global Research Director semantic boundary.

The Host supplies the prompt and suggested input paths.  This role
only obtains and structurally validates one scheduling response; it does not
compose specialist prompts, execute specialists, or decide mathematical
correctness.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
from typing import Any

from pace.agents.director.rounds import _unique_strings
from pace.agents.prompt_composer import render_role_task
from pace.agents.roles import SemanticRoleSpec
from pace.artifacts.workspace import work_ref
from pace.contracts.research.director_protocol import (
    DIRECTOR_PROTOCOL_SCHEMA_VERSION,
    MAX_SURVEY_CALLS,
    ROUTE_UPDATES,
    DirectorProtocolError,
    author_before_assembly,
    director_decision_schema,
    director_dispatch_budget_errors,
    director_obligation_errors,
    needs_assembly,
    director_reference_errors,
    parse_director_decision,
    validate_director_stop,
)
from pace.contracts.research.memory import digest
from pace.runtime.prompts import (
    load_prompt_template,
    prompt_root,
    render_prompt_template,
    skill_index_ref,
)
from pace.runtime.semantic import (
    SemanticCallResult,
    SemanticRepresentationFailure,
    recover_rejected_receipt,
    semantic_call,
    validate_semantic_payload,
)

GLOBAL_DIRECTOR_ROLE = "global_research_director"
GLOBAL_DIRECTOR_PROMPT_REF = "director/role.md"
PARALLEL_SCHEDULING_GUIDANCE = """Review the unfinished clauses of the current request and the latest verified
objections before choosing the next local step. Decide autonomously which
questions can usefully proceed in parallel from committed inputs and choose
the batch size within the Host concurrency limit and remaining budget. Use
parallel_tasks for independent work with distinct objectives and inputs.
Different cases or estimates under the same target ID can be separate tasks.
Schedule a dependent application after its prerequisites have been established.
Every result retains its hypotheses and receives independent verification."""

LEGACY_PARALLEL_GUIDANCE = """At most one independent companion task may be added. Both tasks must use only
committed inputs and must not depend on each other's pending output. Explain
their independence in `rationale`; otherwise leave `parallel_tasks` empty."""
PARALLEL_DISPATCH_GUIDANCE = """Prioritize parallel research on ready independent gaps within the Host's
configured max_parallel_agents limit and remaining budget. Each task must use
committed inputs and advance a distinct question without depending on another
task's pending output. Explain the independent value in rationale. Choose the task count
according to the independent work available and its expected value, and schedule
dependent steps after their prerequisites are committed."""


def build_global_director_prompt(
    *,
    workdir: Path,
    target_contract_id: str = "",
    input_refs: Iterable[str] = (),
    control_context: str = "",
) -> str:
    """Render current Director task fields; fixed instructions live in AGENTS.md.

    Only reference names and scheduling metadata are interpolated. Mathematical
    artifacts remain files for the model to read, so this constructor cannot
    silently summarize or alter the target.
    """

    refs = _unique_strings(input_refs)
    reading_text = (
        "\n".join(f"- `{ref}`" for ref in refs)
        or "- browse the problem directory for relevant context"
    )
    specialist_text = load_prompt_template("director/catalog.md", workdir=workdir)
    context = str(control_context or "").strip()
    context_text = context if context else "No additional control context was supplied."
    prompt = render_role_task(
        GLOBAL_DIRECTOR_PROMPT_REF,
        workdir=workdir,
        input_refs=reading_text,
        turn_dir=work_ref(workdir),
        target_contract_id=str(target_contract_id or ""),
        control_context=context_text,
        specialist_catalog=specialist_text,
    )
    return prompt


def run_global_director(
    *,
    llm: Any,
    workdir: Path,
    prompt: str | None = None,
    target_contract_id: str = "",
    input_refs: Iterable[str] = (),
    control_context: str = "",
    decision_inputs: Mapping[str, Any] | None = None,
    on_accept: Callable[[dict[str, Any]], None] | None = None,
    survey_retrieval_enabled: bool = False,
    proof_states_remaining: int | None = None,
    research_rounds_remaining: int | None = None,
    max_parallel_agents: int = 2,
    refill: bool = False,
    call_name: str = "global_research_director",
    semantic_call_fn: Callable[..., SemanticCallResult] = semantic_call,
    host_metadata: Mapping[str, Any] | None = None,
) -> SemanticCallResult:
    """Run one Global Director call and return the shared semantic result.

    Supplying ``prompt`` is useful when a Host has already assembled additional
    run-local context. If it is omitted, the packaged static prompt is rendered
    from suggested reading paths. No Prompt Composer
    call is made here.
    """

    if decision_inputs is None:
        from pace.agents.director.context import director_decision_inputs

        decision_inputs = director_decision_inputs(Path(workdir), input_refs)
    from pace.runtime.prompts import scope_aware_dispatch, shared_research, standard_research

    collaborative = shared_research(workdir)
    rolling = refill and collaborative
    memory_enabled = decision_inputs["memory_enabled"]
    index_ref = skill_index_ref(workdir)
    refs = _unique_strings(
        (*decision_inputs["required_refs"], *((index_ref,) if index_ref else ()))
    )
    archives = tuple(ref for ref in decision_inputs["archive_refs"] if ref not in refs)
    final_prompt = (
        str(prompt)
        if prompt is not None
        else build_global_director_prompt(
            workdir=workdir,
            target_contract_id=target_contract_id,
            input_refs=refs,
            control_context=control_context,
        )
    )

    if not rolling and decision_inputs.get("accepted_candidate_ref"):
        final_prompt += render_prompt_template(
            "director/candidate_scope.md", workdir=workdir,
            candidate_ref=decision_inputs["accepted_candidate_ref"],
        )

    if memory_enabled:
        from pace.runtime.chat_memory import dispatch_notes
        notes = dispatch_notes(Path(workdir), decision_inputs)
        if any(notes.values()):
            final_prompt += ("\nPrior evidence for navigation. Reopen failed routes only when the "
                             "premise or method changed. Compare definition scopes and quantifiers. "
                             "Never rely on held results.\n" + json.dumps(notes, ensure_ascii=False) + "\n")
        final_prompt += render_prompt_template(
            "director/memory_task.md", workdir=workdir, brief=decision_inputs["brief"]
        )

    if rolling:
        final_prompt += (
            "\nThis is a refill decision. Choose independent Research or RCI, or STOP with "
            "NO_ACTIONABLE_TASK to wait for the outstanding results.\n"
        )
    else:
        final_prompt += (
            "\nHost retrieval policy for Survey: enabled. The offline restriction applies "
            "to this Director call. Ask Survey to acquire missing primary sources needed "
            "for the task, respecting any source limits in the user's request.\n"
            if survey_retrieval_enabled
            else "\nHost retrieval policy for Survey: disabled. Assign local source review.\n"
        )
    final_prompt += (
        f"\nHost concurrency limit: {max_parallel_agents} specialist tasks in this run, "
        f"including the primary task and at most {max_parallel_agents - 1} companions. "
        "Prioritize parallel research on ready independent gaps using committed inputs. "
        "Give each task a distinct question and explain its independent value. "
        "Choose the task count according to the expected progress and available independent work. "
        "Schedule dependent steps after their prerequisites are committed.\n"
    )
    final_prompt = final_prompt.replace(LEGACY_PARALLEL_GUIDANCE, PARALLEL_DISPATCH_GUIDANCE)
    survey_remaining = decision_inputs["survey_remaining"]
    if decision_inputs["latest_survey"]:
        final_prompt += render_prompt_template(
            "director/latest_survey.md",
            workdir=workdir,
            latest_survey=decision_inputs["latest_survey"],
        )
    if not rolling:
        final_prompt += render_prompt_template(
            "director/survey_budget.md", workdir=workdir, remaining=survey_remaining
        )
    rounds = (
        "no separate cap"
        if research_rounds_remaining is None
        else str(research_rounds_remaining)
    )
    proof_states = (
        "not supplied"
        if proof_states_remaining is None
        else str(proof_states_remaining)
    )
    final_prompt += render_prompt_template(
        "director/budget.md", workdir=workdir, proof_states=proof_states, rounds=rounds
    )

    final_prompt = final_prompt.replace(
        "While an actionable gap and budget remain, DISPATCH one bounded task.",
        "While actionable gaps and budget remain, dispatch the ready independent tasks within the Host limit.",
    )
    if max_parallel_agents > 1:
        final_prompt += PARALLEL_SCHEDULING_GUIDANCE

    standard = standard_research(workdir)
    scoped = memory_enabled and scope_aware_dispatch(workdir)
    methods_only = "claim_ids" in decision_inputs
    open_nodes = decision_inputs.get("open_obligations", {})
    obligation_branches = decision_inputs.get("obligation_branches", {
        **open_nodes, **decision_inputs.get("other_obligation_branches", {}),
    })
    if standard and len(open_nodes) > 1 and (not scoped or len(set(open_nodes.values())) > 1):
        final_prompt += "\nOpen obligations and their branches: " + json.dumps(open_nodes, ensure_ascii=False) + "\n"
    if standard and proof_states_remaining == 1 and (research_rounds_remaining is None or research_rounds_remaining >= 2):
        final_prompt += (
            "\nWhen the next author uses the last proof state, decide who will use the result. "
            "For ordinary Research whose sole use is in the immediately following final proof, "
            "use CONTINUE without review_uses and name the original in the Prover ticket. "
            "The Prover must include the derivation for the final Kernel to check. Commission "
            "a local review when a route decision, separate publication or independent use needs it.\n"
        )
    previous = decision_inputs.get("previous_whole_review", {})
    incumbent = decision_inputs.get("accepted_candidate_ref")
    review_ref = previous.get("ref") or incumbent
    at_limit = proof_states_remaining == 0 or research_rounds_remaining in (0, 1)
    # A new turn advertises this option in its frozen resources. Preserve the
    # schema and prompt digest of older calls, including pending corrections.
    direct_proof = (not rolling and scoped and not review_ref and not at_limit
                    and (prompt_root(workdir) / "director/direct_proof.md").is_file())
    schema = director_decision_schema(
        max_parallel_agents=max_parallel_agents, direct_proof=direct_proof, shared_graph=collaborative, refill=rolling,
        legacy_branches=not methods_only,
        survey_calls_remaining=survey_remaining, memory_enabled=memory_enabled, standard=standard, scope_aware=scoped,
    )
    if direct_proof:
        final_prompt += load_prompt_template("director/direct_proof.md", workdir=workdir)
    needs_new_assembly = needs_assembly(decision_inputs)
    final_assembly = at_limit and needs_new_assembly
    reserve_for_assembly = needs_new_assembly and decision_inputs.get("has_math_handoff", False)
    if research_rounds_remaining == 2:
        final_prompt += (
            "\nIf new Research or RCI work is needed, dispatch it alone now. "
            "The following round can assemble its committed result.\n"
        )
    elif proof_states_remaining == 1 and not at_limit:
        final_prompt += "\nCommit the last Research or RCI result before dispatching Prover.\n"
    elif reserve_for_assembly and research_rounds_remaining == 1:
        final_prompt += (
            "\nKeep the last research round for Prover to assemble new mathematical material "
            "or repair a reviewed candidate. If no useful answer can be assembled, explain why in STOP.\n"
        )
    needs_scope_question = standard and not rolling and not final_assembly and (bool(review_ref) or scoped)
    if scoped and needs_scope_question:
        final_prompt += render_prompt_template(
            "director/interim_assembly.md", workdir=workdir,
            previous_review=review_ref or "No prior whole review",
        )
    elif needs_scope_question:
        final_prompt += (
            f"\nPrevious whole review: {review_ref}. For another whole Prover, use REASSESS, "
            "cite the evidence in change_refs and identify the new whole-target scope question in rationale. "
            "For a local correction, application or bridge dispatch only that inference to Research. "
            "A checked supplement may guide the next task immediately.\n"
        )

    def supports_interim_review(task):
        from pace.contracts.research.memory import application_source_error

        if not scoped:
            return True
        evidence = [ref for ref in task.change_refs if not application_source_error(ref, commissioned=True)]
        if not review_ref:
            return bool(evidence)
        owner = Path(previous["ref"]).parent.parent if previous else Path(review_ref).parent
        earlier = json.loads((Path(workdir) / owner / "director_decision.json").read_text())
        old_inputs = set((*earlier.get("input_refs", ()), *earlier.get("change_refs", ())))
        # The previous candidate and its audit document the existing judgment.
        return any(ref not in old_inputs and not Path(ref).is_relative_to(owner) for ref in evidence)

    branch_routes = None if collaborative else decision_inputs.get("routes")
    if branch_routes is not None:
        final_prompt += "\nPlanner routes by branch: " + json.dumps(branch_routes, ensure_ascii=False) + "\n"

    def has_route(branch_id):
        if branch_routes is not None:
            return bool(branch_routes.get(branch_id))
        return bool(decision_inputs["route"])

    def validate(payload: dict[str, Any]) -> list[dict[str, Any]]:
        issues = []
        try:
            decision = parse_director_decision(
                payload, errors=issues, max_parallel_agents=max_parallel_agents
            )
        except DirectorProtocolError as exc:
            issues.append(exc)
        else:
            try:
                validate_director_stop(
                    decision,
                    reserve_for_assembly=reserve_for_assembly,
                    proof_states_remaining=proof_states_remaining,
                    research_rounds_remaining=research_rounds_remaining,
                )
            except DirectorProtocolError as exc:
                issues.append(exc)
            issues.extend(director_dispatch_budget_errors(
                decision,
                proof_states_remaining=proof_states_remaining,
                research_rounds_remaining=research_rounds_remaining,
                reserve_for_assembly=reserve_for_assembly,
            ))
            tasks = (decision, *decision.parallel_tasks)
            surveys = [
                (task, "" if index == 0 else f"parallel_tasks/{index - 1}/")
                for index, task in enumerate(tasks)
                if task.action.value == "DISPATCH" and task.agent_id == "survey"
            ]
            if scoped and sum(t.agent_id == "prover" for t in tasks) > 1:
                issues.append(DirectorProtocolError(
                    "Combine whole-target coverage in one Prover ticket. An independent local proof can be a companion.",
                    field="parallel_tasks", related_fields=("prompt_brief", "input_refs", "change_refs", "rationale"),
                ))
            if len(surveys) > 1:
                issues.append(
                    DirectorProtocolError(
                        "Combine the source needs into one Survey and remove the second Survey.",
                        field="parallel_tasks",
                        related_fields=("prompt_brief", "input_refs", "rationale"),
                    )
                )
            if incumbent and any(task.agent_id == "prover" for task in tasks):
                previous_ref = Path(incumbent).with_name("director_decision.json")
                previous_ticket = json.loads((Path(workdir) / previous_ref).read_text())
                for i, task in enumerate(tasks):
                    if (task.agent_id == "prover" and _same_work_order(task, previous_ticket)
                        and set(task.obligation_ids) == set(previous_ticket.get("obligation_ids", ()))
                        and task.branch_id == previous_ticket.get("branch_id", "")):
                        issues.append(DirectorProtocolError(
                            "This exact Prover work order already passed. Dispatch a materially "
                            "different task for the remaining gap, or STOP with its disposition.",
                            field="parallel_tasks" if i else "action",
                            related_fields=() if i else tuple(key for key in decision.to_json()
                                    if key not in {"action", "parallel_tasks"}),
                        ))
            if needs_scope_question:
                for i, task in enumerate(tasks):
                    if task.agent_id != "prover":
                        continue
                    if direct_proof and task.next_step_kind == "DIRECT_PROOF" and task.rationale.strip():
                        continue
                    purposes = {"REASSESS", "COMPLETE_TARGET"} if scoped else {"REASSESS"}
                    if (task.next_step_kind in purposes and task.change_refs and task.rationale.strip()
                            and (not scoped or "target" in task.obligation_ids) and supports_interim_review(task)):
                        continue
                    prefix = "" if i == 0 else f"parallel_tasks/{i - 1}/"
                    # With no remaining work, a corrected single dispatch may return the
                    # existing candidate through STOP. Preserve an independent companion.
                    end_fields = ("action", "stop_reason") if at_limit and incumbent and not decision.parallel_tasks else ()
                    guidance = (
                        "For interim Prover assign target. Use COMPLETE_TARGET for a supported complete answer "
                        "or REASSESS for a new cross-route coverage decision. Cite the decisive evidence in change_refs. "
                        "Name the literal requirement and affected scope in rationale; after a prior review, cite what changed. "
                        "For a known gap dispatch the next local inference or route revision."
                        if scoped else "Another whole proof needs a new whole-target scope question in rationale, "
                        "REASSESS and its evidence in change_refs. For a local addition dispatch Research."
                    )
                    if direct_proof:
                        guidance += " A first DIRECT_PROOF from the statement needs a rationale and no change_refs."
                    issues.append(DirectorProtocolError(
                        guidance,
                        field=prefix + "agent_id",
                        related_fields=tuple(prefix + key for key in (
                            "next_step_kind", "change_refs", "rationale", "input_refs", "archive_refs",
                            "prompt_brief", "obligation_ids", "branch_id", "review_uses",
                            "research_operation", "research_problem_ref", *end_fields,
                        )),
                    ))
            if survey_remaining < MAX_SURVEY_CALLS:
                for task, prefix in surveys:
                    repeated = _repeated_survey_assignment(Path(workdir), task)
                    if repeated or (not scoped and not task.rationale):
                        repeat_note = (
                            f"The same Survey work order already ran in {repeated}. "
                            if repeated
                            else ""
                        )
                        issues.append(
                            DirectorProtocolError(
                                repeat_note
                                + "Identify the missing decisive primary-source passage or another "
                                "source need permitted by this turn's Survey guide, and the proof "
                                "decision it could change. Reuse an available result when sufficient.",
                                field=prefix + "rationale",
                                related_fields=(
                                    prefix + "agent_id",
                                    prefix + "prompt_brief",
                                    prefix + "input_refs",
                                    prefix + "change_refs",
                                ),
                            )
                        )
            if memory_enabled:
                for index, task in enumerate(tasks):
                    if task.action.value != "DISPATCH":
                        continue
                    prefix = "" if index == 0 else f"parallel_tasks/{index - 1}/"
                    if not task.next_step_kind.strip():
                        missing = ["next_step_kind"]
                        if not task.obligation_ids:
                            missing.append("obligation_ids")
                        if not methods_only and not task.branch_id.strip():
                            missing.append("branch_id")
                        for field in missing:
                            issues.append(
                                DirectorProtocolError(
                                    f"Missing dispatch field: {field}",
                                    field=prefix + field,
                                )
                            )
                    scope_errors = tuple(director_obligation_errors(
                        task, decision_inputs, root=workdir,
                    ))
                    if scope_errors:
                        issues.extend(error.for_companion(index - 1) if index else error for error in scope_errors)
                        continue
                    if task.agent_id == "planner":
                        existing_route = has_route(task.branch_id)
                        updating_route = task.next_step_kind in ROUTE_UPDATES
                        if existing_route != updating_route and (standard or existing_route):
                            issues.append(DirectorProtocolError(
                                "This branch has a committed route. Select a route update and cite concrete change_refs."
                                if existing_route else "This branch has no committed route to revise. Use INITIAL_PLAN.",
                                field=prefix + "next_step_kind",
                                related_fields=(prefix + "prompt_brief", prefix + "change_refs", prefix + "input_refs"),
                            ))
                    if task.agent_id == "rci" and (
                        repeated := _repeated_rci_assignment(Path(workdir), task, decision_inputs)
                    ):
                        issues.append(
                            DirectorProtocolError(
                                f"This RCI work order already ran in {repeated}. "
                                "Use its recorded question and obstacle. Give a different next "
                                "mathematical step toward the target or cite new evidence that "
                                "changes this test.",
                                field=prefix + "prompt_brief",
                                related_fields=(
                                    prefix + "agent_id",
                                    prefix + "research_operation",
                                    prefix + "research_problem_ref",
                                    prefix + "input_refs",
                                    prefix + "change_refs",
                                ),
                            )
                        )
            issues.extend(
                director_reference_errors(
                    decision, Path(workdir), require_bindings=memory_enabled
                )
            )
        diagnostics = []
        for issue in issues:
            for field in (issue.field, *issue.related_fields):
                diagnostics.append(
                    {
                        "stage": "director_protocol",
                        "json_pointer": "/" + field,
                        "reason_code": "director_decision_invalid",
                        "message": str(issue),
                    }
                )
        return diagnostics

    metadata = {
        "target_contract_id": str(target_contract_id or ""),
        "input_refs": list(refs),
        "prompt_resource": GLOBAL_DIRECTOR_PROMPT_REF,
        "receipt_correction_owner": "DIRECTOR",
        **dict(host_metadata or {}),
    }
    metadata["archive_refs"] = list(
        _unique_strings((*archives, *metadata.get("archive_refs", ())))
    )
    spec = SemanticRoleSpec(
        role=GLOBAL_DIRECTOR_ROLE,
        on_accept=on_accept,
        schema=lambda: schema,
        host_schema_version="research_director_decision/v3"
        if memory_enabled
        else DIRECTOR_PROTOCOL_SCHEMA_VERSION,
        authority="SEARCH_CONTEXT_ONLY",
        fatal_scope="CALL",
        retain_schema_rejected_payload=True,
    )
    def normalize_task(task):
        if task.get("action") != "DISPATCH":
            return task
        if task.get("agent_id") == "prover" and at_limit:
            committed = decision_inputs.get("recent_math_refs", ())
            if committed:
                task = {**task, "input_refs": list(dict.fromkeys([*task.get("input_refs", []), *committed]))}
        if not standard:
            return task
        if methods_only:
            if not task.get("obligation_ids"):
                task = {**task, "obligation_ids": ["target"]}
        else:
            # Resolve only choices unique in this decision's frozen DAG. A parallel
            # task can choose a different branch or name a different obligation.
            ids = task.get("obligation_ids", [])
            branch = task.get("branch_id")
            owners = obligation_branches if scoped else open_nodes
            if collaborative and ids:
                from pace.runtime.research_graph import new_claims
                fresh = new_claims(workdir, ids, decision_inputs["obligation_versions"])
                owners = {**owners, **{k: v["branch_id"] for k, v in fresh.items()}}
            if not branch and all(i in owners for i in ids):
                branches = {owners[i] for i in ids} if ids else set(open_nodes.values())
                if len(branches) == 1:
                    branch, = branches
                    task = {**task, "branch_id": branch}
            if branch and not ids:
                candidates = [i for i, owner in open_nodes.items() if owner == branch]
                if len(candidates) == 1:
                    task = {**task, "obligation_ids": candidates}
            if (task.get("agent_id") == "planner" and task.get("next_step_kind") == "REPLAN"
                    and not has_route(branch) and isinstance(task.get("prompt_brief"), str)
                    and task["prompt_brief"].startswith("CREATE_ROUTE")):
                task = {**task, "next_step_kind": "INITIAL_PLAN"}
        if scoped:
            if task.get("agent_id") != "planner" and not task.get("next_step_kind"):
                task = {**task, "next_step_kind": "CONTINUE"}
            if task.get("change_refs"):
                task = {**task, "input_refs": list(dict.fromkeys([*task.get("input_refs", []), *task["change_refs"]]))}
        if task.get("next_step_kind") != "STRENGTHEN":
            return task
        inputs = task.get("input_refs", [])
        changes = task.get("change_refs", [])
        if (task.get("agent_id") == "rci" and task.get("research_operation") == "CONTINUE_PROBLEM"
                and task.get("research_problem_ref") in inputs and changes and set(changes) <= set(inputs)):
            return {**task, "next_step_kind": "CONTINUE"}
        if task.get("agent_id") == "research" and len(changes) == 1:
            from pace.contracts.research.memory import ContextOnlyOriginal, strengthening_base

            try:
                strengthening_base(Path(workdir), changes[0])
            except ContextOnlyOriginal:
                return {**task, "next_step_kind": "CONTINUE", "change_refs": [],
                        "input_refs": list(dict.fromkeys([*inputs, *changes]))}
            except (ValueError, KeyError, OSError):
                # The reference validator reports the original fault with its field.
                pass
        return task

    def normalize(payload):
        payload = normalize_task(payload if scoped else _normalize_parallel_purpose(payload))
        if payload.get("parallel_tasks"):
            payload = {**payload, "parallel_tasks": [normalize_task({"action": "DISPATCH", **t} if scoped else t) for t in payload["parallel_tasks"]]}
        return payload

    normalizer = normalize if memory_enabled else None
    call_name = str(call_name or GLOBAL_DIRECTOR_ROLE)
    result = None
    if on_accept is not None and metadata.get("task_id"):
        # The round freezes the route, obligation versions, budgets and reads.
        # A rejected receipt may be reused only for this exact scheduling request.
        metadata["director_request_digest"] = digest(
            {
                "prompt": final_prompt,
                "schema": schema,
                "decision_inputs": decision_inputs,
                "required_refs": refs,
                "archive_refs": metadata["archive_refs"],
                "target_contract_id": metadata["target_contract_id"],
            }
        )
        result = recover_rejected_receipt(
            Path(workdir),
            call_name=call_name,
            role=GLOBAL_DIRECTOR_ROLE,
            metadata=metadata,
            binding_fields=("task_id", "director_request_digest"),
        )
    if result is None:
        result = semantic_call_fn(
            llm,
            final_prompt,
            workdir=Path(workdir),
            call_name=call_name,
            spec=spec.call_spec(normalizer=normalizer, validator=validate),
            input_refs=refs,
            host_metadata=metadata,
        )
    if not isinstance(result, SemanticRepresentationFailure):
        return result
    from pace.runtime.sessions import budget_exhausted

    if budget_exhausted(Path(workdir)) or any(
        row.get("stage") == "acceptance" for row in result.diagnostics
    ):
        return result
    diagnostics = list(result.diagnostics)
    if result.payload:
        # Transport/schema rejection can precede cross-field validation.
        # Diagnose both before choosing which original fields to protect.
        for row in (
            *validate_semantic_payload(result.payload, schema),
            *validate(result.payload),
        ):
            if row not in diagnostics:
                diagnostics.append(row)
    invalid = {row["json_pointer"] for row in diagnostics if row.get("json_pointer")}
    next_author = None
    companions = result.payload.get("parallel_tasks")
    if "/parallel_tasks" in invalid and isinstance(companions, list):
        agents = [task.get("agent_id") for task in (result.payload, *companions)
                  if isinstance(task, dict) and isinstance(task.get("agent_id"), str)]
        next_author = author_before_assembly(agents, proof_states_remaining, research_rounds_remaining)
    rejected_stop = result.payload.get("action") == "STOP" and "/action" in invalid
    false_budget_stop = (
        rejected_stop
        and result.payload.get("stop_reason") == "BUDGET_EXHAUSTED"
        and research_rounds_remaining != 0
        and (proof_states_remaining != 0 or reserve_for_assembly)
    )

    def validate_correction(payload: dict[str, Any]) -> list[dict[str, Any]]:
        diagnostics = validate(payload)
        if next_author and payload.get("agent_id") != next_author:
            diagnostics.append({
                "stage": "director_protocol",
                "json_pointer": "/agent_id",
                "reason_code": "director_assembly_needs_committed_work",
                "message": f"Dispatch the selected {next_author} task first so Prover can use its result.",
            })
        if false_budget_stop and payload.get("action") != "DISPATCH":
            diagnostics.append(
                {
                    "stage": "director_protocol",
                    "json_pointer": "/action",
                    "reason_code": "director_false_budget_stop",
                    "message": "An incorrect budget stop needs a bounded dispatch, not a relabeled STOP.",
                }
            )

        def preserve(before, after, pointer=""):
            keys = (
                ("action",)
                if before.get("action") == "STOP"
                else (
                    "action",
                    "agent_id",
                    "prompt_brief",
                    "research_operation",
                    "research_problem_ref",
                    "parallel_tasks",
                    "obligation_ids",
                    "branch_id",
                    "next_step_kind",
                    "change_refs",
                    "review_uses",
                    "stop_reason",
                    "input_refs",
                    "archive_refs",
                )
            )
            for key in keys:
                if key not in before:
                    continue
                path = pointer + "/" + key
                if any(path == bad or path.startswith(bad + "/") for bad in invalid):
                    continue
                value = before[key]
                current = after.get(key)
                if key in {
                    "agent_id",
                    "prompt_brief",
                    "research_operation",
                    "research_problem_ref",
                } and value in (None, ""):
                    continue
                if value in ("", []) and current is None:
                    continue
                if (
                    key == "parallel_tasks"
                    and isinstance(value, list)
                    and isinstance(current, list)
                    and len(value) == len(current)
                ):
                    for index, (old, new) in enumerate(zip(value, current)):
                        if isinstance(old, dict) and isinstance(new, dict):
                            preserve(old, new, path + "/" + str(index))
                    continue
                if key in {"input_refs", "archive_refs", "change_refs"} and any(
                    bad.startswith(path + "/") for bad in invalid
                ):
                    continue
                if current != value:
                    diagnostics.append(
                        {
                            "stage": "director_protocol",
                            "json_pointer": path,
                            "reason_code": "director_correction_changed_intent",
                            "message": "Receipt correction changed a valid scheduling choice.",
                        }
                    )

        preserve(result.payload, payload)
        return diagnostics

    raw_ref = str(result.host["response_ref"])
    correction = render_prompt_template(
        "director/receipt_correction.md", workdir=workdir, receipt_ref=raw_ref
    )
    if needs_scope_question:
        correction += (
            "\nIf the rejected choice was a repeated assembly, keep its mathematical objective. "
            "Assign the local inference to Research, or identify the material whole-target question "
            "and its evidence for Prover. At the terminal boundary STOP can deliver an already "
            "accepted answer. Preserve unrelated parallel work.\n"
        )
    if rejected_stop:
        correction = render_prompt_template(
            "director/stop_correction.md",
            workdir=workdir,
            task=final_prompt,
            receipt_ref=raw_ref,
            required_action="Return a bounded DISPATCH. Do not relabel the incorrect budget stop. "
            if false_budget_stop
            else "Return a bounded DISPATCH or a STOP with a valid reason and rationale. ",
        )
    return semantic_call_fn(
        llm,
        correction + json.dumps(diagnostics, ensure_ascii=False),
        workdir=Path(workdir),
        call_name=call_name + "_receipt_correction",
        spec=spec.call_spec(normalizer=normalizer, validator=validate_correction),
        input_refs=(*refs, raw_ref),
        host_metadata={
            **metadata,
            "parent_call_id": result.host["call_id"],
            "representation_correction_of": result.host["call_id"],
            "receipt_corrections": 1,
            "output_refs": [],
            "output_dirs": [],
        },
    )


def _same_work_order(task, previous):
    return (
        task.prompt_brief.split() == previous["prompt_brief"].split()
        and set((*task.input_refs, *task.change_refs)) == set((*previous.get("input_refs", ()), *previous.get("change_refs", ())))
    )


def _repeated_survey_assignment(root: Path, task) -> str:
    """An unchanged source request in the same turn provides no new lead."""
    for result_path in (root / work_ref(root)).glob("round*/agent_result.json"):
        if json.loads(result_path.read_text(encoding="utf-8")).get("agent_id") != "survey":
            continue
        assignment = result_path.with_name("director_decision.json")
        previous = json.loads(assignment.read_text(encoding="utf-8"))
        if _same_work_order(task, previous):
            return assignment.relative_to(root).as_posix()
    return ""


def _repeated_rci_assignment(root: Path, task, decision_inputs: Mapping) -> str:
    """Reject exact replays of a completed work order at the same scope."""
    for attempt in reversed(decision_inputs.get("rci_attempts", ())):
        if "claim_ids" in decision_inputs:
            if set(attempt["obligation_ids"]) != set(task.obligation_ids):
                continue
        else:
            versions = {i: decision_inputs["obligation_versions"].get(i) for i in task.obligation_ids}
            if attempt["branch_id"] != task.branch_id or attempt["obligation_versions"] != versions:
                continue
        if task.research_problem_ref and task.research_problem_ref != attempt["research_problem_ref"]:
            continue
        assignment_ref = Path(attempt["result_ref"]).parent / "assignment/task.json"
        previous = json.loads((root / assignment_ref).read_text(encoding="utf-8"))
        evidence = set((*task.input_refs, *task.change_refs)) - {
            task.research_problem_ref, attempt["research_problem_ref"]
        }
        if (
            task.prompt_brief.split() == previous["prompt_brief"].split()
            and evidence.issubset((*previous["input_refs"], *previous.get("change_refs", ())))
        ):
            return attempt["result_ref"]
    return ""


def _normalize_parallel_purpose(payload: dict[str, Any]) -> dict[str, Any]:
    """Each companion defaults to ordinary work unless it is Planner."""
    if not payload.get("parallel_tasks"):
        return payload
    companions = []
    for companion in payload["parallel_tasks"]:
        if companion["agent_id"] == "planner" or companion.get("next_step_kind", "").strip():
            companions.append(companion)
        else:
            companions.append({**companion, "next_step_kind": "CONTINUE"})
    return {**payload, "parallel_tasks": companions}


__all__ = [
    "GLOBAL_DIRECTOR_PROMPT_REF",
    "GLOBAL_DIRECTOR_ROLE",
    "build_global_director_prompt",
    "run_global_director",
]


def build_instructions(*, workdir: Path, resources: Path) -> str:
    from pace.agents.prompt_composer import append_skill_catalog, compose_instructions

    body = compose_instructions(
        workdir=workdir,
        role="GLOBAL_RESEARCH_DIRECTOR",
        resources=resources,
        refs=("director/role.md", "shared/findings_identity.md"),
        project_skills=True,
    )
    from pace.runtime.prompts import standard_workflow

    body = body.replace(LEGACY_PARALLEL_GUIDANCE, PARALLEL_DISPATCH_GUIDANCE)
    body = body.replace(
        "While an actionable gap and budget remain, DISPATCH one bounded task.",
        "While actionable gaps and budget remain, dispatch the ready independent tasks within the Host limit.",
    )
    body += PARALLEL_SCHEDULING_GUIDANCE
    return append_skill_catalog(body, workdir=workdir, on_demand=standard_workflow(workdir))
