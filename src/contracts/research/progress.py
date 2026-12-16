"""Optional author receipt for a local result or a blocked method."""

from pace.runtime.schema import STRING, closed_object

PROGRESS_OUTCOMES = ("LOCAL_RESULT", "METHOD_OBSTRUCTION")
PROGRESS_SCHEMA = closed_object({
    "outcome": {**STRING, "enum": list(PROGRESS_OUTCOMES)},
    "summary": {**STRING, "minLength": 1},
})
PROGRESS_WITH_REOPEN = closed_object({
    **PROGRESS_SCHEMA["properties"], "reopen_condition": {**STRING, "minLength": 1},
}, required=PROGRESS_SCHEMA["required"])


def author_progress(value: object) -> dict[str, str] | None:
    if (not isinstance(value, dict) or not {"outcome", "summary"} <= value.keys()
            or value.keys() - PROGRESS_WITH_REOPEN["properties"].keys()):
        return None
    outcome, summary = value["outcome"], value["summary"]
    if outcome in PROGRESS_OUTCOMES and isinstance(summary, str) and summary.strip():
        progress = {"outcome": outcome, "summary": summary.strip()}
        if "reopen_condition" in value:
            condition = value["reopen_condition"]
            if outcome != "METHOD_OBSTRUCTION" or not isinstance(condition, str) or not condition.strip():
                return None
            progress["reopen_condition"] = condition.strip()
        return progress
    return None
