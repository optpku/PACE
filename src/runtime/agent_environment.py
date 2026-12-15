"""Turn-owned role homes and explicitly owned native conversations."""

from __future__ import annotations

import json
import os
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from pace.artifacts.workspace import (
    _write_json_atomic,
    _write_text_atomic,
    current_turn,
)

_ROLE_PATHS = {
    "GLOBAL_RESEARCH_DIRECTOR": "director",
    "DIRECTOR_LED_FRAMER": "framer",
    "SURVEY": "survey",
    "PLANNER": "planner",
    "RESEARCH": "research",
    "FINDING_VERIFIER": "finding_verifier",
    "PROBLEM_ORIENTATION_EXTRACTOR": "orientation/extractor",
    "PROBLEM_RESEARCH_DECISION": "orientation/assessment",
    "WHOLE_PROVER": "prover/prover",
    "PROOF_CONTRACT_AUDITOR": "prover/auditor",
    "MATH_VERIFIER_KERNEL": "prover/kernel",
    "RESEARCH_REPORT_OUTLINE": "writing/report_outline",
    "RESEARCH_REPORT_WRITER": "writing/report_writer",
    "THEORY_PAPER_OUTLINE": "writing/paper_outline",
    "THEORY_PAPER_WRITER": "writing/paper_writer",
    "RESEARCH_REPORTER": "reporter",
    "WEB_REPORTER": "writing/web_reporter",
    "RCI_CONJECTURE_EXPLORER": "rci/conjecture_explorer",
    "RCI_MECHANISM_EXPLORER": "rci/mechanism_explorer",
    "RCI_CANDIDATE_CRITIC": "rci/candidate_critic",
    "RCI_MECHANISM_CRITIC": "rci/mechanism_critic",
    "RCI_BLIND_PROVER_PROBE": "rci/blind_prover_probe",
    "RCI_REFUTE_PROVER_PROBE": "rci/refute_prover_probe",
}
DIRECTOR_ROLE = "GLOBAL_RESEARCH_DIRECTOR"
_PARALLEL_SLOT: ContextVar[int | None] = ContextVar("pace_parallel_slot", default=None)


@contextmanager
def parallel_role_slot(round_index: int):
    token = _PARALLEL_SLOT.set(round_index)
    try:
        yield
    finally:
        _PARALLEL_SLOT.reset(token)


def in_parallel_role_slot() -> bool:
    return _PARALLEL_SLOT.get() is not None


def _role_template(
    workdir: Path, role: str, *, environment_root: Path | None = None
) -> Path | None:
    definition = _ROLE_PATHS.get(role.upper())
    if definition is None:
        return None
    root = Path(workdir).resolve()
    environment_root = environment_root or Path(
        os.environ.get("PACE_CODEX_ENV_ROOT", root.parent / ".nl-proof-acp")
    )
    return environment_root / "runs" / root.name / current_turn(root) / definition


def role_home(
    workdir: Path, role: str, *, environment_root: Path | None = None
) -> Path | None:
    """Keep each parallel reservation in its own native configuration home."""
    base = _role_template(workdir, role, environment_root=environment_root)
    slot = _PARALLEL_SLOT.get()
    if base is not None and slot is not None and role.upper() != DIRECTOR_ROLE:
        return base / f"slot-{slot:04d}"
    return base


def prepare_role_environment(workdir: Path, role: str, *, instructions: str) -> None:
    """Persist caller-composed instructions; runtime does not select role policy."""
    home = role_home(workdir, role)
    if home is None:
        raise ValueError(f"unknown agent role: {role}")
    path = home / "AGENTS.md"
    if not path.is_file() or path.read_text(encoding="utf-8") != instructions:
        _write_text_atomic(path, instructions)


def director_thread(home: Path) -> str:
    path = home / "session.json"
    return (
        json.loads(path.read_text(encoding="utf-8"))["thread_id"]
        if path.is_file()
        else ""
    )


def archive_director_session(home: Path) -> bool:
    """Retire the current native thread while retaining its original receipt."""
    path = home / "session.json"
    if not path.is_file():
        return False
    path.replace(home / f"session.context-overflow.{uuid4().hex}.json")
    return True


def recover_director_session(workdir: Path, home: Path) -> bool:
    """Discard an overflowed thread from a previous Host invocation."""
    from pace.artifacts.events import read_events

    path = home / "session.json"
    if not path.is_file():
        return False
    for event in reversed(read_events(workdir)):
        if (
            event["event_kind"] == "TRANSPORT_ATTEMPT_FINISHED"
            and str(event.get("role", "")).upper() == DIRECTOR_ROLE
        ):
            # A newer thread may have started without a terminal event yet.
            return (
                event.get("error_code") == "context_overflow"
                and path.stat().st_mtime <= datetime.fromisoformat(event["timestamp"]).timestamp()
                and archive_director_session(home)
            )
    return False


def resumed_call(workdir: Path, record: dict) -> dict | None:
    """Read the caller-selected conversation, bound to the same task and role."""
    ref = record.get("resume_from_call_ref")
    if not ref:
        return None
    previous = json.loads((workdir / ref).read_text(encoding="utf-8"))
    for key in ("role", "task_id", "stage_ref"):
        if previous[key] != record[key]:
            raise ValueError(f"session continuation changed {key}")
    if previous["agent_home"] != record["agent_home"]:
        template = _role_template(workdir, record["role"])
        if (
            in_parallel_role_slot()
            and template is not None
            and previous["agent_home"] == str(template)
            and record["agent_home"] == str(role_home(workdir, record["role"]))
        ):
            # Older batch reservations shared the role template's session.
            # Continue from saved artifacts in this slot's own native thread.
            return None
        raise ValueError("session continuation changed agent_home")
    return previous


def native_thread(workdir: Path, record_path: Path) -> str:
    record = json.loads(record_path.read_text(encoding="utf-8"))
    if record["role"].upper() == DIRECTOR_ROLE:
        return director_thread(Path(record["agent_home"]))
    # An internal retry continues this logical call, never the role's last call.
    while not record["thread_id"]:
        record = resumed_call(workdir, record)
        if record is None:
            return ""
    return record["thread_id"]


def record_native_session(
    *,
    home: Path,
    role: str,
    stdout_path: Path,
    record_path: Path,
    expected_thread_id: str = "",
) -> None:
    """Persist the native ID even when an invocation times out or is interrupted."""
    for line in stdout_path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("type") != "thread.started":
            continue
        thread_id = event["thread_id"]
        if expected_thread_id and thread_id != expected_thread_id:
            raise ValueError("resumed a different native session")
        if role.upper() == DIRECTOR_ROLE:
            _write_json_atomic(home / "session.json", {"thread_id": thread_id})
        record = json.loads(record_path.read_text(encoding="utf-8"))
        record.update(thread_id=thread_id)
        _write_json_atomic(record_path, record)
        return


def call_environment(workdir: Path, role: str, metadata: dict | None = None) -> dict:
    """Bind the native home, retaining an explicit caller-owned display environment."""
    values = dict(metadata or {})
    if not values.get("agent_home"):
        home = role_home(workdir, role)
        if home is not None and in_parallel_role_slot():
            instructions = home / "AGENTS.md"
            template = _role_template(workdir, role)
            if template is not None and home != template and not instructions.is_file():
                _write_text_atomic(instructions, (template / "AGENTS.md").read_text(encoding="utf-8"))
        values["agent_home"] = str(home) if home else ""
    return values
