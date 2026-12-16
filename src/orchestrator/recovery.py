"""Application recovery selects the run; its Director owns the saved turn."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any

from pace.artifacts.setup import load_setup
from pace.artifacts.workspace import RunWorkspace
from pace.contracts.research.memory import enabled
from pace.orchestrator.memory import commit_research_memory, refresh_memory_index
from pace.orchestrator.writing.tasks import active_writing_request, complete_writing
from pace.pipeline_types import PipelineResult
from pace.runtime.input_protection import recover_open_input_snapshots

if TYPE_CHECKING:
    from pace.pipeline import ProofPipeline


class RecoveryError(RuntimeError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def resume_existing_run(
    ws: RunWorkspace,
    pipeline: ProofPipeline,
    *,
    writing: dict[str, Any],
    finalize: bool,
) -> PipelineResult | Path:
    """Resume under the same execution lock used to select the saved config."""
    from pace.agents.director.recovery import load_turn_checkpoint

    recover_open_input_snapshots(ws.root)
    try:
        setup = load_setup(ws.root)
    except (OSError, ValueError, TypeError) as exc:
        raise RecoveryError("invalid_setup_checkpoint", str(exc)) from exc

    # Restore parent-committed handoffs even on a terminal shortcut.
    if (setup is None or setup["phase"] == "READY") and enabled(ws.root):
        try:
            commit_research_memory(ws.root)
            refresh_memory_index(ws.root)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise RecoveryError("invalid_research_memory", str(exc)) from exc

    if writing:
        if finalize:
            raise RecoveryError(
                "finalization_requires_research_boundary", "--finalize requires a research turn"
            )
        if writing != active_writing_request(ws.root):
            raise RecoveryError("invalid_writing_checkpoint", "the writing request changed before resume")
        with pipeline.session(ws, writing_request_ref=writing["request"]["request_ref"]):
            return complete_writing(ws, writing["action"], pipeline.director.models.writing)

    saved = load_turn_checkpoint(ws, setup)
    if isinstance(saved, PipelineResult):
        return saved
    action, checkpoint = saved
    with pipeline.session(ws):
        return pipeline.director.resume(ws, checkpoint, action, finalize=finalize)
