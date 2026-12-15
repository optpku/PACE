"""Render the Reporter selection using only Host-bound, independently checked texts."""

from __future__ import annotations

import logging
import re
from pathlib import Path
from urllib.parse import unquote

from pace.contracts.research.memory import digest

from .checked_manuscripts import INVALID_RECORD, checked_publication, local_arguments
from .results import (
    FINDINGS_CATALOG_REF,
    FINDINGS_INDEX_REF,
    FINDINGS_LIBRARY_REF,
    FINDINGS_STATE_REF,
    READER_CATALOG_REF,
    _read_state,
    finding_aliases,
    finding_reference,
    write_finding_view,
)
from .workspace import _write_json_atomic, _write_text_atomic, current_turn, path_has_symlink_component, work_ref

logger = logging.getLogger(__name__)

_TOPIC = re.compile(r"(?im)^<!--\s*topic:\s*([^\n<>]+?)\s*-->[ \t]*$")
_PRIVATE = re.compile(
    r"(?i)(?<![\w-])(?:work|memory|results)/|(?:^|[\s(`/])(?:\.\./)+"
    r"|(?:verification(?:_report)?|target_contract|final_report|agent_result)\.json"
    r"|(?:^|[/\s`(])problem\.md\b|file://|/(?:Users|home|root)/"
)
_GUIDE = (
    "# 研究成果\n\n"
    "- [Results Library](results-library.md) · 数学结论、适用范围与剩余问题\n"
    "- [数学原稿](manuscripts/catalog.md) · 按主题查阅完整论证\n"
)


def _save(path: Path, body: str) -> None:
    body = body.strip() + "\n"
    if not path.is_file() or path.read_text(encoding="utf-8") != body:
        _write_text_atomic(path, body)


def reader_text(text: str) -> str:
    """Keep mathematical prose and public citations, never link a mutable work file."""
    text = re.sub(r"(?ims)^## (?:Internal sources|内部来源)[ \t]*\n.*?(?=^#{1,2} |\Z)", "", text)
    text = re.sub(r"(?ms)^```pace-[\w-]+[ \t]*\n.*?^```[ \t]*$", "", text)
    text = re.sub(r"(?im)^## (?:Notation|记号)[ \t]*\n\s*(?=^## |\Z)", "", text)
    text = _TOPIC.sub("", text)
    text = re.sub(r"(?im)^# Candidate proof:\s*", "# ", text)
    text = re.sub(r"(?im)^\*\*Status\.\*\* This is a complete proof candidate [^\n]*?independent verification[^\n.]*\.\s*", "", text)
    text = re.sub(r"(?im)^The literal target is \[.*?Its target version is `[0-9a-f]{64}`\.\s*", "", text)
    text = re.sub(r"(?i)\[([^\]\n]*(?:核验记录|核验原稿|verification (?:record|report))[^]\n]*)\]\([^)\n]+\)", "", text)
    text = re.sub(r"(?im)^> (?:发布状态：|下文保留送审原稿).*$", "", text)
    text = re.sub(r"(?im)^[-*> ]*\[verification\]\([^)]+\)[。.]?\s*$", "", text)
    # Local Markdown references become plain mathematical names, including reference links.
    local_labels = set()

    def reference(m):
        if m[2].startswith(("http://", "https://", "#")):
            return m[0]
        local_labels.add(m[1].casefold())
        return ""

    text = re.sub(r"(?m)^\[([^\]\n]+)\]:\s*(\S+)[^\n]*$", reference, text)
    if local_labels:
        text = re.sub(r"\[([^\]\n]+)\]\[([^\]\n]*)\]",
                      lambda m: m[1] if (m[2] or m[1]).casefold() in local_labels else m[0], text)
    text = re.sub(r"(?i)<a\s+[^>]*href=['\"](?!https?://|#)[^>]*>(.*?)</a>", r"\1", text)
    text = re.sub(
        r"!?\[([^\]\n]*)\]\([ \t]*<?(?!https?://|#)(?=[^)\n]*(?:\.(?:md|jsonl?|txt|lean|log|pdf|png)\b|(?:work|memory|results)/))[^)\n]*\)",
        r"\1", text, flags=re.I,
    )
    text = re.sub(r"(?i)\[([^\]\n]+)\]\(file:[^)]+\)", r"\1", text)
    text = re.sub(r"(?i)`?(?:(?:\.\.?/)*(?:work|memory|results)/|(?:\.\.?/)+)"
                  r"[\w./%-]+\.(?:md|json|jsonl|txt)(?:#[\w-]+)?`?", "", text)
    text = re.sub(r"(?i)`?(?:input/)?(?:problem\.md|(?:verification(?:_report)?|target_contract|final_report|agent_result)\.json)`?", "", text)
    text = re.sub(r"(?im)^[ \t]*(?:[-*] )?(?:核验记录|核验原稿|verification(?: record)?|source|original)[:：]?[ \t.。]*$", "", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _title(text: str, default: str) -> str:
    return next((line[2:].strip() for line in text.splitlines() if line.startswith("# ")), default)


def _accepted_answer(root, state, terminal, blocked):
    refs = terminal.get("artifact_refs", {})
    proof = refs.get("proof")
    if not proof or proof in blocked or terminal.get("result") != "PASS":
        return None
    row = next((r for r in state["publications"] if r["turn_id"] == current_turn(root)
                and r["source_ref"] == proof and r["verification_ref"] == refs.get("verification")), None)
    if not row:
        return None
    try:
        checked = checked_publication(root, row)
        if (checked and checked["proof_binding"] == terminal.get("proof_binding")
                and checked["artifact_refs"]["kernel"] == refs.get("kernel")
                and checked["artifact_refs"]["verification_binding"] == refs.get("verification_binding")
                and checked["target_complete"] == terminal.get("target_complete")
                and checked["final_result"]["answer_mode"] == terminal.get("answer_mode")):
            return row
    except INVALID_RECORD:
        logger.warning("Omitting final answer without its matching Kernel verdict")
    return None


_SELECTION = "work/state/results-library.json"
_NON_MATH = re.compile(
    r"(?im)<(?:details|summary)\b|```|^#|!\[|\]\(|(?:^|\s)(?:proof\b|证明要点|证明过程)"
    r"|\b(?:turn|round)\s*\d+|第\s*\d+\s*轮|(?:\.md|\.json)\b"
)


def _collect(root, state, terminal):
    """Build the private current catalogue and a pool of exact checked versions."""
    from pace.contracts.research.fact_status import restrictions

    blocked = restrictions(root)
    answer = _accepted_answer(root, state, terminal, blocked)
    items = {}
    seen = {reader_text((root / ref).read_text()) for ref in blocked if (root / ref).is_file()}
    catalog = ["# Current findings"]
    for row in state["entries"]:
        ident = row["finding_id"]
        if not re.fullmatch(r"R[0-9]+", ident):
            continue
        private = finding_reference(ident)
        if private not in finding_aliases(row):
            continue
        path = root / private
        try:
            if (row["action"] not in {"CREATE", "UPDATE"} or row["source_ref"] in blocked
                    or row not in state["publications"]):
                path.unlink(missing_ok=True)
                continue
            checked_publication(root, row)
            raw = write_finding_view(root, row)
        except INVALID_RECORD:
            path.unlink(missing_ok=True)
            logger.warning("Omitting unconfirmed finding %s", ident)
            continue
        title = reader_text(_title(raw, ident))
        catalog.append(f"- [{ident} · {title}]({ident}.md)")
        body = reader_text(raw)
        if not body or (body in seen and row != answer) or _PRIVATE.search(unquote(body).replace("\\", "/")):
            continue
        seen.add(body)
        verdict = _read_state(root / row["verification_ref"], {}).get("verdict", {})
        items[ident] = {"body": body, "source": row["source_ref"], "kind": "finding",
                        "summary": verdict.get("summary", ""), "version": digest([row, raw, verdict])}
    if state["entries"] or (root / FINDINGS_CATALOG_REF).exists():
        _save(root / FINDINGS_CATALOG_REF, "\n".join(catalog))
    if answer:
        ident = answer["finding_id"] or "answer"
        source = answer["source_ref"]
        if ident == "answer":
            body = reader_text((root / source).read_text())
            items[ident] = {"body": body, "source": source, "summary": "",
                            "version": digest([answer, body])}
            seen.add(body)
        if ident in items and items[ident]["source"] == source:
            scope = ("partial" if not terminal["target_complete"] else
                     "refutation" if terminal["answer_mode"] == "TARGET_REFUTATION" else "complete")
            items[ident].update(kind="final", scope=scope,
                                version=digest([items[ident]["version"], scope]))
    for kind, source, argument, summary in local_arguments(root):
        body = reader_text(re.sub(r"\x1b\[[0-9;]*m", "", argument))
        if not body or body in seen or _PRIVATE.search(unquote(body).replace("\\", "/")):
            continue
        seen.add(body)
        version = Path(source).stem
        items["L" + version[:16]] = {"body": body, "source": source, "kind": kind,
                                   "summary": summary, "version": version}
    return items


def _retained(items, saved):
    choices = {i: saved[c["version"]] for i, c in items.items() if c["version"] in saved}
    for ident, choice in list(choices.items()):
        if choice["action"] == "MERGE":
            target = choice["into"]
            if (choices.get(target, {}).get("action") != "PUBLISH"
                    or choice["parent_version"] != items[target]["version"]):
                del choices[ident]
    return choices


def _check_text(text):
    if (_PRIVATE.search(unquote(text).replace("\\", "/")) or _NON_MATH.search(text)
            or text.strip().endswith(("?", "？"))):
        raise ValueError("reader summaries must contain mathematical statements only")


def _accept(root, items, previous, pending, cache, payload):
    """Validate the complete batch before committing any change, including SKIP."""
    rows = payload["decisions"]
    decisions = {row["id"]: dict(row) for row in rows}
    if len(rows) != len(pending) or decisions.keys() != pending.keys():
        raise ValueError("expected one decision per new checked text")
    choices = {**previous, **decisions}
    saved = dict(cache.get("decisions", {}))
    for ident, row in decisions.items():
        action, target = row["action"], row["into"]
        if items[ident]["kind"] == "final" and action != "PUBLISH":
            raise ValueError("the bound answer must remain visible")
        if action == "MERGE":
            if choices.get(target, {}).get("action") != "PUBLISH" or items[target]["kind"] == "final":
                raise ValueError("merge requires one retained or newly published parent")
            row["parent_version"] = items[target]["version"]
        elif target or action not in {"PUBLISH", "SKIP"}:
            raise ValueError("invalid editorial decision")
        for field in ("topic", "title", "statement"):
            value = row[field].strip()
            required = action == "PUBLISH" or (action == "MERGE" and field != "topic")
            if bool(value) != required or (field != "statement" and "\n" in value):
                raise ValueError(f"invalid {field} for {action}")
            _check_text(value)
            row[field] = value
        saved[items[ident]["version"]] = row
    goal = payload["goal"].strip()
    _check_text(goal)
    gap = payload["open_problem"].strip()
    _check_text(gap)
    updated = {"decisions": saved, "goal": goal, "turn": current_turn(root)}
    if all(d["action"] == "SKIP" for d in rows):
        updated.update(gap=cache.get("gap", ""), scope=cache.get("scope"))
        if cache.get("turn") == current_turn(root):
            updated["goal"] = cache.get("goal", "")
    else:
        updated.update(gap=gap, scope=_scope(root, items, choices))
    _write_json_atomic(root / _SELECTION, updated)
    cache.update(updated)


def _scope(root, items, choices):
    return digest([current_turn(root), sorted(items[i]["version"] for i, d in choices.items()
                                             if d["action"] != "SKIP")])


def _select(root, items, reporter_llm):
    from pace.agents.reporter_library import edit_results

    cache = _read_state(root / _SELECTION, {})
    choices = _retained(items, cache.get("decisions", {}))
    pending = {i: {k: v for k, v in item.items() if k not in {"version", "body"}}
               for i, item in items.items() if i not in choices}
    if pending and reporter_llm is not None:
        retained = {i: {"title": d["title"], "source": items[i]["source"]}
                    for i, d in choices.items() if d["action"] == "PUBLISH"}
        previous = root / FINDINGS_LIBRARY_REF
        try:
            edit_results(
                llm=reporter_llm(), root=root, new=pending, retained=retained,
                previous=previous.read_text() if previous.is_file() else "",
                accept=lambda payload: _accept(root, items, choices, pending, cache, payload),
            )
        except Exception:
            logger.warning("Results Library edit deferred. Keeping checked selections.", exc_info=True)
        choices = _retained(items, cache.get("decisions", {}))
    gap = cache.get("gap") if cache.get("scope") == _scope(root, items, choices) else ""
    goal = cache.get("goal", "") if cache.get("turn") == current_turn(root) else ""
    return choices, goal, gap


def _render(root, items, choices, goal, gap):
    """Never use a model response as a manuscript, a path or a verdict."""
    catalog = root / READER_CATALOG_REF
    problem = root / work_ref(root, "input/problem.md")
    name = reader_text(_title(problem.read_text(), "")) if problem.is_file() else ""
    library = ["# Results Library" + (f" · {name}" if name else "")]
    topics = {}
    documents = {}
    final = next((i for i, c in items.items() if c["kind"] == "final"), None)
    label = ""
    if final is not None:
        scope = items[final]["scope"]
        label = {"partial": "部分结论", "refutation": "原命题的反例", "complete": "原题结论"}[scope]
        if scope != "partial":
            gap = ""
        # Terminal delivery is mandatory even if the editorial model is unavailable.
        choices.setdefault(final, {"action": "PUBLISH", "title": _title(items[final]["body"], label),
                                   "statement": "", "topic": label})
    for ident in sorted(items, key=lambda i: i != final):
        choice = choices.get(ident, {})
        if choice.get("action") != "PUBLISH":
            continue
        topic = label if ident == final else choice["topic"]
        title = choice["title"]
        path = catalog.with_name(ident + ".md")
        body = items[ident]["body"]
        entries = [choice]
        for other, child in choices.items():
            if child["action"] == "MERGE" and child["into"] == ident:
                entries.append(child)
                body += "\n\n---\n\n" + items[other]["body"]
        documents[path] = body
        topics.setdefault(topic, []).append((f"- [{title}]({path.name})", entries))
    if topics and goal:
        library.append(goal)
    index = ["# 数学原稿"]
    for topic, rows in topics.items():
        index.extend(["## " + topic, "\n".join(link for link, _ in rows)])
        library.append("## " + topic)
        for _, entries in rows:
            for entry in entries:
                library.append((f"**{entry['title']}**\n\n" + entry["statement"]).strip())
    if gap and topics:
        library.extend(["## 待证命题", gap])
    if documents or (root / FINDINGS_LIBRARY_REF).is_file():
        documents[catalog] = "\n\n".join(index)
        documents[root / FINDINGS_LIBRARY_REF] = "\n\n".join(library)
        guide = root / FINDINGS_INDEX_REF
        if not guide.is_file() or guide.read_text().startswith("# 研究成果\n\n每个编号表示"):
            documents[guide] = _GUIDE
    # Validate the whole edition before touching even the first reading copy.
    for path, text in documents.items():
        if (not text.strip() or _PRIVATE.search(unquote(text).replace("\\", "/"))
                or path_has_symlink_component(root, path)):
            raise ValueError(f"unsafe reader document {path.name}")
    for path, text in documents.items():
        _save(path, text)
    _withdraw(root, documents)
    return [path.relative_to(root).as_posix() for path in documents
            if path.parent == catalog.parent and path != catalog]


def _withdraw(root, documents):
    """Withdraw generated copies only. Keep legacy material privately for recovery."""
    directory = (root / READER_CATALOG_REF).parent
    # Only names assigned by the Host belong to this projection.
    cache = _read_state(root / _SELECTION, {})
    managed = {d["id"] for d in cache.get("decisions", {}).values() if d["action"] == "PUBLISH"}
    managed.update(row["finding_id"] for row in _read_state(root / FINDINGS_STATE_REF, {}).get("entries", ()))
    managed.add("answer")
    for path in directory.glob("*.md"):
        if path not in documents and path.stem in managed and re.fullmatch(
            r"R[0-9]+|L[0-9a-f]{16}|answer", path.stem
        ):
            path.unlink()
    for path in [*directory.parent.glob("*.md"), *directory.glob("local-*.md")]:
        if ((path.stem in managed and re.fullmatch(r"R[0-9]+\.md", path.name))
                or (path.name in {"archive.md", "catalog.md", "local-lemmas.md", "local-applications.md",
                                  "local-counterexamples.md"} and path.read_text().startswith(
                    ("# 核验原稿档案\n", "# 当前成果条目\n", "# 局部引理\n", "# 条件推论\n", "# 局部反例\n")))):
            backup = root / "work/state" / ("legacy-" + path.name)
            if not backup.exists():
                path.rename(backup)


def refresh_library(root: Path, state: dict, *, terminal=None, reporter_llm=None) -> list[str]:
    root = root.resolve()
    if terminal is None:
        terminal = _read_state(root / work_ref(root, "final_report.json"), {})
    items = _collect(root, state, terminal)
    try:
        return _render(root, items, *_select(root, items, reporter_llm))
    except (OSError, ValueError, KeyError, TypeError):
        logger.warning("Reader edition unavailable. Checked evidence is unchanged.", exc_info=True)
        return []
