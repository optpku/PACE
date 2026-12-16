"""Framer role: fixed instructions, current task assembly and execution."""

from __future__ import annotations

from pathlib import Path

from pace.runtime.prompts import standard_research
from pace.agents.prompt_composer import specialist_instructions


def framing_refs(standard: bool) -> tuple[str, ...]:
    refs = ("shared/literal_target.md",)
    return refs if standard else (*refs, "shared/contracts/research.md", "shared/artifact_writing.md")


def build_instructions(*, workdir: Path, resources: Path) -> str:
    standard = standard_research(workdir)
    return specialist_instructions(
        workdir=workdir,
        role="DIRECTOR_LED_FRAMER",
        resources=resources,
        role_ref="framer/role.md",
        project_skills=False,
        guides=not standard,
        mode_ref="framer/instructions.md",
        extra_refs=framing_refs(standard),
    )
