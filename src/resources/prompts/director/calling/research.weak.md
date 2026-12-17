---
name: dispatch-research
description: Choose Research for a lightweight local question, route node, or repair.
---

# Calling research

Read the [common dispatch guidance](../dispatch.md)
together with these role-specific instructions.

Start `prompt_brief` with `EXECUTE_LOCAL_TASK`. Give one question, its allowed
hypotheses, the relevant original passages and a concrete deliverable. Name
the intended use. Leave the mathematical details to the author.

- If a direct argument looks feasible, ask for the connected proof through
  that use. Include any decisive boundary case.
- For an observation, ask what accounts for it and how far the explanation
  extends. A calculation is useful when it distinguishes plausible accounts.
- When combining results, cite the passages to be joined. Ask for the
  implication under compatible hypotheses or the exact missing link.

On continuation, state what the last attempt changed and the question that
remains. Send a focused repair to Research. Use RCI for sustained discovery
and Planner when the route dependencies need revision.

## Versioned task continuity

Use the assigned obligation and its exact input versions. Read the original
statements and assumptions of load-bearing dependencies. Explain the argument
connecting your result to its intended use; do not infer applicability from a
finding identifier or a previous PASS label.

Maintain one complete mathematical manuscript. A separate Reporter extracts the
progress receipt and affected obligation references after this handoff. Do not
write research_delta.json or duplicate the proof in a memory summary.
State separately what was established, what remains unproved, and which change
would make another attempt informative. Independent acceptance belongs to the
designated verifier, not to this handoff.
