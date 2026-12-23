"""Publish cumulative findings and the current user report.

Callers own verification decisions. This module persists their explicit files
and provenance; it never decides whether a mathematical statement is true.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit, urlunsplit

from .workspace import _write_json_atomic, _write_text_atomic, current_turn, is_rci_critic_material

FINDINGS_STATE_REF = "work/state/findings.json"
FINDINGS_INDEX_REF = "results/findings/README.md"
FINDINGS_LIBRARY_REF = "results/findings/results-library.md"
FINDINGS_CATALOG_REF = "work/state/findings/catalog.md"
READER_CATALOG_REF = "results/findings/manuscripts/catalog.md"
FINDINGS_ARCHIVE_REF = "work/state/findings-archive.md"


def _read_state(path: Path, default: dict) -> dict:
    if not path.is_file():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def finding_reference(finding_id: str) -> str:
    if not re.fullmatch(r"R[0-9]+", finding_id):
        raise ValueError("invalid finding identity")
    return f"work/state/findings/{finding_id}.md"


def finding_aliases(row: dict) -> tuple[str, ...]:
    """Old signed references stay resolvable after their public copies are removed."""
    ident, ref = row.get("finding_id", ""), row["ref"]
    if re.fullmatch(r"R[0-9]+", ident) and ref in {
        f"results/findings/{ident}.md", f"results/findings/manuscripts/{ident}.md"
    }:
        return (ref, finding_reference(ident))
    return (ref,)


def finding_entries(workdir: Path, *, require_document: bool = True) -> list[dict]:
    root = Path(workdir)
    state = _read_state(root / FINDINGS_STATE_REF, {"entries": []})
    entries = []
    for row in state["entries"]:
        # Older ledgers keep the exact path signed by the reviewer. Once rebuilt,
        # use the private identity for new assignments, including skipped results.
        private = finding_aliases(row)[-1]
        if private != row["ref"] and (root / private).is_file():
            row = dict(row, ref=private)
        if not require_document or (root / row["ref"]).is_file():
            entries.append(row)
    return entries


def publication_archive_refs(root: Path, entries: Iterable[dict] | None = None) -> list[str]:
    """Readable catalogue and checked sources for comparing publication identities."""
    if entries is None:
        entries = finding_entries(root, require_document=False)
    refs = (
        FINDINGS_INDEX_REF, FINDINGS_CATALOG_REF, FINDINGS_ARCHIVE_REF,
        *(row[key] for row in entries for key in ("ref", "source_ref", "verification_ref")),
    )
    return list(dict.fromkeys(
        ref for ref in refs if (root / ref).is_file() and not is_rci_critic_material(ref)
    ))


def committed_round_reading_refs(root: Path, result_ref: str) -> tuple[str, ...]:
    """Surface the accepted handoff, its Reporter summary and all local finding reviews."""
    folder = (root / result_ref).parent
    refs = [result_ref]
    if (folder / "reporter_result.json").is_file() and (folder / "progress.md").is_file():
        refs.append((folder / "progress.md").relative_to(root).as_posix())
    refs.extend(
        str(Path(ref).with_suffix(".verification.json"))
        for ref in committed_finding_refs(root, result_ref)
        if (root / Path(ref).with_suffix(".verification.json")).is_file()
    )
    return tuple(refs)


def committed_finding_refs(root: Path, result_ref: str, *, result=None) -> tuple[str, ...]:
    """Read the submitted original manuscripts, without creating proof copies."""
    if result is None:
        result = json.loads((root / result_ref).read_text())
    if result["status"] != "SUCCEEDED":
        return ()
    if result["agent_id"] in {"research", "prover", "rci"}:
        reporter = (root / result_ref).with_name("reporter_result.json")
        if not reporter.is_file():
            return ()
        receipt = json.loads(reporter.read_text())
        if receipt["result_ref"] != result_ref:
            raise ValueError("finding nomination belongs to a different handoff")
        return tuple(
            ref for ref in receipt["payload"].get("finding_refs", ())
            if not is_rci_critic_material(ref)
        )
    folder = Path(result_ref).parent / "findings"
    return tuple(
        ref for ref in result.get("published_refs", ())
        if Path(ref).parent == folder and Path(ref).suffix == ".md"
    )


def relocate_links(
    body: str,
    source: Path,
    destination: Path,
    *,
    resolve: Callable[[Path], tuple[Path, str] | None] | None = None,
    visit_reference: Callable[[str], None] | None = None,
) -> str:
    """Rebase ordinary Markdown file links without editing code or equations."""

    def link(match: re.Match) -> str:
        if match["code"] or match.lastgroup == "bare":
            if visit_reference is not None:
                visit_reference(match[0][1:-1] if match["code"] else match[0])
            return match[0]
        prefix = match["inline_prefix"] or match["reference_prefix"]
        raw = match["inline_target"] or match["reference_target"]
        suffix = match["inline_suffix"] or match["reference_suffix"]
        target = raw[1:-1] if raw.startswith("<") else raw
        try:
            parsed = urlsplit(target)
        except ValueError:
            return match[0]
        if (
            parsed.scheme
            or parsed.netloc
            or not parsed.path
            or (parsed.path.startswith("/") and resolve is None)
        ):
            return match[0]
        path = source.parent / unquote(parsed.path)
        anchor = ""
        if resolve is not None:
            public = resolve(path.resolve())
            if public is None:
                return match["label"] or ""
            path, anchor = public
        relative = Path(os.path.relpath(path, destination.parent)).as_posix()
        target = urlunsplit(("", "", relative, parsed.query, parsed.fragment or anchor))
        if raw.startswith("<") or " " in target:
            target = f"<{target}>"
        return prefix + target + suffix

    # Reports use ordinary inline links and reference links. Code examples are
    # literal text. Match whole links before inline code inside their labels.
    pattern = (
        r"(?P<code>`[^`\n]+`)"
        r"|(?P<inline_prefix>!?\[(?P<label>[^\]\n]*)\]\([ \t]*)"
        r"(?P<inline_target><[^>\n]+>|[^\s)]+)(?P<inline_suffix>[^\n)]*\))"
        r"|(?P<reference_prefix>^\s*\[[^\]\n]+\]:\s*)"
        r"(?P<reference_target><[^>\n]+>|\S+)(?P<reference_suffix>[^\n]*)"
    )
    if visit_reference is not None:
        # A literal run-root citation in prose, including Chinese punctuation.
        pattern += (
            r"|(?P<bare>(?<![\w./:?=%&#-])work/[^\s`<>]*?\.md)"
            r"(?=$|[\s#),;:!?，。；、：）’”\]]|\.(?:\s|$))"
        )
    token = re.compile(pattern, re.MULTILINE)
    parts = re.split(r"(```[^\n]*\n[\s\S]*?```|~~~[^\n]*\n[\s\S]*?~~~)", body)
    for index in range(0, len(parts), 2):
        parts[index] = token.sub(link, parts[index])
    return "".join(parts)


def cited_manuscripts(
    root: Path, draft_ref: str, originals: Iterable[str], *, declared: Iterable[str] = ()
) -> list[str]:
    """Resolve direct citations only against the Host's list of mathematical originals."""
    manuscripts = (ref for ref in originals if Path(ref).suffix == ".md")
    return cited_files(root, draft_ref, manuscripts, declared=declared)


def cited_files(
    root: Path, draft_ref: str, originals: Iterable[str], *, declared: Iterable[str] = ()
) -> list[str]:
    """Resolve local links and code spans against an explicit file allowlist."""
    from pace.contracts.research.memory import public_file

    candidates = {
        ref for ref in originals if ref != draft_ref and not is_rci_critic_material(ref)
    }
    if not candidates:
        return []
    draft = root / draft_ref
    names = {os.path.relpath(root / ref, draft.parent): ref for ref in candidates}
    names.update({ref: ref for ref in candidates})
    cited = dict.fromkeys(ref for ref in declared if ref in candidates)

    def inline(value):
        ref = names.get(value.partition("#")[0].removeprefix("./"))
        if ref:
            cited[ref] = None

    def linked(path):
        if path.is_relative_to(root) and (ref := path.relative_to(root).as_posix()) in candidates:
            cited[ref] = None
        elif path.is_relative_to(draft.parent):
            inline(path.relative_to(draft.parent).as_posix())
        return path, ""

    relocate_links(draft.read_text(encoding="utf-8"), draft, draft, resolve=linked, visit_reference=inline)
    for ref in cited:
        public_file(root, ref)
    return list(cited)


def publish_finding(
    workdir: Path,
    *,
    source_ref: str,
    verification_ref: str,
    round_index: int,
    publication: dict,
) -> str:
    """Apply only the action authorized for this version and retain the originals."""
    from .checked_manuscripts import checked_publication
    from pace.contracts.research.fact_status import restrictions

    root = Path(workdir).resolve()
    state = _read_state(root / FINDINGS_STATE_REF, {"entries": [], "publications": []})
    entries = state["entries"]
    history = state["publications"]
    row = next(
        (
            item
            for item in history
            if item["source_ref"] == source_ref
            and item["verification_ref"] == verification_ref
        ),
        None,
    )
    if row is None:
        action = publication["action"]
        if action not in {"CREATE", "UPDATE", "NONE"}:
            raise ValueError("finding publication action must be CREATE, UPDATE or NONE")
        previous = None
        finding_id, reference = "", ""
        if action == "UPDATE":
            reference = publication["finding_ref"]
            previous = next((item for item in entries if reference in finding_aliases(item)), None)
            if previous is None:
                raise ValueError("UPDATE must name a current finding")
            finding_id = previous["finding_id"]
        elif action == "CREATE":
            next_id = 1 + max(
                (int(item["finding_id"][1:]) for item in history if item["finding_id"]),
                default=0,
            )
            finding_id = f"R{next_id:04d}"
            reference = finding_reference(finding_id)
        if not (root / source_ref).read_text(encoding="utf-8").strip():
            raise ValueError("checked manuscript is empty")
        if not (root / verification_ref).is_file():
            raise ValueError("finding publication requires its verification record")
        row = {
            "finding_id": finding_id,
            "ref": reference,
            "source_ref": source_ref,
            "verification_ref": verification_ref,
            "round_index": int(round_index),
            "turn_id": current_turn(root),
            "action": action,
        }
        checked_publication(root, row)
        history.append(row)
        if previous is not None:
            entries[entries.index(previous)] = dict(row)
        elif action == "CREATE":
            entries.append(dict(row))
        # Commit the identity and source first so replay completes this same publication.
        _write_json_atomic(root / FINDINGS_STATE_REF, state)
    else:
        checked_publication(root, row)
    # Only the current checked version may refresh the private working copy.
    if row in entries and source_ref not in restrictions(root):
        write_finding_view(root, row)
    return finding_reference(row["finding_id"]) if row["finding_id"] else ""


def write_finding_view(root: Path, row: dict) -> str:
    source = root / row["source_ref"]
    path = root / finding_reference(row["finding_id"])
    raw = source.read_text(encoding="utf-8")
    body = relocate_links(raw, source, path)
    if not path.is_file() or path.read_text(encoding="utf-8") != body:
        _write_text_atomic(path, body)
    return raw


def verification_components(root: Path, report: dict) -> dict:
    """Expose exact Kernel component records only for the bound current proof."""
    binding = report.get("proof_binding") or {}
    ref = report.get("artifact_refs", {}).get("kernel", "")
    if not ref or not binding:
        return {}
    path = (Path(root) / ref).resolve()
    if not path.is_relative_to(Path(root).resolve()) or not path.is_file():
        return {}
    kernel = _read_state(path, {})
    if any(
        kernel.get(key) != binding.get(key)
        for key in ("proof_id", "proof_ref", "target_contract_id")
    ):
        return {}
    return {
        "source_ref": ref,
        **{
            key: kernel[key]
            for key in (
                "proof_id",
                "proof_ref",
                "target_contract_id",
                "stage_status",
                "target_clause_checks",
                "summary",
                "proof_location",
                "canonical_blockers",
                "final_assembly",
            )
            if key in kernel
        },
    }


def _selected_application_uses(root: Path, selected: set[str], target_id: str) -> list[dict]:
    from pace.contracts.research.memory import (
        application_is_approved, application_review_bindings, check_binding,
        bound_application_review, read_json,
    )
    from pace.orchestrator.memory import RESEARCH_INDEX_REF

    index = _read_state(root / RESEARCH_INDEX_REF, {"applications": {}})
    uses = []
    for app in index["applications"].values():
        source, receipt = app["argument_ref"], app.get("review_ref")
        if source not in selected or receipt not in selected or app["status"] != "APPLICABLE":
            continue
        if index["obligations"][app["obligation_id"]]["version"] != app["obligation_version"]:
            continue
        for bound in application_review_bindings(app):
            check_binding(root, bound)
        record, _ = bound_application_review(root, app)
        if not record or record["target_contract_id"] != target_id or not application_is_approved(app, record):
            continue
        if read_json(root, record["request_ref"])["verification_ref"] != receipt:
            raise ValueError("selected application receipt differs from its verified binding")
        decision = next(row for row in record["verdict"]["application_checks"]
                        if row["application_key"] == app["application_key"])
        uses.append({
            "source_ref": source, "verification_ref": receipt,
            "application": {
                "application_key": app["application_key"],
                "obligation_id": app["obligation_id"], "obligation_version": app["obligation_version"],
                "premise_refs": app["premise_refs"], "reason": decision.get("reason", ""),
                **({"commissioned_use": read_json(root, app["work_order_ref"])["prompt_brief"]}
                   if app.get("work_order_ref") else {}),
            },
        })
    return uses


def check_dependency_entry(root: Path, entry: dict, target_id: str) -> None:
    """A pinned source and receipt do not freeze all of their upstream evidence."""
    from pace.contracts.research.memory import check_binding, check_finding_record, read_json

    for key in ("source", "verification"):
        check_binding(root, {"ref": entry[key + "_ref"], "sha256": entry[key + "_sha256"]})
    source, receipt = entry["source_ref"], entry["verification_ref"]
    from pace.contracts.research.fact_status import require_active
    require_active(root, [source])
    record = read_json(root, receipt)
    if entry.get("application"):
        from pace.contracts.research.memory import check_pinned_application
        check_pinned_application(root, source, receipt, target_id, record, entry["application"])
    elif record.get("source_binding"):
        check_finding_record(root, source, target_id, record)


def write_dependency_manifest(
    *,
    workdir: Path,
    output_ref: str,
    target_contract_id: str,
    selected_dependencies: Iterable[str] = (),
    pin_versions: bool = False,
) -> tuple[str, list[dict[str, Any]]]:
    """Index exact finding sources and receipts without inventing proof authority."""

    ref = str(Path(output_ref).with_name("dependency_manifest.json"))
    selected = set(selected_dependencies)
    if pin_versions and (workdir / ref).is_file():
        # The caller has already validated the frozen input bindings. Reuse the
        # exact selection even if a stable finding now points at a newer version.
        saved = _read_state(workdir / ref, {})
        if saved["target_contract_id"] != target_contract_id:
            raise ValueError("dependency manifest belongs to another target")
        for entry in saved["entries"]:
            check_dependency_entry(workdir, entry, target_contract_id)
        return ref, saved["entries"]
    if pin_versions:
        # Another round can publish an update between dispatch and assembly.
        history = _read_state(workdir / FINDINGS_STATE_REF, {"publications": []})
        from pace.contracts.research.memory import checked_finding_statement
        from pace.runtime.prompts import scoped_finding_review

        rows = []
        for row in history["publications"]:
            source, receipt = row["source_ref"], row["verification_ref"]
            if not {source, receipt} <= selected:
                continue
            if row["finding_id"]:
                rows.append(row)
            elif statement := checked_finding_statement(workdir, source, receipt, target_id=target_contract_id):
                rows.append({**row, "checked_statement": statement})
        if scoped_finding_review(workdir):
            rows.extend(_selected_application_uses(workdir, selected, target_contract_id))
    else:
        rows = [row for row in finding_entries(workdir)
                if {row["source_ref"], row["verification_ref"], row["ref"]} & selected] if selected else []
    from pace.contracts.research.fact_status import restrictions
    held = restrictions(workdir)
    entries = []
    for row in rows:
        if row["source_ref"] in held:
            continue
        source = workdir / row["source_ref"]
        body = source.read_bytes()
        entries.append(
            {
                **({key: row[key] for key in ("finding_id", "checked_statement", "application")
                    if row.get(key)}),
                "source_ref": row["source_ref"],
                "source_lines": [1, len(body.decode("utf-8").splitlines())],
                "source_sha256": hashlib.sha256(body).hexdigest(),
                "verification_ref": row["verification_ref"],
                "verification_sha256": hashlib.sha256(
                    (workdir / row["verification_ref"]).read_bytes()
                ).hexdigest(),
            }
        )
    for entry in entries:
        check_dependency_entry(workdir, entry, target_contract_id)
    _write_json_atomic(workdir / ref, {"target_contract_id": target_contract_id, "entries": entries})
    return ref, entries
