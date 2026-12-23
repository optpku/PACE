"""Survey adapter for a separately installed ReasAtlas Skill."""

import hashlib
import json
import os
import subprocess
import sys
import time

from pace.artifacts.workspace import work_ref, write_text_atomic
from pace.contracts.research.memory import digest
from pace.runtime.prompts import reasatlas_skill_dir
from pace.runtime.schema import function_tool

NAME = "query_reasatlas"
COMMANDS = {"search", "lookup", "related", "statement", "topic", "detail", "sources",
            "domains", "current", "status", "reaslib-search"}
OPTIONS = {"--mode", "--category", "--domain", "--source", "--formal-only", "--sort",
           "--offset", "--limit", "--release", "--topic", "--id", "--snapshot"}


def configure(view):
    if not view.web or view.role != "SURVEY" or view.declared_only or view.blind:
        return None
    directory = work_ref(view.root, "resources/skills/reasatlas-query")
    guide = f"{directory}/SKILL.md"
    if not view.path(guide).is_file():
        return None
    installed = reasatlas_skill_dir()
    if installed is None:
        return None
    # Never execute code from a run directory or silently substitute another version.
    client = installed / "scripts/query.py"
    frozen = view.path(f"{directory}/scripts/query.py")
    if not (client.is_file() and frozen.is_file() and client.read_bytes() == frozen.read_bytes()):
        return None
    view.atlas_client = client
    spec = function_tool(
        NAME, "Query ReasAtlas using public math keywords or IDs. Pass command tokens, e.g. "
        '["search","Jensen inequality","--mode","auto"]. No shell, origin or output options. '
        "Use statement, topic or detail for a full record. Read the saved artifact_ref for its text.",
        {"args": {"type": "array", "minItems": 1, "items": {"type": "string"}}},
    )
    return spec, (
        f" ReasAtlas is enabled. Read {guide} and use query_reasatlas for relevant public "
        "mathematical searches within the user's source limits. The tool runs the Skill client "
        "and saves the entire JSON. Pass only the subcommand and arguments. Treat hits as leads."
    )


def query(view, params):
    args = params.get("args") if isinstance(params, dict) else None
    if (not isinstance(args, list) or not args or set(params) != {"args"}
            or not all(isinstance(s, str) and s and "\0" not in s for s in args)
            or args[0] not in COMMANDS
            or any(s.startswith("-") and s not in OPTIONS for s in args[1:])):
        raise ValueError("use a read-only ReasAtlas subcommand and separate argument tokens")
    key = digest([os.getenv("ATLAS_API_ORIGIN", ""), args])
    ref = (view.source_cache / "reasatlas" / f"{args[0]}-{key}.json").relative_to(view.root).as_posix()
    path = view.path(ref)
    if not path.is_file():
        timeout = None if view.review_deadline is None else view.review_deadline - time.monotonic()
        try:
            result = subprocess.run(
                [sys.executable, "-I", "-B", str(view.atlas_client), *args],
                stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", timeout=timeout,
            )
        except subprocess.TimeoutExpired as exc:
            raise TimeoutError("Survey deadline reached during ReasAtlas retrieval") from exc
        if result.returncode:
            raise ValueError("ReasAtlas retrieval failed: " + result.stderr.strip()[:500])
        payload = json.loads(result.stdout)
        if not isinstance(payload, dict) or "data" not in payload:
            raise ValueError("invalid ReasAtlas response")
        write_text_atomic(path, result.stdout)
    raw = path.read_bytes()
    payload = json.loads(raw)
    # Keep potentially long statements and dependencies in the navigable source file.
    return {
        "authority": "SEARCH_CONTEXT_ONLY", "artifact_ref": ref,
        "sha256": hashlib.sha256(raw).hexdigest(),
        **{k: payload[k] for k in ("request_url", "url", "record_url", "release_id",
                                  "snapshot_id", "actual_mode", "links") if k in payload},
    }
