"""Host-owned research methods and findings. Only official reviews grant reuse."""

from pace.artifacts.events import append_event, read_events
from pace.artifacts.workspace import _write_text_atomic, path_has_symlink_component, work_ref
from pace.contracts.research.memory import binding, digest, read_json
from pace.runtime.prompts import shared_research

INDEX = "memory/research_index.json"
AUTHORITY = "SEARCH_CONTEXT_ONLY"
SHARE = "share_research"
DIRECTOR = "GLOBAL_RESEARCH_DIRECTOR"
RCI_AUTHORS = {"RCI_CONJECTURE_EXPLORER", "RCI_MECHANISM_EXPLORER"}
WRITERS = {DIRECTOR, "RESEARCH", "COUNTEREXAMPLE_EXPLORER", *RCI_AUTHORS}
EVENT = "RESEARCH_SHARED"


def graph_enabled(view):
    return (view.role in WRITERS | {"WHOLE_PROVER"} and not view.blind
            and (not view.declared_only or view.graph_phase)
            and shared_research(view.root)
            and (view.root / work_ref(view.root, "input/target_contract.json")).is_file())


def _posts(root, events=None):
    rows = [e for e in (read_events(root) if events is None else events) if e["event_kind"] == EVENT]
    for row in rows:
        if "post_digest" in row and row["post_digest"] != digest(row["post"]):
            raise ValueError("shared research post changed after publication")
    return rows


def _question(root, claim):
    if "statement" in claim:
        return claim
    ref = work_ref(root, f"questions/{claim['id']}.md")
    path = root / ref
    if path_has_symlink_component(root, path) or not path.is_file():
        raise ValueError("published question is missing or unsafe")
    data = path.read_bytes()
    if digest(data) != claim["sha256"]:
        raise ValueError("shared question differs from the published statement")
    return {"id": claim["id"], "statement": data.decode().removeprefix("# Research question\n\n").rstrip()}


def _nodes(posts):
    # Only pre-method snapshots need to reconstruct a unique parent.
    goals = {}
    nodes = {}
    for event in posts:
        post = event["post"]
        if post["kind"] == "method":
            goals[post["id"]] = post["about"]
        for node in post["claims"]:
            if "branch_id" in node:
                node = {**node, "parent_id": goals.get(post["about"], post["about"])}
            nodes[node["id"]] = node
    return nodes


def _index(root):
    return read_json(root, INDEX) if (root / INDEX).is_file() else {}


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
    missing = {i for i in ids if i.startswith("g-") and i not in index["obligations"]}
    if not missing or not shared_research(root):
        return
    nodes = _nodes(_posts(root))
    # Old checkpoints included the creating chain in their work orders.
    pending = list(missing & nodes.keys())
    required = set()
    while pending:
        ident = pending.pop()
        if ident in required or ident in index["obligations"]:
            continue
        if ident not in nodes:
            raise ValueError(f"missing parent of a shared question: {ident}")
        required.add(ident)
        if "parent_id" in nodes[ident]:
            pending.append(nodes[ident]["parent_id"])
    for ident in sorted(required):
        n = nodes[ident]
        if "sha256" in n:
            source = binding(root, work_ref(root, f"questions/{ident}.md"))
            if source["sha256"] != n["sha256"]:
                raise ValueError("shared question differs from the published statement")
            identity = {"version": source["sha256"]}
        else:
            source = binding(root, _claim_ref(root, n))
            identity = {"version": digest([index["target"], source]), "branch_id": n["branch_id"],
                        "parent_ids": [n["parent_id"]], "premise_groups": []}
        index["obligations"][ident] = {
            "id": ident, "kind": "ROUTE_SUFFICIENT", "status": "OPEN", **identity,
            "statement_ref": source["ref"], "scope_ref": source["ref"], "bindings": [source],
        }


def new_claims(root, ids, known):
    """Resolve fresh graph IDs without mutating the Director's frozen reading list."""
    missing = [i for i in ids if isinstance(i, str) and i.startswith("g-") and i not in known]
    if not missing or not shared_research(root):
        return {}
    nodes = _nodes(_posts(root))
    return {i: nodes[i] for i in missing if i in nodes}


def _text(value, limit, field):
    if not isinstance(value, str) or not value.strip() or len(value) > limit or "\0" in value:
        raise ValueError(f"{field} must be nonempty text up to {limit} characters")
    return value.strip()


def publish(view, args, operation):
    if not graph_enabled(view) or view.role not in WRITERS:
        raise ValueError("sharing is not available in this role")
    if not isinstance(args, dict) or set(args) - {
        "about", "text", "premises", "evidence", "reply_to", "statement", "challenge"
    }:
        raise ValueError("invalid research post fields")
    root = view.root
    about = _text(args.get("about"), 128, "about")
    text = _text(args.get("text"), 1800, "text")
    evidence = args.get("evidence", "")
    if evidence != "":
        evidence = _text(evidence, 2400, "evidence")
    posts = _posts(root)
    by_id = {e["post"]["id"]: e["post"] for e in posts}
    claims = {"target": {"branch_id": "b-target"}, **_index(root).get("obligations", {}), **_nodes(posts)}
    if about not in claims and by_id.get(about, {}).get("kind") != "method":
        raise ValueError("unknown subject; use a claim or method ID from search_memory")
    goal = about if about in claims else by_id[about]["about"]
    methods_only = shared_research(root, methods_only=True)
    reply = args.get("reply_to")
    challenge = args.get("challenge", False)
    if type(challenge) is not bool:
        raise ValueError("challenge must be Boolean")
    if "reply_to" in args:
        reply = _text(reply, 128, "reply_to")
        prior = by_id.get(reply, {})
        if prior.get("about") != about or prior.get("kind") != "finding":
            raise ValueError("reply to a finding on the same subject")
    actor = {"role": view.role, "round": view.review_round}
    # The Responses call ID persists when a transcript is continued under another
    # semantic call. Use it for replay and retain the originating call for audit.
    ticket = digest([actor, operation, args])
    new = []

    def make_claim(statement):
        s = _text(statement, 1800, "statement")
        key = "g-" + digest([ticket, s])[:16]
        new.append({"id": key, "statement": s,
                    **({} if methods_only else {"branch_id": claims[goal]["branch_id"]})})
        return key

    needs = []
    method = "premises" in args
    if method:
        if (about not in claims or reply or "statement" in args or challenge
                or not isinstance(args["premises"], list) or len(args["premises"]) > 12):
            raise ValueError("a method requires one conclusion and up to 12 premise IDs or new statements")
        for item in args["premises"]:
            if isinstance(item, dict) and set(item) == {"statement"}:
                k = make_claim(item["statement"])
            elif isinstance(item, str) and item in claims:
                k = item
            else:
                raise ValueError('use an existing claim ID or {"statement":"exact new premise"}')
            if k == about or k in needs:
                raise ValueError("a method cannot repeat an input or take its own goal as input")
            needs.append(k)
    elif "statement" in args:
        if reply:
            raise ValueError("post a related claim separately from a reply")
        make_claim(args["statement"])
    post = {
        "id": ("m-" if method else "f-") + ticket[:16], "kind": "method" if method else "finding",
        "about": about, "text": text, "evidence": evidence, "premises": needs,
        "claims": new, "challenge": challenge, "reply_to": reply, **actor,
    }
    if methods_only:
        # Publish the question once, after the entire contribution has passed validation.
        post["claims"] = [{"id": c["id"], "sha256": binding(root, _claim_ref(root, c))["sha256"]} for c in new]
    event = append_event(root, EVENT, idempotency_key="share:" + ticket, post=post,
                         post_digest=digest(post), origin_call=view.graph_call)
    if event["post"] != post:
        raise ValueError("conflicting shared contribution")
    return {"authority": AUTHORITY, "id": post["id"], "about": about, "premises": needs,
            "new_claims": new, "cursor": event["sequence"]}


def _held(item, held):
    return item.get("argument_ref") in held or any(p in held for p in item.get("premise_refs", ()))


def _status(index, held):
    """Read the current review projection. Statements and tool feedback never close a goal."""
    seen = {}
    for item in index.get("applications", {}).values():
        k = item["obligation_id"]
        current = index["obligations"].get(k)
        if (not current or item.get("status") != "APPLICABLE" or not item.get("review_ref")
                or item.get("obligation_version") != current["version"]):
            continue
        uses = seen.setdefault(k, [])
        if not _held(item, held):
            uses.append(item["review_ref"])
    return seen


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
    index = _index(root) if index is None else index
    nodes = _nodes(posts)
    known = index.get("obligations", {})
    if not isinstance(focus, str) or (focus not in {"target", "*"} and focus not in nodes
            and focus not in known and not any(e["post"]["id"] == focus for e in posts)):
        raise ValueError("unknown graph focus")
    methods, related = _neighborhood(posts, focus)
    held = restrictions(root)
    reviews = _status(index, held)
    consumers = {}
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
            **({"parent_ids": [nodes[k]["parent_id"]]} if k in nodes and "parent_id" in nodes[k] else {}),
            "challenged": k in challenged,
            **({"application_review": reviews[k][-1], "application_reviews": reviews[k]} if reviews.get(k) else {}),
        }
    latest = max(cursor, posts[-1]["sequence"] if posts else 0)
    return {"authority": AUTHORITY, "cursor": latest,
            "focus": focus, "claims": claims, "matches": page, "recent_attempts": attempts,
            "next_offset": offset+limit if max(len(matches), len(recent)) > offset+limit else None}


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
        elif status in {"APPLICABLE", "REVIEWED_AS_WHOLE"} and _held(app, held):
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
            "summary": item.get("summary", item.get("graph_summary", "")),
            "original_ref": item.get("change_ref", ""), "result_ref": result, "reviews": by_result.get(result, []),
            **{k: item[k] for k in ("task", "whole_review_ref") if k in item},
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


def brief(root, index=None):
    """Bound the Director's view; full findings stay available through search_memory."""
    index = _index(root) if index is None else index
    data = inspect(root, focus="*", index=index, limit=6)
    lines = []
    if shared_research(root, methods_only=True):
        for key, node in index.get("obligations", {}).items():
            if node["kind"] == "TARGET_REQUIRED" and key != "target":
                needs = node.get("premise_groups") or []
                lines.append(f"{key} ({node['status']}) {node['statement_ref']}{node.get('statement_locator', '')}"
                             + (f" requires {needs[0]}" if needs else ""))
    # Parallel siblings count once. A new applicable argument breaks the
    # sequence. This changes the question we ask, never the dispatch policy.
    decisions = {}
    for attempt in reversed(index.get("attempts", [])):
        if not attempt.get("decision_ref"):
            continue
        key = attempt["decision_ref"]
        if key not in decisions and len(decisions) == 2:
            break
        versions = attempt.get("related_versions", {})
        decisions.setdefault(key, set()).update(
            k for k in attempt["obligation_ids"] if k in index["obligations"]
            and versions.get(k, index["obligations"][k]["version"]) == index["obligations"][k]["version"]
        )
    if len(decisions) == 2:
        repeated = set.intersection(*decisions.values())
        from pace.contracts.research.fact_status import restrictions

        held = restrictions(root)
        results = {a["result_ref"]: a.get("decision_ref") for a in index["attempts"]}
        improved = set()
        previous = set()
        for app in index["applications"].values():
            k = app["obligation_id"]
            if (k not in repeated or app["status"] not in {"APPLICABLE", "REVIEWED_AS_WHOLE"}
                    or app["obligation_version"] != index["obligations"][k]["version"] or _held(app, held)):
                continue
            use = (k, app.get("argument", {}).get("sha256") or app["argument_ref"], tuple(app.get("premise_refs", ())))
            if results.get(app["result_ref"]) in decisions:
                improved.add(use)
            else:
                previous.add(use)
        checked = _status(index, held)
        stalled = sorted(k for k in repeated - {use[0] for use in improved - previous}
                         if index["obligations"][k]["status"] == "OPEN" or checked.get(k) == [])
        if stalled:
            lines.append("Two successive decisions revisited " + ", ".join(stalled[:6])
                         + ". What does the next inference actually require? Compare a weaker claim or "
                         "another method from the original goal. Continue here if new evidence warrants it.")
    for attempt in data["recent_attempts"][:4]:
        checks = ", ".join(u["claim"] + " " + u["status"] for u in attempt["reviews"])
        for m in attempt.get("manuscripts", ()):
            lines.append(f"Original {m['original_ref']} ({m['status']}, standalone reuse "
                         f"{bool(m.get('reuse_authorized'))}) " + m.get("summary", ""))
        lines.append(", ".join(attempt["claims"]) + " (" + attempt["outcome"] + ") "
                     + (attempt["task"] + " | " if attempt.get("task") else "")
                     + attempt["summary"][:350]
                     + (" | " + attempt["original_ref"] if attempt.get("original_ref") else "")
                     + (" | " + checks if checks else ""))
    for m in data["matches"]:
        clauses = [f"{n['id']}={n['statement'][:180]}" for n in m["claims"][:6]]
        inputs = ", ".join(m["premises"])
        status = ("Objection to " if m["challenge"] else "") + m["about"]
        lines.append(f"{m['id']} ({m['role']} R{m['round']}) {status} "
                     + (f"from [{inputs}] " if inputs else "") + m["text"][:350]
                     + (" | " + " | ".join(clauses) if clauses else "")
                     + (" | challenged: " + ", ".join(m["challenged"]) if m["challenged"] else "")
                     + (" | checked uses: " + ", ".join(m["checked_inputs"]) if m["checked_inputs"] else "")
                     + (" | recheck: " + ", ".join(m["held_inputs"]) if m["held_inputs"] else ""))
    return ("\nRecent shared mathematics, for exploration only. Check new objections and alternative methods against "
            "the original target. Inspect the affected scope with search_memory(kind='graph').\n"
            + "\n".join(lines)) if lines else ""
