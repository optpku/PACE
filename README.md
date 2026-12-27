# PACE

**Research Proving Agent for Adaptive Conjecture Exploration**

[English](README.md) · [简体中文](README.zh-CN.md) · [Paper](https://arxiv.org/abs/2610.33690) · [Try PACE online](https://reaslab.io/)

PACE investigates **open mathematical conjectures** and writes natural-language proofs of fixed statements. It tests arguments, searches for counterexamples and records which hypotheses each checked result needs. Follow-up questions can build on that evidence.

[Quick start](#quick-start) · [Results and examples](#featured-achievements) · [Recovery](#resume-or-continue) · [Reports and papers](#read-the-research-output) · [User guide](docs/user-guide.md) · [Configuration](docs/configuration.md)

## Research workflow

| Your question | Mode | What happens |
|---|---|---|
| Can you prove this precise statement? | `--mode proof` | One initial Survey, then up to five proof and review cycles by default. An accepted candidate ends the loop early. |
| Which bound holds, or where does the conjecture fail? | `--mode research` | The Director chooses subproblems, checks possible counterexamples and commissions proofs as evidence accumulates. |

Omit `--mode` on `run` or `continue` to let PACE choose for the current question. Uncertain cases go to `research`. Both modes use independent, model-based natural-language review. The [prompt variant](docs/configuration.md#packaged-resource-defaults) (`standard` or `weak`) is a separate setting.

In new `standard` research turns, the Director proposes methods and assigns subproblems on a [shared research graph](docs/user-guide.md#research-memory-and-task-context). Several methods can use the same claim. Researchers can exchange findings and objections as they work. Each committed handoff links the original manuscript and reported progress to the claims it addresses. Independent reviews distinguish the manuscript’s conclusions from their use under specific assumptions. In `weak` research, Planner maintains route dependencies. Authors share findings and objections on existing obligations. Reporter reads every handoff, and independent reviewers check each proposed use in detail. Both variants group parallel assignments by decision when a claim stalls.

The Director can assign independent work as slots open. Authors can request [feedback during research](docs/configuration.md#research-scheduling-and-independent-feedback). Final acceptance still requires independent review.

<details>
<summary>View the research workflow</summary>

[![PACE research workflow](docs/assets/pace-overview.png)](docs/assets/pace-overview.png)

</details>

## Quick start

Use **Python 3.11+** on macOS, Linux or WSL. Run these commands in Bash.

```bash
git clone https://github.com/optpku/PACE.git
cd PACE
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
pace --help
```

Choose a model connection before running the [parity example](examples/quickstart/EVEN_SQUARE.md).

- **Codex CLI** is the default. [Install and sign in](docs/installation.md#2-prepare-codex-cli), then run `pace doctor`. PACE bypasses Codex approval prompts and its sandbox for unattended execution. Use an environment where you can grant that access.
- **Custom Responses endpoint**. [Set the endpoint and key](docs/configuration.md#responses-api) and add `--provider responses` for direct streaming or `--provider codex-responses` to use Codex CLI. Direct mode uses Codex CLI for [optional context compaction](docs/configuration.md#automatic-compaction).

Replace `YOUR_MODEL` and choose a supported effort. The following command calls a model with web retrieval disabled. It needs no TeX installation.

```bash
pace run --problem examples/quickstart/EVEN_SQUARE.md \
  --problem-id even-square --output outputs --mode proof \
  --model YOUR_MODEL --reasoning-effort high --web-search-mode off
```

Open `outputs/even-square/work/turn001/final_report.json`. Check `result`, `target_complete` and `answer_mode` together. A permitted partial result can receive `PASS` with `target_complete: false`. See the [result fields](docs/user-guide.md#read-results) for how to check the scope.

### Investigate your conjecture

Write the hypotheses, target and allowed outcomes in `conjecture.md`. Start a separate study with web retrieval enabled by default.

If you have the [ReasAtlas Skill](docs/configuration.md#reasatlas-source-retrieval), install it once in `~/.config/pace/skills/reasatlas-query/`. Survey can then search mathematical statements and save the full records in both proof and research runs.

```bash
pace run --problem conjecture.md --problem-id my-conjecture \
  --output outputs --mode research --model YOUR_MODEL --reasoning-effort high
```

## Resume or continue

**Interrupted task.** Allow automatic [retries](docs/configuration.md#retries-and-interruptions) to finish. Once the previous process has stopped, fix the cause and resume with the original problem directory. PACE reuses committed steps and keeps the same turn.

```bash
pace resume --run-dir outputs/even-square
```

**New question.** After the turn ends, write the follow-up in `followup.md`. This starts the next turn with the earlier evidence available.

```bash
pace continue --run-dir outputs/even-square --message followup.md \
  --mode research --model YOUR_MODEL --reasoning-effort high
```

Use `outputs/my-conjecture` instead for the research example. [Recovery details](docs/user-guide.md#resume-an-interrupted-turn) cover saved settings, unfinished writing and parallel tasks.

For work based on local files, add `--attachment paper.tex` to `run` or `continue`.
Repeat the option for multiple files. Each file is saved in the turn's input
directory and is available to independent finding reviews. On `resume`, only a
paused legacy finding review without bound attachments can accept files, and
they must match copies retained by Survey in that turn.

## Read the research output

| What you need | Where to look inside the problem directory |
|---|---|
| Outcome and verification records | `work/turnNNN/final_report.json` and its `artifact_refs` |
| Selected results and proofs | `results/findings/results-library.md` and `results/findings/manuscripts/catalog.md` |
| Markdown report | `pace outline` → `pace report` → `results/research_report.md` |
| Paper | `pace paper-outline` → `pace paper` → `results/paper/main.tex` and, on a successful build, `main.pdf` |

[Reports and papers](docs/user-guide.md#write-a-report-or-paper) are separate, optional requests. Check `paper_build` for the latest attempt. An older PDF can remain in place after a failed revision.

[Installation](docs/installation.md) · [Research memory](docs/user-guide.md#research-memory-and-task-context) · [Batch runs](docs/user-guide.md#run-a-batch) · [Troubleshooting](docs/installation.md#troubleshooting)

## Featured achievements

The first three cases cover planar limit cycles, the convergence order of BFGS and Heavy-Ball dynamics. The table below summarizes two further results in stochastic optimization.

### 1. Hilbert’s sixteenth problem — counting nonalgebraic limit cycles in Liouvillian systems

**[Full proof (PDF, 50 pages)](docs/results/hilbert-16/Liouvillian_Limit_Cycles.pdf)** · [Full proof (Markdown)](docs/results/hilbert-16/Liouvillian_Limit_Cycles.md) · [Results and proof outline](docs/results/hilbert-16-limit-cycles.md)

**The question.** How many **nonalgebraic limit cycles** can a real planar Liouvillian polynomial vector field of degree at most $d$ have? A cycle is nonalgebraic if it lies on no algebraic curve. Let $A(d)$ denote the maximum count.

**PACE-assisted result.** We prove explicit quadratic bounds and show that $A(d)/d^2$ converges to a positive constant.

$$
\left\lfloor\frac{d+1}{4}\right\rfloor^2\le A(d)\le\frac{5d^2-d-2}{2},
\qquad \lim_{d\to\infty}\frac{A(d)}{d^2}\in[1/16,5/2].
$$

**Why it matters.** Every nonalgebraic limit cycle of a Liouvillian field is hyperbolic. For any Liouvillian field with at least one such cycle, the bound $3d^2-2$ covers **all** its limit cycles, including algebraic ones, counted with return multiplicity.

---

### 2. BFGS: a convergence-order question spanning over 40 years

**The open question.** The question dates to Powell's 1983/1984 work on exact-line-search variable-metric methods. [Yuan (1984)](https://lsec.cc.ac.cn/pub/yyx/papers/1984IMAJNA-4-233-239.pdf) established an infimum Q-order of one in the $C^2$ convex class, using a family of examples whose orders approach one. Can a single infinitely smooth, strongly convex objective and a single trajectory attain that boundary?

**What PACE solved.** For every fixed dimension $n\ge2$, PACE constructs a globally $C^\infty$, globally strongly convex objective and a nonterminating exact-line-search BFGS trajectory converging to its unique minimizer, with

> **Minimum Q-order $\rho_n=1$, attained by one fixed objective and one fixed trajectory.**

**Why it matters.** The advance is from a family approaching the boundary to one smooth, strongly convex instance attaining it. The trajectory is Q-superlinear, yet no fixed exponent $p>1$ gives an eventual adjacent-error power bound. This answers the smooth, strongly convex attainment question in a line of research dating back more than four decades.

[Case details (Markdown)](docs/results/bfgs-q-order.md) · [Paper and historical context](https://arxiv.org/abs/2609.00596)

---

### 3. Heavy-Ball: answering a dynamics riddle posed in 2025

**The open question.** In [*Two Riddles in Heavy-Ball Dynamics* (2025), §3](https://arxiv.org/html/2502.19916v1#S3), Goujaud, Taylor, and Dieuleveut ask what happens when Heavy-Ball parameters admit neither their specified two-point linear/quadratic Lyapunov certificate nor a nonconstant periodic orbit. Can the method still converge globally?

**What PACE solved.** With $q=\mu/L$, $a=L\gamma$, and $b=\beta$, PACE identifies

$$
(q,a,b)=\left(\frac1{100},\frac{113}{50},\frac35\right),
$$

where neither the specified certificate nor any nonconstant finite cycle exists. PACE also establishes **global linear convergence throughout the closed box of coordinate radius $10^{-5}$ around this point**, for every corresponding strongly convex, smooth objective, every finite dimension, and every initial pair.

**Why it matters.** This answers the second riddle by exhibiting a globally convergent regime beyond the specified certificate family. The result separates the reach of that family from the actual convergence of Heavy-Ball, with a guarantee covering a parameter neighborhood and the entire corresponding function class.

[Case details (Markdown)](docs/results/heavy-ball-dynamics.md) · [Original open problem](https://arxiv.org/html/2502.19916v1#S3)

### Additional results

| Investigation | Result and significance | Markdown |
|---|---|---|
| Fixed-path stochastic optimization | A lower bound combining statistical estimation and network propagation matches the upper bound's principal polynomial dependencies for local linear-span methods on a fixed lazy path. Both costs persist with zero local heterogeneity at the optimum. | [Case details](docs/results/path-network-lower-bound.md) |
| Stochastic bilevel optimization | The optimal precision exponent is **two**, with a single logarithmic gap between upper and lower bounds, under the specified state-independent additive-noise, same-sample oracle and per-return accounting. | [Case details](docs/results/bilevel-additive-noise.md) |

[All five problem statements, results, and references](docs/results/README.md).

## License

PACE is released under the [Apache License 2.0](LICENSE). Inherited license notices are preserved in [NOTICE](NOTICE) and [LICENSES](LICENSES).

## Contact and Citation

We hope PACE is useful in your work. If you find a bug or have feedback, please feel free to email one of the authors listed below.

- Feiming Wang — <wangfeiming@mail.nankai.edu.cn>
- Wentao Long — <23307130521@m.fudan.edu.cn>
- Chenyi Li — <lichenyi@stu.pku.edu.cn>
- Kun Yuan — <kunyuan@pku.edu.cn>
- Zaiwen Wen — <wenzw@pku.edu.cn>

If you use PACE in your research, please cite the paper below.

Shu Miao, Feiming Wang, Wentao Long, Chenyi Li, Kun Yuan, and Zaiwen Wen. *PACE: Research Proving Agent for Adaptive Conjecture Exploration*. 2026. [arXiv:2610.33690](https://arxiv.org/abs/2610.33690)

```bibtex
@misc{miao2026paceresearchprovingagent,
  title         = {{PACE}: Research Proving Agent for Adaptive Conjecture Exploration},
  author        = {Shu Miao and Feiming Wang and Wentao Long and Chenyi Li and
                   Kun Yuan and Zaiwen Wen},
  year          = {2026},
  eprint        = {2610.33690},
  archivePrefix = {arXiv},
  primaryClass  = {cs.AI},
  doi           = {10.48550/arXiv.2610.33690},
  url           = {https://arxiv.org/abs/2610.33690},
}
```

Software citation metadata is available in [CITATION.cff](CITATION.cff).

## Acknowledgements

We thank [MathResearchPrompts](https://github.com/optsuite/MathResearchPrompts) for ideas on prompt design.

We thank [VeryMath AI4Math-Writing](https://github.com/VeryMath/AI4Math-Writing/tree/main/skills/paper-writing), [Tianhua Gao's math-prose](https://github.com/TianhuaGao/math-prose), and [Haruhisa Enomoto's math-paper-skills](https://github.com/haruhisa-enomoto/math-paper-skills) for ideas on mathematical writing that informed PACE's manuscript guidance.
