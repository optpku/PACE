"""Durable Reporter receipts and deterministic projections, also used on recovery."""

import json
import os
from pathlib import Path

from pace.artifacts.workspace import _write_json_atomic, _write_text_atomic
from pace.contracts.host import validate_submission
from pace.contracts.research.memory import digest, read_json


def save_reporter_delivery(root, saved):
    saved["receipt_id"] = digest(saved)
    validate_submission(root, saved["result_ref"], saved)
    _write_json_atomic(root / Path(saved["result_ref"]).parent / "reporter_result.json", saved)


def restore_reporter_delivery(root: Path, result_ref: str) -> dict:
    """The accepted receipt owns projections, including a crash between their writes."""
    folder = Path(result_ref).parent
    saved = read_json(root, str(folder / "reporter_result.json"))
    validate_submission(root, result_ref, saved)
    project_reporter_delivery(root, folder, saved)
    return saved


def project_reporter_delivery(root: Path, folder: Path, saved: dict) -> None:
    summary = saved["payload"]["summary"].strip()
    delta = saved["payload"]["delta"]
    if saved.get("producer") and "branch_id" not in delta:
        original = delta["change_ref"]
        summary += f"\n\nOriginal: [{Path(original).name}]({os.path.relpath(original, folder)})."
    projections = {
        "research_delta.json": json.dumps(
            saved["payload"]["delta"], ensure_ascii=False, indent=2
        )
        + "\n",
        "progress.md": "# Research progress\n\n" + summary + "\n",
    }
    for name, content in projections.items():
        path = root / folder / name
        if path.is_symlink():
            raise ValueError(f"unsafe Reporter projection: {path.relative_to(root)}")
        if not path.is_file() or path.read_bytes() != content.replace(
            "\n", os.linesep
        ).encode("utf-8"):
            _write_text_atomic(path, content)
