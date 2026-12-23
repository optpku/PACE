from __future__ import annotations

import json
from functools import partial
from pathlib import Path
from typing import Any

from pace.agents.director.agent import run_global_director
from pace.agents.director.dispatch import build_default_specialist_handlers
from pace.agents.prompt_composer import compose_prompt
from pace.agents.director.findings import check_stage_findings
from pace.agents.director.loop import DirectorLedEngine
from pace.agents.director.state import DirectorLedEngineError, DirectorLedState
from pace.agents.director.verification import build_default_verifier
from pace.agents.director.workflow import finalize_engine_failure, initialize_engine, run_research_turn
from pace.agents.orientation import run_problem_orientation
from pace.artifacts.setup import load_setup, save_setup, setup_ref
from pace.artifacts.workspace import RunWorkspace
from pace.orchestrator.memory import commit_round_memory
from pace.orchestrator.recovery import RecoveryError
from pace.orchestrator.results import publish_stage_findings, publish_terminal_report
from pace.contracts.problem.loader import Problem, canonical_problem_text
from pace.pipeline_types import PipelineConfig, PipelineResult
from pace.reporting.terminal_report import FINAL_REPORT_SCHEMA_VERSION
from pace.runtime.role_models import RoleModels
from pace.artifacts.events import profile_span
from pace.runtime.prompts import (
    materialize_run_resources,
    prompt_root,
    research_graph_mode,
    validate_resource_snapshot,
)
from pace.runtime.semantic import StructuredSemanticResult


def _director_control_context(*, research_context: dict[str, Any] | None, mode: str | None) -> str:
    """Expose only scheduling metadata to the Director prompt."""

    rows = [f"mode={str(mode or '').strip()}"]
    if isinstance(research_context, dict):
        refs = research_context.get("input_refs")
        if isinstance(refs, (list, tuple)):
            visible = [str(ref).strip() for ref in refs if str(ref).strip()]
            if visible:
                rows.append("inherited_input_refs=" + ",".join(visible))
    return "\n".join(rows)


class DirectorHarness:
    """Own one turn from resource setup and Orientation to its terminal delivery."""

    def __init__(self, config: PipelineConfig) -> None:
        self.config = config
        self.models = RoleModels(config)
        self.commit_memory = commit_round_memory
        self.commit_results = partial(publish_stage_findings, editor=self._edit_results)
        self.publish_terminal = partial(publish_terminal_report, editor=self._edit_results)

    def _edit_results(self, **batch):
        from pace.agents.reporter_library import edit_results

        edit_results(llm=self.models.core, **batch)

    @staticmethod
    def _prepare_turn_handoff(ws: RunWorkspace, source_turn_id: str) -> None:
        """Bind the prior committed records for the next mathematical task."""
        context = json.loads(ws.path(ws.work_ref("input/continuation_context.json")).read_text())
        refs = tuple(dict.fromkeys(context["input_refs"]))
        ws.write_text_atomic(
            ws.work_ref("input/handoff.md"),
            f"# Previous mathematical work: {source_turn_id}\n\n"
            + "These records are search context. The current literal target remains authoritative.\n\n"
            + "\n".join(f"- `{ref}`" for ref in refs)
            + "\n",
        )

    @staticmethod
    def _save_policy(ws: RunWorkspace, policy: dict[str, Any]) -> None:
        ws.write_json(
            ws.work_ref("state/research_execution_policy.json"),
            {
                "schema_version": "research_execution_policy/v1",
                "resource_variant": policy["resource_variant"],
                "mode": policy["mode"],
                "requested_mode": policy["requested_mode"],
                "mode_source": policy.get("mode_source", "CLI"),
                "mode_reason": policy.get("mode_reason", ""),
                "control_context": policy["control_context"],
                "max_calls": policy.get("max_calls"),
                "max_seconds": policy.get("max_seconds"),
                **({"rci_exploration_seconds": policy["rci_exploration_seconds"]}
                   if policy.get("rci_exploration_seconds") else {}),
                "max_rounds": policy.get("max_rounds"),
            },
        )

    def prepare(
        self,
        ws: RunWorkspace,
        problem: Problem,
        *,
        request: str,
        research_context: dict[str, Any] | None = None,
        source_turn_id: str = "",
    ) -> dict[str, Any]:
        """Save initialization before callbacks or cancellable model work."""
        text = canonical_problem_text(problem.text)
        ws.write_text(ws.work_ref("input/request.md"), request)
        ws.write_text(ws.work_ref("input/problem.md"), text)
        state = {
            "schema_version": "setup_state/v2",
            "turn_id": ws.turn_id,
            "problem_text": text,
            "phase": "RESOURCES",
            "policy": {
                "resource_variant": self.config.resource_variant,
                "max_proof_states": self.config.max_proof_states,
                "max_calls": self.config.max_calls,
                "max_seconds": self.config.max_seconds,
                **({"rci_exploration_seconds": self.config.rci_exploration_seconds}
                   if self.config.rci_exploration_seconds else {}),
                "max_rounds": self.config.max_rounds,
                "mode": self.config.mode,
                "requested_mode": self.config.mode,
                "control_context": _director_control_context(
                    research_context=research_context,
                    mode=self.config.mode,
                ),
            },
            "failure_refs": [],
            "source_turn_id": source_turn_id,
        }
        save_setup(ws.root, state)
        return state

    def run(self, ws: RunWorkspace, problem: Problem, state: dict[str, Any]) -> PipelineResult:
        """Finish shared initialization, then hand off to the saved engine."""
        from pace.artifacts.events import publish_progress

        publish_progress(ws.root, task_id="orientation", stage="orientation", status="started")
        reason = "resource_setup_failed"
        try:
            resources = ws.path(ws.work_ref("resources"))
            variant = state["policy"]["resource_variant"]
            if state["phase"] == "RESOURCES" and not resources.exists():
                materialize_run_resources(
                    ws.root, resource_variant=variant,
                    include_reasatlas=self.config.web_search_mode == "on",
                )
            validate_resource_snapshot(resources, resource_variant=variant)
            mode = state["policy"]["mode"]
            if state["phase"] == "RESOURCES":
                if mode is not None:
                    self._save_policy(ws, state["policy"])
                state["phase"] = "HANDOFF" if state.get("source_turn_id") else "ORIENTATION"
                save_setup(ws.root, state)
            if state["phase"] == "HANDOFF":
                self._prepare_turn_handoff(ws, state["source_turn_id"])
                state["phase"] = "ORIENTATION"
                save_setup(ws.root, state)

            def select_mode(mode, source, reason):
                state["policy"].update(mode=mode, mode_source=source, mode_reason=reason)
                state["policy"]["control_context"] = "\n".join(
                    f"mode={mode}" if line.startswith("mode=") else line
                    for line in state["policy"]["control_context"].splitlines()
                )
                # The orientation receipt is committed before this derived policy.
                save_setup(ws.root, state)
                self._save_policy(ws, state["policy"])
                publish_progress(
                    ws.root,
                    task_id="mode-selection",
                    stage="orientation",
                    status="completed",
                    execution_mode=mode,
                    mode_source=source,
                    mode_reason=reason,
                )

            reason = "problem_orientation_failed"
            if state["phase"] == "ORIENTATION":
                with profile_span(ws.root, "pipeline.problem_orientation", enabled=self.config.profile):
                    orientation = run_problem_orientation(
                        llm=self.models.core,
                        workdir=ws.root,
                        problem=problem,
                        requested_mode=state["policy"].get("requested_mode"),
                        on_mode_selected=select_mode,
                    )
                ws.write_json(ws.work_ref("orientation/problem_orientation_result.json"), orientation)
                if (
                    not isinstance(orientation, dict)
                    or orientation.get("stage_status") != "READY"
                ):
                    return self._finalize_director_led_setup_failure(
                        ws,
                        reason_code=reason,
                        detail=orientation
                        if isinstance(orientation, dict)
                        else {"invalid_result": str(orientation)},
                    )
                state.update(phase="CONTEXT", orientation=orientation)
                save_setup(ws.root, state)
            reason = "director_led_setup_failed"
            prepare_agent_environments(ws.root, mode=state["policy"]["mode"])
            if state["phase"] == "CONTEXT":
                initialize_engine(ws, state["orientation"], state["policy"])
                state["phase"] = "READY"
                save_setup(ws.root, state)
        except Exception as exc:
            return self._finalize_director_led_setup_failure(
                ws,
                reason_code=reason,
                detail={"error_type": type(exc).__name__, "message": str(exc)},
            )
        # Old setup failure reports are history, not the terminal state of a
        # successfully resumed search. Archive before publishing new progress.
        terminal = ws.path(ws.work_ref("final_report.json"))
        if terminal.is_file():
            value = json.loads(terminal.read_text(encoding="utf-8"))
            if value.get("terminal_kind") != "SETUP_FAILURE":
                raise ValueError("initialization found an unrelated terminal report")
            archive = ws.path(ws.work_ref("state/setup_attempts"))
            archive.mkdir(exist_ok=True)
            terminal.replace(
                archive
                / f"resolved-{len(list(archive.glob('resolved-*'))) + 1:04d}.json"
            )
        publish_progress(
            ws.root,
            task_id="orientation",
            stage="orientation",
            status="completed",
            notice="orientation_ready",
        )
        if state["policy"]["mode"] == "proof":
            from pace.agents.director.proof import run_proof

            proof_state = ws.path(ws.work_ref("state/proof_state.json"))
            return run_proof(self, ws, json.loads(proof_state.read_text()))
        from pace.agents.director.recovery import load_director_checkpoint

        initial = load_director_checkpoint(ws)
        if (
            initial.phase != "DIRECTOR"
            or initial.round_index != 0
            or initial.proof_states_used != 0
        ):
            raise ValueError("initialization handoff must use the pristine Director checkpoint")
        return run_research_turn(
            ws,
            problem,
            initial,
            self._build_director_led_engine,
            profile=self.config.profile,
            publish_terminal=self.publish_terminal,
        )

    def resume(
        self,
        ws: RunWorkspace,
        checkpoint: dict[str, Any] | DirectorLedState,
        action: str,
        *,
        finalize: bool = False,
    ) -> PipelineResult:
        if finalize and action != "RESEARCH":
            raise RecoveryError(
                "finalization_requires_research_boundary",
                "--finalize requires an initialized research turn at a Director boundary",
            )
        problem_path = ws.path(ws.work_ref("input/problem.md"))
        if action == "SETUP":
            problem = Problem(ws.problem_id, checkpoint["problem_text"], str(problem_path))
            return self.run(ws, problem, checkpoint)

        resources = ws.path(ws.work_ref("resources"))
        if not all((resources / folder).is_dir() for folder in ("prompts", "skills")):
            raise RecoveryError("missing_resource_snapshot", "run has no complete resource snapshot")
        try:
            policy = json.loads(ws.path(ws.work_ref("state/research_execution_policy.json")).read_text())
            variant = policy["resource_variant"]
            if variant not in {"standard", "weak"}:
                raise ValueError("resource selection is invalid")
            if action == "PROOF" or (resources / "manifest.json").is_file():
                validate_resource_snapshot(resources, resource_variant=variant)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise RecoveryError(
                "invalid_resource_snapshot", "run resource selection is missing or invalid"
            ) from exc
        if policy.get("mode") != action.lower():
            raise RecoveryError("invalid_turn_checkpoint", "saved engine differs from the execution policy")
        if action == "PROOF" and checkpoint.get("resource_variant") != variant:
            raise RecoveryError("invalid_proof_checkpoint", "proof and execution policy disagree")

        # Role homes live outside the run. Rebuild from this turn's frozen prompts.
        prepare_agent_environments(ws.root, mode=policy["mode"])
        if action == "PROOF":
            from pace.agents.director.proof import run_proof

            return run_proof(self, ws, checkpoint)

        try:
            text = problem_path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            return finalize_engine_failure(
                ws,
                Problem(ws.problem_id, "", str(problem_path)),
                profile=self.config.profile,
                error=exc,
                publish_terminal=self.publish_terminal,
            )
        return run_research_turn(
            ws,
            Problem(ws.problem_id, text, str(problem_path)),
            checkpoint,
            self._build_director_led_engine,
            policy=policy,
            profile=self.config.profile,
            finalize=finalize,
            publish_terminal=self.publish_terminal,
        )

    def _build_director_led_engine(
        self,
        ws: RunWorkspace,
        *,
        target_contract_id: str,
        max_proof_states: int,
        policy: dict[str, Any],
    ) -> DirectorLedEngine:
        llm = self.models.core
        survey_llm = self.models.survey
        if policy.get("max_parallel_agents") != self.config.max_parallel_agents:
            policy["max_parallel_agents"] = self.config.max_parallel_agents
            ws.write_json(ws.work_ref("state/research_execution_policy.json"), policy)

        def director(*, round_index, refill_stage="", refill_capacity=self.config.max_parallel_agents, **task):
            result = run_global_director(
                llm=self.models.director,
                max_parallel_agents=refill_capacity,
                refill=bool(refill_stage),
                workdir=ws.root,
                target_contract_id=target_contract_id,
                survey_retrieval_enabled=bool(getattr(survey_llm, "web_search", False)),
                **task,
                host_metadata={
                    "round_index": round_index, "agent_id": "director",
                    "task_id": f"refill-{round_index:04d}" if refill_stage else f"round-{round_index:04d}-director",
                    **({"stage_ref": refill_stage} if refill_stage else {}),
                },
                call_name=f"refill_director_{round_index:04d}" if refill_stage else f"global_research_director_{round_index:04d}",
            )
            if isinstance(result, StructuredSemanticResult):
                return result.payload
            diagnostics = list(getattr(result, "diagnostics", ()) or ())
            raise DirectorLedEngineError(
                "Global Research Director semantic call failed "
                + f"(局部回执纠正已用 {result.host.get('host_metadata', {}).get('receipt_corrections', 0)}/1): "
                + json.dumps(diagnostics, ensure_ascii=False)
            )

        specialists = build_default_specialist_handlers(llm=llm, survey_llm=survey_llm, workdir=ws.root)

        from pace.agents.reporter import run_research_reporter

        return DirectorLedEngine(
            max_parallel_agents=self.config.max_parallel_agents,
            workdir=ws.root,
            director=director,
            composer=compose_prompt,
            specialists=specialists,
            verifier=build_default_verifier(
                llm=llm,
                workdir=ws.root,
                target_contract_id=target_contract_id,
            ),
            target_contract_id=target_contract_id,
            max_proof_states=max_proof_states,
            max_rounds=policy.get("max_rounds"),
            review_findings=partial(check_stage_findings, llm=llm, max_parallel_agents=self.config.max_parallel_agents),
            commit_memory=self.commit_memory,
            commit_results=self.commit_results,
            reporter=lambda result_ref: run_research_reporter(
                llm=llm, workdir=ws.root, result_ref=result_ref
            ),
        )

    def _finalize_director_led_setup_failure(
        self,
        ws: RunWorkspace,
        *,
        reason_code: str,
        detail: dict[str, Any],
    ) -> PipelineResult:
        """Publish diagnostics without scheduling writers before a target exists."""
        state = load_setup(ws.root)
        if state is None:
            raise ValueError("initialization failure has no owned checkpoint")
        attempt = len(state["failure_refs"]) + 1
        ref = ws.work_ref(f"state/setup_attempts/failure-{attempt:04d}.json")
        ws.write_json(ref, {"reason_code": reason_code, "phase": state["phase"], "detail": detail})
        state["failure_refs"].append(ref)
        state["last_failure_ref"] = ref
        save_setup(ws.root, state)
        note = ws.work_ref("orientation/setup_failure.md")
        ws.write_text_atomic(
            note,
            "# Initialization interrupted\n\n"
            f"Reason: `{reason_code}`. Saved phase: `{state['phase']}`.\n\n"
            "Correct the input environment or service, then use `pace resume --run-dir PATH`. "
            "Changing the literal problem requires a new turn or problem ID.\n\n"
            f"Diagnostics: [{Path(ref).name}](../../state/setup_attempts/{Path(ref).name}).\n",
        )
        report_ref = ws.work_ref("final_report.json")
        report = {
            "schema_version": FINAL_REPORT_SCHEMA_VERSION,
            "problem_id": ws.problem_id,
            "run_status": "completed_with_operational_error",
            "result": "FAILED",
            "target_complete": False,
            "reason_code": reason_code,
            "termination_owner": "INTERFACE",
            "operational_failure_owner": "INITIALIZATION",
            "operational_reason_code": reason_code,
            "operational_diagnostics": {
                "stage": "orientation",
                "message": str(detail.get("message") or reason_code),
                "diagnostic_ref": ref,
            },
            "mathematical_status": "NOT_STARTED",
            "terminal_kind": "SETUP_FAILURE",
            "target_contract_id": "",
            "target_contract_unavailable": True,
            "proof_binding": {},
            "artifact_refs": {
                "report": note,
                "setup_checkpoint": setup_ref(ws.root),
                "operational_diagnostic": ref,
            },
        }
        ws.write_json(report_ref, report)
        from pace.artifacts.events import publish_progress

        publish_progress(
            ws.root,
            task_id=f"setup-failed-{attempt}",
            stage="orientation",
            status="failed",
        )
        return PipelineResult(
            problem_id=ws.problem_id,
            run_dir=ws.root,
            run_status=report["run_status"],
            result="FAILED",
            proof_file=None,
            report_file=ws.path(note),
            final_report_file=ws.path(report_ref),
        )


def prepare_agent_environments(workdir: Path, *, mode: str) -> None:
    from pace.agents import auditor, finding_verifier, framer, kernel, reporter, web_reporter
    from pace.agents.prompt_composer import specialist_instructions
    from pace.contracts.research.director_protocol import SPECIALIST_ROLES
    from pace.runtime.prompts import standard_workflow
    from pace.agents.director import agent as director
    from pace.runtime.agent_environment import prepare_role_environment

    resources = prompt_root(workdir)
    for agent, role in SPECIALIST_ROLES.items():
        if mode == "proof" and agent not in {"survey", "prover"}:
            continue
        if agent == "planner" and research_graph_mode(workdir, snapshot_only=True) == "methods":
            continue
        if agent == "framer":
            instructions = framer.build_instructions(workdir=workdir, resources=resources)
        else:
            guides = not (agent == "research" and standard_workflow(workdir)
                          or agent == "survey" and mode == "proof")
            role_ref = f"{agent}/role.md"
            if agent == "prover":
                role_ref = "prover/direct.md" if mode == "proof" else "prover/research.md"
            instructions = specialist_instructions(
                workdir=workdir, role=role, resources=resources, role_ref=role_ref,
                shared=mode == "research", guides=guides,
            )
        prepare_role_environment(workdir, role, instructions=instructions)
    for role, module in (
        ("PROOF_CONTRACT_AUDITOR", auditor),
        ("MATH_VERIFIER_KERNEL", kernel),
        ("FINDING_VERIFIER", finding_verifier),
        ("WEB_REPORTER", web_reporter),
        ("GLOBAL_RESEARCH_DIRECTOR", director),
    ):
        if mode == "proof" and module in (director, finding_verifier):
            continue
        prepare_role_environment(
            workdir,
            role,
            instructions=module.build_instructions(workdir=workdir, resources=resources),
        )
    prepare_role_environment(
        workdir,
        "RESEARCH_REPORTER",
        instructions=reporter.build_instructions(workdir=workdir, resources=resources, mode=mode),
    )
