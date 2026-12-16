"""Recover accepted theory manuscripts and publish the latest usable paper bundle."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from pace.artifacts.events import publish_progress
from pace.artifacts.workspace import _write_json_atomic
from pace.orchestrator.writing.tasks import TASKS, read_state, run_writing_attempt, settle_writing_call
from pace.runtime.paper import build_paper, paper_delivery_files, paper_delivery_path

PAPER_SOURCE_REF = "results/" + TASKS["paper"].output
paper_state_ref = TASKS["paper"].state_ref
TERMINAL_PDF_FAILURES = frozenset({"FAILED", "UNAVAILABLE"})


def paper_artifacts(root: Path, *, snapshots: bool = False) -> dict[str, str]:
    root = Path(root)
    state = read_state(root, paper_state_ref(root))
    draft = state.get("paper_ref")
    if not draft or not (root / draft).is_file():
        return {}
    status = _paper_build_status(root, state, draft)
    published = root / PAPER_SOURCE_REF
    # The reading view can still contain a previous successful bundle. Use
    # this draft's source and receipt whenever that bundle was retained.
    use_published = (
        not snapshots and published.is_file() and (status == "COMPLETE") == _nonempty_pdf(published.parent)
    )
    ref = PAPER_SOURCE_REF if use_published else draft
    source = root / ref
    result = {"paper_source": ref}
    if source.with_name("references.bib").is_file():
        result["paper_bibliography"] = str(Path(ref).with_name("references.bib"))
    if status == "COMPLETE" and _built_pdf((root / draft).parent):
        pdf_ref = ref if _nonempty_pdf(source.parent) else draft
        result["paper_pdf"] = str(Path(pdf_ref).with_suffix(".pdf"))
    if snapshots:
        result["paper_used_outline"] = state["outline_ref"]
    return result


def paper_build_status(root: Path) -> str:
    state = read_state(root, paper_state_ref(root))
    return _paper_build_status(root, state, state.get("paper_ref"))


def _paper_build_status(root: Path, state: dict[str, Any], source_ref: str | None) -> str:
    if not source_ref or state.get("build_ref") != str(Path(source_ref).with_name("build.json")):
        return ""
    return read_state(root, state["build_ref"]).get("status", "")


class TheoryPaperWriter:
    """The Host persists instructions and files; the author chooses the content."""

    def __init__(self, *, llm: Any, workdir: Path) -> None:
        self.llm, self.workdir = llm, Path(workdir)

    def update(self) -> bool:
        state_ref = paper_state_ref(self.workdir)
        state = read_state(self.workdir, state_ref)

        def publish():
            source_ref = state.get("accepted_source_ref") or state["paper_ref"]
            settle_writing_call(self.workdir, state)
            self._build_delivery(source_ref, state)
            state.pop("accepted_source_ref", None)
            _write_json_atomic(self.workdir / state_ref, state)
            return paper_artifacts(self.workdir, snapshots=True)

        if not state.get("accepted_source_ref") and not state.get("paper_ref"):
            return run_writing_attempt(self.workdir, self.llm, "paper", state, publish)
        if state.get("accepted_source_ref") or (
            _paper_build_status(self.workdir, state, state["paper_ref"]) not in TERMINAL_PDF_FAILURES
            and "paper_pdf" not in paper_artifacts(self.workdir)
        ):
            publish_progress(
                self.workdir,
                task_id="reporter-artifacts-paper-build",
                stage="reporter",
                status="completed",
                final=True,
                publication_refs=publish(),
            )
        return True

    def _build_delivery(self, source_ref: str, state: dict[str, Any]) -> None:
        directory = (self.workdir / source_ref).parent
        build_ref = f"{Path(source_ref).parent}/build.json"
        if state.get("build_ref") != build_ref:
            # The author can write throughout the source bundle. Only trust a
            # build receipt produced after the Host takes ownership of this draft.
            (self.workdir / build_ref).unlink(missing_ok=True)
            state["build_ref"] = build_ref
            _write_json_atomic(self.workdir / paper_state_ref(self.workdir), state)
        if _paper_build_status(
            self.workdir, state, source_ref
        ) not in TERMINAL_PDF_FAILURES and not _built_pdf(directory):
            build_paper(directory, workdir=self.workdir)
        state["paper_ref"] = source_ref
        destination = (self.workdir / PAPER_SOURCE_REF).parent
        if _nonempty_pdf(destination) and not _built_pdf(directory):
            # Remove obsolete diagnostic files from older reader bundles.
            for path in destination.rglob("*"):
                if path.is_file() and not paper_delivery_path(path.relative_to(destination)):
                    path.unlink()
            return  # Keep the last successful reader bundle; the new source is in its attempt.
        if destination.exists():
            shutil.rmtree(destination)
        for source in paper_delivery_files(directory, include_pdf=_built_pdf(directory)):
            target = destination / source.relative_to(directory)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)


def _built_pdf(directory: Path) -> bool:
    return _nonempty_pdf(directory) and read_state(directory, "build.json").get("status") == "COMPLETE"


def _nonempty_pdf(directory: Path) -> bool:
    pdf = directory / "main.pdf"
    return pdf.is_file() and pdf.stat().st_size > 0
