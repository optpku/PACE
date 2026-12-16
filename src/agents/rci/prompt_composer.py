"""Compose fixed RCI instructions and task-local inputs."""

import json

from pace.agents.prompt_composer import compose_instructions
from pace.artifacts.workspace import work_ref
from pace.runtime.prompts import rci_local_handoff_template, standard_workflow, prompt_root, render_prompt_template

from .roles import AUTHORS, RCI_SKILL_CORE_REF, ROLE_BINDINGS


def instruction_refs(phase: str) -> tuple[str, ...]:
    binding = ROLE_BINDINGS[phase]
    return (
        "rci/shared/instructions.md",
        *(("shared/findings_identity.md",) if phase in AUTHORS else ()),
        binding.prompt_ref.removeprefix("resources/prompts/"),
        "rci/shared/phase_delivery.md",
    )


def skill_refs(phase: str, *, workdir) -> tuple[str, ...]:
    refs = (*ROLE_BINDINGS[phase].skill_refs, RCI_SKILL_CORE_REF)
    return tuple(work_ref(workdir, ref) for ref in dict.fromkeys(refs))


def build_instructions(*, phase: str, workdir) -> str:
    body = compose_instructions(
        workdir=workdir,
        role=ROLE_BINDINGS[phase].role,
        resources=prompt_root(workdir),
        refs=instruction_refs(phase),
    )
    return (
        body
        + "\n\n"
        + render_prompt_template(
            "rci/shared/skills.md",
            workdir=workdir,
            skill_refs="\n".join(
                f"- `{ref}`" for ref in skill_refs(phase, workdir=workdir)
            ),
        )
    )


def build_prompt(
    *, workdir, task, actions, routing, input_refs, output_directory, findings_directory,
    lookup_refs=(),
) -> str:
    if actions and standard_workflow(workdir):
        routing_contract = "Choose the action that follows from the completed mathematical work."
    elif actions:
        routing_contract = render_prompt_template(
            "rci/shared/routing_task.md", workdir=workdir, actions=repr(list(actions))
        )
    else:
        routing_contract = "After writing the assigned Markdown, return an empty JSON object."
    finding_instruction = (
        "Apply the shared finding-identity guidance. Write a complete result "
        f"or cumulative replacement in `{findings_directory}` only when appropriate; "
        "keep intermediate steps and supporting instances in the assigned manuscript."
        if findings_directory
        else "Write your mathematical derivations and objections in review.md."
    )
    handoff = rci_local_handoff_template(workdir) if actions and findings_directory else None
    if handoff:
        finding_instruction = render_prompt_template(
            handoff, workdir=workdir, findings_directory=findings_directory
        ).strip()
    else:
        lookup_refs = ()  # Keep the prompt frozen by an earlier turn.
    files = [
        f"- {kind}: `{ref}`" for kind, refs in input_refs.items() for ref in refs
        if ref not in lookup_refs
    ]
    if lookup_refs:
        files.append("\nEarlier supporting sources available for lookup:")
        files.extend(f"- `{ref}`" for ref in input_refs["SOURCE"] if ref in lookup_refs)
    return render_prompt_template(
        "rci/shared/task.md",
        workdir=workdir,
        task=task,
        routing_contract=routing_contract,
        routing_identities=json.dumps(routing) if routing else "",
        input_refs="\n".join(files),
        output_directory=output_directory,
        finding_instruction=finding_instruction,
    )
