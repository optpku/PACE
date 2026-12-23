"""Shared writing navigation and the explicit task selected for resume."""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from pace.agents.writing import write_draft
from pace.artifacts.events import publish_progress
from pace.artifacts.results import relocate_links
from pace.artifacts.workspace import _write_json_atomic, _write_text_atomic, stage_ref, work_ref
from pace.runtime.math_format import require_math_format
from pace.runtime.prompts import materialize_run_resources
from pace.runtime.semantic import (
    ArtifactCallHandle,
    commit_artifact_call_failure,
    commit_artifact_call_success,
)


@dataclass(frozen=True)
class WritingTask:
    folder: str
    state_name: str
    output: str
    artifact: str
    source_key: str

    def state_ref(self, root: Path) -> str:
        return work_ref(root, f"state/{self.state_name}.json")

    def attempt(self, root: Path) -> str:
        base = f"{stage_ref(workdir=root, final=True)}/{self.folder}"
        index = 1 + max(
            (int(p.name[8:]) for p in (root / base).glob("attempt-*") if p.name[8:].isdigit()), default=0
        )
        ref = f"{base}/attempt-{index:04d}"
        (root / ref).mkdir(parents=True)
        return ref


TASKS = {
    "outline": WritingTask(
        "reports/outline", "research_outline", "outline.md", "research_outline", "outline_ref"
    ),
    "report": WritingTask(
        "reports/report", "research_report", "research_report.md", "research_report", "report_ref"
    ),
    "paper-outline": WritingTask(
        "papers/outline", "paper_outline", "paper_outline.md", "paper_outline", "outline_ref"
    ),
    "paper": WritingTask("papers/paper", "theory_paper", "paper/main.tex", "paper_source", "paper_ref"),
}


RESEARCH_OUTLINE_REF = "results/" + TASKS["outline"].output
PAPER_OUTLINE_REF = "results/" + TASKS["paper-outline"].output


def read_state(root: Path, ref: str) -> dict[str, Any]:
    path = Path(root) / ref
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def read_selected_outline(root, outline, default_ref, state_ref, message):
    """Inherit instructions only from the request that produced the selected outline."""
    source = (root / outline).resolve()
    parent = read_state(root, state_ref)
    current = (root / default_ref).resolve()
    saved = parent.get("outline_ref")
    if source == current and parent and not saved:
        raise ValueError("The current outline request has not delivered an outline")
    body = source.read_text(encoding="utf-8")
    if not body.strip():
        raise ValueError("Selected outline is empty")
    if saved and source in (current, (root / saved).resolve()):
        original = (root / parent["request_ref"]).read_text(encoding="utf-8")
    elif message.strip():
        original = ""
    else:
        raise ValueError("Supply --message with a standalone outline")
    return source, body, original


def run_writing_attempt(root, llm, action, state, publish) -> bool:
    """All authors save acceptance before publishing, so recovery never repeats a delivery."""
    task = TASKS[action]
    attempt = task.attempt(root)
    output_ref = f"{attempt}/{task.output}"
    diagnostic_ref = f"{attempt}/failure.json"
    name = (
        action
        if action in ("outline", "report")
        else ("theory_paper_outline" if action == "paper-outline" else "theory_paper_writer")
    )
    task_id = f"reporter-artifacts-{name}-{Path(attempt).name}"

    def accept(delivery: ArtifactCallHandle) -> None:
        source = root / output_ref
        try:
            body = source.read_text(encoding="utf-8")
            if not body.strip():
                raise ValueError(f"Writing output is empty: {output_ref}")
            require_math_format(body, markdown=source.suffix != ".tex")
        except (OSError, ValueError):
            commit_artifact_call_failure(
                delivery,
                workdir=root,
                failure_class="REPRESENTATION",
                retry_class="MODEL_REPRESENTATION",
                diagnostics_ref=diagnostic_ref,
            )
            raise
        state["accepted_source_ref"] = output_ref
        state["accepted_call"] = asdict(delivery)
        _write_json_atomic(root / task.state_ref(root), state)

    publish_progress(root, task_id=task_id, stage="reporter", status="started", final=True)
    try:
        handle = write_draft(
            llm,
            workdir=root,
            action=action,
            state=state,
            attempt=attempt,
            task_id=task_id,
            output_ref=output_ref,
            on_accept=accept,
        )
        if handle.transport_status != "SUCCESS":
            commit_artifact_call_failure(
                handle,
                workdir=root,
                failure_class="INTERFACE",
                retry_class=handle.retry_class,
                diagnostics_ref=diagnostic_ref,
            )
            raise ValueError(f"Writing transport failed: {handle.error_code}")
        publications = publish()
    except Exception as exc:
        logging.getLogger(__name__).warning("%s writing failed", action, exc_info=True)
        _write_json_atomic(
            root / diagnostic_ref,
            {
                "reason": str(exc),
                "request_ref": state["request_ref"],
                **({"outline_ref": state["outline_ref"]} if action == "report" else {}),
            },
        )
        publish_progress(root, task_id=task_id, stage="reporter", status="failed", final=True)
        return False
    publish_progress(
        root,
        task_id=task_id,
        stage="reporter",
        status="completed",
        final=True,
        publication_refs=publications,
    )
    return True


def settle_writing_call(root, state):
    if saved := state.get("accepted_call"):
        commit_artifact_call_success(
            ArtifactCallHandle(**saved),
            workdir=root,
            artifact_ref=state["accepted_source_ref"],
        )
        del state["accepted_call"]


def select_writing_task(root: Path, action: str, state_ref: str) -> None:
    _write_json_atomic(Path(root) / work_ref(root, "state/writing_task.json"), {"action": action, "state_ref": state_ref})


def active_writing_request(root: Path) -> dict[str, Any]:
    task = read_state(root, work_ref(root, "state/writing_task.json"))
    return {**task, "request": read_state(root, task["state_ref"])} if task else {}


def writing_artifacts(root: Path, *, snapshots: bool = False) -> dict[str, str]:
    from .paper import paper_artifacts

    artifacts = {}
    for action, task in TASKS.items():
        if action == "paper":
            artifacts.update(paper_artifacts(root, snapshots=snapshots))
            continue
        state = read_state(root, task.state_ref(root))
        source = state.get(task.source_key)
        ref = source if snapshots else f"results/{task.output}"
        if source and (Path(root) / ref).is_file():
            artifacts[task.artifact] = ref
            if snapshots and action == "report":
                artifacts["report_outline"] = state["outline_ref"]
    return artifacts


def pending_writing_request(root: Path) -> dict[str, Any]:
    """Select only a writing request whose own delivery is unfinished."""
    from .paper import TERMINAL_PDF_FAILURES, paper_build_status

    task = active_writing_request(root)
    if not task:
        return {}
    key = TASKS[task["action"]].artifact
    artifacts = writing_artifacts(root)
    if task["request"].get("accepted_source_ref") or key not in artifacts:
        return task
    if (
        task["action"] == "paper"
        and "paper_pdf" not in artifacts
        and paper_build_status(root) not in TERMINAL_PDF_FAILURES
    ):
        return task
    return {}


def complete_writing(ws, action, llm):
    from .paper import TheoryPaperWriter, paper_artifacts

    root = ws.root
    if action == "paper":
        if not TheoryPaperWriter(llm=llm, workdir=root).update():
            raise ValueError("paper failed; resume its saved writing task")
        return root / paper_artifacts(root)["paper_source"]

    task = TASKS[action]
    state_ref = task.state_ref(root)
    state = read_state(root, state_ref)
    destination = root / "results" / task.output

    def publish():
        source_ref = state.get("accepted_source_ref") or state[task.source_key]
        settle_writing_call(root, state)
        source = root / source_ref
        _write_text_atomic(
            destination, relocate_links(source.read_text(encoding="utf-8"), source, destination)
        )
        state[task.source_key] = source_ref
        state.pop("accepted_source_ref", None)
        _write_json_atomic(root / state_ref, state)
        refs = {task.artifact: source_ref}
        if action == "report":
            refs["report_outline"] = state["outline_ref"]
        return refs

    if state.get("accepted_source_ref") or state.get(task.source_key):
        if state.get("accepted_source_ref") or not destination.is_file():
            publish()
    elif not run_writing_attempt(root, llm, action, state, publish):
        raise ValueError(f"{action} failed; resume its saved writing task")
    return destination


def prepare_writing_request(ws, problem, *, action, outline_ref, requirements, resource_variant):
    if action not in TASKS:
        raise ValueError(f"Unknown writing action: {action}")
    root = ws.root
    task = TASKS[action]
    message = problem.text
    state = {task.source_key: ""}
    if action in ("outline", "paper-outline"):
        if not message.strip():
            raise ValueError("Outline writing request must not be empty")
        attempt = task.attempt(root)
        request = f"# 本次用户输入\n\n{message}\n\n# 附加要求\n\n{requirements}\n"
    else:
        paper = action == "paper"
        parent = TASKS["paper-outline" if paper else "outline"]
        default = PAPER_OUTLINE_REF if paper else RESEARCH_OUTLINE_REF
        source, body, original = read_selected_outline(
            root, outline_ref or default, default, parent.state_ref(root), message
        )
        attempt = task.attempt(root)
        frozen = f"{attempt}/{parent.output}"
        _write_text_atomic(root / frozen, relocate_links(body, source, root / frozen))
        state["outline_ref"] = frozen
        if paper:
            state["build_ref"] = ""
        title = "论文" if paper else "报告"
        default_message = "依据选定提纲完成理论论文。" if paper else "依据选定提纲完成完整研究报告。"
        request = (
            f"# 提纲阶段的原始写作要求\n\n{original}\n\n" if original else ""
        ) + f"# 本次{title}要求\n\n{message or default_message}\n\n# 本次附加要求\n\n{requirements}\n"
    state["request_ref"] = f"{attempt}/writing_request.md"
    state["resources_ref"] = f"{attempt}/resources"
    _write_text_atomic(root / state["request_ref"], request)
    materialize_run_resources(
        root, resource_variant=resource_variant, destination=root / state["resources_ref"],
        include_reasatlas=False,
    )
    state_ref = task.state_ref(root)
    _write_json_atomic(root / state_ref, state)
    select_writing_task(root, action, state_ref)
    return state["request_ref"]
