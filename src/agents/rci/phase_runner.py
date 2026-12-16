"""Direct prompt and semantic-call boundary for one RCI phase."""

from __future__ import annotations

import json
import time
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pace.agents.roles import SemanticRoleSpec, run_semantic_role
from pace.artifacts.calls import update_agent_call_deliverable
from pace.artifacts.events import publish_progress, read_events
from pace.artifacts.workspace import (
    _write_json_atomic as _write_json,
)
from pace.artifacts.workspace import _write_text_atomic, is_rci_critic_material, path_has_symlink_component, stage_ref
from pace.contracts.research.progress import PROGRESS_SCHEMA, PROGRESS_WITH_REOPEN
from pace.contracts.research.memory import digest
from pace.runtime.llm import CALL_BUDGET_EXHAUSTED
from pace.runtime.agent_environment import prepare_role_environment
from pace.runtime.prompts import rci_local_handoff_template, render_prompt_template, reporter_reads_originals, standard_workflow
from pace.runtime.schema import STRING, STRING_LIST, closed_object
from pace.runtime.semantic import (
    SemanticInterfaceFailure,
    SemanticRepresentationFailure,
    StructuredSemanticResult,
    semantic_call,
    validate_semantic_payload,
)

from .prompt_composer import build_instructions, build_prompt, skill_refs
from .receipts import host_receipt_fields, normalize_author_receipt, output_names, supplied_dependency, validate_receipt
from .roles import (
    AUTHORS,
    CRITICS,
    PHASE_ACTIONS,
    RciRoleBinding,
    role_binding,
)


class RciPhaseError(RuntimeError):
    """A phase failed at the model interface rather than mathematically."""

    def __init__(
        self,
        message: str,
        *,
        phase: str,
        diagnostics: Iterable[dict[str, Any]] = (),
        reason_code: str = "",
    ) -> None:
        super().__init__(message)
        self.phase = str(phase)
        self.diagnostics = tuple(dict(item) for item in diagnostics)
        self.reason_code = str(reason_code or "")
        if not self.reason_code:
            self.reason_code = next(
                (
                    str(item.get("reason_code") or "")
                    for item in self.diagnostics
                    if str(item.get("reason_code") or "")
                ),
                "",
            )


class RciBudgetExhausted(RuntimeError):
    """A bounded research dispatch stopped without a mathematical rejection."""

    def __init__(self, reason, *, lead_ref=""):
        super().__init__(reason)
        self.lead_ref = lead_ref

    @classmethod
    def exploration(cls, root, directory):
        # A terminated process has not submitted a manuscript. Expose only
        # an author's finished research note, never a partial finding or stdout.
        path = directory / "change.md"
        lead = ""
        outputs = {}
        if path.is_file() and not path_has_symlink_component(root, path):
            try:
                content = path.read_bytes()
                note, marker, tail = content.decode("utf-8").rpartition("<!-- end-of-lead -->")
                if marker and note.strip() and not tail.strip():
                    lead = _relative_ref(path, root)
                    outputs[lead] = digest(content)
            except UnicodeDecodeError:
                pass  # The writer may have been interrupted mid-character.
        reason = "RCI_EXPLORATION_BUDGET_EXHAUSTED"
        _write_json(directory / "completed_phase.json", {"budget_reason": reason, "outputs": outputs})
        return cls(reason, lead_ref=lead)


class BudgetedPhaseRunner:
    """Bound new RCI phases while letting committed phases replay on recovery."""

    def __init__(self, delegate, *, root: Path, directory: Path, limit: int = 64):
        self.delegate, self.root, self.directory, self.limit = (
            delegate,
            root,
            directory,
            limit,
        )

    def run(self, **kwargs):
        call_dir = Path(kwargs["call_dir"])
        if not (call_dir / "completed_phase.json").is_file():
            from pace.runtime.sessions import budget_exhausted

            reason = budget_exhausted(self.root)
            state_path = self.directory / "phase_budget.json"
            state = (
                json.loads(state_path.read_text())
                if state_path.is_file()
                else {"max_new_phases": self.limit, "reserved_phase_refs": []}
            )
            ref = call_dir.relative_to(self.root).as_posix()
            if reason:
                raise RciBudgetExhausted(reason)
            if ref not in state["reserved_phase_refs"]:
                if len(state["reserved_phase_refs"]) >= state["max_new_phases"]:
                    raise RciBudgetExhausted("RCI_PHASE_BUDGET_EXHAUSTED")
                state["reserved_phase_refs"].append(ref)
                _write_json(state_path, state)
        return self.delegate.run(**kwargs)


@dataclass(frozen=True)
class RciPhaseResult:
    """Decoded prompt-owned artifact plus its committed reference."""

    payload: dict[str, Any]
    artifact_refs: tuple[str, ...]


class RciPhaseRunner:
    """Execute each fixed RCI role without a redundant Composer call."""

    def __init__(self, *, llm: Any, semantic_call_fn: Any = semantic_call, background_sources=()) -> None:
        self.llm = llm
        self.semantic_call_fn = semantic_call_fn
        self.background_sources = frozenset(background_sources)

    def run(
        self,
        *,
        phase: str,
        workdir: Path,
        call_dir: Path,
        target_contract_id: str,
        input_refs: Mapping[str, str | Path | Iterable[str | Path]],
        prompt_seed: str,
        round_index: int = 0,
        allowed_actions: Iterable[str] = (),
        routing_context: Mapping[str, Any] | None = None,
        exploration_seconds: int | None = None,
    ) -> RciPhaseResult:
        """Run one append-only phase call with available predecessor context."""
        binding = role_binding(phase)
        routing = dict(routing_context or {})
        root = Path(workdir)
        target_dir = Path(call_dir)
        target_dir.mkdir(parents=True, exist_ok=True)
        progress_context = {
            "task_id": _relative_ref(target_dir, root),
            "stage": binding.phase.lower(),
            "round_index": round_index,
            "parent_task_id": f"round-{round_index:04d}",
        }
        publish_progress(root, **progress_context, status="started")
        try:
            result = self._run_phase(
                binding=binding,
                root=root,
                target_dir=target_dir,
                target_contract_id=target_contract_id,
                input_refs=input_refs,
                prompt_seed=prompt_seed,
                allowed_actions=allowed_actions,
                routing=routing,
                progress_context=progress_context,
                exploration_seconds=exploration_seconds,
            )
        except RciBudgetExhausted as exc:
            publish_progress(root, **progress_context, status="completed", notice=str(exc),
                             artifact_refs=[exc.lead_ref] if exc.lead_ref else [])
            raise
        except Exception:
            publish_progress(root, **progress_context, status="failed")
            raise
        publish_progress(
            root,
            **progress_context,
            status="completed",
            artifact_refs=result.artifact_refs,
        )
        return result

    def _run_phase(
        self,
        *,
        binding: RciRoleBinding,
        root: Path,
        target_dir: Path,
        target_contract_id: str,
        input_refs: Mapping[str, str | Path | Iterable[str | Path]],
        prompt_seed: str,
        allowed_actions: Iterable[str],
        routing: dict[str, Any],
        progress_context: dict[str, Any],
        exploration_seconds: int | None,
    ) -> RciPhaseResult:
        phase = binding.phase
        round_index = progress_context["round_index"]
        actions = tuple(allowed_actions) or PHASE_ACTIONS.get(phase, ())
        compact = standard_workflow(root)
        local_author = phase in AUTHORS and bool(rci_local_handoff_template(root))
        if compact and phase == "MECHANISM_EXPLORER":
            actions = tuple("SUBMIT_MECHANISM" if action == "CLAIM_RESOLVED" else action for action in actions)
        fields = {}
        if actions:
            fields["action"] = {"type": "string", "enum": list(actions)}
        fields.update(
            {
                field: STRING
                for field in {
                    "CONJECTURE_EXPLORER": ("mechanism_ref",),
                    "MECHANISM_EXPLORER": ("base_mechanism_ref",),
                    "CANDIDATE_CRITIC": ("existing_candidate_ref",),
                }.get(phase, ())
            }
        )
        if phase == "MECHANISM_CRITIC" and "HANDOFF" in actions:
            fields["next_step"] = STRING
        if "LOCAL_REPAIR" in actions:
            fields["gap_id"] = STRING
        if phase in AUTHORS:
            fields["dependency_refs"] = STRING_LIST
            fields["progress"] = PROGRESS_WITH_REOPEN if compact and reporter_reads_originals(root) else PROGRESS_SCHEMA
            if compact:
                fields["dependency_refs"] = {
                    **STRING_LIST,
                    "description": "Earlier supplied premises used by the new result. Exclude Critic notes and all files produced by this phase.",
                }
                for key, description in (
                    ("base_mechanism_ref", "Optional earlier mechanism being revised. Omit if none or the Host assigned it."),
                    ("mechanism_ref", "Select an earlier supplied mechanism only for EXPLORE_MECHANISM or REVIEW_MECHANISM."),
                ):
                    if key in fields:
                        fields[key] = {**STRING, "description": description}
        receipt_schema = closed_object(fields, required=("action",) if actions else ())
        normalized = {
            kind: tuple(
                ref
                for ref in _refs(input_refs.get(kind, ()))
                if _is_file_ref(root, ref)
            )
            for kind in (*binding.required_inputs, *binding.extra_inputs)
        }
        missing = [kind for kind in binding.required_inputs if not normalized[kind]]
        if missing:
            code = (
                "required_input_file_missing"
                if any(input_refs.get(kind) for kind in missing)
                else "required_input_missing"
            )
            raise RciPhaseError(
                f"{phase} is missing inputs: {', '.join(missing)}",
                phase=phase,
                diagnostics=({"reason_code": code, "input_classes": missing},),
            )

        instructions = build_instructions(phase=phase, workdir=root)
        methods = skill_refs(phase, workdir=root)
        allowed = tuple(
            dict.fromkeys(
                (*[ref for refs in normalized.values() for ref in refs], *methods)
            )
        )
        allowed_outputs = tuple(
            _relative_ref(target_dir / name, root) for name in output_names(phase, single_original=compact)
        )
        finding_dir = root / stage_ref(round_index, workdir=root) / "findings"
        output_path = target_dir / "output.json"
        assembly_path = target_dir / "prompt_assembly.json"
        prompt_path = target_dir / "final_prompt.md"
        checkpoint = target_dir / "completed_phase.json"

        assembly = json.loads(assembly_path.read_text()) if assembly_path.is_file() else None
        background = set()
        if compact and phase in AUTHORS:
            other_inputs = {ref for kind, refs in normalized.items() if kind != "SOURCE" for ref in refs}
            priorities = assembly.get("background_sources", ()) if assembly is not None else self.background_sources
            background = set(priorities).intersection(normalized.get("SOURCE", ())) - other_inputs

        if exploration_seconds:
            allowance = f"\nThis initial exploration has a {exploration_seconds}-second allowance. "
            # A phase already in progress owns its original completion instructions.
            frozen = assembly["phase_inputs"]["prompt"] if assembly else ""
            guidance = frozen.partition(allowance)[2].partition("\n")[0]
            prompt_seed += allowance + (guidance or (
                "When a usable lead emerges, write change.md in one operation ending with "
                "<!-- end-of-lead --> so it can be recovered if interrupted. "
                "Report any mathematical outcome only in the structured progress field."
            ))
        final_prompt = build_prompt(
            workdir=root,
            task=prompt_seed,
            actions=actions,
            routing={
                key: routing[key]
                for key in ("base_mechanism_ref", "previous_local_gaps")
                if routing.get(key) and not (compact and key == "base_mechanism_ref")
            },
            input_refs=normalized,
            lookup_refs=background,
            output_directory=_relative_ref(target_dir, root),
            findings_directory=_relative_ref(finding_dir, root)
            if phase not in CRITICS
            else "",
        )
        inputs_snapshot = {
            "phase": phase,
            "target_contract_id": target_contract_id,
            "prompt": final_prompt,
            "instructions": instructions,
            "input_refs": {kind: list(refs) for kind, refs in normalized.items()},
            "contents": {ref: digest((root / ref).read_bytes()) for ref in allowed},
            "routing": routing,
        }
        if assembly is not None:
            if assembly["phase_inputs"] != inputs_snapshot:
                raise RciPhaseError(
                    "saved RCI phase task changed; create a new phase version",
                    phase=phase,
                )
        else:
            assembly = {
                "phase_inputs": inputs_snapshot,
                "finding_refs_before": sorted(
                    _relative_ref(path, root) for path in finding_dir.glob("*.md")
                ),
            }
            if background:
                assembly["background_sources"] = sorted(background)
            _write_json(assembly_path, assembly)

        if checkpoint.is_file():
            cached = json.loads(checkpoint.read_text())
            outputs = cached["outputs"]
            receipt_ref = _relative_ref(output_path, root)
            stopped = cached.get("budget_reason") == "RCI_EXPLORATION_BUDGET_EXHAUSTED"
            if stopped and (not exploration_seconds or set(outputs) - {_relative_ref(target_dir / "change.md", root)}):
                raise RciPhaseError("invalid exploration budget checkpoint", phase=phase)
            if not stopped and receipt_ref not in outputs:
                raise RciPhaseError("committed RCI receipt is missing", phase=phase)
            receipt = None
            for ref, expected in outputs.items():
                path = root / ref
                content = path.read_bytes() if path.is_file() and not path_has_symlink_component(root, path) else None
                if content is None or digest(content) != expected:
                    raise RciPhaseError("committed RCI artifact changed", phase=phase)
                if ref == receipt_ref:
                    receipt = json.loads(content)
            from pace.artifacts.events import append_event

            append_event(
                root,
                "RCI_PHASE_REUSED",
                phase=phase,
                phase_ref=_relative_ref(target_dir, root),
                reason="exact committed inputs and outputs unchanged",
            )
            if stopped:
                raise RciBudgetExhausted(cached["budget_reason"], lead_ref=next(iter(outputs), ""))
            if not isinstance(receipt, dict):
                raise RciPhaseError("invalid committed RCI receipt", phase=phase)
            return RciPhaseResult(receipt, tuple(outputs))

        previous = set(assembly["finding_refs_before"])
        calls = []
        events = read_events(root)
        for event in events:
            if (
                event.get("event_kind") == "SEMANTIC_CALL_STARTED"
                and event.get("task_id") == progress_context["task_id"]
            ):
                ref = event["call_ref"]
                calls.append((ref, json.loads((root / ref).read_text())))
        deadline = None
        if exploration_seconds:
            call_ids = {record["call_id"] for _, record in calls}
            used = 0.0
            for event in events:
                ident = event.get("call_id") or event.get("metadata", {}).get("call_id")
                if ident not in call_ids:
                    continue
                if event["event_kind"] == "TRANSPORT_TIMING":
                    used += event["elapsed_seconds"]
                if event["event_kind"] == "TRANSPORT_ATTEMPT_FINISHED" and event.get("error_code") == CALL_BUDGET_EXHAUSTED:
                    raise RciBudgetExhausted.exploration(root, target_dir)
            deadline = time.monotonic() + exploration_seconds - used

        def remaining_budget():
            return {"call_budget_seconds": max(0.0, deadline - time.monotonic())} if deadline is not None else {}

        author_ref = next(
            (
                ref
                for ref, record in reversed(calls)
                if record["source_prompt_ref"] == _relative_ref(prompt_path, root)
            ),
            "",
        )
        if author_ref:
            if prompt_path.read_text() != final_prompt:
                raise RciPhaseError("saved RCI phase task changed", phase=phase)
        else:
            _write_text_atomic(prompt_path, final_prompt)
        prepare_role_environment(root, binding.role, instructions=instructions)

        def new_findings():
            return sorted(
                ref for path in finding_dir.glob("*.md")
                if (ref := _relative_ref(path, root)) not in previous
                and (not local_author or
                     (path.is_file() and not path_has_symlink_component(root, path) and path.read_bytes().strip()))
            )

        supplied = {ref for refs in normalized.values() for ref in refs}

        def normalize_receipt(payload):
            receipt = normalize_author_receipt(
                payload,
                own_outputs={*allowed_outputs, *new_findings()},
                own_mechanism=_relative_ref(target_dir / "mechanism.md", root),
                root=root if local_author else None, supplied=supplied,
            )
            # With no earlier mechanism to select, an explicit, supplied premise
            # remains a dependency of the new manuscript, not its revision parent.
            base = receipt.get("base_mechanism_ref")
            if (base and not routing.get("base_mechanism_ref") and not normalized.get("MECHANISM")
                    and base in receipt.get("dependency_refs", ()) and base in allowed):
                receipt.pop("base_mechanism_ref")
            return receipt

        # A supplied premise is not a revision parent when no MECHANISM was
        # assigned. Apply that existing distinction to weak recovery receipts
        # as well, retaining their action, dependencies and mathematical files.
        normalizer = normalize_receipt if phase in AUTHORS and (
            compact or (phase == "MECHANISM_EXPLORER" and not normalized.get("MECHANISM"))
        ) else None

        def change_source(payload):
            if not compact or phase not in AUTHORS:
                return ""
            action = payload.get("action")
            drafts = new_findings() if action == "HANDOFF" else []
            if local_author:
                # The author may have saved an early lead before finishing the
                # submitted argument. Route the finished original to its reader.
                if action == "HANDOFF" and len(drafts) == 1:
                    return drafts[0]
                if action == "SUBMIT_MECHANISM" and not new_findings():
                    return _relative_ref(target_dir / "mechanism.md", root)
            change = target_dir / "change.md"
            if change.is_file() and (not local_author or change.read_bytes().strip()):
                return ""
            name = {
                "PROPOSE_MECHANISM": "mechanism.md",
                "SUBMIT_MECHANISM": "mechanism.md",
                "PROPOSE_CONJECTURE": "candidate.md",
                "CLAIM_RESOLVED": "mechanism.md" if compact else "closure_brief.md",
            }.get(action)
            if name:
                return _relative_ref(target_dir / name, root)
            if action == "HANDOFF":
                if len(drafts) == 1 and (root / drafts[0]).read_bytes().strip():
                    return drafts[0]
                if local_author and not drafts:
                    name = "candidate.md" if phase == "CONJECTURE_EXPLORER" else "mechanism.md"
                    original = target_dir / name
                    if original.is_file() and not path_has_symlink_component(root, original):
                        return _relative_ref(original, root)
            return ""

        def receipt_errors(payload):
            return validate_receipt(
                root, target_dir, phase, payload, inputs=normalized, routing=routing,
                change_source=change_source(payload), single_original=compact,
            )

        accepted_result = None

        def accept_receipt(payload):
            nonlocal accepted_result
            if accepted_result is not None:
                return accepted_result
            host_fields = host_receipt_fields(
                root, target_dir, phase, payload, routing, change_source=change_source(payload), single_original=compact
            )
            committed = {**payload, **host_fields}
            drafts = []
            if payload.get("action") == "CLAIM_RESOLVED" and not compact:
                committed["manuscript_refs"] = [host_fields["resolution_ref"]]
            elif phase not in CRITICS:
                drafts = new_findings()
                if payload.get("action") == "SUBMIT_MECHANISM":
                    ref = host_fields["mechanism_ref"]
                    original = (root / ref).read_bytes()
                    drafts = [ref, *(d for d in drafts if (root / d).read_bytes() != original)]
                if drafts:
                    committed["manuscript_refs"] = drafts
            _write_json(output_path, committed)
            refs = tuple(
                dict.fromkeys(
                    (
                        _relative_ref(output_path, root),
                        *(
                            ref
                            for ref in allowed_outputs
                            if ref in host_fields.values()
                        ),
                        *drafts,
                    )
                )
            )
            _write_json(
                checkpoint,
                {
                    "outputs": {ref: digest((root / ref).read_bytes()) for ref in refs},
                },
            )
            accepted_result = RciPhaseResult(committed, refs)
            return accepted_result

        role = SemanticRoleSpec(
            role=binding.role.lower(),
            schema=lambda: receipt_schema,
            validator=receipt_errors,
            on_accept=accept_receipt,
            host_schema_version="rci_phase_call/v1",
            authority="SEARCH_CONTEXT_ONLY",
            fatal_scope="CALL",
        )
        optional = set(methods) if compact and phase in AUTHORS | CRITICS else set()
        optional.update(background)
        primary = tuple(ref for ref in allowed if ref not in optional)
        archive = [ref for ref in allowed if ref in optional]
        try:
            result = None
            if author_ref:
                last_ref = calls[-1][0]
                last_result = _saved_call_result(root, last_ref)
                if isinstance(last_result, SemanticRepresentationFailure) and any(
                    row.get("reason_code") == "phase_artifact_missing"
                    for row in last_result.diagnostics
                ):
                    # The phase needs a new model call with manuscript write access.
                    author_ref = ""
                elif last_ref == author_ref:
                    result = last_result
                else:
                    result = _saved_call_result(root, author_ref)
            if result is None:
                result = run_semantic_role(
                    self.llm,
                    final_prompt,
                    workdir=root,
                    call_name=_call_name(target_dir, suffix="semantic"),
                    input_refs=primary,
                    semantic_call_fn=self.semantic_call_fn,
                    role=role,
                    normalizer=normalizer,
                    host_metadata={
                        "agent_id": binding.role.lower(),
                        **remaining_budget(),
                        "resume_from_call_ref": author_ref,
                        "read_scope": "declared",
                        "graph_phase": True,
                        "archive_refs": archive,
                        "target_contract_id": str(target_contract_id),
                        "round_index": round_index,
                        "task_id": progress_context["task_id"],
                        "parent_task_id": progress_context["parent_task_id"],
                        "output_ref": _relative_ref(output_path, root),
                        "prompt_ref": _relative_ref(
                            target_dir / "final_prompt.md", root
                        ),
                        "output_refs": list(allowed_outputs),
                        "phase": binding.phase,
                        "output_dirs": []
                        if phase in CRITICS
                        else [_relative_ref(finding_dir, root)],
                        "receipt_correction_owner": "RCI_PHASE",
                        "allowed_actions": list(actions),
                        "prompt_assembly_ref": _relative_ref(assembly_path, root),
                    },
                )
        except Exception as exc:
            raise RciPhaseError(
                f"{binding.phase} semantic call raised an interface error",
                phase=binding.phase,
                diagnostics=(
                    {
                        "reason_code": "semantic_call_exception",
                        "error_type": type(exc).__name__,
                        "message": str(exc),
                    },
                ),
            ) from exc
        from pace.runtime.sessions import budget_exhausted

        correction_validator = None
        if (
            isinstance(result, SemanticRepresentationFailure)
            and not budget_exhausted(root)
        ) and (
            not any(
                row.get("stage") == "acceptance"
                or row.get("reason_code") == "phase_artifact_missing"
                for row in result.diagnostics
            )
        ):
            raw_ref = str(result.host.get("response_ref") or "")
            drafts = tuple(ref for ref in allowed_outputs if (root / ref).is_file())
            correction_inputs = primary if local_author else allowed
            if local_author:
                drafts = (*drafts, *new_findings())
            correction = render_prompt_template(
                "rci/shared/receipt_correction.md",
                workdir=root,
                actions=list(actions),
                receipt_ref=raw_ref,
                diagnostics=json.dumps(list(result.diagnostics), ensure_ascii=False),
                value_4="\n".join(drafts),
            )
            before = dict(result.payload)
            original_dependencies = (supplied_dependency(root if local_author else None, ref, supplied)
                                     for ref in before.get("dependency_refs", ()) if isinstance(ref, str))
            valid_dependencies = {ref for ref in original_dependencies if ref in supplied
                                  and not is_rci_critic_material(ref)} if normalizer else set()
            invalid_fields = {
                row.get("json_pointer", "").strip("/").split("/")[0]
                for row in result.diagnostics
            }

            def correction_errors(payload):
                errors = receipt_errors(payload)
                if valid_dependencies.difference(payload.get("dependency_refs", ())):
                    errors.append(
                        {
                            "json_pointer": "/dependency_refs",
                            "message": "Keep the valid premises from the original receipt.",
                        }
                    )
                for key, value in before.items():
                    if key not in fields or key in invalid_fields:
                        continue
                    if key == "action" and value not in actions:
                        continue
                    if payload.get(key) != value:
                        errors.append(
                            {
                                "stage": "receipt",
                                "message": f"receipt correction changed {key}",
                            }
                        )
                return errors

            correction_validator = correction_errors
            result = run_semantic_role(
                self.llm,
                correction,
                workdir=root,
                call_name=_call_name(target_dir, suffix="receipt_correction"),
                input_refs=tuple(
                    dict.fromkeys((*correction_inputs, *drafts, *((raw_ref,) if raw_ref else ())))
                ),
                semantic_call_fn=self.semantic_call_fn,
                role=role,
                validator=correction_errors,
                normalizer=normalizer,
                host_metadata={
                    "agent_id": binding.role.lower(),
                    **remaining_budget(),
                    "read_scope": "declared",
                    **({"archive_refs": archive} if local_author else {}),
                    "task_id": progress_context["task_id"],
                    "parent_task_id": progress_context["parent_task_id"],
                    "stage_ref": stage_ref(round_index, workdir=root),
                    "phase": binding.phase,
                    "round_index": round_index,
                    "target_contract_id": str(target_contract_id),
                    "output_ref": _relative_ref(output_path, root),
                    "receipt_correction_owner": "RCI_PHASE",
                    "receipt_correction": True,
                    "resume_from_call_ref": next(
                        (
                            ref
                            for ref, record in reversed(calls)
                            if record["parent_call_id"] == result.host["call_id"]
                        ),
                        result.host["call_ref"],
                    ),
                    "output_refs": [],
                    "output_dirs": [],
                    "parent_call_id": result.host["call_id"],
                    "representation_correction_of": result.host["call_id"],
                    "receipt_corrections": 1,
                    "allowed_actions": list(actions),
                },
            )
        if exploration_seconds and isinstance(result, SemanticInterfaceFailure) and any(
            row.get("error_code") == CALL_BUDGET_EXHAUSTED for row in result.diagnostics
        ):
            raise RciBudgetExhausted.exploration(root, target_dir)
        if isinstance(
            result, (SemanticInterfaceFailure, SemanticRepresentationFailure)
        ):
            raise RciPhaseError(
                f"{binding.phase} did not return a usable artifact",
                phase=binding.phase,
                diagnostics=result.diagnostics,
            )
        if accepted_result is None:
            payload = result.payload
            if not isinstance(payload, dict):
                raise RciPhaseError(
                    f"{binding.phase} JSON artifact must be an object",
                    phase=binding.phase,
                    diagnostics=({"reason_code": "payload_not_object"},),
                )
            routing_errors = validate_semantic_payload(payload, receipt_schema) or (
                correction_validator or receipt_errors
            )(payload)
            if routing_errors:
                raise RciPhaseError(
                    f"{binding.phase} did not return a valid routing receipt",
                    phase=phase,
                    diagnostics=routing_errors,
                    reason_code="phase_receipt_invalid",
                )
            accepted_result = accept_receipt(payload)
        update_agent_call_deliverable(
            root,
            call_id=str(result.host.get("call_id") or ""),
            deliverable_ref=_relative_ref(output_path, root),
        )
        return accepted_result


def _saved_call_result(root: Path, call_ref: str):
    trace_path = (root / call_ref).with_name("interface_result.json")
    if not trace_path.is_file():
        return None
    trace = json.loads(trace_path.read_text())
    host = trace["host"]
    if host["semantic_status"] == "FAILED":
        return SemanticRepresentationFailure(
            payload=trace["payload"], host=host, diagnostics=tuple(trace["diagnostics"])
        )
    if host["semantic_status"] == "PASS":
        raise RciPhaseError(
            "successful RCI phase is missing its committed output checkpoint",
            phase=host["host_metadata"]["phase"],
        )
    if host["retry_owner"] == "HOST":
        return StructuredSemanticResult(payload=trace["payload"], host=host)
    return None


def _refs(value: str | Path | Iterable[str | Path]) -> tuple[str, ...]:
    if isinstance(value, (str, Path)):
        values: Iterable[str | Path] = (value,)
    else:
        values = value
    return tuple(
        dict.fromkeys(str(item).strip() for item in values if str(item).strip())
    )


def _is_file_ref(root: Path, ref: str) -> bool:
    path = Path(str(ref).strip())
    resolved = (path if path.is_absolute() else root / path).resolve()
    return resolved.is_file()


def _relative_ref(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def _call_name(call_dir: Path, *, suffix: str) -> str:
    return "rci_" + "_".join((*call_dir.parts[-5:], suffix))


__all__ = ["RciPhaseError", "RciPhaseResult", "RciPhaseRunner"]
