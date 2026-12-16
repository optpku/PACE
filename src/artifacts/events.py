from __future__ import annotations

import fcntl
import json
import logging
import os
import threading
import time
import uuid
from bisect import bisect_right
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from pace.artifacts.workspace import _write_json_atomic, stage_ref, utc_now, work_ref

logger = logging.getLogger(__name__)
MODEL_REPRESENTATION_RETRY_CLASS = "MODEL_REPRESENTATION"
TERMINAL_OUTCOMES = {
    "SUCCEEDED",
    "REPRESENTATION_FAILED",
    "DOMAIN_REJECTED",
    "INTERFACE_FAILED",
    "ABORTED_BY_DEPENDENCY",
    "ABORTED_BY_USER",
}
_READ_CACHE: dict[str, dict[str, Any]] = {}
_READ_CACHE_LOCK = threading.RLock()
_event_listener: Callable[[Path, str, dict[str, Any]], None] | None = None


@contextmanager
def listen_events(listener: Callable[[Path, str, dict[str, Any]], None]) -> Iterator[None]:
    """Observe committed events for this CLI invocation, including worker threads."""
    global _event_listener
    previous = _event_listener
    _event_listener = listener
    try:
        yield
    finally:
        _event_listener = previous


def append_event(workdir: Path, event_kind: str, **fields: Any) -> dict[str, Any]:
    """Serialize writers across threads/processes and assign one delivery cursor."""
    path = Path(workdir) / work_ref(workdir, "events.jsonl")
    path.parent.mkdir(parents=True, exist_ok=True)
    event_id = str(fields.pop("event_id", "") or "EV-" + uuid.uuid4().hex)
    key = str(
        fields.pop("idempotency_key", "")
        or (_idempotency_key(event_kind, fields) if fields.get("call_id") else event_id)
    )
    with path.open("a+b") as stream:
        fcntl.flock(stream, fcntl.LOCK_EX)
        journal = _journal(stream)
        rows, keys, offset = journal["rows"], journal["keys"], journal["offset"]
        # The last write may have stopped inside a UTF-8 character.
        if stream.tell() != offset:
            stream.truncate(offset)
        if key in keys:
            return dict(rows[keys[key]])
        event = {
            "event_id": event_id,
            "sequence": rows[-1]["sequence"] + 1 if rows else 1,
            "event_kind": str(event_kind),
            "timestamp": utc_now(),
            "idempotency_key": key,
            **fields,
        }
        stream.write((json.dumps(event, ensure_ascii=False) + "\n").encode("utf-8"))
        stream.flush()
    # Notify after releasing the journal lock; observers may read committed rows.
    listener = _event_listener
    if listener is not None:
        try:
            listener(Path(workdir), path.parent.name, event)
        except Exception:
            logger.warning("Committed event notification failed", exc_info=True)
    return event


def _journal(stream):
    """Read only complete new records while the caller holds the journal lock."""
    key = str(Path(stream.name).absolute())
    stat = os.fstat(stream.fileno())
    identity = (stat.st_dev, stat.st_ino)
    with _READ_CACHE_LOCK:
        saved = _READ_CACHE.pop(key, None)
        if (not saved or saved["identity"] != identity or saved["size"] > stat.st_size
                or (saved["size"] == stat.st_size and saved["mtime"] != stat.st_mtime_ns)):
            saved = {"identity": identity, "rows": [], "keys": {}, "kinds": {}, "offset": 0}
        rows, keys = saved["rows"], saved["keys"]
        stream.seek(saved["offset"])
        tail = stream.read()
        complete = tail[:tail.rfind(b"\n") + 1]
        added = [json.loads(line) for line in complete.split(b"\n") if line.strip()]
        for row in added:
            if "idempotency_key" in row:
                keys.setdefault(row["idempotency_key"], len(rows))
            rows.append(row)
            saved["kinds"].setdefault(row["event_kind"], []).append(row)
        saved.update(size=stat.st_size, mtime=stat.st_mtime_ns, offset=saved["offset"] + len(complete))
        if len(_READ_CACHE) >= 32:
            _READ_CACHE.pop(next(iter(_READ_CACHE)))
        _READ_CACHE[key] = saved
        return saved


def read_events(workdir: Path, after: int = 0, *, turn_id: str | None = None,
                kind: str | None = None) -> list[dict[str, Any]]:
    """Read the committed suffix without exposing the journal's sequence or deduplication keys."""
    path = Path(workdir) / work_ref(workdir, "events.jsonl", turn_id=turn_id)
    try:
        with path.open("rb") as stream:
            fcntl.flock(stream, fcntl.LOCK_SH)
            journal = _journal(stream)
            rows = journal["rows"] if kind is None else journal["kinds"].get(kind, ())
            start = bisect_right(rows, after, key=lambda row: row["sequence"]) if after else 0
            return [row.copy() for row in rows[start:]]
    except FileNotFoundError:
        return []


def recent_calls(root, role, call_name=None):
    """Newest first. Each owner checks its own task and receipt bindings before reuse."""
    for event in reversed(read_events(root, kind="SEMANTIC_CALL_STARTED")):
        if event.get("role") == role and (call_name is None or event.get("call_name") == call_name):
            yield event


@contextmanager
def profile_span(workdir: Path, name: str, *, enabled: bool) -> Iterator[None]:
    if not enabled:
        yield
        return
    start = time.perf_counter()
    try:
        yield
    finally:
        try:
            append_event(
                workdir, "PROFILE_SPAN", name=name,
                elapsed_seconds=round(time.perf_counter() - start, 6),
                timestamp_utc=utc_now(), iteration=None, metadata={},
            )
        except Exception:
            # A failed timing write must preserve the original result or interruption.
            logger.warning("Could not persist profiling event", exc_info=True)


def publish_progress(
    workdir: Path | None,
    *,
    task_id: str,
    stage: str,
    status: str,
    round_index: int = 0,
    parent_task_id: str = "",
    notice: str = "",
    final: bool = False,
    task_count: int = 0,
    artifact_refs=(),
    publication_refs=None,
    final_report: dict | None = None,
    final_report_ref: str = "",
    execution_mode: str = "",
    mode_source: str = "",
    mode_reason: str = "",
    proof_loops_used: int = 0,
    max_proof_loops: int = 0,
) -> None:
    """Persist a task transition; finalization ownership is separate from termination."""
    if workdir is None:
        return
    root = Path(workdir)
    terminal = (
        final_report is not None
        or bool(final_report_ref)
        or status in {"cancelled", "stopped"}
    )
    fields = dict(
        task_id=task_id,
        parent_task_id=parent_task_id,
        stage=stage,
        stage_ref=stage_ref(round_index, final=final or terminal, workdir=root),
        round_index=round_index,
        status=status,
        notice=notice,
        task_count=task_count,
        artifact_refs=list(artifact_refs),
        publication_refs=dict(publication_refs or {}),
        final_report_ref=final_report_ref
        or (work_ref(root, "final_report.json") if final_report is not None else ""),
        terminal=terminal,
        execution_mode=execution_mode,
        mode_source=mode_source,
        mode_reason=mode_reason,
        proof_loops_used=proof_loops_used,
        max_proof_loops=max_proof_loops,
    )
    previous = None
    count = 0
    for row in read_events(root, kind="PROGRESS"):
        if row["task_id"] == task_id and row["status"] == status:
            previous = row
            count += 1
    if previous and all(previous.get(key) == value for key, value in fields.items()):
        return
    append_event(root, "PROGRESS", idempotency_key=f"progress:{task_id}:{status}:{count}", **fields)


def summarize_calls(events: Any) -> dict[str, Any]:
    rows = [
        row
        for row in (events if isinstance(events, list) else [])
        if isinstance(row, dict)
    ]
    started_rows: dict[str, dict[str, Any]] = {}
    terminal_rows: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        call_id = str(row.get("call_id") or "")
        if not call_id:
            continue
        if row.get("event_kind") == "SEMANTIC_CALL_STARTED":
            started_rows.setdefault(call_id, row)
            continue
        if row.get("event_kind") in {
            "SEMANTIC_CALL_SUCCEEDED",
            "SEMANTIC_CALL_FAILED",
            "SEMANTIC_CALL_ABORTED",
        } and not bool(row.get("suppressed")):
            terminal_rows.setdefault(call_id, []).append(row)

    call_states: dict[str, dict[str, Any]] = {}
    counts = {outcome: 0 for outcome in TERMINAL_OUTCOMES}
    dangling_call_ids: list[str] = []
    multi_terminal_call_ids: list[str] = []
    for call_id, started in started_rows.items():
        terminals = terminal_rows.get(call_id, [])
        if not terminals:
            state = "STARTED"
            dangling_call_ids.append(call_id)
        elif len(terminals) > 1:
            state = "HOST_CLASSIFICATION_CONFLICT"
            multi_terminal_call_ids.append(call_id)
        else:
            state = _terminal_outcome(terminals[0])
            counts[state] += 1
        call_states[call_id] = {
            "call_id": call_id,
            "role": str(started.get("role") or ""),
            "stage": str(started.get("stage") or ""),
            "state": state,
            "terminal_event_ids": [str(row.get("event_id") or "") for row in terminals],
        }

    unbound_terminal_call_ids = sorted(set(terminal_rows).difference(started_rows))
    succeeded = counts["SUCCEEDED"]
    representation_failed = counts["REPRESENTATION_FAILED"]
    domain_rejected = counts["DOMAIN_REJECTED"]
    interface_failed = counts["INTERFACE_FAILED"]
    aborted = counts["ABORTED_BY_DEPENDENCY"] + counts["ABORTED_BY_USER"]
    suppressed = {
        str(row.get("call_id") or row.get("event_id") or "")
        for row in rows
        if row.get("event_kind") == "CALL_SUPPRESSED_BY_CIRCUIT"
    }
    invocations = set()
    attempts = set()
    for row in rows:
        invocation = str(row.get("invocation_id") or "")
        if row.get("event_kind") == "TRANSPORT_ATTEMPT_FINISHED" and invocation:
            invocations.add(invocation)
            index = int(row.get("attempt_index") or 0)
            if index > 0:
                attempts.add((invocation, index))
    warnings = [row for row in rows if row.get("event_kind") == "TRANSPORT_WARNING_OBSERVED"]
    recovered = {
        str(row.get("invocation_id") or row.get("event_id") or "")
        for row in rows
        if row.get("event_kind") == "TRANSPORT_RECOVERED"
    }
    recovered_representation_call_ids = sorted(
        {
            str(row.get("call_id") or "")
            for row in rows
            if row.get("event_kind") == "RECOVERED_REPRESENTATION_FAILURE"
            and str(row.get("call_id") or "")
        }
    )
    explicit_conflicts = [
        row for row in rows if row.get("event_kind") == "HOST_CLASSIFICATION_CONFLICT"
    ]
    semantic_failures = representation_failed + domain_rejected + interface_failed
    conflict_count = len(explicit_conflicts) + len(multi_terminal_call_ids)
    equation_valid = len(started_rows) == (
        succeeded
        + semantic_failures
        + aborted
        + len(dangling_call_ids)
        + len(multi_terminal_call_ids)
    )
    return {
        "semantic_call_count": len(started_rows),
        "semantic_success_count": succeeded,
        "semantic_failure_count": semantic_failures,
        "semantic_aborted_count": aborted,
        "user_interrupted_call_count": counts["ABORTED_BY_USER"],
        "transport_invocation_count": len(invocations),
        "transport_attempt_count": len(attempts),
        "interface_event_count": interface_failed,
        "transport_interface_event_count": interface_failed,
        "suppressed_call_count": len(suppressed),
        "transport_warning_count": len(warnings),
        "recovered_transport_warning_count": len(recovered),
        "recovered_representation_failure_count": len(recovered_representation_call_ids),
        "recovered_representation_call_ids": recovered_representation_call_ids,
        "classification_conflict_count": conflict_count,
        "representation_failure_count": representation_failed,
        "domain_rejection_count": domain_rejected,
        "dangling_call_count": len(dangling_call_ids),
        "dangling_call_ids": dangling_call_ids,
        "multi_terminal_call_count": len(multi_terminal_call_ids),
        "multi_terminal_call_ids": multi_terminal_call_ids,
        "unbound_terminal_call_ids": unbound_terminal_call_ids,
        "summary_equation_valid": equation_valid,
        "call_states": call_states,
        "event_count": len(rows),
    }


def write_call_summary(workdir: Path) -> None:
    root = Path(workdir)
    events = read_events(root)
    summary = {
        **summarize_calls(events),
        "event_position": str(events[-1].get("event_id") or "") if events else "",
    }
    folder = root / work_ref(workdir, "state")
    _write_json_atomic(folder / "call_summary.json", summary)
    conflicts = ("dangling_call_ids", "multi_terminal_call_ids",
                 "unbound_terminal_call_ids", "classification_conflict_count")
    valid = summary["summary_equation_valid"] and not any(summary[key] for key in conflicts)
    _write_json_atomic(folder / "call_consistency.json", {
        "status": "PASS" if valid else "FAIL",
        **{key: summary[key] for key in ("event_position", "summary_equation_valid", *conflicts)},
    })


def _terminal_outcome(row: dict[str, Any]) -> str:
    explicit = str(row.get("terminal_outcome") or "").upper()
    if explicit in TERMINAL_OUTCOMES:
        return explicit
    kind = str(row.get("event_kind") or "")
    if kind == "SEMANTIC_CALL_SUCCEEDED":
        return "SUCCEEDED"
    if kind == "SEMANTIC_CALL_ABORTED":
        return "ABORTED_BY_DEPENDENCY"
    failure_class = str(row.get("failure_class") or "").upper()
    retry_class = str(row.get("retry_class") or "").upper()
    if (
        failure_class in {"REPRESENTATION", "REPRESENTATION_FAILED"}
        or retry_class == MODEL_REPRESENTATION_RETRY_CLASS
    ):
        return "REPRESENTATION_FAILED"
    if failure_class in {"DOMAIN", "DOMAIN_REJECTED"}:
        return "DOMAIN_REJECTED"
    if failure_class in {"ABORTED", "ABORTED_BY_DEPENDENCY"}:
        return "ABORTED_BY_DEPENDENCY"
    return "INTERFACE_FAILED"


def record_transport_attempt_started(
    workdir: Path,
    *,
    call_id: str,
    call_name: str,
    role: str,
    stage: str,
    invocation_id: str,
    attempt_index: int,
    artifact_dir: Path | None = None,
) -> None:
    append_event(
        workdir,
        "TRANSPORT_ATTEMPT_STARTED",
        call_id=call_id,
        call_name=call_name,
        role=role,
        stage=stage,
        invocation_id=invocation_id,
        attempt_index=int(attempt_index),
        status="STARTED",
        suppressed=False,
        artifact_refs=_transport_result_ref(workdir, artifact_dir),
    )


def record_transport_attempt_finished(
    workdir: Path,
    result: Any,
    *,
    call_id: str,
    role: str,
    stage: str,
    attempt_index: int,
) -> None:
    invocation_id = str(getattr(result, "invocation_id", "") or "")
    status = (
        "ABORTED"
        if getattr(result, "error_code", "") == "interrupted"
        else "FAILED"
        if hasattr(result, "error_code")
        else "SUCCESS"
    )
    common = dict(
        call_id=call_id, call_name=str(getattr(result, "call_name", "") or ""),
        role=role, stage=stage, invocation_id=invocation_id,
        artifact_refs=_transport_result_ref(workdir, getattr(result, "artifact_dir", None)),
    )
    terminal = str(getattr(result, "terminal_event_type", "") or "")
    append_event(
        workdir, "TRANSPORT_ATTEMPT_FINISHED", **common,
        attempt_index=int(attempt_index), status=status, terminal_event_type=terminal,
        error_code=str(getattr(result, "error_code", "") or ""),
        retry_class=str(getattr(result, "retry_class", "NONE") or "NONE"),
        retryable=bool(getattr(result, "retryable", False)),
        suppressed=bool(getattr(result, "suppressed", False)),
    )
    warnings = tuple(getattr(result, "warnings", ()) or ())
    for index, warning in enumerate(warnings, start=1):
        append_event(
            workdir, "TRANSPORT_WARNING_OBSERVED", **common, warning_index=index,
            warning=dict(warning) if isinstance(warning, dict) else {"message": str(warning)},
            authority_evidence=dict(getattr(result, "authority_evidence", {}) or {}),
        )
    if warnings and status == "SUCCESS":
        append_event(
            workdir, "TRANSPORT_RECOVERED", **common,
            warning_count=len(warnings), terminal_event_type=terminal,
            output_schema_valid=getattr(result, "output_schema_valid", None),
        )


def _transport_result_ref(workdir: Path, artifact_dir: Any) -> dict[str, str]:
    if not artifact_dir:
        return {"transport_result": ""}
    path = Path(artifact_dir) / "transport_result.json"
    try:
        relative = str(path.relative_to(Path(workdir)))
    except ValueError:
        relative = str(path)
    return {"transport_result": relative}


def _idempotency_key(event_kind: str, fields: dict[str, Any]) -> str:
    call_id = str(fields.get("call_id") or "")
    invocation_id = str(fields.get("invocation_id") or "")
    attempt_index = int(fields.get("attempt_index") or 0)
    suffix = ""
    if event_kind == "TRANSPORT_WARNING_OBSERVED":
        suffix = f":warning:{int(fields.get('warning_index') or 0)}"
    return f"{call_id}:{event_kind}:{invocation_id}:{attempt_index}{suffix}"
