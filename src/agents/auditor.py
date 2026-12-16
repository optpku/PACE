from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from pace.agents.prompt_composer import render_role_task, review_file_list
from pace.artifacts.workspace import is_rci_critic_material, work_ref
from pace.runtime.prompts import standard_workflow, standard_research
from pace.runtime.json_values import as_dict as _as_dict
from pace.runtime.semantic import (
    SemanticCallSpec,
    SemanticInterfaceFailure,
    SemanticRepresentationFailure,
    failure_payload,
    semantic_call,
)

SCHEMA_VERSION = "proof_contract_audit/v6"


def run_proof_contract_auditor(
    *,
    llm: Any,
    workdir: Path,
    artifact_refs: dict[str, str],
    call_name: str,
    round_index: int = 0,
    output_ref: str = "",
    target_contract_id: str = "",
    call_metadata: dict[str, str] | None = None,
    on_accept: Callable[[dict], None] | None = None,
) -> dict[str, Any]:
    """Execute the model-facing Auditor role behind the agents boundary."""

    lean = standard_research(workdir)
    if lean:
        artifact_refs = {
            "problem_file": work_ref(workdir, "input/problem.md"),
            "target_contract_file": work_ref(workdir, "input/target_contract.json"),
            **artifact_refs,
        }
    input_refs = tuple(ref for ref in artifact_refs.values() if str(ref or ""))
    metadata = {}
    if lean:
        required = tuple(dict.fromkeys(
            artifact_refs[name] for name in ("problem_file", "target_contract_file", "proof_file", "scope_question_file")
            if artifact_refs.get(name)
        ))
        metadata["archive_refs"] = [
            ref for ref in dict.fromkeys(input_refs) if ref not in required and not is_rci_critic_material(ref)
        ]
        input_refs = required

    def recorded_verdict(payload):
        if not lean:
            return payload
        values = dict(payload)
        coverage = values.pop("coverage")
        return {**values, "contract_status": "PASS" if coverage in {"COMPLETE", "PERMITTED_PARTIAL"} else "FAIL",
                "target_complete": coverage == "COMPLETE"}

    result = semantic_call(
        llm,
        build_proof_contract_auditor_prompt(artifact_refs=artifact_refs, workdir=workdir),
        workdir=workdir,
        call_name=call_name,
        input_refs=input_refs,
        spec=SemanticCallSpec(
            role="proof_contract_auditor",
            semantic_schema=research_audit_schema() if lean else proof_contract_auditor_output_schema(),
            host_schema_version=SCHEMA_VERSION,
            authority="ProofContractAuditor",
            on_accept=(lambda payload: on_accept(recorded_verdict(payload))) if on_accept else None,
        ),
        host_metadata={
            **metadata,
            "agent_id": "proof_contract_auditor",
            "task_id": f"round-{int(round_index or 0):04d}-auditor",
            "parent_task_id": f"round-{int(round_index or 0):04d}",
            "round_index": int(round_index or 0),
            "output_ref": str(output_ref or ""),
            "target_contract_id": str(target_contract_id or ""),
        },
    )
    if call_metadata is not None:
        call_id = str(result.host.get("call_id") or "")
        call_metadata["call_id"] = call_id
        call_metadata["auditor"] = call_id
    if isinstance(result, SemanticInterfaceFailure):
        return {
            "contract_status": "VERIFIER_ERROR",
            "interface_failure": {"host": result.host, "diagnostics": list(result.diagnostics)},
        }
    if isinstance(result, SemanticRepresentationFailure):
        return {
            "contract_status": "VERIFIER_ERROR",
            "reported_output": result.payload,
            "semantic_failure": failure_payload(result, stage="PROOF_CONTRACT_AUDITOR"),
        }
    return recorded_verdict(result.payload)


def attach_proof_contract_audit_metadata(
    report: Any,
    *,
    proof_id: str,
    proof_ref: str,
    target_contract_id: str,
    literal_target: str = "",
) -> dict[str, Any]:
    """Attach candidate identity without rewriting the Auditor's evidence."""

    if not isinstance(report, dict):
        report = {
            "contract_status": "VERIFIER_ERROR",
            "interface_failure": {"reason": "auditor_output_is_not_object"},
            "reported_output": report,
        }
    raw = dict(report)
    current_proof_id = str(proof_id or "").strip()
    current_proof_ref = str(proof_ref or "").strip()
    current_target_contract_id = str(target_contract_id or "").strip()
    missing_bindings = [
        field
        for field, value in (
            ("proof_id", current_proof_id),
            ("proof_ref", current_proof_ref),
            ("target_contract_id", current_target_contract_id),
        )
        if not value
    ]
    if missing_bindings:
        raise ValueError(
            "proof contract audit metadata requires non-empty bindings: "
            + ", ".join(missing_bindings)
        )
    raw.update(
        {
            "schema_version": SCHEMA_VERSION,
            "literal_target": str(literal_target or raw.get("literal_target") or ""),
            "target_identity": {
                **_as_dict(raw.get("target_identity")),
                "target_contract_id": current_target_contract_id,
                "proof_id": current_proof_id,
            },
            "artifact_identity": {"proof_id": current_proof_id, "proof_ref": current_proof_ref},
            "authority": "ProofContractAuditor",
        }
    )
    return raw


def build_proof_contract_auditor_prompt(*, artifact_refs: dict[str, str], workdir: Path) -> str:
    lean = standard_research(workdir)
    files = [
        (
            "current source authority bundle",
            artifact_refs.get("source_file", "" if lean else "memory/plan_source_bundle.json"),
        ),
        ("on-demand Plan context", artifact_refs.get("plan_file", "")),
        ("coverage question referred by the Kernel", artifact_refs.get("scope_question_file", "")),
        ("current verified mathematical progress", artifact_refs.get("verified_progress_file", ""),),
        ("dependency index with on-demand originals and scope-specific receipts", artifact_refs.get("dependency_manifest", "")),
    ]
    file_lines = review_file_list(
        workdir, artifact_refs, files, on_demand=lean,
        proof_label="locate the claimed result, assumptions and target coverage"
        if standard_workflow(workdir) else "read completely: current proof",
    )
    return render_role_task(
        "auditor/research.md" if lean else "auditor/role.md",
        workdir=workdir,
        artifact_refs=file_lines,
    )


def proof_contract_auditor_output_schema() -> dict[str, Any]:
    # Candidate acceptance and coverage of the literal target drive separate decisions.
    return {
        "type": "object",
        "properties": {
            "contract_status": {"type": "string", "enum": ["PASS", "FAIL"]},
            "target_complete": {"type": "boolean"},
        },
        "required": ["contract_status", "target_complete"],
        "additionalProperties": True,
    }


def research_audit_schema():
    from pace.runtime.schema import closed_object

    text = {"type": "string"}
    return closed_object({
        "coverage": {**text, "enum": ["COMPLETE", "PERMITTED_PARTIAL", "INSUFFICIENT"]},
        "answer_mode": {**text, "enum": ["POSITIVE_PROOF", "TARGET_REFUTATION", "ILL_POSEDNESS",
                                        "CONDITIONAL_ANSWER", "UNSUPPORTED_ABANDONMENT", "UNCLEAR"]},
        "summary": text,
        "kernel_hints": {"type": "array", "items": text},
        "return_for_scope_repair": {"type": "boolean"},
        "blocking_violations": {"type": "array", "items": closed_object({
            "requirement": text, "candidate_evidence": text,
        })},
    }, required=("coverage", "answer_mode"))


def build_instructions(*, workdir: Path, resources: Path) -> str:
    from pace.agents.prompt_composer import compose_instructions

    return compose_instructions(
        workdir=workdir,
        role="PROOF_CONTRACT_AUDITOR",
        resources=resources,
        refs=("auditor/research.md" if standard_research(workdir) else "auditor/role.md",
              "shared/output/structured.md"),
    )
