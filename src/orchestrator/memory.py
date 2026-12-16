"""Own cumulative problem memory and its current-target projections across turns."""

from __future__ import annotations

import json
import logging
import os
from collections.abc import Iterable, Mapping
from copy import deepcopy
from pathlib import Path
from typing import Any

from pace.agents.director.context import validate_research_delivery
from pace.artifacts.context import empty_search_progress
from pace.artifacts.memory import note_ref, publish_note
from pace.artifacts.results import FINDINGS_ARCHIVE_REF, FINDINGS_INDEX_REF
from pace.artifacts.workspace import RunWorkspace, stage_directories, work_ref

logger = logging.getLogger(__name__)


def initialize_memory(workspace: RunWorkspace, *, context_manifest: dict) -> None:
    """Retain scoped evidence across turns and bind the current progress view."""

    path = workspace.path("memory/verified_progress.json")
    previous = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    progress = empty_search_progress(
        target_contract_id=context_manifest["target_contract_id"],
        target_contract_ref=context_manifest["target_contract_ref"],
    )
    for key in ("verified_relations", "rejected_relations"):
        progress[key] = previous.get(key, [])
    workspace.write_json("memory/active_problem_dossier.json", context_manifest)
    workspace.write_json("memory/verified_progress.json", progress)
    workspace.path("memory/notes").mkdir(exist_ok=True)
    refresh_memory_index(workspace.root)


def commit_memory_notes(
    root: Path,
    *,
    result_refs: Iterable[str],
    verification_values: Iterable[Mapping] = (),
) -> tuple[str, ...]:
    """Only the parent publishes committed task or bound Kernel drafts once."""

    workspace = RunWorkspace(root=root, problem_id=root.name)
    published = []
    for result_ref in dict.fromkeys(result_refs):
        if Path(result_ref).name != "agent_result.json":
            continue
        result = json.loads((root / result_ref).read_text(encoding="utf-8"))
        if result["status"] != "SUCCEEDED":
            continue
        directory = Path(result_ref).parent
        target_ref = f"work/{directory.parts[1]}/input/target_contract.json"
        ref = publish_note(
            workspace,
            source_ref=f"{directory}/memory_note.md",
            destination_ref=note_ref(result_ref),
            evidence_refs=(target_ref, result["deliverable_ref"], result_ref),
        )
        if ref:
            published.append(ref)
    for value in verification_values:
        progress_ref = value.get("verified_progress_ref")
        if not progress_ref:
            continue
        local = json.loads((root / progress_ref).read_text(encoding="utf-8"))
        directory = Path(progress_ref).parent
        result_ref = f"{directory.parent}/agent_result.json"
        ref = publish_note(
            workspace,
            source_ref=f"{directory}/memory_note.md",
            destination_ref=note_ref(result_ref, verification=True),
            evidence_refs=(
                local["target_contract_ref"],
                local["last_proof_ref"],
                local["last_verification_ref"],
                value["verification_binding_ref"],
            ),
        )
        if ref:
            published.append(ref)
    if published:
        try:
            refresh_memory_index(root)
        except OSError:
            logger.warning(
                "Memory notes committed; navigation refresh failed", exc_info=True
            )
    return tuple(dict.fromkeys(published))


def refresh_memory_index(root: Path) -> None:
    """Generate navigation without summarizing or judging mathematics."""

    workspace = RunWorkspace(root=root, problem_id=root.name)
    lines = [
        "# 研究记忆",
        "",
        "记忆条目用于寻找研究上下文。复用时读取原始目标、假设、论证与核验记录；本轮验收以当前 literal target 为准。",
        "",
        "## 当前上下文",
        "",
    ]
    for label, ref in (
        ("当前问题", work_ref(root, "input/problem.md")),
        ("当前目标", work_ref(root, "input/target_contract.json")),
        ("输入索引", "memory/active_problem_dossier.json"),
        ("累计核验关系与当前阻塞", "memory/verified_progress.json"),
    ):
        link = Path(os.path.relpath(root / ref, root / "memory")).as_posix()
        lines.append(f"- [{label}]({link})")
    lines.extend(
        ["", "既往核验关系保留原始目标引用；跨轮使用需要重新检查范围与应用条件。"]
    )
    from pace.contracts.research.memory import enabled

    index_path = root / RESEARCH_INDEX_REF
    if enabled(root) and index_path.is_file():
        index = json.loads(index_path.read_text())
        latest_plan = index.get("current_route", {}).get("ref", "")
        lines.extend(
            [
                "",
                "## 当前义务与应用",
                "",
                "局部成果可用于原题时登记其适用范围。只有独立核验通过整稿且 Auditor 确认覆盖全部原始目标时，target 才标为 CLOSED。",
                "",
                "| 义务 | 范围 | 状态 | 原始陈述 |",
                "|---|---|---|---|",
            ]
        )
        for row in index["obligations"].values():
            label = str(row["id"]).replace("|", "\\|").replace("\n", " ")
            link = Path(
                os.path.relpath(root / row["statement_ref"], root / "memory")
            ).as_posix()
            link += row.get("statement_locator", "")
            lines.append(
                f"| {label} | {row['kind']} | {row['status']} | [原稿]({link}) |"
            )
        lines.extend(
            [
                "",
                "[精确版本、应用审查、尝试与成本记录](research_index.json)",
                f"待核验应用：{sum(a['status'] == 'PROPOSED' for a in index['applications'].values())}。",
            ]
        )
        progress = [
            str(Path(a["result_ref"]).parent / "progress.md")
            for a in index["attempts"][-6:]
        ]
        if progress:
            lines.extend(
                [
                    "",
                    "## 最近任务进展",
                    "",
                    "Reporter 整理的进展仅供导航；核验状态以原始审查为准。",
                    "",
                ]
            )
            for ref in progress:
                if (root / ref).is_file():
                    link = Path(os.path.relpath(root / ref, root / "memory")).as_posix()
                    lines.append(f"- [{Path(ref).parent.name}]({link})")
    else:
        latest_plan = ""
        for turn in sorted((root / "work").glob("turn*")):
            for directory in stage_directories(root, turn_id=turn.name):
                path = directory / "agent_result.json"
                if path.is_file():
                    result = json.loads(path.read_text(encoding="utf-8"))
                    if (
                        result["agent_id"] == "planner"
                        and result["status"] == "SUCCEEDED"
                    ):
                        latest_plan = result["deliverable_ref"]
    if latest_plan:
        link = Path(os.path.relpath(root / latest_plan, root / "memory")).as_posix()
        lines.extend(
            ["", f"最近 Planner 交付物（适用范围见原稿）：[{latest_plan}]({link})"]
        )
    lines.extend(["", "## 记忆条目", ""])
    notes = sorted((root / "memory/notes").glob("*.md"))
    lines.extend(f"- [{p.stem}](notes/{p.name})" for p in notes)
    if not notes:
        lines.append("尚无已提交的研究记忆。")
    lines.extend(["", "## 成果入口", ""])
    for label, ref in (
        ("当前成果总览", FINDINGS_INDEX_REF),
        ("核验原稿档案", FINDINGS_ARCHIVE_REF),
    ):
        if (root / ref).is_file():
            link = Path(os.path.relpath(root / ref, root / "memory")).as_posix()
            lines.append(f"- [{label}]({link})")
    workspace.write_text_atomic("memory/README.md", "\n".join(lines) + "\n")


# Research memory is a derived, SEARCH_CONTEXT_ONLY view of committed artifacts.
RESEARCH_INDEX_REF = "memory/research_index.json"


def _empty_research_index(root: Path) -> dict:
    from pace.contracts.research.memory import binding, digest
    from pace.runtime.prompts import shared_research

    methods_only = shared_research(root, methods_only=True)
    target_ref = work_ref(root, "input/target_contract.json")
    target = binding(root, target_ref)
    return {
        "schema_version": "research_index/v1",
        "authority": "SEARCH_CONTEXT_ONLY",
        "target": target,
        "commits": {},
        "applications": {},
        "attempts": [],
        **({} if methods_only else {"obligation_history": {}, "routes": {}, "costs": {}}),
        "obligations": {
            "target": {
                "id": "target",
                "kind": "TARGET_REQUIRED",
                "version": digest(target),
                "statement_ref": target_ref,
                "scope_ref": target_ref,
                "bindings": [target],
                **({} if methods_only else {"parent_ids": [], "premise_groups": [], "branch_id": "b-target"}),
                "status": "OPEN",
            }
        },
    }


def initialize_research_memory(root: Path) -> None:
    from pace.contracts.research.memory import enabled

    if not enabled(root):
        return
    path = root / RESEARCH_INDEX_REF
    fresh = _empty_research_index(root)
    if path.is_file():
        previous = json.loads(path.read_text())
        if previous["target"] == fresh["target"]:
            return
        if previous["target"]["ref"] == fresh["target"]["ref"]:
            raise ValueError(
                "research target changed within the same turn; restore its original version"
            )
        # Archive only navigation and immutable bindings, never the old target's authority.
        _archive_attempts(root, previous)
    from pace.artifacts.workspace import _write_json_atomic

    _write_json_atomic(path, fresh)


ATTEMPT_HISTORY = "work/state/attempt_history.json"


def _archive_attempts(root, previous):
    from pace.artifacts.workspace import _write_json_atomic, is_rci_critic_material
    from pace.contracts.research.memory import binding, read_json

    if not previous.get("attempts"):
        return
    history = read_json(root, ATTEMPT_HISTORY) if (root / ATTEMPT_HISTORY).is_file() else {}
    for item in previous["attempts"]:
        owner = item["result_ref"]
        if owner in history:
            continue
        folder = Path(owner).parent
        state_ref = str(folder.parent / "state/director_state.json")
        if not (root / state_ref).is_file() or owner not in read_json(root, state_ref)["completed_result_refs"]:
            continue
        attempt = item["attempt"]
        refs = [item["change_ref"], attempt.get("obstacle_ref"), attempt.get("reopen_condition_ref")]
        sources = []
        for ref in dict.fromkeys(refs):
            if (ref and Path(ref).is_relative_to(folder) and not is_rci_critic_material(ref)
                    and (root / ref).is_file()):
                sources.append(binding(root, ref))
        history[owner] = {
            **({"branch_id": item["branch_id"]} if "branch_id" in item else {}), "obligation_ids": item["obligation_ids"],
            "target_ref": previous["target"]["ref"], "attempt": attempt,
            "change_ref": item["change_ref"], "bindings": sources,
        }
    _write_json_atomic(root / ATTEMPT_HISTORY, history)


def _recorded_commit_ids(root: Path) -> dict:
    from pace.artifacts.events import read_events

    return {
        event["commit_ref"]: event["idempotency_key"]
        for event in read_events(root)
        if event["event_kind"] == "RESEARCH_MEMORY_COMMITTED"
    }


def _load_memory_commit(root, ref, target, expected_id=None):
    """Replay only the recorded handoff and its exact source versions."""
    from pace.agents.reporter import restore_reporter_delivery
    from pace.contracts.research.memory import check_binding, digest, read_json

    folder = Path(ref).parent
    commit_ref = str(folder / "memory_commit.json")
    record = read_json(root, commit_ref)
    ident = digest({k: v for k, v in record.items() if k != "commit_id"})
    if (
        record.get("schema_version") != "research_memory_commit/v1"
        or record.get("commit_id") != ident
        or (expected_id is not None and expected_id != ident)
        or record["result_ref"] != ref
        or record["target"] != target
    ):
        raise ValueError(
            f"memory commit differs from its recorded handoff: {commit_ref}"
        )
    delta_ref = record["payload"].get("delta_ref")
    reporter_ref = record["payload"].get("reporter_ref")
    if delta_ref and not reporter_ref:
        raise ValueError("research delta requires its committed Reporter receipt")
    for row in record["bindings"]:
        if row["ref"] != delta_ref:
            check_binding(root, row)
    if reporter_ref:
        if reporter_ref != str(folder / "reporter_result.json") or delta_ref != str(
            folder / "research_delta.json"
        ):
            raise ValueError(f"Reporter delivery belongs to a different handoff: {ref}")
        restore_reporter_delivery(root, ref)
        check_binding(
            root, next(row for row in record["bindings"] if row["ref"] == delta_ref)
        )
    return record


def commit_research_memory(root: Path, result_refs=None) -> None:
    """Run only in the parent after its task state is durable; replay is idempotent."""
    from pace.artifacts.events import append_event
    from pace.artifacts.workspace import _write_json_atomic
    from pace.contracts.research.memory import binding, digest, enabled, read_json

    if not enabled(root):
        return
    initialize_research_memory(root)
    committed_refs = _committed_research_results(root)
    committed = set(committed_refs)
    replay = result_refs is None
    if replay:
        result_refs = committed_refs
    index_path = root / RESEARCH_INDEX_REF
    index = json.loads(index_path.read_text())
    notified = _recorded_commit_ids(root)
    known = {commit_ref: ident for ident, commit_ref in index["commits"].items()}
    pending = (
        str(Path(path).with_name("agent_result.json"))
        for path in known
        if path not in notified
    )
    result_refs = (*pending, *result_refs)
    for ref in dict.fromkeys(result_refs):
        if ref not in committed or Path(ref).name != "agent_result.json":
            continue
        folder = Path(ref).parent
        commit_ref = str(folder / "memory_commit.json")
        ident = known.get(commit_ref)
        recorded_id = notified.get(commit_ref)
        if ident and recorded_id and ident != recorded_id:
            raise ValueError(
                f"memory commit differs from the recorded event: {commit_ref}"
            )
        if ident and ident == recorded_id and not replay:
            # A normal round only revisits earlier handoffs when a projection is missing.
            if not (root / folder / "reporter_result.json").is_file() or all(
                (root / folder / name).is_file()
                for name in ("research_delta.json", "progress.md")
            ):
                continue
        if ident or recorded_id or (root / commit_ref).is_file():
            record = _load_memory_commit(
                root, ref, index["target"], ident or recorded_id
            )
        else:
            result = read_json(root, ref)
            if result["status"] != "SUCCEEDED":
                continue
            if result["agent_id"] == "prover" and not (root / folder / "reporter_result.json").is_file():
                from pace.runtime.prompts import standard_research
                if standard_research(root):
                    state = read_json(root, work_ref(root, "state/director_state.json"))
                    if state.get("last_specialist_result_ref") == ref and state["phase"] in {"VERIFY", "FAILED"}:
                        continue  # Candidate progress is committed after the independent verdict.
            assignment_ref = str(folder / "assignment/task.json")
            context_ref = str(folder / "assignment/context.json")
            if not (root / context_ref).is_file():
                continue
            context = read_json(root, context_ref)
            payload = validate_research_delivery(root, result, assignment_ref)
            refs = [
                ref,
                result["deliverable_ref"],
                assignment_ref,
                context_ref,
                *(
                    payload[k]
                    for k in (
                        "route_ref", "delta_ref", "reporter_ref", "research_problem_ref"
                    )
                    if k in payload
                ),
            ]
            record = {
                "schema_version": "research_memory_commit/v1",
                "result_ref": ref,
                "target": index["target"],
                "payload": payload,
                "bindings": [binding(root, r) for r in refs],
                **({"branch_id": context["branch_id"]} if "branch_id" in context else {}),
                "obligation_ids": context["obligation_ids"],
            }
            if "decision_ref" in context:
                record["decision_ref"] = context["decision_ref"]
            record["commit_id"] = digest(record)
            _write_json_atomic(root / commit_ref, record)
        if record["commit_id"] not in index["commits"]:
            _apply_research_commit(root, index, record, commit_ref)
            _write_json_atomic(index_path, index)
        if not recorded_id:
            append_event(
                root,
                "RESEARCH_MEMORY_COMMITTED",
                idempotency_key=record["commit_id"],
                commit_ref=commit_ref,
                result_ref=ref,
                **({"branch_id": record["branch_id"]} if "branch_id" in record else {}),
            )

    refresh_application_memory(root)


def _apply_research_commit(root, index, record, commit_ref):
    from pace.contracts.research.memory import application_review_identity, read_json

    from pace.runtime.research_graph import include_claims

    include_claims(root, index, record.get("obligation_ids", ()))
    payload = record["payload"]
    # Outcome nodes share the proof index but never replace a Planner manuscript.
    for row in payload.get("outcomes", ()):
        index["obligations"][row["id"]] = row
    if "framing_warning" in payload:
        index.setdefault("framing_warnings", {})[record["result_ref"]] = payload["framing_warning"]
    if "route" in payload:
        for row in payload["route"]["obligations"]:
            old = index["obligations"].get(row["id"])
            if old and payload.get("route_change_refs"):
                # Premise groups are alternatives of conjunctions. Reordering or
                # rewriting an unchanged plan is not a change to a dependency.
                previous = {frozenset(group) for group in old["premise_groups"]}
                revised = {frozenset(group) for group in row["premise_groups"]}
                if previous != revised and row["disposition"] == "OPEN":
                    affected = {row["id"]}
                    if row["kind"] == "TARGET_REQUIRED":
                        affected.update(set(row["parent_ids"]) & set(old["parent_ids"]))
                    for ident in affected:
                        index.setdefault("dependency_changes", {})[ident] = {
                            "after_attempts": len(index["attempts"]),
                            "ref": payload["route_change_refs"][0],
                        }
            if old and old["version"] != row["version"]:
                index["obligation_history"][old["id"] + ":" + old["version"]] = old
                for app in index["applications"].values():
                    if app["obligation_id"] == row["id"]:
                        app["status"] = "INVALIDATED"
            elif (
                old
                and row.get("disposition", "OPEN") == "OPEN"
                and old["status"] == "CLOSED"
            ):
                row = {**row, "status": old["status"]}
            index["obligations"][row["id"]] = row
        source = record["bindings"][1]
        relation = next(
            b for b in record["bindings"] if b["ref"] == payload["route_ref"]
        )
        index["routes"][record["branch_id"]] = {
            "ref": source["ref"],
            "sha256": source["sha256"],
            "relations_ref": relation["ref"],
            "relations_sha256": relation["sha256"],
            "committed_result_ref": record["result_ref"],
        }
        index["current_route"] = index["routes"][record["branch_id"]]
    if "delta" in payload:
        delta = payload["delta"]
        # Project the already bound submission. No extra post or reading of drafts.
        handoff = {}
        if "branch_id" not in delta:
            receipt = read_json(root, payload["reporter_ref"])
            folder = Path(record["result_ref"]).parent
            task = read_json(root, str(folder / "assignment/task.json"))
            handoff["task"] = task["prompt_brief"].strip()[:350]
            handoff["summary"] = receipt["payload"]["summary"].strip()[:700]
            if receipt["payload"].get("finding_refs"):
                handoff["manuscripts"] = [{"original_ref": r} for r in receipt["payload"]["finding_refs"]]
            if task["agent_id"] == "prover":
                envelope = read_json(root, str(folder / "verification/verification.json"))
                if envelope["specialist_result_ref"] != record["result_ref"]:
                    raise ValueError("candidate review belongs to another attempt")
                handoff["whole_review_ref"] = envelope["verification"]["verification_ref"]
        index["attempts"].append(
            {
                **delta,
                **handoff,
                "commit_ref": commit_ref,
                "result_ref": record["result_ref"],
                **({"decision_ref": record["decision_ref"]} if "decision_ref" in record else {}),
                **({"graph_summary": payload["graph_summary"]} if "graph_summary" in payload else {}),
                **(
                    {"research_problem_ref": payload["research_problem_ref"]}
                    if payload.get("research_problem_ref")
                    else {}
                ),
                **({"related_versions": payload["related_versions"]} if "related_versions" in payload else {}),
            }
        )
        applications = index["applications"]
        eligible = payload.get("review_obligation_ids")
        for app in delta["applications"]:
            if eligible is not None and app["obligation_id"] not in eligible:
                # Keep the original proposal in the attempt. Only requested
                # scopes enter the independent review queue and can close a node.
                continue
            entry = {
                **app,
                "result_ref": record["result_ref"],
                "target": record["target"],
            }
            key = application_review_identity(entry)
            applications.setdefault(key, {**entry, "application_key": key})
    index["commits"][record["commit_id"]] = commit_ref


def rebuild_research_index(root: Path) -> dict:
    """Rebuild derived memory from parent-committed results, not author status labels."""
    from pace.artifacts.workspace import _write_json_atomic
    from pace.contracts.research.memory import read_json

    index = _empty_research_index(root)
    notified = _recorded_commit_ids(root)
    for ref in _committed_research_results(root):
        if Path(ref).name != "agent_result.json":
            continue
        commit_ref = str(Path(ref).parent / "memory_commit.json")
        if commit_ref not in notified and not (root / commit_ref).is_file():
            continue
        record = _load_memory_commit(
            root, ref, index["target"], notified.get(commit_ref)
        )
        if record["commit_id"] not in index["commits"]:
            _apply_research_commit(root, index, record, commit_ref)
    _write_json_atomic(root / RESEARCH_INDEX_REF, index)
    # Application receipts are an independent, precisely bound source of authority.
    refresh_application_memory(root)
    update_research_costs(root)
    return read_json(root, RESEARCH_INDEX_REF)


def _committed_research_results(root: Path) -> list[str]:
    """Both engines keep mathematical authority in their own durable task state."""
    path = root / work_ref(root, "state/director_state.json")
    if path.is_file():
        return json.loads(path.read_text())["completed_result_refs"]
    path = root / work_ref(root, "state/proof_state.json")
    if not path.is_file():
        return []
    completed = json.loads(path.read_text())["completed_refs"]
    results = []
    for source in completed:
        ref = str(Path(source).parent / "agent_result.json")
        if (root / ref).is_file():
            result = json.loads((root / ref).read_text())
            if (
                result.get("status") == "SUCCEEDED"
                and result.get("deliverable_ref") == source
            ):
                results.append(ref)
    return list(dict.fromkeys(results))


def whole_proof_reviews(
    root: Path, index: dict, *, state: dict | None = None
) -> tuple[dict[str, str], bool]:
    """Project reviewed candidate uses and literal target completion independently."""
    from pace.contracts.proof.binding import resolve_verification, resolve_verification_binding
    from pace.contracts.research.memory import read_json

    if state is None:
        ref = work_ref(root, "state/director_state.json")
        if not (root / ref).is_file():
            ref = work_ref(root, "state/proof_state.json")
        state = read_json(root, ref) if (root / ref).is_file() else {}
    if state.get("engine") == "proof":
        # Proof has no application queue. Its accepted binding is committed by FINALIZE.
        if state["phase"] != "FINALIZE" or not state.get("verification_binding_ref"):
            return {}, False
        if (state["candidate_ref"] not in state["completed_refs"]
                or state["verification_ref"] not in state["completed_refs"]):
            raise ValueError("direct proof verification has no committed candidate")
        resolved = resolve_verification_binding(
            root, verification_binding_ref=state["verification_binding_ref"],
            proof_ref=state["candidate_ref"], verification_ref=state["verification_ref"],
            target_contract_id=read_json(root, index["target"]["ref"])["contract_id"],
        )
        return {}, (
            resolved["target_complete"]
            and resolved["binding"]["target_contract_ref"] == index["target"]["ref"]
        )

    # Later dispatches change the current round, never the owner of a checked proof.
    checked = {}
    completed = set(state.get("completed_result_refs", ()))
    for candidate in state.get("accepted_candidate_refs", ()):
        folder = Path(candidate).parent
        owner = str(folder / "agent_result.json")
        if owner not in completed or candidate not in completed:
            raise ValueError("accepted candidate has no committed author")
        checked[candidate] = (owner, str(folder / "verification/verification.json"))
    phase = state.get("phase")
    candidate = state.get("candidate_ref")
    owner = state.get("last_specialist_result_ref")
    if candidate and owner in completed and (
        phase == "VERIFY" or (state.get("terminal_result") == "PASS" and not checked)
    ):
        checked[candidate] = (owner, "" if phase == "VERIFY" else state["last_verification_ref"])

    routes = {}
    target_complete = False
    for candidate, (owner, envelope) in checked.items():
        keys = [
            key for key, app in index["applications"].items()
            if app["result_ref"] == owner and app["argument_ref"] == candidate
            and app["obligation_id"] == "target"
            and app["obligation_version"] == index["obligations"]["target"]["version"]
            and app["target"] == index["target"]
        ]
        if not envelope:
            routes.update(dict.fromkeys(keys, ""))
            continue
        checkpoint = read_json(root, envelope)
        if (
            checkpoint["specialist_result_ref"] != owner
            or Path(owner).parent.name != f"round{checkpoint['round_index']}"
        ):
            raise ValueError("whole proof verification belongs to a different handoff")
        receipt = checkpoint["verification"]
        resolved = resolve_verification(
            root, receipt, target_contract_id=state["target_contract_id"], candidate_ref=candidate
        )
        if (
            resolved["status"] == "PASS"
            and resolved["binding"]["target_contract_ref"] == index["target"]["ref"]
        ):
            routes.update(dict.fromkeys(keys, receipt["verification_binding_ref"]))
            target_complete |= resolved["target_complete"]
    return routes, target_complete


def refresh_application_memory(root: Path) -> None:
    from pace.artifacts.workspace import _write_json_atomic
    from pace.contracts.research.memory import (
        application_is_approved,
        application_review_incomplete,
        application_review_bindings,
        check_binding,
        check_finding_record,
        enabled,
        load_application_review,
        read_json,
    )

    if not enabled(root):
        return
    index = read_json(root, RESEARCH_INDEX_REF)
    whole_routes, target_complete = whole_proof_reviews(root, index)
    # A manuscript review describes the original only. It never closes an assigned claim.
    for attempt in index["attempts"]:
        for manuscript in attempt.get("manuscripts", ()):
            source = manuscript["original_ref"]
            ref = str(Path(source).with_suffix(".verification.json"))
            manuscript.clear()
            manuscript.update(original_ref=source, status="PENDING")
            if (root / ref).is_file():
                try:
                    record = read_json(root, ref)
                    check_finding_record(root, source, read_json(root, index["target"]["ref"])["contract_id"], record)
                    verdict = record["verdict"]
                    manuscript.update(status=verdict["stage_status"], review_ref=ref,
                                      summary=verdict.get("summary", "")[:450],
                                      reuse_authorized=verdict["stage_status"] == "PASS" and verdict.get("reuse_authorized") is True)
                except (ValueError, OSError, KeyError, TypeError):
                    manuscript.update(status="INVALIDATED")
    for key, app in index["applications"].items():
        if app.get("status") == "REVIEWED_AS_WHOLE":
            app["status"] = "PROPOSED"
            app.pop("whole_verification_ref", None)
        obligation = index["obligations"][app["obligation_id"]]
        if obligation["version"] != app["obligation_version"]:
            app["status"] = "INVALIDATED"
            continue
        expected = application_review_bindings(app)
        try:
            for row in expected:
                check_binding(root, row)
        except (ValueError, OSError):
            app["status"] = "INVALIDATED"
            continue
        if whole_ref := whole_routes.get(key):
            app.update(status="REVIEWED_AS_WHOLE", whole_verification_ref=whole_ref)
            continue
        ref = str(
            Path(app["result_ref"]).parent
            / "verification"
            / f"application-{app['application_key']}.json"
        )
        try:
            record = load_application_review(root, app)
        except (ValueError, OSError):
            app["status"] = "INVALIDATED"
            continue
        if record is None:
            app["status"] = "PROPOSED"
            app.pop("review_ref", None)
            app.pop("review_text_ref", None)
            continue
        ref = read_json(root, ref)["verification_binding"]["ref"]
        if application_review_incomplete(app, record):
            app.update(status="PROPOSED", review_ref=ref)
            app.pop("review_text_ref", None)
            continue
        valid = application_is_approved(app, record)
        app.update(
            status="APPLICABLE" if valid else "NOT_ESTABLISHED",
            review_ref=ref,
            review_text_ref=(record.get("review_binding") or {}).get("ref", ""),
        )
    # A scoped application contributes evidence even when the literal target is open.
    closed = {
        app["obligation_id"] for app in index["applications"].values()
        if app["status"] == "APPLICABLE" and app["obligation_id"] != "target"
    }
    if target_complete:
        closed.add("target")
    for ident, obligation in index["obligations"].items():
        disposition = obligation.get("disposition", "OPEN")
        obligation["status"] = "CLOSED" if disposition == "OPEN" and ident in closed else disposition
    _write_json_atomic(root / RESEARCH_INDEX_REF, index)


def research_progress(index: dict, *, scoped_evidence: bool = False) -> tuple[dict, dict]:
    """Count mathematical attempts since progress at each scope, from committed data."""
    obligations = index["obligations"]
    changes = index.get("dependency_changes", {})
    counts = {}
    target_ref = changes.get("target", {}).get("ref", "")
    approved = {}
    for app in index["applications"].values():
        ident = app["obligation_id"]
        if (
            app["status"] in {"APPLICABLE", "REVIEWED_AS_WHOLE"}
            and app["obligation_version"] == obligations[ident]["version"]
            and obligations[ident].get("disposition", "OPEN") == "OPEN"
        ):
            approved.setdefault(app["result_ref"], []).append(app)

    credited = set()
    for number, attempt in enumerate(index["attempts"], 1):
        versions = attempt.get("related_versions", {})
        direct = {
            ident
            for ident in attempt["obligation_ids"]
            if not versions or obligations.get(ident, {}).get("version") == versions.get(ident)
        }
        ancestors = set()
        pending = list(direct)
        while pending:
            for parent in obligations[pending.pop()].get("parent_ids", ()):
                if (
                    parent not in ancestors
                    and versions.get(parent) == obligations[parent]["version"]
                ):
                    ancestors.add(parent)
                    pending.append(parent)
        current = direct | ancestors
        # Detached exploration still spends effort on the literal target.
        target_version = obligations["target"]["version"]
        if versions.get("target", target_version) == target_version:
            current.add("target")
        local = direct - ancestors - {"target"}
        gains = {}
        for app in approved.get(attempt["result_ref"], ()):
            ident = app["obligation_id"]
            # A second argument can improve the range or bound for the same
            # literal obligation. Replaying the same checked use counts once.
            key = ident
            if scoped_evidence:
                key = (ident, app["obligation_version"],
                       app.get("argument", {}).get("sha256") or app["argument_ref"],
                       app.get("work_order_ref", ""))
            if ident not in direct or key in credited:
                continue
            credited.add(key)
            gains[ident] = app["argument_ref"]
            for parent in current:
                used = any(
                    ident in group for group in obligations[parent].get("premise_groups", ())
                )
                required = (
                    obligations[ident]["kind"] == "TARGET_REQUIRED"
                    and parent in obligations[ident].get("parent_ids", ())
                )
                if used or required:
                    gains[parent] = app["argument_ref"]

        outcome = attempt["attempt"]["outcome"]
        for ident in current:
            if number <= changes.get(ident, {}).get("after_attempts", 0):
                continue
            if ident in gains or (ident in local and outcome == "LOCAL_RESULT"):
                counts[ident] = 0
                if ident == "target":
                    target_ref = gains[ident]
            elif outcome != "CONTEXT_GAP":
                counts[ident] = counts.get(ident, 0) + 1

    return counts, {
        "status": obligations["target"]["status"],
        "attempts_without_target_progress": counts.get("target", 0),
        "last_change_ref": target_ref,
    }


def _obligation_brief(row: dict, obligations: dict, *, show_routes: bool) -> dict:
    summary = {
        key: row[key] for key in (
            "id", "version", "kind", "branch_id", "status",
            "statement_ref", "statement_locator", "parent_ids",
        ) if key in row
    }
    if not show_routes:
        return summary
    if row.get("scope_ref") and row["scope_ref"] != row["statement_ref"]:
        summary["scope_ref"] = row["scope_ref"]
    if row.get("scope_locator") and (
        "scope_ref" in summary or row["scope_locator"] != row.get("statement_locator")
    ):
        summary["scope_locator"] = row["scope_locator"]
    groups = row.get("premise_groups", [])
    if row["status"] == "OPEN" and groups:
        def by_status(ids):
            result = {}
            for ident in ids:
                result.setdefault(obligations[ident]["status"], []).append(ident)
            return result

        # Factor only premises common to every alternative. Preserve group order
        # so an empty remainder still denotes a route through the shared premises.
        shared = set(groups[0]).intersection(*groups[1:]) if len(groups) > 1 else set()
        premises = {}
        if shared:
            premises["shared"] = by_status(i for i in groups[0] if i in shared)
        premises["one_of"] = [by_status(i for i in group if i not in shared) for group in groups]
        summary["route_premises"] = premises
    return summary


def research_brief(
    root: Path, *, focused=False, expand=False, recent_refs=(), index=None
) -> str:
    """Compact selection prompt; detailed manuscripts remain referenced on demand."""
    from pace.contracts.research.memory import enabled, read_json
    from pace.runtime.prompts import scope_aware_dispatch, shared_research, standard_research

    if not enabled(root):
        return ""
    if index is None:
        index = read_json(root, RESEARCH_INDEX_REF)
    if shared_research(root, methods_only=True):
        from pace.runtime.research_graph import brief
        return brief(root, index)
    scoped = scope_aware_dispatch(root)
    counts, target_progress = research_progress(index, scoped_evidence=scoped)
    show_routes = standard_research(root)
    obligations = index["obligations"]
    attempts = index["attempts"][-6:]
    if (
        focused
        and not expand
        and (scoped or target_progress["attempts_without_target_progress"] < 3)
    ):
        recent = set(recent_refs)
        attempts = [
            a for a in index["attempts"] if a["result_ref"] in recent
        ] or attempts[-1:]
        assigned = {i for a in attempts for i in a["obligation_ids"]}
        active = {"target", *assigned}
        for ident in tuple(active):
            row = obligations.get(ident, {})
            active.update(row.get("parent_ids", ()))
        if show_routes:
            # A ticket on one route must leave competing prerequisites visible.
            # Parent links describe intent; a consumer can also cite a premise
            # without being listed as its parent. A root-only ticket has no focus.
            root_only = active == {"target"}
            consumers = {
                ident for ident, row in obligations.items() if row["status"] == "OPEN"
                and (
                    (root_only and "target" in row.get("parent_ids", ()))
                    or any(not active.isdisjoint(group) for group in row.get("premise_groups", ()))
                )
            }
            active.update(consumers)
        sources = active.copy() if show_routes else {"target", *assigned}
        for ident in sources:
            row = obligations.get(ident, {})
            if not show_routes or row.get("status") == "OPEN":
                active.update(i for group in row.get("premise_groups", ()) for i in group)
        obligations = {i: row for i, row in obligations.items() if i in active}
    # Expose independent work even while the brief focuses on a different
    # subgraph. Closed prerequisites establish readiness to try, not the claim.
    ready = []
    checked_sources = {}
    if scoped:
        ready = [
            node["id"] for node in index["obligations"].values()
            if node["id"] != "target" and node["status"] == "OPEN" and (
                not node["premise_groups"] or any(
                    all(index["obligations"][i]["status"] == "CLOSED" for i in group)
                    for group in node["premise_groups"]
                )
            )
        ]
        # Include the statement and scope anchors of a ready sibling outside
        # the current subgraph, so selecting it needs no scan of the archive.
        obligations = {**obligations, **{i: index["obligations"][i] for i in ready if i not in obligations}}
        for app in index["applications"].values():
            arg = app.get("argument", {})
            if (app["status"] == "APPLICABLE" and arg.get("sha256") and app.get("review_ref")
                    and app["obligation_version"] == index["obligations"][app["obligation_id"]]["version"]):
                checked_sources.setdefault((arg["ref"], arg["sha256"]), []).append(app)

    def brief_node(row):
        summary = _obligation_brief(row, index["obligations"], show_routes=show_routes)
        if scoped and row["status"] == "OPEN":
            # The same immutable original can define a later Planner node.
            # Link the actual reviewed use without transferring its authority.
            uses = dict.fromkeys(
                (app["review_ref"], app["obligation_id"])
                for binding in row.get("bindings", ())
                for app in checked_sources.get((binding["ref"], binding["sha256"]), ())
                if app["obligation_id"] != row["id"]
            )
            if uses:
                summary["related_checked_uses"] = [
                    {"review_ref": ref, "obligation_id": ident} for ref, ident in uses
                ]
        return summary

    # When recent work circles one obstacle, surface the latest original from
    # each other recorded question or branch. The Director decides its merit.
    alternatives = []
    if focused and show_routes and target_progress["attempts_without_target_progress"] >= 3:
        recent = {a["result_ref"] for a in attempts}
        represented = set()
        for earlier in reversed(index["attempts"]):
            key = (earlier["branch_id"], tuple(sorted(earlier["obligation_ids"])),
                   earlier.get("research_problem_ref", ""))
            if key in represented:
                continue
            represented.add(key)
            if earlier["result_ref"] not in recent and (not scoped or any(
                index["obligations"][i]["status"] == "OPEN" for i in earlier["obligation_ids"]
                if i in index["obligations"]
            )):
                alternatives.append({
                    "obligation_ids": earlier["obligation_ids"],
                    "result_ref": earlier["result_ref"],
                    "attempt": earlier["attempt"],
                })
    return (
        "\nResearch memory (SEARCH_CONTEXT_ONLY; read bound evidence before reuse):\n"
        + json.dumps(
            {
                "obligations": [brief_node(o) for o in obligations.values()],
                **({"ready_from_recorded_premises": ready} if scoped else {}),
                "applicable_evidence": [
                    {
                        k: app[k]
                        for k in (
                            "obligation_id",
                            "obligation_version",
                            "argument_ref",
                            "work_order_ref",
                            "review_ref",
                            "review_text_ref",
                        )
                        if k in app
                    }
                    for app in index["applications"].values()
                    if app["status"] == "APPLICABLE"
                    and app["obligation_id"] in obligations
                    and app["obligation_version"]
                    == index["obligations"][app["obligation_id"]]["version"]
                ],
                "pending_applications": [
                    k
                    for k, a in index["applications"].items()
                    if a["status"] == "PROPOSED"
                ],
                "recent_attempts": [
                    {
                        k: a[k]
                        for k in (
                            "obligation_ids",
                            "obligation_versions",
                            "branch_id",
                            "change_ref",
                            "attempt",
                            "research_problem_ref",
                            "result_ref",
                        )
                        if k in a
                    }
                    for a in attempts
                ],
                **(
                    {"current_route_ref": index.get("current_route", {}).get("ref", "")}
                    if focused
                    else {}
                ),
                "target_progress": target_progress,
                **({"other_recorded_routes": alternatives} if alternatives else {}),
                "reassessment_due": [
                    k
                    for k, v in counts.items()
                    if v >= 3 and index["obligations"][k]["status"] == "OPEN"
                ],
                "note": "Reassessment is advisory. Inspect the original progress before changing course. Continue directly when there is a concrete next task.",
                "archive_ref": RESEARCH_INDEX_REF,
                "branch_costs": index.get("costs", {}).get("branches", {}),
            },
            ensure_ascii=False,
        )
    )


def update_research_costs(root: Path) -> None:
    """Consume each timing event once; role totals do not double-count nested spans."""
    from pace.artifacts.events import read_events
    from pace.artifacts.workspace import _write_json_atomic
    from pace.contracts.research.memory import enabled, read_json

    if not enabled(root) or not (root / RESEARCH_INDEX_REF).is_file():
        return
    index = read_json(root, RESEARCH_INDEX_REF)
    if "routes" not in index:
        return  # Timing remains in the event log, outside the research graph.
    cursor = index.get("cost_cursor", 0)
    costs = index.setdefault("costs", {})
    calls = costs.setdefault("calls", {})
    for event in read_events(root):
        if event["sequence"] <= cursor:
            continue
        if event["event_kind"] == "SEMANTIC_CALL_STARTED" and event.get("call_ref"):
            record = json.loads((root / event["call_ref"]).read_text())
            calls.setdefault(
                event["call_id"],
                {
                    "branch_id": record.get("branch_id", ""),
                    "obligation_ids": record.get("obligation_ids", []),
                    "role": record["role"],
                    "elapsed_seconds": None,
                    "transport_attempts": 0,
                },
            )
        elif event["event_kind"] == "TRANSPORT_TIMING":
            key = event.get("call_id") or event.get("metadata", {}).get("call_id")
            if key in calls:
                row = calls[key]
                row["elapsed_seconds"] = (row["elapsed_seconds"] or 0) + event[
                    "elapsed_seconds"
                ]
                row["transport_attempts"] += 1
        index["cost_cursor"] = event["sequence"]
    branches = {}
    for call in calls.values():
        row = branches.setdefault(
            call["branch_id"] or "unassigned",
            {
                "logical_calls": 0,
                "cumulative_call_seconds": 0,
                "missing_timing_calls": 0,
                "transport_attempts": 0,
            },
        )
        row["logical_calls"] += 1
        row["cumulative_call_seconds"] += call["elapsed_seconds"] or 0
        row["missing_timing_calls"] += call["elapsed_seconds"] is None
        row["transport_attempts"] += call["transport_attempts"]
    costs["branches"] = branches
    sessions = root / work_ref(root, "state/sessions.json")
    if sessions.is_file():
        rows = json.loads(sessions.read_text())
        costs["completed_session_seconds"] = sum(
            r["elapsed_seconds"] for r in rows if r.get("ended_at")
        )
        costs["session_measurement_complete"] = all(r.get("ended_at") for r in rows)
    _write_json_atomic(root / RESEARCH_INDEX_REF, index)


def commit_verified_progress(
    workdir: Path,
    verification_values: Iterable[Mapping[str, Any]],
    *,
    current_progress_ref: str = "",
) -> str:
    """Merge every task's evidence and project the selected candidate's state."""

    root = Path(workdir)
    current = root / "memory/verified_progress.json"
    local_refs = [
        value["verified_progress_ref"]
        for value in verification_values
        if value.get("verified_progress_ref")
    ]
    if not local_refs:
        return "memory/verified_progress.json" if current.is_file() else ""
    progress = json.loads(current.read_text(encoding="utf-8"))
    current_local = None
    for local_ref in local_refs:
        local = json.loads((root / local_ref).read_text(encoding="utf-8"))
        target_id = local["target_contract_id"]
        if (
            progress["target_contract_id"] != target_id
            or progress["target_contract_ref"] != local["target_contract_ref"]
        ):
            raise ValueError("local verified progress targets a different scope")
        for key in ("verified_relations", "rejected_relations"):
            rows = progress[key]
            for row in local[key]:
                if row not in rows:
                    rows.append(deepcopy(row))
        if not current_progress_ref or local_ref == current_progress_ref:
            current_local = local
    if current_local is not None:
        for key in (
            "current_blockers",
            "last_verification_ref",
            "last_proof_id",
            "last_proof_ref",
        ):
            progress[key] = deepcopy(current_local[key])
    RunWorkspace(root=root, problem_id="director-led").write_json(
        "memory/verified_progress.json",
        progress,
    )
    return "memory/verified_progress.json"


def initialize_turn_memory(
    workspace: RunWorkspace, *, context_manifest: dict | None = None
) -> None:
    if context_manifest is not None:
        initialize_memory(workspace, context_manifest=context_manifest)
    initialize_research_memory(workspace.root)


def commit_round_memory(
    *,
    workdir: Path,
    result_refs=(),
    verification_values=(),
    current_progress_ref: str = "",
) -> None:
    """Apply only parent-committed handoffs; saved receipts make replay idempotent."""
    root = Path(workdir)
    if verification_values:
        commit_verified_progress(
            root, verification_values, current_progress_ref=current_progress_ref
        )
    commit_memory_notes(
        root, result_refs=result_refs, verification_values=verification_values
    )
    commit_research_memory(root, result_refs)
