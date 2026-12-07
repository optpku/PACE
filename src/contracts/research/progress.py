"""Optional author receipt for a local result or a blocked method."""

from pace.runtime.schema import STRING, closed_object

PROGRESS_OUTCOMES = ("LOCAL_RESULT", "METHOD_OBSTRUCTION")
PROGRESS_SCHEMA = closed_object({
    "outcome": {**STRING, "enum": list(PROGRESS_OUTCOMES)},
    "summary": {**STRING, "minLength": 1},
})


def author_progress(value: object) -> dict[str, str] | None:
    if not isinstance(value, dict) or value.keys() != PROGRESS_SCHEMA["properties"].keys():
        return None
    outcome, summary = value["outcome"], value["summary"]
    if outcome in PROGRESS_OUTCOMES and isinstance(summary, str) and summary.strip():
        return {"outcome": outcome, "summary": summary.strip()}
    return None
