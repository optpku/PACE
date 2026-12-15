from __future__ import annotations

import errno
import json
import logging
import os
import random
import re
import subprocess
import tempfile
import time
import uuid
from collections.abc import Iterable
from contextlib import ExitStack, nullcontext
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Protocol, TextIO, Union

from pace.artifacts.calls import (
    attempt_directory,
    call_directory,
    finish_call,
)
from pace.artifacts.events import (
    append_event,
    initialize_events,
    read_events,
    record_transport_attempt_finished,
    record_transport_attempt_started,
    write_call_summary,
)
from pace.artifacts.workspace import (
    INDEPENDENT_REVIEW_ROLES,
    _write_json_atomic,
    _write_text_atomic,
    work_ref,
)
from pace.runtime.codex_config import (
    isolated_codex_args,
    isolated_codex_environment,
    retry_codex_args,
)
from pace.runtime.json_values import decode_structured_fields, load_model_json, unwrap_json_response
from pace.runtime.processes import run_owned_process
from pace.runtime.landlock_exec import SETUP_FAILED as ROLE_SANDBOX_SETUP_FAILED
from pace.runtime.role_isolation import BLIND_PROBE_ROLES, ISOLATED_ROLES, RoleView, readable_role_ref
from pace.runtime.schema import validate_json_instance

RETRY_DETERMINISTIC_HOST = "DETERMINISTIC_HOST_CONTRACT"
RETRY_CONFIGURATION = "NON_RETRYABLE_CONFIGURATION"
RETRY_TRANSIENT = "TRANSIENT_EXECUTION"
RETRY_NON_TRANSIENT = "NON_RETRYABLE_TRANSPORT"
RETRY_MODEL_REPRESENTATION = "MODEL_REPRESENTATION"
CALL_BUDGET_EXHAUSTED = "call_budget_exhausted"
MAX_TRANSPORT_RETRIES = 2
RETRY_BACKOFF_BASE_SECONDS = 5.0
RETRY_BACKOFF_MAX_SECONDS = 60.0
logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class TransportSuccess:
    text: str
    invocation_id: str
    call_name: str
    exit_code: int | None
    terminal_event_type: str
    accepted_output_source: str
    output_schema_valid: bool | None
    attempt_count: int
    artifact_dir: Path
    warnings: tuple[dict[str, Any], ...] = ()
    authority_evidence: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class TransportFailure:
    invocation_id: str
    call_name: str
    error_code: str
    retry_class: str
    retryable: bool
    exit_code: int | None
    terminal_event_type: str
    attempt_count: int
    diagnostics: tuple[dict[str, Any], ...]
    artifact_dir: Path
    timed_out: bool = False
    failure_id: str = ""
    root_failure_id: str = ""
    fatal_scope: str = ""
    suppressed: bool = False
    output_schema_valid: bool | None = None
    warnings: tuple[dict[str, Any], ...] = ()
    authority_evidence: dict[str, Any] = field(default_factory=dict)
    # Rejected current output is diagnostic input for semantic JSON correction.
    text: str = ""


TransportResult = Union[TransportSuccess, TransportFailure]


@dataclass(frozen=True)
class CodexEventTimeline:
    final_terminal_kind: str
    final_terminal_index: int | None
    final_terminal_event: dict[str, Any]
    assistant_message: str
    recoverable_error_events: tuple[dict[str, Any], ...]
    terminal_failure_events: tuple[dict[str, Any], ...]
    usage: dict[str, int]
    invalid_jsonl_line_count: int = 0

    @property
    def terminal_success(self) -> bool:
        return self.final_terminal_kind == "SUCCESS"

    @property
    def terminal_error(self) -> bool:
        return self.final_terminal_kind == "FAILURE"

    @property
    def terminal_event_type(self) -> str:
        return str(self.final_terminal_event.get("type") or "")

    @property
    def error_code(self) -> str:
        return (
            _error_from_event(self.final_terminal_event)[0]
            if self.terminal_error
            else ""
        )

    def to_json(self) -> dict[str, Any]:
        return {
            "final_terminal_kind": self.final_terminal_kind,
            "final_terminal_index": self.final_terminal_index,
            "final_terminal_event": self.final_terminal_event,
            "assistant_message_present": bool(self.assistant_message),
            "recoverable_error_events": list(self.recoverable_error_events),
            "terminal_failure_events": list(self.terminal_failure_events),
            "usage": dict(self.usage),
            "invalid_jsonl_line_count": self.invalid_jsonl_line_count,
        }


class CodexCallError(RuntimeError):
    def __init__(
        self,
        *,
        call_name: str,
        exit_code: int | None,
        workdir: Path,
        calls_dir: Path,
        stdout_path: Path | None = None,
        stderr_path: Path | None = None,
        transient_classification: str = "unknown",
        error_code: str = "",
        retryable: bool = False,
        invocation_id: str = "",
        message: str = "",
        stage: str = "",
        attempt_count: int = 0,
    ) -> None:
        self.call_name = call_name
        self.exit_code = exit_code
        self.workdir = workdir
        self.calls_dir = calls_dir
        self.stdout_path = stdout_path
        self.stderr_path = stderr_path
        self.transient_classification = transient_classification
        self.error_code = error_code
        self.retryable = bool(retryable)
        self.invocation_id = invocation_id
        detail = message or f"codex call {call_name!r} failed"
        self.detail = detail
        self.stage = stage or call_name
        self.attempt_count = attempt_count
        super().__init__(
            f"{detail}; call_name={call_name}; exit_code={exit_code}; "
            f"transient_classification={transient_classification}; calls_dir={calls_dir}"
        )

    def to_json(self) -> dict[str, str | int | None]:
        return {
            "type": type(self).__name__,
            "call_name": self.call_name,
            "exit_code": self.exit_code,
            "workdir": str(self.workdir),
            "calls_dir": str(self.calls_dir),
            "stdout_path": str(self.stdout_path) if self.stdout_path else None,
            "stderr_path": str(self.stderr_path) if self.stderr_path else None,
            "transient_classification": self.transient_classification,
            "error_code": self.error_code,
            "retryable": self.retryable,
            "invocation_id": self.invocation_id,
            "message": self.detail,
            "stage": self.stage,
            "attempt_count": self.attempt_count,
        }

    @classmethod
    def from_result(cls, result: TransportFailure, *, workdir: Path, stage=""):
        return cls(
            call_name=result.call_name,
            exit_code=result.exit_code,
            workdir=workdir,
            calls_dir=result.artifact_dir,
            stdout_path=result.artifact_dir / "stdout.jsonl"
            if result.attempt_count
            else None,
            stderr_path=result.artifact_dir / "stderr.txt"
            if result.attempt_count
            else None,
            transient_classification=result.retry_class,
            error_code=result.error_code,
            retryable=result.retryable,
            invocation_id=result.invocation_id,
            message=result.diagnostics[0].get("message")
            or json.dumps(result.diagnostics[0], ensure_ascii=False)
            if result.diagnostics
            else result.error_code,
            stage=stage,
            attempt_count=result.attempt_count,
        )


class LLM(Protocol):
    profile: bool

    def complete_unstructured_result(
        self,
        prompt: str,
        *,
        workdir: Path,
        call_name: str,
        ledger_context: dict[str, Any],
    ) -> TransportResult: ...

    def complete_structured_result(
        self,
        prompt: str,
        *,
        workdir: Path,
        call_name: str,
        output_schema: dict[str, Any],
        ledger_context: dict[str, Any],
    ) -> TransportResult: ...


@dataclass
class CodexLLM:
    model: str = "gpt-5.6-sol"
    reasoning_effort: str = "xhigh"
    cli_path: str = "codex"
    web_search: bool = False
    timeout_seconds: int | None = None
    max_retries: int = MAX_TRANSPORT_RETRIES
    responses_base_url: str = field(default="", kw_only=True)
    profile: bool = field(default=False, kw_only=True)

    def complete_unstructured_result(
        self,
        prompt: str,
        *,
        workdir: Path,
        call_name: str,
        ledger_context: dict[str, Any],
    ) -> TransportResult:
        root = Path(workdir)
        initialize_events(root)
        call_id = str(
            ledger_context.get("call_id") or "SC-UNSTRUCTURED-" + uuid.uuid4().hex
        )
        role = str(ledger_context.get("role") or "unstructured_model_call")
        stage = str(ledger_context.get("stage") or call_name)
        context = dict(ledger_context)
        context.update({"call_id": call_id, "role": role, "stage": stage})
        return self._complete_transport(
            prompt,
            workdir=root,
            call_name=call_name,
            output_schema=None,
            ledger_context=context,
        )

    def complete_structured_result(
        self,
        prompt: str,
        *,
        workdir: Path,
        call_name: str,
        output_schema: dict[str, Any],
        ledger_context: dict[str, Any],
    ) -> TransportResult:
        # Output shape is a prompt protocol, checked locally after completion.
        # Do not require provider support for JSON-schema response formats.
        return self._complete_transport(
            prompt,
            workdir=workdir,
            call_name=call_name,
            output_schema=output_schema,
            ledger_context=ledger_context,
        )

    def _complete_transport(
        self,
        prompt: str,
        *,
        workdir: Path,
        call_name: str,
        output_schema: dict[str, Any] | None,
        ledger_context: dict[str, Any],
    ) -> TransportResult:
        from pace.runtime.agent_environment import in_parallel_role_slot
        from pace.runtime.sessions import model_failure, record_model_failure

        failure = model_failure(workdir)
        if failure is not None:
            # A caller may try another role after handling a failed result.
            # Close its already-started record without starting another process.
            finish_call(
                workdir,
                ledger_context["call_ref"],
                status="INTERFACE_FAILED",
                error=failure.to_json(),
            )
            append_event(
                workdir,
                "SEMANTIC_CALL_FAILED",
                call_id=ledger_context["call_id"],
                call_name=call_name,
                role=ledger_context.get("role", "model_call"),
                stage=ledger_context.get("stage", call_name),
                error_code=failure.error_code,
                suppressed=True,
            )
            write_call_summary(workdir)
            raise failure
        try:
            result = self._complete_transport_owned(
                prompt,
                workdir=workdir,
                call_name=call_name,
                output_schema=output_schema,
                ledger_context=ledger_context,
            )
        except (KeyboardInterrupt, SystemExit):
            try:
                _record_call_interruption(
                    Path(workdir),
                    ledger_context,
                    call_name=call_name,
                    model=self.model,
                    reasoning_effort=self.reasoning_effort,
                )
            except Exception:
                logger.warning("Could not persist interrupted call", exc_info=True)
            raise
        if (
            isinstance(result, TransportFailure)
            and result.retry_class != RETRY_MODEL_REPRESENTATION
            and result.error_code != "interrupted"
            and not (result.timed_out and in_parallel_role_slot())
            and not (result.error_code == CALL_BUDGET_EXHAUSTED and result.timed_out
                     and ledger_context.get("call_budget_seconds") is not None)
        ):
            record_model_failure(
                workdir,
                CodexCallError.from_result(
                    result,
                    workdir=workdir,
                    stage=str(ledger_context.get("stage") or call_name),
                ),
            )
        return result

    def _complete_transport_owned(
        self,
        prompt: str,
        *,
        workdir: Path,
        call_name: str,
        output_schema: dict[str, Any] | None,
        ledger_context: dict[str, Any],
    ) -> TransportResult:
        resolved = workdir.resolve()
        call_id = str(ledger_context["call_id"])
        role = str(ledger_context.get("role") or "model_call")
        isolated_role = role.upper() in ISOLATED_ROLES
        stage = str(ledger_context.get("stage") or call_name)
        record_ref = str(ledger_context["call_ref"])
        invocation_dir = call_directory(resolved, record_ref)
        record = json.loads((resolved / record_ref).read_text(encoding="utf-8"))
        from pace.runtime.agent_environment import (
            DIRECTOR_ROLE,
            archive_director_session,
            native_thread,
            record_native_session,
            recover_director_session,
        )

        agent_home = Path(record["agent_home"]) if record["agent_home"] else None
        director = agent_home is not None and role.upper() == DIRECTOR_ROLE
        recovering_director = director and agent_home is not None and recover_director_session(resolved, agent_home)
        input_refs = tuple(ledger_context.get("input_refs", ()))
        archive_refs = tuple(ledger_context.get("archive_refs", ()))
        if isolated_role:
            input_refs = tuple(ref for ref in input_refs if readable_role_ref(role.upper(), Path(ref)))
            archive_refs = tuple(ref for ref in archive_refs if readable_role_ref(role.upper(), Path(ref)))
        prompt_file = resolved / record["prompt_ref"]
        schema_file = None
        if output_schema is not None:
            schema_file = invocation_dir / "output_schema.json"
            _write_json_atomic(schema_file, output_schema)
        if ledger_context.get("inline_task") is True:
            instruction = _search_instruction(self.web_search) + prompt
        else:
            from pace.runtime.prompts import is_prompt_resource

            instruction = _build_file_driven_cli_instruction(
                web_search=self.web_search,
                call_name=call_name,
                workdir=resolved,
                prompt_file=prompt_file,
                input_refs=(
                    ref
                    for ref in input_refs
                    if isolated_role or agent_home is None
                    or not is_prompt_resource(resolved / ref, workdir=resolved)
                ),
                output_schema_file=schema_file,
                role=role,
                read_scope=str(ledger_context.get("read_scope") or ""),
                archive_refs=archive_refs,
                output_refs=ledger_context.get("output_refs", ()),
                output_dirs=ledger_context.get("output_dirs", ()),
            )
        instruction += (
            "Do not discover or read personal AGENTS, Skills or memories in the user's home. "
            "Authentication files are not research inputs.\n"
        )
        from pace.reporting.diagnostics import execution_capabilities

        capabilities = execution_capabilities()
        _write_json_atomic(
            resolved / work_ref(resolved, "state/environment.json"), capabilities
        )
        instruction += (
            "\nLocal execution capabilities (do not assume optional tools):\n"
            + json.dumps(capabilities)
            + "\nFor Python code and scripts, invoke the exact absolute interpreter "
            "in the python field above, quoting its path for the shell. Do not substitute "
            "python or python3: a nested login shell may select a different environment. "
            "The optional package flags describe only that interpreter. On an import "
            "failure, check the interpreter before reporting a missing dependency; "
            "do not install packages or change environments without task authorization.\n"
        )
        # Reviewers and blind probes never receive the author bridge.
        research_view = None
        research_specs = []
        if not isolated_role:
            from pace.runtime.chat_api import WorkspaceTools, memory_tool
            from pace.runtime.research_tools import configure
            research_view = WorkspaceTools(resolved, ledger_context, web_search=self.web_search)
            research_specs, guidance = configure(research_view, self, record)
            if memory_spec := memory_tool(research_view):
                research_specs.append(memory_spec)
            if research_specs:
                instruction += "\nUse the pace_math tools for " + ", ".join(
                    s["function"]["name"] for s in research_specs
                ) + "." + guidance + "\n"
        director_context = tuple(
            ref for ref in (
                "memory/README.md",
                work_ref(resolved, "state/director_state.json"),
            )
            if director and (resolved / ref).is_file()
        )
        _write_text_atomic(invocation_dir / "instruction.md", instruction)
        invocation_id = uuid.uuid4().hex
        environment = {**os.environ, "NL_PROOF_CODEX_SESSION_ID": invocation_id}
        # The launching shell's last-command marker is not child configuration.
        # Exclude it from Codex's nested shell snapshot, including Unicode paths.
        environment.pop("_", None)
        from pace.runtime.input_protection import (
            InputModifiedError,
            protected_inputs,
        )

        protection = protected_inputs(
            resolved,
            (
                prompt_file.relative_to(resolved).as_posix(),
                *ledger_context.get("input_refs", ()),
                *ledger_context.get("archive_refs", ()),
                *ledger_context.get("protected_input_refs", ()),
                *director_context,
            ),
            invocation_dir,
        )
        effective_max_retries = _retry_count_from_env(self.max_retries)
        timeout = _timeout_from_env(self.timeout_seconds)
        allowance = ledger_context.get("call_budget_seconds")
        deadline = time.monotonic() + allowance if allowance is not None else None
        attempt = 0
        director_restarted = False
        while True:
            attempt += 1
            attempt_dir = attempt_directory(resolved, record_ref, attempt)
            response_file = attempt_dir / "response.txt"
            stdout_path = attempt_dir / "stdout.jsonl"
            stderr_path = attempt_dir / "stderr.txt"
            thread_id = (
                native_thread(resolved, resolved / record_ref)
                if agent_home and not isolated_role else ""
            )
            attempt_instruction = instruction
            if recovering_director and not thread_id and director_context:
                attempt_instruction += (
                    "\nUse the following saved run files for the current Director decision.\n"
                    + "\n".join(director_context)
                    + "\n"
                )
                _write_text_atomic(attempt_dir / "instruction.md", attempt_instruction)
            cmd = [self.cli_path, "exec"]
            if thread_id:
                cmd.extend(["resume", thread_id])
            cmd.extend(isolated_codex_args(resolved, agent_home=agent_home))
            cmd.extend(retry_codex_args(base_url=self.responses_base_url))
            # Codex enables search by default, including in full-access mode.
            # Pin both states instead of relying on the absence of --search.
            cmd.extend(
                [
                    "-c",
                    'web_search="live"' if self.web_search else 'web_search="disabled"',
                ]
            )
            if self.reasoning_effort == "none":
                cmd.extend(["-c", "model_supports_reasoning_summaries=false"])
            else:
                cmd.extend(
                    [
                        "-c",
                        f"model_reasoning_effort={json.dumps(self.reasoning_effort)}",
                    ]
                )
            cmd.extend(
                [
                    "--json",
                    "-m",
                    self.model,
                    "--dangerously-bypass-approvals-and-sandbox",
                    "-o",
                    str(response_file),
                ]
            )
            if agent_home is None or isolated_role:
                cmd.append("--ephemeral")
            if not thread_id:
                cmd.extend(["--skip-git-repo-check", "-C", str(resolved)])
            cmd.append("-")
            record_transport_attempt_started(
                resolved,
                call_id=call_id,
                call_name=call_name,
                role=role,
                stage=stage,
                invocation_id=invocation_id,
                attempt_index=attempt,
                artifact_dir=attempt_dir,
            )
            attempt_resources = ExitStack()
            budget_limited = False
            view = None
            try:
                protection.check(attempt_dir)
                protection.arm()
                if research_view is not None and research_specs:
                    from pace.runtime.research_bridge import bridge
                    research_view.review_deadline = deadline
                    cmd[-1:-1] = attempt_resources.enter_context(bridge(research_view, research_specs))
                if isolated_role:
                    temporary = Path(attempt_resources.enter_context(
                        tempfile.TemporaryDirectory(prefix="pace-role-")
                    ))
                    view = RoleView(
                        temporary, workdir=resolved, role=role.upper(),
                        inputs=(*input_refs, *archive_refs),
                        outputs=ledger_context.get("output_refs", ()),
                        output_dirs=ledger_context.get("output_dirs", ()),
                        protocol_files=(prompt_file, schema_file) if schema_file else (prompt_file,),
                    )
                    cmd[cmd.index("-o") + 1] = str(view.response)
                    cmd[cmd.index("-C") + 1] = str(view.root)
                    attempt_instruction = view.rebase(attempt_instruction) + (
                        f"\nFor computation, use the private scratch directory `{view.scratch}`. "
                        "Use workspace-relative paths when referring to the task's artifacts."
                    )
                    _write_text_atomic(attempt_dir / "instruction.md", attempt_instruction)
                # Child output goes directly to disk, including when it times
                # out or the Host is interrupted before communicate returns.
                with (
                    stdout_path.open("w", encoding="utf-8") as stdout,
                    stderr_path.open("w", encoding="utf-8") as stderr,
                ):
                    started = time.monotonic()
                    was_cancelled = False
                    try:
                        # Codex refuses to install its shell helpers when its
                        # configuration home is inside the system temp directory.
                        config_root = Path(
                            environment.get("CODEX_HOME") or Path.home() / ".codex"
                        )
                        config_root.mkdir(parents=True, exist_ok=True)
                        home_context = (
                            nullcontext(agent_home)
                            if agent_home and not isolated_role
                            else tempfile.TemporaryDirectory(
                                prefix="pace-call-", dir=config_root
                            )
                        )
                        with home_context as config_home:
                            config_home = Path(config_home)
                            if view and agent_home:
                                role_doc = (agent_home / "AGENTS.md").read_text(encoding="utf-8")
                                (config_home / "AGENTS.md").write_text(view.rebase(role_doc), encoding="utf-8")
                            with isolated_codex_environment(
                                environment, config_home,
                                reuse_auth=not self.responses_base_url and not (
                                    view and environment.get("NL_PROOF_CODEX_AUTH_MODE") == "api_key"
                                ),
                            ) as isolated_env:
                                remaining = None if deadline is None else deadline - time.monotonic()
                                budget_limited = remaining is not None and (timeout is None or remaining <= timeout)
                                if remaining is not None and remaining <= 0:
                                    raise subprocess.TimeoutExpired(cmd, 0)
                                launch, launch_env = (view.command(cmd, isolated_env, home=config_home)
                                                      if view else (cmd, isolated_env))
                                process = _run_cli_process(
                                    launch,
                                    cwd=view.root if view else resolved,
                                    env=launch_env,
                                    input=attempt_instruction,
                                    stdout=stdout,
                                    stderr=stderr,
                                    timeout=remaining if budget_limited else timeout,
                                    **({"workdir": resolved} if view else {}),
                                )
                    except (KeyboardInterrupt, SystemExit):
                        was_cancelled = True
                        raise
                    finally:
                        try:
                            protection.check(attempt_dir)
                        except Exception:
                            if not was_cancelled:
                                raise
                            logger.warning(
                                "Input restoration diagnostics preserved during cancellation",
                                exc_info=True,
                            )
                        finally:
                            if agent_home is not None and not view:
                                record_native_session(
                                    home=agent_home,
                                    role=role,
                                    stdout_path=stdout_path,
                                    record_path=resolved / record_ref,
                                    expected_thread_id=thread_id,
                                )
                            # Always record a transport's actual active interval. Higher-level
                            # profiling remains optional and must not be added to this cost.
                            try:
                                append_event(
                                    resolved,
                                    "TRANSPORT_TIMING",
                                    name=f"transport.{role}",
                                    elapsed_seconds=time.monotonic() - started,
                                    metadata={
                                        "call_id": call_id,
                                        "attempt_index": attempt,
                                    },
                                )
                            except Exception:
                                logger.warning(
                                    "Could not persist transport timing",
                                    exc_info=True,
                                )
                if view:
                    if process.returncode == ROLE_SANDBOX_SETUP_FAILED:
                        raise PermissionError(stderr_path.read_text(encoding="utf-8").strip())
                    response = view.read_response()
                    if response:
                        _write_text_atomic(response_file, response)
                completed = subprocess.CompletedProcess(
                    cmd,
                    process.returncode,
                    stdout_path.read_text(encoding="utf-8", errors="replace"),
                    stderr_path.read_text(encoding="utf-8", errors="replace"),
                )
                timeline = reduce_codex_event_timeline(completed.stdout)
                response = (
                    response_file.read_text(encoding="utf-8").strip()
                    if response_file.is_file()
                    else ""
                )
                response_source = "response.txt" if response else ""
                if not response and timeline.assistant_message:
                    response = timeline.assistant_message.strip()
                    response_source = "stdout.jsonl:agent_message"
                    _write_text_atomic(response_file, response)
                result = decide_transport_outcome(
                    completed=completed,
                    timeline=timeline,
                    current_output_text=response,
                    current_output_source=response_source,
                    normalize_fields=ledger_context.get("normalize_fields", False),
                    output_schema=output_schema,
                    invocation_id=invocation_id,
                    call_name=call_name,
                    attempt_count=attempt,
                    artifact_dir=attempt_dir,
                )
                if view and isinstance(result, TransportSuccess):
                    view.publish()
            except (OSError, subprocess.TimeoutExpired, InputModifiedError) as exc:
                missing = isinstance(exc, FileNotFoundError)
                timed_out = isinstance(exc, subprocess.TimeoutExpired)
                modified = isinstance(exc, InputModifiedError)
                environment_error = isinstance(exc, PermissionError) or getattr(
                    exc, "errno", None
                ) in {
                    errno.ENOSPC,
                    errno.EROFS,
                }
                result: TransportResult = TransportFailure(
                    invocation_id=invocation_id,
                    call_name=call_name,
                    error_code="input_modified"
                    if modified
                    else "cli_not_found"
                    if missing
                    else CALL_BUDGET_EXHAUSTED
                    if timed_out and budget_limited
                    else "timeout"
                    if timed_out
                    else "process_io_error",
                    # An exhausted call returns to its owner with partial
                    # artifacts; it must not silently restart the whole task.
                    retry_class=(
                        RETRY_CONFIGURATION
                        if missing or modified or environment_error
                        else RETRY_NON_TRANSIENT
                        if timed_out
                        else RETRY_TRANSIENT
                    ),
                    retryable=not (
                        missing or timed_out or modified or environment_error
                    ),
                    exit_code=None,
                    terminal_event_type="process.not_started"
                    if missing
                    else "process.exception",
                    attempt_count=attempt,
                    diagnostics=({"stage": "transport", "message": str(exc)},),
                    artifact_dir=attempt_dir,
                    timed_out=timed_out,
                )
            finally:
                attempt_resources.close()
            warnings = []
            if stderr_path.is_file():
                for line in stderr_path.read_text(
                    encoding="utf-8", errors="replace"
                ).splitlines():
                    if any(
                        word in line.lower()
                        for word in (
                            "stream disconnected",
                            "retrying sampling",
                            "model catalog",
                            "refresh available models",
                            "highload",
                        )
                    ):
                        warnings.append(
                            {
                                "warning_class": (
                                    "PROVIDER_CATALOG"
                                    if any(
                                        word in line.lower()
                                        for word in (
                                            "model catalog",
                                            "refresh available models",
                                        )
                                    )
                                    else "CAPACITY"
                                    if "highload" in line.lower()
                                    else "STREAM_RECOVERY"
                                ),
                                "source": "stderr",
                                "message": line,
                                "recovered": isinstance(result, TransportSuccess),
                            }
                        )
            if warnings:
                result = replace(
                    result, warnings=_merge_stream_warnings(result.warnings, warnings)
                )
            _write_transport_result(
                attempt_dir,
                result,
                model=self.model,
                reasoning_effort=self.reasoning_effort,
            )
            policy_path = attempt_dir / "transport_result.json"
            policy_result = json.loads(policy_path.read_text(encoding="utf-8"))
            policy_result["effective_retry_policy"] = {
                "request_max_retries": 8,
                "stream_max_retries": 20,
                "outer_max_retries": effective_max_retries,
                "web_search": self.web_search,
            }
            _write_json_atomic(policy_path, policy_result)
            record_transport_attempt_finished(
                resolved,
                result,
                call_id=call_id,
                role=role,
                stage=stage,
                attempt_index=attempt,
            )
            restart_director = False
            if director and agent_home is not None and isinstance(result, TransportFailure) and result.error_code == "context_overflow":
                archive_director_session(agent_home)
                restart_director = (
                    bool(thread_id)
                    and not director_restarted
                    and (deadline is None or time.monotonic() < deadline)
                )
            if (
                isinstance(result, TransportFailure)
                and (
                    restart_director
                    or (result.retryable and attempt <= effective_max_retries + director_restarted)
                )
            ):
                archived = []
                for raw in (() if isolated_role else ledger_context.get("output_refs", ())):
                    path = (resolved / raw).resolve()
                    if path.is_relative_to(resolved) and path.is_file():
                        destination = (
                            attempt_dir / "partial_outputs" / path.relative_to(resolved)
                        )
                        destination.parent.mkdir(parents=True, exist_ok=True)
                        path.replace(destination)
                        archived.append(str(destination.relative_to(resolved)))
                for raw in (() if isolated_role else ledger_context.get("output_dirs", ())):
                    path = (resolved / raw).resolve()
                    if path.is_relative_to(resolved) and path.is_dir():
                        destination = (
                            attempt_dir / "partial_outputs" / path.relative_to(resolved)
                        )
                        destination.parent.mkdir(parents=True, exist_ok=True)
                        path.replace(destination)
                        path.mkdir(parents=True, exist_ok=True)
                        archived.append(str(destination.relative_to(resolved)))
                if archived and "PROBE" not in role.upper():
                    instruction += (
                        "\nPartial, unverified drafts from the preceding attempt:\n"
                        + "\n".join(archived)
                    )
                if restart_director:
                    director_restarted = recovering_director = True
                    continue
                delay = _retry_delay_seconds(attempt)
                if deadline is not None:
                    delay = min(delay, max(0, deadline - time.monotonic()))
                time.sleep(delay)
                continue
            return result


def recover_pending_completion(
    root, *, prompt, call_name, role, input_refs, metadata, output_schema
):
    """Reuse a completed Codex response when its Host died before semantic acceptance."""
    from pace.artifacts.workspace import path_has_symlink_component, stage_ref
    from pace.runtime.input_protection import read_protected_snapshot

    root = Path(root).resolve()
    meta = metadata or {}
    owner = meta.get("stage_ref") or stage_ref(
        int(meta.get("round_index", 0) or 0), workdir=root
    )
    events = read_events(root)
    for event in reversed(events):
        if (
            event["event_kind"] != "SEMANTIC_CALL_STARTED"
            or event.get("role") != role
            or event.get("call_name") != call_name
        ):
            continue
        ref = event.get("call_ref", "")
        path = root / ref
        if (
            not path.is_relative_to(root)
            or ".." in path.parts
            or path_has_symlink_component(root, path)
        ):
            return None
        record = json.loads(path.read_text())
        if record.get("stage_ref") != owner:
            continue
        # Only this latest invocation may resume; never bypass a later rejection.
        expected = {
            key: str(meta.get(key) or "")
            for key in (
                "task_id",
                "parent_task_id",
                "target_contract_id",
                "parent_call_id",
            )
        }
        # A Host validator can be repaired while the original model receipt and
        # all its evidence stay bound. Replay it through the current validator.
        saved_validation_error = record.get("status") == "INTERFACE_FAILED" and any(
            row.get("reason_code") == "HOST_VALIDATION_FAILED"
            for row in record.get("error", {}).get("diagnostics", ())
        )
        if (
            (record.get("status") != "STARTED" and not saved_validation_error)
            or any(record.get(key, "") != value for key, value in expected.items())
            or record.get("input_refs") != list(dict.fromkeys(input_refs))
            or record.get("archive_refs", [])
            != list(dict.fromkeys(meta.get("archive_refs", ())))
        ):
            return None
        directory = path.parent
        if (directory / "prompt.md").read_text() != prompt:
            return None
        schema = directory / "output_schema.json"
        if not schema.is_file() or json.loads(schema.read_text()) != output_schema:
            return None
        manifest_path = directory / "protected_inputs/manifest.json"
        if not manifest_path.is_file() or path_has_symlink_component(root, manifest_path):
            return None
        manifest = json.loads(manifest_path.read_text())
        if manifest.get("status") != "CLOSED" or manifest.get("restored_paths"):
            return None
        protected = set()
        for row in manifest["entries"]:
            original = Path(row["path"])
            if (
                not original.is_relative_to(root)
                or ".." in original.parts
                or path_has_symlink_component(root, original)
                or not original.is_file()
            ):
                return None
            try:
                if original.read_bytes() != read_protected_snapshot(root, manifest_path.parent, row):
                    return None
            except (OSError, ValueError, KeyError):
                return None
            protected.add(original.relative_to(root).as_posix())
        if not protected.issuperset((*input_refs, record["prompt_ref"])):
            return None
        if saved_validation_error and not protected.issuperset(record.get("archive_refs", ())):
            return None
        started = next(
            (
                e
                for e in reversed(events)
                if e["event_kind"] == "TRANSPORT_ATTEMPT_STARTED"
                and e.get("call_id") == record["call_id"]
            ),
            None,
        )
        if started is None:
            return None
        attempt_index = started["attempt_index"]
        attempt = directory / "attempts" / f"{attempt_index:04d}"
        if path_has_symlink_component(root, attempt):
            return None
        stdout = attempt / "stdout.jsonl"
        if not stdout.is_file() or path_has_symlink_component(root, stdout):
            return None
        text = stdout.read_text()
        timeline = reduce_codex_event_timeline(text)
        if not timeline.terminal_success or timeline.invalid_jsonl_line_count:
            return None
        response = attempt / "response.txt"
        if path_has_symlink_component(root, response):
            return None
        output = timeline.assistant_message.strip()
        if response.is_file() and response.read_text().strip() != output:
            return None
        result = decide_transport_outcome(
            completed=_RecoveredProcess(),
            timeline=timeline,
            current_output_text=output,
            current_output_source="stdout.jsonl:agent_message",
            normalize_fields=meta.get("normalize_fields", False),
            output_schema=output_schema,
            invocation_id=started["invocation_id"],
            call_name=call_name,
            attempt_count=attempt_index,
            artifact_dir=attempt,
        )
        if not isinstance(result, TransportSuccess):
            return None
        if saved_validation_error:
            if not response.is_file() or record.get("response_ref") != response.relative_to(root).as_posix():
                return None
            append_event(root, "HOST_VALIDATION_REPLAYED", call_id=record["call_id"],
                         role=role, stage=call_name, call_ref=ref, invocation_id=result.invocation_id)
            return record["call_id"], ref, result
        import hashlib

        result = replace(
            result,
            authority_evidence={
                **result.authority_evidence,
                "recovered_after_host_exit": True,
                "original_stdout_sha256": hashlib.sha256(
                    stdout.read_bytes()
                ).hexdigest(),
                "os_exit_code_observed": False,
            },
        )
        if not response.exists():
            _write_text_atomic(response, output)
        if record.get("agent_home"):
            from pace.runtime.agent_environment import record_native_session

            record_native_session(
                home=Path(record["agent_home"]),
                role=role,
                stdout_path=stdout,
                record_path=path,
            )
        _write_transport_result(attempt, result, model="", reasoning_effort="")
        record_transport_attempt_finished(
            root,
            result,
            call_id=record["call_id"],
            role=role,
            stage=call_name,
            attempt_index=attempt_index,
        )
        append_event(
            root,
            "TRANSPORT_RESULT_RECOVERED",
            call_id=record["call_id"],
            role=role,
            stage=call_name,
            invocation_id=result.invocation_id,
            call_ref=ref,
            response_ref=response.relative_to(root).as_posix(),
            reason="completed response reused after an unobserved Host exit; semantic validation follows",
        )
        return record["call_id"], ref, result
    return None


def _record_call_interruption(
    root: Path,
    context: dict[str, Any],
    *,
    call_name: str,
    model: str,
    reasoning_effort: str,
) -> None:
    call_id = str(context["call_id"])
    call_ref = str(context["call_ref"])
    record = json.loads((root / call_ref).read_text(encoding="utf-8"))
    if record["status"] != "STARTED":
        return
    rows = read_events(root)
    started = next(
        (
            row
            for row in reversed(rows)
            if row.get("call_id") == call_id
            and row["event_kind"] == "TRANSPORT_ATTEMPT_STARTED"
        ),
        {},
    )
    invocation_id = str(started.get("invocation_id") or "")
    role, stage = record["role"], record["stage"]
    if started and not any(
        row["event_kind"] == "TRANSPORT_ATTEMPT_FINISHED"
        and row.get("invocation_id") == invocation_id
        and row.get("attempt_index") == started["attempt_index"]
        for row in rows
    ):
        index = int(started["attempt_index"])
        directory = call_directory(root, call_ref) / "attempts" / f"{index:04d}"
        failure = TransportFailure(
            invocation_id=invocation_id,
            call_name=call_name,
            error_code="interrupted",
            retry_class="USER_INTERRUPTED",
            retryable=False,
            exit_code=None,
            terminal_event_type="host.interrupted",
            attempt_count=index,
            diagnostics=(
                {
                    "stage": "host",
                    "message": "Call interrupted; partial artifacts preserved",
                },
            ),
            artifact_dir=directory,
        )
        _write_transport_result(
            directory, failure, model=model, reasoning_effort=reasoning_effort
        )
        record_transport_attempt_finished(
            root, failure, call_id=call_id, role=role, stage=stage, attempt_index=index
        )
    finish_call(
        root,
        call_ref,
        status="ABORTED_BY_USER",
        invocation_ids=(invocation_id,) if invocation_id else (),
        error={"error_code": "interrupted", "retry_class": "USER_INTERRUPTED"},
    )
    append_event(
        root,
        "SEMANTIC_CALL_ABORTED",
        call_id=call_id,
        call_name=call_name,
        role=role,
        stage=stage,
        invocation_id=invocation_id,
        terminal_outcome="ABORTED_BY_USER",
        failure_class="USER_INTERRUPTED",
        retry_class="USER_INTERRUPTED",
        error_code="interrupted",
        suppressed=False,
    )
    write_call_summary(root)


def _run_cli_process(
    cmd: list[str],
    *,
    cwd: Path,
    env: dict[str, str],
    input: str,
    stdout: TextIO,
    stderr: TextIO,
    timeout: int | None,
    workdir: Path | None = None,
) -> subprocess.CompletedProcess:
    # The CLI launcher spawns the model process and its tools. Killing only
    # the launcher leaves them running after a timeout or Host interruption.
    return run_owned_process(
        cmd,
        workdir=workdir or cwd,
        cwd=cwd,
        env=env,
        input=input,
        stdout=stdout,
        stderr=stderr,
        timeout=timeout,
    )


def build_llm(
    *,
    provider: str,
    model: str,
    reasoning_effort: str,
    web_search: bool = False,
    timeout_seconds: int | None = None,
) -> LLM:
    if provider in {"responses", "codex-responses"}:
        from .chat_api import ResponsesLLM

        base_url = os.environ.get("PACE_API_BASE_URL", "").strip()
        if not base_url or not os.environ.get("PACE_API_KEY"):
            raise ValueError(
                f"{provider} requires PACE_API_BASE_URL and PACE_API_KEY"
            )
        from urllib.parse import urlsplit
        endpoint = urlsplit(base_url)
        if (endpoint.scheme not in {"https", "http"} or not endpoint.hostname or endpoint.username
                or endpoint.password or endpoint.query or endpoint.fragment
                or endpoint.path.rstrip("/").endswith(("/responses", "/chat/completions"))):
            raise ValueError("PACE_API_BASE_URL must be an API base URL without credentials or endpoint suffix")
        if provider == "codex-responses":
            return CodexLLM(
                model=model, reasoning_effort=reasoning_effort, timeout_seconds=timeout_seconds,
                web_search=web_search, cli_path=os.getenv("CODEX_CLI_PATH", "codex"),
                responses_base_url=base_url.rstrip("/"),
            )
        max_retries = int(
            os.environ.get("PACE_RESPONSES_MAX_RETRIES", ResponsesLLM.max_retries)
        )
        if not 0 <= max_retries <= 20:
            raise ValueError("PACE_RESPONSES_MAX_RETRIES must be between 0 and 20")
        role_timeout_setting = os.environ.get("PACE_RESPONSES_ROLE_TIMEOUT_SECONDS", "").strip()
        role_timeout = int(role_timeout_setting) if role_timeout_setting else None
        if role_timeout is not None and role_timeout <= 0:
            raise ValueError("PACE_RESPONSES_ROLE_TIMEOUT_SECONDS must be a positive integer")
        return ResponsesLLM(
            model=model,
            reasoning_effort=reasoning_effort,
            web_search=web_search,
            timeout_seconds=timeout_seconds,
            base_url=base_url,
            max_retries=max_retries,
            role_timeout_seconds=role_timeout,
        )
    if provider in {"newapi", "llmmelon"} and not (
        os.getenv("NL_PROOF_CODEX_AUTH_MODE") == "api_key"
        and os.getenv("NL_PROOF_CODEX_BASE_URL")
        and os.getenv("NL_PROOF_CODEX_API_KEY")
        and os.getenv("CODEX_CLI_PATH")
    ):
        raise ValueError(
            "Custom API provider requires the configured Codex wrapper and API credentials; "
            "use scripts/run_batch.py with examples/quickstart/suite.json and config.local.json. No login fallback is allowed."
        )
    if provider in {"codex", "newapi", "llmmelon"}:
        return CodexLLM(
            model=model,
            reasoning_effort=reasoning_effort,
            cli_path=os.getenv("CODEX_CLI_PATH", "codex"),
            web_search=web_search,
            timeout_seconds=timeout_seconds,
        )
    raise ValueError(f"unknown provider: {provider}")


def reduce_codex_event_timeline(text: str) -> CodexEventTimeline:
    terminal_events: list[tuple[int, str, dict[str, Any]]] = []
    generic_errors: list[dict[str, Any]] = []
    terminal_failures: list[dict[str, Any]] = []
    assistant_message = ""
    usage = {"input_tokens": 0, "output_tokens": 0}
    invalid_lines = 0
    for index, line in enumerate(str(text or "").splitlines(), start=1):
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            invalid_lines += 1
            continue
        if not isinstance(row, dict):
            continue
        event_type = str(row.get("type") or "")
        if event_type in {"turn.completed", "thread.completed", "response.completed"}:
            terminal_events.append((index, "SUCCESS", row))
            raw_usage = row.get("usage")
            if not isinstance(raw_usage, dict):
                raw_usage = {}
            usage["input_tokens"] += int(raw_usage.get("input_tokens") or 0)
            usage["output_tokens"] += int(raw_usage.get("output_tokens") or 0)
        elif event_type in {"turn.failed", "thread.failed", "response.failed"}:
            terminal_events.append((index, "FAILURE", row))
            terminal_failures.append({"event_index": index, **row})
        elif event_type == "error":
            generic_errors.append({"event_index": index, **row})
            continue
        message = _assistant_message_from_event(row)
        if message is not None:
            # An empty final message supersedes prior progress messages too.
            # Otherwise a stale schema-shaped commentary becomes the result.
            assistant_message = message
    if terminal_events:
        terminal_index, terminal_kind, terminal_event = terminal_events[-1]
    else:
        terminal_index, terminal_kind, terminal_event = None, "NONE", {}
    recovered = tuple(
        event
        for event in generic_errors
        if terminal_kind == "SUCCESS"
        and int(event.get("event_index") or 0) < int(terminal_index or 0)
    )
    return CodexEventTimeline(
        final_terminal_kind=terminal_kind,
        final_terminal_index=terminal_index,
        final_terminal_event=terminal_event,
        assistant_message=assistant_message,
        recoverable_error_events=recovered
        if terminal_kind == "SUCCESS"
        else tuple(generic_errors),
        terminal_failure_events=tuple(terminal_failures),
        usage=usage,
        invalid_jsonl_line_count=invalid_lines,
    )


@dataclass(frozen=True)
class _RecoveredProcess:
    """An interrupted Host can recover terminal output, but not the process exit code."""

    returncode: None = None
    stderr: str = ""


def decide_transport_outcome(
    *,
    completed: subprocess.CompletedProcess[str] | _RecoveredProcess,
    timeline: CodexEventTimeline,
    current_output_text: str,
    current_output_source: str,
    output_schema: dict[str, Any] | None,
    invocation_id: str,
    call_name: str,
    attempt_count: int,
    artifact_dir: Path,
    normalize_fields: bool = False,
) -> TransportResult:
    warnings = (
        tuple(_warning_from_event(event) for event in timeline.recoverable_error_events)
        if timeline.terminal_success
        else ()
    ) + _provider_compatibility_warnings(completed.stderr)
    terminal_authority = {
        "source": "PROVIDER_TERMINAL_EVENT",
        "authority_event_type": timeline.terminal_event_type,
        "authority_event_index": timeline.final_terminal_index,
        "final_terminal_kind": timeline.final_terminal_kind,
        "invocation_id": invocation_id,
    }

    if timeline.terminal_error:
        error_code, retry_class, retryable = _classify_transport_failure(
            completed=completed,
            events=timeline,
        )
        code, message = _error_from_event(timeline.final_terminal_event)
        authority = {
            **terminal_authority,
            "source": "PROVIDER_TERMINAL_FAILURE",
            "authority_error_code": code,
            "authority_classified_error_code": error_code,
            "authority_schema_rejection": error_code == "invalid_json_schema",
            "authority_error_message": message,
        }
        return TransportFailure(
            invocation_id=invocation_id,
            call_name=call_name,
            error_code=error_code,
            retry_class=retry_class,
            retryable=retryable,
            exit_code=completed.returncode,
            terminal_event_type=timeline.terminal_event_type,
            attempt_count=attempt_count,
            diagnostics=({"stage": "transport", "message": message or error_code},),
            artifact_dir=artifact_dir,
            warnings=warnings,
            authority_evidence=authority,
        )

    if not timeline.terminal_success:
        error_code, retry_class, retryable = _classify_transport_failure(
            completed=completed,
            events=timeline,
        )
        diagnostic_message = (
            _latest_nonterminal_error_message(timeline) or completed.stderr.strip()
        )
        return TransportFailure(
            invocation_id=invocation_id,
            call_name=call_name,
            error_code=error_code,
            retry_class=retry_class,
            retryable=retryable,
            exit_code=completed.returncode,
            terminal_event_type=timeline.terminal_event_type
            or "process.exited_without_terminal",
            attempt_count=attempt_count,
            diagnostics=(
                {
                    "stage": "transport",
                    "message": diagnostic_message
                    or "Codex emitted no terminal completion event",
                },
            ),
            artifact_dir=artifact_dir,
            warnings=warnings,
            authority_evidence={
                "source": "PROCESS_AND_NONTERMINAL_EVENTS",
                "invocation_id": invocation_id,
            },
        )

    output = str(current_output_text or "").strip()
    tool_host_unavailable = (
        "timed out negotiating with the code-mode host"
        in (completed.stderr or "").lower()
    )
    if completed.returncode is not None and completed.returncode != 0:
        warnings = warnings + (
            {
                "warning_class": "PROCESS_EXIT_AFTER_TERMINAL_SUCCESS",
                "exit_code": completed.returncode,
                "message": "valid terminal success is authoritative only if current output validation passes",
            },
        )
    if not output:
        return TransportFailure(
            invocation_id=invocation_id,
            call_name=call_name,
            error_code="tool_host_negotiation_timeout"
            if tool_host_unavailable
            else "TRANSPORT_EMPTY",
            retry_class=RETRY_TRANSIENT
            if tool_host_unavailable
            else RETRY_MODEL_REPRESENTATION,
            retryable=tool_host_unavailable,
            exit_code=completed.returncode,
            terminal_event_type=timeline.terminal_event_type,
            attempt_count=attempt_count,
            diagnostics=(
                {
                    "stage": "output",
                    "message": "terminal success contained no current output",
                },
            ),
            artifact_dir=artifact_dir,
            warnings=warnings,
            authority_evidence=terminal_authority,
        )

    schema_valid: bool | None = None
    if output_schema is not None:
        # A single fence and literal unsupported string escapes are encoding
        # boundaries. All structural/schema errors still fail validation.
        output = unwrap_json_response(output)
        try:
            parsed, escape_positions = load_model_json(output)
        except json.JSONDecodeError as exc:
            schema_errors = [
                {"stage": "output_parse", "json_pointer": "/", "message": str(exc)}
            ]
            error_code = "output_json_invalid"
        else:
            pointers = []
            if normalize_fields:
                parsed, pointers = decode_structured_fields(parsed, output_schema)
            schema_errors = validate_json_instance(parsed, output_schema)
            error_code = "output_instance_schema_invalid"
            normalized = artifact_dir / "response.normalized.json"
            if not schema_errors and (escape_positions or pointers):
                output = json.dumps(parsed, ensure_ascii=False)
                _write_text_atomic(normalized, output + "\n")
                if pointers:
                    terminal_authority["decoded_json_fields"] = pointers
            if not schema_errors and escape_positions:
                terminal_authority["json_string_escape_normalization"] = {
                    "kind": "UNSUPPORTED_ESCAPE_TO_LITERAL_BACKSLASH",
                    "offset_basis": "trimmed_unfenced_json_text",
                    "original_output_source": current_output_source,
                    "character_offsets": list(escape_positions),
                    "normalized_response_ref": str(normalized),
                    "original_response_preserved": True,
                }
        schema_valid = not schema_errors
        if schema_errors:
            # A completed JSON receipt with invalid fields belongs to its role.
            tool_failure = tool_host_unavailable and error_code == "output_json_invalid"
            return TransportFailure(
                invocation_id=invocation_id,
                call_name=call_name,
                error_code="tool_host_negotiation_timeout" if tool_failure else error_code,
                retry_class=RETRY_TRANSIENT if tool_failure else RETRY_MODEL_REPRESENTATION,
                retryable=tool_failure,
                exit_code=completed.returncode,
                terminal_event_type=timeline.terminal_event_type,
                attempt_count=attempt_count,
                diagnostics=tuple(schema_errors),
                artifact_dir=artifact_dir,
                output_schema_valid=False,
                text=str(current_output_text or ""),
                warnings=warnings,
                authority_evidence={
                    **terminal_authority,
                    "source": "HOST_OUTPUT_VALIDATION",
                    "validation_error_count": len(schema_errors),
                    "validation_error_code": error_code,
                },
            )

    if tool_host_unavailable:
        warnings += (
            {
                "warning_class": "TOOL_HOST_NEGOTIATION_WARNING",
                "message": "Tool host negotiation timed out; current output validation passed.",
            },
        )
    return TransportSuccess(
        text=output,
        invocation_id=invocation_id,
        call_name=call_name,
        exit_code=completed.returncode,
        terminal_event_type=timeline.terminal_event_type,
        accepted_output_source=current_output_source,
        output_schema_valid=schema_valid,
        attempt_count=attempt_count,
        artifact_dir=artifact_dir,
        warnings=warnings,
        authority_evidence={
            **terminal_authority,
            "source": "CURRENT_OUTPUT_ACCEPTANCE",
            "output_schema_valid": schema_valid,
        },
    )


def _assistant_message_from_event(row: dict[str, Any]) -> str | None:
    event_type = str(row.get("type") or "")
    if event_type == "item.completed":
        item = row.get("item")
        if isinstance(item, dict) and str(item.get("type") or "") in {
            "agent_message",
            "assistant_message",
        }:
            return str(item.get("text") or item.get("content") or "").strip()
    if event_type in {"agent_message", "assistant_message", "message.completed"}:
        role = str(row.get("role") or "assistant")
        if role in {"assistant", "agent"}:
            return str(
                row.get("text") or row.get("content") or row.get("message") or ""
            ).strip()
    return None


def _error_from_event(row: dict[str, Any]) -> tuple[str, str]:
    raw: Any = row.get("error") if row.get("error") is not None else row.get("message")
    if isinstance(raw, str):
        message = raw
        try:
            decoded = json.loads(raw)
        except json.JSONDecodeError:
            decoded = {}
        raw = decoded.get("error", decoded) if isinstance(decoded, dict) else {}
    else:
        message = (
            json.dumps(raw, ensure_ascii=False, default=str) if raw is not None else ""
        )
    if isinstance(raw, dict) and isinstance(raw.get("error"), dict):
        raw = raw["error"]
    if isinstance(raw, dict):
        code = str(raw.get("code") or raw.get("type") or "")
        nested_message = str(raw.get("message") or message)
        if not code and nested_message:
            try:
                decoded_message = json.loads(nested_message)
            except json.JSONDecodeError:
                decoded_message = {}
            if isinstance(decoded_message, dict):
                nested = decoded_message.get("error", decoded_message)
                if isinstance(nested, dict):
                    code = str(nested.get("code") or nested.get("type") or "")
                    nested_message = str(nested.get("message") or nested_message)
        return code, nested_message
    return "", message


def _merge_stream_warnings(existing, stderr_rows):
    """Pair matching stdout/stderr events once, preserving repeated occurrences."""
    merged = [dict(row) for row in existing]
    paired = set()
    for row in stderr_rows:
        message = str(row.get("message", "")).strip().casefold()
        match = next(
            (
                index
                for index, previous in enumerate(merged[: len(existing)])
                if index not in paired
                and message
                and (
                    message == str(previous.get("message", "")).strip().casefold()
                    or (
                        len(str(previous.get("message", ""))) > 20
                        and str(previous["message"]).strip().casefold() in message
                    )
                )
            ),
            None,
        )
        if match is None:
            merged.append(row)
        else:
            paired.add(match)
            merged[match].update(
                sources=["stdout", "stderr"], stderr_message=row["message"]
            )
    return tuple(merged)


def _warning_from_event(row: dict[str, Any]) -> dict[str, Any]:
    code, message = _error_from_event(row)
    return {
        "warning_class": "RECOVERED_PROVIDER_ERROR",
        "source": "stdout",
        "event_type": str(row.get("type") or "error"),
        "event_index": int(row.get("event_index") or 0),
        "error_code": code,
        "message": message,
        "recovered": True,
    }


def _provider_compatibility_warnings(stderr: str) -> tuple[dict[str, Any], ...]:
    text = str(stderr or "")
    lowered = text.lower()
    if not (
        "failed to decode models response" in lowered
        and ("missing field `models`" in lowered or "missing field 'models'" in lowered)
    ):
        return ()
    return (
        {
            "warning_class": "PROVIDER_MODEL_CATALOG_INCOMPATIBLE",
            "error_code": "provider_models_schema_incompatible",
            "retry_class": RETRY_CONFIGURATION,
            "message": (
                "the Codex CLI could not decode the provider model catalog because its "
                "response has no top-level `models` field"
            ),
            "configuration_action": (
                "configure the custom provider model-list endpoint to return the model-catalog "
                "shape expected by the installed Codex CLI, or use a provider/CLI version with "
                "a compatible model catalog"
            ),
            "recovered": True,
        },
    )


def _latest_nonterminal_error_message(timeline: CodexEventTimeline) -> str:
    if not timeline.recoverable_error_events:
        return ""
    return _error_from_event(timeline.recoverable_error_events[-1])[1]


def _write_transport_result(
    invocation_dir: Path,
    result: TransportResult,
    *,
    model: str,
    reasoning_effort: str,
) -> None:
    _write_json_atomic(
        invocation_dir / "transport_result.json",
        {
            **_transport_payload(result),
            "model": model,
            "reasoning_effort": reasoning_effort,
        },
    )


def _transport_payload(result: TransportResult) -> dict[str, Any]:
    common = {
        "invocation_id": result.invocation_id,
        "call_name": result.call_name,
        "attempt_count": int(result.attempt_count),
        "exit_code": result.exit_code,
        "terminal_event_type": result.terminal_event_type,
        "warnings": list(result.warnings),
        "warning_count": len(result.warnings),
        "authority_evidence": dict(result.authority_evidence),
    }
    if isinstance(result, TransportSuccess):
        return {
            **common,
            "status": "SUCCESS",
            "error_code": "",
            "retry_class": "NONE",
            "retryable": False,
            "timed_out": False,
            "accepted_output_source": result.accepted_output_source,
            "output_schema_valid": result.output_schema_valid,
            "diagnostics": [],
            "recovered_transport_warning": bool(result.warnings),
        }
    return {
        **common,
        "status": "ABORTED" if result.error_code == "interrupted" else "FAILED",
        "error_code": result.error_code,
        "retry_class": result.retry_class,
        "transient_classification": result.retry_class,
        "retryable": result.retryable,
        "timed_out": result.timed_out,
        "accepted_output_source": "",
        "output_schema_valid": result.output_schema_valid,
        "diagnostics": list(result.diagnostics),
        "validation_stage": "HOST_OUTPUT_VALIDATION"
        if result.output_schema_valid is False
        else "",
        "validation_error_count": len(result.diagnostics)
        if result.output_schema_valid is False
        else 0,
        "validation_errors": list(result.diagnostics)
        if result.output_schema_valid is False
        else [],
        "failure_id": result.failure_id,
        "root_failure_id": result.root_failure_id,
        "fatal_scope": result.fatal_scope,
        "suppressed": result.suppressed,
        "recovered_transport_warning": False,
    }


def classify_model_error(
    code: str,
    message: str,
    *,
    http_status: int | None = None,
) -> tuple[str, str, bool]:
    """One classification for provider replies and the completed CLI timeline."""
    code = code.lower()
    text = (code + "\n" + message).lower()
    if http_status is None:
        status = re.search(r"\b(?:http(?: status)?|status)\s*[:=]?\s*(\d{3})\b", text)
        if status:
            http_status = int(status.group(1))
    if any(
        marker in text
        for marker in (
            "insufficient_quota",
            "insufficient quota",
            "insufficient account balance",
            "insufficient balance",
            "credit balance",
            "quota_exceeded",
            "quota exhausted",
            "exceeded your current quota",
            "billing_hard_limit",
            "余额不足",
            "额度不足",
            "配额不足",
        )
    ):
        return "insufficient_quota", RETRY_CONFIGURATION, False
    if code == "invalid_json_schema" or any(
        marker in text
        for marker in (
            "invalid schema for response_format",
            "missing required schema field",
            "additionalproperties is required",
        )
    ):
        return "invalid_json_schema", RETRY_DETERMINISTIC_HOST, False
    if code in {"authentication_error", "invalid_api_key", "permission_denied"} or any(
        marker in text
        for marker in (
            "invalid api key",
            "incorrect api key",
            "permission denied",
            "unauthorized",
        )
    ):
        return code or "authentication_error", RETRY_CONFIGURATION, False
    if code == "model_not_found" or any(
        marker in text
        for marker in (
            "model not found",
            "model access",
            "unsupported model",
            "unknown model",
        )
    ):
        return "model_not_found", RETRY_CONFIGURATION, False
    if code in {
        "context_overflow",
        "context_length_exceeded",
        "context_window_exceeded",
        "prompt_too_long",
    } or any(
        marker in text
        for marker in (
            "context length exceeded",
            "maximum context length",
            "context window exceeded",
            "prompt is too long",
            "too many tokens",
        )
    ):
        return "context_overflow", RETRY_NON_TRANSIENT, False
    if code in {
        "invalid_parameter",
        "unsupported_parameter",
        "unsupported_value",
        "invalid_request_error",
    } or any(
        marker in text
        for marker in (
            "invalidparameter",
            "this text.format type is unavailable",
            "unsupported parameter",
            "unsupported value",
            "not supported with this model",
            "does not support",
            "unknown variant",
        )
    ):
        return "unsupported_request_parameter", RETRY_CONFIGURATION, False
    if any(
        marker in text
        for marker in (
            "certificate verify failed",
            "certificate_verify_failed",
            "hostname mismatch",
            "name or service not known",
            "nodename nor servname provided",
        )
    ):
        return code or "connection_configuration_error", RETRY_CONFIGURATION, False
    if http_status in {401, 403, 407}:
        return code or "permission_denied", RETRY_CONFIGURATION, False
    if (
        http_status is not None
        and 400 <= http_status < 500
        and http_status not in {408, 429}
    ):
        return code or f"http_{http_status}", RETRY_CONFIGURATION, False
    if (
        http_status in {408, 429, 500, 502, 503, 504}
        or code
        in {
            "rate_limit_exceeded",
            "too_many_requests",
            "server_error",
            "overloaded_error",
        }
        or any(
            marker in text
            for marker in (
                "selected model is at capacity",
                "model is at capacity",
                "temporarily unavailable",
                "please try again",
                "rate limit",
                "rate_limit_exceeded",
                "too_many_requests",
                "concurrency limit exceeded",
                "502 bad gateway",
                "503 service unavailable",
                "504 gateway timeout",
                "timeout",
                "timed out",
                "overloaded",
                "stream disconnected",
                "upstream response stream was interrupted",
                "connection reset",
                "connection refused",
                "connection closed",
                "connection aborted",
                "connection failed",
                "broken pipe",
                "temporary failure in name resolution",
                "missing field in models response",
                "json stream truncation",
            )
        )
    ):
        return code or "transient_execution_error", RETRY_TRANSIENT, True
    return code or "transport_failed", RETRY_NON_TRANSIENT, False


def _classify_transport_failure(
    *,
    completed: subprocess.CompletedProcess[str] | _RecoveredProcess,
    events: CodexEventTimeline,
) -> tuple[str, str, bool]:
    terminal_code, terminal_message = (
        _error_from_event(events.final_terminal_event)
        if events.terminal_error
        else ("", "")
    )
    latest = (
        events.recoverable_error_events[-1] if events.recoverable_error_events else {}
    )
    generic_code, generic_message = _error_from_event(latest)
    result = classify_model_error(
        terminal_code or generic_code,
        "\n".join(
            (
                terminal_message,
                generic_message,
                completed.stderr if not events.terminal_success else "",
            )
        ),
    )
    if (
        result[0] == "transport_failed"
        and not events.terminal_error
        and completed.returncode == 0
    ):
        return "missing_terminal_success", RETRY_NON_TRANSIENT, False
    return result


def _retry_count_from_env(default: int) -> int:
    default_count = min(MAX_TRANSPORT_RETRIES, max(0, int(default)))
    raw = (
        os.getenv("NL_PROOF_CLI_MAX_RETRIES")
        or os.getenv("LLMMELON_MAX_RETRIES")
        or os.getenv("NEWAPI_MAX_RETRIES")
    )
    if not raw:
        return default_count
    try:
        return min(MAX_TRANSPORT_RETRIES, max(0, int(raw)))
    except ValueError:
        return default_count


def _retry_delay_seconds(attempt: int) -> float:
    """Return a bounded exponential retry delay with small provider-friendly jitter."""
    attempt_index = max(1, int(attempt))
    upper_bound = min(
        RETRY_BACKOFF_MAX_SECONDS,
        RETRY_BACKOFF_BASE_SECONDS * (2 ** (attempt_index - 1)),
    )
    return min(
        RETRY_BACKOFF_MAX_SECONDS,
        upper_bound * random.uniform(0.8, 1.2),
    )


def _timeout_from_env(default: int | None) -> int | None:
    raw = (
        os.getenv("NL_PROOF_CLI_TIMEOUT_SECONDS")
        or os.getenv("NEWAPI_TIMEOUT_SECONDS")
        or os.getenv("LLMMELON_TIMEOUT_SECONDS")
    )
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError:
        return default
    return value or None


def _search_instruction(enabled: bool) -> str:
    if not enabled:
        return (
            "External source retrieval is disabled for this call. Use the supplied workspace "
            "materials; do not acquire external sources using web tools, shell commands, or "
            "retrieval clients.\n\n"
        )
    return (
        "External Search is available for this call. Use it when needed to check sources "
        "relevant to your assigned role; it is not required for every task. Empty local source "
        "catalogs do not prohibit acquisition. Save acquired text or extracts only under the "
        "assigned output directory, with exact source URLs and locators. Preserve the literal "
        "user target and distinguish retrieved evidence from unverified leads.\n\n"
    )


def _build_file_driven_cli_instruction(
    *,
    web_search: bool = False,
    call_name: str,
    workdir: Path,
    prompt_file: Path,
    input_refs: Iterable[str] = (),
    output_schema_file: Path | None = None,
    role: str = "",
    read_scope: str = "",
    archive_refs: Iterable[str] = (),
    output_refs: Iterable[str] = (),
    output_dirs: Iterable[str] = (),
) -> str:
    suggested = tuple(dict.fromkeys(str(ref) for ref in input_refs if str(ref).strip()))
    turn_dir = work_ref(workdir)
    base = f"You are executing pace call `{call_name}` in the problem directory `{workdir}`.\n\n"
    # These phases must see only their independent statement view. The generic
    # workspace navigation below would invite reading reports and prior proofs,
    # even though the phase prompt explicitly excludes that evidence.
    if role.upper() in BLIND_PROBE_ROLES:
        base += (
            f"Read `{prompt_file}` for your statement-only probe task. "
            "For local workspace context, read only that prompt, the structured-output schema named below, "
            "and the explicit input files listed below, including the supplied static method guides. "
            "Do not discover additional context by listing or searching the workspace, or by "
            "following links into other research artifacts. Do not read the original request "
            "or problem, current reports, findings indexes, memory, mechanisms, coverage "
            "records, previous proofs, call traces, or sibling judgments. "
            "The supplied probe statement defines the entire mathematical task. "
            "When search is enabled, you may independently check external sources for that statement. "
            "If it is incomplete, report the defect under the phase protocol instead of "
            "recovering context from other files. Write only the artifacts requested by the "
            "phase prompt; you may reread files you create in this invocation to check them.\n\n"
        )
    elif read_scope == "declared":
        base += (
            f"Read `{prompt_file}` for this bounded task. Read only that prompt, "
            "the output schema if supplied, the explicit inputs below and files you create for this task. "
            "Do not browse the workspace, memory, source archives or prior task prompts, "
            "or use links to read unlisted files. Keep input manuscripts read-only. "
            "Write the artifacts assigned by the task in its writable locations.\n\n"
        )
        if archive_refs:
            base += "Optional authorized files listed in the task may be read on demand.\n\n"
    elif role.upper() in INDEPENDENT_REVIEW_ROLES:
        base += (
            f"Read `{prompt_file}` for the independent review. Check the submitted manuscript, "
            "its stated premises, and the original sources and verification records needed "
            "for this judgment. Do not consult RCI Critic manuscripts, their receipts or "
            "phase archives, even if linked by an author. Identify unsupported inferences.\n\n"
        )
    else:
        base += (
            f"Read `{prompt_file}` for your task. The current exploration is `{turn_dir}/`. "
            f"The user request is `{turn_dir}/input/request.md`; the current problem is "
            f"`{turn_dir}/input/problem.md`; committed task results are under `{turn_dir}/round*/`.\n\n"
            "You may list and search this problem directory and read relevant existing files on demand, "
            "including earlier work/turn*/ explorations and results/findings/ for this same problem. "
            "Do not read global Codex memories, unrelated problem workspaces, developer test records, "
            "or private repository history. Suggested reading paths are starting points within this "
            "problem directory. Follow relevant references within it and the role-specific evidence "
            "constraints in the task prompt. Read relevant fields or line ranges instead of dumping large files. "
            "Treat historical plans, reports, budgets and verdicts as scoped context; the current "
            "literal target, current Host budget and independent verification remain authoritative. "
            "Write task artifacts to the assigned output location in the current turn and preserve "
            "earlier turns. Keep full mathematical content in the assigned deliverable.\n\n"
        )
    outputs = tuple(str(ref) for ref in output_refs if ref)
    directories = tuple(str(ref) for ref in output_dirs if ref)
    if outputs or directories or read_scope == "declared":
        base += (
            "Writable files: "
            + json.dumps(outputs, ensure_ascii=False)
            + ". Writable directories: "
            + json.dumps(directories, ensure_ascii=False)
            + ". All other task files are read-only.\n\n"
        )
    if suggested:
        base += (
            "Suggested reading paths:\n"
            + "\n".join(f"- `{ref}`" for ref in suggested)
            + "\n\n"
        )
    base += (
        "Treat target/input files, Host state, prompt and schema files as read-only. "
        "Preserve completed artifacts unless this task explicitly assigns them as revision outputs. "
        "Never use patches or other writes to inspect input files, including whitespace or no-op probes. "
        "If read or command tools fail, report the tool failure without a write-based workaround.\n\n"
    )
    base += _search_instruction(web_search)
    if output_schema_file is not None:
        from pace.runtime.prompts import scoped_finding_review, standard_research

        if role == "finding_verifier" and scoped_finding_review(workdir):
            evidence_instruction = (
                "Return only the fields declared in the local review schema. Put its evidence in summary "
                "and each requested application's reason. The Host records file identities and versions. "
            )
        elif role == "math_verifier_kernel" and standard_research(workdir):
            evidence_instruction = (
                "Give the mathematical judgment and its proof location. For reusable lemmas, use the "
                "declared fields and record hypotheses and scope limits once in conditions. "
            )
        else:
            evidence_instruction = (
                "The schema describes machine-owned requirements, not the complete mathematical report. "
                "Where additionalProperties is true, include all evidence and judgment fields required by "
                "the task prompt even when the schema does not list them; a routing verdict alone is incomplete. "
            )
        return (
            base
            + f"The current structured-output schema is at `{output_schema_file}`; this exact path is also "
            "part of this task. Read it before answering. Complete exactly the task in the prompt, "
            "then make your final answer only one JSON object satisfying this schema and the complete task. "
            + evidence_instruction
            + "Do not return a prior schema version, Markdown fences, commentary, or an artifact-file confirmation."
        )
    return (
        base
        + "Complete exactly the task described in the prompt. If the task names a required output artifact "
        "path, create or overwrite that exact file with the requested content; putting the artifact content "
        "only in the final response does not satisfy the task. Follow the task prompt's instructions for "
        "the final response as well as its file deliverables."
    )
