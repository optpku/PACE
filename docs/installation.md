# Installation

[Home](../README.md) · [User guide](user-guide.md)

## Requirements

- Python 3.11 or later. Installation includes `pypdf` for reading PDF sources.
- Git or an extracted source ZIP.
- macOS, Linux or WSL. PACE uses POSIX file locking, and the batch runner uses Bash and POSIX process groups.
- Network access and a model available through one of the following connections.

| Connection | Setup |
|---|---|
| `codex` (default) | Install a recent [Codex CLI](#2-prepare-codex-cli) supporting `codex exec --ignore-user-config` and sign in. |
| `responses` | [Configure the base URL and key](configuration.md#responses-api). Direct streaming works without Codex CLI. Automatic [context compaction](configuration.md#automatic-compaction) uses the CLI. |
| `codex-responses` | Install Codex CLI and configure the same URL and key. This route uses the supplied credentials without a personal login fallback. |

PACE invokes Codex CLI with `--dangerously-bypass-approvals-and-sandbox` for unattended file-based tasks. Choose an environment where you can grant that access. Installing the Python package does not install Codex CLI.

## 1. Install the local source

Clone the default `main` branch. To select `codex` explicitly, add `--branch codex` to the clone command.

```bash
git clone https://github.com/optpku/PACE.git
cd PACE
```

If you downloaded that branch as a ZIP, open its extracted directory containing
`pyproject.toml`. Check the selected Python, then install:

```bash
python3 --version
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
```

If `python3` is older than 3.11, replace it with your installed supported interpreter. The distribution is named `pace-proof-agent`, but the import and executable are `pace`. Installation downloads the `pypdf` runtime dependency and may also download build tools such as setuptools.

Alternatively, with `uv` already installed:

```bash
uv sync --locked --no-editable
source .venv/bin/activate
```

The implementation lives directly in `src/`; installation maps it to the
Python package `pace`. For source development with pip, use
`python -m pip install -e .`; with uv, `uv sync --locked` uses an editable install.
Run the CLI and helper scripts with that same
environment; adding `src/` to `PYTHONPATH` is not an installation step.

## 2. Prepare Codex CLI

If Codex is not installed, follow the [official Codex CLI installation guide](https://developers.openai.com/codex/cli). One supported method, when npm is already installed, is:

```bash
npm install -g @openai/codex
```

Check the CLI version in the shell that will run PACE. The login check applies to the default provider.

```bash
codex --version
codex login status
```

For the default `codex` provider, run `codex login` if sign-in is needed. PACE isolates role calls from personal memories, plugins and directory instructions. Set `CODEX_CLI_PATH` to use a custom executable. For `codex-responses`, verify the CLI version and [configure the endpoint](configuration.md#responses-api) instead of signing in.

PACE does not load `.env` automatically. Export optional shell variables as described in [Configuration](configuration.md#authentication-and-custom-providers). No key is needed for the local installation checks below.

<a id="paper-pdf-tools"></a>

## 3. Prepare paper PDF tools when needed

Paper PDF builds require `latexmk` on PATH. Install a [TeX distribution](https://tug.org/texlive/) with XeLaTeX and bibliography tools. The bundled NeurIPS preprint style needs its LaTeX dependencies, including T1 fonts and courier. Chinese prose uses ctex and Fandol fonts.

```bash
latexmk -v
```

The writer keeps `main.tex`, any bibliography and local assets together. PACE compiles from that source directory, writes intermediate files to a temporary directory, and publishes the generated PDF after a successful build.

If a build stops before recording a final status, `pace resume --run-dir PATH` can finish the pending delivery. A recorded `FAILED` or `UNAVAILABLE` status ends the build attempt. See [how to find and compile the saved source](user-guide.md#check-the-latest-paper-build).

## 4. Verify the installation without inference

The standard installation includes `pypdf` for reading source PDFs. Survey
downloads and caches complete documents before returning line or page ranges;
PDF reading does not require a separate `pdftotext` executable. This is distinct
from the optional LaTeX toolchain used to build a new paper.

Keep the PACE environment active. Check the installed package and command line first.

```bash
python -c "import pace; print(pace.__version__)"
pace --help
pace run --help
pace problems --output outputs --json
```

These commands run without inference. If you use Codex CLI, run `pace doctor` as well. It checks Python, POSIX utilities and Codex compatibility. A missing CLI can fail this check even if you only use direct Responses without compaction. Local checks do not test account access or service availability.

Before an explicit paper task, also check the PDF toolchain:

```bash
pace doctor --pdf
```

This compiles a small document with formulas, cross-references and a bibliography,
then inspects its fonts. The compiler passes managed by latexmk may take a few minutes.

An empty problem list is expected before your first run.

## 5. Run the included example

From the repository root, follow the [quickstart example](../examples/quickstart/README.md). It makes model calls, so choose a model and reasoning effort available to your account. Read `work/turn001/final_report.json`, then use the [user guide](user-guide.md) to investigate your own conjecture, continue a topic, or resume an interrupted turn.

## Troubleshooting

| Symptom | Action |
|---|---|
| Clone reports `Repository not found` or permission denied | Confirm the URL and that your GitHub account can access the repository; GitHub access is separate from Codex sign-in. Download the branch you intend to install. |
| The checkout lacks the documented `pace` command or layout | Update your selected branch, then install from its directory containing `pyproject.toml`. |
| `pace: command not found` | Activate `.venv`, or run `.venv/bin/pace`; confirm the local package is installed. |
| `ModuleNotFoundError: pace` | Use the Python interpreter in the environment where PACE was installed. |
| `ModuleNotFoundError: sympy` in an agent tool call | Use the absolute Python path in the call's execution capabilities; a nested shell's `python3` may belong to another environment. Install `.[math]` into the PACE environment if it is actually missing. |
| `No module named fcntl` | Run PACE under macOS/Linux/WSL. |
| `cli_not_found` | Make `codex` available on PATH, or set `CODEX_CLI_PATH`. |
| `codex_isolation` check fails or `--ignore-user-config` is unrecognized | Update Codex CLI, then rerun `pace doctor`; do not remove the isolation flags. |
| Login/provider/model error during a run | Check Codex configuration and model access in the same shell. Configuration checks do not verify service availability. |
| Retry or stream-recovery warning | Wait for the active attempt to finish. Check [provider-specific retry limits](configuration.md#retries-and-interruptions) before changing settings. |
| Transient service retries exhausted | Resolve the service or connection issue, confirm the previous process has stopped, then [resume the saved turn](user-guide.md#resume-an-interrupted-turn) in the same directory. |
| Initial Orientation/setup failed | Correct the environment or service problem, then use `resume` in the same directory. Committed initialization results are reused. A changed problem statement requires a new turn or problem ID. |
| Problem directory already exists | Use `continue` for a new turn or `resume` for an unfinished turn, or choose a new problem ID. |
| Paper build is `FAILED` or `UNAVAILABLE` | Inspect the attempt's `build.json` and `build.log`. Check `latexmk`, fonts and packages. [Compile a copy of the saved source](user-guide.md#check-the-latest-paper-build) or request a new paper. |
| Tool versions pass but `doctor --pdf` fails | Repair the TeX installation and required packages, then rerun the compilation check. Base classes, styles and fonts must be readable local files; cloud placeholders or an incomplete distribution can pass a version check and still fail compilation. |
| Missing prompt/Skill after packaging | From a complete source directory, run `python -m pip install --force-reinstall .`; installed resources belong under `pace/resources/`. |

## Optional mathematical tools

The base package includes `pypdf`; symbolic and numerical mathematics libraries
are optional. From the source directory, install SymPy and mpmath with the same tool used for PACE:

```bash
# pip environment
python -m pip install '.[math]'
```

```bash
# uv environment; retain --extra math on later syncs
uv sync --locked --no-editable --extra math
```

An environment created by uv may not include pip. PACE supplies the current
Python executable and optional tool availability to roles; missing optional
packages do not imply that a theorem is false. A proof-mode run does not require
TeX unless a paper task is explicitly requested.

Direct Responses uses file tools and a
`submit_result` function for structured receipts. Its endpoint must support
function calling. Only assigned artifact paths are writable; receipt-only calls
expose no file-writing tool. The Host checks the submitted schema and references.
Only Survey can fetch public source URLs with `fetch_url`. Direct mode provides no shell. The [optional theorem search service](configuration.md#retrieval-and-notation) has separate permissions.

## Building a release package

Run `uv build` to create the source distribution and build the wheel from its
unpacked contents. Both this command and a direct wheel build use a fresh
temporary build directory. Old modules or prompts left in a checkout’s
`build/lib` directory cannot enter the package.
