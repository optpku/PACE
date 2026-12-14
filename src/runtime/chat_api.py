"""Responses API transport with workspace-scoped file tools."""

from __future__ import annotations

import hashlib
import http.client
import json
import os
import time
import urllib.request
import uuid
from contextvars import ContextVar
from dataclasses import dataclass
from pathlib import Path, PureWindowsPath
from typing import NotRequired, TypedDict

from pace.artifacts.calls import attempt_directory, call_directory
from pace.artifacts.events import (
    append_event,
    record_transport_attempt_finished,
    record_transport_attempt_started,
)
from pace.artifacts.workspace import (
    INDEPENDENT_REVIEW_ROLES,
    _write_json_atomic,
    _write_text_atomic,
    is_call_path,
    is_rci_critic_material,
    path_has_symlink_component,
    work_ref,
)
from pace.runtime import math_tool, research_tools
from pace.runtime.chat_compaction import ChatView, codex_compact, recall
from pace.runtime.chat_memory import MEMORY_ROLES, search_memory
from pace.runtime.chat_http import (
    HTTPAttempt,
    HTTPAttemptError,
    RoleDeadline,
    network_failure,
    remaining_seconds,
)
from pace.runtime.role_isolation import BLIND_PROBE_ROLES, ISOLATED_ROLES, readable_role_ref
from pace.runtime.sources import fetch_source, read_source, search_source

from .llm import (
    CALL_BUDGET_EXHAUSTED,
    RETRY_NON_TRANSIENT,
    RETRY_TRANSIENT,
    CodexLLM,
    TransportFailure,
    TransportSuccess,
    _retry_delay_seconds,
)


class _RequestContext(TypedDict):
    root: Path
    call_id: str
    invocation_id: str
    deadline: float | None
    probe_before_completion: NotRequired[bool]


_request_context: ContextVar[_RequestContext | None] = ContextVar(
    "pace_chat_request_context", default=None
)
_FAILURES_BEFORE_PROBE = 3
_PROBE_MESSAGE = {"role": "user", "content": "Reply with OK."}


def _record_http(event, event_key, **fields):
    runtime = _request_context.get()
    if runtime:
        append_event(
            runtime["root"],
            event,
            call_id=runtime["call_id"],
            invocation_id=runtime["invocation_id"],
            idempotency_key=f"{event}:{event_key}",
            **fields,
        )


class _RequestFailure(RuntimeError):
    def __init__(self, message, diagnostics):
        super().__init__(message)
        self.provider_error = diagnostics


def _send_http(request, key, deadline, request_id, number, *, probe=False):
    attempt_id = uuid.uuid4().hex
    kind = "probe" if probe else "completion"
    metadata = {
        "request_id": request_id,
        "http_attempt_id": attempt_id,
        "attempt": number,
        "request_kind": kind,
        "request_bytes": len(request.data),
    }
    _record_http("CHAT_REQUEST_STARTED", attempt_id, **metadata)
    started = time.monotonic()
    attempt = HTTPAttempt(deadline, started + 30 if probe else None)
    failure = None
    response = None
    body = ""
    try:
        response = attempt.run(request, key)
        metadata["usage"] = response["usage"]
        metadata["response_id"] = response["response_id"]
        if probe:
            content = response["message"].get("content")
            if not isinstance(content, str) or not content.strip():
                raise HTTPAttemptError(
                    "short recovery probe did not return a completion", False
                )
    except HTTPAttemptError as exc:
        body = exc.body
        failure = (str(exc), type(exc).__name__, exc.transient)
    except (OSError, ValueError, http.client.HTTPException) as exc:
        error_type, transient = network_failure(exc)
        failure = (
            f"Responses API failed during {attempt.phase} ({error_type})",
            error_type,
            transient,
        )
    # A socket timeout at the end of the overall allowance is a role deadline.
    failure_phase = attempt.phase
    try:
        remaining_seconds(deadline)
    except RoleDeadline as exc:
        failure = (str(exc), type(exc).__name__, True)
        failure_phase = "role_deadline"
    diagnostics = {
        **metadata,
        "status": attempt.status,
        "server_request_id": attempt.request_id,
        "elapsed_seconds": time.monotonic() - started,
    }
    if failure:
        message, error_type, transient = failure
        diagnostics.update(
            failure_stage=failure_phase,
            transport_stage=attempt.phase,
            error_type=error_type,
            transient=transient,
        )
        _record_http("CHAT_REQUEST_FAILURE", attempt_id, **diagnostics)
        raise _RequestFailure(message, {**diagnostics, "body": body}) from None
    assert response is not None
    _record_http("CHAT_REQUEST_SUCCEEDED", attempt_id, **diagnostics)
    return response


def _same_navigation_snapshot(root, ref, path, saved_text):
    """Permit bookkeeping changes while keeping the task and evidence fixed."""
    if ref == work_ref(root, "state/director_state.json"):
        bookkeeping = {
            "phase",
            "round_index",
            "pending_assignment_ref",
            "pending_dispatch_ref",
            "pending_prompt_ref",
            "last_directive_ref",
            "last_composer_manifest_ref",
        }
    elif ref == "memory/research_index.json":
        bookkeeping = {"costs", "cost_cursor"}
    else:
        return False
    if not isinstance(saved_text, str):
        return False
    try:
        previous = json.loads(saved_text)
        current = json.loads(path.read_bytes())
    except (UnicodeError, ValueError):
        return False
    return (
        isinstance(previous, dict)
        and isinstance(current, dict)
        and {key: value for key, value in previous.items() if key not in bookkeeping}
        == {key: value for key, value in current.items() if key not in bookkeeping}
    )


def _resume_messages(root, directory, context, capabilities, initial, *, legacy=None):
    """Continue an interrupted conversation in this exact task, never another role's."""
    from pace.artifacts.calls import call_directory
    from pace.artifacts.events import read_events
    from pace.runtime.agent_environment import resumed_call

    current = json.loads((root / context["call_ref"]).read_text())
    explicit_ref = current["resume_from_call_ref"]
    previous = resumed_call(root, current)
    calls = call_directory(root, context["call_ref"]).parent
    if explicit_ref:
        candidates = [(root / explicit_ref, previous)]
    elif context.get("resume_from_call_ref") == "":
        # An explicit empty reference selects a new conversation.
        return initial
    else:
        candidates = []
        for event in reversed(read_events(root)):
            ref = event.get("call_ref", "")
            if (
                event.get("event_kind") != "SEMANTIC_CALL_STARTED"
                or not ref
                or ref == context["call_ref"]
            ):
                continue
            record_path = root / ref
            if record_path.parent.parent != calls or event.get("role") != context.get(
                "role"
            ):
                continue
            record = json.loads(record_path.read_text())
            if record["status"] in {"STARTED", "INTERFACE_FAILED", "ABORTED"}:
                candidates.append((record_path, record))
    for record_path, record in candidates:
        chats = sorted(record_path.parent.glob("attempts/*/chat.json"), reverse=True)
        if explicit_ref and not chats:
            raise ValueError("selected call has no saved API conversation")
        for chat in chats:
            old_caps = json.loads(chat.with_name("capabilities.json").read_text())
            messages = json.loads(chat.read_text())
            same_task = (root / record["prompt_ref"]).read_text(
                encoding="utf-8"
            ) == initial[1]["content"]
            correction = bool(explicit_ref and not same_task)
            keys = (
                "provider",
                "base_url",
                "model",
                "reasoning_effort_requested",
                "read_scope",
            )
            # Permit only the exact old file-tool contract to gain the new
            # local tools. Never relax role, provider, input or output checks.
            upgrade = bool(legacy and old_caps.get("request_contract") == legacy["request_contract"]
                           and old_caps.get("tools") == legacy["tools"]
                           and messages[0]["content"] == legacy["system"])
            if upgrade and old_caps.get("provider") == "chat-completions":
                # Decode a pre-migration journal only after explicit selection
                # of the new provider. No legacy network route is available.
                old_caps["provider"] = "responses"
            expected = legacy if upgrade else capabilities
            if not correction:
                keys += ("required_refs", "archive_refs")
            same_contract = (
                (
                    "write_file" not in capabilities["tools"]
                    and set(expected["tools"]) <= set(old_caps["tools"])
                )
                if correction
                else (old_caps["request_contract"] == expected["request_contract"]
                      and old_caps["tools"] == expected["tools"])
            )
            if (
                any(old_caps.get(k) != capabilities.get(k) for k in keys)
                or not same_contract
            ):
                if explicit_ref:
                    raise ValueError(
                        "selected conversation's execution contract changed"
                    )
                continue
            if upgrade:
                messages[0] = initial[0]
            if not explicit_ref and messages[:2] != initial:
                continue
            if explicit_ref and not correction and messages[0] != initial[0]:
                raise ValueError("selected conversation's fixed instructions changed")
            tools = WorkspaceTools(
                root, context, web_search="fetch_url" in capabilities["tools"]
            )
            functions = {}
            writes = {}
            reads = []
            for message in messages[2:]:
                for call in message.get("tool_calls") or []:
                    functions[call["id"]] = call["function"]
                if message["role"] != "tool":
                    continue
                value = json.loads(message["content"])
                function = functions.get(message.get("tool_call_id"), {})
                if value.get("error") or not function:
                    continue
                args = json.loads(function["arguments"])
                if function["name"] in {"read_file", "search_file"}:
                    if not tools.readable(args["path"]):
                        raise ValueError(
                            "saved conversation refers to a file outside the current input view"
                        )
                    reads.append(
                        (args["path"], value.get("source_sha256"), value.get("content"))
                    )
                elif function["name"] in {*research_tools.CHECKS, research_tools.FEEDBACK}:
                    research_tools.configure(tools, None, record)
                    if tools.execute(research_tools.FEEDBACK, {"review_id": value["review_id"]}) != value:
                        raise ValueError("saved mathematical feedback changed")
                elif function["name"] == "search_memory":
                    if search_memory(tools, **args) != value:
                        raise ValueError("saved research memory selection changed")
                elif function["name"] == "fetch_url" and value.get("artifact_ref"):
                    original_ref = value["artifact_ref"]
                    reads.append(
                        (
                            original_ref,
                            value.get("sha256") or value.get("source_sha256"),
                            None,
                        )
                    )
                    if value.get("read_ref"):
                        reads.append(
                            (value["read_ref"], value.get("source_sha256"), None)
                        )
                elif function["name"] == "write_file":
                    writes[args["path"]] = args["content"]
            for ref, digest, saved_text in reads:
                # Drafts may have been revised by this same conversation. Their
                # final write is checked below; immutable inputs must still match.
                if ref in writes:
                    continue
                path = tools.path(ref)
                if digest != hashlib.sha256(
                    path.read_bytes()
                ).hexdigest() and not _same_navigation_snapshot(
                    root, ref, path, saved_text
                ):
                    raise ValueError(f"saved conversation input changed: {ref}")
            for ref, content in writes.items():
                path = tools.path(ref)
                if not path.exists():
                    # Recovery may archive an uncommitted draft before the
                    # native conversation resumes. Restore its acknowledged
                    # write through the current output-permission checks.
                    tools.execute("write_file", {"path": ref, "content": content})
                if path.read_text() != content:
                    raise ValueError(f"saved conversation output changed: {ref}")
            if correction:
                last = messages[-1]
                # submit_result is terminal, so its tool acknowledgement is owned by
                # the Host. A receipt correction starts after that rejected submission.
                if last.get("tool_calls"):
                    for call in last["tool_calls"]:
                        if call["function"]["name"] != "submit_result":
                            raise ValueError(
                                "receipt correction has unfinished artifact tools"
                            )
                        messages.append(
                            {
                                "role": "tool",
                                "tool_call_id": call["id"],
                                "content": json.dumps(
                                    {
                                        "error": "Receipt requires correction; follow the current task."
                                    }
                                ),
                            }
                        )
                messages[0] = initial[0]
                messages.append(initial[1])
            elif same_task and record.get("status") == "REPRESENTATION_FAILED":
                # A rejected receipt is not a completed semantic call. On an
                # explicit continuation, retain the journal and ask the model
                # to repair it instead of replaying the rejected submission.
                diagnostics = record.get("error", {}).get("diagnostics", [])
                for call in messages[-1].get("tool_calls") or []:
                    if call["function"]["name"] != "submit_result":
                        raise ValueError("rejected receipt has unfinished artifact tools")
                    messages.append({
                        "role": "tool", "tool_call_id": call["id"],
                        "content": json.dumps({"error": "Receipt rejected by Host", "diagnostics": diagnostics}),
                    })
                messages.append({
                    "role": "user",
                    "content": (
                        "Resume the receipt correction from the existing artifacts. "
                        "The previous receipt failed Host validation: "
                        + json.dumps(diagnostics, ensure_ascii=False)
                        + ". Repair only invalid control fields and references. "
                        "Preserve all valid premises from the original receipt, using their "
                        "normalized supplied references. Keep the action and valid fields unchanged. "
                        "Do not repeat research, rewrite mathematical artifacts, or invent evidence."
                    ),
                })
            append_event(
                root,
                "CHAT_CONVERSATION_RESUMED",
                call_id=context["call_id"],
                prior_call_id=record["call_id"],
                chat_ref=chat.relative_to(root).as_posix(),
                completed_tool_calls=sum(m["role"] == "tool" for m in messages),
            )
            error_path = chat.with_name("provider_error.json")
            runtime = _request_context.get()
            if runtime is not None and error_path.is_file():
                diagnostics = json.loads(error_path.read_text())
                runtime["probe_before_completion"] = (
                    diagnostics.get("transient") is True
                    or diagnostics.get("recovery_probe_failed") is True
                )
            _write_json_atomic(directory / "chat.json", messages)
            cache = chat.with_name("compaction.json")
            if not correction and not upgrade and cache.is_file():
                try:
                    _write_json_atomic(directory / "compaction.json", json.loads(cache.read_text()))
                except (OSError, ValueError):
                    pass  # Recompute the disposable projection from the verified journal.
            return messages
    return initial


def _tool(name, description, properties, required):
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": required,
                "additionalProperties": False,
            },
        },
    }


FILE_TOOLS = [
    _tool(
        "read_file",
        "Read a content-aware text/PDF view. HTML CSS, fonts and binary assets are omitted. "
        "Use view=embedded for page data after search_file, not raw HTML. Coordinates apply to the selected "
        "view, not raw HTML. Lines/pages are one-based; characters are zero-based, end exclusive. "
        "Replies default to 16000 characters; follow next_read to continue, including within a long line. "
        "max_chars changes response page size, never file acceptance.",
        {
            "path": {"type": "string"},
            "start_line": {"type": "integer"},
            "end_line": {"type": "integer"},
            "start_page": {"type": "integer"},
            "end_page": {"type": "integer"},
            "start_char": {"type": "integer"},
            "end_char": {"type": "integer"},
            "max_chars": {"type": "integer"},
            "view": {"type": "string", "enum": ["text", "embedded"]},
        },
        ["path"],
    ),
    _tool(
        "search_file",
        "Find literal keywords in a readable file without returning whole lines. "
        "Use view=embedded on an HTML source to locate dynamic-page data or script URLs; "
        "CSS/fonts are excluded. Results have character offsets and read_args; follow next_search "
        "for more matches. path must be a FILE, never a directory: use list_files first "
        "and search selected files. Defaults: 20 matches, 200 surrounding characters per side.",
        {
            "path": {"type": "string"},
            "query": {"type": "string"},
            "view": {"type": "string", "enum": ["text", "embedded"]},
            "start_char": {"type": "integer"},
            "max_results": {"type": "integer"},
            "context_chars": {"type": "integer"},
            "case_sensitive": {"type": "boolean"},
        },
        ["path", "query"],
    ),
    _tool(
        "write_file",
        "Write a complete UTF-8 artifact to an assigned output path. Inputs are read-only.",
        {"path": {"type": "string"}, "content": {"type": "string"}},
        ["path", "content"],
    ),
    _tool(
        "list_files",
        "List readable workspace files below a directory; no outside paths.",
        {
            "path": {"type": "string"},
            "offset": {"type": "integer"},
            "limit": {"type": "integer"},
        },
        ["path"],
    ),
]
FETCH_TOOL = _tool(
    "fetch_url",
    "Survey only: download and cache a complete public HTTP(S) document. Return extracted HTML/PDF/text "
    "with source references. Defaults: first 200 lines, response pages of 16000 characters. "
    "Follow next_read for the rest. full_text=true selects all text, still paginated by max_chars. "
    "For a dynamic page use search_file on artifact_ref with view=embedded; do not read whole programs. "
    "HTML scripts are not executed. Repeated URL reads reuse the saved version.",
    {
        "url": {"type": "string"},
        "start_line": {"type": "integer"},
        "end_line": {"type": "integer"},
        "start_page": {"type": "integer"},
        "end_page": {"type": "integer"},
        "full_text": {"type": "boolean"},
        "start_char": {"type": "integer"},
        "end_char": {"type": "integer"},
        "max_chars": {"type": "integer"},
        "view": {"type": "string", "enum": ["text", "embedded"]},
    },
    ["url"],
)


MATH_TOOL = _tool(
    "run_python",
    "Execute one fresh isolated Python experiment with sympy and mpmath. Print results. "
    "No workspace, network, shell or persistent variables. Default 15s, maximum 30s and 24000 output bytes. "
    "Use repeated calls to test hypotheses, revise failed calculations and reproduce candidate counterexamples. "
    "Experiments alone cannot authorize a mathematical claim.",
    {"code": {"type": "string"}, "timeout_seconds": {"type": "integer", "minimum": 1, "maximum": 30}},
    ["code"],
)
MEMORY_TOOL = _tool(
    "search_memory",
    "Find committed prior attempts, blockers, checked sources and their dependencies or consumers. "
    "Rank full proofs and failure evidence with BM25. Search by mathematical terms, symbol or obligation ID. Results are navigation only. Check original scope and receipt.",
    {"query": {"type": "string"}, "offset": {"type": "integer"},
     "kind": {"type": "string", "enum": ["all", "finding", "obligation", "attempt", "progress", "definition"]}},
    [],
)
RECALL_TOOL = _tool(
    "recall_context", "Read an original exchange by message index after Codex compaction. Page using next_offset.",
    {"index": {"type": "integer"}, "offset": {"type": "integer"}}, ["index"],
)


def _contract(base_url, tool_specs, read_scope):
    return hashlib.sha256(json.dumps(
        {"base_url": base_url, "tool_specs": tool_specs, "read_scope": read_scope}, sort_keys=True,
    ).encode()).hexdigest()


class WorkspaceTools:
    def __init__(self, root, context, *, web_search=False, timeout_seconds=None):
        self.root = Path(root).resolve()
        self.inputs = set(filter(None, context.get("input_refs", ())))
        self.outputs = set(filter(None, context.get("output_refs", ())))
        self.output_dirs = tuple(filter(None, context.get("output_dirs", ())))
        self.role = str(context.get("role", "")).upper()
        self.declared_only = self.role in ISOLATED_ROLES or context.get("read_scope") == "declared"
        self.blind = self.role in BLIND_PROBE_ROLES
        self.archives = (
            set() if self.blind else set(filter(None, context.get("archive_refs", ())))
        )
        if not self.blind and not self.declared_only:
            # Public finding links must reach their exact manuscripts and reviews,
            # including evidence committed in an earlier turn. No directory grant.
            from pace.artifacts.results import finding_entries

            for row in finding_entries(self.root):
                self.archives.update(
                    row[key] for key in ("source_ref", "verification_ref")
                )
        from pace.contracts.research.memory import public_file

        for ref in self.archives:
            public_file(self.root, ref)
        self.can_compute = self.role in math_tool.MATH_ROLES and math_tool.available()
        self.can_search_memory = self.role in MEMORY_ROLES and not self.declared_only and not self.blind
        if self.can_search_memory:
            from pace.runtime.chat_memory import prior_attempts

            self.prior_attempts = tuple(prior_attempts(self.root))
            self.archives.update(ref for item in self.prior_attempts for ref in item["prior_refs"])
        self.messages = []
        self.web = web_search and self.role == "SURVEY"
        self.timeout_seconds = timeout_seconds
        sources = next(
            (p for p in self.output_dirs if Path(p).name == "sources"),
            work_ref(self.root, "sources"),
        )
        self.source_cache = self.root / sources / "web_cache"
        state = self.root / work_ref(self.root, "state/director_state.json")
        self.committed = (
            tuple(
                str(Path(r).parent)
                for r in json.loads(state.read_text()).get("completed_result_refs", [])
                if Path(r).name == "agent_result.json"
            )
            if state.is_file()
            else ()
        )

    def path(self, ref):
        if (
            not isinstance(ref, str)
            or not ref
            or "\\" in ref
            or Path(ref).is_absolute()
            or PureWindowsPath(ref).drive
            or (ref != "." and any(p in {"", ".", ".."} for p in ref.split("/")))
        ):
            raise ValueError("use a workspace-relative path")
        path = self.root / ref
        if path_has_symlink_component(
            self.root, path
        ) or not path.resolve().is_relative_to(self.root):
            raise ValueError("path escapes the workspace or contains a symlink")
        return path

    def readable(self, ref):
        if self.role in ISOLATED_ROLES and not readable_role_ref(self.role, Path(ref)):
            return False
        if self.role == "RESEARCH_REPORTER" and is_rci_critic_material(ref):
            return False
        if ref in self.inputs or ref in self.outputs:
            return True
        if self.blind:
            return False
        if ref in self.archives:
            return True
        if self.declared_only:
            return False
        path = Path(ref)
        if self.web and (self.root / path).is_relative_to(self.source_cache):
            return True
        if is_call_path(path) or any(
            p.startswith((".", "private_")) for p in path.parts
        ):
            return False
        if ref.startswith(("work/runtime/", "work/state/")) or path.name in {
            "AGENTS.md",
            "config.local.json",
        }:
            return False
        if ref.startswith(("memory/", "results/")):
            return True
        if "/resources/" in ref:
            return (
                self.role in {"GLOBAL_RESEARCH_DIRECTOR", "GLOBAL_DIRECTOR", "DIRECTOR"}
                or "/resources/prompts/director/" not in ref
            )
        if any(
            path.is_relative_to(Path(d)) for d in (*self.committed, *self.output_dirs)
        ):
            return True
        # A selected immutable snapshot can refer to another file in the same source bundle.
        return any(
            path.is_relative_to(Path(p).parent) for p in self.inputs if "/sources/" in p
        )

    def execute(self, name, args):
        if name in getattr(self, "research_names", ()):
            return research_tools.execute(self, name, args)
        if name == "run_python":
            if not self.can_compute:
                raise ValueError("no computation tool in this role")
            return math_tool.run_python(**args, root=self.root, deadline=(_request_context.get() or {}).get("deadline"))
        if name == "search_memory":
            return search_memory(self, **args)
        if name == "recall_context":
            return recall(self.messages, **args)
        if name == "fetch_url":
            if not self.web:
                raise ValueError("only Survey may retrieve sources")
            self.path(self.source_cache.relative_to(self.root).as_posix())
            return fetch_source(
                self.root, self.source_cache, timeout=self.timeout_seconds, **args
            )
        ref = args["path"]
        path = self.path(ref)
        if name == "list_files":
            rows = [
                p.relative_to(self.root).as_posix()
                for p in path.rglob("*")
                if p.is_file()
                and not p.is_symlink()
                and self.readable(p.relative_to(self.root).as_posix())
            ]
            rows.sort()
            if "offset" not in args and "limit" not in args:
                return {"files": rows}
            offset, limit = args.get("offset", 0), args.get("limit", len(rows))
            if (
                type(offset) is not int
                or type(limit) is not int
                or offset < 0
                or limit < 1
            ):
                raise ValueError(
                    "offset must be nonnegative and limit must be positive"
                )
            end = min(len(rows), offset + limit)
            return {
                "files": rows[offset:end],
                "total_files": len(rows),
                "next_offset": end if end < len(rows) else None,
            }
        if name in {"read_file", "search_file"}:
            if path.is_dir():
                raise ValueError(
                    "path must name one readable file, not a directory; use list_files "
                    "to obtain permitted files, then read/search a selected file"
                )
            if not self.readable(ref):
                raise ValueError("file is outside this role input view")
            handler = read_source if name == "read_file" else search_source
            if "source_info" in args:
                raise ValueError("source metadata belongs to the Host")
            info = None
            receipt_ref = (
                (path.parent / "source.json").relative_to(self.root).as_posix()
            )
            if self.readable(receipt_ref):
                receipt = self.path(receipt_ref)
                if receipt.is_file():
                    saved = json.loads(receipt.read_text())
                    if saved.get("artifact_ref") == ref:
                        info = saved
            result = handler(
                path, source_info=info, **{k: v for k, v in args.items() if k != "path"}
            )
            for key in ("next_read", "next_search"):
                if result.get(key) is not None:
                    result[key]["path"] = ref
            for match in result.get("matches", ()):
                match["read_args"]["path"] = ref
            return {"path": ref, **result}
        if name == "write_file":
            if path.is_relative_to(self.source_cache):
                raise ValueError("downloaded source versions are read-only")
            if (
                ref in self.inputs
                or ref in self.archives
                or not (
                    ref in self.outputs
                    or any(Path(ref).is_relative_to(Path(d)) for d in self.output_dirs)
                )
            ):
                raise ValueError(
                    "write is outside the assigned artifacts, or would modify an input"
                )
            if is_call_path(Path(ref)) or "/state/" in ref or "/assignment/" in ref:
                raise ValueError("Host checkpoint is not a model output")
            if not isinstance(args["content"], str):
                raise ValueError("content must be text")
            _write_text_atomic(path, args["content"])
            return {"path": ref, "bytes": len(args["content"].encode())}
        raise ValueError("unknown workspace tool")


@dataclass
class ResponsesLLM(CodexLLM):
    """Reuse the existing semantic ledger and failure handling, replacing only transport."""

    base_url: str = ""
    api_key_env: str = "PACE_API_KEY"
    max_retries: int = 8

    def _request(self, messages, tools):
        key = os.environ.get(self.api_key_env, "")
        if not key:
            raise ValueError(f"{self.api_key_env} is required")
        from pace.runtime.responses_wire import payload as responses_payload

        def make_request(request_messages, request_tools):
            payload = responses_payload(self.model, self.reasoning_effort, request_messages, request_tools)
            return urllib.request.Request(
                self.base_url.rstrip("/") + "/responses",
                data=json.dumps(payload, ensure_ascii=False).encode(),
                headers={
                    "Authorization": "Bearer " + key,
                    "Content-Type": "application/json",
                    "Accept": "text/event-stream",
                },
            )

        request = make_request(messages, tools)
        runtime = _request_context.get()
        deadline = (
            runtime["deadline"]
            if runtime
            else (
                time.monotonic() + self.timeout_seconds
                if self.timeout_seconds
                else None
            )
        )
        request_id = uuid.uuid4().hex
        failures = 0
        probe_first = runtime and runtime.pop("probe_before_completion", False)
        retry = 0
        while True:
            remaining_seconds(deadline)
            if probe_first or failures == _FAILURES_BEFORE_PROBE:
                try:
                    _send_http(
                        make_request([_PROBE_MESSAGE], []),
                        key,
                        deadline,
                        request_id,
                        retry + 1,
                        probe=True,
                    )
                except _RequestFailure as exc:
                    exc.provider_error.update(
                        attempts=retry, recovery_probe_failed=True
                    )
                    raise _RequestFailure(
                        f"{exc}; short recovery probe failed, conversation saved for resume",
                        exc.provider_error,
                    ) from None
                probe_first = False
                failures = 0
            try:
                return _send_http(request, key, deadline, request_id, retry + 1)
            except _RequestFailure as exc:
                details = exc.provider_error
                if (
                    not details["transient"]
                    or details["failure_stage"] == "role_deadline"
                    or retry >= self.max_retries
                ):
                    details.update(
                        attempts=retry + 1,
                        retry_budget_exhausted=details["transient"]
                        and retry == self.max_retries,
                    )
                    raise
                failures += 1
                delay = _retry_delay_seconds(retry + 1)
                if deadline is not None:
                    delay = min(delay, max(0, deadline - time.monotonic()))
                _record_http(
                    "CHAT_REQUEST_BACKOFF",
                    details["http_attempt_id"],
                    request_id=request_id,
                    http_attempt_id=details["http_attempt_id"],
                    delay_seconds=delay,
                )
                time.sleep(delay)
                retry += 1

    def _complete_transport_owned(
        self, prompt, *, workdir, call_name, output_schema, ledger_context
    ):
        root = Path(workdir).resolve()
        directory = attempt_directory(root, ledger_context["call_ref"], 1)
        invocation = uuid.uuid4().hex
        tools = WorkspaceTools(
            root,
            ledger_context,
            web_search=self.web_search,
            timeout_seconds=self.timeout_seconds,
        )
        tool_specs = [
            t
            for t in FILE_TOOLS
            if t["function"]["name"] != "write_file"
            or tools.outputs
            or tools.output_dirs
        ] + ([FETCH_TOOL] if tools.web else [])
        system = (
            "You are executing one PACE mathematical role. Use the file tools to read inputs and write the requested artifacts. "
            "All paths are relative to the run workspace. Inputs are immutable. Do not invent tool results. "
            "There is no shell or code execution tool. Network retrieval is unavailable except the Survey fetch_url tool. "
            "Project method skills are local guidance, not proof authority. "
        )
        if output_schema:
            tool_specs.append(
                {
                    "type": "function",
                    "function": {
                        "name": "submit_result",
                        "description": "Submit the final structured receipt. Do not write it to a file. Call once, after all artifact tools finish.",
                        "parameters": output_schema,
                    },
                }
            )
            system += (
                "After creating required artifacts, call submit_result alone with your final receipt. "
                "Do not write receipts or Host state files. Do not add explanatory prose. "
            )
        else:
            system += (
                "After creating the required artifacts, return a short acknowledgement."
            )
        system += (
            " Writable files: "
            + json.dumps(sorted(tools.outputs))
            + ". Writable directories: "
            + json.dumps(tools.output_dirs)
            + "."
        )
        if tools.archives:
            system += " The Host on-demand archive is available read-only; follow the supplied context indexes only when needed."
        record = json.loads(
            (root / ledger_context["call_ref"]).read_text(encoding="utf-8")
        )
        if record["agent_home"]:
            instructions = (Path(record["agent_home"]) / "AGENTS.md").read_text(
                encoding="utf-8"
            )
            system = instructions + "\n\n" + system
        read_scope = "declared" if tools.declared_only else ledger_context.get("read_scope", "")
        legacy = {
            "system": system, "tools": [t["function"]["name"] for t in tool_specs],
            "request_contract": _contract(self.base_url, tool_specs, read_scope),
        }
        tool_specs.append(RECALL_TOOL)
        if tools.can_compute:
            tool_specs.append(MATH_TOOL)
            guidance = (
                "Independently derive and recompute sensitive steps. Check hypotheses, degeneracies and error bounds. "
                if tools.role in INDEPENDENT_REVIEW_ROLES else
                "For useful experiments predict an outcome, run code, inspect the result and refine the argument. "
                "For a potential counterexample verify all hypotheses and the failure exactly or with certified bounds. "
            )
            system = system.replace(
                "There is no shell or code execution tool.",
                "Only run_python offers isolated computation. " + guidance
                + "Document reproducible evidence in assigned artifacts. Computation never grants proof authority.",
            )
        if tools.can_search_memory:
            tool_specs.append(MEMORY_TOOL)
            system += " Use search_memory to recover prior approaches and exact dependencies before repeating work."
        extra_specs, extra_guidance = research_tools.configure(tools, self, record)
        tool_specs.extend(extra_specs)
        system += extra_guidance
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ]
        capabilities = {
            "provider": "responses", "stream": True,
            "base_url": self.base_url,
            "read_scope": read_scope,
            "model": self.model,
            "tools": [t["function"]["name"] for t in tool_specs],
            "reasoning_effort_requested": self.reasoning_effort,
            "required_refs": sorted(tools.inputs),
            "archive_refs": sorted(tools.archives),
            "request_max_retries": self.max_retries,
            "request_contract": _contract(self.base_url, tool_specs, read_scope),
            "compaction": "codex-cli/thread/compact/start",
        }
        _write_json_atomic(directory / "capabilities.json", capabilities)
        record_transport_attempt_started(
            root,
            call_id=ledger_context["call_id"],
            call_name=call_name,
            role=ledger_context.get("role", ""),
            stage=ledger_context.get("stage", call_name),
            invocation_id=invocation,
            attempt_index=1,
            artifact_dir=directory,
        )
        started = time.monotonic()
        from pace.runtime.input_protection import protected_inputs

        protection = protected_inputs(
            root,
            (
                *ledger_context.get("input_refs", ()),
                *tools.archives,
                *ledger_context.get("protected_input_refs", ()),
            ),
            call_directory(root, ledger_context["call_ref"]),
        )
        protection.arm()
        requests = 0
        allowance = ledger_context.get("call_budget_seconds")
        budget_limited = allowance is not None and (not self.timeout_seconds or allowance <= self.timeout_seconds)
        timeout = allowance if budget_limited else self.timeout_seconds or None
        deadline = started + timeout if timeout is not None else None
        tools.review_deadline = deadline
        token = _request_context.set(
            {
                "root": root,
                "call_id": ledger_context["call_id"],
                "invocation_id": invocation,
                "deadline": deadline,
            }
        )
        try:
            messages = _resume_messages(
                root, directory, ledger_context, capabilities, messages, legacy=legacy
            )
            tools.messages = messages
            view = ChatView(directory, messages)
            while True:
                from pace.runtime.sessions import model_failure

                if model_failure(root) is not None:
                    raise RuntimeError("another role recorded a terminal model failure")
                remaining_seconds(deadline)
                # A crash may occur after the assistant response or after any
                # one tool. Consume only tool calls without saved replies.
                last_assistant = next(
                    (
                        i
                        for i in range(len(messages) - 1, 1, -1)
                        if messages[i]["role"] == "assistant"
                    ),
                    None,
                )
                answered = (
                    {m.get("tool_call_id") for m in messages[last_assistant + 1 :]}
                    if last_assistant
                    else set()
                )
                message = messages[last_assistant] if last_assistant else {}
                pending = [
                    c
                    for c in message.get("tool_calls") or []
                    if c["id"] not in answered
                ]
                terminal = (
                    bool(message)
                    and last_assistant == len(messages) - 1
                    and not message.get("tool_calls")
                )
                if not pending and not terminal:
                    if requests == 0 and not (directory / "chat.json").is_file():
                        _write_json_atomic(directory / "chat.json", messages)
                    projection = view.project(
                        messages, lambda data: codex_compact(self, root, data, deadline),
                        lambda event, end, **details: _record_http(
                            event, f"{invocation}:{end}", prefix_end=end, **details
                        ),
                    )
                    remaining_seconds(deadline)
                    response = self._request(projection, tool_specs)
                    requests += 1
                    message = response["message"]
                    messages.append(message)
                    _write_json_atomic(directory / "chat.json", messages)
                    pending = message.get("tool_calls") or []
                calls = message.get("tool_calls") or []
                submission = (
                    calls[0]["function"]
                    if len(calls) == 1
                    and calls[0]["function"]["name"] == "submit_result"
                    and output_schema
                    else None
                )
                if not calls or submission:
                    text = (
                        submission["arguments"]
                        if submission
                        else message.get("content") or ""
                    )
                    if not isinstance(text, str) or not text.strip():
                        raise ValueError("empty model response")
                    _write_text_atomic(directory / "response.txt", text)
                    protection.check(directory)
                    result = TransportSuccess(
                        text=text,
                        invocation_id=invocation,
                        call_name=call_name,
                        exit_code=0,
                        terminal_event_type="response.completed",
                        accepted_output_source="response.submit_result"
                        if submission
                        else "response.message",
                        output_schema_valid=None,
                        attempt_count=1,
                        artifact_dir=directory,
                        authority_evidence={
                            "source": "RESPONSES",
                            "model_requests": requests,
                        },
                    )
                    break
                for call in pending:
                    function = call["function"]
                    try:
                        if function["name"] == "submit_result":
                            raise ValueError(
                                "submit_result must be called alone after artifact tools finish"
                            )
                        if function["name"] not in {
                            t["function"]["name"] for t in tool_specs
                        }:
                            raise ValueError(
                                "tool is not available for this invocation"
                            )
                        args = json.loads(function["arguments"])
                        value = tools.execute(function["name"], args)
                    except (ValueError, OSError, KeyError, TypeError) as exc:
                        value = {"error": str(exc)}
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": call["id"],
                            "content": json.dumps(value, ensure_ascii=False),
                        }
                    )
                    _write_json_atomic(directory / "chat.json", messages)
        except (OSError, ValueError, RuntimeError, KeyError, TypeError) as exc:
            if isinstance(exc, RoleDeadline):
                _record_http(
                    "CHAT_REQUEST_DEADLINE",
                    invocation,
                    failure_stage="role_deadline",
                    elapsed_seconds=time.monotonic() - started,
                )
            key = os.environ.get(self.api_key_env, "")
            error = str(exc).replace(key, "[REDACTED]") if key else str(exc)
            _write_text_atomic(directory / "stderr.txt", error)
            if isinstance(exc, _RequestFailure):
                _write_json_atomic(
                    directory / "provider_error.json", exc.provider_error
                )
            provider_error = exc.provider_error if isinstance(exc, _RequestFailure) else {}
            budget_expired = budget_limited and (
                isinstance(exc, RoleDeadline) or provider_error.get("failure_stage") == "role_deadline"
            )
            transient = isinstance(exc, TimeoutError) or provider_error.get("transient", False)
            result = TransportFailure(
                invocation_id=invocation,
                call_name=call_name,
                error_code=CALL_BUDGET_EXHAUSTED if budget_expired else "RESPONSES_API_ERROR",
                retry_class=RETRY_TRANSIENT if transient and not budget_expired else RETRY_NON_TRANSIENT,
                retryable=False,
                exit_code=None,
                terminal_event_type="response.failed",
                attempt_count=1,
                timed_out=budget_expired,
                diagnostics=({"message": error},),
                artifact_dir=directory,
            )
        finally:
            _request_context.reset(token)
            protection.check(directory)
            append_event(
                root,
                "TRANSPORT_TIMING",
                call_id=ledger_context["call_id"],
                elapsed_seconds=time.monotonic() - started,
                model_requests=requests,
                metadata={"call_id": ledger_context["call_id"], "attempt_index": 1},
            )
        record_transport_attempt_finished(
            root,
            result,
            call_id=ledger_context["call_id"],
            role=ledger_context.get("role", ""),
            stage=ledger_context.get("stage", call_name),
            attempt_index=1,
        )
        return result
