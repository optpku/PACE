"""Reporter handoffs and post-review editing have separate, non-authoritative receipts."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from pace.agents.director.context import task_context
from pace.artifacts.research_delivery import (
    project_reporter_delivery, restore_reporter_delivery, save_reporter_delivery,
)
from pace.artifacts.workspace import (
    _write_json_atomic,
    is_rci_critic_material,
    work_ref,
)
from pace.contracts.host import candidate_review
from pace.contracts.research.memory import (
    OUTCOMES,
    application_source_error,
    binding,
    check_binding,
    digest,
    prepare_delta_payload,
    read_json,
)
from pace.contracts.research.progress import author_progress
from pace.runtime.json_values import as_dict
from pace.runtime.prompts import (
    render_prompt_template, reporter_reads_originals, research_graph_mode,
    standard_research, standard_workflow,
)
from pace.runtime.schema import closed_object
from pace.runtime.semantic import (
    SemanticCallSpec,
    SemanticRepresentationFailure,
    StructuredSemanticResult,
    semantic_call,
    validate_semantic_payload,
)


def _application_scope(request):
    return request["review_obligation_ids"] if request.get("schema_version") == "research_reporter_request/v3" else request["obligation_ids"]


def reporter_schema(request=None):
    text = {"type": "string"}
    refs = {"type": "array", "items": text}
    obligation_ids = refs
    if request is not None and "obligation_ids" in request:
        assigned = request["obligation_ids"]
        obligation_ids = {**refs, "maxItems": len(assigned)}
        if assigned:
            # Gateways may only accept scalar enum values in tool schemas.
            # The host validates the exact ordered list after submission.
            obligation_ids.update(
                items={**text, "enum": list(dict.fromkeys(assigned))},
                minItems=len(assigned),
            )

    def reference(allowed, *, optional=False):
        field: dict[str, Any] = {
            "type": "string",
            "description": "One exact workspace-relative file path. No section numbers, Markdown, commentary or multiple paths.",
        }
        if request is not None and (allowed or optional):
            field["enum"] = list(dict.fromkeys([*allowed, *([""] if optional else [])]))
        return field

    originals = (request or {}).get("original_refs", [])
    arguments = (
        [request["candidate_ref"]]
        if request is not None and request.get("candidate_ref")
        else (request or {}).get(
            "manuscript_refs", [r for r in originals if Path(r).suffix == ".md"]
        )
    )
    arguments = [ref for ref in arguments if not application_source_error(ref)]
    compact = (request or {}).get("schema_version") == "research_reporter_request/v3"
    dependencies = [
        row["ref"]
        for row in (request or {}).get("bindings", [])
        if not application_source_error(row["ref"], commissioned=compact)
        and not (compact and request and request.get("candidate_ref")
                 and Path(row["ref"]).parent == Path(request["candidate_ref"]).parent / "verification")
    ]
    application = closed_object(
        {
            "id": text,
            "obligation_id": (
                {**text, "enum": _application_scope(request)}
                if request and request.get("obligation_ids") and _application_scope(request)
                else text
            ),
            "argument_ref": reference(arguments),
            "premise_refs": {"type": "array", "items": reference(dependencies)},
        }
    )
    delta = closed_object(
        {
            "schema_version": {"type": "string", "enum": ["research_delta/v1"]},
            "obligation_ids": obligation_ids,
            "branch_id": (
                {**text, "enum": [request["branch_id"]]}
                if request is not None and "branch_id" in request
                else text
            ),
            "change_ref": reference(
                [request["candidate_ref"]]
                if request and request.get("candidate_ref")
                else originals
            ),
            "applications": {"type": "array", "items": application},
            "attempt": closed_object(
                {
                    "outcome": {"type": "string", "enum": sorted(OUTCOMES)},
                    "obstacle_ref": reference(originals, optional=True),
                    "reopen_condition_ref": reference(originals, optional=True),
                }
            ),
        }
    )
    if request is not None and (
        not arguments or request.get("execution_mode") == "proof"
        or (compact and not _application_scope(request))
    ):
        delta["properties"]["applications"]["maxItems"] = 0
        delta["properties"]["attempt"]["properties"]["outcome"]["enum"] = sorted(
            OUTCOMES - {"APPLICATION_PROPOSED"}
        )
    nominations = [
        ref
        for ref in (request or {}).get("manuscript_refs", originals)
        if Path(ref).suffix == ".md" and not is_rci_critic_material(ref)
    ]
    findings = {"type": "array", "items": reference(nominations)}
    if request is not None:
        if not dependencies:
            application["properties"]["premise_refs"]["maxItems"] = 0
        if (
            not nominations
            or request.get("candidate_ref")
            or request.get("execution_mode") == "proof"
        ):
            findings["maxItems"] = 0
    schema = closed_object({"summary": text, "delta": delta, "finding_refs": findings})
    # Nomination is optional when this handoff has no standalone result.
    schema["required"].remove("finding_refs")
    if compact:
        for key in ("schema_version", "branch_id", "obligation_ids"):
            del delta["properties"][key]
            delta["required"].remove(key)
        if request.get("default_change_ref"):
            del delta["properties"]["change_ref"]
            delta["required"].remove("change_ref")
        delta["required"].remove("applications")
        attempt = delta["properties"]["attempt"]
        attempt["required"] = ["outcome"]
        for key in ("obstacle_ref", "reopen_condition_ref"):
            attempt["properties"][key] = {
                **reference(["@change", *originals]),
                "description": "Use @change for the current original, or select another cited file. Omit when absent.",
            }
        del application["properties"]["id"]
        application["required"].remove("id")
        if request.get("author_submitted"):
            findings["maxItems"] = 0
        if request.get("author_submitted") or request.get("interpret_originals"):
            attempt["properties"]["outcome"]["enum"].append("MANUSCRIPT_DELIVERED")
    return schema


def _number_applications(rows):
    """Use the mathematical inputs as identity, irrespective of premise order."""
    numbered = {}
    for row in rows:
        ident = digest([row["obligation_id"], row["argument_ref"], sorted(row["premise_refs"])])
        numbered.setdefault(ident, {**row, "id": ident})
    return list(numbered.values())


def _committed_payload(payload, request):
    """Fill deterministic work-order fields only after validating the wire receipt."""
    if request.get("schema_version") != "research_reporter_request/v3":
        return payload
    delta = payload["delta"]
    change = request.get("default_change_ref") or delta["change_ref"]
    attempt = delta["attempt"]
    nominations = list(request["manuscript_refs"] if request.get("author_submitted") else ())
    nominations.extend(payload.get("finding_refs", ()))
    if request.get("addendum_ref") == change and attempt["outcome"] in {"LOCAL_RESULT", "APPLICATION_PROPOSED"}:
        nominations.append(change)
    return {
        "summary": payload["summary"],
        "delta": {
            "schema_version": "research_delta/v1",
            **({"branch_id": request["branch_id"]} if "branch_id" in request else {}),
            "obligation_ids": request["obligation_ids"],
            "change_ref": change,
            "applications": _number_applications([*request.get("bound_applications", ()), *delta.get("applications", [])]),
            "attempt": {
                "outcome": "APPLICATION_PROPOSED" if request.get("bound_applications") else attempt["outcome"],
                **{
                    key: change if attempt.get(key) == "@change" else attempt.get(key, "")
                    for key in ("obstacle_ref", "reopen_condition_ref")
                },
            },
        },
        "finding_refs": list(dict.fromkeys(nominations)),
    }


def _saved_response(root, folder):
    """Reuse a delivered receipt even if validation or the process stopped afterwards."""
    from pace.artifacts.events import read_events

    latest = None
    for event in reversed(read_events(root)):
        if (
            event.get("event_kind") != "SEMANTIC_CALL_STARTED"
            or event.get("role") != "RESEARCH_REPORTER"
        ):
            continue
        record_ref = event.get("call_ref", "")
        if not record_ref or Path(record_ref).parent.parent != folder / "calls":
            continue
        record = json.loads((root / record_ref).read_text())
        # A finished representation failure may have a response that isn't JSON.
        response_ref = record.get("response_ref")
        if (
            record.get("status") == "REPRESENTATION_FAILED"
            and response_ref
            and (root / response_ref).is_file()
        ):
            trace = (root / record_ref).with_name("interface_result.json")
            if trace.is_file():
                payload = json.loads(trace.read_text())["payload"]
                if latest is None:
                    latest = (response_ref, payload)
                if record.get("stage") == f"research_reporter_{folder.name}":
                    return (*latest, payload)
                continue
        # Transport records may not yet have their semantic response_ref committed.
        for response in sorted(
            (root / record_ref).parent.glob("attempts/*/response.txt"), reverse=True
        ):
            try:
                payload = json.loads(response.read_text())
            except (ValueError, OSError):
                continue
            if latest is None:
                latest = (response.relative_to(root).as_posix(), payload)
            if record.get("stage") == f"research_reporter_{folder.name}":
                return (*latest, payload)
            break
    return (*latest, {}) if latest else None


def _preserves_reported_content(
    original: dict, repaired: dict, request: dict, *, applications_forbidden: bool
) -> bool:
    summary = original.get("summary")
    if isinstance(summary, str) and summary.strip() and repaired["summary"] != summary:
        return False
    if request.get("schema_version") == "research_reporter_request/v3":
        refs = original.get("finding_refs", [])
        if isinstance(refs, list):
            allowed = set(request.get("manuscript_refs", request["original_refs"]))
            fixed_refs = {ref for ref in refs if isinstance(ref, str) and ref in allowed}
            if not fixed_refs.issubset(repaired.get("finding_refs", [])) or len(repaired.get("finding_refs", [])) > len(refs):
                return False
    delta = original.get("delta")
    if not isinstance(delta, dict):
        return True
    repaired_delta = repaired["delta"]
    attempt = delta.get("attempt")
    outcome = as_dict(attempt).get("outcome")
    applications = delta.get("applications")
    fixed = []
    seen = set()
    compact = request.get("schema_version") == "research_reporter_request/v3"
    unresolved = request.get("unresolved_uses", ())
    if not applications_forbidden and isinstance(applications, list):
        for row in applications:
            row = as_dict(row)
            identity = row.get("id")
            obligation = row.get("obligation_id")
            anchor = {}
            if obligation in _application_scope(request):
                anchor["obligation_id"] = obligation
            if compact:
                if not anchor:
                    continue  # Out-of-scope proposals can be removed in a correction.
                if row.get("argument_ref") in request.get("manuscript_refs", request["original_refs"]):
                    anchor["argument_ref"] = row["argument_ref"]
                allowed = {r["ref"] for r in request["bindings"] if not application_source_error(r["ref"], commissioned=True)}
                premises = row.get("premise_refs")
                if isinstance(premises, list) and all(isinstance(p, str) and p in allowed for p in premises):
                    requested = [r for r in unresolved if r["obligation_id"] == obligation]
                    if not requested or any("premise_refs" not in r or set(premises) == set(r["premise_refs"]) for r in requested):
                        anchor["premise_refs"] = set(premises)
            elif isinstance(identity, str) and identity.strip() and identity not in seen:
                anchor["id"] = identity
                seen.add(identity)
            if anchor:
                fixed.append(anchor)
    if (
        isinstance(outcome, str)
        and outcome in OUTCOMES
        and not (
            outcome == "APPLICATION_PROPOSED"
            and isinstance(applications, list)
            and not fixed
        )
        and not (applications_forbidden and outcome == "APPLICATION_PROPOSED")
        and repaired_delta["attempt"]["outcome"] != outcome
    ):
        return False
    if applications_forbidden or not isinstance(applications, list):
        return True
    repaired_applications = repaired_delta.get("applications", [])
    return len(fixed) == len(repaired_applications) and all(
        all((set(new[field]) if field == "premise_refs" else new[field]) == value for field, value in anchor.items())
        for anchor, new in zip(fixed, repaired_applications)
    )


def _restore_reported_summary(original, payload):
    """Keep a valid original summary while correcting the receipt's structure."""
    summary = as_dict(original).get("summary")
    if isinstance(summary, str) and summary.strip() and isinstance(payload, dict):
        return {**payload, "summary": summary}
    return payload


def _receipt_diagnostics(payload, schema, obligation_ids):
    errors = validate_semantic_payload(payload, schema)
    value = as_dict(payload)
    delta = as_dict(value.get("delta"))

    def error(pointer, message):
        if not any(row["json_pointer"] == pointer for row in errors):
            errors.append(
                {
                    "reason_code": "reporter_receipt_invalid",
                    "json_pointer": pointer,
                    "message": message,
                }
            )

    summary = value.get("summary")
    if isinstance(summary, str) and not summary.strip():
        error("/summary", "A nonblank progress summary is required.")
    applications = delta.get("applications", [])
    if not isinstance(applications, list):
        return errors
    if (
        not applications
        and as_dict(delta.get("attempt")).get("outcome") == "APPLICATION_PROPOSED"
    ):
        error(
            "/delta/attempt/outcome",
            "APPLICATION_PROPOSED requires an application in this receipt.",
        )
    needs_id = "id" in schema["properties"]["delta"]["properties"]["applications"]["items"]["properties"]
    seen = set()
    for index, row in enumerate(applications):
        row = as_dict(row)
        pointer = f"/delta/applications/{index}"
        identity = row.get("id")
        has_id = (
            isinstance(identity, str)
            and bool(identity.strip())
            and identity not in seen
        )
        if has_id:
            seen.add(identity)
        if needs_id and not has_id and row.get("obligation_id") not in obligation_ids:
            error(
                pointer,
                "Omit this proposal: it has neither a usable identity nor an assigned obligation.",
            )
        elif needs_id and not has_id:
            error(pointer + "/id", "Use a unique nonblank application identity.")
        premises = row.get("premise_refs")
        if isinstance(premises, list) and all(isinstance(ref, str) for ref in premises):
            if len(premises) != len(set(premises)):
                error(pointer + "/premise_refs", "List each premise once.")
    return errors


def _submitted_originals(result, folder):
    """Eligible mathematical manuscripts for both commissioned and Reporter-selected uses."""
    main = result["deliverable_ref"]
    published = set(result.get("published_refs", ()))
    refs = list(result.get("manuscript_refs", ()))
    if result["agent_id"] == "prover":
        refs = [main]
    elif result["agent_id"] == "research":
        refs = [main, *refs, *(r for r in result.get("published_refs", ()) if Path(r).parent == folder / "findings")]
    return [r for r in dict.fromkeys(refs) if (r == main or r in published)
            and Path(r).is_relative_to(folder) and Path(r).suffix == ".md" and not application_source_error(r)]


def _bound_uses(context, route, result, originals):
    """Match commissioned checks only to the exact original and frozen premises."""
    known = {row["ref"] for row in context["bindings"]}
    rows, unresolved = [], []
    for use in route.get("review_uses", ()):
        ident, refs = use["obligation_id"], use.get("premise_refs")
        if result["agent_id"] == "prover" and ident == "target":
            continue  # The bound Auditor and Kernel verdict owns the root.
        if ident not in route["review_obligation_ids"] or any(ref not in known or application_source_error(ref, commissioned=True) for ref in refs or ()):
            raise ValueError("Requested use differs from its frozen scope or premises")
        if refs is None:
            unresolved.append(use)
            continue
        matches = originals
        declared = result.get("manuscript_dependencies", {})
        if len(matches) > 1 or any(ref in declared for ref in matches):
            matches = [ref for ref in originals if ref in declared and set(declared[ref]) == set(refs)]
        if len(matches) != 1:
            unresolved.append(use)
            continue
        rows.append({"obligation_id": ident, "argument_ref": matches[0], "premise_refs": refs})
    return _number_applications(rows), unresolved


def _candidate_progress(root, result_ref, context, route, original, applications, unresolved):
    """Record the bound verdict, or send a separate eligible use to Reporter."""
    folder = Path(result_ref).parent
    envelope_ref = str(folder / "verification/verification.json")
    verification = candidate_review(root, result_ref)
    from pace.contracts.proof.binding import resolve_verification

    verified = resolve_verification(
        root, verification, candidate_ref=original,
        target_contract_id=read_json(root, work_ref(root, "input/target_contract.json"))["contract_id"],
    )
    requested = [row["obligation_id"] for row in route["review_uses"]] if route.get("review_uses") else route["review_obligation_ids"]
    if verified["status"] == "PASS" and (unresolved or (any(o != "target" for o in requested) and not applications)):
        return None  # A separate proposed use still needs interpretation.
    passed = verified["status"] == "PASS"
    coverage = "covers the full target" if verified["auditor"].get("target_complete") else "has partial target coverage"
    summary = (f"The independently accepted manuscript {coverage}." if passed else
               "The candidate needs repair. See the independent review for the outstanding issue.")
    location = verified["kernel"].get("proof_location")
    if isinstance(location, str) and location.strip():
        summary += " " + location
    summary += " [Independent review](verification/verification_report.json)."
    return _save_direct_progress(root, result_ref, context, original,
        "LOCAL_RESULT" if passed else "NOT_ESTABLISHED", summary, [], [envelope_ref,
        verification["verification_ref"], verification["verification_binding_ref"]],
        applications=applications if passed else (), producer="review")


def _direct_progress(root, result_ref, result, context, route, applications, unresolved, *, interpret=False):
    """Record one unambiguous author handoff through the usual memory receipt."""
    folder = Path(result_ref).parent
    original = result["deliverable_ref"]

    def supplied_progress(ref):
        progress = author_progress(result.get("progress_by_ref", {}).get(ref))
        if progress and progress.get("reopen_condition"):
            progress["summary"] += "\n\nReopen when " + progress["reopen_condition"]
        return progress

    handoff_note = ""
    sources = []
    if result["agent_id"] == "prover":
        return _candidate_progress(root, result_ref, context, route, original, applications, unresolved)
    if result["agent_id"] == "rci" and result.get("reason_code") == "RCI_EXPLORATION_BUDGET_EXHAUSTED":
        # The time allowance changes scheduling only. The handoff links any
        # completed lead; an unsubmitted draft cannot fulfill a commissioned use.
        return _save_direct_progress(
            root, result_ref, context, original, "MANUSCRIPT_DELIVERED",
            "The initial exploration reached its time allowance. The Director can resume from any saved "
            "research note with a concrete next step. Mathematical review is still open.", [], result["published_refs"],
            producer="runtime",
        )
    if unresolved:
        return None
    if result["agent_id"] == "rci" and result.get("reason_code") == "independent_review":
        refs = result["manuscript_refs"]
        if not refs or any(is_rci_critic_material(ref) or ref not in result["published_refs"]
                           or not Path(ref).is_relative_to(folder) for ref in refs):
            raise ValueError("Direct review requires this RCI assignment's submitted originals")
        eligible = route["review_obligation_ids"]
        if len(refs) > 1 and not applications:
            return None  # Reporter interprets the joint claim and its evidence.
        if eligible and not applications:
            task = read_json(root, context["assignment_ref"])
            purpose = read_json(root, task["director_decision_ref"])["next_step_kind"]
            if purpose != "LOCAL_REVIEW" and (
                purpose in {"APPLY_EXISTING", "REASSESS"} or any(o != "target" for o in eligible)
            ):
                return None
        # Nomination survives interpretation, including an inconclusive report.
        progress = supplied_progress(refs[0]) if len(refs) == 1 else None
        if interpret and not progress:
            return None
        return _save_direct_progress(
            root, result_ref, context, refs[-1],
            progress["outcome"] if progress else "MANUSCRIPT_DELIVERED",
            progress["summary"] if progress else "RCI submitted the original material for independent review.",
            refs, refs, applications=applications, reopen=not interpret or bool(progress and progress.get("reopen_condition")),
        )
    if applications:
        if result["agent_id"] != "research":
            original = applications[0]["argument_ref"]
        progress = supplied_progress(original) if "scope" in context else None
        if interpret and (not progress or len(_submitted_originals(result, folder)) > 1):
            return None
        return _save_direct_progress(
            root, result_ref, context, original, progress["outcome"] if progress else "APPLICATION_PROPOSED",
            progress["summary"] if progress else "The assigned use is queued for independent review.",
            [original] if context.get("strengthening_base") else [], sources, applications=applications,
            reopen=bool(progress and progress.get("reopen_condition")),
        )
    single_research = result["agent_id"] == "research" and (
        context.get("direct_progress") or not route["review_obligation_ids"]
    )
    if not context.get("direct_progress") and not single_research:
        return None
    if result["agent_id"] == "rci":
        if result.get("manuscript_refs"):
            return None  # A submitted mechanism or several candidates need selection.
        outcome_ref = next((r for r in result.get("published_refs", ())
                            if Path(r).match("rci/attempt_*/outcome.json")), None)
        if not outcome_ref:
            return None
        outcome = read_json(root, outcome_ref)
        authors = list(dict.fromkeys(r for r in outcome["evidence_refs"] if not is_rci_critic_material(r)))
        if outcome["outcome"] != "HANDOFF" or outcome["reason"] != "research_handoff" or len(authors) != 1:
            return None
        original = authors[0]
        if original not in result["published_refs"] or not Path(original).is_relative_to(folder):
            return None
        sources.append(outcome_ref)
        handoff_note = outcome.get("handoff_note", "").strip()
    elif result["agent_id"] != "research" or set(result.get("manuscript_refs", ())) - {original} or any(
        Path(r).parent == folder / "findings" for r in result.get("published_refs", ())
    ):
        return None
    progress = supplied_progress(original)
    if progress:
        outcome, summary = progress["outcome"], progress["summary"]
    elif interpret:
        return None
    else:  # Frozen v5 assignment
        outcome = "MANUSCRIPT_DELIVERED"
        summary = "The author delivered the assigned manuscript without a separate progress claim."
    nominations = []
    if context.get("strengthening_base") and outcome in {"LOCAL_RESULT", "MANUSCRIPT_DELIVERED"}:
        nominations.append(original)
    if handoff_note:
        summary += "\n\nRCI next step: " + handoff_note
    return _save_direct_progress(root, result_ref, context, original, outcome, summary, nominations, sources,
                                 reopen=not interpret or bool(progress and progress.get("reopen_condition")))


def _save_direct_progress(root, result_ref, context, original, outcome, summary, nominations, sources, *,
                          applications=(), producer="author", reopen=False):
    folder = Path(result_ref).parent
    obstacle = original if outcome == "METHOD_OBSTRUCTION" else ""
    if applications:
        outcome = "APPLICATION_PROPOSED"
        sources = [*sources, *(r for app in applications for r in (app["argument_ref"], *app["premise_refs"]))]
    delta = {
        "schema_version": "research_delta/v1", "obligation_ids": context["obligation_ids"],
        **({"branch_id": context["branch_id"]} if "branch_id" in context else {}), "change_ref": original, "applications": list(applications),
        "attempt": {"outcome": outcome, "obstacle_ref": obstacle, "reopen_condition_ref": obstacle if reopen else ""},
    }
    if "branch_id" in delta:
        summary += f"\n\nOriginal: [{Path(original).name}]({os.path.relpath(original, folder)})."
    payload = {"summary": summary, "delta": delta, "finding_refs": list(nominations)}
    if applications:
        frozen = context.get("scope") or read_json(root, context["route_context"]["ref"])
        prepare_delta_payload(root, delta, {row["id"]: row for row in frozen["obligations"]},
                              local_result_ref=result_ref)
    saved = {"schema_version": "research_reporter/v1", "producer": producer,
             "authority": "SEARCH_CONTEXT_ONLY", "result_ref": result_ref, "payload": payload,
             "bindings": [binding(root, r) for r in dict.fromkeys((result_ref, str(folder / "assignment/context.json"), *sources, original))]}
    save_reporter_delivery(root, saved)
    project_reporter_delivery(root, folder, saved)
    return saved


def run_research_reporter(*, llm, workdir: Path, result_ref: str) -> dict | None:
    root = Path(workdir)
    result = read_json(root, result_ref)
    if result.get("status") != "SUCCEEDED" or result["agent_id"] not in {
        "research",
        "prover",
        "rci",
    }:
        return None
    folder = Path(result_ref).parent
    receipt_ref = str(folder / "reporter_result.json")
    if (root / receipt_ref).is_file():
        return restore_reporter_delivery(root, result_ref)
    context = task_context(root, result["deliverable_ref"])
    if not context:
        raise ValueError(
            "Reporter requires the saved task context; do not reconstruct it from the current route"
        )
    request_ref = str(folder / "reporter_request.json")
    compact = standard_research(root)
    structured = compact or research_graph_mode(root) == "planner"
    version = "research_reporter_request/v3" if structured else "research_reporter_request/v1"
    route = context.get("scope") or read_json(root, context["route_context"]["ref"])
    # Older frozen work orders did not commission scoped standard reviews.
    # Preserve their inputs; no absent review field can authorize a new use.
    route = {**route, "review_obligation_ids": route.get("review_obligation_ids", [])}
    if not (root / request_ref).is_file():
        submitted, applications, unresolved = [], [], []
        interpret = compact and "scope" in context and reporter_reads_originals(root) and result["agent_id"] != "prover"
        if structured:
            submitted = _submitted_originals(result, folder)
        if compact:
            applications, unresolved = _bound_uses(context, route, result, submitted)
            direct = _direct_progress(root, result_ref, result, context, route, applications, unresolved,
                                      interpret=interpret)
            if direct is not None:
                return direct
        # Read this handoff and its direct dependencies, not the complete historical archive.
        originals = [result["deliverable_ref"], *result.get("published_refs", ())]
        originals = list(
            dict.fromkeys(
                r
                for r in originals
                if (root / r).is_file()
                and Path(r).is_relative_to(folder)
                and not is_rci_critic_material(r)
            )
        )
        mode = read_json(root, work_ref(root, "state/research_execution_policy.json")).get("mode", "research")
        required = originals
        if result["agent_id"] == "rci":
            required = [
                r
                for r in originals
                if r == result["deliverable_ref"]
                or Path(r).name in {"change.md", "outcome.json"}
                or r in result.get("manuscript_refs", ())
            ]
        evidence = [
            ref
            for manuscript in result.get("manuscript_refs", ())
            for ref in result.get("manuscript_dependencies", {}).get(manuscript, ())
            if not is_rci_critic_material(ref)
        ]

        task_inputs = context["required_refs"]
        optional = list(context["archive_refs"])
        focused = standard_workflow(root)
        route_ref = context.get("route_context", {}).get("ref")
        if focused:
            # Frozen aliases preserve the exact statement/scope dispatched to the author.
            scopes = {
                r[key]
                for r in route["obligations"]
                for key in ("statement_ref", "scope_ref")
                if r.get(key)
            }
            scopes.add(work_ref(root, "input/target_contract.json"))
            task_inputs = [
                row["ref"]
                for row in context["bindings"]
                if row.get("source_ref", row["ref"]) in scopes
            ]
            if context.get("assignment_ref"):
                task_inputs.append(context["assignment_ref"])
            optional.extend(context["required_refs"])
            if route_ref:
                optional.append(route_ref)
            required = [
                r
                for r in originals
                if r == result["deliverable_ref"]
                or Path(r).parent == folder / "findings"
            ]
            if result["agent_id"] == "rci":
                changes = [ref for ref in originals if Path(ref).name == "change.md"]
                if compact:
                    outcome = next((ref for ref in originals if Path(ref).match("rci/attempt_*/outcome.json")), None)
                    if outcome:
                        # A phase can bind its change directly to the manuscript it wrote.
                        changes = [ref for ref in read_json(root, outcome)["evidence_refs"] if ref in originals]
                required = [
                    result["deliverable_ref"],
                    *changes[-1:],
                    *(
                        ref
                        for ref in result.get("manuscript_refs", ())
                        if ref in originals
                    ),
                ]
        refs = list(
            dict.fromkeys(
                [
                    result_ref,
                    *required,
                    *(r for r in task_inputs if not is_rci_critic_material(r)),
                    *(() if focused else (route_ref,)),
                ]
            )
        )
        archives = list(
            dict.fromkeys(
                [
                    *(r for r in (*originals, *evidence) if r not in refs),
                    *(
                        r
                        for r in optional
                        if r not in refs and not is_rci_critic_material(r)
                    ),
                ]
            )
        )
        handoff = {}
        if structured and not compact:
            # Weak keeps full task inputs and all assigned uses eligible for detailed review.
            handoff["review_obligation_ids"] = context["obligation_ids"]
            handoff["interpret_originals"] = True
            if len(originals) == 1 or result["agent_id"] == "prover":
                handoff["default_change_ref"] = result["deliverable_ref"]
        if compact:
            if interpret:
                handoff["interpret_originals"] = True
                if len(submitted) == 1:
                    handoff["default_change_ref"] = submitted[0]
                elif not submitted and result["agent_id"] == "rci" and len(changes) == 1:
                    handoff["default_change_ref"] = changes[0]
            if unresolved:
                handoff["unresolved_uses"] = unresolved
            if unresolved or applications:
                # An already bound use is immutable. The Reporter can only supply
                # missing matches, even when it is also reading an unannotated draft.
                route["review_obligation_ids"] = list(dict.fromkeys(row["obligation_id"] for row in unresolved))
                if applications:
                    handoff["bound_applications"] = applications
            if result["agent_id"] == "rci" and result.get("reason_code") == "independent_review":
                handoff["author_submitted"] = True
            if result["agent_id"] == "prover":
                route["review_obligation_ids"] = [o for o in route["review_obligation_ids"] if o != "target"]
                envelope = candidate_review(root, result_ref)
                refs.append(envelope["verification_ref"])
                verdict = read_json(root, envelope["verification_binding_ref"])
                archives.extend((verdict["auditor_ref"], verdict["kernel_ref"]))
            if context.get("strengthening_base"):
                handoff["addendum_ref"] = result["deliverable_ref"]
            if handoff.get("addendum_ref") or result["agent_id"] == "prover" or len(originals) == 1:
                handoff["default_change_ref"] = result["deliverable_ref"]
        _write_json_atomic(
            root / request_ref,
            {
                "schema_version": version,
                **(
                    {
                        "focused": True,
                        "review_obligation_ids": route.get("review_obligation_ids", []),
                    }
                    if focused
                    else {}
                ),
                "result_ref": result_ref,
                "candidate_ref": result["deliverable_ref"]
                if result["agent_id"] == "prover"
                else "",
                "execution_mode": mode,
                **handoff,
                "obligation_ids": context["obligation_ids"],
                **({"branch_id": context["branch_id"]} if "branch_id" in context else {}),
                "original_refs": originals,
                **({"manuscript_refs": [r for r in submitted if r in originals]} if structured else
                   {"manuscript_refs": [r for r in result.get("manuscript_refs", ()) if r in originals]}
                   if "manuscript_refs" in result or result["agent_id"] == "rci" else {}),
                "required_refs": refs,
                "archive_refs": archives,
                "bindings": [
                    binding(root, r) for r in dict.fromkeys((*refs, *archives))
                ],
                "context": binding(root, str(folder / "assignment/context.json")),
            },
        )
    request = read_json(root, request_ref)
    if (request["schema_version"] != version or request["result_ref"] != result_ref
            or request["context"]["ref"] != str(folder / "assignment/context.json")):
        raise ValueError("Reporter request does not match the assigned handoff and protocol")
    frozen_bindings = {row["ref"]: row for row in request["bindings"]}
    frozen_bindings[request["context"]["ref"]] = request["context"]
    for row in frozen_bindings.values():
        check_binding(root, row)
    obligations = {row["id"]: row for row in route["obligations"]}
    schema = reporter_schema(request)
    applications = schema["properties"]["delta"]["properties"]["applications"]
    applications_forbidden = applications.get("maxItems") == 0
    original_payload = None
    accepted = None

    def validate(payload):
        # Report every invalid reference in one correction, rather than stopping
        # at the first failing filesystem lookup. Enums use the frozen manifest.
        errors = _receipt_diagnostics(payload, schema, _application_scope(request))
        if errors:
            return errors
        if isinstance(original_payload, dict) and not _preserves_reported_content(
            original_payload,
            payload,
            request,
            applications_forbidden=applications_forbidden,
        ):
            return [
                {
                    "reason_code": "reporter_repair_changed_content",
                    "json_pointer": "/",
                    "message": "Preserve the valid summary, outcome, review nominations and application identities from the original receipt.",
                }
            ]
        if remaining := request.get("unresolved_uses"):
            unbound = {row["obligation_id"] for row in remaining if "premise_refs" not in row}
            pairs = {(row["obligation_id"], tuple(sorted(row["premise_refs"]))) for row in remaining if "premise_refs" in row}
            if any(row["obligation_id"] not in unbound and (row["obligation_id"], tuple(sorted(row["premise_refs"]))) not in pairs
                   for row in payload["delta"].get("applications", [])):
                return [{"reason_code": "reporter_changed_premises", "json_pointer": "/delta/applications",
                         "message": "Match the requested obligation and premise set in unresolved_uses."}]
        payload = _committed_payload(payload, request)
        try:
            for row in frozen_bindings.values():
                check_binding(root, row)
            delta = prepare_delta_payload(
                root,
                payload["delta"],
                obligations,
                local_result_ref=result_ref,
                checked_bindings=frozen_bindings,
            )
            if (
                delta.get("branch_id") != request.get("branch_id")
                or delta["obligation_ids"] != request["obligation_ids"]
            ):
                raise ValueError("retain the assigned branch and obligation identities")
            if delta["change_ref"] not in request["original_refs"]:
                raise ValueError(
                    "change_ref must identify an original mathematical handoff"
                )
            if request["candidate_ref"] and (
                delta["change_ref"] != request["candidate_ref"]
                or any(
                    app["argument_ref"] != request["candidate_ref"]
                    for app in delta["applications"]
                )
            ):
                raise ValueError(
                    "Prover change_ref and application arguments must reference the single complete candidate"
                )
            if any(
                ref not in request.get("manuscript_refs", request["original_refs"])
                or Path(ref).suffix != ".md"
                or is_rci_critic_material(ref)
                for ref in payload.get("finding_refs", ())
            ):
                raise ValueError(
                    "finding_refs must nominate complete original mathematical manuscripts"
                )
            # Reporter must not supply an application proof in its own summary or a control file.
            for app in delta["applications"]:
                if (
                    app["argument_ref"]
                    not in request.get("manuscript_refs", request["original_refs"])
                    or Path(app["argument_ref"]).suffix != ".md"
                ):
                    raise ValueError(
                        "application argument must already exist in the mathematical handoff"
                    )
            return []
        except (ValueError, OSError, KeyError, TypeError) as exc:
            return [
                {
                    "reason_code": "reporter_receipt_invalid",
                    "json_pointer": "/delta",
                    "message": str(exc),
                }
            ]

    def accept(payload):
        # Commit before event publication. A replay only restores these exact projections.
        nonlocal accepted
        payload = _committed_payload(payload, request)
        delta = payload["delta"]
        if (
            structured
            and delta["attempt"]["outcome"] in {"NOT_ESTABLISHED", "CONTEXT_GAP", "MANUSCRIPT_DELIVERED"}
            and not delta["applications"]
            and not request.get("author_submitted")
            and delta["change_ref"] in payload.get("finding_refs", ())
        ):
            # Keep the incomplete argument as an original. Other standalone
            # manuscripts in the same handoff can still be nominated.
            payload = {
                **payload,
                "finding_refs": [
                    ref for ref in payload["finding_refs"] if ref != delta["change_ref"]
                ],
            }
        saved = {
            "schema_version": "research_reporter/v1",
            "producer": "reporter",
            "result_ref": result_ref,
            "authority": "SEARCH_CONTEXT_ONLY",
            "payload": payload,
            "bindings": [binding(root, request_ref), *frozen_bindings.values()],
        }
        save_reporter_delivery(root, saved)
        accepted = saved

    def project_accepted():
        if accepted is None:
            raise ValueError("cannot project Reporter progress without an accepted receipt")
        project_reporter_delivery(root, folder, accepted)
        return accepted

    prompt = build_prompt(workdir=root, request_ref=request_ref, request=request)
    spec = SemanticCallSpec(
        role="RESEARCH_REPORTER",
        semantic_schema=schema,
        host_schema_version="research_reporter/v1",
        authority="SEARCH_CONTEXT_ONLY",
        fatal_scope="CALL",
        validator=validate,
        normalizer=lambda payload: _restore_reported_summary(original_payload, payload),
        on_accept=accept,
        retain_schema_rejected_payload=True,
    )
    metadata = {
        "task_id": folder.name + "-reporter",
        "stage_ref": str(folder),
        "archive_refs": [
            *request["archive_refs"],
            request_ref,
            request["context"]["ref"],
        ]
        if request.get("focused")
        else request["archive_refs"],
        "output_refs": [],
        "output_dirs": [],
        "receipt_correction_owner": True,
    }
    saved = _saved_response(root, folder)
    if saved:
        raw_ref, payload, original_payload = saved
        payload = _restore_reported_summary(original_payload, payload)
        diagnostics = validate(payload)
        if not diagnostics:
            accept(payload)
            return project_accepted()
    else:
        reply = semantic_call(
            llm,
            prompt,
            workdir=root,
            call_name=f"research_reporter_{folder.name}",
            spec=spec,
            input_refs=tuple(request["required_refs"])
            if request.get("focused")
            else (request_ref, request["context"]["ref"], *request["required_refs"]),
            host_metadata=metadata,
        )
        if isinstance(reply, StructuredSemanticResult):
            return project_accepted()
        if not isinstance(reply, SemanticRepresentationFailure) or any(
            row.get("stage") == "acceptance" for row in reply.diagnostics
        ):
            raise RuntimeError(
                "Reporter interrupted; resume without repeating the mathematical author: "
                + json.dumps(list(reply.diagnostics), ensure_ascii=False)
            )
        raw_ref, payload, diagnostics = (
            reply.host["response_ref"],
            reply.payload,
            list(reply.diagnostics),
        )
        original_payload = payload
        for row in _receipt_diagnostics(payload, schema, _application_scope(request)):
            if row not in diagnostics:
                diagnostics.append(row)

    # A path correction is a control task. Supply the previous receipt, all
    # diagnostics and exact allowed paths in the schema, not the entire library.
    legacy_fields: dict[str, Any] = {} if request.get("schema_version") == "research_reporter_request/v3" else {
        "branch_id": repr(request["branch_id"]),
        "obligation_ids": repr(request["obligation_ids"]),
    }
    correction = render_prompt_template(
        "reporter/decision_correction.md" if request.get("schema_version") == "research_reporter_request/v3" else "reporter/receipt_correction.md",
        workdir=root,
        receipt_ref=raw_ref,
        **legacy_fields,
        proof_constraint=(
            "This handoff requires applications=[]. Remove any inadmissible applications "
            "and replace APPLICATION_PROPOSED with the outcome supported by the handoff. "
        )
        if applications_forbidden
        else "",
        diagnostics=json.dumps(diagnostics, ensure_ascii=False),
        original_payload=json.dumps(original_payload, ensure_ascii=False),
    )
    reply = semantic_call(
        llm,
        correction,
        workdir=root,
        call_name=f"research_reporter_{folder.name}_receipt_correction",
        spec=spec,
        input_refs=(
            raw_ref,
            request_ref,
            *(
                (result["deliverable_ref"],)
                if any(
                    row.get("json_pointer")
                    in {
                        "/",
                        "/summary",
                        "/delta",
                        "/delta/attempt",
                        "/delta/attempt/outcome",
                    }
                    for row in diagnostics
                )
                else ()
            ),
        ),
        host_metadata={
            **metadata,
            "archive_refs": [],
            "read_scope": "declared",
            "receipt_corrections": 1,
        },
    )
    if not isinstance(reply, StructuredSemanticResult):
        raise RuntimeError(
            "Reporter interrupted; resume this handoff without repeating the mathematical author: "
            + json.dumps(list(reply.diagnostics), ensure_ascii=False)
        )
    return project_accepted()


def build_instructions(
    *, workdir: Path, resources: Path, mode: str | None = None
) -> str:
    from pace.agents.prompt_composer import compose_instructions

    return (
        "For a RESULTS_LIBRARY assignment follow its editorial instructions and schema only. "
        "All progress, nomination and review instructions below apply only to handoff tasks.\n\n"
    ) + compose_instructions(
        workdir=workdir,
        role="RESEARCH_REPORTER",
        resources=resources,
        refs=(
            "reporter/decision_role.md" if mode == "research" and (resources / "reporter/decision_role.md").is_file()
            else "reporter/role.md",
            "shared/findings_identity.md",
        ),
    )


def build_prompt(*, workdir: Path, request_ref: str, request: dict) -> str:
    if request.get("schema_version") == "research_reporter_request/v3":
        prompt = render_prompt_template(
            "reporter/decision_task.md", workdir=workdir,
            eligible=", ".join(request["review_obligation_ids"]) or "(none)",
            required_refs="\n".join(f"- `{ref}`" for ref in request["required_refs"]),
            request_ref=request_ref,
        )
        if request.get("interpret_originals"):
            prompt += "\nAssigned claims: " + ", ".join(request["obligation_ids"])
            if request.get("default_change_ref"):
                prompt += "\nOriginal for this attempt: " + request["default_change_ref"]
            if request.get("bound_applications"):
                prompt += "\nAlready assigned uses are preserved automatically. Do not propose them again."
        if request.get("unresolved_uses"):
            prompt += "\nMatch each requested use to its original. Keep specified premises and identify any omitted premises: " + json.dumps(request["unresolved_uses"], ensure_ascii=False)
        return prompt
    if request.get("focused"):
        return render_prompt_template(
            "reporter/focused_task.md",
            workdir=workdir,
            mode=request["execution_mode"],
            branch=request["branch_id"],
            obligations=", ".join(request["obligation_ids"]),
            eligible=", ".join(request["review_obligation_ids"]) or "(none)",
            required_refs="\n".join(f"- `{ref}`" for ref in request["required_refs"]),
            request_ref=request_ref,
        )
    return render_prompt_template(
        "reporter/task.md",
        workdir=workdir,
        request_ref=request_ref,
        required_refs="\n".join(f"- `{ref}`" for ref in request["required_refs"]),
        archive_refs="\n".join(f"- `{ref}`" for ref in request["archive_refs"]),
    )
