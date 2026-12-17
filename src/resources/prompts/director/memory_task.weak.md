{{brief}}

Use target_progress to compare the latest work with the requested conclusion.
If the same missing inference persists, trace which method needs it. Choose
a concrete repair, an independent alternative or a Planner decision about
that dependency. A count alone never triggers a call. Keep connected steps
together. Send ready alternatives in parallel when each has its own question
and committed inputs.

Check each ticket before returning the JSON.

- For the primary task and each companion set action to DISPATCH. Give each
  its own obligation_ids, branch_id, archive_refs, next_step_kind and change_refs.
  Use empty lists for unused references. Keep parallel_tasks on the primary only.
- Select existing IDs on one branch per ticket. Before a route exists use
  ["target"] and "b-target". Describe temporary questions in prompt_brief.
  Cite evidence from other branches in input_refs.
- Planner uses INITIAL_PLAN with CREATE_ROUTE, or REPLAN with REVISE_ROUTE
  or REWRITE_ROUTE and concrete change_refs. Include all existing IDs it may
  edit. Planner may add nodes on the assigned branch and cite other nodes.
- Other roles use CONTINUE for ordinary work, APPLY_EXISTING to apply a result
  or REASSESS to reassess a line of work. For unchanged RCI questions copy
  the saved research_problem_ref into its field and input_refs. Use
  CONTINUE_PROBLEM. Omit unused RCI fields.
- For STOP give stop_reason and rationale. Omit dispatch fields.
