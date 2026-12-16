"""Shared research methods and findings. Only official reviews grant reuse."""

from pathlib import Path

from pace.artifacts.events import append_event, read_events
from pace.artifacts.workspace import _write_text_atomic, path_has_symlink_component, work_ref
from pace.contracts.host import candidate_review, validate_graph_update
from pace.contracts.research.memory import application_review_identity, binding, digest, read_json
from pace.runtime.prompts import research_graph_mode

INDEX = "memory/research_index.json"
AUTHORITY = "SEARCH_CONTEXT_ONLY"
SHARE = "share_research"
DIRECTOR = "GLOBAL_RESEARCH_DIRECTOR"
RCI_AUTHORS = {"RCI_CONJECTURE_EXPLORER", "RCI_MECHANISM_EXPLORER"}
AUTHORS = {"RESEARCH", "COUNTEREXAMPLE_EXPLORER", *RCI_AUTHORS}
EVENT = "RESEARCH_SHARED"


def graph_access(view):
    """One permission decision for tool advertising, execution and replay."""
    if (view.blind or (view.declared_only and not view.graph_phase)
            or view.role not in AUTHORS | {DIRECTOR, "WHOLE_PROVER", "PLANNER"}
            or not (view.root / work_ref(view.root, "input/target_contract.json")).is_file()):
        return None
    mode = research_graph_mode(view.root)
    if not mode or (view.role == "PLANNER" and mode != "planner"):
        return None
    if view.role in AUTHORS or (mode == "methods" and view.role == DIRECTOR):
        return "methods" if mode == "methods" else "findings"
    return "read"


def check_publication(view, args):
    access = graph_access(view)
    if access not in {"methods", "findings"}:
        raise ValueError("sharing is not available in this role")
    if access == "findings" and isinstance(args, dict) and {"statement", "premises"} & args.keys():
        raise ValueError("Only Planner can change the route. Share a finding on an existing obligation.")


def _posts(root, events=None):
    rows = [e for e in (read_events(root) if events is None else events) if e["event_kind"] == EVENT]
    for row in rows:
        if row.get("post_digest") != digest(row["post"]):
            raise ValueError("shared research post changed after publication")
    return rows


def _question(root, claim):
    ref = work_ref(root, f"questions/{claim['id']}.md")
    path = root / ref
    if path_has_symlink_component(root, path) or not path.is_file():
        raise ValueError("published question is missing or unsafe")
    data = path.read_bytes()
    if digest(data) != claim["sha256"]:
        raise ValueError("shared question differs from the published statement")
    return {"id": claim["id"], "statement": data.decode().removeprefix("# Research question\n\n").rstrip()}


def _nodes(posts):
    return {node["id"]: node for event in posts for node in event["post"]["claims"]}


def load_index(root):
    root = Path(root)
    if (root / INDEX).is_file():
        return read_json(root, INDEX)
    return {"obligations": {}, "applications": {}, "attempts": []}


def _claim_ref(root, claim):
    """An immutable research question can be assigned, never used as a proof."""
    ref = work_ref(root, f"questions/{claim['id']}.md")
    text = "# Research question\n\n" + claim["statement"] + "\n"
    path = root / ref
    if path_has_symlink_component(root, path):
        raise ValueError("unsafe question path")
    if not path.exists():
        _write_text_atomic(path, text)
    if path.read_bytes() != text.encode():
        raise ValueError("shared question differs from the published statement")
    return ref


def include_claims(root, index, ids):
    """Bind just the requested candidate questions, including on commit replay."""
    nodes = new_claims(root, ids, index["obligations"])
    for ident in sorted(nodes):
        source = binding(root, work_ref(root, f"questions/{ident}.md"))
        if source["sha256"] != nodes[ident]["sha256"]:
            raise ValueError("shared question differs from the published statement")
        index["obligations"][ident] = {
            "id": ident, "kind": "ROUTE_SUFFICIENT", "status": "OPEN", "version": source["sha256"],
            "statement_ref": source["ref"], "scope_ref": source["ref"], "bindings": [source],
        }


def new_claims(root, ids, known):
    """Resolve fresh graph IDs without mutating the Director's frozen reading list."""
    missing = [i for i in ids if isinstance(i, str) and i.startswith("g-") and i not in known]
    if not missing or research_graph_mode(root) != "methods":
        return {}
    nodes = _nodes(_posts(root))
    return {i: nodes[i] for i in missing if i in nodes}


def publish(view, args, operation):
    check_publication(view, args)
    root = view.root
    posts = _posts(root)
    by_id = {e["post"]["id"]: e["post"] for e in posts}
    claims = {"target", *load_index(root)["obligations"], *_nodes(posts)}
    about, text, evidence, reply, challenge = validate_graph_update(args, claims, by_id)
    actor = {"role": view.role, "round": view.review_round}
    # The Responses call ID persists when a transcript is continued under another
    # semantic call. Use it for replay and retain the originating call for audit.
    ticket = digest([actor, operation, args])
    new = []

    def make_claim(statement):
        s = statement.strip()
        key = "g-" + digest([ticket, s])[:16]
        new.append({"id": key, "statement": s})
        return key

    method = "premises" in args
    needs = [make_claim(item["statement"]) if isinstance(item, dict) else item
             for item in args.get("premises", ())]
    if "statement" in args:
        make_claim(args["statement"])
    post = {
        "id": ("m-" if method else "f-") + ticket[:16], "kind": "method" if method else "finding",
        "about": about, "text": text, "evidence": evidence, "premises": needs,
        "claims": [{"id": c["id"], "sha256": binding(root, _claim_ref(root, c))["sha256"]} for c in new],
        "challenge": challenge, "reply_to": reply, **actor,
    }
    event = append_event(root, EVENT, idempotency_key="share:" + ticket, post=post,
                         post_digest=digest(post), origin_call=view.graph_call)
    if event["post"] != post:
        raise ValueError("conflicting shared contribution")
    return {"authority": AUTHORITY, "id": post["id"], "about": about, "premises": needs,
            "new_claims": new, "cursor": event["sequence"]}


def evidence_held(item, held):
    return item.get("argument_ref") in held or any(p in held for p in item.get("premise_refs", ()))


def review_status(index, held):
    """Read the current review projection. Statements and tool feedback never close a goal."""
    seen = {}
    for item in index.get("applications", {}).values():
        k = item["obligation_id"]
        current = index["obligations"].get(k)
        if (not current or item.get("status") != "APPLICABLE" or not item.get("review_ref")
                or item.get("obligation_version") != current["version"]):
            continue
        uses = seen.setdefault(k, [])
        if not evidence_held(item, held):
            uses.append(item["review_ref"])
    return seen


def premise_consumers(obligations):
    consumers = {}
    for ident, row in obligations.items():
        for group in row.get("premise_groups", ()):
            for premise in group:
                consumers.setdefault(premise, set()).add(ident)
    return consumers


def _neighborhood(posts, focus):
    # Follow one inference in either direction. Sibling methods are alternatives
    # at their conclusion, but an objection to one method stays on that method.
    methods, subjects = set(), {focus}
    for event in posts:
        m = event["post"]
        if m["kind"] == "method" and focus in [m["id"], m["about"], *m["premises"]]:
            methods.add(m["id"])
            subjects.update([m["id"], m["about"], *m["premises"]])
    return methods, subjects


def inspect(root, focus="target", after=0, offset=0, query="", index=None, limit=8):
    """Return published mathematics only. No workspace listing or uncommitted manuscript reads."""
    from pace.contracts.research.fact_status import restrictions

    if any(type(n) is not int or n < 0 for n in (after, offset)) or not isinstance(query, str):
        raise ValueError("invalid research query or cursor")
    events = read_events(root)
    posts = _posts(root, events)
    index = load_index(root) if index is None else index
    nodes = _nodes(posts)
    known = index.get("obligations", {})
    if not isinstance(focus, str) or (focus not in {"target", "*"} and focus not in nodes
            and focus not in known and not any(e["post"]["id"] == focus for e in posts)):
        raise ValueError("unknown graph focus")
    methods, related = _neighborhood(posts, focus)
    held = restrictions(root)
    reviews = review_status(index, held)
    dag = premise_consumers(known)
    # A Planner parent describes intent. Only explicit premise groups give a use.
    related.update(key for key, node in known.items() if focus in node.get("parent_ids", ()))
    related.update(known.get(focus, {}).get("parent_ids", ()))
    related.update(dag.get(focus, ()))
    for group in known.get(focus, {}).get("premise_groups", ()):
        related.update(group)
    consumers = {k: [{"conclusion": c} for c in sorted(uses)] for k, uses in dag.items()}
    for event in posts:
        method = event["post"]
        for premise in method["premises"]:
            consumers.setdefault(premise, []).append({"method": method["id"], "conclusion": method["about"]})
    challenged = {e["post"]["about"] for e in posts if e["post"]["challenge"]}
    matches = []
    statements = {}

    def question(claim):
        if claim["id"] not in statements:
            statements[claim["id"]] = _question(root, claim)
        return statements[claim["id"]]

    for e in reversed(posts):
        row = e["post"]
        if e["sequence"] <= after:
            break
        ids = [row["id"], row["about"], *row["premises"], *(n["id"] for n in row["claims"])]
        if focus != "*":
            if row["kind"] == "method" and row["id"] not in methods:
                continue
            if row["kind"] == "finding" and row["about"] not in related and focus not in ids and row["reply_to"] != focus:
                continue
        row = {**row, "claims": [question(c) for c in row["claims"]]}
        if query and query.casefold() not in str(row).casefold():
            continue
        matches.append({**row, "cursor": e["sequence"],
                        "challenged": [k for k in ids if k in challenged],
                        "checked_inputs": [k for k in row["premises"] if reviews.get(k)],
                        "held_inputs": [k for k in row["premises"] if k in reviews and not reviews[k]]})
        if len(matches) > offset + limit:
            break
    page = matches[offset:offset+limit]
    ids = {focus, *(k for row in page for k in [row["about"], *row["premises"], *(n["id"] for n in row["claims"])])}
    if focus in methods:
        ids.update(related)
    claims = {}
    recent, cursor = _attempts(index, events, held, focus, related, after, query)
    attempts = recent[offset:offset+limit]
    ids.update(k for a in attempts for k in a["claims"])
    literal = ""
    if "target" in ids:
        literal = read_json(root, work_ref(root, "input/target_contract.json")).get("literal_target", "")
    for k in sorted(ids):
        if k not in nodes and k not in known and k != "target":
            continue
        node = known.get(k, {})
        claims[k] = {
            "statement": (question(nodes[k])["statement"] if k in nodes else
                          str(literal)[:1200] if k == "target" and literal else
                          node.get("statement_ref", "original target") + node.get("statement_locator", "")),
            "status": "NEEDS_RECHECK" if k in reviews and not reviews[k] else node.get("status", "CANDIDATE"),
            "used_by": consumers.get(k, []),
            **({"requires": node["premise_groups"][0]} if node.get("premise_groups") and "parent_ids" not in node else {}),
            **({"parent_ids": node["parent_ids"], "one_of_all_required": node["premise_groups"]}
               if "parent_ids" in node else {}),
            "challenged": k in challenged,
            **({"application_review": reviews[k][-1], "application_reviews": reviews[k]} if reviews.get(k) else {}),
        }
    latest = max(cursor, posts[-1]["sequence"] if posts else 0)
    return {"authority": AUTHORITY, "cursor": latest,
            "focus": focus, "claims": claims, "matches": page, "recent_attempts": attempts,
            "next_offset": offset+limit if max(len(matches), len(recent)) > offset+limit else None}


def record_attempt(root, index, record, commit_ref):
    """Project one committed Reporter receipt. A review updates the same attempt."""
    payload = record["payload"]
    delta = payload["delta"]
    # Project the already bound submission. No extra post or reading of drafts.
    handoff = {}
    if "decision_ref" in record or "branch_id" not in delta:
        receipt = read_json(root, payload["reporter_ref"])
        folder = Path(record["result_ref"]).parent
        task = read_json(root, str(folder / "assignment/task.json"))
        handoff["task"] = task["prompt_brief"].strip()[:350]
        handoff["summary"] = receipt["payload"]["summary"].strip()[:700]
        handoff["reported_by"] = receipt.get("producer", "reporter")
        if receipt["payload"].get("finding_refs"):
            handoff["manuscripts"] = [{"original_ref": r} for r in receipt["payload"]["finding_refs"]]
        if task["agent_id"] == "prover" and "branch_id" not in delta:
            review = candidate_review(root, record["result_ref"])
            handoff["whole_review_ref"] = review["verification_ref"]
    index["attempts"].append(
        {
            **delta,
            **handoff,
            "commit_ref": commit_ref,
            "result_ref": record["result_ref"],
            **({"decision_ref": record["decision_ref"]} if "decision_ref" in record else {}),
            **{k: payload[k] for k in ("research_problem_ref", "related_versions") if payload.get(k)},
        }
    )
    applications = index["applications"]
    eligible = payload.get("review_obligation_ids")
    for app in delta["applications"]:
        if eligible is not None and app["obligation_id"] not in eligible:
            # Keep the original proposal in the attempt. Only requested
            # scopes enter the independent review queue and can close a node.
            continue
        entry = {
            **app,
            "result_ref": record["result_ref"],
            "target": record["target"],
        }
        key = application_review_identity(entry)
        applications.setdefault(key, {**entry, "application_key": key})


def project_reviews(root, index, whole_routes, target_complete):
    """Refresh the existing attempts from independent checks, never from progress text."""
    from pace.contracts.host import validate_verification
    from pace.contracts.research.memory import (
        application_is_approved,
        application_review_incomplete,
        check_finding_record,
    )

    # A manuscript review describes the original only. It never closes an assigned claim.
    for attempt in index["attempts"]:
        for manuscript in attempt.get("manuscripts", ()):
            source = manuscript["original_ref"]
            ref = str(Path(source).with_suffix(".verification.json"))
            manuscript.clear()
            manuscript.update(original_ref=source, status="PENDING")
            if (root / ref).is_file():
                try:
                    record = read_json(root, ref)
                    check_finding_record(root, source, read_json(root, index["target"]["ref"])["contract_id"], record)
                    verdict = record["verdict"]
                    manuscript.update(status=verdict["stage_status"], review_ref=ref,
                                      summary=verdict.get("summary", "")[:450],
                                      reuse_authorized=verdict["stage_status"] == "PASS" and verdict.get("reuse_authorized") is True)
                except (ValueError, OSError, KeyError, TypeError):
                    manuscript.update(status="INVALIDATED")
    for key, app in index["applications"].items():
        # Stale references must never survive replacement or invalidation.
        for field in ("whole_verification_ref", "review_ref", "review_text_ref"):
            app.pop(field, None)
        whole_ref = whole_routes.get(key)
        try:
            obligation = index["obligations"][app["obligation_id"]]
            record, ref = validate_verification(root, app, obligation, whole=bool(whole_ref))
        except (ValueError, OSError, KeyError, TypeError):
            app["status"] = "INVALIDATED"
            continue
        if whole_ref:
            app.update(status="REVIEWED_AS_WHOLE", whole_verification_ref=whole_ref)
            continue
        if record is None:
            app["status"] = "PROPOSED"
            continue
        if application_review_incomplete(app, record):
            app.update(status="PROPOSED", review_ref=ref)
            continue
        valid = application_is_approved(app, record)
        app.update(
            status="APPLICABLE" if valid else "NOT_ESTABLISHED",
            review_ref=ref,
            review_text_ref=(record.get("review_binding") or {}).get("ref", ""),
        )
    # A scoped application contributes evidence even when the literal target is open.
    closed = {
        app["obligation_id"] for app in index["applications"].values()
        if app["status"] == "APPLICABLE" and app["obligation_id"] != "target"
    }
    if target_complete:
        closed.add("target")
    for ident, obligation in index["obligations"].items():
        disposition = obligation.get("disposition", "OPEN")
        obligation["status"] = "CLOSED" if disposition == "OPEN" and ident in closed else disposition


def _attempts(index, events, held, focus, related, after, query):
    known = index.get("obligations", {})
    # A formal handoff is one attempt. Its independent reviews may arrive later.
    # Poll the same journal as posts and use only the current bound review projection.
    commits = {e["result_ref"]: e["sequence"] for e in events if e["event_kind"] == "RESEARCH_MEMORY_COMMITTED"}
    checks = {(e["application_key"], e["review_ref"]): e["sequence"] for e in events
              if e["event_kind"] == "APPLICATION_REVIEW_COMMITTED"}
    by_result = {}
    for key, app in index.get("applications", {}).items():
        claim = app["obligation_id"]
        status = app["status"]
        if app.get("obligation_version") != known.get(claim, {}).get("version"):
            status = "INVALIDATED"
        elif (status == "APPLICABLE" and not app.get("review_ref")) or (
                status == "REVIEWED_AS_WHOLE" and not app.get("whole_verification_ref")):
            status = "INVALIDATED"
        elif status in {"APPLICABLE", "REVIEWED_AS_WHOLE"} and evidence_held(app, held):
            status = "NEEDS_RECHECK"
        review = app.get("whole_verification_ref") or app.get("review_ref", "")
        result = app["result_ref"]
        commits[result] = max(commits.get(result, 0), checks.get((key, review), 0))
        by_result.setdefault(result, []).append({
            "claim": claim, "status": status, "argument_ref": app["argument_ref"],
            "premise_refs": app.get("premise_refs", []),
            **({"review_ref": review} if review and status != "INVALIDATED" else {}),
        })
    recent = []
    for item in reversed(index.get("attempts", [])):
        if focus != "*" and not related.intersection(item["obligation_ids"]):
            continue
        result = item["result_ref"]
        cursor = commits.get(result, 0)
        if after and cursor <= after:
            continue
        attempt = {
            "cursor": cursor, "claims": item["obligation_ids"], "outcome": item["attempt"]["outcome"],
            "summary": item.get("summary", ""),
            "original_ref": item.get("change_ref", ""), "result_ref": result, "reviews": by_result.get(result, []),
            **{k: item[k] for k in ("task", "whole_review_ref", "reported_by") if k in item},
            **{k: item["attempt"][k] for k in ("obstacle_ref", "reopen_condition_ref") if item["attempt"].get(k)},
        }
        if item.get("manuscripts"):
            attempt["manuscripts"] = [
                {**m, "status": "NEEDS_RECHECK", "reuse_authorized": False} if m["original_ref"] in held else m
                for m in item["manuscripts"]
            ]
        if not query or query.casefold() in str(attempt).casefold():
            recent.append(attempt)
    recent.sort(key=lambda a: a["cursor"], reverse=True)
    return recent, max(commits.values(), default=0)


def remember_read(view, args, result, *, replay=False):
    """Pin the original tool response even if another author posts before resume."""
    key = digest([view.role, {"query": "", "offset": 0, **args}, result])
    p = view.root / work_ref(view.root, f"state/private_graph_reads/{key}")
    if path_has_symlink_component(view.root, p):
        raise ValueError("unsafe graph receipt")
    if replay:
        if not p.is_file() or p.read_text() != key:
            raise ValueError("saved research graph response changed")
    elif not p.is_file():
        _write_text_atomic(p, key)
    return result


def verify_post(root, args, operation, record, role, value):
    actor = {"role": role, "round": record.get("round_index", 0)}
    key = "share:" + digest([actor, operation, args])
    entry = next((e for e in _posts(root) if e["idempotency_key"] == key), None)
    if not entry:
        raise ValueError("saved shared contribution is missing")
    m = entry["post"]
    expected = {"authority": AUTHORITY, "id": m["id"], "about": m["about"], "premises": m["premises"],
                "new_claims": [_question(root, c) for c in m["claims"]], "cursor": entry["sequence"]}
    if (expected != value or m["text"] != args["text"].strip()
            or m["evidence"] != args.get("evidence", "").strip()
            or m["about"] != args["about"].strip()
            or m["challenge"] != args.get("challenge", False)
            or m["reply_to"] != ((args.get("reply_to") or "").strip() or None)
            or m["role"] != role or m["round"] != actor["round"]):
        raise ValueError("saved shared contribution changed")
