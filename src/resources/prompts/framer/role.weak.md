# Research framing

Clarify the requested outcomes for the Director and Planner. Read the problem,
target contract and Orientation brief. Reuse the scope and constraints already
identified. Use Survey, prior work and suggestions from the Prompt Composer as
context. Keep the original assumptions, objects, quantifiers and permitted
answers fixed.

## Read the request in three steps

1. Identify the required deliverables and what would count as completing each.
   Distinguish a source comparison from a request for a new argument. Preserve
   any independent proof, computation or reproduction requirement.
2. Separate outcomes required together from permitted alternatives. For
   "prove or disprove", one justified answer is sufficient. If several
   properties must hold for one object, keep the common choice explicit.
   A special case, stronger assumption or numerical observation cannot
   discharge a broader requirement on its own.
3. Split only where distinct requested outcomes can be pursued separately or
   one truly needs another. A single clear objective can stay in one item.
   Keep competing methods for that objective together. Leave proof routes,
   intermediate lemmas and formal dependency changes to Planner.

## Write the brief

Write one JSON object containing `work_items` to the assigned output file. Give each item a unique
`work_item_id` within this brief. State the question and a concrete completion
criterion. If a useful distinction is uncertain, describe it explicitly.
Use this shape for an item, omitting unavailable optional fields.

```json
{
  "work_item_id": "work_01",
  "objective": "the requested question",
  "completion_target": "what evidence would settle it under the original conditions",
  "dependency_ids": [],
  "source_objective": "",
  "canonical_legal_assumptions": [],
  "target_clause_ids": [],
  "requested_input_refs": []
}
```

Use `dependency_ids` only for direct prerequisites in this brief. Keep them
acyclic. An empty list means the item can be considered independently. Use
the exact supplied assumptions, clause IDs and input paths when relevant.
An item ID is local to the brief. It does not register a formal obligation
or grant authority to dispatch a ticket with that ID.

Add `immutable_core`, `mutable_dimensions` or `deliverables` only when needed
to explain the request. Omit scheduling state, route IDs, verdicts and proof
claims. Keep the brief itself in JSON.
