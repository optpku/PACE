"""Publish independently checked originals into problem-level cumulative results."""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any

from pace.artifacts.library import editorial_request, library_items, render_library
from pace.artifacts.results import (
    FINDINGS_ARCHIVE_REF,
    FINDINGS_STATE_REF,
    _read_state,
    committed_finding_refs,
    publish_finding,
)
from pace.artifacts.workspace import RunWorkspace, _write_text_atomic, work_ref

logger = logging.getLogger(__name__)


def refresh_findings_indexes(workdir: Path, *, incremental: bool = False, terminal=None, editor=None) -> list[str]:
    """Regenerate the detachable library separately from private provenance."""
    root = Path(workdir)
    ledger = root / FINDINGS_STATE_REF
    document = root / FINDINGS_ARCHIVE_REF
    state = _read_state(ledger, {"entries": [], "publications": []})
    items = library_items(root, state, terminal)
    if editor is not None:
        try:
            if batch := editorial_request(root, items):
                editor(**batch)
        except Exception:
            logger.warning("Results Library edit deferred. Keeping checked selections.", exc_info=True)
    reader_refs = render_library(root, items)
    if (incremental and document.is_file() and ledger.is_file()
            and document.stat().st_mtime_ns > ledger.stat().st_mtime_ns):
        return reader_refs
    lines = [
        "# 核验原稿档案",
        "",
        "按用户轮次保留每次核验的固定原稿及核验记录。成果编号指向持续完善的结果；历史原稿不会随当前成果更新。",
        "",
    ]
    turns: dict[str, list[dict]] = {}
    for row in state["publications"]:
        turns.setdefault(row["turn_id"], []).append(row)
    if not turns:
        lines.append("尚无已保存的核验原稿。")
    for turn_id, rows in turns.items():
        lines.extend([f"## {turn_id}", ""])
        for row in rows:
            source = root / row["source_ref"]
            with source.open(encoding="utf-8") as manuscript:
                title = next((line[2:].strip() for line in manuscript if line.startswith("# ")), source.name)
            label = (
                f"{row['finding_id']} · " if row["finding_id"] else "支撑材料或报告 · "
            )
            original = Path(os.path.relpath(source, document.parent)).as_posix()
            verification = Path(
                os.path.relpath(root / row["verification_ref"], document.parent)
            ).as_posix()
            lines.append(f"- [{label}{title}]({original}) · [核验记录]({verification})")
        lines.append("")
    _write_text_atomic(document, "\n".join(lines).rstrip() + "\n")
    return reader_refs


def publish_stage_findings(
    *, workdir: Path, completed_result_refs, accepted_candidate_refs: tuple[str, ...] = (), editor=None
) -> None:
    """Publish only the receipts already delivered by independent turn-level checks."""
    from pace.contracts.research.memory import check_finding_record
    from pace.orchestrator.memory import (
        refresh_application_memory,
        refresh_memory_index,
        update_research_costs,
    )

    root = Path(workdir)
    # Commit verdicts individually. Rebuild navigation once after the batch so
    # a later task can cite an increment without commissioning a cumulative draft.
    has_review = False
    for result_ref in dict.fromkeys(completed_result_refs):
        if Path(result_ref).name != "agent_result.json":
            continue
        result = json.loads((root / result_ref).read_text())
        if result.get("status") != "SUCCEEDED":
            continue
        folder = root / Path(result_ref).parent
        candidate = result["deliverable_ref"]
        if candidate in accepted_candidate_refs:
            from pace.contracts.proof.binding import resolve_verification

            receipt = json.loads((folder / "verification/verification.json").read_text())
            verdict = resolve_verification(
                root, receipt["verification"], candidate_ref=candidate,
                target_contract_id=json.loads(
                    (root / work_ref(root, "input/target_contract.json")).read_text()
                )["contract_id"],
            )
            if verdict["status"] != "PASS" or receipt["specialist_result_ref"] != result_ref:
                raise ValueError("candidate publication requires its own accepted verification")
            has_review = True
            publish_finding(
                root, source_ref=candidate,
                verification_ref=verdict["artifact_refs"]["verification"],
                round_index=receipt["round_index"], publication=verdict["kernel"]["publication"],
            )
            continue
        for ref in committed_finding_refs(root, result_ref):
            draft = root / ref
            receipt = draft.with_suffix(".verification.json")
            if not receipt.is_file():
                continue
            record = json.loads(receipt.read_text())
            target = json.loads(
                (root / work_ref(root, "input/target_contract.json")).read_text()
            )
            check_finding_record(root, ref, target["contract_id"], record)
            if record["verdict"].get("stage_status") == "PASS":
                assignment = json.loads((folder / "assignment/task.json").read_text())
                has_review = True
                publish_finding(
                    root,
                    source_ref=draft.relative_to(root).as_posix(),
                    verification_ref=receipt.relative_to(root).as_posix(),
                    round_index=assignment["round_index"],
                    publication=record["verdict"]["publication"],
                )
    refresh_application_memory(root)
    if has_review or (root / work_ref(root, "state/consultations")).is_dir():
        refresh_findings_indexes(root, incremental=True, editor=editor)
    update_research_costs(root)
    refresh_memory_index(root)


def publish_terminal_report(ws: RunWorkspace, report: dict[str, Any], *, editor=None) -> dict[str, Any]:
    """Publish terminal authority and retain cumulative verified findings."""
    refs = report["artifact_refs"]
    if report.get("operational_reason_code") == "finding_publication_incomplete":
        report.update(
            run_status="completed",
            operational_failure_owner="",
            operational_reason_code="",
        )
        report.pop("finding_publication_diagnostics", None)
    report["publication_status"] = (
        "REPORT_ONLY"
        if report.get("execution_mode") == "research"
        else "NO_PUBLICATION"
    )
    refs["findings"] = []
    if report["result"] == "PASS":
        try:
            from pace.contracts.proof.binding import resolve_verification_binding

            binding_ref = refs.get("verification_binding")
            if not binding_ref:
                raise ValueError("terminal publication requires the verification binding")
            resolved = resolve_verification_binding(
                ws.root,
                verification_binding_ref=binding_ref,
                proof_ref=refs["proof"],
                verification_ref=refs["verification"],
            )
            if (
                resolved["status"] != "PASS"
                or resolved["artifact_refs"]["kernel"] != refs["kernel"]
                or resolved["proof_binding"] != report.get("proof_binding")
            ):
                raise ValueError("terminal publication differs from the verified proof")
            published_ref = publish_finding(
                ws.root,
                source_ref=refs["proof"],
                verification_ref=refs["verification"],
                round_index=(
                    json.loads((ws.root / refs["candidate_verification"]).read_text())["round_index"]
                    if report.get("execution_mode") == "research"
                    else report.get("proof_loops_used", 0)
                ),
                publication=resolved["kernel"]["publication"],
            )
            refs["findings"] = refresh_findings_indexes(ws.root, terminal=report, editor=editor)
            report["publication_status"] = (
                "PUBLISHED" if published_ref else "NO_PUBLICATION"
            )
        except Exception as exc:
            report.update(
                publication_status="INCOMPLETE",
                run_status="completed_with_operational_error",
                operational_failure_owner="INTERFACE",
                operational_reason_code="finding_publication_incomplete",
            )
            report["finding_publication_diagnostics"] = [str(exc)]
            logger.warning("Verified final finding publication failed", exc_info=True)
    elif report.get("run_status", "completed") == "completed" and (
        (ws.root / FINDINGS_STATE_REF).is_file() or (ws.root / work_ref(ws.root, "state/consultations")).is_dir()
    ):
        refs["findings"] = refresh_findings_indexes(
            ws.root, incremental=True, terminal=report, editor=editor,
        )
    from pace.contracts.research.memory import enabled

    if enabled(ws.root) and ws.path("memory/research_index.json").is_file():
        refs["research_memory"] = "memory/research_index.json"
        refs["research_memory_navigation"] = "memory/README.md"
    return report
