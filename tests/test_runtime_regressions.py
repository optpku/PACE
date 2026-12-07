import json
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from pace.artifacts.calls import begin_call
from pace.artifacts.events import append_event, read_events
from pace.artifacts.workspace import RunWorkspace
from pace.runtime import llm
from pace.runtime.agent_environment import (
    call_environment,
    parallel_role_slot,
    prepare_role_environment,
    role_home,
)
from pace.runtime.codex_config import isolated_codex_environment
from pace.runtime.json_values import load_model_json
from pace.runtime.processes import cancellable_model_calls
from pace.runtime.sessions import budget_exhausted, model_failure, run_session


def test_model_json_preserves_latex_without_damaging_json_escapes():
    text = (
        r'{"math":"\frac{\beta}{\theta} \nabla\rho \underline{\upsilon} \cup \subset '
        r'\\frac{1}{2} \forall x \binom{n}{k} \rightarrow \thetaX",'
        r'"json":"line\nnext\tcolumn\rreturn\b\f \"quoted\" C:\\tmp\/path \u03b1\uD83D\uDE03"}'
    )
    value, repairs = load_model_json(text)
    assert value["math"] == (
        r"\frac{\beta}{\theta} \nabla\rho \underline{\upsilon} \cup \subset "
        r"\frac{1}{2} \forall x \binom{n}{k} \rightarrow " + "\thetaX"
    )
    assert value["json"] == 'line\nnext\tcolumn\rreturn\b\f "quoted" C:\\tmp/path α😃'
    assert len(repairs) == 12
    assert all(text[position] == "\\" for position in repairs)
    assert load_model_json(r'{"math":"\\theta","x":"\u03b1"}')[1] == ()


def test_model_json_repairs_valid_json_with_bare_tex_and_rejects_bad_structure():
    assert load_model_json(r'{"body":"\frac \beta \theta \nabla \rho"}')[0]["body"] == (
        r"\frac \beta \theta \nabla \rho"
    )
    for malformed in (r'{"body":"\frac",}', r'{"body":"\u00XX"}'):
        with pytest.raises(json.JSONDecodeError):
            load_model_json(malformed)


def call(run, role, *, name, ident):
    ref = begin_call(
        run.root, call_id=ident, role=role, stage=name, prompt="Use the saved inputs.",
        metadata=call_environment(run.root, role, {"task_id": ident, "round_index": 1}),
    )
    append_event(
        run.root, "SEMANTIC_CALL_STARTED", call_id=ident, call_ref=ref,
        role=role, call_name=name,
    )
    return {"call_id": ident, "call_ref": ref, "role": role}


def attempt_event(stream, **row):
    stream.write(json.dumps(row) + "\n")
    stream.flush()


@pytest.mark.parametrize("prior_failure", [False, True])
def test_director_overflow_archives_old_session_and_reuses_persisted_context(
    tmp_path, monkeypatch, prior_failure,
):
    run = RunWorkspace.create(tmp_path, "director-overflow")
    monkeypatch.setenv("PACE_CODEX_ENV_ROOT", str(tmp_path / "homes"))
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "auth"))
    role = "global_research_director"
    prepare_role_environment(run.root, role, instructions="Direct the saved run.")
    home = role_home(run.root, role)
    live = home / "session.json"
    old_session = b'{"thread_id":"old-director"}\n'
    live.write_bytes(old_session)
    state = run.work_ref("state/director_state.json")
    run.write_json(state, {"phase": "DIRECTOR", "round_index": 2})
    run.write_text("memory/README.md", "Previously established facts.")
    if prior_failure:
        append_event(
            run.root, "TRANSPORT_ATTEMPT_FINISHED", call_id="previous", role=role,
            error_code="context_overflow",
        )
    context = call(run, role, name=role, ident="director")
    attempts = []

    def fake_codex(command, *, stdout, input, **kwargs):
        attempts.append((command, input))
        if "resume" in command:
            assert command[command.index("resume") + 1] == "old-director"
            attempt_event(
                stdout, type="turn.failed",
                error={"code": "context_length_exceeded", "message": "Context length exceeded"},
            )
            return subprocess.CompletedProcess(command, 1)
        attempt_event(stdout, type="thread.started", thread_id="new-director")
        attempt_event(stdout, type="turn.completed")
        Path(command[command.index("-o") + 1]).write_text("Continue from the saved round.")
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(llm, "_run_cli_process", fake_codex)
    with run_session(run.root):
        result = llm.CodexLLM(max_retries=0).complete_unstructured_result(
            "Use the saved inputs.", workdir=run.root, call_name=role, ledger_context=context,
        )
    assert isinstance(result, llm.TransportSuccess)
    assert len(attempts) == (1 if prior_failure else 2)
    assert "resume" not in attempts[-1][0]
    assert state in attempts[-1][1] and "memory/README.md" in attempts[-1][1]
    assert json.loads(live.read_text())["thread_id"] == "new-director"
    archive, = home.glob("session.context-overflow.*.json")
    assert archive.read_bytes() == old_session


def test_parallel_role_homes_and_shared_caches_are_thread_safe(tmp_path, monkeypatch):
    run = RunWorkspace.create(tmp_path, "parallel")
    monkeypatch.setenv("PACE_CODEX_ENV_ROOT", str(tmp_path / "homes"))
    auth = tmp_path / "auth"
    auth.mkdir()
    (auth / "auth.json").write_bytes(b"offline fixture")
    prepare_role_environment(run.root, "research", instructions="Initial role")
    run.write_json(run.work_ref("state/research_execution_policy.json"), {"max_seconds": 60})
    barrier = threading.Barrier(2)

    def exercise(slot):
        with parallel_role_slot(slot):
            prepare_role_environment(run.root, "research", instructions=f"Slot {slot}")
            home = Path(call_environment(run.root, "research")["agent_home"])
            with isolated_codex_environment({"CODEX_HOME": str(auth)}, home):
                assert (home / "auth.json").read_bytes() == b"offline fixture"
                update = home / "auth-update"
                update.write_bytes(f"Refresh {slot}".encode())
                update.replace(home / "auth.json")
                barrier.wait(timeout=5)
            for index in range(20):
                row = append_event(run.root, "TEST", slot=slot, index=index)
                sequences = [event["sequence"] for event in read_events(run.root)]
                assert row["sequence"] in sequences
                assert sequences == list(range(1, len(sequences) + 1))
                assert not budget_exhausted(run.root)
            return home

    with run_session(run.root), ThreadPoolExecutor(2) as pool:
        first, second = pool.map(exercise, (1, 2))
    assert first != second
    assert [(path / "AGENTS.md").read_text() for path in (first, second)] == ["Slot 1", "Slot 2"]
    assert (role_home(run.root, "research") / "AGENTS.md").read_text() == "Initial role"
    assert (auth / "auth.json").read_bytes() in {b"Refresh 1", b"Refresh 2"}
    assert len(read_events(run.root)) == 40


def test_parallel_timeout_leaves_siblings_running(tmp_path, monkeypatch):
    run = RunWorkspace.create(tmp_path, "isolated-timeout")
    monkeypatch.setenv("PACE_CODEX_ENV_ROOT", str(tmp_path / "homes"))
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "auth"))
    for name in ("NL_PROOF_CLI_TIMEOUT_SECONDS", "NEWAPI_TIMEOUT_SECONDS", "LLMMELON_TIMEOUT_SECONDS"):
        monkeypatch.delenv(name, raising=False)
    prepare_role_environment(run.root, "research", instructions="Solve the assigned subtask.")
    release = tmp_path / "finish-sibling"
    heartbeat = tmp_path / "sibling-started"
    real_launch = llm._run_cli_process
    barrier = threading.Barrier(2)
    worker = """
import json, sys, time
from pathlib import Path
home, ready, release, response = sys.argv[1:]
if home.endswith("slot-0001"):
    time.sleep(30)
else:
    Path(ready).touch()
    while not Path(release).is_file():
        time.sleep(0.01)
    print(json.dumps({"type": "turn.completed"}), flush=True)
    Path(response).write_text("Sibling completed.")
"""

    def launch(command, *, env, **kwargs):
        barrier.wait(timeout=5)
        return real_launch([
            sys.executable, "-c", worker, env["CODEX_HOME"], str(heartbeat), str(release),
            command[command.index("-o") + 1],
        ], env=env, **kwargs)

    monkeypatch.setattr(llm, "_run_cli_process", launch)

    def exercise(slot, timeout):
        with parallel_role_slot(slot):
            context = call(run, "research", name="specialist", ident=f"slot-{slot}")
            return llm.CodexLLM(timeout_seconds=timeout, max_retries=0).complete_unstructured_result(
                "Use the saved inputs.", workdir=run.root, call_name="specialist",
                ledger_context=context,
            )

    with run_session(run.root), cancellable_model_calls(run.root), ThreadPoolExecutor(2) as pool:
        failed = pool.submit(exercise, 1, 1)
        sibling = pool.submit(exercise, 2, 10)
        try:
            assert failed.result(timeout=6).error_code == "timeout"
            assert heartbeat.is_file() and not sibling.done()
            assert model_failure(run.root) is None
        finally:
            release.touch()
        assert sibling.result(timeout=6).text == "Sibling completed."
