from __future__ import annotations

import fcntl
import json
import os
import re
import tempfile
import threading
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path, PureWindowsPath
from typing import Any

_OWNED_LOCKS: ContextVar[tuple[tuple[int, int, str], ...]] = ContextVar(
    "pace_owned_execution_locks", default=()
)
_EXECUTION_FDS = {}
_EXECUTION_FDS_MUTEX = threading.Lock()


def execution_lock_fds(root: Path) -> tuple[int, ...]:
    """Keep the run locked in owned model children if their Host is killed."""
    with _EXECUTION_FDS_MUTEX:
        fd = _EXECUTION_FDS.get((os.getpid(), str(Path(root).resolve())))
    return (fd,) if fd is not None else ()


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


CURRENT_TURN_REF = "work/state/current_turn.json"


@lru_cache(maxsize=32)
def _turn_settings(path, _stamp, validate):
    value = json.loads(path.read_text(encoding="utf-8"))
    if validate:
        validate(value)
    if not isinstance(value, dict):
        raise ValueError(f"expected configuration object in {path}")
    return value


def turn_settings(path: Path, *, validate=None):
    """Read-only turn configuration. Never cache evidence, task state or missing files."""
    path = path.absolute()
    try:
        info = path.stat()
    except FileNotFoundError:
        return None
    stamp = (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)
    return _turn_settings(path, stamp, validate)


def current_turn(root: Path) -> str:
    path = Path(root) / CURRENT_TURN_REF
    settings = turn_settings(path)
    if settings is None:
        raise FileNotFoundError(path)
    return settings["turn_id"]


def work_ref(root: Path, relative: str = "", *, turn_id: str | None = None) -> str:
    prefix = f"work/{turn_id or current_turn(root)}"
    return f"{prefix}/{relative}" if relative else prefix


def stage_ref(round_index: int = 0, *, workdir: Path, final: bool = False) -> str:
    """Name the Host-selected stage without inferring ownership from a path."""
    name = (
        "finalization"
        if final
        else f"round{round_index}"
        if round_index
        else "orientation"
    )
    return f"{work_ref(workdir)}/{name}"


def stage_directories(root: Path, *, turn_id: str | None = None) -> tuple[Path, ...]:
    turn = Path(root) / work_ref(root, turn_id=turn_id)
    rounds = sorted(
        (
            path
            for path in turn.glob("round*")
            if path.is_dir() and path.name[5:].isdigit()
        ),
        key=lambda path: int(path.name[5:]),
    )
    return tuple(
        path
        for path in (turn / "orientation", *rounds, turn / "finalization")
        if path.is_dir()
    )


def reader_artifact_path(run_dir: Path, output_dir: Path, relative: Path) -> Path:
    """Keep round materials in the run and flatten final writing documents.

    The delivery consumer links these originals from its generated pages rather
    than copying receipts, memory drafts or mathematical files into each round.
    The publisher selects the current paper directory separately for results.
    """
    parts = list(relative.parts)
    for index in range(len(parts) - 2):
        if parts[index] != "work" or re.fullmatch(r"turn\d+", parts[index + 1]) is None:
            continue
        stage = parts[index + 2]
        if re.fullmatch(r"round\d+", stage) and len(parts) > index + 3:
            return Path(run_dir) / relative
        tail = parts[index + 3 :]
        for attempt, part in enumerate(tail[:-1]):
            if re.fullmatch(r"attempt[-_]\d+", part):
                del tail[attempt]
                break
        if stage == "finalization":
            if index == 0 and tail[:3] == ["papers", "paper", "paper"]:
                return Path(run_dir) / relative
            if tail[:2] in (
                ["reports", "outline"],
                ["reports", "report"],
                ["papers", "outline"],
                ["papers", "paper"],
            ):
                group, task = tail[:2]
                tail = tail[2:]
                if group == "reports" and task == "report" and tail == ["outline.md"]:
                    tail = ["report_outline.md"]
                elif (
                    group == "papers"
                    and task == "paper"
                    and tail == ["paper_outline.md"]
                ):
                    tail = ["paper_used_outline.md"]
        elif tail[:2] == ["reports", stage]:
            del tail[:2]
        return Path(output_dir) / Path(*parts[: index + 3], *tail)
    return Path(output_dir) / relative


def artifact_attempt(path: Path) -> Path | None:
    return next(
        (
            parent
            for parent in path.parents
            if re.fullmatch(r"attempt[-_]\d+", parent.name)
        ),
        None,
    )


def path_has_symlink_component(root: Path, path: Path) -> bool:
    """Return whether ``path`` uses a symbolic-link component below ``root``."""

    root_path = Path(root)
    candidate = Path(path)
    try:
        relative = candidate.relative_to(root_path)
    except ValueError:
        return True
    current = root_path
    for part in relative.parts:
        current = current / part
        try:
            if current.is_symlink():
                return True
        except OSError:
            return True
    return False


INDEPENDENT_REVIEW_ROLES = frozenset(
    {"FINDING_VERIFIER", "MATH_VERIFIER_KERNEL", "PROOF_CONTRACT_AUDITOR"}
)


def is_rci_critic_material(ref: str | Path) -> bool:
    """RCI reviews and phase envelopes that can embed them are exploration inputs."""
    path = Path(ref)
    if "rci" not in path.parts:
        return False
    parts = path.parts[path.parts.index("rci") + 1 :]
    return any(
        re.fullmatch(
            r"(?:[0-9]+_(?:candidate_critic|mechanism_critic)"
            r"|(?:raw_seed_critic_(?:math|research)|mechanism_critic)(?:_[0-9]+)?)",
            part,
        )
        for part in parts
    ) or path.name in {
        "completed_phase.json",
        "prompt_assembly.json",
        "scope_reviews.json",
        "research_task_batch.json",
    }


def is_call_path(path: Path) -> bool:
    """Call traces are provenance, never mathematical artifact inputs."""
    return "calls" in path.parts


def is_private_transport_path(path: Path) -> bool:
    """Exclude call traces and private transport files from public handoffs."""
    return is_call_path(path) or path.name.startswith("private_")


def public_ref_path(ref: str, field: str) -> Path:
    """Validate the portable form of a public reference before resolving it."""
    value = ref.strip().replace("\\", "/")
    path = Path(value)
    if (
        not value
        or path.is_absolute()
        or PureWindowsPath(value).drive
        or any(part in {".", ".."} for part in value.split("/"))
        or is_private_transport_path(path)
    ):
        raise ValueError(f"{field} must be a public relative workspace reference: {ref}")
    return path


def public_artifact_path(root: Path, ref: str, field: str) -> Path:
    """Resolve a public input or output without following workspace aliases."""
    path = public_ref_path(ref, field)
    root = root.resolve()
    lexical = root / path
    if path_has_symlink_component(root, lexical):
        raise ValueError(f"{field} must not contain a symlink: {ref}")
    try:
        resolved = lexical.resolve()
        relative = resolved.relative_to(root)
    except (OSError, RuntimeError, ValueError) as exc:
        raise ValueError(f"{field} escapes the run workspace: {ref}") from exc
    if is_private_transport_path(relative):
        raise ValueError(f"{field} points to a private or transport artifact: {ref}")
    return resolved


def write_public_json(root: Path, reference: str, payload: Any, field: str) -> None:
    """Validate the public destination and recheck its parents after creation."""
    path = public_artifact_path(root, reference, field)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path_has_symlink_component(root.resolve(), path):
        raise ValueError(f"{field} must not contain a symlink: {reference}")
    write_json_atomic(path, payload)


def sanitize_id(raw: str) -> str:
    text = raw.strip().replace("\\", "/")
    parts: list[str] = []
    for part in text.split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            raise ValueError("ids must not contain '..'")
        cleaned = re.sub(r"\s+", "_", part)
        cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", cleaned)
        cleaned = re.sub(r"_+", "_", cleaned).strip("._")
        if cleaned:
            parts.append(cleaned)
    return "_".join(parts) or "problem"


@dataclass
class RunWorkspace:
    root: Path
    problem_id: str

    @classmethod
    def create(cls, output_root: Path, problem_id: str) -> "RunWorkspace":
        safe_problem_id = sanitize_id(problem_id)
        root = Path(output_root).expanduser().resolve() / safe_problem_id
        root.mkdir(parents=True, exist_ok=False)
        workspace = cls(root=root, problem_id=safe_problem_id)
        for relative in ("memory", "results/findings", "work/state"):
            workspace.path(relative).mkdir(parents=True)
        workspace.start_turn()
        return workspace

    @property
    def turn_id(self) -> str:
        return current_turn(self.root)

    def work_ref(self, relative: str = "") -> str:
        return work_ref(self.root, relative)

    def start_turn(self) -> str:
        record = self.path(CURRENT_TURN_REF)
        index = int(current_turn(self.root)[4:]) + 1 if record.is_file() else 1
        turn_id = f"turn{index:03d}"
        self.path("work", turn_id).mkdir(exist_ok=False)
        for relative in ("input", "state"):
            self.path("work", turn_id, relative).mkdir()
        from pace.runtime.processes import _process_identity

        self.write_json(
            CURRENT_TURN_REF,
            {
                "turn_id": turn_id,
                "status": "running",
                "host_process": _process_identity(os.getpid()),
                "updated_at": utc_now(),
            },
        )

        self.path("work", turn_id, "events.jsonl").touch()
        return turn_id

    def finish_turn(self, status: str) -> None:
        state = json.loads(self.path(CURRENT_TURN_REF).read_text(encoding="utf-8"))
        state.update(status=status, updated_at=utc_now())
        if status == "running":
            state.pop("interruption_reason", None)
            state.pop("ended_at", None)
        self.write_json(CURRENT_TURN_REF, state)

    @contextmanager
    def execution_lock(self):
        owner = (os.getpid(), threading.get_ident(), str(self.root.resolve()))
        if owner in _OWNED_LOCKS.get():
            yield
            return
        with self.path("work/state/execution.lock").open("a") as stream:
            try:
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise ValueError("This problem already has an active exploration") from exc
            token = None
            try:
                from pace.runtime.processes import assert_no_active_model_processes

                assert_no_active_model_processes(self.root)
                from pace.runtime.processes import _process_identity

                state = json.loads(self.path(CURRENT_TURN_REF).read_text(encoding="utf-8"))
                state.update(host_process=_process_identity(os.getpid()), updated_at=utc_now())
                self.write_json(CURRENT_TURN_REF, state)
                token = _OWNED_LOCKS.set((*_OWNED_LOCKS.get(), owner))
                with _EXECUTION_FDS_MUTEX:
                    _EXECUTION_FDS[(owner[0], owner[2])] = stream.fileno()
                yield
            finally:
                if token is not None:
                    state = json.loads(self.path(CURRENT_TURN_REF).read_text(encoding="utf-8"))
                    if state.get("status") == "running":
                        self.finish_turn("interrupted")
                    _OWNED_LOCKS.reset(token)
                    with _EXECUTION_FDS_MUTEX:
                        _EXECUTION_FDS.pop((owner[0], owner[2]), None)
                fcntl.flock(stream, fcntl.LOCK_UN)

    @classmethod
    def open_existing(cls, root: Path) -> "RunWorkspace":
        """Open a run and reconcile an abandoned Host's execution status."""

        resolved = Path(root).expanduser().resolve()
        if not resolved.is_dir():
            raise ValueError(f"run directory does not exist: {resolved}")
        if not (resolved / work_ref(resolved, "input/problem.md")).is_file():
            raise ValueError(f"run directory is missing problem.md: {resolved}")
        reconcile_run_status(resolved)
        return cls(root=resolved, problem_id=resolved.name)

    def path(self, *parts: str) -> Path:
        return self.root.joinpath(*parts)

    def write_text(self, relative: str, content: str) -> Path:
        target = self.path(*relative.replace("\\", "/").split("/"))
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return target

    def write_text_atomic(self, relative: str, content: str) -> Path:
        target = self.path(*relative.replace("\\", "/").split("/"))
        _write_text_atomic(target, content)
        return target

    def write_json(self, relative: str, payload: Any) -> Path:
        target = self.path(*relative.replace("\\", "/").split("/"))
        _write_json_atomic(target, payload)
        return target


def problem_title(root: Path) -> str:
    """Read the lasting topic from the first turn, including before Orientation."""

    first_input = Path(root) / "work/turn001/input"
    brief = first_input / "problem_brief.md"
    if brief.is_file():
        heading = next(
            (
                line[2:].strip()
                for line in brief.read_text(encoding="utf-8").splitlines()
                if line.startswith("# ")
            ),
            "",
        )
        if heading:
            return heading[:60]
    request = first_input / "request.md"
    if request.is_file():
        first_line = next(
            (
                line.strip().removeprefix("# ").strip()
                for line in request.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ),
            "新研究题目",
        )
        return first_line[:60]
    return "新研究题目"


def list_problems(output_root: Path) -> list[dict]:
    rows = []
    for record in sorted(Path(output_root).glob(f"*/{CURRENT_TURN_REF}")):
        root = record.parents[2]
        state = reconcile_run_status(root)
        rows.append(
            {
                "problem_id": root.name,
                "run_dir": str(root.resolve()),
                **state,
                "title": problem_title(root),
                "report": str(root / work_ref(root, "final_report.json")),
            }
        )
    return rows


def reconcile_run_status(root: Path) -> dict:
    """Repair an abandoned running flag only after exclusive ownership is available."""
    root = Path(root).resolve()
    record = root / CURRENT_TURN_REF
    state = json.loads(record.read_text(encoding="utf-8"))
    if state.get("status") != "running":
        return state
    with (root / "work/state/execution.lock").open("a") as stream:
        try:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return state
        try:
            # Re-read after acquiring the lock, including a newly completed turn.
            state = json.loads(record.read_text(encoding="utf-8"))
            if state.get("status") != "running":
                return state
            from pace.runtime.processes import _process_identity

            saved = state.get("host_process")
            if saved:
                actual = _process_identity(saved["pid"])
                if (
                    actual
                    and not actual["state"].startswith("Z")
                    and actual["started_identity"] == saved["started_identity"]
                ):
                    return state
            # Model children may retain the inherited lock or an older process record.
            from pace.runtime.processes import assert_no_active_model_processes

            try:
                assert_no_active_model_processes(root)
            except ValueError:
                return state
            state.update(
                status="interrupted",
                updated_at=utc_now(),
                interruption_reason="host_exit_unobserved",
                ended_at=None,
            )
            _write_json_atomic(record, state)
            sessions = root / work_ref(root, "state/sessions.json")
            if sessions.is_file():
                rows = json.loads(sessions.read_text(encoding="utf-8"))
                for row in rows:
                    if row.get("status") == "running" and not row.get("ended_at"):
                        row.update(
                            status="end_unobserved",
                            measurement_gap="Host is no longer active; elapsed time and OS exit code are unknown.",
                        )
                _write_json_atomic(sessions, rows)
            return state
        finally:
            fcntl.flock(stream, fcntl.LOCK_UN)


def write_json_atomic(path: Path, payload: Any) -> None:
    """Replace a JSON file in one operation after encoding it as UTF-8."""
    write_text_atomic(path, json.dumps(payload, ensure_ascii=False, indent=2) + "\n")


def write_text_atomic(path: Path, content: str) -> None:
    """Replace a UTF-8 file after its new contents have been written."""
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(dir=path.parent, prefix=path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(str(content or ""))
        os.replace(temporary, path)
    except BaseException:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


_write_json_atomic = write_json_atomic
_write_text_atomic = write_text_atomic
