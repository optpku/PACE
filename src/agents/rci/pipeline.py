"""Execute a bounded conjecture and mechanism investigation."""

import json
from graphlib import CycleError, TopologicalSorter
from pathlib import Path

from pace.artifacts.results import cited_manuscripts
from pace.artifacts.workspace import _write_json_atomic, is_rci_critic_material, work_ref
from pace.contracts.research.progress import author_progress
from pace.runtime.prompts import standard_workflow, render_prompt_template

from .phase_runner import BudgetedPhaseRunner, RciBudgetExhausted, RciPhaseError
from .roles import AUTHORS, PHASE_ACTIONS


class RciPipeline:
    def __init__(self, *, phase_runner):
        self.phase_runner = phase_runner

    def run(
        self,
        *,
        workdir,
        round_root,
        round_index,
        target_contract_id,
        target_anchor_ref,
        work_item_ref,
        research_operation,
        research_problem_ref,
        source_refs,
        independent_source_refs,
        related_candidate_refs,
        mechanisms,
        task_brief,
    ):
        root = Path(workdir)
        attempt = Path(round_root)
        runner = BudgetedPhaseRunner(self.phase_runner, root=root, directory=attempt)
        ordinal = 0
        published = []
        evidence = []
        manuscripts = {}
        progress_by_ref = {}
        critic_derivations = {}
        alternatives = list(related_candidate_refs)
        mechanisms = dict(mechanisms)
        candidate = research_problem_ref
        draft = ""
        base = ""
        repaired = set()
        compact = standard_workflow(root)
        followup = None
        handoff_note = ""
        next_phase = (
            "MECHANISM_EXPLORER"
            if research_operation == "CONTINUE_PROBLEM"
            else "CONJECTURE_EXPLORER"
        )

        def call(phase, inputs, *, actions=(), routing=None):
            nonlocal ordinal, followup
            ordinal += 1
            phase_name = phase.lower()
            directory = attempt / f"{ordinal:03d}_{phase_name}"
            if phase == "MECHANISM_CRITIC":
                if routing is None or not routing.get("mechanism_ref"):
                    raise ValueError("mechanism review requires the submitted mechanism")
                cited = cited_manuscripts(root, routing["mechanism_ref"], manuscripts)
                assembly = directory / "prompt_assembly.json"
                if cited and assembly.is_file():
                    frozen = json.loads(assembly.read_text())["phase_inputs"]["input_refs"]["EVIDENCE"]
                    cited = [ref for ref in cited if ref in frozen]
                inputs["EVIDENCE"] = list(dict.fromkeys((*inputs["EVIDENCE"], *cited)))
            task = render_prompt_template(f"rci/{phase_name}/task.md", workdir=root)
            phase_options = {}
            if compact and ordinal == 1 and research_operation == "NEW_PROBLEM":
                policy_path = root / work_ref(root, "state/research_execution_policy.json")
                policy = json.loads(policy_path.read_text()) if policy_path.is_file() else {}
                if policy.get("mode") == "research" and policy.get("rci_exploration_seconds"):
                    phase_options["exploration_seconds"] = policy["rci_exploration_seconds"]
            reviewed_step = followup if phase in AUTHORS else None
            if phase in AUTHORS and not reviewed_step:
                task += f"\n\nAssigned research objective: {task_brief}"
            if reviewed_step:
                # The review identifies precisely one decision or repair. Keep the
                # assigned sources and the reviewed version accessible to its author.
                inputs["EVIDENCE"] = [reviewed_step["review_ref"]]
                if phase == "MECHANISM_EXPLORER":
                    inputs["MECHANISM"] = [reviewed_step["reviewed_mechanism_ref"]]
                task += "\n\n" + render_prompt_template(
                    "rci/shared/review_work_order.md",
                    workdir=root,
                    review=reviewed_step["review_ref"],
                    mechanism=reviewed_step["reviewed_mechanism_ref"],
                    assignment=reviewed_step.get("next_step") or "Address the decision in the review.",
                )
                followup = None
            result = runner.run(
                phase=phase,
                workdir=root,
                call_dir=directory,
                target_contract_id=target_contract_id,
                input_refs=inputs,
                prompt_seed=task,
                round_index=round_index,
                allowed_actions=actions,
                routing_context=routing,
                **phase_options,
            )
            published.extend(result.artifact_refs)
            payload = result.payload
            if phase in AUTHORS and (progress := author_progress(payload.get("progress"))):
                progress_by_ref[payload["change_ref"]] = progress
            originals = payload.get("manuscript_refs", ())
            for ref in originals:
                manuscripts[ref] = payload.get("dependency_refs", [])
            if reviewed_step:
                critic_derivations[payload["change_ref"]] = [reviewed_step["review_ref"]]
            if phase in AUTHORS and not compact:
                reviews = list(
                    dict.fromkeys(
                        ref
                        for ref in (*source_refs, *evidence)
                        if is_rci_critic_material(ref)
                    )
                )
                if reviews:
                    mechanism = (
                        payload.get("mechanism_ref")
                        if phase == "MECHANISM_EXPLORER"
                        else None
                    )
                    for ref in (payload["change_ref"], mechanism, *originals):
                        if ref:
                            critic_derivations[ref] = reviews
            return payload

        def submit_originals(payload):
            nonlocal manuscripts
            originals = payload.get("manuscript_refs", ())
            if not compact or not originals or payload["action"] not in {"HANDOFF", "SUBMIT_MECHANISM"}:
                return False
            # Retain cited earlier drafts without nominating unrelated exploration.
            graph = {}
            pending = list(originals)
            while pending:
                ref = pending.pop(0)
                if ref not in graph:
                    graph[ref] = cited_manuscripts(root, ref, manuscripts, declared=manuscripts[ref])
                    pending.extend(graph[ref])
            try:
                ordered = tuple(TopologicalSorter(graph).static_order())
            except CycleError:
                return False  # The mutually dependent argument needs interpretation.
            manuscripts = {ref: manuscripts[ref] for ref in ordered}
            return True

        anchor = {"TARGET_ANCHOR": target_anchor_ref, "WORK_ITEM": work_item_ref}

        def research_inputs():
            return {
                **anchor,
                "CANDIDATE": candidate,
                "SOURCE": source_refs,
                "EVIDENCE": evidence,
            }

        critic_actions = ("LOCAL_REPAIR", "ROUTE_DECISION", "HANDOFF") if compact else ()

        def review_mechanism(ref, *, previous=""):
            nonlocal followup, handoff_note
            identity = (candidate, mechanisms[ref])
            previous_gaps = sorted(gap for key, gap in repaired if key == identity)
            review = call(
                "MECHANISM_CRITIC",
                {
                    **research_inputs(),
                    "MECHANISM": ref,
                    "PREVIOUS_MECHANISM": previous,
                    "RELATED_MECHANISM": [item for item in mechanisms if item != ref],
                },
                actions=critic_actions,
                routing={
                    "candidate_ref": candidate,
                    "mechanism_ref": ref,
                    **({"previous_local_gaps": previous_gaps} if compact else {}),
                },
            )
            evidence.append(review["review_ref"])
            action = review.get("action", "ROUTE_DECISION")
            if compact:
                # The review is a research lead for exactly this mechanism version.
                critic_derivations.setdefault(ref, []).append(review["review_ref"])
                author_change = str(Path(ref).with_name("change.md"))
                if author_change in published:
                    critic_derivations[author_change] = list(critic_derivations[ref])
                followup = review
            if action == "LOCAL_REPAIR":
                key = (identity, review["gap_id"].strip().casefold())
                if key not in repaired:
                    repaired.add(key)
                elif compact:
                    handoff_note = f"Unresolved local step: {review['gap_id']}."
                    return "HANDOFF"
                else:
                    return "ROUTE_DECISION"
            if action == "HANDOFF":
                handoff_note = review["next_step"].strip()
            return action

        status = "HANDOFF"
        reason = "research_handoff"
        failure = {}
        try:
            while True:
                if next_phase == "MECHANISM_EXPLORER":
                    proposal = call(
                        next_phase,
                        {
                            **research_inputs(),
                            "MECHANISM": tuple(mechanisms),
                            "BASE_MECHANISM": base,
                        },
                        routing={
                            "candidate_ref": candidate,
                            "base_mechanism_ref": base,
                            "mechanism_ids": mechanisms,
                        },
                    )
                    evidence.append(proposal["change_ref"])
                    if submit_originals(proposal):
                        reason = "independent_review"
                        break
                    if proposal["action"] in {"HANDOFF", "CLAIM_RESOLVED"}:
                        if proposal["action"] == "CLAIM_RESOLVED":
                            reason = "candidate_resolution"
                        break
                    if proposal["action"] in {"PROPOSE_MECHANISM", "SUBMIT_MECHANISM"}:
                        ref = proposal["mechanism_ref"]
                        identity = proposal["mechanism_id"]
                        mechanisms = {
                            item: value
                            for item, value in mechanisms.items()
                            if value != identity
                        }
                        mechanisms[ref] = identity
                        review_action = review_mechanism(
                            ref, previous=proposal.get("base_mechanism_ref", "")
                        )
                        if review_action == "HANDOFF":
                            break
                        if review_action == "LOCAL_REPAIR":
                            base = ref
                            continue
                    next_phase = "CONJECTURE_EXPLORER"
                    base = ""
                    continue

                actions = PHASE_ACTIONS[next_phase]
                if not candidate:
                    actions = ("PROPOSE_CONJECTURE", "HANDOFF")
                elif not mechanisms:
                    actions = tuple(
                        action for action in actions if action != "REVIEW_MECHANISM"
                    )
                decision = call(
                    next_phase,
                    {
                        **research_inputs(),
                        "MECHANISM": tuple(mechanisms),
                        "RELATED_CANDIDATE": alternatives,
                        "DRAFT_CANDIDATE": draft,
                    },
                    actions=actions,
                )
                evidence.append(decision["change_ref"])
                action = decision["action"]
                if submit_originals(decision):
                    reason = "independent_review"
                    break
                if action == "HANDOFF":
                    break
                if action == "PROPOSE_CONJECTURE":
                    draft = decision["candidate_ref"]
                    related = tuple(
                        dict.fromkeys(ref for ref in (*alternatives, candidate) if ref)
                    )
                    review = call(
                        "CANDIDATE_CRITIC",
                        {
                            **anchor,
                            "CANDIDATE": draft,
                            "RELATED_CANDIDATE": related,
                            "SOURCE": independent_source_refs,
                        },
                        routing={"candidate_ref": draft},
                    )
                    evidence.append(review["review_ref"])
                    if review["action"] == "ACCEPT":
                        critic_derivations[draft] = [review["review_ref"]]
                    if review["action"] in {"ACCEPT", "REUSE"}:
                        selected = (
                            review["existing_candidate_ref"]
                            if review["action"] == "REUSE"
                            else draft
                        )
                        if candidate and candidate != selected:
                            alternatives.append(candidate)
                        candidate = selected
                        draft = ""
                        next_phase = "MECHANISM_EXPLORER"
                elif action == "EXPLORE_MECHANISM":
                    base = decision.get("mechanism_ref", "")
                    next_phase = "MECHANISM_EXPLORER"
                elif action == "REVIEW_MECHANISM":
                    ref = decision["mechanism_ref"]
                    review_action = review_mechanism(ref)
                    if review_action == "HANDOFF":
                        break
                    base = ref if review_action == "LOCAL_REPAIR" else ""
                    if base:
                        next_phase = "MECHANISM_EXPLORER"
                else:
                    phase = (
                        "BLIND_PROVER_PROBE"
                        if action == "PROBE_PROOF"
                        else "REFUTE_PROVER_PROBE"
                    )
                    probe = call(phase, {"PROBE_TASK": decision["probe_task_ref"]})
                    evidence.append(probe["review_ref"])
        except RciBudgetExhausted as exc:
            reason = str(exc)
            if exc.lead_ref:
                evidence.append(exc.lead_ref)
                published.append(exc.lead_ref)
        except RciPhaseError as exc:
            reason = exc.reason_code or "rci_interface_failed"
            if reason not in {"required_input_missing", "required_input_file_missing"}:
                status = "INTERFACE_FAILED"
            failure = {
                "phase": exc.phase,
                "message": str(exc),
                "diagnostics": exc.diagnostics,
            }

        outcome = attempt / "outcome.json"
        _write_json_atomic(
            outcome,
            {
                "outcome": status,
                "reason": reason,
                "candidate_ref": candidate,
                "evidence_refs": evidence,
                "published_refs": list(dict.fromkeys(published)),
                "manuscript_refs": list(manuscripts),
                "manuscript_dependencies": manuscripts,
                "critic_derivations": critic_derivations,
                "failure": failure,
                **({"progress_by_ref": progress_by_ref} if progress_by_ref else {}),
                **({"handoff_note": handoff_note} if handoff_note else {}),
            },
        )
