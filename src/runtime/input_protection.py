"""Preserve actual input bytes across a model call, including inline writing."""

import difflib
import hashlib
import json
import os
import re
import tempfile
import threading
from pathlib import Path

from pace.artifacts.workspace import (
    _write_json_atomic,
    path_has_symlink_component,
    work_ref,
)

_ORIGINALS_MUTEX = threading.RLock()


class InputModifiedError(ValueError):
    pass


def _blob_directory(root: Path, snapshot: Path) -> Path:
    # All calls owned by the same round (or orientation/finalization stage)
    # share a store. Keep it in the private call tree alongside the receipts.
    calls = next(
        (path for path in snapshot.parents if path.name == "calls" and path.is_relative_to(root)),
        None,
    )
    if calls is None:
        calls = root / work_ref(root, "calls")
    return calls / ".protected-input-blobs"


def _store_blob(directory: Path, original: bytes) -> str:
    digest = hashlib.sha256(original).hexdigest()
    destination = directory / digest
    if destination.is_file():
        return digest
    directory.mkdir(parents=True, exist_ok=True)
    descriptor, name = tempfile.mkstemp(dir=directory, suffix=".tmp")
    temporary = Path(name)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(original)
        # Concurrent callers can publish the same bytes, but the digest
        # name never refers to a partial write.
        try:
            os.link(temporary, destination)
        except FileExistsError:
            pass
    finally:
        temporary.unlink(missing_ok=True)
    return digest


def read_protected_snapshot(root: Path, directory: Path, entry: dict) -> bytes:
    """Read either a digest reference or a legacy per-call copy."""
    digest = entry.get("sha256")
    if digest is not None:
        if not isinstance(digest, str) or re.fullmatch(r"[0-9a-f]{64}", digest) is None:
            raise ValueError("Invalid protected input digest")
        path = _blob_directory(root, directory) / digest
    else:
        name = entry["snapshot"]
        if not isinstance(name, str) or re.fullmatch(r"\d{4,}\.original", name) is None:
            raise ValueError("Invalid legacy protected input snapshot")
        path = directory / name
    if path_has_symlink_component(root, path):
        raise ValueError("Protected input snapshot escapes the run")
    original = path.read_bytes()
    if digest is not None and hashlib.sha256(original).hexdigest() != digest:
        raise ValueError("Protected input blob does not match its digest")
    return original


class protected_inputs:
    def __init__(self, root, refs, invocation):
        self.root = Path(root).resolve()
        fixed = [self.root / str(ref) for ref in refs if str(ref)]

        critical = list(
            self.root / work_ref(root, f"input/{name}")
            for name in ("problem.md", "target_contract.json")
        )
        # These immutable originals may be reached through a catalogue link
        # rather than explicitly named in this call's suggested input list.
        from pace.artifacts.results import finding_entries

        for row in finding_entries(self.root):
            # The publisher can replace the current reading view between calls.
            # Its bound manuscript and verification remain immutable originals.
            fixed.append(self.root / row["ref"])
            critical.extend(
                self.root / row[key] for key in ("source_ref", "verification_ref")
            )
        terminal = self.root / work_ref(root, "final_report.json")
        if terminal.is_file():
            report = json.loads(terminal.read_text(encoding="utf-8"))
            evidence = report.get("artifact_refs", {})
            for name in (
                "proof",
                "candidate",
                "proof_manifest",
                "verification_binding",
                "verification",
                "auditor",
                "kernel",
                "source_authority",
            ):
                if evidence.get(name):
                    critical.append(self.root / evidence[name])
            if evidence.get("verification"):
                directory = (self.root / evidence["verification"]).parent
                critical.extend(
                    directory / name
                    for name in ("verification_inputs.json", "final_result.json")
                )
        originals = {
            path.resolve(): path for path in fixed if path.is_file()
        }
        # Concurrent calls share one immutable original for Host-owned targets
        # and accepted evidence. A later call must not bless an earlier edit.
        directory = self.root / work_ref(root, "state/protected_originals")
        directory.mkdir(parents=True, exist_ok=True)
        with _ORIGINALS_MUTEX:
            manifest = directory / "manifest.json"
            index = json.loads(manifest.read_text()) if manifest.is_file() else {}
            original_count = len(index)
            for path in dict.fromkeys(critical):
                path = path.absolute()
                key = str(path)
                if key not in index:
                    if not path.is_file():
                        continue
                    name = f"{len(index):04d}.original"
                    (directory / name).write_bytes(path.read_bytes())
                    index[key] = name
                originals[path] = directory / index[key]
            if len(index) != original_count:
                _write_json_atomic(manifest, index)
        self.invocation = Path(invocation).absolute()
        self.snapshot = self.invocation / "protected_inputs"
        self.snapshot.mkdir(parents=True, exist_ok=True)
        blobs = _blob_directory(self.root, self.snapshot)
        self.manifest = {
            "status": "PREPARED",
            "entries": [
                {"path": str(path), "sha256": _store_blob(blobs, source.read_bytes())}
                for path, source in originals.items()
            ],
        }
        self._save()

    def _save(self):
        _write_json_atomic(self.snapshot / "manifest.json", self.manifest)

    def arm(self):
        self.manifest["status"] = "OPEN"
        self._save()

    def check(self, attempt):
        changed = []
        for entry in self.manifest["entries"]:
            path = Path(entry["path"])
            if ".." in path.parts or path_has_symlink_component(self.root, path.parent):
                raise ValueError("Protected input path escapes the run")
            original = None
            if not path.is_symlink() and path.is_file():
                if digest := entry.get("sha256"):
                    with path.open("rb") as stream:
                        if hashlib.file_digest(stream, "sha256").hexdigest() == digest:
                            continue
                else:
                    original = read_protected_snapshot(self.root, self.snapshot, entry)
                    if path.read_bytes() == original:
                        continue
            if original is None:
                original = read_protected_snapshot(self.root, self.snapshot, entry)
            saved = Path(attempt) / "modified_inputs" / str(len(changed))
            saved.parent.mkdir(parents=True, exist_ok=True)
            if path.is_symlink():
                modified = os.fsencode(os.readlink(path))
                path.unlink()
            else:
                modified = path.read_bytes() if path.is_file() else b""
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(original)
            saved.write_bytes(modified)
            saved.with_suffix(".diff").write_text(
                "".join(
                    difflib.unified_diff(
                        original.decode("utf-8", errors="backslashreplace").splitlines(
                            keepends=True
                        ),
                        modified.decode("utf-8", errors="backslashreplace").splitlines(
                            keepends=True
                        ),
                        fromfile=str(path),
                        tofile="rejected modified input",
                    )
                ),
                encoding="utf-8",
            )
            saved.with_suffix(".json").write_text(
                json.dumps(
                    {
                        "original_path": str(path),
                        "invocation_id": str(self.invocation),
                        "action": "rejected and restored original bytes",
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            changed.append(str(path))
        self.manifest.update(status="CLOSED", restored_paths=changed)
        self._save()
        if changed:
            raise InputModifiedError(
                "Input files were modified and restored: " + ", ".join(changed)
            )


def recover_open_input_snapshots(root: Path) -> None:
    """Restore only unfinished calls found through the existing event index."""
    from pace.artifacts.events import append_event, read_events

    root = Path(root).resolve()
    seen = set()
    for event in reversed(read_events(root)):
        ref = event.get("call_ref", "")
        if event["event_kind"] != "SEMANTIC_CALL_STARTED" or not ref or ref in seen:
            continue
        seen.add(ref)
        directory = (root / ref).parent
        if ".." in Path(ref).parts or path_has_symlink_component(root, directory):
            raise ValueError("Protected input call directory escapes the run")
        # Old Chat Completions calls kept their snapshot at attempt scope.
        manifests = (
            directory / "protected_inputs/manifest.json",
            *sorted(directory.glob("attempts/*/protected_inputs/manifest.json"), reverse=True),
        )
        for manifest in manifests:
            if not manifest.is_file():
                continue
            if path_has_symlink_component(root, manifest):
                raise ValueError("Protected input manifest escapes the run")
            value = json.loads(manifest.read_text(encoding="utf-8"))
            if value["status"] != "OPEN":
                continue
            protector = object.__new__(protected_inputs)
            protector.root, protector.invocation = root, manifest.parent.parent
            protector.snapshot, protector.manifest = manifest.parent, value
            try:
                protector.check(protector.invocation / "input_recovery")
            except InputModifiedError:
                append_event(
                    root,
                    "INPUTS_RESTORED",
                    call_ref=ref,
                    paths=protector.manifest["restored_paths"],
                    reason="unfinished call's original bytes restored before checkpoint recovery",
                )
