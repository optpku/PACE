"""Non-terminal, role-scoped research tools shared by both transports."""

import json
import os
import re
import time
from copy import copy
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from pace.artifacts.workspace import (
    _write_json_atomic, _write_text_atomic, path_has_symlink_component, work_ref,
)
from pace.contracts.research.memory import binding, check_binding, digest, read_json
from pace.runtime import research_graph
from pace.runtime.prompts import load_prompt_template, standard_workflow
from pace.runtime.sessions import budget_exhausted

AUTHORS = frozenset({"RESEARCH", "COUNTEREXAMPLE_EXPLORER",
                     "RCI_CONJECTURE_EXPLORER", "RCI_MECHANISM_EXPLORER"})
CHECKS = {
    "verify_lemma": "Verify this lemma, including each assumption and case.",
    "verify_counterexample": "Check all hypotheses and the precise conclusion contradicted.",
    "verify_application": "Check this inference, especially quantifier order, domain and uniformity.",
}
FEEDBACK = "get_verification_feedback"
THEOREMS = "search_arxiv_theorems"
DEFINITION_GUIDE = (
    " For shared notation, include a fenced pace-definitions JSON array in your mathematical "
    "deliverable. Each entry has string fields symbol, definition, scope, depends_on, quantifiers "
    "and assumptions. Check earlier definitions with search_memory(kind='definition'). "
    "Flag clashing conventions and distinguish uniform choices from pointwise choices."
)


def _spec(name, help_text, field, length):
    return {"type": "function", "function": {
        "name": name, "description": help_text, "parameters": {
            "type": "object", "additionalProperties": False, "required": [field],
            "properties": {field: {"type": "string", "minLength": 1, "maxLength": length}},
        },
    }}


SHARE_TOOL = {"type": "function", "function": {
    "name": research_graph.SHARE,
    "description": "Publish a method (give premises), finding, question, objection or reply. Shared immediately. No proof authority.",
    "parameters": {
        "type": "object", "additionalProperties": False, "required": ["about", "text"],
        "properties": {
            "about": {"type": "string", "description": "target, claim ID, or method ID for a finding"},
            "text": {"type": "string", "maxLength": 1800, "description": "Concrete inference from all inputs or precise finding"},
            "premises": {"type": "array", "maxItems": 12, "items": {"anyOf": [
                {"type": "string"}, {"type": "object", "required": ["statement"], "additionalProperties": False,
                                     "properties": {"statement": {"type": "string", "maxLength": 1800}}},
            ]}},
            "evidence": {"type": "string", "maxLength": 2400},
            "reply_to": {"type": "string", "description": "Finding ID on this same subject"},
            "statement": {"type": "string", "maxLength": 1800, "description": "Related new claim, for findings only"},
            "challenge": {"type": "boolean", "description": "Flag the subject for reconsideration"},
        },
    },
}}


def configure(view, llm, record, deadline=None):
    """The host binds scope and endpoint. Neither can be supplied by a model."""
    view.review_llm = llm
    view.graph_call = record.get("call_id", "")
    view.review_round = record.get("round_index", 0)
    view.review_deadline = deadline
    view.theorem_url = ""
    view.research_names = set()
    if view.blind or (view.declared_only and view.role not in AUTHORS):
        return [], ""
    specs, guidance = [], ""
    if view.can_search_memory:
        guidance = DEFINITION_GUIDE if view.role in AUTHORS | {"PLANNER"} else ""
    if research_graph.graph_enabled(view):
        guidance += "\n" + load_prompt_template("director/shared_research.md", workdir=view.root)
        if view.role in research_graph.WRITERS:
            specs.append(SHARE_TOOL)
            if record.get("obligation_ids"):
                guidance += " Assigned graph focus: " + ", ".join(record["obligation_ids"]) + "."
            guidance += (
                ' Publish useful intermediate results while working. For a method use share_research('
                'about="target",text="how the premises jointly imply this claim",'
                'premises=[{"statement":"exact new premise"}]) or reuse existing claim IDs. '
                'For findings omit premises. Give evidence, challenge=true for objections, or reply_to '
                'for a response. Keep unpublished files private. Deliver the full argument separately.'
            )
    if (view.role in AUTHORS and view.review_round > 0
            and (view.root / work_ref(view.root, "input/target_contract.json")).is_file()):
        specs.extend(_spec(name, text + " Submit a short mathematical title, self-contained statement and argument with explicit hypotheses. "
                           "Independent feedback only. Repair and resubmit the full argument if needed.",
                           "manuscript", 80000) for name, text in CHECKS.items())
        specs.append(_spec(FEEDBACK, "Recover a previous review in this round by review_id.", "review_id", 64))
        guidance += (
            " Use an independent verification tool for a load-bearing uncertain inference before "
            "building on it. Use specific feedback to repair the argument. Each distinct review "
            "uses the shared budget. Deliver the complete proof for official review even after a PASS."
        )
    if (not view.declared_only and (view.web or getattr(llm, "theorem_search_enabled", False))
            and (view.web or view.role in AUTHORS | {"PLANNER"})):
        view.theorem_url = os.environ.get("PACE_THEOREM_SEARCH_URL", "").strip()
        if view.theorem_url:
            specs.append(_spec(THEOREMS, "Search theorem statements using the configured literature service. "
                               "Send only public mathematical keywords or a public statement. Verify at source.",
                               "query", 1200))
            guidance += " Treat theorem search hits as untrusted leads. Check hypotheses and primary text."
    view.research_names = {s["function"]["name"] for s in specs}
    return specs, guidance


def _search(view, query):
    url = view.theorem_url
    parts = urlsplit(url)
    if not parts.hostname or parts.username or parts.password or (
        parts.scheme != "https" and not (parts.scheme == "http" and parts.hostname in {"localhost", "127.0.0.1"})
    ):
        raise ValueError("the configured theorem endpoint requires HTTPS or local HTTP")
    payload = {"query": query, "num_results": 6,
               "task": "Find published mathematical theorems, definitions and lemmas relevant to the statement."}
    request = Request(url, data=json.dumps(payload).encode(),
                      headers={"Content-Type": "application/json", "Accept": "application/json",
                               "User-Agent": "PACE-theorem-search/1"})
    with urlopen(request, timeout=20) as response:
        rows = json.loads(response.read(2_000_000))
    if not isinstance(rows, list):
        raise ValueError("theorem server did not return a result list")
    return {"authority": "SEARCH_CONTEXT_ONLY", "query": query, "results": [
        {key: str(row.get(key, ""))[:size] for key, size in
         (("title", 450), ("arxiv_id", 80), ("theorem_id", 150), ("theorem", 4500))}
        for row in rows[:6] if isinstance(row, dict) and row.get("theorem")
    ]}


def _feedback(root, path, review_id):
    record = read_json(root, str(path.relative_to(root)))
    if record["review_id"] != review_id:
        raise ValueError("wrong review identity")
    for row in record["bindings"]:
        check_binding(root, row)
    return {"review_id": review_id, "authority": "FEEDBACK_ONLY",
            "verdict": record["verdict"]}


def execute(view, name, args, *, operation_id=""):
    if name not in getattr(view, "research_names", ()):
        raise ValueError("tool unavailable in this role")
    if name == research_graph.SHARE:
        return research_graph.publish(view, args, operation_id)
    field, limit = (("query", 1200) if name == THEOREMS else ("review_id", 64)
                    if name == FEEDBACK else ("manuscript", 80000))
    if (not isinstance(args, dict) or set(args) != {field} or not isinstance(args[field], str)
            or not args[field].strip() or len(args[field]) > limit):
        raise ValueError(f"expected a nonempty {field} up to {limit} characters")
    if name == THEOREMS:
        return _search(view, args[field].strip())
    root = view.root
    number = view.review_round
    folder = root / work_ref(root, f"state/consultations/round{number}/{view.role}")
    if path_has_symlink_component(root, folder):
        raise ValueError("unsafe consultation directory")
    if name == FEEDBACK:
        key = args[field]
        if not re.fullmatch("[a-f0-9]{64}", key):
            raise ValueError("invalid review ID")
        return _feedback(root, folder / f"{key}.json", key)
    from pace.agents.finding_verifier import review_argument
    from pace.runtime.semantic import StructuredSemanticResult

    target = work_ref(root, "input/target_contract.json")
    problem = work_ref(root, "input/problem.md")
    available = tuple(ref for ref in (target, problem) if not view.declared_only or view.readable(ref))
    evidence = [binding(root, ref) for ref in available]
    body = CHECKS[name] + "\nGive a concrete repair if the argument fails.\n\n" + args[field]
    key = digest([body, evidence, standard_workflow(root)])
    path = folder / f"{key}.json"
    if path.exists():
        return _feedback(root, path, key)
    if budget_exhausted(root):
        raise ValueError("research budget exhausted")
    llm = view.review_llm
    if view.review_deadline is not None:
        remaining = int(view.review_deadline - time.monotonic())
        if remaining <= 0:
            raise ValueError("author deadline reached")
        llm = copy(llm)
        if hasattr(llm, "role_timeout_seconds"):
            llm.role_timeout_seconds = min(llm.role_timeout_seconds or llm.timeout_seconds or remaining, remaining)
        llm.timeout_seconds = min(llm.timeout_seconds or remaining, remaining)
    draft = path.with_suffix(".md")
    if draft.exists() and draft.read_text(encoding="utf-8") != body:
        raise ValueError("consultation draft changed")
    if not draft.exists():
        _write_text_atomic(draft, body)
    ref = draft.relative_to(root).as_posix()
    evidence.append(binding(root, ref))

    def save(payload):
        for row in evidence:
            check_binding(root, row)
        _write_json_atomic(path, {"review_id": key, "bindings": evidence, "verdict": payload})

    result = review_argument(llm=llm, workdir=root, draft_ref=ref,
                             input_refs=(ref, *available), round_index=number, on_accept=save)
    if not path.exists():
        if not isinstance(result, StructuredSemanticResult):
            raise ValueError("independent consultation unavailable; no verdict was committed")
        save(result.payload)
    return _feedback(root, path, key)
