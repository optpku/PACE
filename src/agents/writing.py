"""Prepare and call a report or theory-paper author using the request's frozen resources."""

from __future__ import annotations

from pathlib import Path

from pace.agents.prompt_composer import PromptAssembly, compose_instructions, compose_prompt
from pace.artifacts.results import FINDINGS_ARCHIVE_REF, FINDINGS_CATALOG_REF
from pace.artifacts.workspace import _write_text_atomic, stage_ref, work_ref
from pace.runtime.agent_environment import prepare_role_environment
from pace.runtime.prompts import render_prompt_template
from pace.runtime.semantic import begin_artifact_call


def write_draft(llm, *, workdir: Path, action, state, attempt, task_id, output_ref, on_accept):
    paper = action in ("paper-outline", "paper")
    outline = action in ("outline", "paper-outline")
    prefix = "theory_paper" if paper else "research_report"
    step = "outline" if outline else "writer"
    name = f"{prefix}_{step}"
    role = name.upper()
    stage = f"HOST_{role}" if paper else role
    resources = state["resources_ref"]
    prompts = workdir / resources / "prompts"
    guide = f"{'paper' if paper else 'report'}_writer/{step}.md"
    skill = f"{resources}/skills/{prefix.replace('_', '-')}-composition/SKILL.md"
    prepare_role_environment(
        workdir,
        role,
        instructions=compose_instructions(
            workdir=workdir,
            role=role,
            resources=prompts,
            refs=(guide,),
            project_skills=True,
        ),
    )

    guides = (f"{resources}/prompts/{guide}", skill)
    selected = () if outline else (state["outline_ref"],)
    required = (
        (state["request_ref"], *guides, *selected) if paper else (state["request_ref"], *selected, *guides)
    )
    candidates = (
        *required,
        *(("work/state/current_turn.json",) if action == "outline" else ()),
        "memory/README.md",
        "results/findings/README.md",
        FINDINGS_CATALOG_REF,
        FINDINGS_ARCHIVE_REF,
        *(("results/research_report.md",) if paper else ()),
        *(
            work_ref(workdir, ref)
            for ref in (
                "input/problem.md",
                "input/request.md",
                "input/target_contract.json",
                "final_report.json",
            )
        ),
    )
    refs = tuple(dict.fromkeys(ref for ref in candidates if (workdir / ref).is_file()))
    template = {"workdir": workdir, "resource_root": prompts}
    values = dict(
        run_directory=workdir.resolve(),
        request_ref=state["request_ref"],
        skill_ref=skill,
        output_ref=output_ref,
    )
    if paper:
        task = render_prompt_template("paper_writer/task.md", **template, **values)
        delivery = (
            {}
            if outline
            else dict(
                outline_ref=state["outline_ref"],
                output_directory=Path(output_ref).parent,
                template_ref=f"{resources}/templates/neurips2026/neurips_2026.sty",
            )
        )
        task += render_prompt_template(f"paper_writer/{step}_delivery.md", **template, **delivery)
    else:
        if not outline:
            values["outline_ref"] = state["outline_ref"]
        task = render_prompt_template(f"report_writer/{step}_task.md", **template, **values)
    prompt = compose_prompt(
        workdir=workdir,
        resource_root=prompts,
        assembly=PromptAssembly(
            stage=stage,
            role=role,
            mode="",
            target_contract_id="",
            candidate_refs=refs,
            required_refs=required,
            prompt_seed=task,
            output_artifact_ref=output_ref,
        ),
    )
    _write_text_atomic(workdir / attempt / "final_prompt.md", prompt)
    metadata = {
        "agent_id": name,
        "output_refs": [output_ref],
        "inline_task": True,
        "task_id": task_id,
        "protected_input_refs": refs,
        "request_ref": state["request_ref"],
        "stage_ref": stage_ref(workdir=workdir, final=True),
    }
    if paper:
        (workdir / output_ref).parent.mkdir(parents=True, exist_ok=True)
        metadata["output_dirs"] = [] if outline else [str(Path(output_ref).parent)]
    else:
        metadata["round_index"] = 0
        if not outline:
            metadata["outline_ref"] = state["outline_ref"]
    return begin_artifact_call(
        llm,
        prompt,
        workdir=workdir,
        call_name=name,
        role=role,
        stage=stage,
        input_refs=refs,
        metadata=metadata,
        on_transport_success=on_accept,
    )
