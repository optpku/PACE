from pace import public
from pace.artifacts import events, workspace


def test_public_writers_preserve_legacy_aliases_and_subscribe_to_committed_events(tmp_path):
    assert public.write_text_atomic is workspace._write_text_atomic
    assert public.write_json_atomic is workspace._write_json_atomic
    assert public.read_events is events.read_events
    run = public.RunWorkspace.create(tmp_path, "public")
    target = run.path(public.work_ref(run.root, "input/test.json"))
    public.write_text_atomic(target, "old")
    public.write_json_atomic(target, {"value": "new"})
    assert target.read_text() == '{\n  "value": "new"\n}\n'
    seen = []
    with public.listen_events(lambda root, turn, row: seen.append((root, turn, row))):
        event = events.append_event(run.root, "API_TEST")
    assert seen == [(run.root, run.turn_id, event)]
    assert public.read_events(run.root)[-1] == event
    assert public.ROLE_BINDINGS["BLIND_PROVER_PROBE"].required_inputs == ("PROBE_TASK",)
    assert public.writing_artifacts(run.root) == {}
