"""Public Core operations used by external adapters such as PACE-web."""

from pace.agents.rci.roles import ROLE_BINDINGS
from pace.agents.web_reporter import build_prompt as build_web_reporter_prompt, run as run_web_reporter
from pace.artifacts.calls import select_reader_attempts
from pace.artifacts.events import listen_events, read_events
from pace.artifacts.results import (
    FINDINGS_LIBRARY_REF,
    READER_CATALOG_REF,
    finding_entries,
    relocate_links,
)
from pace.artifacts.workspace import (
    CURRENT_TURN_REF,
    RunWorkspace,
    artifact_attempt,
    current_turn,
    problem_title,
    reader_artifact_path,
    sanitize_id,
    stage_directories,
    utc_now,
    work_ref,
    write_json_atomic,
    write_text_atomic,
)
from pace.orchestrator.writing.paper import TERMINAL_PDF_FAILURES, paper_build_status
from pace.orchestrator.writing.tasks import active_writing_request, pending_writing_request, writing_artifacts
from pace.reporting.terminal_report import validate_terminal_artifact
from pace.runtime.agent_environment import role_home
from pace.runtime.llm import RETRY_CONFIGURATION, build_llm, classify_model_error
from pace.runtime.math_format import require_math_format
from pace.runtime.paper import paper_delivery_files, paper_delivery_path
from pace.runtime.processes import terminate_process_tree
from pace.runtime.semantic import commit_artifact_call_failure, commit_artifact_call_success

__all__ = [
    "CURRENT_TURN_REF",
    "FINDINGS_LIBRARY_REF",
    "READER_CATALOG_REF",
    "RETRY_CONFIGURATION",
    "ROLE_BINDINGS",
    "TERMINAL_PDF_FAILURES",
    "RunWorkspace",
    "active_writing_request",
    "artifact_attempt",
    "build_llm",
    "build_web_reporter_prompt",
    "classify_model_error",
    "commit_artifact_call_failure",
    "commit_artifact_call_success",
    "current_turn",
    "finding_entries",
    "listen_events",
    "paper_build_status",
    "paper_delivery_files",
    "paper_delivery_path",
    "pending_writing_request",
    "problem_title",
    "read_events",
    "reader_artifact_path",
    "relocate_links",
    "require_math_format",
    "role_home",
    "run_web_reporter",
    "sanitize_id",
    "select_reader_attempts",
    "stage_directories",
    "terminate_process_tree",
    "utc_now",
    "validate_terminal_artifact",
    "work_ref",
    "write_json_atomic",
    "write_text_atomic",
    "writing_artifacts",
]
