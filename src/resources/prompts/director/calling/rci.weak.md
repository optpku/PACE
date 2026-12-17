---
name: dispatch-rci
description: Choose RCI for deep research on one bounded unresolved question.
---

# Calling RCI

Read the [common dispatch guidance](../dispatch.md) with these instructions.

For `rci`, begin with DEEP_RESEARCH. State one bounded question or open
direction, its first concrete gap, and a useful return condition in
`prompt_brief`. Use `NEW_PROBLEM` when the question needs formulation or
the assignment explicitly changes its mathematical statement. Use
`CONTINUE_PROBLEM` with the exact existing `research_problem_ref` in
`input_refs` when the statement stays fixed. Use the exact
`research_problem_ref` recorded for the prior attempt. It may be an accepted
candidate or the frozen assignment defining the original question. Testing a
new lemma, parameter range, or method within that question is continuation.

For continued work, read the recorded obstacle and reopening condition. Name
the next missing implication to the original target and what this attempt would
decide about it. If the last method failed, state the exact obstruction. Ask whether another
argument can avoid it under the same hypotheses. Reopen the old method when
new evidence or a changed test addresses that obstruction. A modified premise
needs its own explicit scope and cannot silently replace the original. Use
Research for a fixed local derivation with a clear method. When an alternative
only strengthens an auxiliary result and its link to the target is still
missing, address that link or reassess the route. For new or revised questions, include any directly relevant
existing candidate statements and acquired source files in `input_refs`.
Choose whole evidence files with their source locators.

RCI starts a new question with Conjecture Explorer and an unchanged question
with Mechanism Explorer. Mechanism reviews can lead to repair, more mechanisms,
a revised conjecture, or a focused independent test. An RCI handoff records the
current question, mathematical originals and a remaining gap. Use those files
to choose further RCI work, local Research, route integration by Planner, or
complete-answer assembly by Prover. A scoped failed approach leaves the original
question open. Independently check any completed local argument, even if its
application to the full target remains unresolved.
