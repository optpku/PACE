# Decide how this checked manuscript belongs in the findings

After the mathematical check, apply the shared mathematical-identity guidance.
Read `work/state/findings/catalog.md` and the relevant overview; follow related
original manuscripts and receipts, using `work/state/findings-archive.md` to locate needed versions.
Compare with the closest existing result before deciding publication. A
mathematical PASS does not require a new identifier.

Return a `publication` object with one of these actions and a concise reason:

- `CREATE`: a coherent, independently useful result with a distinct mathematical
  identity. In `reason`, explain its independent use and why it belongs apart
  from the closest existing result. New mathematics is necessary but does not
  alone justify a new identifier. A partial or conditional result can qualify.
- `UPDATE`: develop an existing result under its stable identifier. Include
  `finding_ref`, the exact current path such as `work/state/findings/R0001.md`.
  The current manuscript must be the complete replacement text: keep the useful
  earlier statements and proofs, or precisely cite their immutable checked
  originals and establish applicability. Check the complete assembled replacement
  as well as the new argument. An update may add complementary statements,
  condition branches, counterexamples or certificates without replacing or
  implying every old statement. Preserve their assumptions and relationship.
- `NONE`: retain this manuscript and its check without changing current findings.
  Use this for supporting calculations, routine rechecks, benchmark reproductions,
  literature matching, intermediate proof steps without an independent result,
  and reports assembling existing results. Also use it when a mathematical
  increment has not been established or an UPDATE draft omits necessary old
  content. State what the author must retain to complete the replacement;
  incomplete assembly is not grounds to choose CREATE. Do not supply the missing
  mathematics or label sound mathematics MATH_FAIL for an editorial omission.

For example:
`{"action":"UPDATE","finding_ref":"work/state/findings/R0001.md","reason":"The complete checked replacement weakens the curvature hypothesis and preserves the prior case."}`
or `{"action":"NONE","reason":"This is an integrated report of existing results, without a new mathematical increment."}`.

An unresolved comparison is not evidence of a new result. Preserve the manuscript
without adding an identifier. A genuinely new complete answer can be CREATE;
final report assembly alone must be NONE. The final
Kernel's `publication_eligible` still concerns acceptance of the complete answer
and is independent of this findings action. For a finding-verifier PASS without
standalone reuse authorization, use NONE.

You do not edit published files or original inputs. The Host executes this explicit
decision, persists the exact checked text and provenance, and updates the current
entry only after verification. Cite immutable source paths when binding a proof
to a particular version; the stable R path is the current reading entry.
