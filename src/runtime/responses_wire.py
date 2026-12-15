"""Translate the local replay journal to stateless Responses API items and SSE."""

from __future__ import annotations

import json

from pace.runtime.chat_http import HTTPAttemptError


_TRANSIENT_FAILURE_CODES = {
    "server_error", "rate_limit_exceeded", "timeout", "overloaded",
    "service_unavailable", "internal_error",
    "upstream_error", "upstream_stream_read_error", "api_error", "bad_gateway", "gateway_timeout",
    "temporarily_unavailable", "overloaded_error", "connection_error",
    "connection_reset", "request_timeout",
}
_AMBIGUOUS_FAILURE_CODES = {"", "unknown", "unknown_error"}
_PERMANENT_FAILURE_TYPES = {
    "invalid_request_error", "invalid_request", "invalid_argument", "bad_request",
    "authentication_error", "authorization_error", "permission_error", "permission_denied",
    "content_filter", "content_policy_violation", "refusal", "insufficient_quota",
}


def payload(model, effort, messages, tools):
    items = []
    for msg in messages:
        role = msg["role"]
        if role == "tool":
            items.append({"type": "function_call_output", "call_id": msg["tool_call_id"],
                          "output": msg["content"]})
        elif role == "assistant" and msg.get("response_items"):
            # Replay opaque reasoning and preserve interleaved calls and message phases.
            # Some gateways add an output-only `synthetic` marker to messages.
            # Replaying it causes a deterministic input validation error. Filter
            # that extension on the wire, leaving the saved response untouched.
            items.extend({k: v for k, v in item.items() if k != "synthetic"}
                         if item.get("type") == "message" else item
                         for item in msg["response_items"])
        else:
            if msg.get("content"):
                items.append({"role": role, "content": msg["content"]})
            for call in msg.get("tool_calls") or ():
                items.append({"type": "function_call", "call_id": call["id"],
                              "name": call["function"]["name"], "arguments": call["function"]["arguments"]})
    data = {"model": model, "input": items, "stream": True, "store": False,
            "include": ["reasoning.encrypted_content"]}
    if effort != "none":
        data["reasoning"] = {"effort": effort}
    if tools:
        data["tools"] = [{"type": "function", **t["function"], "strict": False} for t in tools]
    return data


def _events(chunks):
    # Buffer only an unfinished event, including split UTF-8 characters and CRLF.
    pending = bytearray()
    lines = []
    for block in chunks:
        pending.extend(block)
        parts = pending.split(b"\n")
        pending = parts.pop()
        for raw in parts:
            line = raw.rstrip(b"\r")
            if line.startswith(b"data:"):
                lines.append(line[5:].lstrip())
            elif not line and lines:
                yield b"\n".join(lines)
                lines.clear()
        if len(pending) + sum(map(len, lines)) > 32 * 1024**2:
            raise HTTPAttemptError("Responses event exceeded size limit", False)
    if pending.startswith(b"data:"):
        lines.append(pending[5:].lstrip())
    if lines:
        yield b"\n".join(lines)


def _message(output):
    calls, text, replay = [], [], []
    for item in output:
        kind = item["type"]
        if item.get("status", "completed") != "completed":
            raise HTTPAttemptError("unfinished Responses output item", True)
        if kind == "reasoning":
            if item.get("encrypted_content"):
                replay.append(item)
        elif kind == "function_call":
            call_id, name, args = item["call_id"], item["name"], item["arguments"]
            if (not call_id or not name or not isinstance(args, str)
                    or any(c["id"] == call_id for c in calls)):
                raise HTTPAttemptError("invalid or duplicate function call", False)
            calls.append({"id": call_id, "type": "function", "function": {"name": name, "arguments": args}})
            replay.append(item)
        elif kind == "message":
            for part in item["content"]:
                if part["type"] == "refusal":
                    raise HTTPAttemptError("Responses request refused", False)
                if part["type"] == "output_text":
                    text.append(part["text"])
            replay.append(item)
        else:
            raise HTTPAttemptError("unsupported Responses output item", False)
    if not calls and not "".join(text).strip():
        raise HTTPAttemptError("empty Responses output", True)
    return {"role": "assistant", "content": "".join(text) or None, "tool_calls": calls,
            "response_items": replay}


def read_stream(chunks):
    items = {}
    try:
        for raw in _events(chunks):
            if raw == b"[DONE]":
                break
            event = json.loads(raw)
            kind = event["type"]
            index = event.get("output_index", 0)
            if kind in {"error", "response.failed", "response.incomplete"}:
                failure = event.get("response") or event
                cause = failure.get("error") or failure.get("incomplete_details")
                if not isinstance(cause, dict):
                    # The envelope's type describes a response, not an error.
                    # Some gateways put only a code/message on that envelope.
                    cause = {k: failure[k] for k in ("code", "reason", "message") if k in failure}
                code = str(cause.get("code") or cause.get("reason") or "").strip().lower()
                error_type = str(cause.get("type") or "").strip().lower()
                # Some gateways terminate an HTTP 200 stream without an error
                # code. Replay the saved request within the existing retry budget.
                ambiguous_failure = (
                    kind in {"error", "response.failed"}
                    and code in _AMBIGUOUS_FAILURE_CODES
                    and error_type not in _PERMANENT_FAILURE_TYPES
                )
                transient = (
                    kind != "response.incomplete" and error_type not in _PERMANENT_FAILURE_TYPES
                    and (code in _TRANSIENT_FAILURE_CODES or ambiguous_failure)
                )
                reason = code or error_type or "unspecified_failure"
                details = {"event_type": kind, "error": {
                    k: str(cause[k])[:1500] for k in ("code", "reason", "type", "message", "param")
                    if cause.get(k) is not None
                }}
                raise HTTPAttemptError(
                    f"Responses stream {kind} ({reason})", transient,
                    body=json.dumps(details, ensure_ascii=False),
                    retry_reason="responses_stream_failed" if transient else "",
                )
            if kind in {"response.output_item.added", "response.output_item.done"}:
                items[index] = event["item"]
            elif kind in {"response.function_call_arguments.delta", "response.function_call_arguments.done"}:
                if index in items:
                    item = items[index]
                    item["arguments"] = (event["arguments"] if kind.endswith(".done")
                                         else item.get("arguments", "") + event["delta"])
            elif kind in {"response.output_text.delta", "response.output_text.done"}:
                item = items.setdefault(index, {"type": "message", "role": "assistant", "content": []})
                content = item["content"]
                part = event.get("content_index", 0)
                if part == len(content):
                    content.append({"type": "output_text", "text": ""})
                content[part]["text"] = (event["text"] if kind.endswith(".done")
                                        else content[part]["text"] + event["delta"])
            elif kind == "response.completed":
                response = event["response"]
                if response.get("status", "completed") != "completed" or response.get("error"):
                    raise HTTPAttemptError("Responses completion was not successful", False)
                output = response.get("output") or [items[i] for i in sorted(items)]
                return {"message": _message(output), "usage": response.get("usage") or {},
                        "response_id": response.get("id", "")}
    except (ValueError, KeyError, TypeError, IndexError, AttributeError) as exc:
        raise HTTPAttemptError("malformed Responses stream", True) from exc
    raise HTTPAttemptError("Responses stream ended before response.completed", True)
