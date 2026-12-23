# Configuration

[Home](../README.md) · [User guide](user-guide.md) · [Modes and budgets](#command-line-settings) · [Retries](#retries-and-interruptions) · [Responses API](#responses-api) · [Writing](#writing-tasks)

## Command-line settings

| Option | Default | Meaning |
|---|---|---|
| `--provider` | `codex` | `codex`, `newapi`, `llmmelon` use Codex CLI. Use `responses` for direct streaming or `codex-responses` for Codex CLI with a custom API. |
| `--model` | `gpt-5.6-sol` | Choose a model exposed by your provider. Writing commands set their own defaults. |
| `--reasoning-effort` | `xhigh` for new mathematical tasks | Use a supported value. `none` omits explicit effort and disables reasoning summaries. |
| `--resource-variant` | model/effort lookup | `standard` or `weak`; explicit selection overrides the lookup on a new turn. |
| `--mode` | omitted | `proof` for direct proving or `research` for exploration. Omit the option for selection on `run` or `continue`. `resume` keeps the saved mode. |
| `--max-calls` / `--max-seconds` | unset | Soft total-call / cumulative active-time research budget, checked at dispatch boundaries; terminal delivery is separate. |
| `--max-proof-states` | 5 in proof, assessed in research | Proof cycles in `proof`, or a cap on the allocation for `research`. |
| `--max-rounds` | unset | Upper bound on research dispatch rounds in one turn. Resume keeps the saved limit. |
| `--max-parallel-agents` | `3` | Maximum concurrent specialist tasks in one run. Director autonomously chooses which independent tasks to run together, within this limit and the remaining budget. Dependent work follows its prerequisites, and results receive independent verification. `resume` inherits the saved value or accepts an explicit override. |
| `--web-search-mode` | `on` | Allow Survey retrieval. The optional [theorem search service](#retrieval-and-notation) also requires a configured endpoint. `off` disables external retrieval. Model calls still use the network. |
| `--web-search-model` | primary model | Model for source-search calls. |
| `--web-search-reasoning-effort` | primary effort | Effort for source-search calls. |
| `--timeout-seconds` | `7200` | Shared timeout in seconds for core, Director, Survey, verifier, and writing calls. |
| `--rci-exploration-seconds` | unset | Optional allowance for the initial Conjecture Explorer on each new question in standard research. For example, `1200` gives it 20 minutes. The turn saves this setting for resume. When the allowance expires, the Director receives any completed lead as research context. Later mechanism development and independent review use their usual budgets. |
| `--output` | `outputs` | Root for new problem workspaces. |
| `--json` / `--profile` | off | Machine event output / timing records. |

### Mode selection and budgets

PACE saves the selected mode and target before allocating the budget. A fixed statement suitable for direct proving can use `proof`. Exploration or uncertainty leads to `research`. An invalid selection or service failure pauses setup. In batch configuration, omit `pipeline.mode` or use `null` for automatic selection. There is no `--mode auto` option.

- **Proof.** After a brief and one initial Survey, each cycle writes or revises one complete candidate and submits it for independent review. PACE stops at `PASS` or the saved loop limit. A proof turn skips the research budget assessment.
- **Research.** Difficulty and dependency estimates determine the initial allocation. Each Research or RCI dispatch reserves one state, including partial or failed attempts. RCI phases and recovery share that reservation. Planning, surveys, Prover assembly and repair, review and reporting consume no proof states. At zero states the Prover may still assemble existing evidence, subject to the remaining round, call and time limits. See [final assembly](#final-assembly).
- **Cost.** A state can span multiple model calls. State and concurrency limits alone cannot cap spending. Writing requests have a separate execution budget. Director calls use low reasoning effort unless the configured effort is `none`.

`resume` restores saved execution settings for the selected mathematical turn or writing request. Explicit execution options take precedence. With the same provider, dedicated Survey overrides are retained and inherited values follow the primary model and effort. Keep credentials available in the environment. See [recovery](user-guide.md#resume-an-interrupted-turn) for what can change.

Continued RCI work requires an exact existing question file from the dispatch's
input list. The Director may correct this reference once before dispatch; the
correction cannot change the action, inputs or mathematical task. Invalid
references remain diagnostics rather than reaching a specialist as file paths.

## Packaged resource defaults

These are project guidance choices, not an availability or performance claim:

| Model | Effort | Variant |
|---|---|---|
| `gpt-5.5` | `medium`, `high`, `xhigh` | `standard` |
| `gpt-5.6-sol` | `high`, `xhigh` | `standard` |
| `gpt-6.1-sol` | `medium`, `high`, `xhigh` | `standard` |
| `deepseek-v4-flash` | `none` | `weak` |
| Any unlisted exact pair | any | `weak` |

`weak` supplies more detailed role prompts. It is a resource bundle name, not an automatic measurement of a model's ability. New `standard` turns defer ordinary auxiliary applications and use a coverage-first Auditor. A documented structural failure can return a candidate for repair before Kernel review. A successful candidate always needs independent Kernel approval. `weak` keeps detailed manuscript and applicability checks and both whole-candidate reviews after a completed audit. Both variants use one [shared method library](../src/resources/skills/README.md), including the same mathematical checks and examples. Each run snapshots its selected prompts and the shared Skills under the turn's `resources/` directory. Both prompt variants and the full library ship in the wheel; resume keeps the saved snapshot.

On new `standard` turns the initial target extraction also supplies the short brief
and, for research, the budget assessment. Recovery can finish a missing part
from the committed target. Director normally sees the affected obligations and
latest handoffs; target stagnation or final assembly opens the wider dependency
view. Every mathematical handoff has a progress receipt. Standard research
records a single Research manuscript directly. A commissioned use with known premises and one matching original goes directly to independent review. Reporter resolves unclear matches between uses, originals and premises. Whole candidates go directly to Auditor and Kernel. A Mechanism Critic can return a specific local gap directly
to its author. When the next task is clear or the same local repair recurs, the Critic hands
the result back to Director. Conjecture Explorer handles an unresolved route
choice. The Explorer can send a self-contained mechanism directly to independent review. The same original serves as the handoff.
Critic derivations remain available as research leads to the next author. Each requested application still receives its own verdict.

Director and general research roles receive a compact Skill index and read the relevant entry and supporting material for their task. RCI loads methods for its specific phase; statement-only probes do not receive the general index or investigation history. Manuscript roles load the writing guides, while Auditor/Kernel retain independent verification prompts. Skills guide the mathematical work and do not grant a PASS.

## Authentication and custom providers

The simplest setup uses an already authenticated `codex` executable. The batch template has `authentication_mode: "existing_codex_login"` and empty API fields. `provider` does not configure an endpoint by itself.

PACE isolates each role call from personal Codex context: it reuses authentication while ignoring user configuration and disabling global memories, personal plugins, Apps, hooks, automatic subagents and standalone user Skills. Ordinary roles receive fixed instructions in a PACE-owned `AGENTS.md`; each task supplies its current inputs, outputs and budgets separately. The Director resumes its native session within the same turn, while specialists start fresh sessions. RCI phases retain their invocation-scoped environments. The Responses transport includes the same fixed role instructions in its system message. Writing roles use their request's selected resource snapshot.

Settings apply only to the child process; no personal configuration files are edited. Use a recent Codex CLI supporting `codex exec --ignore-user-config`; `pace doctor` checks this locally. Supply the endpoint through the [Responses API settings](#responses-api) or the batch configuration below.

For a custom Responses-compatible service, copy `examples/quickstart/config.example.json` to the ignored `examples/quickstart/config.local.json`, then edit it:

- Set `codex.authentication_mode` to `api_key`.
- Set `codex.base_url`, `codex.api_key`, and a provider-supported `codex.model`/`reasoning_effort`.
- Set `codex.cli_path` to the real Codex executable and leave `codex.wire_api` as `responses`.
- Set `codex.provider_name` and `codex.requires_openai_auth` according to that service's Codex configuration.
- Set `pipeline.provider` as appropriate; the runner passes the connection settings through `scripts/codex_wrapper.sh`.

The wrapper uses `NL_PROOF_CODEX_API_KEY` in the child environment, not a literal key in the command arguments. Custom provider mode does not fall back to an unrelated existing login. No credentials belong in `config.example.json` or published snapshots.

Structured receipts still require the assigned JSON schema and routing action.
If an otherwise complete JSON response uses an unsupported escape inside a
string, PACE can preserve that backslash literally and revalidate the entire
object. The original response is retained, with a separate normalized copy and
recorded character offsets. It does not guess JSON structure, change actions or
reinterpret valid escapes; other malformed receipts use the bounded model
correction. This is an encoding correction, independent of network retries.

If Codex reports a code-mode tool-host negotiation timeout and produces no
usable receipt, PACE retries it within the existing transport retry limit.
A valid receipt remains usable and retains the tool-host warning. RCI checks
each phase's routing fields and required artifacts before committing its
checkpoint. A single receipt correction may fix missing control fields while
preserving valid decisions and original mathematical files.

The transport supports these environment variables:

| Variable | Purpose |
|---|---|
| `CODEX_CLI_PATH` | Executable used by PACE. The batch runner supplies its wrapper path. |
| `NL_PROOF_REAL_CODEX` | Real CLI executable used by the wrapper. |
| `NL_PROOF_CODEX_AUTH_MODE` | `existing_codex_login` or `api_key`. |
| `NL_PROOF_CODEX_BASE_URL`, `NL_PROOF_CODEX_API_KEY` | Custom provider endpoint and credential. |
| `NL_PROOF_CODEX_PROVIDER_NAME`, `NL_PROOF_CODEX_WIRE_API`, `NL_PROOF_CODEX_REQUIRES_OPENAI_AUTH` | Wrapper provider settings. |
| `NL_PROOF_CLI_TIMEOUT_SECONDS`, `NL_PROOF_CLI_MAX_RETRIES` | Transport timeout/retry overrides; retry count excludes the initial attempt. |

The batch runner sets these from its JSON config. For ordinary CLI use, shell variables must be exported explicitly; `.env` is not loaded automatically.

## Retries and interruptions

The provider determines where retries happen. Counts exclude the initial request. A warning can appear while a call is still running. Wait for it to finish before starting a second process.

| Connection | Automatic recovery | Controls |
|---|---|---|
| Direct streaming (`responses`) | Up to 12 retries by default for one request. Transient network errors and HTTP 408, 429, 500, 502, 503 and 504 qualify. | `PACE_RESPONSES_MAX_RETRIES` accepts 0–20. All attempts share the request and role deadlines. |
| Codex CLI (including `codex-responses`) | PACE configures Codex for 8 request retries and 20 stream retries. If the CLI returns a retryable failure, PACE allows up to 2 additional CLI attempts. | `NL_PROOF_CLI_MAX_RETRIES` can lower the outer limit to 1 or 0. Changing it leaves native CLI recovery in place. |

PACE uses exponential backoff with jitter for direct retries and outer CLI retries, starting around 5 seconds and capped at 60 seconds. Separate retry limits apply at different layers. Setting one to zero affects only that layer.

`PACE_RESPONSES_MAX_CONCURRENT_REQUESTS` sets a shared request limit for processes using
the same API host and credential. The limit is retained in the local admission
cache for later resumes. Set it to `0` to disable admission control. Requests
wait for a slot before opening their HTTP connection and release it after the
response, including a streamed response. Process exit also releases its slots.
`PACE_RESPONSES_ADMISSION_DIR` selects the shared cache directory.

**Direct connection check.** After three consecutive transient transport failures, PACE sends a short probe to the same endpoint and model if another retry is available. The probe can incur a model call. A permanent probe error or expired deadline pauses the role. A transient probe error leaves the next full request within the same retry budget. A resumed conversation may start with a probe. Each HTTP attempt records an ID, elapsed time and failure details in `events.jsonl`, including the server request ID when available.

**When a run stops.** Fix credentials or configuration errors before trying again. An expired role deadline ends the call. After a retry limit, failed probe or interruption, inspect the diagnostic and [resume in the original problem directory](user-guide.md#resume-an-interrupted-turn). Committed steps and reserved proof states remain available. Retrying an unfinished call can incur additional usage.

| CLI outcome | Meaning |
|---|---|
| `0` | Normal completion of the command. Read `result` and `target_complete` for mathematics, or `paper_build` for a PDF. |
| `2` | A command or operational error. Check the diagnostic before resuming a saved task. |
| `130` | Ctrl-C interrupted the process. PACE stops the workers it owns for this run and preserves completed work. |

## Final assembly

The Director receives separate live counts for proof states and research rounds.
An unset round cap does not exhaust the budget. The Host checks a budget-based
stop against those counts; a false budget stop triggers one correction of the
scheduling decision. If that correction fails, the scheduling checkpoint
remains resumable. An early stop for lack of an actionable task must state why.
An unaffordable dispatch enters the same correction path before a task is
reserved. With two research rounds left, dispatch new Research or RCI work
alone. When proof-state credits reach zero or the last research round is
available, the Host dispatches one final Prover if the current evidence still
needs assembly. Prover writes a self-contained Markdown manuscript against the
original target and records any remaining gaps. Auditor and Kernel check that
manuscript independently. The terminal report links the draft and its verdict
even if the proof remains open. Assembly counts toward the configured round cap,
and its dispatch remains subject to the call and time limits.

## Writing tasks

`outline` and `report` produce a Markdown report. `paper-outline` and `paper` produce a separate LaTeX manuscript and attempt a PDF build. These commands start explicit requests with their own execution settings and save the instructions, resources and selected outline version. See [writing commands and paths](user-guide.md#write-a-report-or-paper).

`resume` prioritizes the selected unfinished writing request. Once that task has finished, another `resume` selects the mathematical checkpoint. A recorded `FAILED` or `UNAVAILABLE` PDF build ends that attempt. See [build states](user-guide.md#check-the-latest-paper-build) before starting a new request. Writing, PDF compilation and Web downloads leave the mathematical verdict unchanged.

## ReasAtlas source retrieval

ReasAtlas is optional. PACE ships the Survey adapter only. To enable it for
future runs, install a trusted copy of the separately distributed Skill at
`~/.config/pace/skills/reasatlas-query/`. The directory must directly contain
`SKILL.md` and `scripts/query.py`. Use regular files for the supporting Markdown,
JSON, Python and YAML resources. To use another installation, set this override.

```bash
export PACE_REASATLAS_SKILL_DIR="/absolute/path/to/reasatlas-query"
```

With `--web-search-mode on`, a new turn snapshots the Skill. Only Survey gets
`query_reasatlas`, through the same host adapter for Codex and Responses.
Survey uses public mathematical keywords within the user's source limits,
then checks relevant records at the returned release or snapshot. PACE saves
the full JSON under the Survey's `sources/web_cache/reasatlas/`. Check the
tool calls there against `source_manifest.json` to see which records were cited.
Hits are leads. Empty results and service errors do not establish absence.

Set `PACE_REASATLAS_SKILL_DIR=""` to skip this integration while keeping other
Survey tools. With no Skill, Survey can still use other permitted sources.
`--web-search-mode off` disables Survey retrieval. Offline turns and separate
writing tasks omit the Skill.

`resume` keeps the original resources. The host runs only the installed client
and only when it matches the turn's copy. Keep that version available for
unfinished work. Run snapshots can contain separately licensed software.
Keep them private unless you have permission to redistribute it. Web reader
exports omit resource snapshots.

## Paper style

Paper writing snapshots the bundled `neurips_2026.sty` and uses its preprint mode. The source copies that style unchanged and omits a checklist and submission questionnaire.

`latexmk -xelatex` builds the saved source and runs the bibliography tools when needed. Chinese prose uses ctex and installed Fandol fonts. `pace doctor --pdf` checks the installed toolchain without model inference. Independent verifiers determine mathematical acceptance.

## Recovery and task scheduling

Partial outputs and original stderr are retained. The host restores protected inputs before accepting a result. See [retry settings and exit codes](#retries-and-interruptions).

Research, proof and writing have their own saved tasks. Runtime events contain factual identities, status and output references. The Web application reads these records to create user updates and reports; a presentation failure does not change the mathematical verdict or repeat completed work.

RCI checks the existing call/time budget before every new subphase and reserves at most 64 distinct new phase slots per dispatch. Recovery reuses committed phases. Mechanism Explorer starts a continued question with its original statement. A new conjecture is authored and independently reviewed before it becomes the active question.

RCI receipts carry only routing fields and artifact references. Review/change Markdown holds mathematical content. One receipt correction can fix missing controls without creating missing mathematics. A handoff returns original work and the remaining gap to the Director. A local advance can go to independent finding verification.

Scope-review reuse compares the actual question, target, review rules, recorded dependencies and objections. New or changed relevant evidence triggers a fresh review. Reuse is search context and does not authorize a final proof verdict.

Host-assigned mechanism identities and deduplication task identities are bound at receipt acceptance. Coverage selects promoted mechanisms, and deduplication returns the assigned tasks with valid predecessor references. A completed task saves its artifact and checkpoint before success is published. Ordinary recovery preserves that commit when later bookkeeping or external presentation is interrupted.


## Responses API

Both providers use `PACE_API_BASE_URL` (the API base, typically ending in `/v1`) and
`PACE_API_KEY` from the launching environment. Export the key securely.
Supply the base without credentials, a query string, fragment or `/responses` suffix. The service must support streaming `POST /responses` and function calls. See the [retry limits](#retries-and-interruptions) for each connection.

| Provider | Execution |
|---|---|
| `responses` | PACE handles streaming SSE events and dispatches scoped tools locally. |
| `codex-responses` | Codex CLI uses the supplied base URL and environment key. Personal login fallback and WebSockets are disabled for this provider. |

```bash
pace run --provider responses --model YOUR_MODEL --reasoning-effort xhigh \
  --mode proof --problem examples/quickstart/EVEN_SQUARE.md \
  --problem-id api-smoke --output outputs --web-search-mode off
```

For the CLI route, replace the provider with `codex-responses`. For batch runs,
set `pipeline.provider` to the same selection and `codex.authentication_mode`
to `api_key`. Set the base URL, key, model, effort and real CLI path in the
local configuration. Keep secrets out of tracked files. The batch wrapper remains
available for the other CLI providers. Independent CLI roles use a separate
file view enforced by macOS sandbox profiles or Linux Landlock.

When resuming pre-migration work, select `pace resume --run-dir RUN_DIR --provider responses`.
Old provider names are rejected. An interrupted direct conversation can continue
when its original task, role, inputs, model, effort, endpoint and file-tool
contract match. The two providers have separate native conversation formats.

### Direct execution

`PACE_RESPONSES_ROLE_TIMEOUT_SECONDS` can give a tool-using Responses role a
longer total allowance, while `--timeout-seconds` still bounds each completion
request, including its admission wait and retries. With no override, both
limits retain the configured call timeout. For example, `21600` permits a
six-hour research role with `--timeout-seconds 7200`. An explicit per-call
research allowance remains the smaller hard cap, and nested consultations
cannot outlive their author. Both deadlines preserve the conversation for
resume. The runtime logs whether the request or role deadline expired and
asks the role to save a scoped handoff in the last ten percent (at most ten
minutes) of its allowance. This notice does not grant mathematical acceptance.
The role override is recorded in each call's `capabilities.json`; supply the
same environment setting on resume.

PACE sends `stream=true` and `store=false` and replays local history including
encrypted reasoning items when supplied. Replay omits the output-only
`synthetic` message marker added by some gateways. The original journal retains
that marker, text, message phases and tool receipts for resume and inspection.
Tool calls take effect only after
`response.completed`. A broken stream can retry without replaying completed
tools. The local journal is `chat.json`. Server retention depends on the provider.
If an HTTP 200 stream ends with `response.failed` or `error`, PACE retries
transient failures and unclassified failures with a missing or unknown code
within the same request budget. Explicit invalid requests, permission errors,
content filtering and `response.incomplete` end the call.
Failure events retain the error fields without copying generated output or
encrypted reasoning. Completed tool calls stay in the local journal on retry.
The effort `none` omits explicit reasoning effort. The Host still checks final
receipts and independent mathematical reviews.

On macOS, the `math` extra enables `run_python` with SymPy and mpmath for
Research, whole-proof writing, the RCI exploration and refutation phases,
Finding Verifier, Auditor and Kernel. Each experiment runs in a fresh process
without workspace access, network or shell. The default timeout is 15 seconds,
with a 30-second ceiling and a 24,000-byte output limit. The tool is unavailable
when the platform or packages do not support this execution path. Experiments
are provisional evidence. Only Survey may use `fetch_url`.

`search_memory` navigates committed findings, obligations, attempts and
verification progress in permitted research roles. Follow the source and
receipt for the exact checked scope. Blind probes and independent reviewers have no memory search. In new standard
research turns the two RCI explorers can query shared mathematics while their
file access stays restricted to declared inputs. Checked premises are revalidated
transitively when reused. Alternative premise groups retain their original
meaning. Only the checked premises explicitly recorded during review form dependency edges.

### Research scheduling and independent feedback

Before the first whole review, a standard research Director can choose
`DIRECT_PROOF` for one Prover to try a concrete solution from the original
statement before any manuscript has been written. The Director can pair it
with independent work from the same frozen inputs, or dispatch a single task.
The usual budget, Auditor and Kernel rules still apply. Later whole reviews
need changed evidence. Existing turns retain their frozen dispatch protocol.
In new standard research turns Director maps the next dependency on the
[shared research graph](user-guide.md#research-memory-and-task-context).
In new weak research turns, Planner owns the dependency graph. Authors share
findings on its existing obligations. Each new snapshot declares either
`methods` or `planner` as the graph mode. Older Planner turns without graph
tools retain their saved protocol. The transitional standard snapshot with a
graph guide but no graph mode requires its original version of PACE.

Both resource variants use the same scheduling mechanism. A parallel group
of Research and RCI assignments can receive new independent assignments as
slots open. Director may leave slots idle. Each additional assignment uses a
new round and proof state, with one round reserved for final assembly when
a round limit applies. A STOP during this optional decision drains the group.
Assignments share frozen inputs. The parent publishes evidence after all
required handoffs are complete. Survey, assembly and work needing a new proved
premise wait for that boundary. In new standard research turns, researchers can discuss methods during the batch.

A worker with an operational checkpoint gets one local retry per invocation
within the session budget. A persistent failure leaves the group resumable.
Already completed handoffs retain their original reservations. Session-wide
errors can still interrupt the run. Independent local reviews use the same
parallelism limit and follow declared manuscript dependencies and citations.
Applications of one manuscript stay together. The final Auditor and Kernel
retain their original authority.

Research and the RCI conjecture and mechanism authors can ask for
`verify_lemma`, `verify_counterexample` or `verify_application` during a call.
Each tool takes a self-contained `manuscript`. An isolated Finding Verifier
returns a verdict and explanation. Identical submissions in that role and
round reuse the saved result, also available via `get_verification_feedback`
with its `review_id`. Each new consultation costs model calls. Feedback cannot
publish a finding or close the target. For `codex-responses`, the Host creates
a private local `pace_math` MCP server for permitted tools during each call.
Reviewers and blind probes have no access to this server.

### Retrieval and notation

`search_memory` ranks accessible proof text, statements, prior attempts and
failure evidence using BM25. Results include direct consumers and transitive
upstream IDs for catalogued facts. When changing turns, PACE retains links to
committed obstacles and reopening conditions. They are search context for
the new target. For shared symbols, authors can include this kind of block
in a manuscript. The Host compares declarations and surfaces differences to
Director. This is a review aid and cannot prove that two definitions agree.

```pace-definitions
[{"symbol":"F","definition":"finite family","scope":"all cycles","depends_on":"degree","quantifiers":"exists F for every cycle","assumptions":"fixed degree"}]
```

Search declarations with `search_memory(kind="definition")`. Conflicting
entries retain their original source paths and have `compare_scopes=true`.

To enable external theorem search, enable web retrieval and set
`PACE_THEOREM_SEARCH_URL` to an operator-selected HTTPS endpoint supporting
the Matlas JSON format. Local HTTP is allowed for localhost testing. Without
this setting, no theorem query is sent. The tool sends a public query, retrieval
task and result count to the configured endpoint. Do not send unpublished
material. Survey, unrestricted Research and Planner can use the tool.
Declared-only calls, blind probes and independent reviewers cannot. Check
source statements and hypotheses before using any hit.

### Challenging a verified finding

Use the current finding ID or an exact published source path. Changes require
the workspace execution lock. Historical receipts stay intact.

```bash
pace facts list --run-dir "$RUN"
pace facts challenge --run-dir "$RUN" --fact "$ID" --reason "Uniformity needs checking"
pace facts clear --run-dir "$RUN" --fact "$ID" --reason "Uniform choice justified in the submitted argument"
pace facts revoke --run-dir "$RUN" --fact "$ID" --reason "Counterexample to the stated bound"
```

The last two commands illustrate different decisions. A challenge temporarily
suspends reuse. Revocation requires a new independently verified version.
Recorded downstream uses receive `NEEDS_RECHECK`. Unrelated branches stay
available. PACE follows recorded premise links and cannot infer unrecorded
dependencies from prose. Existing reports describe their original verification
and are not retroactively rewritten.

### Verification in both resource variants

Both `standard` and `weak` freeze the original manuscripts, receipts and
declared premises for standalone findings and scoped applications. The weak
variant retains its detailed review, including a separate explanation for
each requested application. A reusable result must state its exact claim,
hypotheses and scope in `summary`. An independent review can read only its
declared inputs and explicitly assigned archive files.

PACE checks upstream versions before dispatch, on acceptance and on reuse.
Changing or removing an upstream file blocks a dependent claim. An
unrelated application in the same review can still use its own evidence.
Research can search across turns. A result for a different target remains
context only. Neither memory search nor computation grants a proof verdict.

### Automatic compaction

PACE compacts completed exchanges when the projected text exceeds
`PACE_RESPONSES_CONTEXT_CHARS` (default 160000, 0 disables compaction) or the
preceding response reports at least `PACE_RESPONSES_CONTEXT_TOKENS` tokens
(default 64000, 0 disables only this additional trigger). The text estimate
excludes duplicate protocol fields and opaque replay data. The wire retains
the original replay items for uncompressed exchanges. Repeated reads of
unchanged input pages reuse a per-call cache. When text is already visible,
the next copy points to the original message and retains pagination.

PACE passes completed exchanges to the installed Codex CLI
through `app-server` and `thread/compact/start`. Set `PACE_COMPACT_CODEX_PATH` to
select the executable. This operation uses the same configured endpoint, model
and effort and can incur an additional model request. The temporary Codex home
has no personal login. The original task, corrections and recent exchanges
remain visible. The view reserves up to a fifth of the character budget for
exact, previously read problem, request and contract text. A bounded index
lists source hashes, ranges and journal positions. Use `recall_context` to
recover an indexed exchange, including the full original tool receipt. The local
summary cache is bound to the exact journal prefix. If compaction fails, PACE
logs the failure and keeps the previous view, which may exceed the provider's
context limit. The CLI route uses its own native session compaction.

`fetch_url` downloads the full source into the assigned Survey's
`sources/web_cache/`, retaining its URL, version bytes and SHA-256 hash.
HTML text preserves links and TeX math alternatives; PDF extraction uses the
installed [pypdf](https://pypdf.readthedocs.io/en/stable/user/extract-text.html)
dependency. The original remains available because extracted text can lose
mathematical layout; image-only PDF pages require another readable source.
`fetch_url` and `read_file` use the same HTML reading rules, including when opening
`artifact_ref`: retain prose, formulas, tables and links; omit CSS, fonts and
encoded image resources. Complete original bytes remain on disk. HTML extraction
does not execute JavaScript. A short static page is not evidence that it has no
further content: use `search_file` with `view: "embedded"` on `artifact_ref` to
locate data inside scripts or JSON, then use a match's `read_args` to read its
surroundings. The default `text` view provides document text. Coordinates refer
to the selected reading view, not raw HTML lines.

Responses default to 16,000 characters, with `next_read` providing the next
request, even inside a single long line. `max_chars` adjusts the response page
size; it is not a file-size acceptance limit. Line/page ranges are one-based;
`start_char`/`end_char` use zero-based character offsets with an exclusive end.
`fetch_url` initially selects 200 lines; `full_text: true` selects the entire
text, still returned in response pages. Follow `next_read` to obtain the rest.
No part of a mathematical manuscript is discarded because of its length.
Search uses literal keywords and returns character ranges, with optional
`case_sensitive`, `context_chars`, `max_results` and `next_search` pagination.
Search and reading enforce the same input permissions, including blind probes.
`list_files` retains optional `offset`/`limit` pagination.

Download caches are read-only to roles and remain at their original paths on
resume; only uncommitted interpretations and mathematical drafts are archived.
Terminal HTTP errors retain a credential-redacted response in
`provider_error.json` next to the call's `stderr.txt` for diagnosis.
Each failed network attempt records its status and elapsed time. Retries share
the configured call deadline. After retry exhaustion, `resume` can continue a
saved compatible-API conversation in the same task, with the same inputs and
permissions, without replaying completed file-tool calls. Changed inputs or
outputs invalidate that reuse; successful stages retain their own checkpoints.

Host checks run locally without model access. The runtime budgets Reporter
calls like other agent calls. Reporter uses the main model with external
retrieval disabled. In new standard research turns, a structured author
assessment for one unambiguous original needs no Reporter inference.
Reporter reads unannotated originals and interprets joint evidence. If only
delivery is established, the graph records delivery without proof credit.
In weak research, Reporter always reads the handoff and its full task context.
Both variants use the same mathematical receipt for new research turns.
The runtime supplies assignment IDs and numbers proposed applications.

The author handoff is saved before Reporter starts. A bounded correction can
repair the receipt without rewriting mathematics. Resuming a pending Reporter
step preserves the original and its proof-state charge. A positive
`STRENGTHEN` handoff queues review of the addendum and its bridge to the
checked original. Only independent checks grant reuse. The runtime saves
`research_delta.json` with the assigned claims and references for recovery.
Long reports and papers remain explicit writing tasks.
Reporter reference fields select exact paths from the frozen handoff manifest.
All invalid references are returned together. Reference correction reads only
the saved receipt and manifest, preserves the reported mathematics and outcome,
and cannot edit manuscripts. A saved receipt is reused on recovery; an accepted
receipt restores its projections without a new model call.

Within a handoff, proposals for the same obligation version and argument
manuscript share one independent application review. The request preserves all
exact premise bindings. Changing a proposal ID or reordering citations does
not trigger another review. A different target, obligation version, manuscript
or evidence set from a later handoff is checked separately. Existing review
requests and verdicts remain bound to their original evidence.
The Prover's own application of its whole candidate to the root target waits
for the independent Auditor and Kernel. After they accept the exact bound
candidate, the application points to their joint verification without another
model call. A scoped application can advance the root while it stays open.
The root closes only when that candidate passes both independent checks and
the Auditor explicitly confirms full coverage of the original mathematical target
(`target_complete: true`). This also applies when the Reporter proposes no
root application. A failed candidate or a distinct application retains its own review.

In standard research a whole-candidate PASS saves that version and its review.
When research budget remains, Director reads the manuscript's remaining problems, the review locator and any Reporter leads and chooses between continuing the original task and ending
the turn. A newly exposed gap may justify a targeted follow-up Survey when an
adjacent method could change the proof. Later closure uses the saved verification.

Each model call executes its own saved prompt, including correction calls that
inherit task metadata. A sidecar correction reads its declared inputs and writes
only its assigned JSON; manuscripts remain protected and read-only. Route
references use plain file paths with optional `statement_locator` and
`scope_locator` fields. The Host can split an existing `file.md#anchor` locally
when that anchor is present in the original manuscript, retaining the original
JSON and repair record. Unknown anchors still require correction; they do not
authorize rewriting a manuscript or accepting a mathematical claim.
