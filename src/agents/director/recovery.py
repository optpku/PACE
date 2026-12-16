from __future__ import annotations

import json
import shutil
from functools import partial
from pathlib import Path
from typing import Any

from pace.agents.director.state import DirectorLedEngineError, DirectorLedState
from pace.artifacts.delivery_pause import delivery_pause
from pace.artifacts.workspace import (
    RunWorkspace,
    _write_json_atomic,
    public_artifact_path,
    path_has_symlink_component,
    work_ref,
)
from pace.contracts.proof.binding import (
    ProofBindingError,
    load_active_target,
    resolve_verification_binding,
)
from pace.orchestrator.recovery import RecoveryError
from pace.orchestrator.writing.tasks import writing_artifacts
from pace.pipeline_types import PipelineResult
from pace.reporting.terminal_report import FinalReportEnvelope, FinalReportEnvelopeError

_FINAL_PROOF_ARTIFACT_FIELDS = {
    "proof",
    "proof_manifest",
    "verification_binding",
    "verification",
    "auditor",
    "kernel",
    "source_authority",
}


def load_director_checkpoint(workspace: RunWorkspace) -> DirectorLedState:
    """Read the current turn's committed continuation state."""

    ref = work_ref(workspace.root, "state/director_state.json")
    path = workspace.path(ref)
    if path_has_symlink_component(workspace.root, path):
        raise RecoveryError("invalid_director_checkpoint", f"{ref} must not contain a symlink")
    if not path.is_file():
        raise RecoveryError("missing_director_checkpoint", f"no committed {ref}")
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
        return DirectorLedState.from_json(state)
    except (
        OSError,
        UnicodeError,
        ValueError,
        TypeError,
        DirectorLedEngineError,
    ) as exc:
        raise RecoveryError(
            "invalid_director_checkpoint", f"invalid committed Director state: {exc}"
        ) from exc


def load_turn_checkpoint(
    ws: RunWorkspace, setup: dict[str, Any] | None
) -> PipelineResult | tuple[str, dict[str, Any] | DirectorLedState]:
    """Select the committed checkpoint or return a validated terminal result."""
    from pace.agents.director.findings import pending_finding_checks

    terminal = ws.path(ws.work_ref("final_report.json"))
    report = _read_json_object(terminal) if terminal.is_file() or terminal.is_symlink() else None
    if setup is not None and (
        setup["phase"] != "READY" or (report or {}).get("terminal_kind") == "SETUP_FAILURE"
    ):
        return "SETUP", setup

    proof = ws.path(ws.work_ref("state/proof_state.json"))
    if proof.is_file() or proof.is_symlink():
        saved = _read_json_object(proof)
        if saved.get("engine") != "proof":
            raise RecoveryError("invalid_proof_checkpoint", "wrong proof engine")
        if saved.get("phase") == "FINALIZE" and report is not None:
            result = _project_terminal_result(ws, report)
            if report.get("publication_status") != "INCOMPLETE":
                return result
        if saved.get("turn_id") != ws.turn_id:
            raise RecoveryError("invalid_proof_checkpoint", "proof belongs to a different turn")
        return "PROOF", saved

    result = _project_terminal_result(ws, report) if report is not None else None
    state = None
    if report is None or report["result"] == "FAILED":
        state = load_director_checkpoint(ws)
        if state.phase == "FAILED":
            restored = restore_operational_checkpoint(
                ws.root, state, ws.path(ws.work_ref("state/director_state.json")), terminal=terminal
            )
            if restored is not None:
                return "RESEARCH", restored
        if report is None:
            return "RESEARCH", state

    # Publication can be interrupted after writing a valid terminal report.
    if (
        report.get("operational_reason_code")
        not in {"finding_verification_incomplete", "finding_publication_incomplete"}
        and not delivery_pause(ws.root)
        and not pending_finding_checks(ws.root)
    ):
        return result
    state = state or load_director_checkpoint(ws)
    if state.phase not in {"FINALIZE", "STOPPED", "FAILED"}:
        raise RecoveryError(
            "invalid_director_checkpoint", "terminal result requires a terminal checkpoint"
        )
    return "RESEARCH", state


def load_operational_checkpoint(workdir: Path, failed: DirectorLedState) -> DirectorLedState | None:
    """Validate a retry against the failed parent or batch worker's history."""
    if failed.phase != "FAILED" or not failed.diagnostics_ref:
        return None
    diagnostic = _read_json_object(workdir / failed.diagnostics_ref)
    checkpoint = diagnostic.get("resume_checkpoint")
    if checkpoint is None:
        return None
    try:
        saved = DirectorLedState.from_json(checkpoint)
        if saved.phase not in {"DIRECTOR", "PENDING_SPECIALIST", "PENDING_BATCH", "VERIFY"}:
            raise ValueError("operational checkpoint must be active")
        for field in (
            "target_contract_id", "max_proof_states", "proof_states_used", "completed_result_refs"
        ):
            if getattr(saved, field) != getattr(failed, field):
                raise ValueError(f"operational checkpoint changes {field}")
    except (DirectorLedEngineError, ValueError, TypeError, KeyError) as exc:
        raise RecoveryError("invalid_operational_checkpoint", str(exc)) from exc
    return saved


def restore_operational_checkpoint(
    workdir: Path, failed: DirectorLedState, state_path: Path, *, terminal: Path | None = None
) -> DirectorLedState | None:
    """Archive the failure before replacing the committed parent or worker state."""
    checkpoint = load_operational_checkpoint(workdir, failed)
    if checkpoint is None:
        return None
    archive = state_path.parent / "recovery"
    archive.mkdir(parents=True, exist_ok=True)
    attempt = archive / f"attempt-{len(list(archive.iterdir())) + 1:04d}"
    attempt.mkdir()
    shutil.copyfile(workdir / failed.diagnostics_ref, attempt / "diagnostics.json")
    _write_json_atomic(attempt / "failed_state.json", failed.to_json())
    if terminal is not None and terminal.is_file():
        terminal.replace(attempt / terminal.name)
    # Restore last so that an interrupted archive can be retried.
    _write_json_atomic(state_path, checkpoint.to_json())
    return checkpoint


def _project_terminal_result(workspace: RunWorkspace, report: dict[str, Any]) -> PipelineResult:
    try:
        envelope = FinalReportEnvelope.validate(report)
    except FinalReportEnvelopeError as exc:
        raise RecoveryError("invalid_final_report", str(exc)) from exc
    refs = envelope.artifact_refs
    _validate_terminal_report_binding(workspace, report, refs)
    visible_refs = {**refs, **writing_artifacts(workspace.root)}

    from pace.artifacts.events import read_events

    profile = workspace.path(work_ref(workspace.root, "events.jsonl"))
    profiled = any(row["event_kind"] == "PROFILE_SPAN" for row in read_events(workspace.root))
    return envelope.project(
        run_root=workspace.root,
        default_problem_id=workspace.problem_id,
        resolve_artifact=partial(_bound_artifact, workspace, visible_refs),
        profile_file=profile if profiled else None,
        final_report_file=workspace.path(work_ref(workspace.root, "final_report.json")),
    )


def _validate_terminal_report_binding(
    workspace: RunWorkspace,
    report: dict[str, Any],
    refs: dict[str, Any],
) -> None:
    proof_binding = report["proof_binding"]
    if not isinstance(proof_binding, dict):
        raise RecoveryError("invalid_final_report", "terminal proof_binding must be an object")
    if not proof_binding:
        if any(refs.get(name) for name in _FINAL_PROOF_ARTIFACT_FIELDS):
            raise RecoveryError("invalid_final_report", "proof evidence requires a proof_binding")
        if report["result"] == "PASS":
            raise RecoveryError("invalid_final_report", "PASS requires a verified proof_binding")
        if not report.get("target_contract_unavailable"):
            try:
                target = load_active_target(workspace.root)
            except ProofBindingError as exc:
                raise RecoveryError("invalid_final_report", str(exc)) from exc
            if target["contract_id"] != report["target_contract_id"] or refs.get(
                "target_contract"
            ) != work_ref(workspace.root, "input/target_contract.json"):
                raise RecoveryError("invalid_final_report", "terminal target authority is inconsistent")
        return
    try:
        resolved = resolve_verification_binding(
            workspace.root,
            verification_binding_ref=proof_binding["verification_binding_ref"],
            proof_id=proof_binding["proof_id"],
            proof_ref=proof_binding["proof_ref"],
            target_contract_id=report["target_contract_id"],
            verification_ref=proof_binding["verification_ref"],
        )
        if proof_binding != resolved["proof_binding"]:
            raise ProofBindingError("terminal proof_binding differs from the persisted binding")
        for name, reference in resolved["artifact_refs"].items():
            if refs.get(name) != reference:
                raise ProofBindingError(f"terminal artifact_refs.{name} is inconsistent")
        if refs.get("target_contract") != proof_binding["target_contract_ref"]:
            raise ProofBindingError("terminal target reference is inconsistent")
        if report["result"] == "PASS" and resolved["status"] != "PASS":
            raise ProofBindingError("PASS terminal report has no verified proof chain")
        if "target_complete" in report and report["target_complete"] != (
            report["result"] == "PASS" and resolved["target_complete"]
        ):
            raise ProofBindingError("terminal target_complete differs from the verified coverage")
    except (ProofBindingError, KeyError) as exc:
        raise RecoveryError("invalid_final_report", str(exc)) from exc


def _bound_artifact(workspace: RunWorkspace, refs: dict[str, Any], name: str) -> Path | None:
    raw_ref = refs.get(name)
    if raw_ref is None or raw_ref == "":
        return None
    if not isinstance(raw_ref, str):
        raise RecoveryError(
            "invalid_final_report",
            f"terminal {name} must be a relative workspace file reference",
        )
    try:
        resolved = public_artifact_path(workspace.root, raw_ref, f"terminal {name}")
    except ValueError as exc:
        raise RecoveryError("invalid_final_report", str(exc)) from exc
    if not resolved.is_file():
        raise RecoveryError("missing_terminal_artifact", f"terminal {name} is missing: {raw_ref}")
    return resolved


def _read_json_object(path: Path) -> dict[str, Any]:
    if path.is_symlink():
        raise RecoveryError(
            "invalid_final_report",
            f"JSON artifact must be a regular file, not a symlink: {path.name}",
        )
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise RecoveryError("missing_terminal_artifact", str(exc)) from exc
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise RecoveryError("invalid_final_report", str(exc)) from exc
    if not isinstance(value, dict):
        raise RecoveryError("invalid_final_report", f"JSON object required: {path}")
    return value
