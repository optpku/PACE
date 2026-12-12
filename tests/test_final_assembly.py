import json

import pytest

from pace.agents import auditor
from pace.agents.director import verification_round
from pace.agents.director.finalization import finalize_director_led
from pace.agents.director.loop import DirectorLedEngine
from pace.agents.director.state import DirectorLedState
from pace.agents.director.verification import build_default_verifier
from pace.agents.prompt_composer import compose_prompt
from pace.artifacts.workspace import RunWorkspace
from pace.contracts.problem.loader import Problem
from pace.orchestrator.memory import initialize_research_memory
from pace.orchestrator.results import publish_terminal_report
from pace.runtime import sessions
from pace.runtime.prompts import materialize_run_resources


@pytest.mark.parametrize(
    "max_states,max_rounds,outcome",
    [(1, None, "complete"), (1, None, "open"), (3, 2, "resume"),
     (1, None, "call_limit")],
)
def test_final_assembly_at_research_budget_boundary(
    tmp_path, monkeypatch, max_states, max_rounds, outcome
):
    ws = RunWorkspace.create(tmp_path, "final-assembly")
    materialize_run_resources(ws.root, resource_variant="standard")
    problem = Problem("final-assembly", "Prove that the sum of two even integers is even.\n", "test")
    target_id = "TARGET-even-sum"
    ws.write_text(ws.work_ref("input/problem.md"), problem.text)
    ws.write_text(ws.work_ref("input/request.md"), problem.text)
    ws.write_json(ws.work_ref("input/target_contract.json"), {
        "problem_statement_id": "even-sum", "contract_id": target_id, "literal_target": problem.text,
    })
    ws.write_json(ws.work_ref("state/research_execution_policy.json"), {
        "schema_version": "research_execution_policy/v1", "mode": "research",
        "mode_source": "USER", "mode_reason": "test",
    })
    ws.write_json(ws.work_ref("state/proof_loop_budget.json"), {"max_total_proof_states": max_states})
    ws.write_text("memory/README.md", "# Research memory")
    ws.write_json("memory/active_problem_dossier.json", {})
    initialize_research_memory(ws.root)

    original = ws.work_ref("round1/research_deliverable.md")
    handoff = ws.work_ref("round1/agent_result.json")
    ws.write_text(original, "Every even integer is twice an integer.")
    ws.write_json(handoff, {"agent_id": "research", "status": "SUCCEEDED", "deliverable_ref": original})
    state = DirectorLedState(
        target_contract_id=target_id, round_index=1, max_proof_states=max_states,
        proof_states_used=1, last_specialist_result_ref=handoff, completed_result_refs=(handoff, original),
    )
    ws.write_json(ws.work_ref("state/director_state.json"), state.to_json())

    calls = []

    def director():
        pytest.fail("a final assembly boundary must not ask Director to schedule again")

    def prove(*, output_ref, prompt):
        calls.append("prover")
        assert "self-contained current Markdown manuscript" in prompt
        assert "research_deliverable.md" in prompt
        draft = "Write x=2a and y=2b. Then x+y=2(a+b), which is even."
        if outcome == "open":
            draft = "Write x=2a. The case for y and the sum remain open."
        ws.write_text(output_ref, draft)
        return {"agent_id": "prover", "status": "SUCCEEDED", "deliverable_ref": output_ref}

    def audit(**kwargs):
        calls.append("auditor")
        if outcome == "open":
            return {
                "contract_status": "FAIL", "target_complete": False, "return_for_scope_repair": True,
                "blocking_violations": [{"requirement": "even sum", "candidate_evidence": "only x"}],
            }
        return {"contract_status": "PASS", "target_complete": True, "answer_mode": "POSITIVE_PROOF"}

    def kernel(**kwargs):
        calls.append("kernel")
        if outcome == "resume" and calls.count("kernel") == 1:
            raise KeyboardInterrupt()
        if outcome == "open":
            return {"stage_status": "MATH_FAIL", "summary": "Missing the sum", "proof_location": "line 1"}
        return {
            "stage_status": "PASS", "summary": "Factored the sum", "proof_location": "line 1",
            "publication_eligible": True, "publication": {"action": "NONE"},
        }

    monkeypatch.setattr(auditor, "run_proof_contract_auditor", audit)
    monkeypatch.setattr(verification_round, "run_math_verifier_kernel", kernel)
    if outcome == "call_limit":
        monkeypatch.setattr(sessions, "budget_exhausted", lambda root: "TOTAL_CALL_BUDGET_EXHAUSTED")
    engine = DirectorLedEngine(
        workdir=ws.root, director=director, composer=compose_prompt, specialists={"prover": prove},
        target_contract_id=target_id, max_proof_states=max_states, max_rounds=max_rounds,
        verifier=build_default_verifier(llm=None, workdir=ws.root, target_contract_id=target_id),
        reporter=lambda ref: None,
    )
    if outcome == "resume":
        with pytest.raises(KeyboardInterrupt):
            engine.resume()
    result = engine.resume()
    assert result.state.proof_states_used == 1
    if outcome == "call_limit":
        assert result.state.stop_reason == "TOTAL_CALL_BUDGET_EXHAUSTED"
        assert calls == []
        return

    assert calls == ["prover", "auditor", "kernel"] + (["kernel"] if outcome == "resume" else [])
    assert result.state.round_index == 2
    assert engine.resume().state == result.state
    assert calls.count("prover") == calls.count("auditor") == 1
    assert not ws.path(ws.work_ref("round3")).exists()

    delivered = finalize_director_led(ws, problem, result.state, publish_results=publish_terminal_report)
    report = json.loads(ws.path(ws.work_ref("final_report.json")).read_text())
    assert report["run_status"] == "completed"
    assert report["target_complete"] == (outcome != "open")
    assert report["result"] == ("FAILED" if outcome == "open" else "PASS")
    for key in ("candidate", "candidate_verification", "auditor", "kernel"):
        assert ws.path(report["artifact_refs"][key]).is_file()
    assert delivered.proof_file == ws.path(report["artifact_refs"]["candidate"])
