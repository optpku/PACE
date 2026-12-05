"""Compile saved LaTeX and keep the PDF and build diagnostics."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from pace.artifacts.workspace import _write_json_atomic, _write_text_atomic


def build_paper(directory: Path) -> dict[str, str]:
    directory = Path(directory).resolve()
    pdf = directory / "main.pdf"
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
            compiled = subprocess.run(
                command,
                cwd=directory,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                errors="replace",
                timeout=720,
            )
            log += compiled.stdout + compiled.stderr
            if compiled.returncode:
                raise RuntimeError(f"latexmk exited with {compiled.returncode}")
            built_pdf = build / "main.pdf"
            if built_pdf.is_file() and built_pdf.stat().st_size:
                shutil.copyfile(built_pdf, pdf)
            # ReasLab remote-exec overrides -outdir and publishes beside main.tex.
            elif not pdf.is_file() or not pdf.stat().st_size:
                raise RuntimeError("latexmk did not produce a PDF")
    except FileNotFoundError as exc:
        status, reason = ("UNAVAILABLE", str(exc))
    except (OSError, subprocess.TimeoutExpired, RuntimeError) as exc:
        status, reason = ("FAILED", str(exc))
    if status != "COMPLETE":
        pdf.unlink(missing_ok=True)
    _write_text_atomic(directory / "build.log", f"{log}\n{reason}\n")
    result = {"status": status, "reason": reason}
    _write_json_atomic(directory / "build.json", result)
    return result
