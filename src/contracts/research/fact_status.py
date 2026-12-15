"""Operator decisions suspend reuse. Historical files and verdicts are immutable."""

from pathlib import Path

from pace.artifacts.workspace import _write_json_atomic
from pace.contracts.research.memory import binding, check_binding, finding_premises, read_json

ACTIONS = "work/state/fact_actions.json"


def _actions(root):
    if not (root / ACTIONS).exists():
        return []
    actions = read_json(root, ACTIONS)["actions"]
    for row in actions:
        check_binding(root, row["source"])
        check_binding(root, row["receipt"])
    return actions


def _published(root):
    from pace.artifacts.results import FINDINGS_STATE_REF
    if not (root / FINDINGS_STATE_REF).is_file():
        return {}
    state = read_json(root, FINDINGS_STATE_REF)
    return {r["source_ref"]: r for r in (*state.get("publications", ()), *state["entries"])}


def restrictions(root):
    """Follow Host-bound premises only. Scope-specific applications check their own edges."""
    actions = _actions(root)
    if not actions:
        return {}
    blocked = {}
    for action in actions:
        source = action["source"]["ref"]
        if action["status"] == "CLEARED":
            blocked.pop(source, None)
        else:
            blocked[source] = action["status"]
    if not blocked:
        return {}
    from collections import defaultdict, deque

    dependents = defaultdict(set)
    queue = deque((ref, row["verification_ref"]) for ref, row in _published(root).items())
    visited = set()
    while queue:
        ref, receipt = queue.popleft()
        if (ref, receipt) in visited:
            continue
        visited.add((ref, receipt))
        record = read_json(root, receipt)
        for parent, review in finding_premises(record).items():
            dependents[parent].add(ref)
            if review == str(Path(parent).with_suffix(".verification.json")):
                queue.append((parent, review))
    affected = list(blocked)
    while affected:
        for dependent in dependents[affected.pop()]:
            if dependent not in blocked:
                blocked[dependent] = "NEEDS_RECHECK"
                affected.append(dependent)
    return blocked


def require_active(root, refs):
    blocked = restrictions(root)
    for ref in refs:
        if ref in blocked:
            raise ValueError(f"{blocked[ref]}: cannot reuse {ref}")


def fact_action(ws, action, selector="", reason=""):
    if action == "list":
        blocked = restrictions(ws.root)
        return [{"id": row["finding_id"], "source": ref, "status": blocked.get(ref, "NO_HOLD")}
                for ref, row in _published(ws.root).items()]
    if not selector.strip() or not reason.strip():
        raise ValueError("A fact ID or source path and a reason are required")
    with ws.execution_lock():
        rows = _published(ws.root)
        selected = rows.get(selector)
        if not selected:
            from pace.artifacts.results import finding_entries
            selected = next((r for r in finding_entries(ws.root, require_document=False) if r["finding_id"] == selector), None)
        if not selected:
            raise ValueError("unknown published fact")
        root = ws.root
        ref = selected["source_ref"]
        receipt = selected["verification_ref"]
        record = read_json(root, receipt)
        if record.get("draft_ref") != ref or record["verdict"]["stage_status"] != "PASS":
            raise ValueError("only a reviewed fact can be challenged")
        check_binding(root, record["source_binding"])
        before = restrictions(root)
        status = {"challenge": "CHALLENGED", "revoke": "REVOKED", "clear": "CLEARED"}[action]
        if before.get(ref) == "REVOKED":
            raise ValueError("a revoked proof requires a new independently reviewed version")
        if action == "clear" and before.get(ref) != "CHALLENGED":
            raise ValueError("only an open challenge may be cleared")
        actions = _actions(root)
        actions.append({"source": binding(root, ref), "receipt": binding(root, receipt),
                        "status": status, "reason": reason.strip()})
        _write_json_atomic(root / ACTIONS, {"actions": actions})
        from pace.artifacts.results import FINDINGS_CATALOG_REF, FINDINGS_LIBRARY_REF
        if any((root / path).is_file() for path in (FINDINGS_CATALOG_REF, FINDINGS_LIBRARY_REF)):
            from pace.orchestrator.results import refresh_findings_indexes
            refresh_findings_indexes(root, incremental=True)
        return {"source": ref, "action": status, "holds": restrictions(root)}
