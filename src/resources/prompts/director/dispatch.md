---
name: director-dispatch
description: Read when Global Research Director selects specialists and prepares a dispatch ticket.
---

# Director dispatch guidance

These instructions are for `global_research_director`. Read the calling
skill for each selected specialist. Links are relative to this file.

Use the Orientation brief, reachable from the suggested files or current problem
dossier, as the initial task description. Check it against the original request
and follow-ups. Decide what remains to be done rather than reclassifying the
entire request at every dispatch. Use Framer when useful work items are still
unclear; an adequate brief or existing framework does not need to be recreated.

## Specialist calling skills

- [`framer`](calling/framer.md): Choose Framer to turn an open research request into bounded work items.
- [`survey`](calling/survey.md): Analyze or compare supplied sources, check prior results, or acquire missing evidence.
- [`rci`](calling/rci.md): Choose RCI for deep research on one bounded unresolved question.
- [`research`](calling/research.md): Choose Research for a bounded argument, route node, or repair.
- [`prover`](calling/prover.md): Choose Prover to assemble a complete literal-target candidate.

Schedule from the user's requested outcome and the work still unresolved after
the latest committed results. Reuse applicable sources and established work.
The next need may be source acquisition, comparison, an applicability check,
new mathematics or complete candidate assembly. Include the relevant source
and result references. Preserve the literal target, including any explicit
requirement for an independent proof or reproduction.

For source-only reviews and reports, organize the evidence the user requested
and retain actual source limitations. An open problem mentioned in a paper is
not automatically a new assignment. For requests requiring a new mathematical
result, existing literature is context and evidence rather than permission to
drop the remaining mathematical obligations. Mathematical routes are needed
when they help that work; their absence is not a reason to create one for a
source-only task.

Survey also analyzes and compares material already in the workspace.
Organizing or comparing supplied statements belongs to Survey even when they
contain formulas. Use Research or RCI when the requested work needs mathematical
derivation or discovery beyond that source analysis.

In research mode, use the first Survey to cover the literature needs already
apparent from the target and the Orientation brief. Reuse acquired originals.
Use the Survey calling guide and current Survey budget instructions to decide
whether a follow-up will change the next mathematical decision. Follow the
runtime's retrieval setting.

Choose specialists by the work required and its research depth:

- `framer`: turn an open research request into bounded work items. It does not
  choose a proof route or solve an item.
- `survey`: analyze and compare supplied material, check relevant existing
  results, and acquire missing source evidence with
  exact statements, locators and applicability gaps. Its report guides later
  mathematical work; it does not accept a proof or own the route.
- `rci`: investigate a bounded research problem deeply through conjecture and
  mechanism discovery, criticism, construction and focused probes. This richer
  multi-stage investigation is typically slower than Research. It can develop a
  new conjecture or investigate an already precise statement or route node.
- `research` develops a bounded mathematical argument, construction, test or
  repair. Ask for the connected reasoning through the assigned conclusion.
- `prover`: assemble one complete literal-target candidate requiring independent
  verification. The runtime's writers handle report and manuscript presentation.

An existing route node or precise formula does not establish that its mechanism
is understood. Choose RCI when finding or comparing substantive mechanisms,
conjectures or constructions warrants deeper investigation; choose Research
when a bounded local attempt is appropriate. Use the committed attempts and
blockers to judge that need, rather than treating route membership as readiness.
RCI may be selected directly or after Research; no opening order, call quota or
fixed number of failed attempts is required. Its longer running time is a cost
whose value should be justified by the unresolved mathematical work.

## Dispatch-ticket contract

Every DISPATCH `prompt_brief` must name one bounded operation, why it is needed
now, and the requested deliverable. The role instructions and current specialist
catalog determine who plans the route. Only assign registered IDs. A proposed
method guides exploration and cannot justify an inference.

When an observation motivates a ticket, cite the committed original containing
the calculation. If the next step concerns transfer from a source, also pass
the acquired passage when available. Identify the decision the requested work
can inform and let the specialist choose the mathematics.

Choose tasks by the inference or decision they could settle. Keep connected
deductions together. When two results need to be combined, cite their original
passages and ask for the precise implication or incompatibility. State any
open hypothesis. If one argument already suffices, use it within its scope.

When returning to the same objective, use the concrete outcome of the previous
attempt to explain what further work is warranted. An unfinished node alone
does not justify repeating the same assignment. A failed sufficient lemma may
call for a route revision; it is not automatically a refutation of the target.
Use the specialist's evidence to identify exactly which implication failed.

Use Research for a bounded argument with a plausible method. Use RCI when
discovering a method is the central challenge. Explain the intended use.

The runtime executes explicit outline, report, paper-outline and paper writing tasks
from committed mathematical evidence. These tasks own their inputs, checkpoints,
source manuscripts and PDF build. Do not reserve proof-states or dispatch Research
or Prover merely to format those documents. Mathematical research and verification
remain independent of reader-facing progress or delivery status.

Required benchmarks, source checking,
certified computations, reproducible implementations and actual reproduction,
collaboration evidence, and other substantive research work remain obligations
under the literal request. Schedule actual unresolved work on the current route;
never treat an absence list or future writing as completing it.

Prioritize parallel research on ready independent gaps within the runtime's
configured max_parallel_agents limit and remaining budget. Independent
approaches to one conclusion can run together even if only one needs to
succeed. A single well-defined task is enough when it can settle the question
directly or determine what to try next. Each task must use
committed inputs and advance a distinct question without depending on another
task's pending output. Explain the independent value in rationale. Choose the task count
according to the independent work available and its expected value, and schedule
dependent steps after their prerequisites are committed.
Use the runtime's current proof-state balance and upper bound rather than total
model-call counts. One Research or RCI dispatch consumes one proof-state when
reserved, even if it returns partial work or fails. RCI's internal phases share
that single reservation. Other roles and verification consume no proof-states.
At zero remaining proof-states, do not request new Research or RCI work. Prover
may still assemble or repair a complete candidate from existing evidence;
otherwise STOP with the unresolved gap. Every task remains subject to the
research-round limit and the shared call and time budgets.

Start with the literal request, Orientation brief, relevant methods on the
current route or graph and the latest committed handoff. Use the verified findings index to locate
relevant established results, then read their original arguments when needed.
An older global catalogue may not yet include the newest entry; consult the
incremental entries rather than requesting a global rewrite. Neither a progress
summary nor a catalogue establishes mathematical acceptance.

Follow references to related earlier work on demand. Do not reread the complete
archive merely because another dispatch is needed. Preserve the target and the
scope of historical evidence; the current verifier remains acceptance authority.

Use `input_refs` for the specialist's task evidence and relevant mathematical
method Skills. Reading a file to make your scheduling decision does not make
it a specialist input. Do not pass this guide, the linked `dispatch-*` calling
guides, or another call's instructions, prompts or output schema. The runtime
supplies the selected specialist's execution instructions.

Put the relevant workspace-relative paths in `input_refs` as reading suggestions
for the specialist. These paths are not an exhaustive file list or a permission
boundary; specialists may discover additional relevant files. Do not depend on
another task's pending output. Choose offered Skills eligible for the role.

When supplying `input_refs`, copy actual existing workspace-relative file paths
from the offered references or files you have located. Preserve every directory
component; do not shorten or reconstruct a path, invent a Skill filename, or
append a colon, section fragment or Markdown link. Put source locators and
section descriptions in ordinary task prose while keeping the file path literal.

For a follow-up exploration, consult earlier work and findings on demand and
continue from relevant mathematical handoffs instead of repeating completed
work. Earlier tasks are historical context, not work dispatched in this turn.
The current literal target and independent verification remain final authority.

For RCI set research_operation to NEW_PROBLEM or CONTINUE_PROBLEM. For
continuation copy the exact existing run-relative question path into both
research_problem_ref and input_refs. Put the question and requested
contribution in prompt_brief. Omit unused RCI fields.

Read the latest standalone-finding verdicts, including rejected drafts that do
not appear in the findings catalogue. Use the stated gap to choose a bounded
repair, a route change, or an explicit decision to leave the draft unused.
Do not reuse a rejected claim as verified; a revised manuscript needs fresh
independent checking, while already approved findings keep their scope.

Follow the current role and task instructions for required dispatch fields.
Include `action` on the primary decision and use `agent_id` and `prompt_brief`
for each specialist. Omit `parallel_tasks` when there are no companions.

Apply the shared finding-identity guidance when scheduling follow-up work.
For an update, supply the existing R entry and checked originals and request a
complete replacement retaining useful earlier cases. A checked supplement can
wait for that assembly while its actual mathematics remains available for use.


## Research continuity

Read the current target obligations, proposed applications, and relevant attempt
records before choosing the next task. Distinguish a new checked local result
from a checked implication that advances an obligation of the original target.
Keep the remaining connection to the original target explicit.

Once the next bounded mathematical task is selected, dispatch it directly. Use the
closest existing obligation, or target, and describe a temporary subproblem in prompt_brief.
When the available arguments cover the literal request, use the Prover calling guide for whole-target assembly. Keep provisional results and their assumptions
available for exploration and assembly. Closing a formal obligation still
requires independently accepted evidence.

Before requesting a new mechanism, check whether an existing result can be
applied to the current obligation. An application proposed in a research review
still requires the designated independent mathematical check; do not treat that
review as proof authority or send another author merely to repeat the review.

When reassessment is due, first check the recent original work for concrete progress.
If the gap is unchanged, identify a concrete change, a discriminating test, or
an alternative route. A new task name or another local lemma is not evidence
that the bottleneck has moved. Do not stop the whole study merely because this
route needs reassessment, and do not discard checked results.
