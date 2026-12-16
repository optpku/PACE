# User guide

[Home](../README.md) · [Configuration](configuration.md)

## Before you start

[Install PACE](installation.md) and choose [Codex CLI or a streaming Responses endpoint](configuration.md#responses-api). Run the examples from the repository root with the Python environment active. Replace `YOUR_MODEL` with an available model and choose a supported effort. The model examples use the default Codex login. For a custom endpoint, configure the environment and add `--provider responses` or `--provider codex-responses` to each **new** request.

[Choose a mode](#choose-a-mode) · [Check the result](#read-results) · [Resume](#resume-an-interrupted-turn) · [Continue](#continue-with-a-new-question) · [Write a report or paper](#write-a-report-or-paper)

## Write a problem

Use a UTF-8 Markdown or text file. State the mathematical objects, assumptions, quantifiers, and the exact conclusion. Explain whether you want a proof of a fixed statement or an exploration of a family of questions. Specify the allowed outcomes, such as a proof, counterexample, construction, or conditional result, and which refinements of the question are permitted. Include definitions, relevant source statements, known special cases, and any approaches or obstructions already identified. A PDF is not a direct `--problem` input; extract the relevant text first.

A self-contained starting point is [the parity example](../examples/quickstart/EVEN_SQUARE.md). The persistent problem directory is the place for follow-up materials and prior evidence. A reference to a local file should identify where the file can actually be read; `input_refs` in the implementation are reading suggestions, not permission boundaries.

## Choose a mode

| Goal | Use | How the budget works |
|---|---|---|
| Prove a fixed statement directly | `--mode proof` | One initial Survey. The first cycle writes a proof, later cycles revise it using review feedback. The default limit is five cycles. A `PASS` stops the loop. |
| Explore a conjecture, test a bound or search for a counterexample | `--mode research` | The Director can ask for a plan, dispatch a derivation or investigate a new mechanism. Each Research or Refined Conjecture Investigation (RCI) assignment reserves one proof state. |

`run` and `continue` choose a mode from the current question when you omit `--mode`. If a direct proof route is unclear, PACE chooses `research`. To keep the same mode for a **new** turn, pass it explicitly. `resume` always keeps the original mode.

`--max-proof-states` sets the cycle limit in proof mode and caps the assessed allocation in research mode. A state can involve multiple model calls. See [budget settings](configuration.md#command-line-settings) for call and time limits. Choose `--resource-variant standard` or `--resource-variant weak` separately to override the [prompt selection](configuration.md#packaged-resource-defaults).

## Start a new problem

Try the supplied proof problem without external retrieval. This still calls the model.

```bash
pace run --problem examples/quickstart/EVEN_SQUARE.md \
  --problem-id even-square --output outputs --mode proof \
  --model YOUR_MODEL --reasoning-effort high --web-search-mode off
```

This creates `outputs/even-square/` and starts `turn001`. For an open question, write `conjecture.md` and use a distinct problem ID.

```bash
pace run --problem conjecture.md --problem-id my-conjecture \
  --output outputs --mode research --model YOUR_MODEL --reasoning-effort high
```

This creates `outputs/my-conjecture/`. Substitute that path for `outputs/even-square` below when working on this study. Survey can retrieve sources by default. `--web-search-mode off` disables retrieval. This also disables the optional [theorem search service](configuration.md#retrieval-and-notation).

The terminal prints milestones, errors and artifact paths. Add `--json` for machine-readable events or `--profile` for timing information.

## Read results

```bash
pace problems --output outputs
pace problems --output outputs --json
```

In the problem directory, open the relevant turn's `work/turnNNN/final_report.json`. For the first example, the path is `outputs/even-square/work/turn001/final_report.json`.

| Question | Field to read |
|---|---|
| Did execution finish normally? | `run_status` describes execution. A successful process exit can still leave the mathematics open. |
| What did the reviewers accept? | `result` records the verdict. For `PASS`, check `answer_mode` and the proof and review records under `artifact_refs` to distinguish a proof from a permitted counterexample or other outcome. |
| Did that result cover the entire question? | Look for `result: PASS` together with `target_complete: true`. A permitted partial result can pass while `target_complete` is false. |
| Why did PACE take this route? | `execution_mode`, `mode_source` and `mode_reason` record the selection. `reason_code` explains the stop. |

Auditor and Kernel use model-based natural-language review. A failed candidate leaves the claim open unless there is a separate verified disproof. For example, a checked bound for a special case does not establish a bound for the full class.

Read `results/findings/results-library.md` for the goal, significant results,
their assumptions and any outstanding question. Open `manuscripts/catalog.md`
in that folder for the selected proofs and counterexamples. A new project
can have no reader edition until a substantial result is selected.

After a round or a parallel batch commits, the existing Reporter receives the
original problem, the current edition and newly checked material in a single
editorial request. A reduction can be valuable even when the larger proof
remains open. Reporter selects standalone results (`PUBLISH`), groups useful
complementary cases (`MERGE`), and omits routine steps and duplicates (`SKIP`).
Each grouped argument keeps its own hypotheses and text. No quota applies.
The runtime supplies the original texts and accepts only decisions for that batch.
An unchanged batch reuses all decisions, including omissions. If editing fails,
unaffected entries stay available and the pending edits can be retried at the
next update or at final delivery.

A numbered finding can appear as `R0001.md`. A significant local argument can appear in
a file named `L` followed by its short version identifier and `.md` only when its exact text, inputs and passing consultation agree and
the author round has been committed. This grants no new proof authority.
A verified final answer always appears under its own number or `answer.md`.
The bound final report determines whether this is a partial result, a proof
or a refutation. Editorial summaries are reading aids.

The private working catalogue in `work/state/findings/catalog.md` includes
active numbered results regardless of display. `work/state/findings-archive.md`
indexes the originals and reviews. `work/state/results-library.json` retains
editorial decisions separately. Research reports and papers are explicit tasks.

The core stores `orientation/`, `round1/`, `round2/` and `finalization/` directly
under each `work/turnNNN/`. RCI keeps original manuscripts in numbered
phase directories such as `rci/attempt_001/001_conjecture_explorer/candidate.md`
and `rci/attempt_001/004_mechanism_critic/review.md`. The round's research
handoff links the active question, latest evidence and committed phase files.
Web reader links point to those originals. PACE resumes from the saved phase checkpoints.

## Continue with a new question

Once a turn has ended, put the next question in `followup.md`. Specify what remains open and which assumptions must stay fixed.

```bash
pace continue --run-dir outputs/even-square --message followup.md \
  --mode research --model YOUR_MODEL --reasoning-effort high
```

After `turn001`, this starts `turn002` in the same directory. Findings remain available with their original scope. The new target gets its own verdict. To finish an interrupted step in `turn001`, use `resume` instead.

## Resume an interrupted turn

1. If retries are still running, wait for the [retry policy](configuration.md#retries-and-interruptions) to finish. Only one process can write to a problem directory. Check that the old process and its workers have stopped.
2. Fix the reported problem. For a custom endpoint, restore its URL and credentials in the launching environment.
3. Pass the original **problem directory** containing `work/` and `results/`.

```bash
pace resume --run-dir outputs/even-square
```

PACE restores the saved provider, model, effort, search settings, timeout and parallelism when available. It keeps the target, mode, prompt snapshot and proof-state limit. You can override execution settings such as `--max-parallel-agents`. `--mode`, `--resource-variant` and `--max-proof-states` are unavailable on `resume`. Changing provider, model or tools can prevent reuse of a partially completed model conversation. For an incompatible saved protocol, use the PACE version that created the turn.

| Where work stopped | What happens on resume |
|---|---|
| Proof revision, research assignment or review | PACE reuses committed steps. An unfinished model call may need to run again. |
| Parallel work | Completed handoffs and reserved states are retained. The pending work uses the saved checkpoint. |
| Selected writing request | An unfinished request takes priority. If mathematical work remains after that command returns, run `resume` again. See [PDF build states](#check-the-latest-paper-build). |
| Completed mathematical turn with no pending work | PACE returns the recorded outcome. Use `continue` to request further research. |

**End research deliberately.** At a saved Director decision boundary, `pace resume --run-dir outputs/my-conjecture --finalize` closes research with the available evidence. Finish pending work and reviews first. Closing the turn does not grant mathematical approval.

## Write a report or paper

Writing is optional in both modes. Choose either path below. The paper can use the saved evidence directly, without a report. A writing request cannot change the mathematical verdict.

Write a UTF-8 file named `writing-request.md` describing the intended audience, language, conclusions to cover and remaining gaps. Each command below starts a new writing task. Supply the desired provider, model and effort for each command if the defaults do not fit your setup.

### Markdown report

```bash
pace outline --run-dir outputs/even-square --message writing-request.md
pace report --run-dir outputs/even-square --outline results/outline.md
```

The outline is saved as `results/outline.md` and the report as `results/research_report.md`.

### LaTeX paper and PDF

Prepare the [PDF tools](installation.md#paper-pdf-tools) and run `pace doctor --pdf` to check compilation locally.

```bash
pace paper-outline --run-dir outputs/even-square --message writing-request.md
pace paper --run-dir outputs/even-square --outline results/paper_outline.md
```

For both paths, `--message` and `--requirements` take files from your shell. Relative `--outline` paths start at the problem directory. A current PACE outline carries the original request. For a standalone outline, pass `--message` too. Use `--requirements FILE` for additional instructions. Starting a new outline preserves the last delivered document.

### Check the latest paper build

Inspect `paper_build` and `paper_source` in the command output. The source and PDF have separate delivery states. PACE uses `latexmk` with XeLaTeX and records diagnostics in the attempt's `build.json` and `build.log`.

| Latest attempt | What to do |
|---|---|
| `COMPLETE` | Open `results/paper/main.pdf` and `results/paper/main.tex`. Check the build diagnostics for citation or reference warnings. |
| Interrupted while writing or building, with a pending request | Run `pace resume --run-dir outputs/even-square`. A saved, accepted source can be built without asking the author to write it again. |
| `UNAVAILABLE` or `FAILED` | This build has ended. Check the toolchain or LaTeX errors. `resume` returns to the mathematical task. To compile the same draft locally, copy the attempt's source directory and run `latexmk -norc -xelatex -no-shell-escape main.tex` in the copy. A new `pace paper` request can call the author again. |

A failed revision can leave the **previous** successful bundle in `results/paper/`. Use the latest attempt under `work/turnNNN/finalization/papers/paper/attempt-NNNN/paper/` for its source and logs. A local build in a copy leaves PACE's recorded status unchanged.

## Run a batch

The batch templates reuse the same parity input as the quickstart. Copy the configuration before changing local settings:

```bash
cp examples/quickstart/config.example.json examples/quickstart/config.local.json
python scripts/run_batch.py --suite-profile examples/quickstart/suite.json --check
python scripts/run_batch.py --suite-profile examples/quickstart/suite.json --dry-run
```

`--check` validates configuration and executable/credential presence, not network connectivity or model access. `--dry-run` shows the planned commands without inference. Inspect the selected problem IDs, model, output paths, and parallelism. Then run:

```bash
python scripts/run_batch.py --suite-profile examples/quickstart/suite.json --ids EVEN_SQUARE
```

This last command makes model calls. Relative paths in the config resolve from the config file's directory. The supplied template selects `EVEN_SQUARE` and places its workspace under `examples/quickstart/outputs/EVEN_SQUARE/`. It runs one problem at a time, resumes unfinished research, recoverable operational failures, and selected unfinished writing tasks when possible, and skips completed core tasks. For your own suite, update the input paths, ID pattern and selection in copies of the templates. See `--help` for `--limit`, `--parallel`, `--no-resume`, and progress controls.

Interrupting a batch stops its active process trees and cancels queued problems.
If a selected writing task remains unfinished, the batch records
`status=writing_incomplete` separately from the mathematical `result`. Correct
the writing/build problem and resume the saved task. Web presentation state is
not used to decide whether a core run should repeat.

For an existing runner artifact directory, `pace postmortem --batch-dir PATH --inactive` writes a local `_runner_summary.json`; use `--active` when an external runner is still active. This is a diagnostic rescan, not a new proof or an independent verifier. For the current problem-workspace layout, use the result-summary script below.

## Summarize recorded results

```bash
python scripts/summarize_results.py --runs-dir outputs --output exports/summary
```

The destination must be a new directory outside the source directories. This command reads the current turn of each immediate child problem directory and writes factual `summary.json` and `README.md` without model calls or source changes. Preserve the original workspace for recovery. Reader-view exports, file-link conversion and download packaging belong to the external Web application.

An RCI assignment states the fixed question, the one gap to address and its return condition. Continuing an unchanged question enters exploration directly. A bounded attempt can return `HANDOFF` with its original work and unresolved gap; this is distinct from a mathematical rejection.


## Research memory and task context

In new standard research turns, Director can propose a method and assign
its premises in one decision. Each ticket names the claims it investigates.
The default is `target`. A question has one statement in `questions/`.
Reuse its ID across methods. Give a changed statement a new ID. The assignment
records the selected claims, inputs and review scope in `assignment/context.json`.
Resume checks the bound sources. Earlier Planner turns use their saved protocols.

In new weak research turns, Planner records formal dependencies through its
route submission. Authors can post findings, objections and replies on an
existing obligation. Director, Planner and Prover can read these posts.
Use `search_memory(kind="graph", focus="target")` to inspect the current work.
Each group in `one_of_all_required` lists premises needed together. Different
groups are alternatives. Follow `used_by` to find the affected conclusions.

For both variants, parallel assignments from one decision count once when
assessing repeated work. After two decisions revisit the same open claim
without fresh usable evidence, Director receives a suggestion to check its
downstream use and compare weaker premises. This never forces a dispatch.

In standard research, a claim is a node. Each method explains how a group of premises jointly
implies the claim. Methods can share premises or offer different proofs.
Director, Research and the RCI conjecture and mechanism explorers can publish
while peers are working. Prover can consult the graph. Reviewers, critics and
blind probes receive no graph tools. Responses and the native Codex bridge
expose the same operations.

```python
route = share_research(about="target", text="Split by orbit type and sum the two bounds",
                       premises=[{"statement": "Uniform bound for isolated orbits"},
                                 {"statement": "Uniform bound for the remaining orbits"}])
bound = route["premises"][0]
page = search_memory(kind="graph", focus=bound)
question = share_research(about=route["id"], text="Do both bounds use the same parameters?",
                          challenge=True)
updates = search_memory(kind="graph", focus=bound, after=page["cursor"])
```

These examples describe model tools. Use a returned claim ID in `obligation_ids`
or reuse it in another method. Omit `premises` to post a finding. Supply a
`statement` to create a narrower question, or `reply_to` for a response to a
finding on the same subject. Focus a query on a claim, method or `*`. The `used_by` field lists every method using the claim and its conclusion.
A question raised in a finding becomes a premise only when a method uses it.

Posts appear as peers work. Each committed handoff adds one entry to
`recent_attempts`, even if the author never posted. The entry links the assigned
task, original, reported outcome and any obstacle or reopening condition.
The `reported_by` field distinguishes author assessments, Reporter summaries,
runtime notices and whole-candidate reviews. Historical receipts may identify
the previous host workflow. Delivery alone grants no mathematical credit.
Manuscript checks describe the original. Application checks name a claim, argument and premises.
Only independent verification can establish a use. Whole-target coverage
is determined separately by the Auditor and Kernel.

Use `next_offset` to finish a page sequence before advancing the cursor.
Use `after` for new posts, handoffs and application reviews on that focus.
Omit it to see current evidence holds and manuscript checks. Resume reuses
prior tool replies and rebuilds attempts from the same committed receipts.
An objection highlights the affected inference and leaves independent methods
available.

Required reading and on-demand archives have separate lists, but both grant
read-only access through the compatible API's file tools. The Director can follow
the problem and memory indexes; task roles use their saved archive lists.
The private catalogue resolves findings to their exact originals and reviews across turns. An
arbitrary link in a manuscript does not grant additional access, and blind probes
retain only their supplied statement and permitted assumptions.

`memory/research_index.json` links target obligations, scoped attempts, proposed
applications and independent reviews. It is a rebuildable search index, never a
substitute for the source proof. A checked local theorem and its applicability
to the current obligation are separate. Application reviews may accept a use
without creating another result number. Director can dispatch a known
derivation to Research or a new mechanism to RCI.
Director can start again from the original goal, weaken an intermediate
requirement or continue a method with new evidence.

For `standard`, an auxiliary lemma can be used provisionally in the next
proof. The runtime queues applications for open target requirements,
or for assigned obligations in a specific `REASSESS` dispatch. Other proposed
uses remain in the original handoff. In new standard research turns, request an
immediate manuscript check when a route decision depends on the claim, another
step needs independent authorization to reuse it, or the user requested review.
Other intermediate results remain available in the original for later work.
The Auditor focuses on coverage and can return a documented structural failure
to the author. The Kernel then checks the revised candidate before acceptance.
On new standard turns its mathematical receipt contains the verdict, a short
reason (`summary`) and the relevant passage (`proof_location`). A PASS also
requires explicit publication eligibility and a findings action. The runtime uses
a failed judgment directly for repair. Method cards and historical sources
are available on demand. A separate reusable lemma requires its own scoped
authorization. If publication fields are missing or an UPDATE references an
unknown finding, a correction uses the saved mathematical judgment and repairs
only the affected controls. The runtime drops malformed optional lemma exports
while retaining the valid verdict and any independently authorized exports.

For `weak`, Reporter reads each handoff with the assigned route and original
inputs. The runtime restores the branch, obligation IDs and application IDs
from the assignment and receipt. Complete auxiliary results and proposed uses keep their detailed
independent checks. The verifier reads the original and supporting evidence and
judges each use under its own premises. Auditor and Kernel both review the
whole candidate after a completed audit, including an audit that finds a gap.
Both variants reuse the decisions already completed for the same bound scope.

RCI sends a finished mechanism for independent review with `SUBMIT_MECHANISM`; a proposal that
still needs mathematical feedback goes to Critic. Prover hands over one candidate with a
dependency manifest pinned at dispatch. A later catalogue update preserves the selected original and verification receipt on resume. Auditor classifies its target coverage as complete, permitted
partial, or insufficient. Kernel independently decides mathematical validity and publication.

After rejecting a proof on mathematical grounds, the Kernel can compare the
next revision with its prior objection in the ordinary verification call.
`repair_progress.json` records the Kernel's `blocker_comparison` and reason.
`SAME` indicates the same unsupported inference. `DIFFERENT` marks a different
first gap and leaves the fate of the earlier issue open. `RESOLVED` explicitly
confirms the previous issue was addressed on a passing proof. `UNCERTAIN`
records an inconclusive comparison. Missing or incompatible evidence leaves
the comparison empty. This advice cannot change the acceptance decision,
the audited scope or permission to reuse a result.

In standard research the Director chooses methods and decides when to revisit a
claim. The runtime schedules the chosen tasks, enforces budgets and restores
checkpoints. Host checks are read-only Python functions. They validate handoffs,
graph references and verification bindings without calling a model or writing
state. The graph stores the results and attaches later checks to the same
attempt. Exploratory methods can refer back to earlier claims. A cycle in the
premises of a proof cannot authorize its use.

Each completed Research, Prover or RCI handoff produces `roundN/progress.md` and
`roundN/research_delta.json`. In standard research, a Research or RCI author can identify
a scoped local result (`LOCAL_RESULT`) or a method obstruction (`METHOD_OBSTRUCTION`)
with a structured assessment bound to its original. A blocked author can give
`reopen_condition` explicitly. The runtime records a clear assessment without
a model call. In new standard research turns Reporter reads an unannotated
original, identifies the result or obstacle under its actual assumptions and
supplies a reopening condition only when documented. Reporter also interprets
joint submissions. If the documents establish only delivery, the outcome is
`MANUSCRIPT_DELIVERED`. Requested reviews remain pending. A label in prose
does not count as evidence. Old `decision/v5` turns keep the direct delivery
record for an unannotated single original.
On a work order, Director can specify the exact obligation and premise files for an independent check in `review_uses`. With a unique original, the runtime queues that check, including a self-contained use with an explicit empty premise list. Reporter identifies the original or dependencies when their correspondence is unclear. Whole candidates go through Auditor and Kernel first. Reporter does not write proofs, retrieve sources,
or authorize acceptance. Intermediate derivations can inform the next task as
provisional evidence. Reporter identifies any manuscript that needs independent
review now and any established application to an eligible obligation. The finding verifier
reads the original and its direct evidence, gives a separate verdict for each
proposed use, and returns concise reasons. The research graph records exact versions and
projects the readable review for a compact receipt. A cited current finding is resolved to its original
and review. A task that received an earlier snapshot keeps that version. For
a standard-mode check with an authorized, version-bound verdict with a checked statement, the verifier
receives the statement and conditions directly and can open the evidence on demand. If a joint review finishes
the applications but the manuscript check is interrupted, a manuscript-only
retry uses its saved evidence and preserves the application decisions. RCI
subphases do not each call Reporter. In turns with Planner, it writes `route_relations.json`
for dependency changes. In a local revision it can declare
`relations_unchanged` in the patch so the runtime records an empty change.
In new standard research turns, a scoped application brings its original argument
and verdict into the next Research task. Earlier premises, the full review and
related Critic derivations remain available on demand. A reassessment includes
the underlying evidence again. RCI can hand back the original mechanism,
closure argument or a single new manuscript directly. A Mechanism Critic handoff
records the next step and decisive reason. New calculations or counterexamples
remain available to later authors by reference. Independent review uses the
author's submitted argument.

For a local improvement of one independently accepted original, Director can
assign Research a `STRENGTHEN` task. Its single `change_refs` entry fixes the
exact base version. Research writes the new claim, changed conditions and proof
of the bridge to that base. The verifier independently judges the addendum and
each proposed use, with the base and its receipt available on demand. Research can
also submit just the inference connecting several checked originals. A local
review runs without a separate whole-target Auditor. Its receipt can guide the
next assignment immediately, even when the catalogue entry stays at its current
version. Standalone reuse needs explicit authorization.

After a whole review, an interim Prover assignment uses `REASSESS`. The Director
identifies the new whole-target scope question in its rationale and cites the
changed evidence in `change_refs`. First assemblies and explicit scope
reassessments receive a separate Auditor review. For a final assembly within
the same coverage, use `CONTINUE`. The Kernel compares the new manuscript
with the earlier audited original and judges the new mathematics. If coverage
changes or is uncertain, the Kernel sends the disputed requirement to the
Auditor before completing mathematical verification. When an approach fails,
Director compares a concrete repair with a different mechanism or another open
part of the original question; previously reviewed lemmas retain their scope.
Survey does not trigger this progress call.
Proof mode also reports after each Prover handoff, before independent verification.
Its progress receipt leaves applications empty: the existing whole-proof verifier
checks the candidate, so no unused application-review queue is created.
This short task is separate from explicit long-report and paper writing.

When Reporter is called, `reporter_request.json` freezes its input references and versions;
`reporter_result.json` saves the accepted receipt before projections are written.
If Reporter is interrupted, resume keeps the completed author and finishes only
the missing reporting step. Missing progress projections and the derived memory index are restored on resume,
including completed turns, without a model call. Changed original evidence, the bound target or an obligation statement is reported
as a version conflict. Navigation snapshots cannot serve as mathematical premises. Parallel tasks have separate receipts; only their parent
updates shared memory. `memory/README.md` links the latest task progress.

Use the original PACE version to resume a turn with a retired research handoff protocol. Current standard research accepts Reporter nominations from the assigned mathematical manuscripts. Control files and Critic notes can never be nominated for independent review.

In turns with Planner, that specialist can mark an unused route obligation `DEFERRED` or `SUPERSEDED`, with its reason in the route manuscript. This does not retract historical evidence. Splitting a task retains its ancestor obligations for obstacle lookup and reassessment; local progress alone does not close the parent target.
