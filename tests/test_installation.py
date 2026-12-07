import json
import subprocess

import pytest

from pace.cli import main
from pace.runtime.paper import build_paper
from pace.runtime.prompts import materialize_run_resources, validate_resource_snapshot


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
