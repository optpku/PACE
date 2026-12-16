"""The Director's durable scheduling and continuation state."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, fields, replace
from typing import Any

DIRECTOR_LED_STATE_SCHEMA_VERSION = "director_led_state/v2"


DIRECTOR_LED_ROUND_SCHEMA_VERSION = "director_led_round/v1"


DIRECTOR_LED_ASSIGNMENT_SCHEMA_VERSION = "director_assignment/v1"


_OPTIONAL_FIELDS = {"accepted_candidate_refs", "last_batch_result_ref", "last_batch_result_sha256"}
_REFERENCE_LISTS = ("completed_result_refs", "accepted_candidate_refs")
_COUNTERS = ("round_index", "max_proof_states", "proof_states_used")


def field_errors(value, fields, optional=()):
    missing = fields - value.keys()
    extra = value.keys() - fields - set(optional)
    errors = []
    if missing:
        errors.append(f"missing fields: {sorted(missing)}")
    if extra:
        errors.append(f"unexpected fields: {sorted(extra)}")
    return "; ".join(errors)


DIRECTOR_LED_PHASES = frozenset(
    {
        "DIRECTOR",
        "PENDING_SPECIALIST",
        "PENDING_BATCH",
        "VERIFY",
        "FINALIZE",
        "STOPPED",
        "FAILED",
    }
)


class DirectorLedEngineError(RuntimeError):
    """Raised when the Host cannot continue a Director-led round."""

    def __init__(self, message: str, *, phase: str = "", round_index: int = 0) -> None:
        super().__init__(message)
        self.phase = str(phase or "")
        self.round_index = int(round_index or 0)


class DirectorBudgetExhausted(DirectorLedEngineError):
    """A scheduling refusal that the Director may resolve with another action."""


@dataclass(frozen=True, slots=True)
class DirectorLedState:
    """Minimal machine-owned continuation state.

    The state contains paths and scheduling fields only.  It intentionally
    does not contain a proof verdict or a semantic interpretation of any
    specialist output.
    """

    target_contract_id: str = ""
    round_index: int = 0
    max_proof_states: int = 18
    proof_states_used: int = 0
    phase: str = "DIRECTOR"
    pending_dispatch_ref: str = ""
    pending_prompt_ref: str = ""
    pending_assignment_ref: str = ""
    # Set only after the Host has committed the verifier request for the
    # current Prover handoff.  This is the recovery authorization marker for
    # an on-disk verification envelope.
    pending_verifier_request_ref: str = ""
    last_assignment_ref: str = ""
    completed_result_refs: tuple[str, ...] = ()
    accepted_candidate_refs: tuple[str, ...] = ()
    last_directive_ref: str = ""
    last_composer_manifest_ref: str = ""
    last_specialist_result_ref: str = ""
    last_verification_ref: str = ""
    diagnostics_ref: str = ""
    stop_reason: str = ""
    terminal_result: str = ""
    candidate_ref: str = ""
    last_batch_result_ref: str = ""
    last_batch_result_sha256: str = ""

    def __post_init__(self) -> None:
        # Construction and JSON recovery share the same type and phase invariants.
        for name in _COUNTERS:
            if type(getattr(self, name)) is not int:
                raise ValueError(f"Director-led {name} must be an integer")
        for field in fields(self):
            field_name = field.name
            if field_name in _COUNTERS or field_name in _REFERENCE_LISTS:
                continue
            value = getattr(self, field_name)
            if not isinstance(value, str):
                raise ValueError(f"Director-led {field_name} must be a string")
            if value and not value.strip():
                raise ValueError(f"Director-led {field_name} must not be whitespace-only")
        for field_name in _REFERENCE_LISTS:
            values = getattr(self, field_name)
            if not isinstance(values, tuple) or any(
                not isinstance(item, str) or not item.strip() for item in values
            ):
                raise ValueError(f"Director-led {field_name} must be a tuple of non-empty strings")
            if len(set(values)) != len(values):
                raise ValueError(f"{field_name} must be unique")
        if not set(self.accepted_candidate_refs).issubset(self.completed_result_refs):
            raise ValueError("accepted candidates must be committed result references")
        if bool(self.last_batch_result_ref) != bool(self.last_batch_result_sha256):
            raise ValueError("batch result requires both path and digest")
        if self.phase not in DIRECTOR_LED_PHASES:
            raise ValueError(f"invalid Director-led phase: {self.phase}")
        if self.round_index < 0:
            raise ValueError("Director-led round_index must be non-negative")
        if self.max_proof_states < 1:
            raise ValueError("Director-led max_proof_states must be positive")
        if not 0 <= self.proof_states_used <= self.max_proof_states:
            raise ValueError("Director-led proof_states_used must be within the proof budget")
        empty_final = (
            self.phase == "FINALIZE"
            and self.terminal_result == "FAILED"
            and self.stop_reason
            in {
                "USER_REQUESTED_FINALIZATION",
                "TOTAL_CALL_BUDGET_EXHAUSTED",
                "ACTIVE_TIME_BUDGET_EXHAUSTED",
            }
        )
        if self.round_index == 0:
            if self.phase != "DIRECTOR" and not empty_final:
                raise ValueError(
                    "round zero requires a pristine Director checkpoint or an explicit pre-dispatch finalization"
                )
            if any(getattr(self, field.name) for field in fields(self) if field.name.endswith("_ref")) or (
                self.completed_result_refs or (not empty_final and (self.stop_reason or self.terminal_result))
            ):
                raise ValueError("Director-led round_index 0 must contain only the initial state")
        if self.terminal_result not in {"", "PASS", "FAILED"}:
            raise ValueError("Director-led terminal_result must be PASS or FAILED")
        terminal_phases = {"FINALIZE", "STOPPED", "FAILED"}
        if self.phase not in terminal_phases and self.terminal_result:
            raise ValueError("Director-led active state cannot carry a terminal_result")
        if self.phase == "FINALIZE" and not self.terminal_result:
            raise ValueError("Director-led FINALIZE state requires a terminal_result")
        if self.phase in {"STOPPED", "FAILED"} and self.terminal_result != "FAILED":
            raise ValueError(f"Director-led {self.phase} state must have terminal_result FAILED")

        if self.phase == "PENDING_BATCH" and not self.pending_assignment_ref:
            raise ValueError("PENDING_BATCH requires a committed batch manifest")
        if self.phase == "PENDING_SPECIALIST":
            if not self.pending_dispatch_ref or not self.pending_assignment_ref:
                raise ValueError("PENDING_SPECIALIST state requires dispatch and assignment refs")
            if not self.last_directive_ref:
                raise ValueError("PENDING_SPECIALIST state requires last_directive_ref")
            if bool(self.pending_prompt_ref) != bool(self.last_composer_manifest_ref):
                raise ValueError("PENDING_SPECIALIST Composer refs must be committed together")
            if self.pending_verifier_request_ref:
                raise ValueError("PENDING_SPECIALIST state cannot carry a verifier request ref")
        if self.phase == "DIRECTOR" and (
            self.pending_dispatch_ref or self.pending_prompt_ref or self.pending_assignment_ref
        ):
            raise ValueError("DIRECTOR state cannot carry pending dispatch references")
        if self.phase == "VERIFY":
            required = ("last_directive_ref", "last_assignment_ref", "last_specialist_result_ref", "candidate_ref")
            missing_verify_refs = [name for name in required if not getattr(self, name)]
            if missing_verify_refs:
                raise ValueError("VERIFY state requires committed refs: " + ", ".join(missing_verify_refs))
        if self.pending_verifier_request_ref and self.phase not in {"VERIFY", "FAILED"}:
            raise ValueError("pending verifier request ref is only valid in VERIFY or FAILED phase")
        if self.pending_verifier_request_ref and self.last_verification_ref:
            raise ValueError(
                "Director-led state cannot retain a pending verifier request "
                "after verification is committed"
            )
        if self.last_verification_ref and not self.last_specialist_result_ref:
            raise ValueError("last verification ref requires a committed specialist result")

    def end_search(self, reason: str, **changes: Any) -> DirectorLedState:
        """Close scheduling while retaining the latest independently accepted candidate."""
        passed = bool(self.accepted_candidate_refs)
        return replace(
            self,
            phase="STOPPED" if reason == "DIRECTOR_STOP" and not passed else "FINALIZE",
            terminal_result="PASS" if passed else "FAILED",
            stop_reason=reason,
            **changes,
        )

    def to_json(self) -> dict[str, Any]:
        data = {"schema_version": DIRECTOR_LED_STATE_SCHEMA_VERSION}
        for field in fields(self):
            name = field.name
            value = getattr(self, name)
            if value or name not in _OPTIONAL_FIELDS:
                data[name] = list(value) if name in _REFERENCE_LISTS else value
        return data

    @classmethod
    def from_json(cls, value: Mapping[str, Any]) -> "DirectorLedState":
        if not isinstance(value, Mapping):
            raise DirectorLedEngineError("Director-led state must be a JSON object")
        required = {"schema_version", *(field.name for field in fields(cls))} - _OPTIONAL_FIELDS
        if errors := field_errors(value, required, _OPTIONAL_FIELDS):
            raise DirectorLedEngineError(f"Director-led state fields are closed ({errors})")
        data = dict(value)
        if data.pop("schema_version") != DIRECTOR_LED_STATE_SCHEMA_VERSION:
            raise DirectorLedEngineError("unsupported Director-led state schema")
        for name in _REFERENCE_LISTS:
            refs = data.get(name, [])
            if not isinstance(refs, list):
                raise DirectorLedEngineError(f"state field {name} must be a list")
            data[name] = tuple(refs)
        try:
            return cls(**data)
        except (TypeError, ValueError) as exc:
            raise DirectorLedEngineError(str(exc)) from exc


@dataclass(frozen=True, slots=True)
class DirectorLedRunResult:
    """Return value for one engine invocation."""

    state: DirectorLedState
    state_ref: str
