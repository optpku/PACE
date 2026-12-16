"""Select and freeze task inputs; no model calls or mathematical judgments."""

from __future__ import annotations

import json
from pathlib import Path

from pace.artifacts.results import (
    FINDINGS_ARCHIVE_REF,
    FINDINGS_CATALOG_REF,
    FINDINGS_INDEX_REF,
    FINDINGS_STATE_REF,
    finding_aliases,
    relocate_links,
)
from pace.artifacts.workspace import _write_json_atomic, current_turn, work_ref
from pace.contracts.research.director_protocol import MAX_SURVEY_CALLS, ROUTE_UPDATES
from pace.contracts.research.memory import (
    application_is_approved,
    application_review_bindings,
    binding,
    bound_application_review,
    check_binding,
    check_source_ownership,
    digest,
    public_file,
    read_json,
)
from pace.runtime import research_graph
from pace.runtime.prompts import (
    rci_local_handoff_template, research_graph_mode, scope_aware_dispatch,
    standard_research, standard_workflow,
)


def graph_brief(root, index=None):
    """Bound the Director's view; full findings stay available through search_memory."""
    index = research_graph.load_index(root) if index is None else index
    data = research_graph.inspect(root, focus="*", index=index, limit=6)
    lines = []
    methods_only = research_graph_mode(root) == "methods"
    if methods_only:
        for key, node in index.get("obligations", {}).items():
            if node["kind"] == "TARGET_REQUIRED" and key != "target":
                needs = node.get("premise_groups") or []
                lines.append(f"{key} ({node['status']}) {node['statement_ref']}{node.get('statement_locator', '')}"
                             + (f" requires {needs[0]}" if needs else ""))
    # Parallel siblings count once. A new applicable argument breaks the
    # sequence. This changes the question we ask, never the dispatch policy.
    decisions = {}
    for attempt in reversed(index.get("attempts", [])):
        if not attempt.get("decision_ref"):
            continue
        key = attempt["decision_ref"]
        if key not in decisions and len(decisions) == 2:
            break
        versions = attempt.get("related_versions", {})
        decisions.setdefault(key, set()).update(
            k for k in attempt["obligation_ids"] if k in index["obligations"]
            and versions.get(k, index["obligations"][k]["version"]) == index["obligations"][k]["version"]
        )
    if len(decisions) == 2:
        repeated = set.intersection(*decisions.values())
        from pace.contracts.research.fact_status import restrictions

        held = restrictions(root)
        results = {a["result_ref"]: a.get("decision_ref") for a in index["attempts"]}
        improved = set()
        previous = set()
        for app in index["applications"].values():
            k = app["obligation_id"]
            if (k not in repeated or app["status"] not in {"APPLICABLE", "REVIEWED_AS_WHOLE"}
                    or app["obligation_version"] != index["obligations"][k]["version"] or research_graph.evidence_held(app, held)):
                continue
            use = (k, app.get("argument", {}).get("sha256") or app["argument_ref"], tuple(app.get("premise_refs", ())))
            if results.get(app["result_ref"]) in decisions:
                improved.add(use)
            else:
                previous.add(use)
        checked = research_graph.review_status(index, held)
        stalled = sorted(k for k in repeated - {use[0] for use in improved - previous}
                         if index["obligations"][k]["status"] == "OPEN" or checked.get(k) == [])
        if stalled:
            lines.append("Two successive decisions revisited " + ", ".join(stalled[:6])
                         + ". What does the next inference actually require? Compare a weaker claim or "
                         "another method from the original goal. Continue here if new evidence warrants it.")
    # Planner briefs already show the attempts with their full route context.
    for attempt in (data["recent_attempts"][:4] if methods_only else ()):
        checks = ", ".join(u["claim"] + " " + u["status"] for u in attempt["reviews"])
        for m in attempt.get("manuscripts", ()):
            lines.append(f"Original {m['original_ref']} ({m['status']}, standalone reuse "
                         f"{bool(m.get('reuse_authorized'))}) " + m.get("summary", ""))
        lines.append(", ".join(attempt["claims"]) + " (" + attempt["outcome"] + ") "
                     + (attempt["task"] + " | " if attempt.get("task") else "")
                     + attempt["summary"][:350]
                     + (" | " + attempt["original_ref"] if attempt.get("original_ref") else "")
                     + (" | " + checks if checks else ""))
    for m in data["matches"]:
        clauses = [f"{n['id']}={n['statement'][:180]}" for n in m["claims"][:6]]
        inputs = ", ".join(m["premises"])
        status = ("Objection to " if m["challenge"] else "") + m["about"]
        lines.append(f"{m['id']} ({m['role']} R{m['round']}) {status} "
                     + (f"from [{inputs}] " if inputs else "") + m["text"][:350]
                     + (" | " + " | ".join(clauses) if clauses else "")
                     + (" | challenged: " + ", ".join(m["challenged"]) if m["challenged"] else "")
                     + (" | checked uses: " + ", ".join(m["checked_inputs"]) if m["checked_inputs"] else "")
                     + (" | recheck: " + ", ".join(m["held_inputs"]) if m["held_inputs"] else ""))
    return ("\nRecent shared mathematics, for exploration only. Check new objections and alternative methods against "
            "the original target. Inspect the affected scope with search_memory(kind='graph').\n"
            + "\n".join(lines)) if lines else ""


def director_archive_refs(root: Path, *, index=None) -> tuple[str, ...]:
    """Authorize the sources named by Host navigation, without making them required reading.

    Only known Host fields grant access. Links in mathematical manuscripts do not
    expand permissions, and specialists and blind probes do not inherit this view.
    """
    refs = []
    dossier_path = root / "memory/active_problem_dossier.json"
    if dossier_path.is_file():
        dossier = json.loads(dossier_path.read_text())
        refs.extend(
            dossier.get(k, "")
            for k in ("problem_ref", "target_contract_ref", "orientation_ref", "problem_brief_ref",)
        )
    if index is None:
        index = research_graph.load_index(root)
    for obligation in index["obligations"].values():
        refs.extend((obligation["statement_ref"], obligation["scope_ref"]))
    for route in index.get("routes", {}).values():
        refs.extend((route["ref"], route.get("relations_ref", "")))
    for attempt in index["attempts"]:
        for review in attempt.get("manuscripts", []):
            refs.extend((review["original_ref"], review.get("review_ref", "")))
        refs.extend(
            (
                attempt["change_ref"],
                attempt["result_ref"],
                attempt.get("research_problem_ref", ""),
                attempt["attempt"].get("obstacle_ref", ""),
                attempt["attempt"].get("reopen_condition_ref", ""),
            )
        )
    for application in index["applications"].values():
        refs.extend(
            (
                application["argument_ref"],
                *application["premise_refs"],
                application.get("review_ref", ""),
                application.get("review_text_ref", ""),
                application.get("work_order_ref", ""),
            )
        )
    refs = tuple(dict.fromkeys(ref for ref in refs if ref))
    for ref in refs:
        public_file(root, ref)
    return refs


def director_decision_inputs(root: Path, input_refs, completed_refs=(), *, assembling=False) -> dict:
    """Select the reading list and scheduling facts for one Director call."""
    from pace.contracts.research.memory import enabled
    from pace.orchestrator.memory import RESEARCH_INDEX_REF, research_brief

    required = list(input_refs)
    input_refs = set(required)
    completed = dict.fromkeys(completed_refs)
    agents = {}
    focused = standard_workflow(root)
    index = research_graph.load_index(root)
    archives = list(director_archive_refs(root, index=index))
    expand = (
        assembling
        or focused
        and any(
            row.get("status") == "INVALIDATED"
            and row.get("obligation_version")
            == index["obligations"][row["obligation_id"]]["version"]
            for row in index["applications"].values()
        )
    )
    standard = standard_research(root)
    framing_warning = ""
    has_math_handoff = False
    recent_math_refs = []
    previous_whole_review = {}
    concurrent_reviews = set()
    survey_reports = []
    current_surveys = []
    for ref in completed:
        if Path(ref).name != "agent_result.json":
            continue
        result = read_json(root, ref)
        agents[root / ref] = result.get("agent_id")
        if result.get("status") != "SUCCEEDED":
            continue
        agent_id = result.get("agent_id")
        if standard and agent_id == "framer":
            if ref in required:
                expand = True
                required.append(result["deliverable_ref"])
                framing_warning = index.get("framing_warnings", {}).get(ref, "")
            else:
                archives.append(result["deliverable_ref"])
        if focused and ref in required and agent_id == "planner":
            expand = True
            route_ref = result["deliverable_ref"]
            public_file(root, route_ref)
            required.append(route_ref)
        if agent_id in {"research", "prover", "rci"}:
            has_math_handoff = True
            originals = [
                original for original in (result["deliverable_ref"], *result.get("manuscript_refs", ()))
                if original in completed
            ]
            if focused:
                # Keep older Reporter leads reachable after a Survey or Planner handoff.
                folder = Path(ref).parent
                progress = folder / "progress.md"
                if (root / folder / "reporter_result.json").is_file() and (root / progress).is_file():
                    archives.append(str(progress))
                archives.extend(originals)
            if ref in input_refs and agent_id in {"research", "rci"}:
                recent_math_refs.extend(originals)
        if standard and agent_id == "prover":
            receipt = str(Path(ref).parent / "verification/verification.json")
            if (root / receipt).is_file():
                previous_whole_review = {"ref": receipt, "later_material": ref in concurrent_reviews}
                archives.append(receipt)
        elif standard and agent_id in {"research", "rci", "survey"}:
            if previous_whole_review:
                previous_whole_review["later_material"] = True
            # Siblings used the same snapshot, even when Prover is listed second.
            batch = str(Path(ref).with_name("batch_result.json"))
            if (root / batch).is_file():
                concurrent_reviews.update(task["result_ref"] for task in read_json(root, batch)["tasks"])
        if agent_id != "survey":
            continue
        report = result["deliverable_ref"]
        if report not in completed:
            raise ValueError("Survey report is missing from the committed handoff")
        public_file(root, report)
        survey_reports.append(report)
        if ref in input_refs:
            current_surveys.append(report)
        folder = Path(ref).parent
        for source in result.get("published_refs", ()):
            if Path(source).is_relative_to(folder / "sources") or source in {
                str(folder / "source_manifest.json"),
                str(folder / "source_processing.json"),
            }:
                public_file(root, source)
                archives.append(source)
    if focused:
        if (root / RESEARCH_INDEX_REF).is_file():
            public_file(root, RESEARCH_INDEX_REF)
            archives.append(RESEARCH_INDEX_REF)
        navigation = {
            "memory/README.md",
            "memory/active_problem_dossier.json",
            work_ref(root, "state/director_state.json"),
        }
        if not expand and len(index["attempts"]) > 0:
            navigation.add(FINDINGS_INDEX_REF)
        archives.extend(ref for ref in required if ref in navigation)
        required = [ref for ref in required if ref not in navigation]
    latest = survey_reports[-1:] if not focused else current_surveys
    required.extend(latest)
    (required if assembling else archives).extend(recent_math_refs)
    archives.extend(ref for ref in survey_reports if ref not in latest)
    # A completed or failed Survey costs one acquisition. Transport attempts
    # within the same round share the one host receipt.
    surveys = sum(
        (agents[p] if p in agents else json.loads(p.read_text()).get("agent_id")) == "survey"
        for p in (root / work_ref(root)).glob("*/agent_result.json")
    )
    brief = research_brief(root, focused=focused, expand=expand, recent_refs=input_refs, index=index)
    graph_mode = research_graph_mode(root)
    methods_only = graph_mode == "methods"
    if framing_warning:
        brief += "\n" + framing_warning
    if standard and not methods_only and (root / FINDINGS_STATE_REF).is_file():
        # An independently reviewed supplement can change the next task before a
        # cumulative edition exists. Its receipt alone defines the scope of reuse.
        history = read_json(root, FINDINGS_STATE_REF)["publications"]
        turn = current_turn(root)
        local = [row for row in history if row["action"] == "NONE"
                 and row["turn_id"] == turn
                 and row["verification_ref"].endswith(".verification.json")]
        for row in local:
            archives.extend((row["source_ref"], row["verification_ref"]))
        if local:
            recent = []
            for row in local[-6:]:
                verdict = read_json(root, row["verification_ref"])["verdict"]
                recent.append({
                    "original": row["source_ref"], "review": row["verification_ref"],
                    "standalone_reuse": verdict.get("reuse_authorized") is True,
                    "checked_statement": verdict.get("summary", ""),
                })
            brief += "\nRecent checked originals; each receipt limits its uses:\n" + json.dumps(recent, ensure_ascii=False)
    required = dict.fromkeys(required)
    return {
        **({"previous_whole_review": previous_whole_review} if previous_whole_review else {}),
        "required_refs": list(required),
        "archive_refs": [ref for ref in dict.fromkeys(archives) if ref not in required],
        "memory_enabled": enabled(root),
        "brief": brief,
        **({"claim_ids": sorted(index["obligations"])} if methods_only else {
            "obligation_versions": {key: row["version"] for key, row in index["obligations"].items()},
            "obligation_branches": {key: row["branch_id"] for key, row in index["obligations"].items()},
            **({"open_obligations": {key: row["branch_id"] for key, row in index["obligations"].items()
                                     if row["status"] == "OPEN"}} if standard else {}),
            "route": index.get("current_route", {}),
            **({"routes": {branch: route["ref"] for branch, route in index.get("routes", {}).items()}}
               if standard or graph_mode else {}),
        }),
        "has_math_handoff": has_math_handoff,
        "recent_math_refs": list(dict.fromkeys(recent_math_refs)),
        "rci_attempts": [
            {
                key: attempt[key]
                for key in (("research_problem_ref", "obligation_ids", "result_ref") if methods_only else
                            ("research_problem_ref", "branch_id", "obligation_versions", "result_ref"))
            }
            for attempt in index["attempts"]
            if attempt.get("research_problem_ref")
        ],
        "survey_remaining": max(0, MAX_SURVEY_CALLS - surveys),
        "latest_survey": latest[-1] if latest else "",
    }


def context_inputs(context: dict, ref: str) -> tuple[str, ...]:
    """Use the same ordered input list for reservation, execution and recovery."""
    route = (context["route_context"]["ref"],) if "route_context" in context else ()
    return (*context["required_refs"], ref, *route)


def validate_context(root: Path, context_ref: str) -> tuple[dict, dict]:
    """Return the checked assignment and its corresponding scope snapshot."""
    context = read_json(root, context_ref)
    if context.get("schema_version") != "research_context/v1":
        raise ValueError("unsupported research context")
    for row in context["bindings"]:
        check_binding(root, row)
    if "scope" in context:
        if research_graph_mode(root) != "methods":
            raise ValueError("claim assignment requires a method graph snapshot")
        frozen = context["scope"]
    else:
        check_binding(root, context["route_context"])
        frozen = read_json(root, context["route_context"]["ref"])
        if context["branch_id"] != frozen["branch_id"]:
            raise ValueError("assignment scope differs from the frozen work order")
    if context["obligation_ids"] != [row["id"] for row in frozen["obligations"]]:
        raise ValueError("assignment scope differs from the frozen work order")
    check_binding(root, frozen["target"])
    for obligation in frozen["obligations"]:
        for row in obligation["bindings"]:
            check_binding(root, row)
    return context, frozen


def _pin_finding_versions(root: Path, selected: list[str]) -> None:
    if not (root / FINDINGS_STATE_REF).is_file():
        return
    findings = read_json(root, FINDINGS_STATE_REF)
    cited = set(selected)
    cited.update(row["source_ref"] for row in findings["entries"] if cited.intersection(finding_aliases(row)))
    for row in findings["publications"]:
        pair = (row["source_ref"], row["verification_ref"])
        if cited.intersection(pair):
            selected.extend(pair)


def freeze_context(root: Path, assignment_ref: str, decision, input_refs, *, director_context_ref="") -> dict:
    folder = Path(assignment_ref).parent
    context_ref = str(folder / "context.json")
    if (root / context_ref).exists():
        context, _ = validate_context(root, context_ref)
        if context["decision_hash"] != digest(decision.to_json()):
            raise ValueError("frozen decision differs from assignment")
        return context
    graph_mode = research_graph_mode(root)
    if decision.agent_id == "planner" and graph_mode == "methods":
        raise ValueError("Planner is unavailable in shared research")
    index = research_graph.load_index(root)
    check_binding(root, index["target"])
    ids = list(decision.obligation_ids) or ["target"]
    research_graph.include_claims(root, index, ids)
    if any(i not in index["obligations"] for i in ids):
        raise ValueError("unknown task obligation")
    selected = list(input_refs)
    selected += list(decision.change_refs)
    selected.extend(ref for _, refs in decision.review_uses if refs for ref in refs)
    base = None
    if decision.next_step_kind == "STRENGTHEN":
        from pace.contracts.research.memory import strengthening_base

        base = strengthening_base(root, decision.change_refs[0])
        selected.append(base["receipt"]["ref"])
    focused = standard_workflow(root)
    local_research = focused and decision.agent_id == "research"
    standard = standard_research(root)
    local_rci = decision.agent_id == "rci" and bool(rci_local_handoff_template(root))
    if local_research:
        _pin_finding_versions(root, selected)
    work_sources = set(selected)
    methods_only = graph_mode == "methods"
    related = set(ids)
    pending = list(ids)
    while pending:
        for parent in index["obligations"][pending.pop()].get("parent_ids", []):
            if parent not in related:
                related.add(parent)
                pending.append(parent)
    archives = [
        *decision.archive_refs,
        *(
            ref
            for ref in (FINDINGS_INDEX_REF, FINDINGS_CATALOG_REF, FINDINGS_ARCHIVE_REF)
            if (root / ref).is_file()
        ),
    ]
    # RCI phases share a frozen source pool. Track incidental sources separately
    # until all direct premises and the latest relevant obstacle have been added.
    rci_lookup = []
    background = archives if local_research else selected
    if local_rci:
        background = rci_lookup
    premises = set()
    required_premises = set()
    for ident in ids:
        obligation = index["obligations"][ident]
        for row in obligation["bindings"]:
            check_binding(root, row)
        selected += [obligation["statement_ref"], obligation["scope_ref"]]
        for parent in obligation.get("parent_ids", []):
            for row in index["obligations"][parent]["bindings"]:
                check_binding(root, row)
            background.append(index["obligations"][parent]["statement_ref"])
        groups = obligation.get("premise_groups", [])
        # Each group is a complete alternative. Preserve prerequisites that
        # this obligation needs on every route, even on a sparse work order.
        shared = set.intersection(*(set(group) for group in groups)) if groups else set()
        required_premises.update(shared)
        for group in groups:
            for premise in group:
                premises.add(premise)
                for row in index["obligations"][premise]["bindings"]:
                    check_binding(root, row)
                premise_material = selected if premise in shared else background
                premise_material.extend((
                    index["obligations"][premise]["statement_ref"],
                    index["obligations"][premise]["scope_ref"],
                ))
    deferred_sources = []
    for app in index.get("applications", {}).values():
        ident = app["obligation_id"]
        direct = ident in ids
        if not direct and (ident not in premises or app["status"] != "APPLICABLE"):
            continue
        sources = [app["argument_ref"], *app["premise_refs"]]
        sources.extend(app[key] for key in ("review_ref", "review_text_ref") if app.get(key))
        current = app["obligation_version"] == index["obligations"][ident]["version"]
        if current and app["status"] != "INVALIDATED":
            if scope_ref := app.get("work_order_ref"):
                archives.append(scope_ref)
            if app["status"] == "APPLICABLE":
                expected = application_review_bindings(app)
                review, _ = bound_application_review(root, app)
                if (
                    review is None
                    or not application_is_approved(app, review)
                    or (
                        app.get("review_text_ref")
                        and app["review_text_ref"] != review["review_binding"]["ref"]
                    )
                ):
                    raise ValueError(
                        f"application review differs from the selected evidence: {app['review_ref']}"
                    )
                for row in (*expected, review["request_binding"], review["review_binding"],):
                    check_binding(root, row)
            # Sharing an obligation or a common premise does not make every
            # application evidence for this particular inference.
            application_refs = (app["argument_ref"], app.get("review_ref"), app.get("review_text_ref"))
            needed = (
                ident in required_premises
                or (direct and decision.next_step_kind == "REASSESS")
                or not work_sources.isdisjoint(application_refs)
            )
            if (local_research or local_rci) and needed and ident in premises:
                premise = index["obligations"][ident]
                selected.extend((premise["statement_ref"], premise["scope_ref"]))
            destination = selected if needed else background
            if (local_research or local_rci) and needed and app["status"] == "APPLICABLE" and decision.next_step_kind != "REASSESS":
                # The current checked argument and its scoped decision suffice for ordinary reuse.
                # Historical premises and the longer review stay readable, including on resume.
                destination.extend((app["argument_ref"], app["review_ref"]))
                deferred_sources.extend(sources)
                background.extend(sources)
            else:
                destination.extend(sources)
        elif direct:
            archives.extend(sources)
    attempts = [
        attempt
        for attempt in index.get("attempts", [])
        if related & set(attempt["obligation_ids"])
        or (
            decision.research_problem_ref
            and attempt.get("research_problem_ref") == decision.research_problem_ref
        )
    ]
    # A direct obstacle can outlive a revision. Other branches remain accessible
    # without turning every attempt at a common ancestor into required reading.
    latest_change = ""
    latest_obstacle = ()
    latest_failed_obstacle = ()
    for attempt in attempts:
        notes = tuple(ref for ref in (
            attempt["attempt"]["obstacle_ref"], attempt["attempt"].get("reopen_condition_ref")
        ) if ref)
        if local_research:
            archives.extend((attempt["change_ref"], *notes))
            if not work_sources.isdisjoint((attempt["change_ref"], attempt["result_ref"])):
                selected.extend(notes)
            continue
        obligation_ids = set(attempt["obligation_ids"])
        same_task = (
            bool(obligation_ids.intersection(ids))
            or (graph_mode is None and attempt["branch_id"] == decision.branch_id)
        )
        if graph_mode == "planner" or (focused and decision.agent_id in {"rci", "planner"}):
            archives.extend((*notes, attempt["change_ref"]))
            if focused and decision.agent_id == "planner":
                continue  # change_refs select the reason to replan in frozen standard turns.
            if decision.research_problem_ref:
                same_task = attempt.get("research_problem_ref") == decision.research_problem_ref
            elif focused and not methods_only:
                same_task = attempt["branch_id"] == decision.branch_id
            if same_task and notes:
                latest_obstacle = notes
                if attempt["attempt"]["outcome"] in {
                    "METHOD_OBSTRUCTION", "NOT_ESTABLISHED", "CONTEXT_GAP"
                }:
                    latest_failed_obstacle = notes
        elif notes:
            (selected if same_task else archives).extend(notes)
        versions = attempt.get("obligation_versions", {})
        if same_task and any(
            methods_only or versions.get(i) == index["obligations"][i]["version"]
            for i in related & obligation_ids
        ):
            latest_change = attempt["change_ref"]
    selected.extend((*latest_failed_obstacle, *latest_obstacle))
    if latest_change:
        selected.append(latest_change)
    route = index.get("current_route", {})
    if (standard or graph_mode) and decision.agent_id == "planner":
        branch_route = index.get("routes", {}).get(decision.branch_id, {})
        if (decision.next_step_kind in ROUTE_UPDATES and director_context_ref
                and (root / director_context_ref).is_file()):
            snapshot = read_json(root, director_context_ref).get("decision_inputs", {})
            if "routes" not in snapshot:
                # Resume a previously accepted revision that used the global route.
                branch_route = snapshot.get("route", {})
        route = branch_route
    if route:
        if route.get("sha256"):
            check_binding(root, route)
        if route.get("relations_sha256"):
            check_binding(root, {"ref": route["relations_ref"], "sha256": route["relations_sha256"]})
        route_inputs = selected if decision.agent_id == "planner" else archives
        route_inputs.append(route["ref"])
        if route.get("relations_ref"):
            route_inputs.append(route["relations_ref"])
    if decision.agent_id == "prover" and standard:
        _pin_finding_versions(root, selected)
    # Follow only the selected RCI artifact's own Critic sources. These notes
    # remain optional and carry no independent mathematical verdict.
    critic_notes = {}
    owner_bindings = {}
    if decision.agent_id in {"rci", "research", "prover"}:
        explicit_rci_inputs = set(decision.input_refs) if focused else set()
        owners = {}
        for ref in dict.fromkeys((*selected, *deferred_sources)):
            if (
                decision.agent_id == "rci"
                and ref != decision.research_problem_ref
                and ref not in explicit_rci_inputs
            ):
                continue
            row = binding(root, ref)
            owner_bindings[ref] = row
            owner = row.get("source_result_ref", "")
            if not owner or not (root / owner).is_file():
                continue
            if owner not in owners:
                check_source_ownership(root, row)
                owners[owner] = read_json(root, owner)
            result = owners[owner]
            if result.get("agent_id") != "rci" or result.get("status") != "SUCCEEDED":
                continue
            sources = result.get("critic_derivations", {})
            notes = sources.get(ref, ())
            if ref in {owner, result["deliverable_ref"]}:
                if focused:
                    notes = sources.get(result["deliverable_ref"], ())
                else:
                    notes = list(dict.fromkeys(note for group in sources.values() for note in group))
            if notes:
                critic_notes[ref] = list(notes)
                destination = selected if decision.agent_id == "rci" else archives
                destination.extend(notes)
    target_progress = None
    if decision.agent_id == "planner":
        from pace.orchestrator.memory import RESEARCH_INDEX_REF, research_progress

        _, target_progress = research_progress(index, scoped_evidence=scope_aware_dispatch(root))
        if target_progress["last_change_ref"]:
            archives.append(target_progress["last_change_ref"])
        if route or len(index["obligations"]) > 1:
            # The latest relations file is a delta, possibly empty. Pin the
            # cumulative graph and its statement sources for lookup by node ID.
            archives.append(RESEARCH_INDEX_REF)
            for node in index["obligations"].values():
                archives.extend((node["statement_ref"], node["scope_ref"]))
    if local_rci:
        primary = set(selected)
        rci_lookup = list(dict.fromkeys(ref for ref in rci_lookup if ref not in primary))
        selected.extend(rci_lookup)
    if local_research:
        from pace.runtime.prompts import skill_index_ref

        skill_dir = work_ref(root, "resources/skills") + "/"
        catalog = skill_index_ref(root)
        named_methods = {ref for ref in decision.input_refs if ref.startswith(skill_dir) and ref != catalog}
        # Keep the chosen chapter with the ticket. General method discovery
        # and incidental guides belong with the optional sources.
        background_refs = {
            work_ref(root, "state/proof_loop_budget.json"),
            str(folder.parent / "progress_snapshot.json"),
        } - set(decision.input_refs)
        background_refs.update(ref for ref in selected if ref.startswith(skill_dir)
                               and (not standard or ref not in named_methods))
        if standard and catalog:
            archives.append(catalog)
        archives.extend(ref for ref in selected if ref in background_refs)
        selected = [ref for ref in selected if ref not in background_refs]
    # Navigation is a frozen entry, not a reason to expand the complete archive.
    archives = list(dict.fromkeys(archives))
    required, bindings, aliases = [], [], {}
    # Freeze private provenance alongside the assignment, never in the reading copy.
    origins = {}
    if (root / FINDINGS_STATE_REF).is_file():
        origins = {
            ref: [item["source_ref"], item["verification_ref"]]
            for item in read_json(root, FINDINGS_STATE_REF)["entries"]
            for ref in finding_aliases(item)
        }
    for original in dict.fromkeys((*selected, *archives)):
        source = public_file(root, original)
        original_binding = owner_bindings.get(original) or binding(root, original)
        check_source_ownership(root, original_binding)
        mutable = original.startswith(("memory/", "results/")) or "/state/" in original
        ref = original
        if mutable:
            destination = root / folder / "snapshot" / original
            destination.parent.mkdir(parents=True, exist_ok=True)
            if source.suffix == ".md":
                destination.write_text(relocate_links(source.read_text(), source, destination))
            else:
                destination.write_bytes(source.read_bytes())
            ref = destination.relative_to(root).as_posix()
        row = binding(root, ref) if mutable else original_binding.copy()
        row["source_ref"] = original
        if original in origins:
            row["finding_origin"] = origins[original]
        bindings.append(row)
        aliases[original] = ref
        if original in selected:
            required.append(ref)
    scope = {
        "work_order": decision.prompt_brief,
        "critic_derivations": critic_notes,
        "target": index["target"],
        "obligations": [index["obligations"][i] for i in ids],
    }
    if methods_only:
        # A method relates claims. It never decides which other claims the
        # specialist must assume or which uses a verifier may approve.
        scope["obligations"] = [
            {k: row[k] for k in ("id", "kind", "status", "statement_ref", "scope_ref", "statement_locator",
                                "scope_locator", "bindings", "version") if k in row}
            for row in scope["obligations"]
        ]
    else:
        frozen_route = {**route, "ref": aliases.get(route.get("ref"), route.get("ref", ""))}
        if route.get("relations_ref"):
            frozen_route["relations_ref"] = aliases[route["relations_ref"]]
        scope.update(
            schema_version="route_context/v1", route=frozen_route, branch_id=decision.branch_id or "b-target",
            related_versions={i: index["obligations"][i]["version"] for i in sorted(related)},
        )
    if focused and decision.agent_id in {"research", "rci", "prover"}:
        scope["review_obligation_ids"] = [
            row["id"]
            for row in scope["obligations"]
            if (row["kind"] == "TARGET_REQUIRED" and row["status"] == "OPEN")
            or decision.next_step_kind == "REASSESS"
        ]
    if decision.review_uses:
        if not standard:
            raise ValueError("Bound review uses require the standard research protocol")
        # These are commissioned checks, not grants of applicability. All refs
        # were bound above before the author (or a parallel companion) started.
        scope["review_uses"] = [{"obligation_id": ident, **({"premise_refs": [aliases[r] for r in refs]} if refs is not None else {})}
                                        for ident, refs in decision.review_uses]
        scope["review_obligation_ids"] = list(dict.fromkeys([
            *scope["review_obligation_ids"], *(i for i, _ in decision.review_uses)
        ]))
        # With no finer DAG claim, the commissioned inference is the scope.
        # Freeze this before the author runs or another task revises the graph.
        from pace.runtime.prompts import prompt_root

        if (decision.agent_id in {"research", "rci"} and ids == ["target"]
                and all(key == "target" or row["status"] != "OPEN"
                        for key, row in index["obligations"].items())
                and (prompt_root(root) / "finding_verifier/work_order_use.md").is_file()):
            scope["application_scope_ref"] = assignment_ref
    if target_progress is not None:
        scope["target_progress"] = target_progress
        if decision.next_step_kind in ROUTE_UPDATES:
            scope["change_refs"] = [aliases[ref] for ref in decision.change_refs]
    if methods_only:
        assignment_scope = {"scope": scope}
    else:
        route_ref = str(folder / "route_context.json")
        _write_json_atomic(root / route_ref, scope)
        assignment_scope = {"route_context": binding(root, route_ref), "branch_id": scope["branch_id"]}
    context = {
        "schema_version": "research_context/v1",
        "assignment_ref": assignment_ref,
        "decision_hash": digest(decision.to_json()),
        **({"decision_ref": director_context_ref or assignment_ref} if graph_mode else {}),
        **({"strengthening_base": base} if base else {}),
        **({"direct_progress": True}
           if decision.agent_id in {"research", "rci"} and (decision.next_step_kind in {"CONTINUE", "STRENGTHEN", "LOCAL_REVIEW"}
                or (decision.next_step_kind == "APPLY_EXISTING" and not scope.get("review_obligation_ids")))
           and standard else {}),
        "required_refs": list(dict.fromkeys(required)),
        **({"rci_lookup_refs": [aliases[r] for r in rci_lookup]} if local_rci else {}),
        "archive_refs": [aliases[r] for r in archives if aliases[r] not in required],
        "bindings": bindings,
        **assignment_scope,
        "obligation_ids": ids,
    }
    _write_json_atomic(root / context_ref, context)
    return context


def task_context(root: Path, output_ref: str) -> dict:
    ref = str(Path(output_ref).parent / "assignment/context.json")
    return validate_context(root, ref)[0] if (root / ref).is_file() else {}


def validate_research_delivery(root: Path, result: dict, assignment_ref: str) -> dict:
    from pace.contracts.research.memory import (
        enabled,
        prepare_delta_payload,
        prepare_route,
        source_result_ref,
    )

    if not enabled(root):
        return {}
    folder = Path(assignment_ref).parent.parent
    context_ref = str(folder / "assignment/context.json")
    if not (root / context_ref).is_file():
        return {}  # proof-mode authors have a different fixed chain
    context, frozen = validate_context(root, context_ref)
    index = research_graph.load_index(root)
    obligations = dict(index["obligations"])
    # Validate against the dispatched versions, even if a parallel task changes the current route.
    obligations.update({row["id"]: row for row in frozen["obligations"]})
    if result["agent_id"] == "framer" and standard_research(root):
        from pace.contracts.research.memory import prepare_outcomes

        return prepare_outcomes(root, result["deliverable_ref"], index["obligations"], methods_only="scope" in context)
    payload = {}
    if result["agent_id"] == "planner":
        if research_graph_mode(root) == "methods":
            raise ValueError("Planner is unavailable in shared research")
        ref = str(folder / "route_relations.json")
        route = prepare_route(root, ref, obligations, read_json(root, ref), scoped_versions=standard_research(root))
        branch = context["branch_id"]
        assigned = set(context["obligation_ids"])
        for i, row in enumerate(route["obligations"]):
            ident = row["id"]
            previous = index["obligations"].get(ident)
            if row["branch_id"] != branch or (previous and previous["branch_id"] != branch):
                raise ValueError(f"/obligations/{i}/branch_id: {ident} must belong to {branch}. "
                                 "Reference external nodes by ID without redeclaring them.")
            if previous and ident not in assigned:
                raise ValueError(f"/obligations/{i}/id: {ident} is outside this Planner work order.")
        payload["route"] = route
        payload["route_ref"] = ref
        if frozen.get("change_refs"):
            payload["route_change_refs"] = frozen["change_refs"]
    if result["agent_id"] not in {"research", "prover", "rci"}:
        return payload
    from pace.artifacts.research_delivery import restore_reporter_delivery

    result_ref = str(folder / "agent_result.json")
    restore_reporter_delivery(root, result_ref)
    payload["reporter_ref"] = str(folder / "reporter_result.json")
    if "review_obligation_ids" in frozen:
        payload["review_obligation_ids"] = frozen["review_obligation_ids"]
    delta_ref = str(folder / "research_delta.json")
    delta = prepare_delta_payload(
        root, read_json(root, delta_ref), obligations,
        local_result_ref=source_result_ref(root, delta_ref),
    )
    if delta["applications"] and frozen.get("work_order"):
        from pace.runtime.prompts import scoped_finding_review

        if scoped_finding_review(root):
            for app in delta["applications"]:
                # The root target alone cannot distinguish two different uses
                # of the same original. Named DAG scopes already have versions.
                if app["obligation_id"] == "target" and not any(
                    row.get("locator") for row in app["obligation_bindings"]
                ):
                    app["work_order_digest"] = digest(frozen["work_order"])
                    if scope_ref := frozen.get("application_scope_ref"):
                        if scope_ref != assignment_ref:
                            raise ValueError("local application scope belongs to another assignment")
                        app["work_order_ref"] = scope_ref
    if (
        delta.get("branch_id") != context.get("branch_id")
        or delta["obligation_ids"] != context["obligation_ids"]
    ):
        raise ValueError("research delta must retain the assigned branch and obligation identities")
    payload.update(delta=delta, delta_ref=delta_ref)
    if result["agent_id"] == "rci" and result.get("research_problem_ref"):
        question = result["research_problem_ref"]
        check_source_ownership(root, binding(root, question), local_result_ref=result_ref)
        payload["research_problem_ref"] = question
    if "related_versions" in frozen:
        payload["related_versions"] = frozen["related_versions"]
    return payload
