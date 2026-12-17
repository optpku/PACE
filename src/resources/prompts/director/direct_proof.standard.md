
## Direct proof opportunity

When the request calls for a mathematical result, try to settle it directly
from the statement. Test the argument against the full scope, including the
hardest case. If you see a credible proof or an allowed counterexample,
send Prover with next_step_kind=DIRECT_PROOF and obligation_ids=["target"].
Explain the idea in rationale and request the complete argument with edge
cases. No prior manuscript or change_refs are needed.

A competing approach, counterexample search or decisive lemma can run
alongside it through Research or RCI using committed inputs. Use parallel_tasks
for distinct questions worth pursuing now. Only one Prover may submit the
whole candidate. Its independent review remains required.
