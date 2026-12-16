from __future__ import annotations

from typing import Any

from pace.contracts.problem.loader import normalize_newlines
from pace.runtime.json_values import dict_rows as _rows

SCHEMA_VERSION = "target_contract/v5"


def validate_target_contract(value: Any) -> list[str]:
    """Check only the identity and literal seed needed to run a proof loop.

    Clause structure, line locations, and clause identifiers are model-owned
    context.  They are deliberately not a Host schema gate: the canonical
    problem and target text remain available to every mathematical stage.
    """

    contract = value if isinstance(value, dict) else {}
    errors: list[str] = []
    clauses = _rows(contract.get("required_clauses"))
    if not clauses and not str(contract.get("literal_target") or "").strip():
        errors.append("literal_target")

    if not str(contract.get("problem_statement_id") or "").strip():
        errors.append("problem_statement_id")
    elif str(contract.get("contract_id") or "") != target_contract_id(contract):
        errors.append("contract_id")
    return errors


def target_contract_text(value: Any) -> str:
    contract = value if isinstance(value, dict) else {}
    spans = (
        normalize_newlines(span)
        for row in _rows(contract.get("required_clauses"))
        if (span := str(row.get("literal_span") or "").strip())
    )
    text = "\n\n".join(dict.fromkeys(spans))
    return text or normalize_newlines(
        str(
            contract.get("literal_target")
            or contract.get("target_statement")
            or contract.get("statement")
            or ""
        ).strip()
    )


def target_contract_id(core: dict[str, Any]) -> str:
    """Return the run-local identity for one problem statement."""

    problem_id = str(core.get("problem_statement_id") or "").strip()
    if not problem_id:
        raise ValueError("target contract requires problem_statement_id")
    return f"TARGET-{problem_id}"
