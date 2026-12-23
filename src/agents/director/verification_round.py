from __future__ import annotations

import copy
import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pace.agents.auditor import attach_proof_contract_audit_metadata
from pace.agents.kernel import (
    attach_math_verifier_metadata,
    comparison_basis,
    checked_comparison,
    run_math_verifier_kernel,
)
from pace.artifacts.calls import update_agent_call_deliverable
from pace.artifacts.events import publish_progress
from pace.artifacts.workspace import write_public_json, work_ref
from pace.contracts.problem.target import target_contract_text
from pace.contracts.proof.binding import read_scope_basis
from pace.contracts.research.memory import digest
from pace.contracts.verification import decision as verification_decision
from pace.runtime.json_values import as_dict as _as_dict, dict_rows
from pace.runtime.prompts import standard_workflow

VERIFICATION_AUTHORITY_SCHEMA_VERSION = "verification_authority/v1"


@dataclass(frozen=True)
class VerificationContext:
    proof_md: str
    workdir: Path
    contract_audit_runner: Callable[[Callable[[dict], None]], dict[str, Any]]
    math_kernel_llm: Any
    canonical_target: dict[str, Any]
    proof_id: str
    previous_kernel: dict[str, Any]
    previous_proof_md: str
    verified_progress: dict[str, Any]
    source_delta: dict[str, Any] | None
    round_index: int
    proof_artifact_ref: str
    plan_artifact_ref: str
    authority_artifact_ref: str
    auditor_artifact_ref: str
    kernel_artifact_ref: str
    report_artifact_ref: str
    search_context_refs: dict[str, str]
    agent_call_ids: dict[str, str]
    prior_scope: dict[str, str] | None = None
    final_assembly: bool = False


def run_verification_round(ctx: VerificationContext) -> dict[str, Any]:
    """Bind the current mathematics to a fresh or explicitly confirmed scope judgment."""

    proof_id = _require_binding_value(ctx.proof_id, "proof_id")
    proof_ref = _require_binding_value(ctx.proof_artifact_ref, "proof_ref")
    canonical_target = ctx.canonical_target
    target_contract_id = canonical_target["contract_id"]
    identity = dict(proof_id=proof_id, proof_ref=proof_ref, target_contract_id=target_contract_id)
    standard = standard_workflow(ctx.workdir)
    report_ref = _require_binding_value(ctx.report_artifact_ref, "report_artifact_ref")
    prefix = Path(report_ref).parent.as_posix()
    authority_projection = _source_catalog(ctx)
    # Persist the exact current candidate's verification inputs before either role.
    # This only resumes a stage of this candidate; it is not a cross-proof cache.
    input_ref = f"{prefix}/verification_inputs.json"
    snapshot = {
        "proof_id": proof_id,
        "proof_ref": proof_ref,
        "proof_text": ctx.proof_md,
        "target": canonical_target,
        "authority": authority_projection,
    }
    input_path = Path(ctx.workdir) / input_ref
    if input_path.is_file():
        if json.loads(input_path.read_text(encoding="utf-8")) != snapshot:
            raise ValueError("verification inputs changed for the committed candidate")
    else:
        write_public_json(Path(ctx.workdir), input_ref, snapshot, "verification inputs")
    write_public_json(
        Path(ctx.workdir),
        ctx.authority_artifact_ref,
        authority_projection,
        "source_authority_ref",
    )

    def saved_report(ref, field, allowed):
        path = ctx.workdir / ref
        if not path.is_file():
            return None
        report = json.loads(path.read_text(encoding="utf-8"))
        audit = field == "contract_status"
        proof = report["artifact_identity"] if audit else report
        target = report["target_identity"] if audit else report
        if (report.get(field) in allowed and proof.get("proof_id") == proof_id
                and proof.get("proof_ref") == proof_ref and target.get("target_contract_id") == target_contract_id):
            return report
        return None

    def progress(role: str, status: str, artifact: str = "") -> None:
        if artifact:
            _update_agent_call_output(ctx, role, artifact)
        parent = f"round-{ctx.round_index:04d}"
        publish_progress(
            ctx.workdir, round_index=ctx.round_index, parent_task_id=parent,
            task_id=f"{parent}-{role}", stage=role, status=status,
        )

    def accept_audit(payload, *, basis=None):
        nonlocal auditor
        report = attach_proof_contract_audit_metadata(
            payload, literal_target=target_contract_text(canonical_target), **identity
        )
        report.pop("scope_basis", None)
        if basis:
            report.update(authority="Host", scope_basis=basis)
        write_public_json(ctx.workdir, ctx.auditor_artifact_ref, report, "auditor_artifact_ref")
        auditor = report

    cached_audit = saved_report(ctx.auditor_artifact_ref, "contract_status", {"PASS", "FAIL"})
    auditor = cached_audit
    if auditor and "scope_basis" in auditor and auditor["scope_basis"] != ctx.prior_scope:
        auditor = None
    compared_kernel = None
    if ctx.prior_scope and (auditor is None or auditor.get("scope_basis")):
        prior = read_scope_basis(ctx.workdir, ctx.prior_scope, proof_ref, target_contract_id)
        comparison = _compare_scope(ctx, input_ref)
        if comparison.get("scope_unchanged") is True:
            # Only the disposition carries forward. Old manuscript locations and
            # mathematical evidence continue to belong to the original Auditor.
            accept_audit(
                {key: prior[key] for key in ("contract_status", "target_complete", "answer_mode")},
                basis=ctx.prior_scope,
            )
            compared_kernel = comparison
        else:
            # A referral belongs to the comparison call. A structural rejection
            # can end verification before a mathematical assessment is attempted.
            ctx.agent_call_ids.pop("kernel", None)
            auditor = None
    if auditor is None:
        progress("auditor", "started")
        response = ctx.contract_audit_runner(accept_audit)
        if auditor is None:
            accept_audit(response)
    audit_status = str(auditor.get("contract_status") or "VERIFIER_ERROR").upper()
    progress(
        "auditor", "skipped" if compared_kernel else "completed" if audit_status == "PASS" else "needs_work",
        ctx.auditor_artifact_ref,
    )
    audit_digest = auditor["scope_basis"]["auditor_digest"] if compared_kernel else digest(auditor)

    kernel = None

    def accept_kernel(payload):
        nonlocal kernel
        report = attach_math_verifier_metadata(payload, compact=standard, **identity)
        report["auditor_digest"] = audit_digest
        # Comparison is advisory and may only refer to the actual preceding review.
        comparison = checked_comparison(report, comparison_basis(ctx.previous_kernel))
        report.pop("blocker_comparison", None)
        if comparison:
            report["blocker_comparison"] = comparison
        write_public_json(ctx.workdir, ctx.kernel_artifact_ref, report, "kernel_artifact_ref")
        kernel = report

    if compared_kernel:
        accept_kernel(compared_kernel)
    else:
        kernel = saved_report(ctx.kernel_artifact_ref, "stage_status", {"PASS", "MATH_FAIL"})
        if kernel and kernel.get("auditor_digest", audit_digest if auditor is cached_audit else None) != audit_digest:
            kernel = None
    return_for_scope = (
        not ctx.final_assembly
        and standard
        and verification_decision.requires_scope_repair(auditor)
    )
    if return_for_scope and kernel is None:
        # Keep the existing candidate binding and repair entry points. This is
        # a Host scheduling record, never a mathematical verdict by the Kernel.
        kernel = {
            "stage_status": "NOT_RUN",
            "authority": "Host",
            "reason": "structural_repair_required",
            "auditor_digest": audit_digest,
            **identity,
        }
        write_public_json(ctx.workdir, ctx.kernel_artifact_ref, kernel, "kernel_artifact_ref")
    elif audit_status not in {"PASS", "FAIL"}:
        accept_kernel(
            {"stage_status": "VERIFIER_ERROR", "reason": "awaiting a completed structural audit"}
        )
    elif kernel is None:
        progress("kernel", "started")
        response = _run_kernel(ctx, on_accept=accept_kernel)
        if kernel is None:
            accept_kernel(response)
    status = {"NOT_RUN": "skipped", "PASS": "completed"}.get(kernel.get("stage_status"), "needs_work")
    progress("kernel", status, ctx.kernel_artifact_ref)

    final_result = verification_decision.decide_final_result(auditor=auditor, kernel=kernel)
    repair_progress = build_repair_progress(
        current_proof_md=ctx.proof_md,
        current_proof_id=proof_id,
        current_kernel=kernel,
        previous_proof_md=ctx.previous_proof_md,
        previous_kernel=ctx.previous_kernel,
        source_delta=ctx.source_delta,
    )
    index = {
        **identity,
        "source_authority_ref": ctx.authority_artifact_ref,
        "auditor_ref": ctx.auditor_artifact_ref,
        "kernel_ref": ctx.kernel_artifact_ref,
        "final_result_ref": f"{prefix}/final_result.json",
        "repair_progress_ref": f"{prefix}/repair_progress.json",
    }
    for reference, value in (
        (index["final_result_ref"], final_result),
        (index["repair_progress_ref"], repair_progress),
        (report_ref, index),
    ):
        write_public_json(Path(ctx.workdir), reference, value, "verification artifact")
    return index


def _update_agent_call_output(ctx: VerificationContext, role: str, artifact: str) -> None:
    call_id = str(ctx.agent_call_ids.get(role) or "").strip()
    if call_id:
        update_agent_call_deliverable(ctx.workdir, call_id=call_id, deliverable_ref=artifact)


def _compare_scope(ctx, input_ref):
    """A referral or an independent verdict, durably saved before the next stage."""
    ref = str(Path(ctx.report_artifact_ref).with_name("kernel_scope_comparison.json"))
    identity = {
        "verification_inputs_digest": digest((ctx.workdir / input_ref).read_bytes()),
        "scope_basis": ctx.prior_scope,
    }
    path = ctx.workdir / ref
    if path.is_file():
        saved = json.loads(path.read_text(encoding="utf-8"))
        if saved["inputs"] != identity:
            raise ValueError("scope comparison belongs to a different manuscript or scope review")
        judgment = saved["judgment"]
        if saved.get("blocker_digest") != digest(comparison_basis(ctx.previous_kernel)):
            judgment.pop("blocker_comparison", None)
        return judgment

    def accept(judgment):
        if judgment.get("scope_unchanged") is not False and judgment.get("stage_status") not in {"PASS", "MATH_FAIL"}:
            raise ValueError(f"Kernel scope comparison incomplete: {judgment.get('interface_failure', {})}")
        write_public_json(ctx.workdir, ref, {
            "inputs": identity, "judgment": judgment,
            "blocker_digest": digest(comparison_basis(ctx.previous_kernel)),
        }, "scope comparison")

    publish_progress(
        ctx.workdir, round_index=ctx.round_index, task_id=f"round-{ctx.round_index:04d}-kernel",
        parent_task_id=f"round-{ctx.round_index:04d}", stage="kernel", status="started",
    )
    result = _run_kernel(ctx, on_accept=accept, prior_scope=ctx.prior_scope, output_ref=ref)
    if not path.is_file():
        accept(result)
    _update_agent_call_output(ctx, "kernel", ref)
    return json.loads(path.read_text(encoding="utf-8"))["judgment"]


def _run_kernel(ctx: VerificationContext, *, on_accept, prior_scope=None, output_ref=None) -> dict[str, Any]:
    brief_ref = work_ref(ctx.workdir, "input/problem_brief.md")
    return run_math_verifier_kernel(
        proof_id=ctx.proof_id,
        proof_ref=ctx.proof_artifact_ref,
        target_contract_id=ctx.canonical_target["contract_id"],
        relation_llm=ctx.math_kernel_llm,
        previous_blocker=comparison_basis(ctx.previous_kernel),
        workdir=ctx.workdir,
        round_index=ctx.round_index,
        artifact_refs={
            **ctx.search_context_refs,
            "problem_file": work_ref(ctx.workdir, "input/problem.md"),
            "target_contract_file": work_ref(ctx.workdir, "input/target_contract.json"),
            "problem_brief_file": brief_ref
            if (Path(ctx.workdir) / brief_ref).is_file()
            else "",
            "proof_file": ctx.proof_artifact_ref,
            "plan_file": ctx.plan_artifact_ref,
            "source_file": ctx.authority_artifact_ref,
            "auditor_file": prior_scope["auditor_ref"] if prior_scope else ctx.auditor_artifact_ref,
            **({"prior_scope_proof": prior_scope["proof_ref"]} if prior_scope else {}),
        },
        output_ref=output_ref or ctx.kernel_artifact_ref,
        call_metadata=ctx.agent_call_ids,
        on_accept=on_accept,
    )


def _source_catalog(ctx: VerificationContext) -> dict[str, Any]:
    target_contract_id = ctx.canonical_target["contract_id"]
    inherited: list[dict[str, Any]] = []
    proof_bound: list[dict[str, Any]] = []
    current_target_ref = work_ref(ctx.workdir, "input/target_contract.json")
    from pace.artifacts.context import relation_matches_kernel
    resolved = {}
    for relation in dict_rows(ctx.verified_progress.get("verified_relations"), allow_single=True):
        dependency = _as_dict(relation.get("verified_dependency"))
        if (
            str(relation.get("status") or "").upper() != "PASS"
            or dependency.get("target_contract_id") != target_contract_id
        ):
            continue
        # Preserve the Kernel's complete statement, conditions, supports and
        # scope. The Host transports its explicit reuse decision, never
        # derives authorization from a PASS label or fills mathematical gaps.
        row = copy.deepcopy(relation)
        if (
            relation.get("reuse_authorized") is True
            and dependency.get("target_contract_ref") == current_target_ref
            and relation_matches_kernel(ctx.workdir, relation, resolved)
        ):
            inherited.append(row)
        else:
            row["usage_scope"] = "RECONSTRUCT_IN_CURRENT_PROOF"
            row["reuse_authorized"] = False
            proof_bound.append(row)
    return {
        "schema_version": VERIFICATION_AUTHORITY_SCHEMA_VERSION,
        "source_snapshot_id": "",
        "target_contract_id": target_contract_id,
        "items": [
            {"artifact_ref": ref, "sha256": digest((ctx.workdir / ref).read_bytes()),
             "authority": "SEARCH_CONTEXT_ONLY"}
            for key, ref in ctx.search_context_refs.items() if key.startswith("search_context_survey_")
        ],
        "inherited_authorities": inherited,
        "proof_bound_relations": proof_bound,
    }


def build_repair_progress(
    *,
    current_proof_md: str,
    current_proof_id: str,
    current_kernel: dict[str, Any],
    previous_proof_md: str,
    previous_kernel: dict[str, Any],
    source_delta: dict[str, Any] | None,
) -> dict[str, Any]:
    current_id = _require_binding_value(
        current_proof_id or current_kernel.get("proof_id"), "current_proof_id"
    )
    previous_id = str(_as_dict(previous_kernel).get("proof_id") or "")
    verified = verification_decision.verified_relations(current_kernel, proof_id=current_id)
    previous_verified = verification_decision.verified_relations(
        previous_kernel or {},
        proof_id=previous_id,
    )
    current_ids = {str(row["relation_id"]) for row in verified if row.get("relation_id")}
    previous_ids = {str(row["relation_id"]) for row in previous_verified if row.get("relation_id")}
    proof_changed = not previous_id or current_proof_md != previous_proof_md
    comparison = _as_dict(current_kernel.get("blocker_comparison"))
    basis = comparison_basis(previous_kernel)
    if not basis or comparison.get("basis_digest") != digest(basis):
        comparison = None
    new_ids = sorted(current_ids - previous_ids)
    lost_ids = sorted(previous_ids - current_ids)
    notes: list[str] = []
    if not proof_changed:
        notes.append("whole prover returned the parent proof unchanged")
    if new_ids:
        notes.append("new proof-bound mathematical relations passed verification")
    if lost_ids:
        notes.append("previous proof-bound relations are absent from the current proof")
    return {
        "schema_version": "repair_progress/v2",
        "proof_changed": proof_changed,
        "blocker_comparison": comparison,
        "new_verified_lemma_ids": new_ids,
        "lost_proof_bound_lemma_ids": lost_ids,
        "new_source_delta": _as_dict(source_delta),
        "advisory_notes": notes,
        "authority": "SEARCH_CONTEXT_ONLY",
    }


def _require_binding_value(value: Any, field_path: str) -> str:
    normalized = str(value or "").strip()
    if not normalized:
        raise ValueError(f"{field_path} is required for verification binding")
    return normalized
