"""Bind scheduled actions to the input and output files used by the Host."""

from pathlib import Path

from pace.artifacts.workspace import is_rci_critic_material
from pace.contracts.research.memory import check_source_locator, public_file

from .roles import AUTHORS


def output_names(phase, *, single_original=False):
    if phase == "CONJECTURE_EXPLORER":
        return ("change.md", "candidate.md", "probe_task.md")
    if phase == "MECHANISM_EXPLORER":
        return ("change.md", "mechanism.md") if single_original else ("change.md", "mechanism.md", "closure_brief.md")
    return ("review.md",)


def host_receipt_fields(root, directory, phase, payload, routing, *, change_source="", single_original=False):
    action = payload.get("action")
    references = {}

    def own(name):
        ref = (directory / name).relative_to(root).as_posix()
        references[Path(name).stem + "_ref"] = ref
        return ref

    if phase in AUTHORS:
        if change_source:
            references["change_ref"] = change_source
        else:
            own("change.md")
    else:
        own("review.md")
    if action == "PROPOSE_CONJECTURE":
        own("candidate.md")
    elif action == "CLAIM_RESOLVED":
        references["resolution_ref"] = (
            (directory / ("mechanism.md" if single_original else "closure_brief.md")).relative_to(root).as_posix()
        )
    elif action in {"PROBE_PROOF", "PROBE_REFUTATION"}:
        own("probe_task.md")
    elif action in {"PROPOSE_MECHANISM", "SUBMIT_MECHANISM"}:
        ref = own("mechanism.md")
        base = routing.get("base_mechanism_ref") or payload.get("base_mechanism_ref")
        if base:
            references["base_mechanism_ref"] = base
        references["mechanism_id"] = routing.get("mechanism_ids", {}).get(base, ref)
    if "candidate_ref" in routing:
        key = "candidate_ref" if phase in AUTHORS else "reviewed_candidate_ref"
        references[key] = routing["candidate_ref"]
    if "mechanism_ref" in routing:
        references["reviewed_mechanism_ref"] = routing["mechanism_ref"]
    return references


def supplied_dependency(root, ref, supplied):
    """A passage in a supplied original has the same file binding as that original."""
    if root is None or ref in supplied or "#" not in ref:
        return ref
    base, fragment = ref.split("#", 1)
    if base not in supplied or is_rci_critic_material(base) or Path(base).suffix.lower() not in {".md", ".json"}:
        return ref
    try:
        public_file(root, ref)  # An actual filename containing # is a different source.
    except ValueError:
        try:
            check_source_locator(public_file(root, base), "#" + fragment)
        except (ValueError, OSError):
            return ref
        return base
    return ref


def normalize_author_receipt(payload, *, own_outputs, own_mechanism="", root=None, supplied=()):
    """Keep references to premises and earlier mechanisms separate from outputs."""
    receipt = dict(payload)
    if "dependency_refs" in receipt:
        dependencies = (supplied_dependency(root, ref, supplied) for ref in receipt["dependency_refs"])
        receipt["dependency_refs"] = list(dict.fromkeys(ref for ref in dependencies if ref not in own_outputs))
    action = receipt.get("action")
    if action not in {"EXPLORE_MECHANISM", "REVIEW_MECHANISM"}:
        receipt.pop("mechanism_ref", None)
    if action not in {"PROPOSE_MECHANISM", "SUBMIT_MECHANISM"} or receipt.get("base_mechanism_ref") == own_mechanism:
        receipt.pop("base_mechanism_ref", None)
    return receipt


def validate_receipt(root, directory, phase, payload, *, inputs, routing, change_source="", single_original=False):
    action = payload.get("action")
    issues = []

    def error(key, message, reason="phase_receipt_invalid"):
        issues.append({"json_pointer": f"/{key}", "message": message, "reason_code": reason})

    artifacts = set(output_names(phase, single_original=single_original))
    for key, ref in host_receipt_fields(
        root, directory, phase, payload, routing, change_source=change_source, single_original=single_original
    ).items():
        path = root / ref
        if (
            path.parent == directory
            and path.name in artifacts
            and (not path.is_file() or not path.read_bytes().strip())
        ):
            error(key, f"Write the mathematical manuscript at {ref}.", "phase_artifact_missing")

    if action == "LOCAL_REPAIR" and not (payload.get("gap_id") or "").strip():
        error("gap_id", "Name the specific gap; reuse its previous ID when it recurs.")

    if phase == "MECHANISM_CRITIC" and action == "HANDOFF":
        note = (payload.get("next_step") or "").strip()
        if len(note.splitlines()) != 1:
            error("next_step", "Give the Director the remaining task or obstacle in one line.")

    if phase == "CONJECTURE_EXPLORER":
        selected = payload.get("mechanism_ref")
        if (
            action == "REVIEW_MECHANISM"
            or (action == "EXPLORE_MECHANISM" and selected is not None)
        ) and selected not in inputs.get("MECHANISM", ()):
            error("mechanism_ref", "Select an exact MECHANISM input file.")
    elif action in {"PROPOSE_MECHANISM", "SUBMIT_MECHANISM"}:
        base = payload.get("base_mechanism_ref")
        assigned = routing.get("base_mechanism_ref")
        if base is not None and (
            base not in inputs.get("MECHANISM", ()) or (assigned and base != assigned)
        ):
            error("base_mechanism_ref", "Select the mechanism being repaired from the supplied files.")
    elif action == "REUSE" and payload.get("existing_candidate_ref") not in inputs.get("RELATED_CANDIDATE", ()):
        error("existing_candidate_ref", "Select an exact RELATED_CANDIDATE input file.")
    supplied = {ref for refs in inputs.values() for ref in refs}
    for index, ref in enumerate(payload.get("dependency_refs", ())):
        if ref not in supplied or is_rci_critic_material(ref):
            error(f"dependency_refs/{index}", "Select a supplied, independently checkable premise.")
    return issues
