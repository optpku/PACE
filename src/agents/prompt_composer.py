"""Deterministic assembly of current tasks, separate from role AGENTS.md."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable

from pace.artifacts.workspace import _write_json_atomic, is_rci_critic_material, work_ref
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


def _task_refs(root: Path, refs: Iterable[str]) -> tuple[str, ...]:
    """Resolve prompt references once and omit stale optional reading hints."""
    prefix = work_ref(root, "resources/prompts/")
    resources = prompt_root(root)
    existing = {}
    for value in refs:
        ref = str(value).strip()
        if ref.startswith(prefix):
            ref = str(resources / ref[len(prefix) :])
        if ref not in existing and (root / ref).is_file():
            existing[ref] = None
    return tuple(existing)


def compose_prompt(
    *,
    workdir: Path,
    assembly: PromptAssembly,
    resource_root: Path | None = None,
) -> str:
    """Render a fixed role task without a model call."""
    from pace.runtime.prompts import is_prompt_resource

    root = Path(workdir).resolve()
    inputs = []
    for ref in dict.fromkeys((*assembly.required_refs, *assembly.candidate_refs)):
        path = (root / ref).resolve()
        if not path.is_file():
            if ref in assembly.required_refs:
                raise ValueError(f"required task input is missing: {ref}")
            continue
        if not is_prompt_resource(path, workdir=root):
            inputs.append(ref)
    return render_prompt_template(
        "shared/task.md",
        workdir=workdir,
        resource_root=resource_root,
        target_contract_id=assembly.target_contract_id,
        task=assembly.prompt_seed,
        input_refs="\n".join(f"- `{ref}`" for ref in inputs),
        output_ref=assembly.output_artifact_ref,
        budget="One assigned task.",
    )


def review_file_list(
    root: Path,
    refs: dict[str, str],
    extra: Iterable[tuple[str, str]],
    *,
    proof_label: str = "read completely: current proof",
    on_demand: bool = False,
) -> str:
    """List the common review inputs first and keep the first label for each path."""
    files = [
        ("read completely: literal problem", refs.get("problem_file", work_ref(root, "input/problem.md"))),
        ("target contract", refs.get("target_contract_file", work_ref(root, "input/target_contract.json"))),
        ("problem orientation", refs.get("problem_brief_file", "")),
        (proof_label, refs.get("proof_file", "")),
        *extra,
    ]
    files.extend(
        ("on-demand mathematical context (not verified authority)", ref)
        for name, ref in refs.items() if name.startswith("search_context_")
    )
    required = {refs.get(key) for key in ("problem_file", "target_contract_file", "proof_file", "scope_question_file")}
    labels = {}
    for purpose, path in files:
        if not path or path in labels or (on_demand and is_rci_critic_material(path)):
            continue
        if on_demand and path not in required:
            purpose = "on demand: " + purpose.removeprefix("on-demand ")
        labels[path] = purpose
    return "\n".join(f"- {purpose}: `{path}`" for path, purpose in labels.items())


def render_role_task(name: str, *, workdir: Path, **values: Any) -> str:
    """Keep current template bindings in the task; Codex loads fixed AGENTS.md."""
    render_prompt_template(name, workdir=workdir, **values)
    return "\n\n".join(f"## {name}\n{value}" for name, value in values.items() if name != "turn_dir")


def delivery_instruction(root: Path, context: dict, *, with_reporter: bool = False) -> str:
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
            lambda match: work_ref(workdir) if match[1] == "turn_dir" else f"TASK.{match[1]}",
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
            "shared/guides/" + path.name for path in sorted((resources / "shared/guides").glob("*.md"))
        )
    if shared:
        refs.extend(("shared/transport.md", mode_ref, "shared/output/files.md"))
        on_demand = (
            role in {"WHOLE_PROVER", "DIRECTOR_LED_FRAMER"}
            and standard_research(workdir)
            or role == "PLANNER"
            and compact_planner(workdir, "planner")
        )
        if not on_demand:
            refs.extend(
                ("shared/findings_identity.md", "shared/output/findings.md", "shared/output/memory.md")
            )
    return compose_instructions(
        workdir=workdir,
        role=role,
        resources=resources,
        refs=(*refs, *extra_refs),
        project_skills=project_skills,
    )


def compact_planner(workdir: Path, agent: str) -> bool:
    """Keep the original prompt format for earlier frozen work orders."""
    return (
        agent == "planner"
        and standard_research(workdir)
        and (prompt_root(workdir) / "planner/task.md").is_file()
    )


def build_specialist_assembly(
    *,
    workdir: Path,
    decision: Any,
    target_contract_id: str,
    output_ref: str,
    manifest_ref: str,
    frozen=None, extra_inputs=(), extra_task="", delivery_task="", revision_ref="",
) -> PromptAssembly:
    """Load the frozen context once and assemble only the selected role's inputs."""
    from pace.agents.director.context import task_context
    from pace.artifacts.results import FINDINGS_INDEX_REF
    from pace.runtime.prompts import skill_index_ref

    agent = decision.agent_id
    if frozen is None:
        frozen = task_context(workdir, output_ref)
    standard = standard_research(workdir)
    resources = prompt_root(workdir)
    single_output = standard and (
        agent == "prover" or (agent == "framer" and (resources / "framer/task.md").is_file())
    )
    mode, mode_ref = "SPECIALIST", "shared/specialist.md"
    extra_refs = ()
    if agent == "prover":
        from pace.agents.prover import compose_dependency_task

        required = set(frozen.get("required_refs", ()))
        ref, extra_task = compose_dependency_task(
            workdir=workdir, output_ref=output_ref, target_contract_id=target_contract_id,
            selected_dependencies=[row["source_ref"] for row in frozen.get("bindings", ()) if row["ref"] in required],
        )
        extra_inputs = (ref,)
    elif agent == "framer":
        from pace.agents.framer import framing_refs

        mode, mode_ref = "RESEARCH_FRAMING", "framer/instructions.md"
        extra_refs = framing_refs(standard)
    if not single_output and agent != "planner":
        delivery_task = delivery_instruction(workdir, frozen, with_reporter=agent in {"research", "prover"})
    role_ref = "prover/research.md" if agent == "prover" else f"{agent}/role.md"
    inputs = (*decision.input_refs, *extra_inputs)
    catalog = skill_index_ref(workdir)
    short_plan = compact_planner(workdir, agent)
    discovery_only = short_plan or (agent == "research" and standard)
    methods = (catalog,) if catalog and not discovery_only else ()
    if discovery_only and catalog:
        inputs = tuple(ref for ref in inputs if ref != catalog)
    refs = tuple(
        str(resources / ref)
        for ref in (
            role_ref,
            mode_ref,
            "shared/transport.md",
            "shared/output/files.md",
            *(
                ()
                if single_output or short_plan
                else ("shared/findings_identity.md", "shared/output/findings.md")
            ),
            *extra_refs,
        )
    )
    transport = resources / "shared/transport.md"
    if not transport.is_file():
        raise FileNotFoundError(f"run prompt resource is missing: {transport}")
    required = _task_refs(workdir, (*inputs, *methods, *refs))
    optional = (FINDINGS_INDEX_REF,) if not frozen else ()
    guides = sorted((resources / "shared/guides").glob("*.md"))
    candidates = _task_refs(workdir, (*optional, str(transport), *map(str, guides)))
    assembly = PromptAssembly(
        stage="DIRECTOR_LED_SPECIALIST",
        role="DIRECTOR_LED_" + decision.agent_id.upper(),
        mode=mode,
        target_contract_id=target_contract_id,
        required_refs=required,
        candidate_refs=tuple(dict.fromkeys((*required, *candidates))),
        prompt_seed=render_prompt_template(
            f"{decision.agent_id}/task.md" if single_output or short_plan else "shared/specialist_task.md",
            workdir=workdir,
            objective=decision.prompt_brief,
            output_ref=revision_ref or output_ref,
            dependency_task=extra_task if decision.agent_id == "prover" else "",
            archive=(
                render_prompt_template(
                    "shared/archive_task.md",
                    workdir=workdir,
                    archive_refs=json.dumps(frozen["archive_refs"]),
                )
                if frozen
                else ""
            ),
            **(
                {}
                if single_output
                else {
                    "revision_task": extra_task if revision_ref else "",
                    "delivery": delivery_task,
                    "findings_directory": Path(output_ref).parent / "findings",
                    "memory_task": ""
                    if decision.agent_id in {"research", "prover"}
                    else render_prompt_template(
                        "shared/memory_task.md",
                        workdir=workdir,
                        memory_ref=Path(output_ref).parent / "memory_note.md",
                    ),
                }
            ),
        ),
        output_artifact_ref=output_ref,
    )
    _write_json_atomic(
        (workdir / manifest_ref).with_name("composer_request.json"),
        {"schema_version": PROMPT_ASSEMBLY_SCHEMA_VERSION, **asdict(assembly)},
    )
    return assembly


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
