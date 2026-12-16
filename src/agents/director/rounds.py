"""Check the exact assignment, prompt and verifier receipts for one round."""

from __future__ import annotations

import inspect
import json
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
from typing import Any

from pace.agents.director.state import (
    DIRECTOR_LED_ASSIGNMENT_SCHEMA_VERSION,
    DIRECTOR_LED_ROUND_SCHEMA_VERSION,
    DirectorLedEngineError,
    field_errors,
)
from pace.artifacts.workspace import public_ref_path
from pace.contracts.research.director_protocol import (
    DIRECTOR_FIELDS,
    DIRECTOR_PROTOCOL_SCHEMA_VERSION,
    DirectorAction,
    DirectorDecision,
    DirectorProtocolError,
    parse_director_decision,
    DISPATCHABLE_AGENT_IDS,
)


def _check_round_record(
    value,
    name,
    round_index,
    bindings,
    *,
    required=(),
    optional=(),
    schema=DIRECTOR_LED_ROUND_SCHEMA_VERSION,
):
    """Check the closed envelope and its exact Host bindings before reusing a checkpoint."""
    if not isinstance(value, Mapping):
        raise DirectorLedEngineError(f"{name} must be a JSON object")
    fields = {"schema_version", "round_index", *bindings, *required}
    if errors := field_errors(value, fields, optional):
        raise DirectorLedEngineError(f"{name} fields are closed ({errors})")
    if value["schema_version"] != schema:
        raise DirectorLedEngineError(f"unsupported {name} schema")
    if type(value["round_index"]) is not int or value["round_index"] != round_index:
        raise DirectorLedEngineError(f"{name} has an invalid or mismatched round_index")
    for key, expected in bindings.items():
        if not isinstance(expected, str) or not expected.strip() or value[key] != expected:
            raise DirectorLedEngineError(f"{name} {key} differs from Host binding")


def _coerce_decision(value: Any) -> DirectorDecision:
    if isinstance(value, DirectorDecision):
        decision = value
        # Re-run Host checks against the current public snapshot even when a
        # collaborator constructed a dataclass directly.
        from pace.contracts.research.director_protocol import validate_director_decision

        validate_director_decision(decision, max_parallel_agents=None)
        return decision
    if not isinstance(value, Mapping):
        raise DirectorProtocolError("Director handler must return a decision object")
    return parse_director_decision(value, max_parallel_agents=None)


def _coerce_persisted_decision(
    value: Any,
    *,
    expected_round_index: int | None = None,
) -> DirectorDecision:
    """Remove only known Host fields before parsing a closed Director decision."""
    if not isinstance(value, Mapping):
        raise DirectorProtocolError("persisted director decision must be a JSON object")
    from pace.contracts.research.director_protocol import (
        MEMORY_DIRECTOR_FIELDS,
        MEMORY_DIRECTOR_SCHEMA_VERSION,
    )

    version = value.get("schema_version")
    fields = set(DIRECTOR_FIELDS) | (
        MEMORY_DIRECTOR_FIELDS if version == MEMORY_DIRECTOR_SCHEMA_VERSION else set()
    )
    if "stop_reason" in value:
        fields.add("stop_reason")
    for optional in ("review_uses", "branch_id"):
        if optional not in value:
            fields.discard(optional)
    expected_fields = fields | {"schema_version", "round_index"}
    if "final_assembly" in value:
        expected_fields.add("final_assembly")
        if value["final_assembly"] is not True:
            raise DirectorProtocolError("invalid Host final assembly marker")
    if errors := field_errors(value, expected_fields):
        raise DirectorProtocolError(f"persisted director decision envelope is closed ({errors})")
    if version not in {DIRECTOR_PROTOCOL_SCHEMA_VERSION, MEMORY_DIRECTOR_SCHEMA_VERSION}:
        raise DirectorProtocolError("persisted director decision has an unsupported schema_version")
    round_index = value.get("round_index")
    if isinstance(round_index, bool) or not isinstance(round_index, int):
        raise DirectorProtocolError("persisted director decision round_index must be an integer")
    if expected_round_index is not None and round_index != int(expected_round_index):
        raise DirectorProtocolError("persisted director decision belongs to a different round")
    payload = {field: value[field] for field in fields}
    decision = parse_director_decision(payload, max_parallel_agents=None)
    if value.get("final_assembly") and (decision.agent_id != "prover" or decision.parallel_tasks):
        raise DirectorProtocolError("Host final assembly requires a single Prover dispatch")
    return decision


def _validate_assignment(
    value: Any,
    *,
    decision: DirectorDecision,
    assignment_ref: str,
    directive_ref: str,
    round_index: int,
    expected_output_ref: str,
    expected_input_refs: tuple[str, ...],
) -> None:
    """Reject an assignment that no longer matches the committed dispatch."""
    if (
        not isinstance(decision, DirectorDecision)
        or decision.action is not DirectorAction.DISPATCH
        or decision.agent_id not in DISPATCHABLE_AGENT_IDS
    ):
        raise DirectorLedEngineError("assignment validation requires a DISPATCH decision")
    _check_round_record(
        value,
        "Director assignment",
        round_index,
        {
            "agent_id": decision.agent_id,
            "prompt_brief": decision.prompt_brief,
            "output_ref": expected_output_ref,
            "director_decision_ref": directive_ref,
        },
        required=("input_refs",),
        optional=("assembly_source", "context_binding"),
        schema=DIRECTOR_LED_ASSIGNMENT_SCHEMA_VERSION,
    )
    inputs = value["input_refs"]
    if (
        not isinstance(inputs, list)
        or tuple(inputs) != expected_input_refs
        or any(not isinstance(ref, str) or not ref.strip() for ref in inputs)
        or len(set(inputs)) != len(inputs)
    ):
        raise DirectorLedEngineError("Director assignment input_refs differ from Host binding")

    # Both checkpoint references must identify the same round-local files.
    # This also rejects an absolute or parent-traversing state reference before
    # it can be used as a continuation binding.
    for ref, field_name in (
        (assignment_ref, "assignment_ref"),
        (directive_ref, "director_decision_ref"),
        (expected_output_ref, "output_ref"),
    ):
        try:
            public_ref_path(str(ref or ""), field_name)
        except ValueError as exc:
            raise DirectorLedEngineError(f"Director assignment {field_name} must be a public relative ref") from exc

    assignment_path = Path(str(assignment_ref).replace("\\", "/"))
    directive_path = Path(str(directive_ref).replace("\\", "/"))
    expected_assignment = directive_path.parent / "assignment" / "task.json"
    if assignment_path.as_posix() != expected_assignment.as_posix():
        raise DirectorLedEngineError("Director assignment ref is not bound to its directive round")


def _validate_verification_checkpoint(
    value: Any,
    *,
    expected_round_index: int,
    expected_specialist_result_ref: str,
) -> Mapping[str, Any]:
    """A verdict can be restored only for the exact Prover result in this round."""
    _check_round_record(
        value,
        "verification checkpoint",
        expected_round_index,
        {"specialist_result_ref": expected_specialist_result_ref},
        required=("verification",),
    )
    verification = value.get("verification")
    if not isinstance(verification, Mapping):
        raise DirectorLedEngineError("Director-led verification checkpoint has no object verifier handoff")
    return verification


def _validate_composer_prompt(value: Any, *, source: str) -> str:
    """Require usable prompt bytes without interpreting their contents."""

    if not isinstance(value, str) or not value.strip():
        raise DirectorLedEngineError(f"{source} prompt is empty")
    return value


def _specialist_handoff(value: Any, agent_id: str) -> tuple[dict[str, Any], str]:
    """Validate the current handoff before committing it or scheduling verification."""
    if not isinstance(value, Mapping):
        raise DirectorLedEngineError("specialist handoff must be a JSON object")
    if value.get("agent_id") != agent_id:
        raise DirectorLedEngineError("specialist result agent_id differs from dispatched agent")
    if "proof_ref" in value or "candidate_proof_ref" in value:
        raise DirectorLedEngineError("specialist handoff must use deliverable_ref for its artifact")
    raw_status = value.get("status")
    if not isinstance(raw_status, str) or not raw_status.strip():
        raise DirectorLedEngineError("specialist handoff requires an explicit status")
    status = raw_status.strip().upper()
    record = {**value, "status": status}
    if status != "SUCCEEDED":
        return record, ""
    ref = record.get("deliverable_ref")
    if not isinstance(ref, str) or not ref.strip():
        raise DirectorLedEngineError("successful specialist handoff requires an explicit deliverable_ref")
    return record, ref.strip()


def _invoke(handler: Callable[..., Any], **kwargs: Any) -> Any:
    """Allow injected agents to accept a subset of the dispatch fields."""
    try:
        parameters = inspect.signature(handler).parameters
    except (TypeError, ValueError):
        return handler(**kwargs)
    if not any(p.kind == inspect.Parameter.VAR_KEYWORD for p in parameters.values()):
        kwargs = {k: kwargs[k] for k, p in parameters.items()
                  if k in kwargs and p.kind in (p.POSITIONAL_OR_KEYWORD, p.KEYWORD_ONLY)}
    return handler(**kwargs)


def _unique_strings(values: Iterable[str]) -> tuple[str, ...]:
    return tuple(dict.fromkeys(text for value in values if (text := str(value or "").strip())))


def _read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"expected JSON object in {path}")
    return value
