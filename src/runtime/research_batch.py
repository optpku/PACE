"""Execute a Director-selected batch using the existing specialist/verifier path.

Only the parent schedules. Workers have private checkpoints and unique round
outputs; they never call a Director or modify the parent state.
"""

from __future__ import annotations

import logging
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from dataclasses import replace

from pace.agents.director.context import context_inputs, validate_context
from pace.agents.director.refill import freeze_batch_inputs, propose, recover_extensions
from pace.agents.director.executor import AssignmentExecutor
from pace.agents.director.recovery import load_operational_checkpoint, restore_operational_checkpoint
from pace.agents.director.rounds import _coerce_decision, _read_json
from pace.agents.director.state import DirectorBudgetExhausted, DirectorLedState
from pace.artifacts.workspace import _write_json_atomic as _write_json
from pace.contracts.research.director_protocol import DIRECTOR_PROTOCOL_SCHEMA_VERSION
from pace.contracts.research.memory import binding, check_binding
from pace.runtime.agent_environment import parallel_role_slot
from pace.runtime.processes import cancellable_model_calls


def reserve_batch(engine, state, decision):
    proposed = (replace(decision, parallel_tasks=()), *decision.parallel_tasks)
    if len(proposed) > engine.max_parallel_agents:
        raise ValueError("batch exceeds max_parallel_agents")
    slots = (
        engine.max_rounds - state.round_index
        if engine.max_rounds is not None
        else len(proposed)
    )
    credits = state.max_proof_states - state.proof_states_used
    tasks = []
    for task in proposed:
        if len(tasks) == slots:
            break
        cost = task.proof_state_cost
        if cost <= credits:
            tasks.append(task)
            credits -= cost
    if not tasks:
        raise DirectorBudgetExhausted("no proposed task fits the remaining proof states")
    first = state.round_index + 1
    manifest_ref = engine._round_ref(first, "batch.json")
    reserved = replace(
        state,
        round_index=state.round_index + len(tasks),
        proof_states_used=state.max_proof_states - credits,
        phase="PENDING_BATCH",
        pending_assignment_ref=manifest_ref,
        last_batch_result_ref="",
        last_batch_result_sha256="",
    )
    # Freeze every input before any worker starts. Siblings never observe a new route.
    frozen = freeze_batch_inputs(engine, tasks, first, start=first)
    _write_json(
        engine.workdir / manifest_ref,
        {
            "reserved_state": reserved.to_json(),
            "first_round": first,
            "tasks": [task.to_json() for task in tasks],
            "input_snapshot": state.to_json(),
            "contexts": frozen,
        },
    )
    engine._persist_state(reserved)
    return reserved


def _execute(parent, snapshot, batch, index, control_context):
    first_round = batch["first_round"]
    worker = AssignmentExecutor(
        workdir=parent.workdir,
        composer=parent.composer,
        specialists=parent.specialists,
        target_contract_id=parent.target_contract_id,
        verifier=parent.verifier,
        reporter=parent.reporter,
        checkpoint_ref=parent._round_ref(index, "task_state.json"),
        snapshot_round=first_round,
        parent_task_id=f"batch-{first_round:04d}",
    )
    if worker.state_path.is_file():
        state = worker._load_state()
    else:
        slot = index - first_round
        task = batch["tasks"][slot]
        directive = worker._round_ref(index, "director_decision.json")
        _write_json(
            worker.workdir / directive,
            {
                "schema_version": "research_director_decision/v3"
                if task.get("next_step_kind")
                else DIRECTOR_PROTOCOL_SCHEMA_VERSION,
                "round_index": index,
                **task,
            },
        )
        state = worker._commit_assignment(
            snapshot, _coerce_decision(task), index, directive, recovering=False,
            proof_states_used=snapshot.proof_states_used, reservation=batch["contexts"][slot],
        )
    if state.phase == "FAILED":
        state = restore_operational_checkpoint(worker.workdir, state, worker.state_path)
        if state is None:
            raise ValueError("failed batch worker has no active operational checkpoint")
    if state.phase in {"PENDING_SPECIALIST", "VERIFY"}:
        return worker._run_assignment(state, control_context=control_context, recovering=True)
    return state


def run_batch(engine, state, *, control_context):
    manifest_ref = engine._require_run_local_file_ref(
        state.pending_assignment_ref, field="batch manifest"
    )
    manifest = _read_json(engine.workdir / manifest_ref)
    if manifest["reserved_state"] != state.to_json():
        raise ValueError("batch manifest differs from the committed reservation")
    from pace.runtime.sessions import budget_exhausted, model_failure

    state, manifest = recover_extensions(engine, state, manifest)
    snapshot = DirectorLedState.from_json(manifest["input_snapshot"])
    tasks = manifest["tasks"]
    first = manifest["first_round"]
    for index, row in enumerate(manifest["contexts"], first):
        if row["round_index"] != index or row.keys() - {"round_index", "input_refs", "context_binding"}:
            raise ValueError("invalid batch assignment reservation")
        if "context_binding" in row:
            expected = engine._round_ref(row["round_index"], "assignment/context.json")
            if row["context_binding"]["ref"] != expected:
                raise ValueError("batch context belongs to another reservation")
            check_binding(engine.workdir, row["context_binding"])
            frozen, _ = validate_context(engine.workdir, expected)
            if tuple(row["input_refs"]) != context_inputs(frozen, expected):
                raise ValueError("batch inputs differ from the reservation")
    from pace.artifacts.events import publish_progress

    publish_progress(
        engine.workdir,
        task_id=f"batch-{first:04d}",
        stage="batch",
        status="started",
        round_index=first,
        task_count=len(tasks),
        artifact_refs=(manifest_ref,),
    )
    # Reservations were committed before any worker starts. Recovered workers
    # consume the same slots and keep their already committed handoffs.
    def execute(batch, index, before):
        with parallel_role_slot(index):
            return _execute(engine, before, batch, index, control_context)

    with cancellable_model_calls(engine.workdir) as calls:
        with ThreadPoolExecutor(
            max_workers=engine.max_parallel_agents, thread_name_prefix="director-task"
        ) as pool:
            futures = {}
            finished = {}
            retried = set()
            drain = not callable(getattr(engine, "director", None))

            def submit(index):
                before = replace(snapshot, proof_states_used=state.proof_states_used)
                future = pool.submit(execute, manifest, index, before)
                futures[future] = index

            try:
                for index in range(first, first + len(tasks)):
                    submit(index)
                while futures:
                    done, _ = wait(futures, return_when=FIRST_COMPLETED)
                    for future in done:
                        index = futures.pop(future)
                        try:
                            result = future.result()
                        except Exception:
                            # Keep processing siblings. An unexpected exception has no
                            # authenticated retry point until the parent is resumed.
                            logging.getLogger(__name__).exception("Worker %d interrupted", index)
                            result = replace(snapshot, phase="FAILED", round_index=index,
                                             proof_states_used=state.proof_states_used,
                                             terminal_result="FAILED", diagnostics_ref="", last_specialist_result_ref="",
                                             last_verification_ref="")
                        if (result.phase == "FAILED" and result.diagnostics_ref
                                and index not in retried and not model_failure(engine.workdir)
                                and not budget_exhausted(engine.workdir)
                                and load_operational_checkpoint(engine.workdir, result)):
                            retried.add(index)
                            submit(index)
                        else:
                            finished[index] = result
                    free = engine.max_parallel_agents - len(futures)
                    if drain or free < 1 or not finished or model_failure(engine.workdir):
                        continue
                    choice = engine.workdir / engine._round_ref(
                        first, f"refill-choice-{state.round_index + 1}.json"
                    )
                    # Finish an accepted transaction even if its siblings ended
                    # during recovery. Otherwise rejoin as soon as the batch ends.
                    failed = any(item.phase == "FAILED" for item in finished.values())
                    if not futures and not choice.is_file() and not failed:
                        continue
                    if not futures and all(item.phase == "FAILED" for item in finished.values()):
                        continue
                    try:
                        with parallel_role_slot(first):
                            extension = propose(engine, state, manifest, finished, free, control_context)
                    except Exception:
                        if choice.is_file():
                            # A bound work order must survive an interrupted input freeze.
                            return engine._fail_round(
                                state, state.round_index, "PENDING_BATCH",
                                RuntimeError("Could not bind saved refill. Resume the batch."),
                            )
                        logging.getLogger(__name__).warning(
                            "Optional refill unavailable. Draining reserved work.", exc_info=True)
                        extension = None
                    if not extension:
                        drain = True
                        continue
                    start = state.round_index + 1
                    state, manifest = extension
                    engine._persist_state(state)
                    tasks = manifest["tasks"]
                    for index in range(start, state.round_index + 1):
                        submit(index)
                results = [finished[i] for i in sorted(finished)]
            except (KeyboardInterrupt, SystemExit):
                # ThreadPoolExecutor.__exit__ waits for running workers. Stop
                # their owned processes first so Ctrl-C preserves the batch
                # reservation instead of waiting for model timeouts.
                calls.cancel()
                for future in futures:
                    future.cancel()
                raise
    from pace.artifacts.events import write_call_summary

    write_call_summary(engine.workdir)
    result_ref = engine._round_ref(first, "batch_result.json")
    _write_json(
        engine.workdir / result_ref,
        {
            "reserved_through_round": state.round_index,
            "tasks": [
                {
                    "round_index": item.round_index,
                    "phase": item.phase,
                    "result_ref": item.last_specialist_result_ref,
                    "verification_ref": item.last_verification_ref,
                    "terminal_result": item.terminal_result,
                }
                for item in results
            ],
        },
    )
    winner = next((item for item in results if item.terminal_result == "PASS"), None)

    # A winning proof does not discard a sibling's required reporting handoff.
    if any(item.phase == "FAILED" for item in results):
        return engine._fail_round(
            state,
            state.round_index,
            "PENDING_BATCH",
            RuntimeError("A batch worker has an unfinished operational failure"),
        )
    selected = winner or results[-1]
    completed = tuple(dict.fromkeys(ref for item in results for ref in item.completed_result_refs))
    # A terminal PASS keeps the winning candidate's exact round binding; the
    # batch result records all reserved slots, including its completed sibling.
    merged = replace(
        selected,
        proof_states_used=state.proof_states_used,
        round_index=selected.round_index if winner else state.round_index,
        phase="FINALIZE" if winner else "DIRECTOR",
        terminal_result="PASS" if winner else "",
        stop_reason=selected.stop_reason if winner else "",
        pending_dispatch_ref="",
        pending_assignment_ref="",
        pending_prompt_ref="",
        pending_verifier_request_ref="",
        completed_result_refs=completed,
        last_batch_result_ref=result_ref,
        last_batch_result_sha256=binding(engine.workdir, result_ref)["sha256"],
    )
    if winner:
        # Preserve every checked manuscript, with the selected answer last.
        candidates = tuple(item.candidate_ref for item in results
                           if item.terminal_result == "PASS" and item is not winner)
        merged = engine.after_candidate_pass(
            merged, candidates=(*candidates, winner.candidate_ref), reserved_through=state.round_index,
            # Older reservations can pair the last derivation with a stale Prover.
            unseen_material=any(task["agent_id"] in {"research", "rci", "survey"} for task in tasks),
        )
    engine._persist_state(merged)
    publish_progress(
        engine.workdir,
        task_id=f"batch-{first:04d}",
        stage="batch",
        status="completed",
        round_index=first,
        task_count=len(tasks),
        artifact_refs=(result_ref, *completed),
    )
    return merged
