"""Default verification boundary for the Director-led engine.

The Director-led loop deliberately keeps the selected specialist opaque.  A
Prover handoff is different: its file needs a bound scope judgment and an
independent mathematical verdict before the loop can report success. This module
adapts the verification boundary to the callback used by :mod:`director_led`.

The callback never interprets a transport response as a proof.  It accepts only
the explicitly named deliverable file, binds that file to the canonical target,
and then persists the ordinary verification report and (when valid) the full
verification binding.
"""

from __future__ import annotations

import copy
import json
from collections.abc import Callable, Mapping
from pathlib import Path, PureWindowsPath
from typing import Any

from pace.agents.director.verification_round import (
    VerificationContext,
    run_verification_round,
)
from pace.artifacts.context import stage_verified_progress
from pace.artifacts.workspace import (
    RunWorkspace,
    is_private_transport_path,
    path_has_symlink_component,
    work_ref,
)
from pace.contracts.proof.binding import (
    ProofBindingError,
    load_active_target,
    read_verification_report,
    resolve_proof_binding,
    resolve_verification,
    resolve_verification_binding,
    write_proof_manifest,
)
from pace.contracts.research.memory import digest
from pace.runtime.identifiers import new_id
from pace.runtime.json_values import as_dict as _as_dict
from pace.runtime.prompts import scoped_finding_review, standard_research


class DirectorVerifierError(RuntimeError):
    """A candidate cannot enter the Auditor/Kernel verification boundary."""


def build_default_verifier(
    *,
    llm: Any,
    workdir: Path,
    target_contract_id: str = "",
) -> Callable[..., dict[str, str]]:
    """Return the one production verifier: a persisted status and reference receipt."""

    root = Path(workdir).resolve()

    def verify(
        *,
        context: Mapping[str, Any],
        result: Mapping[str, Any],
        result_ref: str,
        round_index: int,
        decision=None,
    ) -> dict[str, str]:
        return _verify_candidate(
            llm=llm,
            root=root,
            configured_target_id=target_contract_id,
            context=context,
            result=result,
            result_ref=result_ref,
            round_index=round_index,
            continue_scope=decision is not None and decision.next_step_kind in {"CONTINUE", "APPLY_EXISTING"},
        )

    return verify


def _verify_candidate(
    *,
    llm: Any,
    root: Path,
    configured_target_id: str,
    context: Mapping[str, Any],
    result: Mapping[str, Any],
    result_ref: str,
    round_index: int,
    continue_scope: bool = False,
) -> dict[str, str]:
    """Persist independent reports once and return references to their outcome."""

    state_dir = f"{work_ref(root)}/round{round_index}/verification"
    verification_ref = f"{state_dir}/verification_report.json"
    workspace = RunWorkspace(root=root, problem_id=root.name)
    proof_id = ""
    proof_manifest_ref = ""
    proof_ref = str(context.get("output_ref") or result.get("deliverable_ref") or "")
    target_id = configured_target_id
    auditor_ref = f"{state_dir}/proof_contract_audit.json"
    kernel_ref = f"{state_dir}/math_verifier_kernel.json"
    authority_ref = f"{state_dir}/verification_authority.json"
    report = {}
    receipt = {
        "status": "VERIFIER_ERROR",
        "verification_binding_ref": "",
        "verification_ref": verification_ref,
        "verified_progress_ref": "",
        "repair_context_ref": "",
    }
    try:
        state_dir = _state_dir(root, context, result_ref, round_index)
        # The canonical target is always loaded from the run root.  A
        # Director/context projection may identify it, but cannot replace it.
        target_ref = work_ref(root, "input/target_contract.json")
        problem_ref = work_ref(root, "input/problem.md")
        for key, canonical in (
            ("target_contract_ref", target_ref),
            ("problem_ref", problem_ref),
        ):
            if _artifact_ref(context.get(key), default=canonical) != canonical:
                raise DirectorVerifierError(
                    f"{key} must reference the canonical {canonical}"
                )
        target = load_active_target(root)
        projected_target = context.get("target_contract")
        if isinstance(projected_target, Mapping) and _string(
            projected_target.get("contract_id")
        ) not in {"", _string(target.get("contract_id"))}:
            raise DirectorVerifierError(
                "Director context target_contract differs from canonical target"
            )
        target_id = _string(target.get("contract_id"))
        if not target_id:
            raise DirectorVerifierError("canonical target contract has no contract_id")
        context_target_id = _string(context.get("target_contract_id"))
        if context_target_id and context_target_id != target_id:
            raise DirectorVerifierError(
                "Director context target_contract_id differs from canonical target"
            )
        if configured_target_id and configured_target_id != target_id:
            raise DirectorVerifierError(
                "Director-led verifier target_contract_id differs from canonical target"
            )

        result_status = _string(result.get("status")).upper()
        if result_status != "SUCCEEDED":
            raise DirectorVerifierError(
                "only a successful Prover handoff can enter verification"
            )
        proof_ref = _candidate_ref(root, result)
        # In the production Director-led path the Host assignment commits the
        # output path before the Prover runs.  The verifier must inspect that
        # exact path, never a path inferred from another result field.
        assigned_ref = _string(context.get("output_ref")).replace("\\", "/")
        if assigned_ref:
            _ensure_relative_ref(assigned_ref, "output_ref")
            if proof_ref != assigned_ref:
                raise DirectorVerifierError(
                    "Prover deliverable_ref differs from Host assignment output_ref"
                )
        proof_text = _read_proof(root, proof_ref)
        proof_id, proof_manifest_ref = _ensure_proof_binding(
            root,
            proof_ref=proof_ref,
            target_contract_id=target_id,
        )

        _, plan_ref = _load_optional_object(
            root,
            context,
            key="theorem_decomposition_plan",
            ref_key="plan_artifact_ref",
            default_ref="proof_plan.json",
        )
        progress_ref = _string(context.get("verified_progress_ref"))
        progress_path = (
            _resolve_optional_file(root, progress_ref, "verified_progress_ref")
            if progress_ref
            else None
        )
        verified_progress = (
            _read_object(progress_path) if progress_path is not None else {}
        )
        previous = _previous_candidate(root, context, round_index, target_id)

        authority_ref = _artifact_ref(
            context.get("authority_artifact_ref")
            or context.get("verification_authority_ref")
            or f"{state_dir}/verification_authority.json",
            default=f"{state_dir}/verification_authority.json",
        )
        auditor_ref = _artifact_ref(
            context.get("auditor_artifact_ref")
            or f"{state_dir}/proof_contract_audit.json",
            default=f"{state_dir}/proof_contract_audit.json",
        )
        verification_ref = f"{state_dir}/verification_report.json"
        _ensure_relative_ref(authority_ref, "authority_artifact_ref")
        _ensure_relative_ref(auditor_ref, "auditor_artifact_ref")
        # Every Host-owned output is committed under the exact lexical run
        # path.  An in-run alias is still a different artifact identity and a
        # parent alias could redirect writes outside this run.
        for field, reference in (
            ("authority_artifact_ref", authority_ref),
            ("auditor_artifact_ref", auditor_ref),
            ("verification_ref", verification_ref),
            ("kernel_ref", f"{state_dir}/math_verifier_kernel.json"),
            ("binding_ref", f"{state_dir}/verification_binding.json"),
        ):
            _safe_output_path(root, reference, field)
        for name in (
            "proof_contract_audit.json",
            "kernel_scope_comparison.json",
            "math_verifier_kernel.json",
            "final_result.json",
            "repair_progress.json",
            "repair_context.json",
            "verified_progress.json",
            "verification_report.json",
        ):
            _safe_output_path(
                root,
                f"{state_dir}/{name}",
                f"verification artifact {name}",
            )

        # The authority projection is produced by run_verification_round.  Its
        # source input remains optional search context; no source is invented.
        artifact_refs = {
            "problem_file": problem_ref,
            "target_contract_file": target_ref,
            "problem_brief_file": _existing_ref(
                root,
                context,
                "problem_brief_ref",
                work_ref(root, "input/problem_brief.md"),
            ),
            "proof_file": proof_ref,
            "plan_file": plan_ref,
            "source_file": authority_ref,
        }
        dependencies = {}
        if scoped_finding_review(root) and context.get("assignment_ref"):
            dependencies = _review_dependencies(root, proof_ref, target_id)
            artifact_refs.update(dependencies)

        verification_call_ids: dict[str, str] = {}

        def audit_runner(on_accept) -> dict[str, Any]:
            from pace.agents.auditor import (
                run_proof_contract_auditor,
            )

            comparison_ref = f"{state_dir}/kernel_scope_comparison.json"
            if (root / comparison_ref).is_file():
                comparison = _read_object(root / comparison_ref)
                if comparison["judgment"].get("scope_unchanged") is False:
                    artifact_refs["scope_question_file"] = comparison_ref
            return run_proof_contract_auditor(
                llm=llm,
                workdir=root,
                call_name=f"director_led_proof_contract_auditor_round_{round_index:04d}",
                artifact_refs=artifact_refs,
                round_index=round_index,
                output_ref=auditor_ref,
                target_contract_id=str(context.get("target_contract_id") or ""),
                call_metadata=verification_call_ids,
                on_accept=on_accept,
            )

        verification_context = VerificationContext(
            proof_md=proof_text,
            canonical_target=target,
            proof_id=proof_id,
            proof_search_state={
                "verified_progress": verified_progress,
                "survey_evidence_delta": _as_dict(context.get("survey_evidence_delta")),
            },
            contract_audit_runner=audit_runner,
            math_kernel_llm=llm,
            workdir=root,
            round_index=round_index,
            proof_artifact_ref=proof_ref,
            plan_artifact_ref=plan_ref,
            authority_artifact_ref=authority_ref,
            auditor_artifact_ref=auditor_ref,
            kernel_artifact_ref=f"{state_dir}/math_verifier_kernel.json",
            report_artifact_ref=verification_ref,
            previous_kernel=previous.get("kernel", {}),
            previous_proof_md=previous.get("proof_text", ""),
            agent_call_ids=verification_call_ids,
            search_context_refs=dependencies,
            prior_scope=(
                _prior_scope(root, previous)
                if continue_scope and standard_research(root) else None
            ),
            final_assembly=context.get("final_assembly") is True,
        )
        report = run_verification_round(verification_context)
        final = _read_object(root / report["final_result_ref"])
        if final["verification_interface_failures"]:
            report["interface_failure"] = {
                "reason_code": "verifier_interface_failed",
                "diagnostics": final["verification_interface_failures"],
            }
        else:
            blockers = final["canonical_blockers"]
            binding = {
                "binding_status": "VERIFIED"
                if final["result"] == "PASS"
                else "MATH_FAIL",
                "target_contract_id": target_id,
                "target_contract_ref": work_ref(root, "input/target_contract.json"),
                "proof_id": proof_id,
                "proof_ref": proof_ref,
                "proof_manifest_ref": proof_manifest_ref,
                "source_authority_ref": authority_ref,
                "verification_ref": verification_ref,
                "auditor_ref": auditor_ref,
                "kernel_ref": kernel_ref,
                "verification_inputs_ref": f"{state_dir}/verification_inputs.json",
                "blocker_ref": f"{report['final_result_ref']}#/canonical_blockers/0"
                if blockers
                else "",
            }
            binding_ref = f"{state_dir}/verification_binding.json"
            workspace.write_json(binding_ref, binding)
            resolved = resolve_verification_binding(
                root,
                verification_binding_ref=binding_ref,
                proof_id=proof_id,
                proof_ref=proof_ref,
                target_contract_id=target_id,
                verification_ref=verification_ref,
            )
            receipt.update(
                status=resolved["status"], verification_binding_ref=binding_ref
            )
    except Exception as exc:
        report = {
            "proof_id": proof_id,
            "proof_ref": proof_ref,
            "target_contract_id": target_id,
            **{
                field: ref if (root / ref).is_file() else ""
                for field, ref in (
                    ("auditor_ref", auditor_ref),
                    ("kernel_ref", kernel_ref),
                    ("source_authority_ref", authority_ref),
                )
            },
            "final_result_ref": f"{state_dir}/final_result.json",
            "repair_progress_ref": "",
            "interface_failure": {
                "reason_code": "director_verifier_failed",
                "diagnostics": [
                    {"error_type": type(exc).__name__, "message": str(exc)}
                ],
            },
        }
        if not (root / report["final_result_ref"]).is_file():
            workspace.write_json(
                report["final_result_ref"],
                {
                    "result": "FAILED",
                    "failure_owner": "INTERFACE",
                    "interface_failure": report["interface_failure"],
                },
            )
    if receipt["status"] == "VERIFIER_ERROR":
        workspace.write_json(verification_ref, report)
    resolved = resolve_verification(
        root,
        receipt,
        target_contract_id=target_id,
        candidate_ref=proof_ref,
    )
    if resolved["status"] == "VERIFIER_ERROR":
        # Keep the diagnostic and role receipts for recovery. Mathematical
        # progress requires the completed binding, even when Kernel returned PASS.
        receipt["repair_context_ref"] = _write_repair_context(
            root, verification_ref, report
        )
        return receipt
    receipt["verified_progress_ref"] = stage_verified_progress(
        root,
        output_ref=f"{state_dir}/verified_progress.json",
        binding={
            "proof_id": proof_id,
            "proof_ref": proof_ref,
            "target_contract_id": target_id,
            "target_contract_ref": work_ref(root, "input/target_contract.json"),
            "verification_ref": verification_ref,
            "kernel_ref": report.get("kernel_ref", ""),
        },
        kernel=resolved["kernel"],
        final_result=resolved["final_result"],
    )
    receipt["repair_context_ref"] = _write_repair_context(
        root, verification_ref, report
    )
    return receipt


def _write_repair_context(
    root: Path, verification_ref: str, report: Mapping[str, Any]
) -> str:
    """Deliver the original evidence files to the next mathematical role."""

    refs = [
        verification_ref,
        *(
            report.get(name, "")
            for name in (
                "proof_ref",
                "auditor_ref",
                "kernel_ref",
                "source_authority_ref",
                "final_result_ref",
                "repair_progress_ref",
            )
        ),
    ]
    reference = (Path(verification_ref).parent / "repair_context.json").as_posix()
    RunWorkspace(root=root, problem_id=root.name).write_json(
        reference,
        {
            "input_refs": list(
                dict.fromkeys(ref for ref in refs if ref and (root / ref).is_file())
            ),
        },
    )
    return reference


def _review_dependencies(root, proof_ref, target_id):
    """Expose the Host-checked versions to both reviewers through one optional index."""
    from pace.agents.director.context import task_context
    from pace.contracts.research.memory import read_json

    ref = str(Path(proof_ref).with_name("dependency_manifest.json"))
    if not (root / ref).is_file():
        return {}
    manifest = read_json(root, ref)
    if manifest["target_contract_id"] != target_id:
        raise ValueError("dependency manifest belongs to another target")
    context = task_context(root, proof_ref)
    required = set(context["required_refs"])
    versions = {row["source_ref"]: row["sha256"] for row in context["bindings"] if row["ref"] in required}
    files = {}
    from pace.artifacts.results import check_dependency_entry
    for entry in manifest["entries"]:
        check_dependency_entry(root, entry, target_id)
        for kind in ("source", "verification"):
            path = entry[f"{kind}_ref"]
            if versions.get(path) != entry[f"{kind}_sha256"]:
                raise ValueError(f"review dependency differs from the frozen assignment: {path}")
            files.setdefault(path, None)
    return {"dependency_manifest": ref, **{f"dependency_file_{i}": path for i, path in enumerate(files)}}


def _previous_candidate(root, context, round_index, target_id):
    """Resolve one earlier, bound whole review for both scope and repair context."""
    turn = Path(work_ref(root))
    checkpoint = context.get("previous_verification_ref")
    expected_result = None
    # A research task between proof attempts can clear the direct predecessor.
    # Only the most recent completed Prover is eligible in that case.
    if not checkpoint:
        for ref in reversed(context.get("completed_result_refs", ())):
            path = Path(ref)
            if path.name != "agent_result.json" or path.parent.parent != turn:
                continue
            if path.parent.name == f"round{round_index}":
                continue
            result = _read_object(_resolve_file(root, ref, "completed_result_ref"))
            if result.get("agent_id") == "prover" and result.get("status") == "SUCCEEDED":
                expected_result = ref
                checkpoint = str(path.parent / "verification/verification.json")
                break
    if not checkpoint:
        return {}
    folder = Path(checkpoint).parent
    number = folder.parent.name.removeprefix("round")
    if (folder.parent.parent != turn or not number.isdecimal() or int(number) >= round_index
            or Path(checkpoint) != turn / f"round{int(number)}" / "verification/verification.json"):
        return {}
    try:
        path = _resolve_optional_file(root, checkpoint, "previous_verification_ref")
        if path is None:
            return {}
        envelope = _read_object(path)
        owner = envelope.get("specialist_result_ref")
        if (expected_result and owner != expected_result) or (
            owner and owner != str(folder.parent / "agent_result.json")
        ):
            return {}
        receipt = envelope["verification"]
        if (receipt["status"] not in {"PASS", "FAILED"}
                or receipt["verification_ref"] != str(folder / "verification_report.json")
                or receipt["verification_binding_ref"] != str(folder / "verification_binding.json")):
            return {}
        report = read_verification_report(root, receipt["verification_ref"])
        proof_ref = report["proof_ref"]
        if not Path(proof_ref).is_relative_to(folder.parent):
            return {}
        if owner:
            result = _read_object(_resolve_file(root, owner, "previous author"))
            if (result.get("agent_id") != "prover" or result.get("status") != "SUCCEEDED"
                    or result.get("deliverable_ref") != proof_ref):
                return {}
        prior = resolve_verification(
            root, receipt, candidate_ref=proof_ref, target_contract_id=target_id,
        )
        prior["proof_text"] = _resolve_file(root, proof_ref, "previous proof").read_text(encoding="utf-8")
        return prior
    except (ProofBindingError, DirectorVerifierError, KeyError, OSError, ValueError, TypeError):
        # Missing or inconsistent prior evidence cannot authorize a comparison.
        return {}


def _prior_scope(root, prior):
    audit = prior.get("auditor", {})
    if (audit.get("contract_status") != "PASS" or not isinstance(audit.get("target_complete"), bool)
            or not audit.get("answer_mode")):
        return None
    # Scope follows the independently audited original. The mathematical gap
    # follows the immediately preceding reviewed proof, which may be different.
    if audit.get("scope_basis"):
        return audit["scope_basis"]
    if audit.get("authority") != "ProofContractAuditor":
        return None
    proof = prior["artifact_refs"]["proof"]
    return {
        "proof_ref": proof, "proof_digest": digest((root / proof).read_bytes()),
        "auditor_ref": prior["artifact_refs"]["auditor"], "auditor_digest": digest(audit),
    }


def _ensure_proof_binding(
    root: Path,
    *,
    proof_ref: str,
    target_contract_id: str,
) -> tuple[str, str]:
    path = _resolve_file(root, proof_ref, "deliverable_ref")
    manifest_path = path.parent / "proof_manifest.json"
    _safe_output_path(
        root,
        manifest_path.relative_to(Path(root).resolve()).as_posix(),
        "proof_manifest_ref",
    )
    if manifest_path.is_file():
        manifest = _read_object(manifest_path)
        proof_id = _string(manifest.get("proof_id"))
        manifest_ref = manifest_path.relative_to(root).as_posix()
        resolve_proof_binding(
            root,
            proof_manifest_ref=manifest_ref,
            proof_id=proof_id,
            proof_ref=proof_ref,
        )
        return proof_id, manifest_ref
    # The Host, rather than the Prover response, owns the proof identity.
    proof_id = new_id("PROOF")
    manifest_ref = write_proof_manifest(
        root,
        target_contract_id=target_contract_id,
        proof_id=proof_id,
        proof_ref=proof_ref,
    )
    return proof_id, manifest_ref


def _candidate_ref(root: Path, result: Mapping[str, Any]) -> str:
    # ``deliverable_ref`` is the sole current Prover handoff field.  The
    # proof-specific names were removed with the old response protocol; never
    # treat them as aliases during verification.
    if "proof_ref" in result or "candidate_proof_ref" in result:
        raise DirectorVerifierError(
            "Prover result uses an unsupported proof reference alias"
        )
    candidate = result.get("deliverable_ref")
    if not isinstance(candidate, str) or not candidate.strip():
        raise DirectorVerifierError("Prover result has no deliverable_ref")
    ref = candidate.strip().replace("\\", "/")
    _resolve_file(root, ref, "deliverable_ref")
    return ref


def _read_proof(root: Path, proof_ref: str) -> str:
    path = _resolve_file(root, proof_ref, "proof_ref")
    try:
        value = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise DirectorVerifierError(
            f"cannot read Prover deliverable: {proof_ref}"
        ) from exc
    if not value.strip():
        raise DirectorVerifierError("Prover deliverable is empty")
    return value


def _load_optional_object(
    root: Path,
    context: Mapping[str, Any],
    *,
    key: str,
    ref_key: str,
    default_ref: str,
) -> tuple[dict[str, Any], str]:
    value = context.get(key)
    if isinstance(value, Mapping):
        inline_ref = _string(context.get(ref_key))
        if inline_ref:
            _ensure_relative_ref(inline_ref, ref_key)
        return copy.deepcopy(dict(value)), inline_ref
    ref = _artifact_ref(context.get(ref_key), default=default_ref)
    if not ref:
        return {}, ""
    path = _resolve_optional_file(root, ref, ref_key)
    if path is None:
        return {}, ""
    return _read_object(path), ref


def _existing_ref(
    root: Path,
    context: Mapping[str, Any],
    key: str,
    default: str,
) -> str:
    ref = _artifact_ref(context.get(key), default=default)
    if not ref:
        return ""
    return ref if _resolve_optional_file(root, ref, key) is not None else ""


def _state_dir(
    root: Path, context: Mapping[str, Any], result_ref: str, round_index: int
) -> str:
    expected = f"{work_ref(root)}/round{int(round_index)}/verification"
    explicit = _string(
        context.get("verification_dir") or context.get("state_dir") or ""
    ).replace("\\", "/")
    if explicit:
        _ensure_relative_ref(explicit, "verification_dir")
        normalized = explicit.strip("/")
        if normalized != expected:
            raise DirectorVerifierError(
                "verification_dir must be the current Director round directory"
            )
        return expected
    parent = Path(result_ref.replace("\\", "/")).parent.as_posix()
    if parent not in {"", "."} and parent != ".." and ".." not in Path(parent).parts:
        if parent != str(Path(expected).parent):
            raise DirectorVerifierError(
                "result_ref must belong to the current Director round"
            )
        return expected
    return expected


def _artifact_ref(value: Any, *, default: str) -> str:
    raw = _string(value).replace("\\", "/").strip()
    return raw or default


def _ensure_relative_ref(value: str, field: str) -> None:
    path = Path(str(value or ""))
    if (
        path.is_absolute()
        or PureWindowsPath(str(value or "")).is_absolute()
        or "." in path.parts
        or ".." in path.parts
        or is_private_transport_path(path)
    ):
        raise DirectorVerifierError(
            f"{field} must be a public relative workspace reference"
        )


def _resolve_file(root: Path, ref: str, field: str) -> Path:
    path = _safe_output_path(root, ref, field)
    if not path.is_file():
        raise DirectorVerifierError(f"{field} does not name a file: {ref}")
    return path


def _resolve_optional_file(root: Path, ref: str, field: str) -> Path | None:
    """Resolve an optional artifact with the same real-path boundary as required files."""

    path = _safe_output_path(root, ref, field)
    return path if path.is_file() else None


def _safe_output_path(root: Path, ref: str, field: str) -> Path:
    """Resolve one workspace path without following a lexical symlink."""

    normalized = str(ref or "").strip().replace("\\", "/")
    _ensure_relative_ref(normalized, field)
    root_path = Path(root).resolve()
    lexical = root_path / normalized
    if path_has_symlink_component(root_path, lexical):
        raise DirectorVerifierError(f"{field} must not contain a symlink: {normalized}")
    try:
        resolved = lexical.resolve()
        relative = resolved.relative_to(root_path)
    except (OSError, RuntimeError, ValueError) as exc:
        raise DirectorVerifierError(
            f"{field} escapes the run workspace: {normalized}"
        ) from exc
    if is_private_transport_path(relative):
        raise DirectorVerifierError(
            f"{field} points to a private or transport artifact"
        )
    return resolved


def _read_object(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise DirectorVerifierError(f"cannot read JSON artifact: {path}") from exc
    if not isinstance(value, dict):
        raise DirectorVerifierError(f"JSON artifact must be an object: {path}")
    return value


def _string(value: Any) -> str:
    """Read an optional string without changing a caller-owned type."""

    if value is None:
        return ""
    if not isinstance(value, str):
        raise DirectorVerifierError("verifier handoff string fields must be strings")
    return value.strip()


__all__ = [
    "DirectorVerifierError",
    "build_default_verifier",
]
