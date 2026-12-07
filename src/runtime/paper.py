"""Compile saved LaTeX and keep the PDF and build diagnostics."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory, TemporaryFile

from pace.artifacts.workspace import _write_json_atomic, _write_text_atomic
from pace.runtime.processes import run_owned_process


def build_paper(directory: Path, *, workdir: Path | None = None) -> dict[str, str]:
    directory = Path(directory).resolve()
    pdf = directory / "main.pdf"
    receipt = directory / "build.json"
    receipt.unlink(missing_ok=True)
    pdf.unlink(missing_ok=True)
    status, reason = ("COMPLETE", "")
    log = ""

    try:
        with TemporaryDirectory(
            prefix="paper-build-", dir=directory.parent
        ) as temporary:
            build = Path(temporary)
            command = [
                "latexmk",
                "-norc",
                "-xelatex",
                "-interaction=nonstopmode",
                "-halt-on-error",
                "-no-shell-escape",
                f"-outdir=../{build.name}",
                "main.tex",
            ]
            log = "$ " + " ".join(command) + "\n"
            with TemporaryFile(
                mode="w+", encoding="utf-8", errors="replace", dir=build
            ) as output:
                try:
                    compiled = run_owned_process(
                        command,
                        workdir=workdir or directory,
                        cwd=directory,
                        env=None,
                        input="",
                        stdout=output,
                        stderr=subprocess.STDOUT,
                        timeout=720,
                        kind="latexmk",
                    )
                finally:
                    output.seek(0)
                    log += output.read()
            if compiled.returncode:
                raise RuntimeError(f"latexmk exited with {compiled.returncode}")
            built_pdf = build / "main.pdf"
            if not built_pdf.is_file() or not built_pdf.stat().st_size:
                raise RuntimeError("latexmk did not produce a PDF")
            shutil.copyfile(built_pdf, pdf)
    except FileNotFoundError as exc:
        status, reason = ("UNAVAILABLE", str(exc))
    except (OSError, subprocess.TimeoutExpired, RuntimeError) as exc:
        status, reason = ("FAILED", str(exc))
    if status != "COMPLETE":
        pdf.unlink(missing_ok=True)
    _write_text_atomic(directory / "build.log", f"{log}\n{reason}\n")
    result = {"status": status, "reason": reason}
    _write_json_atomic(receipt, result)
    return result
