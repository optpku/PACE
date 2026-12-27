"""Bind explicitly supplied files to a turn independently of manuscript links."""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import tempfile
from contextlib import contextmanager
from pathlib import Path

from pace.artifacts.workspace import RunWorkspace, public_artifact_path, work_ref


class AttachmentError(ValueError):
    """The requested source could not be bound without changing saved evidence."""


def _digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def attachment_bindings(root: Path) -> list[dict]:
    """Never infer read permissions from prose, manuscript links or a directory listing."""
    manifest = public_artifact_path(root, work_ref(root, "input/attachments.json"), "attachments")
    if not manifest.exists():
        return []
    rows = json.loads(manifest.read_text(encoding="utf-8"))
    for row in rows:
        ref = row["ref"]
        if not re.fullmatch(r"work/turn[0-9]+/input/attachments/[0-9]+-[\w.-]+", ref):
            raise AttachmentError("Invalid attachment reference")
        path = public_artifact_path(root, ref, "attachment")
        if not path.is_file() or path.stat().st_nlink != 1 or _digest(path) != row["sha256"]:
            raise AttachmentError("Attachment differs from its saved snapshot")
    return rows


def attachment_refs(root: Path) -> tuple[str, ...]:
    return tuple(row["ref"] for row in attachment_bindings(root))


@contextmanager
def _open_regular(source: Path):
    # Resolve no links, including swapped parent directories of a queued file.
    path = source.absolute()
    parent = os.open(path.anchor, os.O_RDONLY | os.O_DIRECTORY)
    try:
        for part in path.parts[1:-1]:
            child = os.open(part, os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
            os.close(parent)
            parent = child
        fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
        with os.fdopen(fd, "rb") as stream:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise AttachmentError("Attachment must be a regular file")
            yield stream
    finally:
        os.close(parent)


@contextmanager
def stage_attachments(ws: RunWorkspace, sources: tuple[Path, ...]):
    """Finish reading selected files before advancing the current turn."""
    if not sources:
        yield []
        return
    with tempfile.TemporaryDirectory(dir=ws.root) as directory:
        staged = []
        try:
            for number, source in enumerate(sources, 1):
                name = re.sub(r"[^\w.-]", "_", source.name)[:60]
                target = Path(directory) / f"{number:03d}-{name}"
                digest = hashlib.sha256()
                with _open_regular(source) as stream, target.open("xb") as output:
                    while chunk := stream.read(1024 * 1024):
                        digest.update(chunk)
                        output.write(chunk)
                target.chmod(0o444)
                staged.append((target, digest.hexdigest()))
        except OSError as exc:
            raise AttachmentError("Cannot snapshot selected file") from exc
        yield staged


def bind_attachments(ws: RunWorkspace, staged, inherited=()) -> tuple[str, ...]:
    if not staged and not inherited:
        return ()
    rows = list(inherited)
    new = []
    for path, digest in staged:
        ref = ws.work_ref(f"input/attachments/{path.name}")
        target = public_artifact_path(ws.root, ref, "attachment")
        target.parent.mkdir(exist_ok=True)
        path.replace(target)
        rows.append({"ref": ref, "sha256": digest})
        new.append(ref)
    ws.write_json(ws.work_ref("input/attachments.json"), rows)
    return tuple(new)


def recover_attachments(ws: RunWorkspace, sources: tuple[Path, ...]) -> None:
    """Allow an explicit reattachment only for matching, retained legacy survey files."""
    from pace.artifacts.delivery_pause import delivery_pause

    if delivery_pause(ws.root).get("stage") != "findings" or attachment_bindings(ws.root):
        raise AttachmentError("Only an unbound, paused finding review can accept reattached files")
    with stage_attachments(ws, sources) as staged:
        for source, (_, digest) in zip(sources, staged, strict=True):
            for folder in ws.path(ws.work_ref("")).glob("round*/sources"):
                ref = (folder / source.name).relative_to(ws.root).as_posix()
                saved = public_artifact_path(ws.root, ref, "retained source")
                if saved.is_file() and saved.stat().st_nlink == 1 and _digest(saved) == digest:
                    break
            else:
                raise AttachmentError("Reattached file does not match retained evidence")
        bind_attachments(ws, staged)
