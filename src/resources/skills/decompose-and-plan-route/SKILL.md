---
name: decompose-and-plan-route
description: A target needs a dependency-aware route, or review has invalidated a step of the current route.
---

# Decompose and plan a route

## When to use

A target needs a dependency-aware route, or review has invalidated a step of the current route.

## Inputs

The literal target, available source/proof artifacts, current conditions, and latest mathematical blockers. Use actual supplied files; no special mechanism-pack JSON fields are required.

## Procedure

1. Work backwards from the assigned conclusion and forwards from established premises. Identify which premises the live routes share.
2. For each genuinely different proof, find its first useful open claim, the conditions it needs and what it would let a later argument prove. Keep facts needed together in one group.
3. Test whether a shared obstacle is necessary. Look for a route around it.
   Recommend independent work that can start now. If one shared test determines
   all next moves, recommend it first.
4. On revision, cite the new evidence at the changed inference and preserve the definitions and proofs of unaffected nodes.

## Output and handoff

Return the scoped dependencies and the open steps Director can act on. A ticket
for one route calls for its weakest sufficient bridge. A ticket about several
routes to the same claim calls for their shared premises, different first
steps and the evidence that could distinguish them. Cite checked arguments
at their original passages. Director owns dispatch and the verifier decides
mathematical acceptance.

## Detailed methods and example

- [Full mathematical procedure](references/workflow.md)
- [Route handoff](references/route-handoff.md)
- [Worked example](examples/weakest-sufficient-bridge.md)
