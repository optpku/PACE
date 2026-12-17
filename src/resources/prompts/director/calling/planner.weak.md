---
name: dispatch-planner
description: Choose Planner to create, revise, or rewrite the mathematical route.
---

# Calling Planner

Read the [common dispatch guidance](../dispatch.md). Ask Planner for a
mathematical decision that affects dependencies or multiple tasks. Send
a clear next question directly to the appropriate specialist.

Pick one operation. Match the start of `prompt_brief` to `next_step_kind`.

- `CREATE_ROUTE` with `INITIAL_PLAN` when the branch has no committed route.
  Identify the decisions that need coordination.
- `REVISE_ROUTE` with `REPLAN` when new evidence changes one part of a route.
  Name the disputed dependency and affected use.
- `REWRITE_ROUTE` with `REPLAN` when a local patch cannot address the failure.
  Identify the evidence against the main approach.

For either update, supply the current route, put the original evidence in
`change_refs` and list the existing IDs Planner may change in `obligation_ids`.
Keep these IDs on the assigned branch. Reference other branches as evidence.

Request one current work order identifying the most useful ready tasks and
their dependencies. When several attempts share a doubtful premise, ask what
the consuming argument actually needs and whether another approach avoids
that premise. Leave the choice of lemmas and proof order to Planner.
