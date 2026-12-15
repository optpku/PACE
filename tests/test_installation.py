import json
import subprocess

import pytest

from pace.cli import main
from pace.agents import research
from pace.agents.prompt_composer import delivery_instruction
from pace.artifacts.workspace import RunWorkspace
from pace.runtime.paper import build_paper
from pace.runtime.prompts import materialize_run_resources, prompt_root, validate_resource_snapshot


def test_list_problems_in_empty_workspace(tmp_path, capsys):
    assert main(["problems", "--output", str(tmp_path), "--json"]) == 0
    assert json.loads(capsys.readouterr().out) == []


@pytest.mark.parametrize("variant", ["standard", "weak"])
def test_installed_resources_create_a_complete_snapshot(tmp_path, monkeypatch, variant):
    monkeypatch.delenv("PACE_REASATLAS_SKILL_DIR", raising=False)
    snapshot = tmp_path / "resources"
    materialize_run_resources(tmp_path, resource_variant=variant, destination=snapshot)
    validate_resource_snapshot(snapshot, resource_variant=variant)
    manifest = json.loads((snapshot / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["resource_variant"] == variant
    assert "skills/construct-counterexamples/scripts/cycle_spectrum.py" in manifest["files"]
    for kind, skill in [("report", "research-report-composition"), ("paper", "theory-paper-composition")]:
        author = snapshot / "prompts" / f"{kind}_writer" / "writer.md"
        assert skill in author.read_text(encoding="utf-8")
        composition = snapshot / "skills" / skill / "SKILL.md"
        ref = "../mathematical-claim-preservation/SKILL.md"
        assert ref in composition.read_text(encoding="utf-8")
        assert (composition.parent / ref).is_file()


@pytest.mark.parametrize("variant", ["standard", "weak"])
def test_research_reply_contract_respects_the_current_task(tmp_path, monkeypatch, variant):
    monkeypatch.delenv("PACE_REASATLAS_SKILL_DIR", raising=False)
    ws = RunWorkspace.create(tmp_path, "handoff")
    materialize_run_resources(ws.root, resource_variant=variant)
    fixed = research.build_instructions(workdir=ws.root, resources=prompt_root(ws.root), mode="research")
    assert "Return the assigned path when finished." not in fixed
    assert "JSON receipt" in fixed and "no reply format is specified" in fixed
    task = delivery_instruction(ws.root, {"direct_progress": variant == "standard"}, with_reporter=True)
    if variant == "standard":
        assert "LOCAL_RESULT" in task and "METHOD_OBSTRUCTION" in task
    else:
        assert "A separate Reporter" in task and "Do not write a delta" in task


@pytest.mark.parametrize(
    ("output_location", "returncode", "expected_status"),
    [
        ("output_directory", 0, "COMPLETE"),
        ("source_directory", 0, "COMPLETE"),
        (None, 0, "FAILED"),
        ("source_directory", 1, "FAILED"),
    ],
)
def test_paper_build_collects_the_current_pdf(
    tmp_path, monkeypatch, output_location, returncode, expected_status
):
    source = tmp_path / "paper"
    source.mkdir()
    pdf = source / "main.pdf"
    pdf.write_bytes(b"%PDF-previous")
    current_pdf = b"%PDF-current"

    def compile_paper(command, *, cwd, stdout, **_options):
        assert not pdf.exists()
        stdout.write("Compiler transcript\n")
        if output_location == "output_directory":
            outdir = next(arg.split("=", 1)[1] for arg in command if arg.startswith("-outdir="))
            (cwd / outdir / pdf.name).write_bytes(current_pdf)
        elif output_location == "source_directory":
            (cwd / pdf.name).write_bytes(current_pdf)
        return subprocess.CompletedProcess(command, returncode)

    monkeypatch.setattr("pace.runtime.paper.run_owned_process", compile_paper)
    receipt = build_paper(source)

    assert receipt["status"] == expected_status
    assert json.loads((source / "build.json").read_text(encoding="utf-8")) == receipt
    assert "Compiler transcript" in (source / "build.log").read_text(encoding="utf-8")
    if expected_status == "COMPLETE":
        assert pdf.read_bytes() == current_pdf
    else:
        assert not pdf.exists()
