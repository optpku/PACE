"""Versioned research records. These checks validate references, never mathematics."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path, PureWindowsPath
from urllib.parse import quote, unquote

from pace.artifacts.workspace import is_call_path, is_rci_critic_material, path_has_symlink_component, work_ref
from pace.runtime.schema import STRING, STRING_LIST, array_of, closed_object, validate_json_instance

ROUTE_VERSION = "route_relations/v1"
ROOT_ROUTE_GUIDANCE = (
    "The root target is fixed. Never declare or edit id=\"target\" in obligations. "
    "Reference it in parent_ids. To group alternative proofs of the whole target, "
    "put premise_groups on a new ROUTE_SUFFICIENT node with parent_ids=[\"target\"]."
)
ROUTE_DISPOSITIONS = ("OPEN", "DEFERRED", "SUPERSEDED")
ROUTE_CLAIM_FIELDS = ("id", "kind", "parent_ids", "premise_groups")
ROUTE_SOURCE_FIELDS = ("branch_id", "statement_ref", "scope_ref")
ROUTE_OBLIGATION_SCHEMA = closed_object({
    "id": STRING,
    "kind": {**STRING, "enum": ["TARGET_REQUIRED", "ROUTE_SUFFICIENT"]},
    "parent_ids": STRING_LIST,
    "premise_groups": array_of(array_of(STRING, min_items=1)),
    "branch_id": STRING,
    "statement_ref": STRING,
    "scope_ref": STRING,
    "statement_locator": STRING,
    "scope_locator": STRING,
    "disposition": {**STRING, "enum": list(ROUTE_DISPOSITIONS)},
}, required=(*ROUTE_CLAIM_FIELDS, *ROUTE_SOURCE_FIELDS))
ROUTE_RELATIONS_SCHEMA = closed_object({
    "schema_version": {**STRING, "enum": [ROUTE_VERSION]},
    "change_ref": STRING,
    "obligations": array_of(ROUTE_OBLIGATION_SCHEMA),
})

OUTCOMES = {
    "APPLICATION_PROPOSED",
    "LOCAL_RESULT",
    "METHOD_OBSTRUCTION",
    "NOT_ESTABLISHED",
    "CONTEXT_GAP",
}


def digest(value) -> str:
    data = (
        value
        if isinstance(value, bytes)
        else json.dumps(value, sort_keys=True, ensure_ascii=False).encode()
    )
    return hashlib.sha256(data).hexdigest()


def read_json(root: Path, ref: str) -> dict:
    return json.loads(public_file(root, ref).read_text(encoding="utf-8"))


def public_file(root: Path, ref: str) -> Path:
    if (
        not isinstance(ref, str)
        or not ref
        or ref != ref.strip()
        or "\\" in ref
        or Path(ref).is_absolute()
        or PureWindowsPath(ref).drive
        or any(p in {"", ".", ".."} for p in ref.split("/"))
        or is_call_path(Path(ref))
        or any(p.startswith("private_") for p in Path(ref).parts)
    ):
        raise ValueError(f"invalid public research reference: {ref!r}")
    root = Path(root).resolve()
    path = root / ref
    if (
        path_has_symlink_component(root, path)
        or not path.is_file()
        or not path.resolve().is_relative_to(root)
    ):
        raise ValueError(f"missing or unsafe research reference: {ref}")
    return path


def binding(root: Path, ref: str, *, kind="MATHEMATICAL_SOURCE") -> dict:
    row = {
        "ref": ref,
        "sha256": digest(public_file(root, ref).read_bytes()),
        "kind": kind,
    }
    # This snapshot is committed by the Host before a batch is reserved.
    # Its round directory may subsequently hold a still-running author task.
    if re.fullmatch(r"work/turn\d+/round\d+/progress_snapshot\.json", ref):
        return row
    for parent in (root / ref).parents:
        if parent == root:
            break
        if (parent / "assignment/task.json").is_file():
            row["source_result_ref"] = str(
                parent.relative_to(root) / "agent_result.json"
            )
            break
    return row


def check_binding(root: Path, row: dict) -> None:
    if binding(root, row["ref"])["sha256"] != row["sha256"]:
        raise ValueError(f"research input version changed: {row['ref']}")


def check_source_ownership(root: Path, row: dict, *, local_result_ref="") -> None:
    """Cross-task mathematical inputs come from parent-committed owners."""
    owner = row.get("source_result_ref", "")
    if not owner or owner == local_result_ref:
        return
    turn = Path(owner).parts[1]
    state_path = root / work_ref(root, "state/director_state.json", turn_id=turn)
    state = json.loads(state_path.read_text()) if state_path.is_file() else {}
    if owner not in state.get("completed_result_refs", []):
        proof_path = root / work_ref(root, "state/proof_state.json", turn_id=turn)
        if (
            not state_path.is_file()
            and proof_path.is_file()
            and (root / owner).is_file()
        ):
            proof = json.loads(proof_path.read_text())
            result = read_json(root, owner)
            if result.get("status") == "SUCCEEDED" and result.get(
                "deliverable_ref"
            ) in proof.get("completed_refs", []):
                return
        raise ValueError(f"source belongs to an uncommitted task: {row['ref']}")


def enabled(root: Path) -> bool:
    path = Path(root) / work_ref(root, "state/research_execution_policy.json")
    if not path.is_file():
        return False
    policy = json.loads(path.read_text())
    if policy.get("schema_version") != "research_execution_policy/v1" or policy.get("mode") not in {"research", "proof"}:
        raise ValueError("invalid research execution policy")
    return True


def identifiers(value, field) -> list[str]:
    if (
        not isinstance(value, list)
        or any(not isinstance(x, str) or not x.strip() for x in value)
        or len(value) != len(set(value))
    ):
        raise ValueError(f"{field} requires unique nonempty strings")
    return value


def _reference_field_errors(root: Path, value) -> list[dict]:
    errors = []

    def visit(node, pointer=""):
        if isinstance(node, dict):
            for key, child in node.items():
                location = pointer + "/" + key
                refs = (
                    [child]
                    if key.endswith("_ref")
                    else child
                    if key.endswith("_refs") and isinstance(child, list)
                    else None
                )
                if refs is None:
                    visit(child, location)
                    continue
                for index, ref in enumerate(refs):
                    if ref == "":
                        continue  # Required references are checked by their owner.
                    try:
                        public_file(root, ref)
                    except (ValueError, OSError, TypeError) as exc:
                        errors.append(
                            {
                                "json_pointer": location
                                + (f"/{index}" if key.endswith("_refs") else ""),
                                "message": str(exc),
                            }
                        )
        elif isinstance(node, list):
            for index, child in enumerate(node):
                visit(child, pointer + f"/{index}")

    visit(value)
    return errors


def check_reference_fields(root: Path, value) -> None:
    """Collect malformed file references before any route/delta is committed."""
    errors = _reference_field_errors(root, value)
    if errors:
        raise ValueError(
            "Repair all file references as exact paths, without annotations: "
            + json.dumps(errors, ensure_ascii=False)
        )


def check_source_locator(path: Path, locator: str) -> None:
    """Resolve a recorded section or unique JSON record identity."""
    if not isinstance(locator, str) or not locator.startswith("#") or not locator[1:]:
        raise ValueError("route locator must be a nonempty #anchor")
    anchor = unquote(locator[1:])
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        nodes = [json.loads(text)]
        matches = 0
        while nodes:
            node = nodes.pop()
            if isinstance(node, dict):
                if any(node.get(key) == anchor for key in ("id", "clause_id")):
                    matches += 1
                nodes.extend(node.values())
            elif isinstance(node, list):
                nodes.extend(node)
        if matches != 1:
            raise ValueError(
                f"route locator must identify one JSON record: {path.name}{locator}"
            )
        return
    explicit = re.findall(r"<[^>]+\b(?:id|name)\s*=\s*[\"\']([^\"\']+)[\"\']", text)
    explicit += re.findall(r"\{#([^\s}]+)\}", text)
    headings = []
    for heading in re.findall(r"^#{1,6}\s+(.+?)\s*#*\s*$", text, re.M):
        heading = re.sub(r"<[^>]+>", "", heading).lower()
        headings.append(re.sub(r"[^\w\-\s]", "", heading).replace(" ", "-"))
    if anchor not in (*explicit, *headings):
        raise ValueError(
            f"route locator does not identify an existing section: {path.name}{locator}"
        )


def _initial_route_group(rows: list, route_ref: str, branch_id: str) -> dict | None:
    """Recognize a grouping of top-level proposals, never a new root definition."""
    if not all(isinstance(row, dict) and isinstance(row.get("id"), str) for row in rows):
        return None
    by_id = {row["id"]: row for row in rows}
    proposal = by_id.get("target")
    if not proposal or len(by_id) != len(rows):
        return None
    groups = proposal.get("premise_groups")
    allowed = {
        "id": "target", "premise_groups": groups,
        "kind": "TARGET_REQUIRED", "parent_ids": [], "branch_id": branch_id,
        "statement_ref": route_ref, "scope_ref": route_ref,
    }
    if any(key not in allowed or value != allowed[key] for key, value in proposal.items()):
        return None  # Different source, disposition, host fields or scope.
    if not isinstance(groups, list) or not groups:
        return None
    # Never capture an existing ID or make a dangling reference valid.
    new_id = "route-to-target"
    if new_id in by_id:
        return None
    direct = set()
    for ident, node in by_id.items():
        parents = node.get("parent_ids", [])
        premises = node.get("premise_groups", [])
        if not isinstance(parents, list) or not isinstance(premises, list):
            return None
        if new_id in parents or any(not isinstance(g, list) or new_id in g for g in premises):
            return None
        if "target" in parents:
            direct.add(ident)
    for group in groups:
        if not group or any(not isinstance(i, str) or i not in direct for i in group):
            return None
    return {**proposal, "id": new_id, "kind": "ROUTE_SUFFICIENT", "parent_ids": ["target"]}


def repair_route_references(root: Path, ref: str, *, route_ref="", branch_id="", registered=None,
                            initial_target=False) -> list[dict]:
    """Normalize unambiguous Planner fields before requesting any model correction."""
    from pace.artifacts.workspace import _write_json_atomic

    path = public_file(root, ref)
    if (path.parent / "memory_commit.json").exists():
        return []  # Committed evidence is immutable.
    original = read_json(root, ref)
    if not isinstance(original, dict) or original.get("schema_version", ROUTE_VERSION if route_ref else None) != ROUTE_VERSION:
        return []
    data = json.loads(json.dumps(original))
    errors = []
    if route_ref:
        data.setdefault("schema_version", ROUTE_VERSION)
        if data.setdefault("change_ref", route_ref) != route_ref:
            errors.append({"json_pointer": "/change_ref", "message": f"Use the assigned Planner manuscript {route_ref}."})
    changes = []
    rows = data.get("obligations")
    if not isinstance(rows, list):
        rows = []
    if initial_target and route_ref and branch_id and not registered:
        group = _initial_route_group(rows, route_ref, branch_id)
        if group:
            index = next(i for i, row in enumerate(rows) if row["id"] == "target")
            rows[index] = group
            changes.append({"json_pointer": f"/obligations/{index}", "before": "target",
                            "after": group["id"], "kind": group["kind"], "parent_ids": ["target"]})
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            continue
        if row.get("id") == "target":
            errors.append({"json_pointer": f"/obligations/{index}/id", "message": ROOT_ROUTE_GUIDANCE})
            continue
        if route_ref:
            if (registered and isinstance(row.get("id"), str) and row["id"] in registered
                    and row.keys() <= {"id", "parent_ids", "premise_groups", "disposition", "status"}):
                # Edge edits refer to the dispatched graph. Inherit definitions
                # from that snapshot only, including the precise original locators.
                previous = registered[row["id"]]
                fields = (*ROUTE_CLAIM_FIELDS, *ROUTE_SOURCE_FIELDS, "statement_locator", "scope_locator")
                inherited = {key: previous[key] for key in fields if key not in row and key in previous}
                if "disposition" not in row and "status" not in row:
                    inherited["disposition"] = previous.get("disposition", "OPEN")
                row.update(inherited)
                changes.append({"json_pointer": f"/obligations/{index}", "inherited_fields": list(inherited)})
            row.setdefault("branch_id", branch_id)
            row.setdefault("statement_ref", route_ref)
            if "status" in row:
                pointer = f"/obligations/{index}/status"
                status = row.pop("status")
                if status not in ROUTE_DISPOSITIONS:
                    errors.append({"json_pointer": pointer, "message":
                        f"Planner may propose disposition {', '.join(ROUTE_DISPOSITIONS)}. Only independent review can close a claim."})
                elif row.setdefault("disposition", status) != status:
                    errors.append({"json_pointer": pointer, "message":
                        f"Conflicts with /obligations/{index}/disposition. Specify the intended disposition once."})
                else:
                    changes.append({"json_pointer": pointer, "before": status,
                                    "after_field": "disposition", "after": status})
        for field in ("statement", "scope"):
            if route_ref and field == "scope" and "scope_ref" not in row:
                row["scope_ref"] = row["statement_ref"]
                if "statement_locator" in row:
                    row.setdefault("scope_locator", row["statement_locator"])
            key, locator_key = field + "_ref", field + "_locator"
            value = row.get(key)
            if not isinstance(value, str) or "#" not in value:
                continue
            file_ref, _, fragment = value.partition("#")
            # A literal filename containing # takes precedence over URL syntax.
            try:
                public_file(root, value)
                continue
            except ValueError:
                pass
            locator = "#" + fragment
            try:
                source = public_file(root, file_ref)
                check_source_locator(source, locator)
                if row.get(locator_key, locator) != locator:
                    raise ValueError("conflicting route reference and section locator")
            except (ValueError, OSError) as exc:
                errors.append(
                    {"json_pointer": f"/obligations/{index}/{key}", "message": str(exc)}
                )
                continue
            row[key], row[locator_key] = file_ref, locator
            changes.append(
                {
                    "json_pointer": f"/obligations/{index}/{key}",
                    "before": value,
                    "after": file_ref,
                    "locator": locator,
                }
            )
    if errors:
        errors.extend(_route_field_errors(root, data))
        raise ValueError("Invalid Planner fields: " + json.dumps(errors, ensure_ascii=False))
    if changes:
        # Persist the original JSON before replacing its control representation.
        # Replaying after either write is idempotent; original manuscripts are untouched.
        audit = path.with_name("route_reference_repairs.json")
        history = json.loads(audit.read_text()) if audit.exists() else []
        repair = {
            "before_sha256": digest(original),
            "after_sha256": digest(data),
            "changes": changes,
            "original": original,
        }
        if not any(
            item["before_sha256"] == repair["before_sha256"] for item in history
        ):
            _write_json_atomic(audit, [*history, repair])
    if data != original:
        _write_json_atomic(path, data)
    return changes


def _route_field_errors(root: Path, data) -> list[dict]:
    messages = {"required": "missing required field", "declared semantic property": "unexpected field"}
    errors = []
    for issue in validate_json_instance(data, ROUTE_RELATIONS_SCHEMA):
        pointer, expected = issue["json_pointer"], issue["expected"]
        message = messages.get(expected, expected)
        if expected == "declared semantic property" and pointer.rsplit("/", 1)[-1] in {"version", "bindings", "status"}:
            message = "Host-computed field. Submit claim, sources and optional disposition."
        errors.append({"json_pointer": pointer, "message": message})
    return errors + _reference_field_errors(root, data)


def prepare_outcomes(root: Path, ref: str, known: dict, *, methods_only=False) -> dict:
    """Register only the optional outcome graph. A brief alone changes no route."""
    path = public_file(root, ref)
    try:
        brief = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(brief, dict) or "outcomes" not in brief:
            return {}
        outcomes = brief["outcomes"]
        if not isinstance(outcomes, list):
            raise ValueError("outcomes must be a list")
        rows = []
        for item in outcomes:
            if not isinstance(item, dict):
                raise ValueError("each outcome needs an id and completion_target")
            ident = item.get("id")
            if methods_only and isinstance(ident, str) and (ident == "*" or re.fullmatch("[gmf]-[0-9a-f]{16}", ident)):
                raise ValueError("outcome ID reserved for a graph contribution")
            if not isinstance(ident, str) or not ident.strip() or ident != ident.strip() or ident in known:
                raise ValueError(f"expected a new outcome id, got {ident!r}")
            if not isinstance(item.get("completion_target"), str) or not item["completion_target"].strip():
                raise ValueError(f"{ident} needs a completion_target")
            needs = identifiers(item.get("requires", []), f"{ident}.requires")
            if any(i == "target" or (i in known and known[i]["kind"] != "TARGET_REQUIRED") for i in needs):
                raise ValueError(f"{ident} can require only other outcomes")
            locator = "#" + quote(ident, safe="")
            rows.append({
                "id": ident, "kind": "TARGET_REQUIRED", "branch_id": f"b-{ident}",
                "parent_ids": ["target"], "premise_groups": [needs] if needs else [],
                "statement_ref": ref, "scope_ref": ref,
                "statement_locator": locator, "scope_locator": locator,
            })
        data = {"schema_version": ROUTE_VERSION, "change_ref": ref, "obligations": rows}
        graph = _prepare_route(root, ref, known, data, scoped_versions=True)
        if methods_only:
            for node in graph["obligations"]:
                del node["parent_ids"], node["branch_id"]
        return {"outcomes": graph["obligations"]}
    except ValueError as exc:
        # Keep the original brief readable. Never publish part of a malformed graph.
        return {"framing_warning": f"Outcome DAG skipped for {ref}: {exc}"}


def prepare_route(root: Path, ref: str, known: dict, *, scoped_versions: bool = False) -> dict:
    """Bind proposed relations; parent edges do not grant implication authority."""
    return _prepare_route(root, ref, known, read_json(root, ref), scoped_versions=scoped_versions)


def _prepare_route(root: Path, ref: str, known: dict, data: dict, *, scoped_versions: bool) -> dict:
    errors = _route_field_errors(root, data)
    if errors:
        raise ValueError("Invalid Planner fields: " + json.dumps(errors, ensure_ascii=False))
    if not data["change_ref"]:
        errors.append({"json_pointer": "/change_ref", "message": "Use the Planner manuscript path."})
    result, ids = [], set()
    owner = binding(root, ref).get("source_result_ref", "")
    for index, row in enumerate(data["obligations"]):
        pointer = f"/obligations/{index}"
        if row["id"] == "target":
            errors.append({"json_pointer": pointer + "/id", "message": ROOT_ROUTE_GUIDANCE})
        disposition = row.get("disposition", "OPEN")
        for key in ("id", "branch_id"):
            if not row[key].strip():
                errors.append({"json_pointer": f"{pointer}/{key}", "message": "Expected a nonempty identity."})
        if row["id"] in ids:
            errors.append({"json_pointer": pointer + "/id", "message": f"Duplicate obligation {row['id']}."})
        ids.add(row["id"])
        refs = []
        for field in ("statement", "scope"):
            key = field + "_ref"
            try:
                source = binding(root, row[key])
                if is_rci_critic_material(source["ref"]):
                    raise ValueError("route obligations must state their own scope outside RCI Critic material")
                check_source_ownership(root, source, local_result_ref=owner)
                key = field + "_locator"
                if key in row:
                    locator = row[key]
                    check_source_locator(public_file(root, source["ref"]), locator)
                    source["locator"] = locator
                refs.append(source)
            except (ValueError, OSError) as exc:
                errors.append({"json_pointer": f"{pointer}/{key}", "message": str(exc)})
        if len(refs) != 2:
            continue
        if scoped_versions:
            # Each group is a conjunction, and the groups are alternatives.
            # Consumers describe intended uses. They cannot certify a new use
            # or revoke a review of this statement in its original scope.
            groups = _premise_alternatives(row)
            version = digest({"bindings": refs, "kind": row["kind"], "premise_groups": groups})
            previous = known.get(row["id"])
            if (previous and previous.get("bindings") == refs and previous["kind"] == row["kind"]
                    and _premise_alternatives(previous) == groups):
                # Existing receipts, including those from the older version
                # scheme, bind this exact identifier. Keep them replayable.
                version = previous["version"]
        else:
            version = digest({"bindings": refs, "kind": row["kind"],
                              "parent_ids": row["parent_ids"], "premise_groups": row["premise_groups"]})
        result.append(
            {
                **row,
                "disposition": disposition,
                "version": version,
                "bindings": refs,
                "status": disposition,
            }
        )
    all_ids = ids | set(known)
    for index, row in enumerate(data["obligations"]):
        groups = [("parent_ids", row["parent_ids"]), *(
            (f"premise_groups/{j}", group) for j, group in enumerate(row["premise_groups"])
        )]
        for field, dependencies in groups:
            if len(set(dependencies)) != len(dependencies):
                errors.append({"json_pointer": f"/obligations/{index}/{field}", "message": "Use distinct node IDs."})
            for j, ident in enumerate(dependencies):
                if not ident.strip() or ident not in all_ids or ident == row["id"]:
                    errors.append({"json_pointer": f"/obligations/{index}/{field}/{j}",
                                   "message": f"Unknown or self-dependent obligation {ident}."})
        if row["id"] in known and row["kind"] != known[row["id"]]["kind"]:
            errors.append({"json_pointer": f"/obligations/{index}/kind",
                           "message": f"Keep the registered kind of {row['id']}."})
    if errors:
        raise ValueError("Invalid Planner obligations: " + json.dumps(errors, ensure_ascii=False))
    # Route premises are acyclic; parent links describe intent, not proof edges.
    graph = {
        k: [x for g in v.get("premise_groups", []) for x in g] for k, v in known.items()
    }
    graph.update({r["id"]: [x for g in r["premise_groups"] for x in g] for r in result})

    def visit(node, active, done):
        if node in active:
            raise ValueError(f"cyclic obligation prerequisites through {node}; check premise_groups")
        if node in done:
            return
        for nxt in graph.get(node, []):
            visit(nxt, active | {node}, done)
        done.add(node)

    done = set()
    for node in graph:
        visit(node, set(), done)
    return {"obligations": result, "change": binding(root, data["change_ref"])}


def _premise_alternatives(row: dict) -> list[tuple[str, ...]]:
    return sorted({tuple(sorted(group)) for group in row["premise_groups"]})


def prepare_delta(root: Path, ref: str, obligations: dict) -> dict:
    return prepare_delta_payload(
        root,
        read_json(root, ref),
        obligations,
        local_result_ref=binding(root, ref).get("source_result_ref", ""),
    )


def application_review_bindings(app: dict) -> list[dict]:
    """Bind an application to its exact target, manuscript, premises and scope."""
    bindings = [
        app["target"],
        app["argument"],
        *app["premises"],
        *app["obligation_bindings"],
    ]
    return list({digest(row): row for row in bindings}.values())


def commissioned_scope_ref(item: dict) -> str | None:
    """Return the work order only when it defines the judgment in this frozen request."""
    order = item.get("work_order", {})
    return order["ref"] if order.get("kind") == "LOCAL_APPLICATION_SCOPE" else None


class ContextOnlyOriginal(ValueError):
    """A committed mathematical original can be read but has no standalone reuse grant."""


def strengthening_base(root: Path, source: str) -> dict:
    """Bind the exact independent judgment whose assumptions an addendum may use."""
    from pace.artifacts.results import FINDINGS_STATE_REF, committed_finding_refs
    from pace.contracts.proof.binding import resolve_verification_binding
    from pace.runtime.prompts import standard_research

    if not standard_research(root):
        raise ValueError("STRENGTHEN is available in standard research only")
    original = binding(root, source)
    owner = original.get("source_result_ref")
    if not owner or is_rci_critic_material(source):
        raise ValueError("select a checked mathematical original, not a catalogue or progress file")
    check_source_ownership(root, original)
    target = read_json(root, work_ref(root, "input/target_contract.json"))
    owner_turn = Path(owner).parts[1]
    if read_json(root, work_ref(root, "input/target_contract.json", turn_id=owner_turn)) != target:
        raise ValueError("the checked base belongs to a different target")
    receipt = str(Path(source).with_suffix(".verification.json"))
    state_ref = work_ref(root, "state/director_state.json")
    state = read_json(root, state_ref) if (root / state_ref).is_file() else {}
    if source in state.get("accepted_candidate_refs", ()):
        try:
            verified = resolve_verification_binding(
                root, verification_binding_ref=str(Path(owner).parent / "verification/verification_binding.json"),
                proof_ref=source, target_contract_id=target["contract_id"],
            )
        except (ValueError, KeyError, OSError) as exc:
            raise RuntimeError(f"cannot authenticate the accepted candidate {source}: {exc}") from exc
        if verified["status"] != "PASS":
            raise ValueError("the base candidate has no independent PASS")
        receipt = verified["binding"]["kernel_ref"]
        summary = verified["kernel"]["summary"]
    else:
        nominated = source in committed_finding_refs(root, owner)
        has_receipt = (root / receipt).is_file()
        if not nominated or not has_receipt:
            # A later handoff can nominate an earlier original for publication.
            catalogue = root / FINDINGS_STATE_REF
            published = read_json(root, FINDINGS_STATE_REF)["publications"] if catalogue.is_file() else ()
            reviewed = any(
                row["source_ref"] == source and row["verification_ref"] == receipt for row in published
            )
            if not has_receipt and not reviewed:
                result = read_json(root, owner)
                if nominated or (result["status"] == "SUCCEEDED" and result["agent_id"] in {"research", "rci"}
                                 and source in (result["deliverable_ref"], *result.get("manuscript_refs", ()))):
                    raise ContextOnlyOriginal("the committed original is an ordinary input without standalone reuse")
            nominated = nominated or reviewed
        if not nominated:
            raise ValueError("the base has no committed nomination or checked publication")
        from pace.contracts.research.fact_status import require_active
        require_active(root, [source])
        try:
            record = read_json(root, receipt)
            check_finding_record(root, source, target["contract_id"], record)
        except (ValueError, KeyError, OSError) as exc:
            raise RuntimeError(f"cannot authenticate the nominated original {source}: {exc}") from exc
        verdict = record["verdict"]
        if verdict["stage_status"] != "PASS":
            raise ValueError("the base finding has no independent reusable PASS")
        if verdict.get("reuse_authorized") is not True:
            raise ContextOnlyOriginal("the checked original has no standalone reuse authorization")
        summary = verdict.get("summary") or "Consult the receipt for the exact checked conditions."
    return {"source": original, "receipt": binding(root, receipt), "summary": summary}


def finding_premises(record: dict) -> dict[str, str]:
    """Project only premises expressly recorded by the Host during review."""
    checked = record.get("checked_premises", {})
    if not isinstance(checked, dict) or any(
        not isinstance(pair, (list, tuple)) or len(pair) != 2 or not all(isinstance(v, str) for v in pair)
        for pair in checked.values()
    ):
        raise ValueError("invalid checked premise binding")
    return {source: pair[0] for source, pair in checked.items()}


def check_premise_chain(root: Path, record: dict, *, scope_refs=None, active=(), done=None) -> None:
    """Follow only Host-bound originals and receipts, never links in prose."""
    done = set() if done is None else done
    rows = {row["ref"]: row for row in record["dependency_bindings"]}
    target = record["target_contract_id"]
    for source, receipt in finding_premises(record).items():
        if scope_refs is not None and source not in scope_refs:
            continue
        if source not in rows or receipt not in rows:
            raise ValueError(f"unbound checked premise: {source}")
        if source in active or source == record["draft_ref"]:
            raise ValueError(f"cyclic checked premise: {source}")
        check_binding(root, rows[source])
        check_binding(root, rows[receipt])
        if receipt != str(Path(source).with_suffix(".verification.json")):
            # STRENGTHEN also accepts a whole-proof Kernel as the base.
            from pace.contracts.proof.binding import resolve_verification_binding

            owner = rows[source]["source_result_ref"]
            verified = resolve_verification_binding(
                root, verification_binding_ref=str(Path(owner).parent / "verification/verification_binding.json"),
                proof_ref=source, target_contract_id=target,
            )
            if (verified["status"] != "PASS" or verified["binding"]["kernel_ref"] != receipt
                    or verified["kernel"]["summary"] != record["checked_premises"][source][1]):
                raise ValueError(f"changed whole-proof premise: {source}")
            continue
        parent = read_json(root, receipt)
        verdict = parent.get("verdict", {})
        reusable = (parent.get("source_binding") and parent.get("target_contract_id") == target
                    and verdict.get("stage_status") == "PASS" and verdict.get("reuse_authorized") is True)
        if not reusable or record["checked_premises"][source][1] != (
            verdict.get("summary") or "Consult the receipt for the exact checked conditions."
        ):
            raise ValueError(f"unusable or changed checked premise: {source}")
        key = (source, rows[receipt]["sha256"])
        if key not in done:
            try:
                check_finding_record(root, source, target, parent, _active=(*active, record["draft_ref"]), _done=done)
            except (ValueError, KeyError, OSError) as exc:
                raise ValueError(f"stale checked premise {source}: {exc}") from exc
            done.add(key)


def check_finding_record(
    root: Path, draft_ref: str, target_id: str, record: dict, *, _active=(), _done=None
) -> None:
    if record["draft_ref"] != draft_ref or record["target_contract_id"] != target_id:
        raise ValueError("finding verification belongs to another manuscript or target")
    source = record.get("source_binding")
    if not source or source["ref"] != draft_ref:
        raise ValueError("finding verification has a missing or different manuscript binding")
    check_binding(root, source)
    for row in record["dependency_bindings"]:
        check_binding(root, row)

    check_premise_chain(root, record, active=_active, done=_done)
    joint = record.get("joint_receipt_ref")
    if not joint:
        return
    receipt = read_json(root, joint)
    check_binding(root, receipt["request_binding"])
    if receipt.get("review_binding"):
        check_binding(root, receipt["review_binding"])
    request = read_json(root, receipt["request_ref"])
    if (
        record != {**receipt, "joint_receipt_ref": joint}
        or request.get("verification_ref") != joint
        or request.get("publication_ref")
        != str(Path(draft_ref).with_suffix(".verification.json"))
        or request.get("argument_ref") != draft_ref
        or receipt["request_binding"]["ref"] != receipt["request_ref"]
        or not request.get("publication_requested")
    ):
        raise ValueError(
            "finding publication differs from the independently accepted manuscript review"
        )


def checked_finding_statement(root: Path, source: str, receipt: str, *, target_id: str | None) -> str:
    """Resolve standalone mathematical authority independently of catalogue identity."""
    from pace.contracts.research.fact_status import restrictions
    if source in restrictions(root):
        return ""
    record = read_json(root, receipt)
    verdict = record.get("verdict", {})
    if (not record.get("source_binding") or verdict.get("stage_status") != "PASS"
            or verdict.get("reuse_authorized") is not True or not verdict.get("summary")
            or (target_id is not None and record["target_contract_id"] != target_id)):
        return ""
    check_finding_record(root, source, record["target_contract_id"], record)
    return verdict["summary"]


def load_application_review(root: Path, app: dict) -> dict | None:
    """Resolve a scope's reference to the single, immutable manuscript review."""
    ref = str(
        Path(app["result_ref"]).parent
        / "verification"
        / f"application-{app['application_key']}.json"
    )
    if not (root / ref).is_file():
        return None
    link = read_json(root, ref)
    if "pending_request_binding" in link and "verification_binding" not in link:
        return None
    if "verification_binding" not in link:
        raise ValueError("application review has no bound manuscript verification")
    pointer = link["verification_binding"]
    check_binding(root, pointer)
    record = read_json(root, pointer["ref"])
    check_binding(root, record["request_binding"])
    request = read_json(root, record["request_ref"])
    item = next(
        (
            row
            for row in request["applications"]
            if row["application_key"] == app["application_key"]
        ),
        None,
    )
    if (
        item is None
        or item["bindings"] != application_review_bindings(app)
        or item["application_ref"] != ref
        or request["verification_ref"] != pointer["ref"]
        or record["request_binding"]["ref"] != record["request_ref"]
        or record["source_binding"] != app["argument"]
        or request["argument_ref"] != app["argument_ref"]
        or (
            record.get("review_binding")
            and record["review_binding"]["ref"] != request["review_ref"]
        )
    ):
        raise ValueError("application review has different dependencies")
    _check_scope_evidence(root, record, request, item, app)
    return record


def check_pinned_application(root, source, receipt, target_id, record, application):
    """Use the exact original commissioning request even after a later turn replans."""
    check_binding(root, record["request_binding"])
    request = read_json(root, record["request_ref"])
    item = next((row for row in request["applications"]
                 if row["application_key"] == application["application_key"]), None)
    if (not item or record["target_contract_id"] != target_id
            or record["request_binding"]["ref"] != record["request_ref"]
            or request["verification_ref"] != receipt
            or request["argument_ref"] != source or record["source_binding"]["ref"] != source
            or (record.get("review_binding") or {}).get("ref") != request["review_ref"]
            or any(item[key] != application[key] for key in ("obligation_id", "obligation_version", "premise_refs"))):
        raise ValueError(f"reviewed application no longer matches: {source}")
    order = commissioned_scope_ref(item)
    app = {**application, "argument_ref": source, "work_order_ref": order}
    if not application_is_approved(app, record):
        raise ValueError(f"application is not approved: {source}")
    decision = next(row for row in record["verdict"]["application_checks"]
                    if row["application_key"] == application["application_key"])
    if (decision.get("reason", "") != application.get("reason", "")
            or application.get("commissioned_use") != (read_json(root, order)["prompt_brief"] if order else None)):
        raise ValueError(f"application scope changed: {source}")
    check_binding(root, record["source_binding"])
    _check_scope_evidence(root, record, request, item, app)


def _check_scope_evidence(root, record, request, item, app):
    if record.get("review_binding"):
        check_binding(root, record["review_binding"])
    for row in (*request["manuscript_bindings"], *item["bindings"], *item.get("premise_evidence", ())):
        check_binding(root, row)
    if commissioned_scope_ref(item) != app.get("work_order_ref"):
        raise ValueError("application review has a different commissioned scope")
    if "work_order" in item:
        check_binding(root, item["work_order"])
        if app.get("work_order_digest") and digest(
            read_json(root, item["work_order"]["ref"]).get("prompt_brief")
        ) != app["work_order_digest"]:
            raise ValueError("application review belongs to a different work order")
    for row in record["dependency_bindings"]:
        if row.get("kind") == "SHARED_MANUSCRIPT_PREMISE":
            check_binding(root, row)
    # Other application scopes in the same joint review remain independent.
    scope = {row["ref"] for row in (
        *request["manuscript_bindings"], *item["bindings"], *item.get("premise_evidence", ()),
    )}
    scope.update(row["ref"] for row in record["dependency_bindings"]
                 if row.get("kind") == "SHARED_MANUSCRIPT_PREMISE")
    from pace.contracts.research.fact_status import require_active
    require_active(root, [app["argument_ref"], *scope])
    check_premise_chain(root, record, scope_refs=scope)
    if prior := request.get("prior_review"):
        check_binding(root, prior)
        check_finding_record(
            root, app["argument_ref"], record["target_contract_id"], read_json(root, prior["ref"])
        )


def application_review_incomplete(app: dict, record: dict) -> bool:
    verdict = record["verdict"]
    for row in verdict.get("application_checks", []):
        if row.get("application_key") == app["application_key"]:
            return row.get("status") == "VERIFIER_ERROR"
    return verdict["stage_status"] == "VERIFIER_ERROR"


def application_is_approved(app: dict, record: dict) -> bool:
    verdict = record["verdict"]
    checks = verdict.get("application_checks", [])
    review = record.get("review_binding")
    matching = [
        row for row in checks if row.get("application_key") == app["application_key"]
    ]
    return (
        len(matching) == 1
        and matching[0].get("reuse_authorized") is True
        and matching[0].get("obligation_id") == app["obligation_id"]
        and matching[0].get("obligation_version") == app["obligation_version"]
        and (not app.get("work_order_ref") or matching[0].get("scope_ref") == app["work_order_ref"])
        and matching[0].get("status") == "APPLICABLE"
        and bool(review)
        and matching[0].get("review_ref") == review["ref"]
    )


def application_review_identity(app: dict) -> str:
    """Identify the review by its bound authority, never by a reporter label."""
    return digest(
        {
            "target": app["target"],
            "argument": app["argument"],
            "obligation_id": app["obligation_id"],
            "obligation_version": app["obligation_version"],
            **({"work_order_digest": app["work_order_digest"]} if "work_order_digest" in app else {}),
            **({"scope_kind": "LOCAL_APPLICATION_SCOPE"} if app.get("work_order_ref") else {}),
            "evidence": sorted(
                {digest(row) for row in application_review_bindings(app)}
            ),
        }
    )


def application_source_error(ref: str, *, commissioned: bool = False) -> str:
    if is_rci_critic_material(ref):
        return "RCI Critic material cannot be an application argument or premise"
    path = Path(ref)
    if path.match("work/turn*/questions/g-*.md") or path.match("work/turn*/events.jsonl"):
        return "a research question or discussion cannot serve as an argument or premise"
    if commissioned and path.parent.name.removeprefix("round").isdigit() and path.name in {
        "progress_snapshot.json", "director_decision.json", "research_delta.json", "reporter_result.json",
        "reporter_request.json", "route_relations.json", "memory_commit.json",
    }:
        return "cite the underlying mathematical source rather than a scheduling or progress record"
    if (
        ref.startswith(("memory/", "results/"))
        or {"state", "assignment"}.intersection(path.parts)
        or path.name in {"progress.md", "agent_result.json"}
    ):
        return "applications must cite immutable manuscripts, not control files or mutable views"
    return ""


def prepare_delta_payload(
    root: Path,
    data: dict,
    obligations: dict,
    *,
    local_result_ref: str,
    checked_bindings: dict[str, dict] | None = None,
) -> dict:
    fields = {"schema_version", "obligation_ids", "change_ref", "applications", "attempt"}
    if "branch_id" in data:
        fields.add("branch_id")
    else:
        from pace.runtime.prompts import shared_research
        if not shared_research(root, methods_only=True):
            raise ValueError("branch_id required")
    if set(data) != fields:
        raise ValueError("research_delta requires " + ", ".join(sorted(fields)))
    if data["schema_version"] != "research_delta/v1":
        raise ValueError("unsupported research delta")
    check_reference_fields(root, data)
    bindings = dict(checked_bindings or {})

    def bind(ref):
        if ref not in bindings:
            bindings[ref] = binding(root, ref)
        return bindings[ref]

    ids = identifiers(data["obligation_ids"], "obligation_ids")
    if any(x not in obligations for x in ids):
        raise ValueError("delta references an unknown obligation")
    if "branch_id" in data and (not isinstance(data["branch_id"], str) or not data["branch_id"].strip()):
        raise ValueError("branch_id required")
    change = bind(data["change_ref"])
    check_source_ownership(root, change, local_result_ref=local_result_ref)
    attempt = data["attempt"]
    if (
        not isinstance(attempt, dict)
        or set(attempt) != {"outcome", "obstacle_ref", "reopen_condition_ref"}
        or attempt["outcome"] not in (OUTCOMES | {"MANUSCRIPT_DELIVERED"})
    ):
        raise ValueError("invalid attempt record; authors cannot grant acceptance")
    for k in ("obstacle_ref", "reopen_condition_ref"):
        if attempt[k]:
            check_source_ownership(
                root, bind(attempt[k]), local_result_ref=local_result_ref
            )
    if not isinstance(data["applications"], list):
        raise ValueError("applications must be an array")
    grouped, app_ids = {}, set()
    for app in data["applications"]:
        if not isinstance(app, dict):
            raise ValueError("each application must be an object")
        if set(app) != {"id", "obligation_id", "argument_ref", "premise_refs"}:
            raise ValueError(
                "application requires id, obligation_id, argument_ref and premise_refs"
            )
        if (
            not isinstance(app["id"], str)
            or not app["id"].strip()
            or app["id"] in app_ids
        ):
            raise ValueError("invalid application identity")
        app_ids.add(app["id"])
        if app["obligation_id"] not in ids:
            raise ValueError("application is outside the assigned obligations")
        argument = bind(app["argument_ref"])
        premises = [bind(p) for p in identifiers(app["premise_refs"], "premise_refs")]
        for row in [argument, *premises]:
            if error := application_source_error(row["ref"]):
                raise ValueError(error)
            check_source_ownership(root, row, local_result_ref=local_result_ref)
        obligation = obligations[app["obligation_id"]]
        key = (
            app["obligation_id"],
            obligation["version"],
            argument["ref"],
            argument["sha256"],
            tuple(sorted(digest(row) for row in premises)),
        )
        review = grouped.setdefault(
            key,
            {
                **app,
                "obligation_version": obligation["version"],
                "argument": argument,
                "premises": [],
                "obligation_bindings": obligation["bindings"],
                "status": "PROPOSED",
                "proposal_ids": [],
            },
        )
        review["proposal_ids"].append(app["id"])
        review["premises"].extend(premises)
    apps = list(grouped.values())
    for review in apps:
        premises = {row["ref"]: row for row in review["premises"]}
        if any(premises[row["ref"]] != row for row in review["premises"]):
            raise ValueError("application premise changed while preparing review")
        review["premise_refs"] = sorted(premises)
        review["premises"] = [premises[ref] for ref in review["premise_refs"]]
    return {
        **data,
        "change": change,
        "applications": apps,
        **({"obligation_versions": {i: obligations[i]["version"] for i in ids}} if "branch_id" in data else {}),
    }
