{{common}}Write `{{folder}}/route_relations.json` using this envelope.

{{envelope}}

For each new or changed obligation provide `id`, `kind` (TARGET_REQUIRED or
ROUTE_SUFFICIENT), `statement_ref`, `scope_ref`, `parent_ids` (an array),
`branch_id` and `premise_groups`. Put premises needed together in one nonempty
inner array. Use separate inner arrays for alternatives. Use [] when there
are no prerequisite groups.

Use plain file paths for references. For section precision use the optional
`statement_locator` or `scope_locator` with an existing #anchor. A JSON locator
must identify exactly one record by id or clause_id. Keep anchors out of paths.

Edit only existing IDs authorized by the assignment. Add new nodes on its
branch. Reference existing or simultaneously declared IDs for parents and
prerequisites without redeclaring unchanged nodes. Preserve unchanged source
references. Changing a definition creates a new version. Do not recreate the
root target or change its kind.

Optional disposition values are OPEN, DEFERRED and SUPERSEDED. Explain
retirements in change_ref. Only independent verification can establish
closure. An empty obligations list is valid when no structural update is
needed. Keep detailed proofs in their originals.
