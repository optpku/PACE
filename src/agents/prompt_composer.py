"""Deterministic assembly of current tasks, separate from role AGENTS.md."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

from pace.artifacts.workspace import _write_json_atomic, work_ref
from pace.runtime.prompts import prompt_root, render_prompt_template, standard_research

PROMPT_ASSEMBLY_SCHEMA_VERSION = "prompt_assembly/v3"


@dataclass(frozen=True)
class PromptAssembly:
    stage: str
    role: str
    mode: str
    target_contract_id: str
    candidate_refs: tuple[str, ...] = ()
    required_refs: tuple[str, ...] = ()
    prompt_seed: str = ""
    output_artifact_ref: str = ""

    def to_json(self) -> dict[str, Any]:
        return {
            "schema_version": PROMPT_ASSEMBLY_SCHEMA_VERSION,
            "stage": self.stage,
            "role": self.role,
            "mode": self.mode,
            "target_contract_id": self.target_contract_id,
            "candidate_refs": list(self.candidate_refs),
            "required_refs": list(self.required_refs),
            "prompt_seed": self.prompt_seed,
            "output_artifact_ref": self.output_artifact_ref,
        }


def build_prompt_assembly(
    *,
    workdir: Path,
    stage: str,
    role: str,
    mode: str,
    target_contract_id: str,
    manifest_path: Path | None = None,
    candidate_file_refs: Iterable[str] = (),
    required_file_refs: Iterable[str] = (),
    prompt_seed: str = "",
    output_artifact_ref: str = "",
) -> PromptAssembly:
    """Prepare Composer refs without inspecting mathematical files."""

    root = Path(workdir)
    resource_root = prompt_root(root)
    # Caller-owned references are reading hints. Omit stale optional paths
    # without inspecting their mathematical contents or building a registry.
    required_refs = _existing_refs(root, required_file_refs)
    transport = resource_root / "shared/transport.md"
    if not transport.is_file():
        raise FileNotFoundError(f"run prompt resource is missing: {transport}")
    guides = sorted((resource_root / "shared/guides").glob("*.md"))
    candidate_refs = _existing_refs(
        root, (*candidate_file_refs, str(transport), *required_refs, *map(str, guides))
    )
    assembly = PromptAssembly(
        stage=str(stage or "").upper(),
        role=str(role or "").upper(),
        mode=str(mode or "").upper(),
        target_contract_id=str(target_contract_id or ""),
        candidate_refs=candidate_refs,
        required_refs=required_refs,
        prompt_seed=str(prompt_seed or ""),
        output_artifact_ref=str(output_artifact_ref or ""),
    )
    if manifest_path is not None:
        path = Path(manifest_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        _write_json_atomic(path, assembly.to_json())
    return assembly


def load_prompt_assembly(path: Path) -> PromptAssembly:
    """Restore the committed file collection alongside its saved role prompt."""

    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    return PromptAssembly(
        stage=raw["stage"],
        role=raw["role"],
        mode=raw["mode"],
        target_contract_id=raw["target_contract_id"],
        candidate_refs=tuple(raw["candidate_refs"]),
        required_refs=tuple(raw["required_refs"]),
        prompt_seed=raw["prompt_seed"],
        output_artifact_ref=raw["output_artifact_ref"],
    )


def _canonical_ref(value: str, root: Path) -> str:
    raw = str(value or "").strip()
    prefix = work_ref(root, "resources/prompts/")
    if raw.startswith(prefix):
        return str(prompt_root(root) / raw[len(prefix) :])
    return raw


def _is_file_ref(root: Path, value: str) -> bool:
    path = Path(value)
    resolved = (path if path.is_absolute() else root / path).resolve()
    return resolved.is_file()


def _existing_refs(root: Path, values: Iterable[str]) -> tuple[str, ...]:
    refs = (
        _canonical_ref(str(value).strip(), root)
        for value in values
        if str(value).strip()
    )
    return tuple(dict.fromkeys(ref for ref in refs if _is_file_ref(root, ref)))


class PromptComposerError(ValueError):
    """A Composer transport or output failure owned by the Host interface."""

    failure_owner = "HOST"
    reason_code = "prompt_composer_interface_failed"

    def __init__(
        self, message: str, *, diagnostics: Iterable[dict[str, Any]] = ()
    ) -> None:
        super().__init__(message)
        self.diagnostics = tuple(diagnostics)


@dataclass(frozen=True)
class PromptComposerResult:
    final_prompt: str
    call_id: str


def compose_prompt(
    *,
    workdir: Path,
    assembly: PromptAssembly,
    input_refs: Iterable[str],
    resource_root: Path | None = None,
) -> PromptComposerResult:
    """Render a fixed role task without a model call."""
    from pace.runtime.prompts import is_prompt_resource

    root = Path(workdir).resolve()
    inputs = []
    for ref in dict.fromkeys(
        (*assembly.required_refs, *input_refs, *assembly.candidate_refs)
    ):
        path = (root / ref).resolve()
        if not path.is_file():
            if ref in assembly.required_refs:
                raise PromptComposerError(f"required task input is missing: {ref}")
            continue
        if not is_prompt_resource(path, workdir=root):
            inputs.append(ref)
    prompt = render_prompt_template(
        "shared/task.md",
        workdir=workdir,
        resource_root=resource_root,
        target_contract_id=assembly.target_contract_id,
        task=assembly.prompt_seed,
        input_refs="\n".join(f"- `{ref}`" for ref in inputs),
        output_ref=assembly.output_artifact_ref,
        budget="One assigned task.",
    )
    return PromptComposerResult(final_prompt=prompt, call_id="")


__all__ = [
    "PromptComposerError",
    "PromptComposerResult",
    "compose_prompt",
]


def render_role_task(name: str, *, workdir: Path, **values: Any) -> str:
    """Keep current template bindings in the task; Codex loads fixed AGENTS.md."""
    render_prompt_template(name, workdir=workdir, **values)
    return "\n\n".join(
        f"## {name}\n{value}" for name, value in values.items() if name != "turn_dir"
    )


def delivery_instruction(
    root: Path, context: dict, *, with_reporter: bool = False
) -> str:
    if not context:
        return ""
    common = render_prompt_template("shared/delivery.md", workdir=root)
    if with_reporter and context.get("direct_progress"):
        delivery = common + "\n" + render_prompt_template("research/direct_progress.md", workdir=root)
        if base := context.get("strengthening_base"):
            delivery += (
                f"\nWrite a scoped addendum to `{base['source']['ref']}` (checked in `{base['receipt']['ref']}`). "
                "Name the exact base section and the new claim. Prove the change and its bridges: "
                "which assumptions, estimates and downstream conclusions still hold or need repair? "
                "Cite unchanged proofs. The addendum receives its own independent verdict."
            )
        return delivery
    if with_reporter:
        return render_prompt_template("shared/reporter_delivery.md", workdir=root, common=common)
    return common


def compose_instructions(
    *,
    workdir: Path,
    role: str,
    resources: Path,
    refs: Iterable[str],
    project_skills: bool = False,
) -> str:
    """Join the fixed fragments explicitly selected by a role module."""
    import re

    fragments = []
    for ref in refs:
        body = (resources / ref).read_text(encoding="utf-8")
        body = re.sub(
            r"\{\{([a-z][a-z0-9_]*)\}\}",
            lambda match: (
                work_ref(workdir) if match[1] == "turn_dir" else f"TASK.{match[1]}"
            ),
            body,
        )
        fragments.append(f"<!-- Source: {ref} -->\n{body.strip()}")
    instructions = render_prompt_template(
        "shared/instructions.md",
        workdir=workdir,
        resource_root=resources,
        role=role,
        problem_directory=Path(workdir).resolve(),
        turn_directory=work_ref(workdir),
        body="\n\n".join(fragments),
    )
    if project_skills:
        from pace.runtime.prompts import project_skill_paths

        project, paths = project_skill_paths(Path(workdir).resolve())
        if project is not None and paths:
            instructions += render_prompt_template(
                "shared/project_skills.md",
                workdir=workdir,
                resource_root=resources,
                project_directory=json.dumps(project.as_posix(), ensure_ascii=False),
                skill_paths=json.dumps(paths, ensure_ascii=False),
            )
    return instructions


def specialist_instructions(
    *,
    workdir: Path,
    role: str,
    resources: Path,
    role_ref: str,
    extra_refs: tuple[str, ...] = (),
    guides: bool = True,
    shared: bool = True,
    project_skills: bool = True,
    mode_ref: str = "shared/specialist.md",
) -> str:
    refs = [role_ref]
    if guides:
        refs.extend(
            "shared/guides/" + path.name
            for path in sorted((resources / "shared/guides").glob("*.md"))
        )
    if shared:
        refs.extend(("shared/transport.md", mode_ref, "shared/output/files.md"))
        on_demand = (role in {"WHOLE_PROVER", "DIRECTOR_LED_FRAMER"} and standard_research(workdir)
                     or role == "PLANNER" and compact_planner(workdir, "planner"))
        if not on_demand:
            refs.extend(("shared/findings_identity.md", "shared/output/findings.md", "shared/output/memory.md"))
    return compose_instructions(
        workdir=workdir,
        role=role,
        resources=resources,
        refs=(*refs, *extra_refs),
        project_skills=project_skills,
    )


def compact_planner(workdir: Path, agent: str) -> bool:
    """Keep the original prompt format for earlier frozen work orders."""
    return (agent == "planner" and standard_research(workdir)
            and (prompt_root(workdir) / "planner/task.md").is_file())


def build_specialist_assembly(
    *,
    workdir: Path,
    decision: Any,
    target_contract_id: str,
    output_ref: str,
    manifest_ref: str,
    role_ref: str,
    mode: str = "SPECIALIST",
    mode_ref: str = "shared/specialist.md",
    extra_refs: tuple[str, ...] = (),
    frozen: dict,
    extra_task: str = "",
    extra_inputs: tuple[str, ...] = (),
    delivery_task: str = "",
    revision_ref: str = "",
) -> PromptAssembly:
    """Freeze common task structure using the policy supplied by its owning role."""
    from pace.artifacts.results import FINDINGS_INDEX_REF
    from pace.runtime.prompts import skill_index_ref

    single_output = standard_research(workdir) and (
        decision.agent_id == "prover" or
        (decision.agent_id == "framer" and (prompt_root(workdir) / "framer/task.md").is_file())
    )
    inputs = (*decision.input_refs, *extra_inputs)
    catalog = skill_index_ref(workdir)
    short_plan = compact_planner(workdir, decision.agent_id)
    discovery_only = short_plan or (decision.agent_id == "research" and standard_research(workdir))
    methods = (catalog,) if catalog and not discovery_only else ()
    if discovery_only and catalog:
        inputs = tuple(ref for ref in inputs if ref != catalog)
    refs = tuple(
        work_ref(workdir, "resources/prompts/" + ref)
        for ref in (
            role_ref,
            mode_ref,
            "shared/transport.md",
            "shared/output/files.md",
            *(() if single_output or short_plan else ("shared/findings_identity.md", "shared/output/findings.md")),
            *extra_refs,
        )
    )
    return build_prompt_assembly(
        workdir=workdir,
        stage="DIRECTOR_LED_SPECIALIST",
        role="DIRECTOR_LED_" + decision.agent_id.upper(),
        mode=mode,
        target_contract_id=target_contract_id,
        candidate_file_refs=(
            *inputs,
            *methods,
            *refs,
            *(
                (FINDINGS_INDEX_REF,)
                if not frozen and (workdir / FINDINGS_INDEX_REF).is_file()
                else ()
            ),
        ),
        required_file_refs=(*inputs, *methods, *refs),
        prompt_seed=render_prompt_template(
            f"{decision.agent_id}/task.md" if single_output or short_plan else "shared/specialist_task.md",
            workdir=workdir,
            objective=decision.prompt_brief,
            output_ref=revision_ref or output_ref,
            dependency_task=extra_task if decision.agent_id == "prover" else "",
            archive=(render_prompt_template("shared/archive_task.md", workdir=workdir,
                                            archive_refs=json.dumps(frozen["archive_refs"])) if frozen else ""),
            **({} if single_output else {
                "revision_task": extra_task if revision_ref else "",
                "delivery": delivery_task,
                "findings_directory": Path(output_ref).parent / "findings",
                "memory_task": "" if decision.agent_id in {"research", "prover"} else render_prompt_template(
                    "shared/memory_task.md", workdir=workdir, memory_ref=Path(output_ref).parent / "memory_note.md"
                ),
            }),
        ),
        output_artifact_ref=output_ref,
        manifest_path=(workdir / manifest_ref).with_name("composer_request.json"),
    )


def append_skill_catalog(prompt: str, *, workdir: Path, on_demand: bool = False) -> str:
    """Expose method discovery without selecting methods or reading run evidence."""

    from pace.runtime.prompts import skill_index_ref

    ref = skill_index_ref(workdir)
    if ref is None:
        return prompt
    if on_demand:
        if ref in prompt:
            return prompt  # The frozen task already lists the catalog for lookup.
        return f"{prompt.rstrip()}\n\nMethod catalog (consult for a specific technique): `{ref}`."
    catalog = (Path(workdir) / ref).read_text(encoding="utf-8").strip()
    return render_prompt_template(
        "shared/skill_catalog.md",
        workdir=workdir,
        prompt=prompt.rstrip(),
        index_ref=ref,
        catalog=catalog,
    )
