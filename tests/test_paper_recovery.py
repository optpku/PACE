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
        (directory / "build.log").write_text("private build diagnostic")
        (directory / "main.aux").write_text("private cross-reference data")
        if status == "COMPLETE":
            (directory / "main.pdf").write_bytes(b"%PDF-1.4 old")
            (directory / "references.bib").write_text("@article{ref,title={Test}}")
            (directory / "figures").mkdir()
            (directory / "figures/chart.svg").write_bytes(b"<svg/>")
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
    public = run.path(paper.PAPER_SOURCE_REF).parent
    assert {file.relative_to(public).as_posix() for file in public.rglob("*") if file.is_file()} == {
        "main.tex", "main.pdf", "references.bib", "figures/chart.svg",
    }
    assert run.path(old).with_name("build.log").read_text() == "private build diagnostic"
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


def test_build_records_final_reference_diagnostics_without_rejecting_pdf(tmp_path, monkeypatch):
    source = tmp_path / "paper"
    source.mkdir()
    (source / "main.tex").write_text("Draft")
    (source / "main.log").write_text("LaTeX Warning: Reference `stale' undefined.")
    fake_latexmk(tmp_path, monkeypatch, r"""
import sys
from pathlib import Path

outdir = Path(next(arg.split("=", 1)[1] for arg in sys.argv if arg.startswith("-outdir=")))
print("LaTeX Warning: Reference `first-pass-only' undefined.")
(outdir / "main.log").write_text(
    "Package natbib Warning: Citation `missing-cite' on page 1 undefined on input line 7.\n"
    "LaTeX Warning: Reference `eq:missing' on page 1 undefined on input line 8.\n"
    "LaTeX Warning: Reference `eq:missing' undefined.\n"
    "LaTeX Warning: There were undefined references.\n"
    "LaTeX Warning: Label(s) may have changed. Rerun to get cross-references right.\n"
)
(outdir / "main.pdf").write_bytes(b"%PDF-current")
""")
    receipt = compiler.build_paper(source)
    assert receipt["status"] == "COMPLETE"
    assert receipt["diagnostics"] == {
        "undefined_citations": ["missing-cite"],
        "undefined_references": ["eq:missing"],
        "cross_reference_warnings": ["There were undefined references", "Label(s) may have changed",
                                     "Rerun to get cross-references right"],
        "counts": {"undefined_citations": 1, "undefined_references": 1, "cross_reference_warnings": 3},
    }
    assert json.loads((source / "build.json").read_text()) == receipt
    assert (source / "main.pdf").read_bytes() == b"%PDF-current"


def fake_latexmk(tmp_path, monkeypatch, body):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    command = bin_dir / "latexmk"
    command.write_text("#!" + sys.executable + "\n" + body, encoding="utf-8")
    command.chmod(0o755)
    monkeypatch.setenv("PATH", str(bin_dir) + os.pathsep + os.environ["PATH"])


@pytest.mark.parametrize(
    ("output_location", "returncode", "expected_status"),
    [
        ("output_directory", 0, "COMPLETE"),
        ("source_directory", 0, "COMPLETE"),
        (None, 0, "FAILED"),
        ("source_directory", 1, "FAILED"),
    ],
)
def test_owned_latexmk_requires_fresh_build_output(
    tmp_path, monkeypatch, output_location, returncode, expected_status,
):
    run = RunWorkspace.create(tmp_path, "paper-build")
    source = run.write_text(run.work_ref("finalization/paper/main.tex"), "Draft")
    pdf = source.with_suffix(".pdf")
    pdf.write_bytes(b"%PDF-old")
    script = "import sys\nfrom pathlib import Path\nprint('latexmk diagnostic')\n"
    if output_location == "output_directory":
        script += (
            "outdir = next(arg.split('=', 1)[1] for arg in sys.argv if arg.startswith('-outdir='))\n"
            "(Path(outdir) / 'main.pdf').write_bytes(b'%PDF-new')\n"
        )
    elif output_location == "source_directory":
        script += "Path('main.pdf').write_bytes(b'%PDF-new')\n"
    script += f"raise SystemExit({returncode})\n"
    fake_latexmk(tmp_path, monkeypatch, script)
    owned = compiler.run_owned_process
    seen = []

    def record(command, **kwargs):
        seen.append((command, kwargs["workdir"], kwargs["kind"]))
        return owned(command, **kwargs)

    monkeypatch.setattr(compiler, "run_owned_process", record)
    assert compiler.build_paper(source.parent, workdir=run.root)["status"] == expected_status
    (command, workdir, kind), = seen
    assert command[0] == "latexmk" and "-no-shell-escape" in command
    assert workdir == run.root and kind == "latexmk"
    assert "latexmk diagnostic" in source.with_name("build.log").read_text()
    if expected_status == "COMPLETE":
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
