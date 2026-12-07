"""Compile saved LaTeX and keep the PDF and build diagnostics."""

from __future__ import annotations

import re
import shutil
import subprocess
from collections.abc import Iterator
from fnmatch import fnmatch
from pathlib import Path
from tempfile import TemporaryDirectory, TemporaryFile
from typing import Any

from pace.artifacts.workspace import write_json_atomic, write_text_atomic
from pace.runtime.processes import run_owned_process

_TEX_AUX_SUFFIXES = frozenset({
    ".aux", ".log", ".bbl", ".blg", ".bcf", ".fls", ".fdb_latexmk", ".out",
    ".toc", ".lof", ".lot", ".idx", ".ilg", ".ind", ".nav", ".snm", ".xdv",
    ".dvi", ".synctex", ".run.xml", ".synctex.gz",
})
_UNDEFINED = re.compile(
    r"\b(Citation|Reference)\s+[`'\"]([^`'\"\r\n]+)['\"]"
    r"(?:\s+on page\s+\S+)?\s+(?:is\s+)?undefined\b",
    re.IGNORECASE,
)
_CROSS_REFERENCES = re.compile(
    r"There were undefined (?:references|citations)|Label\(s\) may have changed"
    r"|Rerun to get cross-references right",
    re.IGNORECASE,
)


def paper_delivery_path(relative: Path, *, include_pdf: bool = True) -> bool:
    """Select reader-facing TeX sources and assets from a paper directory."""
    name = relative.name.lower()
    if len(relative.parts) == 1 and not include_pdf and name in {"main.pdf", "paper.pdf"}:
        return False
    return (
        not any(part.startswith((".", "_minted")) for part in relative.parts)
        and name not in {"build.json", "build.stdout", "build.stderr", "latex-source.zip"}
        and not any(fnmatch(name, pattern) for pattern in ("build*.txt", "*-rendered.txt"))
        and not name.endswith(tuple(_TEX_AUX_SUFFIXES))
    )


def paper_delivery_files(directory: Path, *, include_pdf: bool = True) -> Iterator[Path]:
    """Iterate the paper bundle without following symlinks or build byproducts."""
    for path in sorted(directory.rglob("*")):
        if (paper_delivery_path(path.relative_to(directory), include_pdf=include_pdf)
                and not path.is_symlink() and path.is_file()):
            yield path


def _log_identity(path: Path) -> tuple[int, int, int] | None:
    try:
        info = path.stat()
    except OSError:
        return None
    return info.st_ino, info.st_mtime_ns, info.st_size


def _reference_diagnostics(log: str) -> dict[str, Any]:
    citations: dict[str, None] = {}
    references: dict[str, None] = {}
    for kind, key in _UNDEFINED.findall(log):
        (citations if kind.lower() == "citation" else references)[key] = None
    diagnostics = {
        "undefined_citations": list(citations),
        "undefined_references": list(references),
        "cross_reference_warnings": list(dict.fromkeys(_CROSS_REFERENCES.findall(log))),
    }
    return {**diagnostics, "counts": {key: len(values) for key, values in diagnostics.items()}}


def build_paper(directory: Path, *, workdir: Path | None = None) -> dict[str, Any]:
    directory = Path(directory).resolve()
    pdf = directory / "main.pdf"
    receipt = directory / "build.json"
    receipt.unlink(missing_ok=True)
    pdf.unlink(missing_ok=True)
    status, reason = ("COMPLETE", "")
    log = ""
    final_tex_log = ""
    source_log = directory / "main.log"
    previous_log = _log_identity(source_log)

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
                    for candidate in (build / "main.log", source_log):
                        identity = _log_identity(candidate)
                        if identity and identity[2] and (candidate != source_log or identity != previous_log):
                            try:
                                final_tex_log = candidate.read_text(encoding="utf-8", errors="replace")
                            except OSError:
                                continue
                            break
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
    write_text_atomic(directory / "build.log", f"{log}\n{reason}\n")
    result = {"status": status, "reason": reason, "diagnostics": _reference_diagnostics(final_tex_log or log)}
    write_json_atomic(receipt, result)
    return result
