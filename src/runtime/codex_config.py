"""Per-invocation Codex settings for PACE-owned mathematical roles."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

_AUTH_LOCK = threading.RLock()


def isolated_codex_args(workdir: Path, *, agent_home: Path | None = None) -> list[str]:
    """Keep authentication in CODEX_HOME while excluding personal context.

    Provider options supplied explicitly by codex_wrapper.sh remain CLI
    overrides. Neither the user's files nor their Codex settings are changed.
    """
    root = Path(workdir).resolve()
    codex_directory = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    skill_roots = {codex_directory / "skills", Path.home() / ".agents/skills"}
    skill_roots.update(parent / ".agents/skills" for parent in (root, *root.parents))
    # The enablement key is the SKILL.md file, not its containing directory.
    # Disable discovered standalone skills; PACE supplies its own saved Skills
    # explicitly through role prompts rather than Codex's personal catalog.
    skills = sorted({str(path.resolve()) for directory in skill_roots
                     if directory.is_dir() for path in directory.rglob("SKILL.md")})
    disabled_skills = "[" + ",".join(
        "{path=" + json.dumps(path, ensure_ascii=False) + ",enabled=false}"
        for path in skills
    ) + "]"
    args = ["--ignore-user-config"]
    settings = {
        "features.memories": "false",
        "memories.use_memories": "false",
        "memories.generate_memories": "false",
        "features.plugins": "false",
        "features.apps": "false",
        "features.hooks": "false",
        "features.multi_agent": "false",
        "project_doc_max_bytes": (
            str(max(32768, (agent_home / "AGENTS.md").stat().st_size)) if agent_home else "0"
        ),
        "project_root_markers": "[]",
        "skills.config": disabled_skills,
    }
    for key, value in settings.items():
        args.extend(["-c", f"{key}={value}"])
    return args


def check_codex_isolation(executable: str) -> dict[str, Any]:
    """Check local CLI capabilities without authentication or inference."""
    row = {"name": "codex_isolation", "ok": False, "path": executable,
           "detail": "update Codex CLI: PACE requires --ignore-user-config and context-isolation settings"}
    try:
        result = subprocess.run([executable, "exec", "--help"], capture_output=True,
                                text=True, timeout=15, stdin=subprocess.DEVNULL, check=False)
        if result.returncode != 0 or "--ignore-user-config" not in result.stdout:
            return row
        result = subprocess.run([executable, "features", "list"], capture_output=True,
                                text=True, timeout=15, stdin=subprocess.DEVNULL, check=False)
        names = {line.split()[0] for line in result.stdout.splitlines() if line.split()}
        required = {"memories", "plugins", "apps", "hooks", "multi_agent"}
        if result.returncode == 0 and required <= names:
            row.update(ok=True, detail="supports isolated role calls; authentication is reused")
    except (OSError, subprocess.SubprocessError) as exc:
        row["detail"] = f"cannot check Codex isolation ({type(exc).__name__}); update Codex CLI"
    return row


@contextmanager
def isolated_codex_environment(
    environment: dict[str, str], directory: Path, *, reuse_auth: bool = True
) -> Iterator[dict[str, str]]:
    """Reuse only authentication in the selected Codex configuration home."""
    source = Path(environment.get("CODEX_HOME") or Path.home() / ".codex")
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    authentication = source / "auth.json"
    local = directory / "auth.json"
    with _AUTH_LOCK:
        original = authentication.read_bytes() if reuse_auth and authentication.is_file() else None
        if original is not None:
            try:
                local.symlink_to(authentication.resolve())
            except FileExistsError:
                # Persistent role homes already have the shared authentication link.
                pass
    try:
        yield {**environment, "CODEX_HOME": str(directory)}
    finally:
        # Some CLI versions replace auth.json atomically, replacing the symlink.
        # Preserve a normal credential refresh without overwriting a newer login.
        with _AUTH_LOCK:
            if original is not None and local.is_file() and not local.is_symlink():
                refreshed = local.read_bytes()
                if (
                    refreshed != original
                    and authentication.is_file()
                    and authentication.read_bytes() == original
                ):
                    fd, name = tempfile.mkstemp(prefix=".pace-auth-", dir=source)
                    temporary = Path(name)
                    try:
                        with os.fdopen(fd, "wb") as stream:
                            stream.write(refreshed)
                        temporary.replace(authentication)
                    finally:
                        temporary.unlink(missing_ok=True)


def retry_codex_args(*, base_url="") -> list[str]:
    """One internal recovery profile; custom wrapper endpoints remain selected."""
    custom = os.environ.get("NL_PROOF_CODEX_AUTH_MODE") == "api_key"
    provider = (
        os.environ.get("NL_PROOF_CODEX_PROVIDER_NAME", "pace")
        if custom
        else "pace_openai"
    )
    settings = {}
    if base_url:
        provider = "pace_responses"
        settings.update({
            "model_provider": json.dumps(provider),
            f"model_providers.{provider}.name": '"PACE Responses"',
            f"model_providers.{provider}.wire_api": '"responses"',
            f"model_providers.{provider}.base_url": json.dumps(base_url),
            f"model_providers.{provider}.env_key": '"PACE_API_KEY"',
            f"model_providers.{provider}.requires_openai_auth": "false",
            f"model_providers.{provider}.supports_websockets": "false",
            "shell_environment_policy.exclude": '["PACE_API_KEY", "OPENAI_API_KEY", "NL_PROOF_CODEX_API_KEY"]',
        })
    elif not custom:
        settings.update(
            {
                "model_provider": json.dumps(provider),
                f"model_providers.{provider}.name": '"OpenAI"',
                f"model_providers.{provider}.wire_api": '"responses"',
                f"model_providers.{provider}.requires_openai_auth": "true",
                f"model_providers.{provider}.supports_websockets": "true",
            }
        )
    settings.update(
        {
            f"model_providers.{provider}.request_max_retries": "8",
            f"model_providers.{provider}.stream_max_retries": "20",
        }
    )
    return [
        item for key, value in settings.items() for item in ("-c", f"{key}={value}")
    ]
