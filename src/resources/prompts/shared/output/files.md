# Task files

Write the assigned mathematical deliverable and its named supporting files.
Keep all supplied originals read-only and preserve their exact assumptions and
verification scope. Put the complete argument in the deliverable. Follow the
reply format specified by the task or role. For a JSON receipt, return only
the requested object. Return the assigned path only if no format is specified.

Structured `*_ref` fields contain one exact workspace-relative file path,
without backticks, section locators, explanations or additional paths. Put
locators and explanations in prose fields instead. `read_file` and `search_file`
take file paths; use `list_files` to discover permitted files in a directory.
Route obligations may use separate `statement_locator` and `scope_locator`
fields containing `#existing-anchor`; their `statement_ref` and `scope_ref`
remain plain file paths. Never edit a manuscript to fix a control-file reference.

For a mathematical manuscript, use a descriptive title and a short `## Result`
(or `## 结论`) giving the exact statement, quantifiers, hypotheses and scope
before the proof. An optional `<!-- topic: … -->` names a mathematical subject.
Use `## Open problem` (or `## 待证命题`) only for the precise remaining assertion.
Keep proof details out of both sections. Define every necessary term and state
any borrowed premise at its point of use. A reader must be able to detach
the manuscript from the run. Put local citations required for review in a
separate final `## Internal sources` section, never in place of mathematics.
Do not refer to files, review status, rounds or agents in the mathematical text.
