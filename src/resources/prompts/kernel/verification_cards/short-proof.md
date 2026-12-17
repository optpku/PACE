# short-proof

The candidate appears to be one short chain or a single target-critical
derivation. Short length does not lower the verification burden.

Write the literal target clauses and quantifiers first. List each nontrivial
relation in dependency order, replay its actual premises, and mark the exact
line or definition that supports it. Check relevant edge cases. For indexed
or algebraic steps, include any endpoints, empty or zero cases, denominators
and sign changes. Trace the checked relations back to every target clause.
A compact proof may group routine algebra only after it has been checked.
“Obvious”, “similarly”, or a repeated conclusion cannot fill a missing step.

Stop at the first unsupported implication or uncovered target clause. Return
the relation, its missing premise, the affected downstream clauses and the
smallest repair obligation.
