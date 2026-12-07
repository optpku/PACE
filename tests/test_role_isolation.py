import json
import os
import sys
from pathlib import Path

import pytest

from pace.artifacts.calls import begin_call
from pace.artifacts.events import append_event
from pace.artifacts.workspace import RunWorkspace, is_rci_critic_material
from pace.runtime.agent_environment import prepare_role_environment, role_home
from pace.runtime.llm import CodexLLM, TransportFailure, TransportSuccess
from pace.runtime.schema import INTEGER, STRING, closed_object


def restricted_call(tmp_path, monkeypatch, role, *, ending="complete"):
    run = RunWorkspace.create(tmp_path, "task")
    monkeypatch.setenv("PACE_CODEX_ENV_ROOT", str(tmp_path / "homes"))
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "auth"))
    monkeypatch.setenv("NL_PROOF_CLI_MAX_RETRIES", "0")
    monkeypatch.setenv("REMOTE_EXEC_ADDR", "offline-fixture")
    monkeypatch.setenv("REMOTE_EXEC_AUTH_TOKEN", "offline-fixture")
    other_bin = tmp_path / "remote-python"
    other_bin.mkdir()
    for alias in ("python", "python3"):
        forwarding_stub = other_bin / alias
        forwarding_stub.write_text("#!/bin/sh\nexit 97\n", encoding="utf-8")
        forwarding_stub.chmod(0o755)
    monkeypatch.setenv("PATH", str(other_bin) + os.pathsep + os.environ["PATH"])
    prepare_role_environment(run.root, role, instructions="Check exactly the supplied statement.")
    home = role_home(run.root, role)
    (home / "session.json").write_text('{"thread_id":"old-private-thread"}')
    (home / "history.jsonl").write_text("Private earlier role history.")
    critic = run.work_ref("round1/rci/attempt_001/002_mechanism_critic/review.md")
    original = run.work_ref("input/problem.md")
    scratch_input = run.work_ref("round1/rci/attempt_001/001_conjecture_explorer/probe_task.md")
    accepted = scratch_input if "probe" in role else original
    hidden = (critic, "memory/private.md", "history/previous.md", run.work_ref("input/request.md"))
    if "probe" in role:
        hidden = (*hidden, original)
    for ref in hidden:
        run.write_text(ref, "Private data")
    run.write_text(accepted, "An authorized input")
    unlisted = run.write_text("unlisted.txt", "Other data")
    output_ref = run.work_ref("round1/verified.md")
    output_dir = run.work_ref("round1/verification")
    run.write_text(output_ref, "Last accepted version")
    role_config = {"agent_home": str(home), "task_id": "review"}
    call_ref = begin_call(run.root, call_id="review", role=role, stage="REVIEW",
                          prompt="Read the authorized input.", metadata=role_config)
    append_event(run.root, "SEMANTIC_CALL_STARTED", call_id="review", call_ref=call_ref,
                 role=role, call_name="review")
    launcher = tmp_path / "fake-codex.py"
    launcher.write_text(f"#!{sys.executable}\n" + f"""
import json
import os
import subprocess
import sys
from pathlib import Path

root = Path({str(run.root)!r})
previous_home = Path({str(home)!r})
accepted = Path({accepted!r})
output = Path({output_ref!r})
output_dir = Path({output_dir!r})
hidden = {hidden!r}

def expect_denied(action):
    try:
        action()
    except PermissionError:
        return
    raise AssertionError("the kernel allowed an operation outside the role's view")

assert "--ephemeral" in sys.argv and "resume" not in sys.argv
assert not any(key.startswith("REMOTE_EXEC_") for key in os.environ)
assert Path(sys.argv[sys.argv.index("-C") + 1]) == Path.cwd()
config_home = Path(os.environ["CODEX_HOME"])
assert (config_home / "AGENTS.md").read_text() == "Check exactly the supplied statement."
assert not (config_home / "session.json").exists()
expect_denied(lambda: (previous_home / "history.jsonl").read_bytes())
assert accepted.read_text() == "An authorized input"
expect_denied(lambda: accepted.write_text("Changed immutable input"))
expect_denied(accepted.unlink)
expect_denied(lambda: (root / accepted).read_text())
for current in hidden:
    assert not Path(current).exists()
    assert Path(current) not in Path(current).parent.glob("*")
    expect_denied(lambda: (root / current).read_text())
    expect_denied(lambda: list((root / current).parent.iterdir()))
expect_denied(lambda: Path({str(unlisted)!r}).read_text())
expect_denied(lambda: Path("other-output.md").write_text("outside output declaration"))
ssl_config = Path("/etc/ssl/openssl.cnf")
if ssl_config.is_file():
    assert ssl_config.read_bytes()
scratch = Path(os.environ["TMPDIR"])
script = scratch / "calculate.py"
script.write_text("from math import comb\\nprint(comb(10, 3))\\n")
for interpreter in ("python", "python3"):
    assert subprocess.check_output([interpreter, str(script)], text=True).strip() == "120"
value = subprocess.check_output(["python3", str(script)], text=True).strip()
output.write_text(value)
(output_dir / "details.md").write_text("The recomputation used Python.")
if {ending!r} == "linked":
    (output_dir / "unsafe.md").symlink_to(scratch / "calculate.py")
response = Path(sys.argv[sys.argv.index("-o") + 1])
response.write_text(json.dumps({{"value": int(value), "view": str(Path.cwd()), "home": str(config_home)}}))
if {ending!r} == "failed":
    print(json.dumps({{"type": "turn.failed", "error": {{"message": "fixture failed"}}}}), flush=True)
    sys.exit(1)
print(json.dumps({{"type": "turn.completed"}}), flush=True)
""", encoding="utf-8")
    launcher.chmod(0o755)
    assert is_rci_critic_material(critic)
    result = CodexLLM(cli_path=str(launcher), max_retries=0).complete_structured_result(
        "Read the authorized input.", workdir=run.root, call_name="review",
        output_schema=closed_object({"value": INTEGER, "view": STRING, "home": STRING}),
        ledger_context={
            "call_id": "review", "call_ref": call_ref, "role": role,
            "input_refs": [accepted, critic],
            "archive_refs": list(hidden) if "probe" in role else [critic],
            "output_refs": [output_ref], "output_dirs": [output_dir],
        },
    )
    return run, result, accepted, output_ref, output_dir


@pytest.mark.parametrize("role", [
    "finding_verifier", "math_verifier_kernel", "proof_contract_auditor",
    "rci_blind_prover_probe", "rci_refute_prover_probe",
])
def test_restricted_role_uses_kernel_view_and_publishes_only_declared_outputs(
    tmp_path, monkeypatch, role,
):
    run, result, accepted, output, folder = restricted_call(tmp_path, monkeypatch, role)
    stderr = (result.artifact_dir / "stderr.txt").read_text()
    assert isinstance(result, TransportSuccess), (result, stderr)
    payload = json.loads(result.text)
    assert payload["value"] == 120
    assert not Path(payload["view"]).exists()
    assert not Path(payload["home"]).exists()
    assert run.path(accepted).read_text() == "An authorized input"
    assert run.path(output).read_text() == "120"
    assert run.path(f"{folder}/details.md").is_file()
    assert not run.path("other-output.md").exists()
    assert list(result.artifact_dir.parent.parent.glob("protected_inputs/manifest.json"))


@pytest.mark.parametrize("ending", ["failed", "linked"])
def test_restricted_role_rejects_failed_or_unsafe_results_before_publication(tmp_path, monkeypatch, ending):
    run, result, _, output, folder = restricted_call(
        tmp_path, monkeypatch, "math_verifier_kernel", ending=ending,
    )
    assert isinstance(result, TransportFailure)
    if ending == "linked":
        assert "symlink" in result.diagnostics[0]["message"]
    else:
        assert "fixture failed" in json.dumps(result.diagnostics)
    assert run.path(output).read_text() == "Last accepted version"
    assert not list(run.path(folder).glob("*"))
