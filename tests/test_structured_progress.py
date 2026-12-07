from types import SimpleNamespace

import pytest

from pace.agents import planner, reporter
from pace.artifacts.workspace import RunWorkspace


@pytest.mark.parametrize("agent", ["research", "rci"])
@pytest.mark.parametrize("receipt,expected", [
    ({"outcome": "METHOD_OBSTRUCTION", "summary": "  The estimate needs square summability.  "},
     ("METHOD_OBSTRUCTION", "The estimate needs square summability.")),
    (None, ("LOCAL_RESULT", "This is the saved legacy result.")),
    ({"outcome": "NOT_A_PROGRESS_OUTCOME", "summary": "Invalid receipt"},
     ("LOCAL_RESULT", "This is the saved legacy result.")),
])
def test_direct_handoff_prefers_bound_progress_and_keeps_legacy_manuscripts(
    tmp_path, monkeypatch, agent, receipt, expected,
):
    run = RunWorkspace.create(tmp_path, "research")
    original = run.work_ref("round1/change.md")
    run.write_text(original, "Argument and assumptions.\n\nLOCAL_RESULT: This is the saved legacy result.")
    details = {original: receipt} if receipt is not None else {}
    result = {"agent_id": agent, "deliverable_ref": original, "progress_by_ref": details}
    if agent == "rci":
        result.update(reason_code="independent_review", manuscript_refs=[original], published_refs=[original])
    monkeypatch.setattr(reporter, "_save_direct_progress",
                        lambda _root, _result, _context, _original, outcome, summary, *_args, **_kw: (outcome, summary))
    assert reporter._direct_progress(
        run.root, run.work_ref("round1/agent_result.json"), result,
        {"direct_progress": True}, {"review_obligation_ids": []}, [], [],
    ) == expected


@pytest.mark.parametrize("purpose,brief,revision", [
    ("REVISE_ROUTE", "Keep the route except the changed assumption.", True),
    ("REWRITE_ROUTE", "REVISE_ROUTE was mentioned in an earlier message.", False),
    ("INITIAL_PLAN", "REVISE_ROUTE is in the original task.", False),
    ("REPLAN", "REVISE_ROUTE for the known failure.", True),
    ("", "REVISE_ROUTE for the known failure.", True),
    ("", "WRITE a fresh route.", False),
])
def test_planner_uses_structured_purpose_before_legacy_text(tmp_path, monkeypatch, purpose, brief, revision):
    route = "round1/route.md"
    monkeypatch.setattr(planner, "task_context", lambda *_: {"route_context": {"ref": "context.json"}})
    monkeypatch.setattr("pace.contracts.research.memory.read_json", lambda *_: {"route": {"ref": route}})
    monkeypatch.setattr(planner, "scope_aware_dispatch", lambda *_: False)
    monkeypatch.setattr(planner, "render_prompt_template", lambda *_args, **_kw: "Patch the frozen route.")
    monkeypatch.setattr(planner, "build_delivery_instructions", lambda *_args, **_kw: "")
    monkeypatch.setattr(planner, "build_specialist_assembly", lambda **kwargs: kwargs)
    fields = planner.build_prompt(
        workdir=tmp_path, decision=SimpleNamespace(next_step_kind=purpose, prompt_brief=brief),
        target_contract_id="target", output_ref="round2/route.md", manifest_ref="task.json",
    )
    assert bool(fields["revision_ref"]) is revision
    assert fields["extra_inputs"] == ((route,) if revision else ())
