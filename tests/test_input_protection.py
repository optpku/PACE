import hashlib
import json
from concurrent.futures import ThreadPoolExecutor

import pytest

from pace.artifacts.calls import attempt_directory, begin_call
from pace.artifacts.events import append_event, read_events, record_transport_attempt_started
from pace.artifacts.results import publish_finding
from pace.artifacts.workspace import RunWorkspace
from pace.runtime.input_protection import (
    InputModifiedError,
    protected_inputs,
    read_protected_snapshot,
    recover_open_input_snapshots,
)
from pace.runtime.llm import recover_pending_completion


def workspace(tmp_path):
    run = RunWorkspace.create(tmp_path, "topic")
    run.write_text(run.work_ref("input/problem.md"), "Prove the literal target.")
    run.write_json(run.work_ref("input/target_contract.json"), {"contract_id": "TARGET"})
    return run


def publish(run, number):
    source = run.work_ref(f"round{number}/findings/bound.md")
    verification = run.work_ref(f"round{number}/findings/bound.verification.json")
    run.write_text(source, f"# Bound\n\nThe independently checked version is {number}.\n")
    run.write_json(verification, {"stage_status": "PASS", "checked_manuscript": source})
    reference = publish_finding(
        run.root, source_ref=source, verification_ref=verification, round_index=number,
        publication={"action": "CREATE"} if number == 1 else {
            "action": "UPDATE", "finding_ref": "results/findings/R0001.md",
        },
    )
    return reference, source, verification


@pytest.mark.parametrize("explicit_input", [False, True])
def test_verified_update_is_readable_and_still_protected_during_the_next_call(tmp_path, explicit_input):
    run = workspace(tmp_path)
    reference, _, _ = publish(run, 1)
    first = protected_inputs(run.root, [reference] if explicit_input else [], run.root / "first")
    first.arm()
    first.check(run.root / "first/attempt")
    publish(run, 2)
    current = run.path(reference).read_bytes()
    second = protected_inputs(run.root, [reference] if explicit_input else [], run.root / "second")
    second.check(run.root / "second/attempt")
    assert run.path(reference).read_bytes() == current
    second.arm()
    run.path(reference).write_text("An unauthorized replacement during the model call.")
    with pytest.raises(InputModifiedError):
        second.check(run.root / "second/attempt")
    assert run.path(reference).read_bytes() == current


@pytest.mark.parametrize("protected", ["target", "manuscript", "verification"])
def test_later_call_does_not_accept_edits_to_immutable_inputs(tmp_path, protected):
    run = workspace(tmp_path)
    _, source, verification = publish(run, 1)
    refs = {"target": run.work_ref("input/problem.md"), "manuscript": source, "verification": verification}
    first = protected_inputs(run.root, [], run.root / "first")
    first.arm()
    first.check(run.root / "first/attempt")
    path = run.path(refs[protected])
    original = path.read_bytes()
    path.write_text("An unauthorized edit left before another call.")
    second = protected_inputs(run.root, [], run.root / "second")
    with pytest.raises(InputModifiedError):
        second.check(run.root / "second/attempt")
    assert path.read_bytes() == original


def test_protected_inputs_deduplicate_same_round_bytes_across_concurrent_calls(tmp_path):
    run = workspace(tmp_path)
    left, right = run.work_ref("data/left.txt"), run.work_ref("data/right.txt")
    content = "Same input text\n" * 4096
    for ref in (left, right):
        run.write_text(ref, content)
    round_calls = run.path(run.work_ref("round1/calls"))

    def invoke(index):
        call = round_calls / f"call-{index}"
        protector = protected_inputs(run.root, [left, right], call)
        protector.arm()
        protector.check(call / "attempt")
        return protector

    with ThreadPoolExecutor(4) as pool:
        invocations = list(pool.map(invoke, range(8)))
    shared = hashlib.sha256(content.encode()).hexdigest()
    assert len(list(round_calls.rglob(shared))) == 1
    for protector in invocations:
        assert {p.name for p in protector.snapshot.iterdir()} == {"manifest.json"}
        rows = [row for row in protector.manifest["entries"] if row["sha256"] == shared]
        assert {row["path"] for row in rows} == {str(run.path(left)), str(run.path(right))}
        assert read_protected_snapshot(run.root, protector.snapshot, rows[0]) == content.encode()


@pytest.mark.parametrize("layout", ["digest", "legacy", "legacy-attempt"])
def test_open_input_recovery_restores_bytes_in_new_and_legacy_layouts(tmp_path, layout):
    run = workspace(tmp_path)
    ref = run.work_ref("round1/protected.txt")
    original = "Immutable proof input.\n"
    target = run.write_text(ref, original)
    call = run.path(run.work_ref("round1/calls/interrupted"))
    if layout == "digest":
        protector = protected_inputs(run.root, [ref], call)
        protector.arm()
        snapshot = protector.snapshot
    else:
        invocation = call / "attempts/0001" if layout == "legacy-attempt" else call
        snapshot = invocation / "protected_inputs"
        snapshot.mkdir(parents=True)
        (snapshot / "0000.original").write_text(original)
        (snapshot / "manifest.json").write_text(json.dumps({
            "status": "OPEN", "entries": [{"path": str(target), "snapshot": "0000.original"}],
        }))
    append_event(
        run.root, "SEMANTIC_CALL_STARTED", call_id="interrupted",
        call_ref=(call / "record.json").relative_to(run.root).as_posix(),
    )
    target.write_text("Edited during the interrupted call.")
    recover_open_input_snapshots(run.root)
    assert target.read_text() == original
    receipt = json.loads((snapshot / "manifest.json").read_text())
    assert receipt["status"] == "CLOSED"
    assert receipt["restored_paths"] == [str(target)]
    assert read_events(run.root)[-1]["event_kind"] == "INPUTS_RESTORED"


@pytest.mark.parametrize("layout", ["digest", "legacy"])
def test_completed_receipt_recovery_checks_the_bound_input_bytes(tmp_path, layout):
    run = workspace(tmp_path)
    prompt, call_id = "Read the frozen inputs.", "completed-call"
    role, stage = "global_research_director", "director_decision"
    input_ref = run.work_ref("input/problem.md")
    metadata = {"round_index": 1, "task_id": "director-round-one"}
    record = begin_call(
        run.root, call_id=call_id, role=role, stage=stage, prompt=prompt,
        metadata=metadata, input_refs=(input_ref,),
    )
    directory = run.path(record).parent
    prompt_ref = (directory / "prompt.md").relative_to(run.root).as_posix()
    schema = {"type": "object", "properties": {"decision": {"type": "string"}},
              "required": ["decision"], "additionalProperties": False}
    (directory / "output_schema.json").write_text(json.dumps(schema))
    append_event(run.root, "SEMANTIC_CALL_STARTED", call_name=stage, role=role,
                 call_id=call_id, call_ref=record)
    attempt = attempt_directory(run.root, record, 1)
    record_transport_attempt_started(run.root, call_name=stage, call_id=call_id,
                                     role=role, stage=stage, invocation_id="offline",
                                     attempt_index=1, artifact_dir=attempt)
    output = '{"decision":"continue"}'
    (attempt / "stdout.jsonl").write_text("\n".join(map(json.dumps, [
        {"type": "item.completed", "item": {"type": "agent_message", "text": output}},
        {"type": "turn.completed"},
    ])) + "\n")

    refs = (input_ref, prompt_ref)
    if layout == "digest":
        protection = protected_inputs(run.root, refs, directory)
        protection.arm()
        protection.check(attempt)
    else:
        snapshot = directory / "protected_inputs"
        snapshot.mkdir()
        entries = []
        for index, ref in enumerate(refs):
            source = run.path(ref)
            name = f"{index:04d}.original"
            (snapshot / name).write_bytes(source.read_bytes())
            entries.append({"path": str(source), "snapshot": name})
        (snapshot / "manifest.json").write_text(json.dumps({"status": "CLOSED", "entries": entries}))

    def recover():
        return recover_pending_completion(
            run.root, prompt=prompt, call_name=stage, role=role,
            input_refs=(input_ref,), metadata=metadata, output_schema=schema,
        )

    assert recover()[2].text == output
    run.write_text(input_ref, "The saved input changed during the Host exit.")
    assert recover() is None
