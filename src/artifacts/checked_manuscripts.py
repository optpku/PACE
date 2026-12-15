"""Resolve exact manuscript versions. Reader-only local checks confer no reuse authority."""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path

from .workspace import is_rci_critic_material, path_has_symlink_component, work_ref

logger = logging.getLogger(__name__)

INVALID_RECORD = (ValueError, OSError, TypeError, KeyError, IndexError, AttributeError)


def checked_publication(root: Path, row: dict) -> dict | None:
    """Require a matching whole-candidate or standalone receipt, even during replay."""
    from pace.contracts.proof.binding import resolve_verification_binding
    from pace.contracts.research.memory import check_finding_record, read_json

    turn = row["turn_id"]
    source, receipt = row["source_ref"], row["verification_ref"]
    if (not re.fullmatch(r"turn[0-9]+", turn) or not source.startswith(f"work/{turn}/")
            or not receipt.startswith(f"work/{turn}/") or is_rci_critic_material(source)
            or not source.endswith(".md")):
        raise ValueError("manuscript and verification must belong to the same turn")
    target = read_json(root, work_ref(root, "input/target_contract.json", turn_id=turn))
    resolved = None
    if receipt == str(Path(source).with_suffix(".verification.json")):
        record = read_json(root, receipt)
        check_finding_record(root, source, target["contract_id"], record)
        verdict = record["verdict"]
        if row["action"] != "NONE" and verdict.get("reuse_authorized") is not True:
            raise ValueError("independent publication requires manuscript-level authorization")
    elif Path(receipt).name == "verification_report.json":
        resolved = resolve_verification_binding(
            root, turn_id=turn, proof_ref=source, verification_ref=receipt,
            verification_binding_ref=str(Path(receipt).with_name("verification_binding.json")),
            target_contract_id=target["contract_id"],
        )
        verdict = resolved["kernel"]
        if resolved["status"] != "PASS" or verdict.get("publication_eligible") is not True:
            raise ValueError("whole proof did not pass the bound final review")
    else:
        raise ValueError("unknown manuscript review record")
    action = verdict.get("publication") or {}
    if (verdict.get("stage_status") != "PASS" or action.get("action") != row["action"]
            or (row["action"] == "UPDATE" and action.get("finding_ref") != row["ref"])):
        raise ValueError("manuscript publication differs from its review")
    return resolved


def _consultation(root: Path, turn_id: str, folder: Path, interface: Path, standard: bool, author: str):
    """Match the accepted reviewer response, input digest and exact submitted argument."""
    from pace.contracts.research.memory import check_binding, digest, read_json, public_file
    from pace.runtime.research_tools import AUTHORS, CHECKS

    if path_has_symlink_component(root, interface):
        return
    host = json.loads(interface.read_text(encoding="utf-8"))["host"]
    meta = host.get("host_metadata", {})
    if (host.get("schema_version") != "consultation/v1" or host.get("authority") != "FEEDBACK_ONLY"
            or host.get("interface_status") != "OK" or host.get("semantic_status") != "PASS"
            or meta.get("purpose") != "CONSULTATION" or meta.get("agent_id") != "finding_verifier"):
        return
    ref = meta["draft_ref"]
    source = public_file(root, ref)
    if (source.parent.parent != folder or source.parent.name not in AUTHORS
            or not re.fullmatch(r"[0-9a-f]{64}\.md", source.name)):
        return
    if (source.parent.name.startswith("RCI_") and author != "rci"
            or source.parent.name == "RESEARCH" and author != "research"
            or source.parent.name == "COUNTEREXAMPLE_EXPLORER" and author != "counterexample_explorer"):
        return
    review = read_json(root, str(Path(ref).with_suffix(".json")))
    verdict = review["verdict"]
    if verdict.get("stage_status") != "PASS" or review["review_id"] != source.stem:
        return
    inputs = review["bindings"]
    allowed = {f"work/{turn_id}/input/{f}" for f in ("target_contract.json", "problem.md")}
    if inputs[-1]["ref"] != ref or any(b["ref"] not in allowed for b in inputs[:-1]):
        return
    for item in inputs:
        check_binding(root, item)
    body = source.read_text(encoding="utf-8")
    if digest([body, inputs[:-1], standard]) != source.stem:
        return
    # A semantic success only means the response parsed. Compare its mathematical verdict.
    call = interface.parent
    response = root / host["response_ref"]
    if (host["call_id"] != call.name or response.parent.parent != call / "attempts"
            or response.name != "response.txt" or path_has_symlink_component(root, response)
            or json.loads(response.read_text(encoding="utf-8")) != verdict):
        return
    prefix, sep, argument = body.partition("\n\n")
    for key, instruction in CHECKS.items():
        if (sep and argument.strip()
                and prefix == instruction + "\nGive a concrete repair if the argument fails."):
            return key, ref, argument.strip(), verdict["summary"]


def local_arguments(root: Path):
    """Only committed, successful author rounds can contribute local mathematical texts."""
    from pace.contracts.research.memory import read_json
    from pace.runtime.prompts import standard_workflow

    for turn in sorted((root / "work").glob("turn[0-9]*")):
        base = turn / "state/consultations"
        if not base.is_dir() or not re.fullmatch(r"turn[0-9]+", turn.name):
            continue
        try:
            state = read_json(root, f"work/{turn.name}/state/director_state.json")
            standard = standard_workflow(root, turn_id=turn.name)
        except INVALID_RECORD:
            continue
        for ref in dict.fromkeys(state.get("completed_result_refs", ())):
            if not re.fullmatch(fr"work/{turn.name}/round[0-9]+/agent_result.json", ref):
                continue
            stage = (root / ref).parent
            folder = base / stage.name
            if not folder.is_dir():
                continue
            try:
                author = read_json(root, ref)
                if author.get("status") != "SUCCEEDED" or author.get("agent_id") not in {
                    "rci", "research", "counterexample_explorer"
                }:
                    continue
            except INVALID_RECORD:
                continue
            for interface in sorted((stage / "calls").glob("*/interface_result.json")):
                try:
                    item = _consultation(root, turn.name, folder, interface, standard, author["agent_id"])
                except INVALID_RECORD:
                    logger.debug("Unavailable local review %s", interface, exc_info=True)
                    continue
                if item:
                    yield item
