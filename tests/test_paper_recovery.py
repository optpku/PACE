import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from pace import cli
from pace.artifacts.events import read_events
from pace.artifacts.workspace import RunWorkspace
from pace.orchestrator.writing import paper
from pace.orchestrator.writing.tasks import pending_writing_request, select_writing_task
from pace.runtime import paper as compiler
from pace.runtime.processes import cancellable_model_calls


@pytest.mark.parametrize("failure", ["FAILED", "UNAVAILABLE"])
def test_failed_second_pdf_preserves_new_source_and_resumes_math(
    tmp_path, monkeypatch, capsys, failure,
):
    run = RunWorkspace.create(tmp_path, "resume-paper")
    run.write_text(run.work_ref("input/problem.md"), "Prove the original problem.")
    run.write_json(run.work_ref("state/proof_state.json"), {"engine": "proof", "phase": "FINALIZE"})
    run.write_json(run.work_ref("final_report.json"), {
        "schema_version": "final_report/v8", "run_status": "completed", "result": "FAILED",
        "target_contract_unavailable": True, "artifact_refs": {}, "proof_binding": {},
    })
    state_ref = paper.paper_state_ref(run.root)
    old = run.work_ref("finalization/papers/paper/attempt-0001/paper/main.tex")
    new = run.work_ref("finalization/papers/paper/attempt-0002/paper/main.tex")
    run.write_text(old, "Old manuscript")
    run.write_text(new, "New manuscript")
    calls = []

    def build(directory, *, workdir):
        assert workdir == run.root
        calls.append(directory)
        status = "COMPLETE" if directory == run.path(old).parent else failure
        (directory / "build.json").write_text(json.dumps({"status": status}))
        if status == "COMPLETE":
            (directory / "main.pdf").write_bytes(b"%PDF-1.4 old")
        return {"status": status}

    monkeypatch.setattr(paper, "build_paper", build)
    writer = paper.TheoryPaperWriter(llm=None, workdir=run.root)
    for source in (old, new):
        run.write_json(state_ref, {
            "accepted_source_ref": source,
            "outline_ref": run.work_ref("input/outline.md"),
            "request_ref": run.work_ref("input/request.md"),
        })
        select_writing_task(run.root, "paper", state_ref)
        assert writer.update()
    assert run.path(paper.PAPER_SOURCE_REF).read_text() == "Old manuscript"
    assert paper.paper_artifacts(run.root) == {"paper_source": new}
    assert "paper_pdf" not in paper.paper_artifacts(run.root, snapshots=True)
    assert not pending_writing_request(run.root)
    assert writer.update()
    assert len(calls) == 2

    assert cli.main(["resume", "--run-dir", str(run.root), "--json"]) == 0
    completed = json.loads(capsys.readouterr().out.splitlines()[-1])
    assert completed["event"] == "run_completed"
    assert completed["paper_source"] == str(run.path(new)) and not completed["paper_pdf"]
    assert len(calls) == 2

    # Losing the latest build receipt is an interrupted delivery.
    run.path(new).with_name("build.json").unlink()
    assert pending_writing_request(run.root)["action"] == "paper"


def fake_latexmk(tmp_path, monkeypatch, body):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    command = bin_dir / "latexmk"
    command.write_text("#!" + sys.executable + "\n" + body, encoding="utf-8")
    command.chmod(0o755)
    monkeypatch.setenv("PATH", str(bin_dir) + os.pathsep + os.environ["PATH"])


@pytest.mark.parametrize("publish", [True, False])
def test_owned_latexmk_requires_fresh_build_output(tmp_path, monkeypatch, publish):
    run = RunWorkspace.create(tmp_path, "paper-build")
    source = run.write_text(run.work_ref("finalization/paper/main.tex"), "Draft")
    pdf = source.with_suffix(".pdf")
    pdf.write_bytes(b"%PDF-old")
    script = "print('latexmk diagnostic')\n"
    if publish:
        script += (
            "import sys\n"
            "from pathlib import Path\n"
            "outdir = next(arg.split('=', 1)[1] for arg in sys.argv if arg.startswith('-outdir='))\n"
            "(Path(outdir) / 'main.pdf').write_bytes(b'%PDF-new')\n"
        )
    fake_latexmk(tmp_path, monkeypatch, script)
    owned = compiler.run_owned_process
    seen = []

    def record(command, **kwargs):
        seen.append((command, kwargs["workdir"], kwargs["kind"]))
        return owned(command, **kwargs)

    monkeypatch.setattr(compiler, "run_owned_process", record)
    assert compiler.build_paper(source.parent, workdir=run.root)["status"] == (
        "COMPLETE" if publish else "FAILED"
    )
    (command, workdir, kind), = seen
    assert command[0] == "latexmk" and "-no-shell-escape" in command
    assert workdir == run.root and kind == "latexmk"
    assert "latexmk diagnostic" in source.with_name("build.log").read_text()
    if publish:
        assert pdf.read_bytes() == b"%PDF-new"
    else:
        assert not pdf.exists()


def test_cancel_owned_latexmk_stops_detached_child(tmp_path, monkeypatch):
    run = RunWorkspace.create(tmp_path, "cancel-build")
    source = run.write_text(run.work_ref("finalization/paper/main.tex"), "Draft")
    source.with_suffix(".pdf").write_bytes(b"%PDF-1.4 old")
    source.with_name("build.json").write_text('{"status":"COMPLETE"}')
    fake_latexmk(tmp_path, monkeypatch, """
import subprocess, sys, time
from pathlib import Path
child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"],
                         start_new_session=True)
Path("child.pid").write_text(str(child.pid) + "\\n")
time.sleep(30)
""")
    marker = source.with_name("child.pid")
    with cancellable_model_calls(run.root) as calls, ThreadPoolExecutor(1) as pool:
        future = pool.submit(compiler.build_paper, source.parent, workdir=run.root)
        deadline = time.monotonic() + 5
        try:
            while time.monotonic() < deadline:
                if marker.is_file() and marker.read_text().endswith("\n"):
                    break
                time.sleep(0.01)
            pid = int(marker.read_text())
        finally:
            calls.cancel()
        with pytest.raises(KeyboardInterrupt):
            future.result(timeout=5)

    process = Path(f"/proc/{pid}/stat")
    if process.is_file():
        assert process.read_text().rsplit(")", 1)[1].split()[0] == "Z"
    assert not source.with_name("build.json").exists()
    assert not source.with_suffix(".pdf").exists()
    assert any(row["event_kind"] == "HOST_TOOL_PROCESS_FINISHED" for row in read_events(run.root))
