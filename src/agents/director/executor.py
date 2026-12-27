"""Execute a committed bounded assignment without making scheduling decisions.

Sequential and parallel tasks share this path. A batch worker is an executor
with its own checkpoint, never another Director or research state machine.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import replace
from pathlib import Path
from typing import Any

from pace.runtime.prompts import standard_research
from pace.agents.director.context import context_inputs, freeze_context, validate_context
from pace.agents.director.rounds import (
    _coerce_persisted_decision,
    _invoke,
    _read_json,
    _specialist_handoff,
    _unique_strings,
    _validate_assignment,
    _validate_composer_prompt,
    _validate_verification_checkpoint,
    _check_round_record,
)
from pace.agents.director.state import (
    DIRECTOR_LED_ROUND_SCHEMA_VERSION,
    DIRECTOR_LED_ASSIGNMENT_SCHEMA_VERSION,
    DirectorLedEngineError,
    DirectorLedState,
)
from pace.agents.prompt_composer import PromptAssembly, build_specialist_assembly, load_prompt_assembly
from pace.artifacts.events import publish_progress
from pace.artifacts.workspace import (
    _write_json_atomic as _write_json,
    _write_text_atomic as _write_text,
    public_artifact_path,
    path_has_symlink_component,
    stage_ref,
    work_ref,
)
from pace.contracts.proof.binding import resolve_verification
from pace.contracts.research.director_protocol import (
    DirectorAction,
    DirectorDecision,
    validate_director_reference_bindings,
)
from pace.contracts.research.memory import binding, check_binding, digest
from pace.contracts.research.memory import enabled as research_memory_enabled


class AssignmentExecutor:
    def __init__(
        self,
        *,
        workdir: Path,
        composer: Callable[..., Any],
        specialists: Mapping[str, Callable[..., Any]],
        target_contract_id: str,
        verifier: Callable[..., Any] | None = None,
        reporter: Callable[[str], Any] | None = None,
        max_rounds: int | None = None,
        checkpoint_ref: str | None = None,
        snapshot_round: int = 0,
        parent_task_id: str = "",
        commit_memory: Callable[..., Any] | None = None,
    ) -> None:
        self.workdir = Path(workdir)
        self.workdir.mkdir(parents=True, exist_ok=True)
        self.composer = composer
        self.specialists = dict(specialists)
        self.target_contract_id = target_contract_id
        self.verifier = verifier
        self.reporter = reporter
        self.state_ref = checkpoint_ref or work_ref(workdir, "state/director_state.json")
        self.round_root = work_ref(workdir)
        self.snapshot_round = snapshot_round
        self.parent_task_id = parent_task_id
        self.max_rounds = max_rounds
        self.commit_memory_callback = commit_memory

    @property
    def state_path(self) -> Path:
        path = self.workdir / self.state_ref
        if path_has_symlink_component(self.workdir, path):
            raise DirectorLedEngineError("Director-led state path must not contain a symlink")
        return path

    def _round_context(self, state, index, control_context):
        return {
            "schema_version": DIRECTOR_LED_ROUND_SCHEMA_VERSION,
            "round_index": index,
            "target_contract_id": self.target_contract_id or state.target_contract_id,
            "completed_result_refs": list(state.completed_result_refs),
            "previous_verification_ref": state.last_verification_ref,
            "control_context": str(control_context or ""),
        }

    def _commit_assignment(
        self, state: DirectorLedState, decision: DirectorDecision, index: int, directive_ref: str,
        *, recovering: bool, proof_states_used: int, reservation: dict | None = None,
    ) -> DirectorLedState:
        """Persist one dispatch. The caller accounts for the reservation, once per batch."""
        assignment = self._round_ref(index, "assignment/task.json")
        output = self._default_output_ref(decision.agent_id, index)
        inputs = self._assignment_inputs(decision, index) if reservation is None else reservation
        path = self.workdir / assignment
        if recovering and path.is_file():
            saved = _read_json(path)
            _validate_assignment(
                saved, decision=decision, assignment_ref=assignment, directive_ref=directive_ref,
                round_index=index, expected_output_ref=output, expected_input_refs=tuple(inputs["input_refs"]),
            )
            # The optional source owner first exists after task.json is committed.
            before, now = saved.get("context_binding", {}), inputs.get("context_binding", {})
            if any(before.get(key) != now.get(key) for key in ("ref", "sha256")):
                raise DirectorLedEngineError("saved assignment differs from the frozen context")
        else:
            _write_json(path, {
                "schema_version": DIRECTOR_LED_ASSIGNMENT_SCHEMA_VERSION,
                "agent_id": decision.agent_id, "prompt_brief": decision.prompt_brief,
                "output_ref": output, "director_decision_ref": directive_ref, **inputs,
            })
        pending = replace(
            state, round_index=index, proof_states_used=proof_states_used, phase="PENDING_SPECIALIST",
            pending_dispatch_ref=directive_ref, pending_assignment_ref=assignment,
            pending_prompt_ref="", pending_verifier_request_ref="",
            last_directive_ref=directive_ref, last_assignment_ref="", last_composer_manifest_ref="",
            last_specialist_result_ref="", last_verification_ref="",
            last_batch_result_ref="", last_batch_result_sha256="",
            diagnostics_ref="", candidate_ref="", stop_reason="", terminal_result="",
        )
        self._persist_state(pending)
        return pending

    def _load_assignment(
        self, state: DirectorLedState, decision: DirectorDecision,
        directive_ref: str, assignment_ref: str, control_context: str,
    ) -> tuple[DirectorDecision, dict[str, Any], dict]:
        """Rebuild the same frozen execution context for dispatch and verification recovery."""
        index = state.round_index
        assignment_ref = self._require_run_local_file_ref(
            assignment_ref, field="assignment_ref", round_index=index
        )
        assignment = _read_json(self.workdir / assignment_ref)
        output_ref = self._default_output_ref(decision.agent_id, index)
        frozen = {}
        if research_memory_enabled(self.workdir):
            ref = self._round_ref(index, "assignment/context.json")
            saved = assignment["context_binding"]
            if saved["ref"] != ref:
                raise DirectorLedEngineError("assignment context belongs to another round")
            check_binding(self.workdir, saved)
            frozen, _ = validate_context(self.workdir, ref)
            if frozen["decision_hash"] != digest(decision.to_json()):
                raise DirectorLedEngineError("frozen decision differs from assignment")
            inputs = context_inputs(frozen, ref)
        else:
            inputs = tuple(self._assignment_inputs(decision, index)["input_refs"])
        _validate_assignment(
            assignment, decision=decision, assignment_ref=assignment_ref,
            directive_ref=directive_ref, round_index=index,
            expected_output_ref=output_ref, expected_input_refs=inputs,
        )
        progress = self._round_ref(self.snapshot_round or index, "progress_snapshot.json")
        context = self._round_context(state, index, control_context)
        context.update(directive_ref=directive_ref, assignment_ref=assignment_ref, output_ref=output_ref,
                       verified_progress_ref=progress if progress in inputs else "")
        return replace(decision, input_refs=inputs), context, frozen

    def _read_committed_prompt(
        self, index: int, manifest_ref: str, decision: DirectorDecision,
        output_ref: str, directive_ref: str,
    ) -> str:
        prompt_ref = self._round_ref(index, "final_prompt.md")
        if manifest_ref != self._round_ref(index, "prompt_assembly.json"):
            raise DirectorLedEngineError("Composer manifest differs from the current dispatch")
        for field, ref in (("composer_manifest_ref", manifest_ref), ("prompt_ref", prompt_ref)):
            self._require_run_local_file_ref(ref, field=field, round_index=index)
        _check_round_record(
            _read_json(self.workdir / manifest_ref), "Composer manifest", index,
            {"agent_id": decision.agent_id, "final_prompt_ref": prompt_ref,
             "director_decision_ref": directive_ref, "output_artifact_ref": output_ref},
            optional=("assembly_source", "composer_call_id"),
        )
        return _validate_composer_prompt(
            (self.workdir / prompt_ref).read_text(encoding="utf-8"), source="committed Composer"
        )

    def _turn_inputs(self):
        from pace.artifacts.attachments import attachment_refs

        refs = [f"{self.round_root}/input/{name}" for name in ("request.md", "problem.md", "target_contract.json")]
        refs.extend(attachment_refs(self.workdir))
        handoff = f"{self.round_root}/input/handoff.md"
        if (self.workdir / handoff).is_file():
            refs.append(handoff)
        refs.append(f"{self.round_root}/state/proof_loop_budget.json")
        return refs

    def _assignment_inputs(self, decision, index, *, snapshot_round=None, decision_ref="") -> dict:
        """Freeze the same assignment fields for a single dispatch, batch or refill."""
        snapshot = snapshot_round or self.snapshot_round or index
        progress = self._round_ref(snapshot, "progress_snapshot.json")
        refs = self._turn_inputs()
        if (self.workdir / progress).is_file():
            refs.append(progress)
        refs.extend(ref for ref in decision.input_refs if ref != "memory/verified_progress.json")
        inputs = _unique_strings(refs)
        row = {"round_index": index}
        if research_memory_enabled(self.workdir):
            context = freeze_context(
                self.workdir, self._round_ref(index, "assignment/task.json"), decision, inputs,
                director_context_ref=decision_ref or self._round_ref(snapshot, "director_context.json"),
            )
            ref = self._round_ref(index, "assignment/context.json")
            row["context_binding"] = binding(self.workdir, ref)
            inputs = context_inputs(context, ref)
        return {**row, "input_refs": list(inputs)}

    def _run_assignment(
        self, state: DirectorLedState, *, control_context: str, recovering: bool = False,
    ) -> DirectorLedState:
        """Start or resume one committed assignment, including a verifier-only restart."""
        round_index = state.round_index
        verifying = state.phase == "VERIFY"
        try:
            directive_ref = self._require_run_local_file_ref(
                state.last_directive_ref, field="last_directive_ref", round_index=round_index
            )
            if verifying:
                if state.pending_dispatch_ref or state.pending_prompt_ref or state.pending_assignment_ref:
                    raise DirectorLedEngineError("VERIFY state contains pending dispatch references")
            elif directive_ref != self._require_run_local_file_ref(
                state.pending_dispatch_ref, field="pending_dispatch_ref", round_index=round_index
            ):
                raise DirectorLedEngineError("pending_dispatch_ref differs from last_directive_ref")
            directive = _read_json(self.workdir / directive_ref)
            decision = _coerce_persisted_decision(directive, expected_round_index=round_index)
            if decision.action is not DirectorAction.DISPATCH:
                raise DirectorLedEngineError("pending directive is not DISPATCH")
            if not verifying:
                validate_director_reference_bindings(decision, self.workdir)
            decision, context, frozen = self._load_assignment(
                state, decision, directive_ref,
                state.last_assignment_ref if verifying else state.pending_assignment_ref, control_context,
            )
            output_ref = context["output_ref"]
            if verifying:
                if decision.agent_id != "prover":
                    raise DirectorLedEngineError("VERIFY state is not bound to a Prover dispatch")
                result_ref = self._require_run_local_file_ref(
                    state.last_specialist_result_ref, field="last_specialist_result_ref", round_index=round_index
                )
                record, deliverable = _specialist_handoff(_read_json(self.workdir / result_ref), "prover")
                candidate = self._require_run_local_file_ref(
                    state.candidate_ref, field="candidate_ref", round_index=round_index
                )
                handed_off = self._require_run_local_file_ref(deliverable, field="deliverable_ref")
                if handed_off != candidate or output_ref != candidate:
                    raise DirectorLedEngineError("Prover handoff does not match the assigned candidate")
                if state.last_composer_manifest_ref:
                    self._read_committed_prompt(
                        round_index, state.last_composer_manifest_ref, decision, candidate, directive_ref
                    )
                return self._run_verifier(state, decision, context, record, recovering=True)

            handler = self.specialists.get(decision.agent_id)
            if handler is None:
                raise DirectorLedEngineError(f"no handler is registered for specialist {decision.agent_id}")
            progress = dict(task_id=f"round-{round_index:04d}", parent_task_id=self.parent_task_id,
                            stage=decision.agent_id, round_index=round_index)
            publish_progress(self.workdir, **progress, status="started")
            rci_owned_prompt_graph = decision.agent_id == "rci"
            manifest_ref = ""
            prompt_ref = ""
            final_prompt = ""
            input_refs = tuple(decision.input_refs)
            composer_checkpoint_committed = False
            if rci_owned_prompt_graph:
                if state.last_composer_manifest_ref or state.pending_prompt_ref:
                    raise DirectorLedEngineError(
                        "RCI dispatch must not carry a top-level Composer checkpoint"
                    )
            else:
                manifest_ref = self._round_ref(round_index, "prompt_assembly.json")
                prompt_ref = self._round_ref(round_index, "final_prompt.md")
                if state.last_composer_manifest_ref or state.pending_prompt_ref:
                    if (state.last_composer_manifest_ref, state.pending_prompt_ref) != (manifest_ref, prompt_ref):
                        raise DirectorLedEngineError("Composer checkpoint differs from the current dispatch")
                    composer_checkpoint_committed = True
                request_path = (self.workdir / manifest_ref).with_name("composer_request.json")
                if composer_checkpoint_committed or request_path.is_file():
                    assembly = load_prompt_assembly(request_path)
                    if (
                        assembly.target_contract_id != context["target_contract_id"]
                        or assembly.output_artifact_ref != output_ref
                    ):
                        raise DirectorLedEngineError("saved Composer inputs are bound to another task")
                else:
                    if decision.agent_id == "planner":
                        from pace.agents.planner import build_prompt
                    else:
                        build_prompt = build_specialist_assembly
                    assembly = build_prompt(
                        workdir=self.workdir, decision=decision, frozen=frozen,
                        target_contract_id=context["target_contract_id"],
                        output_ref=output_ref,
                        manifest_ref=manifest_ref,
                    )
                input_refs = assembly.candidate_refs
                final_prompt = self._load_or_compose(
                    manifest_ref=manifest_ref,
                    prompt_ref=prompt_ref,
                    decision=decision,
                    round_index=round_index,
                    assembly=assembly,
                    checkpoint_committed=composer_checkpoint_committed,
                )
                # Commit prompt bytes before invoking an ordinary specialist.
                # RCI instead owns an append-only internal phase graph and
                # recovers from its committed assignment and outcome.
                state = replace(
                    state,
                    pending_prompt_ref=prompt_ref,
                    last_composer_manifest_ref=manifest_ref,
                )
                self._persist_state(state)
            result_ref = self._round_ref(round_index, "agent_result.json")
            specialist_value = None
            if recovering and (rci_owned_prompt_graph or composer_checkpoint_committed):
                specialist_value = self._recover_specialist_result(
                    result_ref, output_ref, round_index, rci=rci_owned_prompt_graph,
                )
            if specialist_value is None:
                specialist_value = _invoke(
                    handler, workdir=self.workdir, prompt=final_prompt, decision=decision,
                    context=context, agent_id=decision.agent_id, input_refs=input_refs,
                    round_index=round_index, prompt_ref=prompt_ref, output_ref=output_ref,
                    on_accept=lambda result: _write_json(self.workdir / result_ref, result),
                )
            result_record, stable_ref = _specialist_handoff(specialist_value, decision.agent_id)
            if result_record["status"] == "INTERFACE_FAILED":
                message = result_record.get("message") or result_record.get("reason_code")
                raise DirectorLedEngineError(str(message or "specialist interface failed"))
            succeeded = result_record["status"] == "SUCCEEDED"
            # Only an explicit deliverable may authorize verification.
            explicit_ref = ""
            if succeeded:
                explicit_ref = self._require_run_local_file_ref(stable_ref, field="deliverable_ref")
                if explicit_ref != output_ref:
                    raise DirectorLedEngineError("specialist deliverable_ref differs from Host assignment output_ref")
            # Commit only a valid Host-bound handoff. Survey acquisition can
            # then resume from it without repeating the model call.
            _write_json(self.workdir / result_ref, result_record)

            verify = decision.agent_id == "prover" and succeeded
            wait_for_verdict = verify and standard_research(self.workdir)
            if (succeeded and not wait_for_verdict and decision.agent_id in {"research", "prover", "rci"}
                    and research_memory_enabled(self.workdir)):
                if self.reporter is None:
                    raise DirectorLedEngineError("Reporter is required by the saved execution policy")
                self.reporter(result_ref)
            stable_refs = []
            if succeeded:
                if decision.agent_id == "survey":
                    from pace.agents.director.survey import complete_survey_sources

                    complete_survey_sources(self.workdir, explicit_ref, result_ref, result_record)
                stable_refs.extend((result_ref, explicit_ref))
                stable_refs.extend(
                    self._require_run_local_file_ref(ref, field="published_ref")
                    for ref in result_record.get("published_refs", ())
                )
            state = replace(
                state, phase="VERIFY" if verify else "DIRECTOR",
                pending_dispatch_ref="", pending_prompt_ref="", pending_assignment_ref="",
                pending_verifier_request_ref="", diagnostics_ref="",
                last_assignment_ref=context["assignment_ref"], last_composer_manifest_ref=manifest_ref,
                last_specialist_result_ref=result_ref,
                candidate_ref=explicit_ref if verify else state.candidate_ref,
                completed_result_refs=tuple(dict.fromkeys((*state.completed_result_refs, *stable_refs))),
            )
            self._persist_state(state)
            if verify and not wait_for_verdict and self.commit_memory_callback is not None:
                self.commit_memory_callback(workdir=self.workdir, result_refs=(result_ref,))
            publish_progress(self.workdir, **progress, status="completed" if succeeded else "failed")
            if verify:
                return self._run_verifier(state, decision, context, result_record)
            return state
        except Exception as exc:
            return self._fail_round(state, round_index, "VERIFY" if verifying else "SPECIALIST", exc)

    def _recover_specialist_result(
        self, result_ref: str, output_ref: str, round_index: int, *, rci: bool,
    ) -> dict[str, Any] | None:
        """Recover an explicit handoff. RCI owns recovery of its unfinished phases."""
        result_path = self.workdir / result_ref
        if result_path.is_symlink():
            raise DirectorLedEngineError(
                "pending specialist agent_result.json (result_ref) must not be a symlink"
            )
        if result_path.exists():
            normalized_result_ref = self._require_run_local_file_ref(
                result_ref,
                field="pending specialist result_ref",
                round_index=round_index,
            )
            result = _read_json(self.workdir / normalized_result_ref)
            return result if not rci or result.get("status") == "SUCCEEDED" else None
        if rci:
            return None

        output_path = self.workdir / output_ref
        directory = output_path.parent
        if (directory / "author_delivery.json").is_file():
            return None
        sources = directory / "sources"
        # Host-downloaded immutable versions are reusable context, not an
        # uncommitted mathematical draft. Keep their paths stable on resume.
        source_drafts = (
            [p for p in sources.iterdir() if p.name != "web_cache"]
            if (sources / "web_cache").is_dir()
            and not (sources / "web_cache").is_symlink()
            else [sources]
        )
        sidecars = (
            "findings", "memory_note.md", "source_manifest.json",
            "research_delta.json", "route_relations.json", "revision.json",
        )
        drafts = (output_path, *source_drafts, *(directory / name for name in sidecars))
        uncommitted = [path for path in drafts if path.exists() or path.is_symlink()]
        if uncommitted:
            # Cancellation can leave files before the Host handoff commits.
            # Retain that attempt without publishing its drafts on the retry.
            archive = directory / "interrupted_attempts"
            archive.mkdir(exist_ok=True)
            attempt = archive / f"attempt-{len(list(archive.iterdir())) + 1:04d}"
            attempt.mkdir()
            moved_refs = {}
            for path in uncommitted:
                destination = attempt / path.relative_to(directory)
                destination.parent.mkdir(parents=True, exist_ok=True)
                files = path.rglob("*") if path.is_dir() else (path,)
                for file in files:
                    if file.is_file():
                        archived = attempt / file.relative_to(directory)
                        original = file.relative_to(self.workdir).as_posix()
                        moved_refs[original] = archived.relative_to(self.workdir).as_posix()
                path.replace(destination)
            # A call can finish immediately before agent_result is committed.
            # Its original delivery must keep referring to that attempt.
            for record_path in directory.glob("calls/*/record.json"):
                record = _read_json(record_path)
                archived_ref = moved_refs.get(record.get("deliverable_ref"))
                if archived_ref:
                    record["deliverable_ref"] = archived_ref
                    _write_json(record_path, record)
        return None

    def _load_or_compose(
        self,
        *,
        manifest_ref: str,
        prompt_ref: str,
        decision: DirectorDecision,
        round_index: int,
        assembly: PromptAssembly,
        checkpoint_committed: bool = False,
    ) -> str:
        """Reuse a complete, round-bound prompt or render its saved task once."""
        from pace.agents.prompt_composer import append_skill_catalog, compact_planner
        from pace.runtime.prompts import standard_workflow

        manifest_path = self.workdir / manifest_ref
        prompt_path = self.workdir / prompt_ref
        if checkpoint_committed or (manifest_path.is_file() and prompt_path.is_file()):
            return self._read_committed_prompt(
                round_index, manifest_ref, decision, assembly.output_artifact_ref,
                self._round_ref(round_index, "director_decision.json"),
            )

        final_prompt = self.composer(workdir=self.workdir, assembly=assembly)
        draft_map = (self.workdir / assembly.output_artifact_ref).with_name("recovery_drafts.json")
        if draft_map.is_file():
            final_prompt += "\nUnverified partial drafts from interrupted attempts: " + draft_map.read_text()
        final_prompt = append_skill_catalog(
            final_prompt,
            workdir=self.workdir,
            on_demand=(decision.agent_id == "research" and standard_workflow(self.workdir))
            or compact_planner(self.workdir, decision.agent_id),
        )
        _validate_composer_prompt(final_prompt, source="task prompt")
        _write_text(prompt_path, final_prompt)
        _write_json(
            manifest_path,
            {
                "schema_version": DIRECTOR_LED_ROUND_SCHEMA_VERSION,
                "round_index": round_index,
                "agent_id": decision.agent_id,
                "final_prompt_ref": prompt_ref,
                "director_decision_ref": self._round_ref(round_index, "director_decision.json"),
                "output_artifact_ref": assembly.output_artifact_ref,
                "assembly_source": "template",
            },
        )
        return final_prompt

    def _run_verifier(self, state, decision, context, result_record, *, recovering=False) -> DirectorLedState:
        try:
            if self.verifier is None:
                raise DirectorLedEngineError("Prover candidate cannot be verified: verifier is not configured")
            result_ref = state.last_specialist_result_ref
            verification_ref = self._round_ref(state.round_index, "verification/verification.json")
            request_ref = self._round_ref(state.round_index, "verification/request.json")
            request_path = self.workdir / request_ref
            verification_path = self.workdir / verification_ref
            committed_verification_ref = str(state.last_verification_ref or "").strip()
            pending_request_ref = str(state.pending_verifier_request_ref or "").strip()

            # Only a Host-committed request or verdict authorizes verification recovery.
            restore = bool(committed_verification_ref)
            if restore:
                if pending_request_ref or committed_verification_ref != verification_ref:
                    raise DirectorLedEngineError("conflicting or mismatched verification checkpoint")
                self._require_run_local_file_ref(
                    verification_ref, field="last_verification_ref", round_index=state.round_index
                )
            else:
                bindings = {
                    "specialist_result_ref": result_ref,
                    "candidate_ref": state.candidate_ref,
                    "directive_ref": context["directive_ref"],
                    "assignment_ref": context["assignment_ref"],
                }
                if verification_path.exists() or verification_path.is_symlink():
                    if not pending_request_ref or not recovering:
                        raise DirectorLedEngineError("uncommitted verification checkpoint exists")
                    self._require_run_local_file_ref(
                        verification_ref, field="verification_ref", round_index=state.round_index
                    )
                    restore = True
                if pending_request_ref:
                    if pending_request_ref != request_ref:
                        raise DirectorLedEngineError("verifier request belongs to another round")
                    self._require_run_local_file_ref(
                        request_ref, field="pending_verifier_request_ref", round_index=state.round_index
                    )
                    request = _read_json(request_path)
                else:
                    if request_path.exists() or request_path.is_symlink():
                        raise DirectorLedEngineError("uncommitted verifier request checkpoint exists")
                    request = {
                        "schema_version": DIRECTOR_LED_ROUND_SCHEMA_VERSION,
                        "round_index": state.round_index,
                        **bindings,
                    }
                _check_round_record(request, "verifier request", state.round_index, bindings)
                if not pending_request_ref:
                    _write_json(request_path, request)
                    state = replace(state, pending_verifier_request_ref=request_ref)
                    self._persist_state(state)
            if restore:
                value = _validate_verification_checkpoint(
                    _read_json(verification_path),
                    expected_round_index=state.round_index,
                    expected_specialist_result_ref=result_ref,
                )
            else:
                directive = _read_json(self.workdir / context["directive_ref"])
                value = self.verifier(
                    decision=decision, result=result_record, result_ref=result_ref,
                    round_index=state.round_index,
                    context={**context, "final_assembly": directive.get("final_assembly") is True},
                )
            resolved = resolve_verification(
                self.workdir,
                value,
                target_contract_id=state.target_contract_id,
                candidate_ref=state.candidate_ref,
            )
            if resolved["status"] == "VERIFIER_ERROR":
                raise DirectorLedEngineError("verifier_interface_failed")
            if not restore:
                checkpoint = {
                    "schema_version": DIRECTOR_LED_ROUND_SCHEMA_VERSION,
                    "round_index": state.round_index,
                    "specialist_result_ref": result_ref,
                    "verification": value,
                }
                _write_json(verification_path, checkpoint)
                _validate_verification_checkpoint(
                    _read_json(verification_path),
                    expected_round_index=state.round_index,
                    expected_specialist_result_ref=state.last_specialist_result_ref,
                )
            return self._apply_verification(state, resolved, verification_ref)
        except Exception as exc:
            return self._fail_round(state, state.round_index, "VERIFY", exc)

    def _apply_verification(
        self, state: DirectorLedState, resolved: Mapping[str, Any], verification_ref: str
    ) -> DirectorLedState:
        if standard_research(self.workdir) and research_memory_enabled(self.workdir):
            # The durable verifier envelope is restored before this step on resume.
            if self.reporter is None:
                raise DirectorLedEngineError("standard research needs a Reporter for verified candidates")
            self.reporter(state.last_specialist_result_ref)
        state = replace(
            state,
            phase="DIRECTOR",
            pending_verifier_request_ref="",
            last_verification_ref=verification_ref,
        )
        verification_status = resolved["status"]
        if verification_status == "PASS":
            state = replace(
                state,
                phase="FINALIZE",
                terminal_result="PASS",
                stop_reason=(
                    "Kernel confirmed the previous coverage and accepted the revised candidate."
                    if resolved.get("auditor", {}).get("scope_basis")
                    else "Auditor and Kernel accepted the same candidate."
                ),
            )
            if not self.parent_task_id:
                state = self.after_candidate_pass(
                    state, candidates=(state.candidate_ref,), reserved_through=state.round_index
                )
        elif verification_status != "FAILED":
            raise DirectorLedEngineError("verifier returned no recognized terminal status")
        self._persist_state(state)
        publish_progress(
            self.workdir,
            task_id=f"round-{state.round_index:04d}-verification",
            stage="verification",
            round_index=state.round_index,
            status="completed" if verification_status == "PASS" else "needs_work",
            notice="candidate_checked" if verification_status == "PASS" else "candidate_repair",
        )
        return state

    def after_candidate_pass(
        self, state: DirectorLedState, *, candidates: tuple[str, ...], reserved_through: int,
        unseen_material: bool = False,
    ) -> DirectorLedState:
        """Keep the verdict at its own round; resume scheduling at the last reserved slot."""
        from pace.runtime.prompts import standard_workflow

        if not standard_workflow(self.workdir):
            return state
        state = replace(state, accepted_candidate_refs=(*state.accepted_candidate_refs, *candidates))
        if (state.proof_states_used >= state.max_proof_states and not unseen_material) or (
            self.max_rounds is not None and reserved_through >= self.max_rounds
        ):
            return state
        return replace(state, phase="DIRECTOR", terminal_result="", stop_reason="",
                       round_index=reserved_through)

    def _fail_round(
        self,
        state: DirectorLedState,
        round_index: int,
        phase: str,
        exc: Exception,
    ) -> DirectorLedState:
        safe_round = max(1, int(round_index or 1))
        diagnostic_ref = self._round_ref(safe_round, "batch_diagnostics.json" if phase == "PENDING_BATCH" else "diagnostics.json")
        diagnostic: dict[str, Any] = {
            "schema_version": DIRECTOR_LED_ROUND_SCHEMA_VERSION,
            "round_index": safe_round,
            "failure_owner": "HOST",
            "phase": str(phase or ""),
            "error_type": type(exc).__name__,
            "message": str(exc),
        }
        if state.phase in {"DIRECTOR", "PENDING_SPECIALIST", "PENDING_BATCH", "VERIFY"}:
            # The active boundary owns its exact next action, including any
            # already reserved budget and committed handoffs. Terminal search
            # decisions are not retryable operational checkpoints.
            diagnostic["resume_checkpoint"] = state.to_json()
        _write_json(self.workdir / diagnostic_ref, diagnostic)
        next_state = replace(
            state,
            round_index=max(state.round_index, safe_round),
            phase="FAILED",
            pending_dispatch_ref="",
            pending_prompt_ref="",
            pending_assignment_ref="",
            pending_verifier_request_ref="",
            diagnostics_ref=diagnostic_ref,
            terminal_result="FAILED",
        )
        self._persist_state(next_state)
        stage = {"DIRECTOR": "director", "VERIFY": "verification"}.get(phase, "research")
        suffix = "" if stage == "research" else f"-{stage}"
        publish_progress(
            self.workdir, task_id=f"round-{safe_round:04d}{suffix}", stage=stage,
            status="failed",
            round_index=safe_round,
            notice="stage_failed_final",
        )
        return next_state

    def _round_ref(self, round_index: int, filename: str) -> str:
        if self.parent_task_id and filename == "diagnostics.json":
            filename = "task_diagnostics.json"
        return f"{stage_ref(int(round_index), workdir=self.workdir)}/{filename}"

    def _default_output_ref(self, agent_id: str, round_index: int) -> str:
        names = {
            "framer": "research_brief.json",
            "planner": "planner_deliverable.md",
            "survey": "survey_deliverable.md",
            "rci": "rci_deliverable.md",
            "research": "research_deliverable.md",
            "prover": "candidate_proof.md",
        }
        return self._round_ref(round_index, names.get(agent_id, "deliverable.md"))

    def _require_run_local_file_ref(
        self, value: str, *, field: str, round_index: int | None = None,
    ) -> str:
        """Shared inputs may span rounds. Checkpoint files must stay in their own round."""
        if round_index is not None and (isinstance(round_index, bool) or int(round_index or 0) < 1):
            raise DirectorLedEngineError(f"{field} requires a positive Director round index")
        root = self.workdir.resolve()
        try:
            resolved = public_artifact_path(root, str(value or ""), field)
        except ValueError as exc:
            raise DirectorLedEngineError(str(exc)) from exc
        if not resolved.is_file():
            raise DirectorLedEngineError(f"{field} does not name a file: {value}")
        if round_index is not None:
            expected = root / self.round_root / f"round{int(round_index)}"
            if not resolved.is_relative_to(expected):
                raise DirectorLedEngineError(f"{field} must belong to Director round {int(round_index):04d}")
        return resolved.relative_to(root).as_posix()

    def _load_state(self) -> DirectorLedState:
        try:
            return DirectorLedState.from_json(_read_json(self.state_path))
        except (OSError, ValueError) as exc:
            raise DirectorLedEngineError("cannot load Director-led state") from exc

    def _persist_state(self, state: DirectorLedState) -> None:
        _write_json(self.state_path, state.to_json())
