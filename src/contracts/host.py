"""Read-only Host checks for the research workflow. No model, scheduling or state writes."""

from pathlib import Path

from pace.contracts.research.memory import (
    application_review_bindings,
    bound_application_review,
    check_binding,
    digest,
    read_json,
)


def validate_submission(root: Path, result_ref: str, saved: dict) -> None:
    """A saved progress receipt may only describe its own handoff."""
    if (
        saved["schema_version"] != "research_reporter/v1"
        or saved["result_ref"] != result_ref
    ):
        raise ValueError("Reporter receipt belongs to a different handoff")
    if saved["receipt_id"] != digest(
        {k: v for k, v in saved.items() if k != "receipt_id"}
    ):
        raise ValueError("Reporter receipt changed after acceptance")
    if saved.get("authority") != "SEARCH_CONTEXT_ONLY":
        raise ValueError("Reporter cannot grant proof authority")
    bindings = {(r["ref"], r["sha256"]): r for r in saved["bindings"]}
    required = {result_ref, saved["payload"]["delta"]["change_ref"]}
    if not required.issubset(row["ref"] for row in bindings.values()):
        raise ValueError("Reporter receipt lacks the assigned result or original")
    for row in bindings.values():
        check_binding(root, row)


def validate_verification(root, application, obligation, *, whole=False):
    """Check a commissioned use against the current claim and its frozen sources."""
    if (application["obligation_version"] != obligation["version"]
            or application["obligation_id"] != obligation["id"]):
        raise ValueError("application no longer matches the obligation")
    for source in application_review_bindings(application):
        check_binding(root, source)
    if whole:
        return None, ""
    return bound_application_review(root, application)


def candidate_review(root, result_ref):
    """Keep the whole-candidate verdict attached to its own submission."""
    ref = str(Path(result_ref).parent / "verification/verification.json")
    if not (root / ref).is_file():
        raise ValueError("Whole-candidate review must finish before its progress handoff")
    envelope = read_json(root, ref)
    if envelope["specialist_result_ref"] != result_ref:
        raise ValueError("Whole-candidate verdict belongs to another handoff")
    return envelope["verification"]


def _text(value, limit, field):
    if not isinstance(value, str) or not value.strip() or len(value) > limit or "\0" in value:
        raise ValueError(f"{field} must be nonempty text up to {limit} characters")
    return value.strip()


def validate_graph_update(args, claims, by_id):
    """Check references locally. Exploratory methods can form cycles across claims."""
    if not isinstance(args, dict) or set(args) - {
        "about", "text", "premises", "evidence", "reply_to", "statement", "challenge"
    }:
        raise ValueError("invalid research post fields")
    about = _text(args.get("about"), 128, "about")
    text = _text(args.get("text"), 1800, "text")
    evidence = args.get("evidence", "")
    if evidence != "":
        evidence = _text(evidence, 2400, "evidence")
    if about not in claims and by_id.get(about, {}).get("kind") != "method":
        raise ValueError("unknown subject; use a claim or method ID from search_memory")
    reply = args.get("reply_to")
    challenge = args.get("challenge", False)
    if type(challenge) is not bool:
        raise ValueError("challenge must be Boolean")
    if "reply_to" in args:
        reply = _text(reply, 128, "reply_to")
        prior = by_id.get(reply, {})
        if prior.get("about") != about or prior.get("kind") != "finding":
            raise ValueError("reply to a finding on the same subject")
    if "premises" in args:
        needs = args["premises"]
        if (about not in claims or reply or "statement" in args or challenge
                or not isinstance(needs, list) or len(needs) > 12):
            raise ValueError("a method requires one conclusion and up to 12 premise IDs or new statements")
        seen = set()
        for item in needs:
            if isinstance(item, dict) and set(item) == {"statement"}:
                key = ("new", _text(item["statement"], 1800, "statement"))
            elif isinstance(item, str) and item in claims:
                key = item
            else:
                raise ValueError('use an existing claim ID or {"statement":"exact new premise"}')
            if key == about or key in seen:
                raise ValueError("a method cannot repeat an input or take its own goal as input")
            seen.add(key)
    elif "statement" in args:
        if reply:
            raise ValueError("post a related claim separately from a reply")
        _text(args["statement"], 1800, "statement")
    return about, text, evidence, reply, challenge
