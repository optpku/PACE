{{brief}}
For each DISPATCH, including each entry in parallel_tasks, provide its own obligation_ids, branch_id, archive_refs, next_step_kind and change_refs. Assign obligations from the same branch and cite evidence from other branches in input_refs. Use obligation target and branch b-target before a route exists. Planner explicitly chooses INITIAL_PLAN or REPLAN. REPLAN requires change_refs. Other roles use CONTINUE for ordinary work, APPLY_EXISTING for applying an existing result, or REASSESS for reassessing a line of work. STOP leaves dispatch fields empty.
Use existing obligation IDs for temporary tasks and put the specific gap in prompt_brief. Use Planner for a shared dependency or route decision, not to create a name for a task.

Use target_progress to assess the literal goal across branches. When local work accumulates, name the missing inference to a required conclusion. Dispatch that bridge directly when clear. For RCI, use the prior attempt's research_problem_ref and obstacle when the question is unchanged. Before another deep exploration, say which inference to the original target its result could change. Ask Planner only for a consequential unresolved route choice. An advisory count alone never schedules a call.

Include every existing ID Planner may edit in obligation_ids. Planner can add nodes on that branch and cite other nodes as dependencies.

If the same gap persists across decisions, follow its use back to the original
conclusion. Check whether the last obstacle still applies and what would
reopen it. For a route decision, ask Planner which weaker premise suffices
or which other route avoids that premise. Keep useful checked results.
