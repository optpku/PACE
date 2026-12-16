"""Deliver one Director assignment to RCI and publish the original work."""

import json
import os
from pathlib import Path

from pace.agents.director.dispatch import SpecialistAdapterResult
from pace.artifacts.workspace import _write_text_atomic, is_rci_critic_material, work_ref
from pace.runtime.prompts import standard_workflow
from pace.runtime.semantic import diagnostic_messages

from .phase_runner import RciPhaseRunner
from .pipeline import RciPipeline


def build_rci_handler(*, llm, workdir):
    root = Path(workdir)

    def run(**kwargs):
        output = root / kwargs["output_ref"]
        attempt = output.parent / "rci" / "attempt_001"
        outcome_path = attempt / "outcome.json"
        saved = json.loads(outcome_path.read_text()) if outcome_path.is_file() else None
        if saved is None or saved["outcome"] == "INTERFACE_FAILED":
            context = kwargs["context"]
            decision = kwargs["decision"]
            anchor = work_ref(root, "input/target_contract.json")
            excluded = {
                anchor,
                context["assignment_ref"],
                work_ref(root, "input/request.md"),
                work_ref(root, "state/proof_loop_budget.json"),
                str(Path(context["assignment_ref"]).with_name("context.json")),
                decision.research_problem_ref,
                context["verified_progress_ref"],
            }
            # The Director has already frozen these inputs and snapshotted
            # mutable references. Its navigation and archives are separate.
            selected = tuple(
                ref
                for ref in kwargs["input_refs"]
                if ref not in excluded and (root / ref).is_file()
            )
            work_item = root / context["assignment_ref"]
            frozen_path = work_item.with_name("context.json")
            frozen = json.loads(frozen_path.read_text()) if frozen_path.is_file() else {}
            lookup = set(frozen.get("rci_lookup_refs", ()))
            related = tuple(
                ref for ref in selected if ref not in lookup and Path(ref).name == "candidate.md"
            )
            mechanisms = {
                ref: _mechanism_identity(root, ref)
                for ref in selected
                if ref not in lookup and Path(ref).name == "mechanism.md"
            }
            sources = tuple(
                ref for ref in selected if ref not in related and ref not in mechanisms
            )
            independent = _independent_source_refs(
                root, context["completed_result_refs"]
            )
            brief = decision.prompt_brief
            if "rci_lookup_refs" in frozen:
                # The execution copy of decision.input_refs includes every frozen
                # prerequisite. Its membership cannot identify a Director citation.
                route = frozen.get("scope") or json.loads((root / frozen["route_context"]["ref"]).read_text())
                aliases = {row["source_ref"]: row["ref"] for row in frozen["bindings"]}
                passages = []
                for node in route["obligations"]:
                    for part in ("statement", "scope"):
                        ref = aliases.get(node.get(f"{part}_ref"))
                        locator = node.get(f"{part}_locator")
                        if ref and locator:
                            passages.append(f"- `{ref}{locator}`")
                if passages:
                    brief += "\nAssigned DAG passages:\n" + "\n".join(dict.fromkeys(passages))
            else:
                # Older work orders froze their source list without priorities.
                direct_refs = set(decision.input_refs) | set(decision.change_refs)
                for _, premises in decision.review_uses:
                    direct_refs.update(premises or ())
                lookup = {ref for ref in independent.intersection(sources) - direct_refs
                          if "sources" in Path(ref).parts}
            RciPipeline(phase_runner=RciPhaseRunner(llm=llm, background_sources=lookup)).run(
                workdir=root,
                round_root=attempt,
                round_index=kwargs["round_index"],
                target_contract_id=context["target_contract_id"],
                target_anchor_ref=anchor,
                work_item_ref=context["assignment_ref"],
                research_operation=decision.research_operation,
                research_problem_ref=decision.research_problem_ref,
                source_refs=sources,
                independent_source_refs=tuple(
                    ref for ref in sources if ref in independent
                ),
                related_candidate_refs=related,
                mechanisms=mechanisms,
                task_brief=brief,
            )
            saved = json.loads(outcome_path.read_text())

        outcome_ref = outcome_path.relative_to(root).as_posix()
        refs = list(dict.fromkeys((outcome_ref, *saved["published_refs"])))
        if saved["outcome"] == "INTERFACE_FAILED":
            failure = saved["failure"]
            return {
                **SpecialistAdapterResult(
                    agent_id="rci",
                    status="INTERFACE_FAILED",
                    failure_class="HOST_INTERFACE",
                    reason_code=saved["reason"],
                    diagnostics_ref=outcome_ref,
                ).to_json(),
                "diagnostic_refs": refs,
                "diagnostics": failure["diagnostics"],
                "message": "RCI 接口失败："
                + "；".join(diagnostic_messages([failure]) or [failure["message"]]),
            }

        def link(ref):
            path = Path(ref)
            return f"- [{path.parent.name}/{path.name}]({Path(os.path.relpath(root / ref, output.parent)).as_posix()})"

        sections = [
            "# RCI research handoff",
            "Authority: SEARCH_CONTEXT_ONLY",
            f"Outcome: {saved['outcome']} ({saved['reason']})",
        ]
        problem_ref = (
            saved["candidate_ref"]
            or kwargs["decision"].research_problem_ref
            or kwargs["context"]["assignment_ref"]
        )
        sections.append("## Current question\n" + link(problem_ref))
        concise = standard_workflow(root)
        evidence = saved["evidence_refs"]
        visible = refs
        derivations = dict(saved["critic_derivations"])
        if concise:
            evidence = [ref for ref in evidence if not is_rci_critic_material(ref)]
            visible = [ref for ref in refs if Path(ref).suffix == ".md" and not is_rci_critic_material(ref)]
            if saved.get("handoff_note"):
                sections.append("## Next research step\n" + saved["handoff_note"])
                # Selecting the outer handoff gives its closing review, even
                # when a single dispatch explored several different mechanisms.
                derivations[kwargs["output_ref"]] = [saved["evidence_refs"][-1]]
            elif evidence and evidence[-1] in derivations:
                derivations[kwargs["output_ref"]] = derivations[evidence[-1]]
        manuscripts = saved["manuscript_refs"]
        if evidence and (not concise or evidence[-1] not in {problem_ref, *manuscripts}):
            sections.append("## Latest original research note\n" + link(evidence[-1]))
        if manuscripts:
            title = "Original manuscripts" if concise else "Manuscripts for independent verification"
            sections.append(f"## {title}\n" + "\n".join(map(link, manuscripts)))
        if saved["failure"]:
            sections.append("## Missing input\n" + saved["failure"]["message"])
        if concise:
            linked = {problem_ref, *saved["manuscript_refs"], *evidence[-1:]}
            visible = [ref for ref in visible if ref not in linked]
        if visible:
            sections.append("## Original phase files\n" + "\n".join(map(link, visible)))
        _write_text_atomic(output, "\n\n".join(sections) + "\n")

        result = {
            **SpecialistAdapterResult(
                agent_id="rci",
                status="SUCCEEDED",
                deliverable_ref=kwargs["output_ref"],
                reason_code=saved["reason"],
            ).to_json(),
            "published_refs": refs,
            "research_problem_ref": problem_ref,
            "manuscript_refs": saved["manuscript_refs"],
            "manuscript_dependencies": saved["manuscript_dependencies"],
            "critic_derivations": derivations,
            **({"progress_by_ref": saved["progress_by_ref"]} if saved.get("progress_by_ref") else {}),
        }
        if kwargs.get("on_accept"):
            kwargs["on_accept"](result)
        return result

    return run


def _mechanism_identity(root: Path, ref: str) -> str:
    receipt = (root / ref).with_name("output.json")
    if receipt.is_file():
        record = json.loads(receipt.read_text())
        identity = record.get("mechanism_id")
        if (
            record.get("mechanism_ref") == ref
            and identity
            and (root / identity).is_file()
        ):
            return identity
    return ref


def _independent_source_refs(root, completed_result_refs):
    """Identify acquired source material among the supplied files."""

    refs = {work_ref(root, "input/problem.md")}
    for ref in completed_result_refs:
        if Path(ref).name != "agent_result.json":
            continue
        result = json.loads((root / ref).read_text())
        if result.get("agent_id") != "survey" or result.get("status") != "SUCCEEDED":
            continue
        report_ref = result["deliverable_ref"]
        refs.add(report_ref)
        source_dir = Path(report_ref).parent / "sources"
        refs.update(
            item
            for item in result.get("published_refs", ())
            if Path(item).is_relative_to(source_dir)
        )
    return refs
