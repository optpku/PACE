---
name: construct-counterexamples
description: An exact target clause or a proposed intermediate lemma appears false.
---

# Construct counterexamples

## When to use

An exact target clause or a proposed intermediate lemma appears false.

## Inputs

The challenged statement with all quantifiers, the literal target separately, and every witness admissibility condition. Use actual supplied files; no special mechanism-pack JSON fields are required.

## Procedure

1. Write the logical negation, retaining the residual quantifiers.
2. Choose a small structured family and verify all hypotheses symbolically.
3. Compute the challenged quantity and demonstrate a strict violation.
4. State whether the witness refutes the local route, a restricted claim, or the full target.

## Optional check for a small graph witness

For an undirected simple graph with 1 to 32 vertices numbered from 0, use
[cycle_spectrum.py](scripts/cycle_spectrum.py) if computation is available.
Resolve the script relative to this skill. In a managed workspace use
`python-execute <path-to-script> graph.json` if the script is in the project.
In a standalone Python environment use `python3 <path-to-script> graph.json`.
For instance,
`{"n":4,"edges":[[0,1],[1,2],[2,3],[3,0]]}` has one cycle of length four.
In an isolated Python tool without file access, use the self-contained
`cycle_spectrum(n, edges)` function from that source with literal inputs.

Check the construction, degrees and cycle convention against the statement.
Each witness repeats the starting vertex at the end. Only a complete search
(exit 0) counts every simple cycle up to rotation and reversal. An incomplete
search (exit 1) gives lower bounds only. Invalid input (exit 2) gives no
evidence. A single graph cannot establish minimality. Without execution,
give a direct argument or keep the computation pending.

## Output and handoff

A complete admissible witness or no-witness proof at the required scope. Otherwise return the unmet premise or missing target-level reduction; failed search is inconclusive. Write into the artifact requested by the role. Cite the source/proof
references and retain unresolved dependencies. Skill text and worked examples
are methods, not evidence for the current problem. Final acceptance still
requires fresh review of the complete literal-target proof.

## Detailed methods and example

- [Full mathematical procedure](references/workflow.md)
- [Obstruction method](references/obstruction-method.md)
- [Worked example](examples/route-versus-target.md)
