"""Read-only navigation over PACE's existing committed memory and evidence."""

from __future__ import annotations

import json
from pathlib import Path

from pace.contracts.research.fact_status import restrictions
from pace.contracts.research.memory import public_file
from pace.runtime.retrieval import glossary, rank

from pace.artifacts.results import finding_entries
from pace.artifacts.workspace import work_ref
from pace.contracts.research.memory import (
    checked_finding_statement, digest, finding_premises, read_json,
)


MEMORY_ROLES = {"RESEARCH", "WHOLE_PROVER", "COUNTEREXAMPLE_EXPLORER",
                "GLOBAL_RESEARCH_DIRECTOR", "PLANNER", "RCI_CONJECTURE_EXPLORER",
                "RCI_MECHANISM_EXPLORER"}


def _facts(view):
    root = view.root
    target_ref = work_ref(root, "input/target_contract.json")
    target = read_json(root, target_ref)["contract_id"] if (root / target_ref).is_file() else None
    facts = {}
    held = restrictions(root)
    for entry in finding_entries(root):
        source, receipt = entry["source_ref"], entry["verification_ref"]
        if not (view.readable(source) and view.readable(receipt)):
            continue
        row = {"kind": "finding", "id": entry["finding_id"], "source_ref": source,
               "verification_ref": receipt, "status": "CONTEXT_ONLY", "used_by": []}
        facts[source] = row
        try:
            record = read_json(root, receipt)
            row["receipt_digest"] = digest(record)
            row["summary"] = (record.get("verdict", {}).get("summary") or "")[:700]
            if target and checked_finding_statement(root, source, receipt, target_id=target):
                row["status"] = "REUSABLE_WITHIN_CHECKED_SCOPE"
            row["checked_inputs"] = [ref for ref, review in finding_premises(record).items()
                        if view.readable(ref) and view.readable(review)]
        except (ValueError, KeyError, OSError):
            row["status"] = "STALE_OR_UNAVAILABLE"
            row.pop("summary", None)
        if source in held:
            row["status"] = held[source]
    for row in facts.values():
        for ref in row.get("checked_inputs", []):
            if ref in facts:
                facts[ref]["used_by"].append(row["id"])
    for source, row in reversed(facts.items()):
        seen = set()
        todo = list(row.get("checked_inputs", ()))
        while todo:
            parent = todo.pop()
            if parent not in seen and parent in facts and parent != source:
                seen.add(parent)
                todo.extend(facts[parent].get("checked_inputs", ()))
        row["upstream_ids"] = sorted(facts[ref]["id"] for ref in seen)
        yield row


def _text(view, ref):
    if not ref or not view.readable(ref):
        return ""
    try:
        return public_file(view.root, ref).read_text(encoding="utf-8")
    except (ValueError, OSError):
        return ""


def _definitions(view):
    refs = dict.fromkeys(entry["source_ref"] for entry in finding_entries(view.root))
    for directory in view.committed:
        ref = str(Path(directory) / "agent_result.json")
        raw = _text(view, ref)
        if raw:
            result = json.loads(raw)
            if result.get("status") == "SUCCEEDED":
                refs.update(dict.fromkeys([result.get("deliverable_ref"), *result.get("manuscript_refs", ())]))
    held = restrictions(view.root)
    yield from glossary((ref, _text(view, ref)) for ref in refs if ref and ref not in held)



def prior_attempts(root):
    from pace.contracts.research.memory import check_binding
    from pace.orchestrator.memory import ATTEMPT_HISTORY
    from pace.artifacts.workspace import is_rci_critic_material

    if not (root / ATTEMPT_HISTORY).is_file():
        return
    for owner, item in read_json(root, ATTEMPT_HISTORY).items():
        folder = Path(owner).parent
        if not (folder.name.startswith("round") and folder.name[5:].isdigit()
                and folder.parent.parent == Path("work") and folder.parent.name.startswith("turn")):
            continue
        refs = []
        for row in item["bindings"]:
            ref = row["ref"]
            if not Path(ref).is_relative_to(folder) or is_rci_critic_material(ref):
                continue
            try:
                check_binding(root, row)
            except (OSError, ValueError):
                continue
            refs.append(ref)
        if refs:
            yield {**item, "prior_target": item["target_ref"], "prior_refs": refs}


def _records(view, kind):
    if kind in {"all", "definition"}:
        yield from _definitions(view)
    if kind in {"all", "finding"}:
        yield from _facts(view)
    ref = "memory/research_index.json"
    if kind in {"all", "obligation", "attempt"} and view.readable(ref) and (view.root / ref).is_file():
        index = read_json(view.root, ref)
        if kind != "attempt":
            obligations = index["obligations"]
            consumers = {}
            for ident, row in obligations.items():
                for group in row.get("premise_groups", ()):
                    for premise in group:
                        consumers.setdefault(premise, set()).add(ident)
            for ident, row in obligations.items():
                if "parent_ids" not in row:
                    yield {"kind": "obligation", "id": ident, "status": row["status"],
                           "statement_ref": row["statement_ref"] if view.readable(row["statement_ref"]) else None}
                    continue
                yield {"kind": "obligation", "id": ident, "version": row["version"],
                       "status": row["status"], "parent_ids": row["parent_ids"],
                       "one_of_all_required": row["premise_groups"],
                       "used_by": sorted(consumers.get(ident, ())),
                       "statement_ref": row["statement_ref"] if view.readable(row["statement_ref"]) else None}
        if kind != "obligation":
            for item in reversed([*getattr(view, "prior_attempts", ()), *index["attempts"]]):
                attempt = item["attempt"]
                refs = [item["change_ref"], attempt.get("obstacle_ref"), attempt.get("reopen_condition_ref")]
                if "prior_target" in item:
                    refs = [r if r in item["prior_refs"] else None for r in refs]
                yield {"kind": "attempt", "obligations": item["obligation_ids"],
                       **({"past_target_context_only": item["prior_target"]} if "prior_target" in item else {}),
                       "outcome": attempt["outcome"], **({"branch": item["branch_id"]} if "branch_id" in item else {}),
                       "refs": [r for r in refs if r and view.readable(r)],
                       "obstacle": _text(view, refs[1])[:450],
                       "reopen_when": _text(view, refs[2])[:350]}
    ref = "memory/verified_progress.json"
    if kind in {"all", "progress"} and view.readable(ref) and (view.root / ref).is_file():
        progress = read_json(view.root, ref)
        for key in ("current_blockers", "rejected_relations", "verified_relations"):
            for i, row in reversed(list(enumerate(progress.get(key, ())))):
                yield {"kind": "progress", "category": key, "ref": ref, "index": i,
                       "preview": json.dumps(row, ensure_ascii=False)[:800]}


def search_memory(view, query="", kind="all", offset=0, **options):
    if kind == "graph":
        from pace.runtime import research_graph

        if not research_graph.graph_enabled(view) or options.keys() - {"focus", "after"}:
            raise ValueError("invalid or unavailable research graph query")
        result = research_graph.inspect(view.root, query=query, offset=offset,
                                        focus=options.get("focus", "target"), after=options.get("after", 0))
        return research_graph.remember_read(view, dict(options, kind=kind, query=query, offset=offset), result)
    if options:
        raise ValueError("graph filters require kind=graph")
    if view.declared_only or view.blind or view.role not in MEMORY_ROLES:
        raise ValueError("research memory is not available in this role")
    if (kind not in {"all", "finding", "obligation", "attempt", "progress", "definition"}
            or not isinstance(query, str) or type(offset) is not int or offset < 0):
        raise ValueError("invalid memory search")
    def documents():
        for row in _records(view, kind):
            refs = [row.get("source_ref"), row.get("statement_ref"), *row.get("refs", ())]
            if row["kind"] == "definition":
                refs = []
            text = "\n".join([json.dumps(row, ensure_ascii=False), *(_text(view, r) for r in refs)])
            yield row, text

    matches = rank(query, documents()) if query.strip() else _records(view, kind)
    page = []
    for i, row in enumerate(matches):
        if i >= offset:
            page.append(row)
        if len(page) == 9:
            break
    return {"authority": "SEARCH_CONTEXT_ONLY", "matches": page[:8],
            "next_offset": offset + 8 if len(page) > 8 else None}

def dispatch_notes(root, inputs):
    """Supply a small number of past obstacles and definition variants before scheduling."""
    from pace.runtime.chat_api import WorkspaceTools

    view = WorkspaceTools(root, {"role": "GLOBAL_RESEARCH_DIRECTOR",
                                "input_refs": inputs["required_refs"], "archive_refs": inputs["archive_refs"]})
    attempts = list(_records(view, "attempt"))
    query = " ".join(list(inputs.get("open_obligations", {}))[:12])
    query += " " + _text(view, work_ref(root, "input/problem.md"))[:900]
    past = rank(query, ((row, json.dumps(row, ensure_ascii=False)) for row in attempts
                        if row["obstacle"] or row["reopen_when"]))
    conflicts = [row for row in _definitions(view) if row["compare_scopes"]]
    return {"prior_obstacles": (past or [row for row in attempts if row["obstacle"]])[:3],
            "compare_definitions": conflicts[:4], "do_not_reuse": restrictions(root)}
