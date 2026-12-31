# FixProof
![tag:innovationlab](https://img.shields.io/badge/innovationlab-3D8BD3)
![tag:hackathon](https://img.shields.io/badge/hackathon-5F43F1)
[![CI](https://github.com/wjy-yimih/FixProof/actions/workflows/ci.yml/badge.svg)](https://github.com/wjy-yimih/FixProof/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-059669.svg)](LICENSE)

[中文说明](README.zh-CN.md) · [Interactive report](https://wjy-yimih.github.io/FixProof/) · [Release notes](https://github.com/wjy-yimih/FixProof/releases/tag/v0.3.1) · [Iteration log](ITERATION_LOG.md)

**Which release contains a fix, and can your project resolve it?** Give FixProof a GitHub pull request, commit or PyPI target. It checks the release history and package metadata, runs uv for each Python version and can produce a reviewable `requirements.txt` patch.

[![FixProof tracing psf/requests PR 7328 to Requests 2.34.0. Python 3.9 is excluded and 3.11 resolves.](reports/preview.png)](https://wjy-yimih.github.io/FixProof/)

## Inspect a real check

Open a saved report without an account. Each example includes the evidence, original constraints and commands to run again. **Run your own** builds a terminal command in your browser. The public page makes no requests for your input.

| Case | What happened |
| --- | --- |
| [Trace a fix](https://wjy-yimih.github.io/FixProof/#trace) | [psf/requests#7328](https://github.com/psf/requests/pull/7328) first matched `v2.34.0` in the checked history. Its Python floor excludes 3.9. The 3.11 solve succeeded. |
| [Repair a conflict](https://wjy-yimih.github.io/FixProof/#repair) | `urllib3<1.20` clashed with Requests. A separate full-file check of `urllib3<1.27` resolved on both 3.11 and 3.12. |
| [Review a yanked release](https://wjy-yimih.github.io/FixProof/#yanked) | An exact `requests==2.32.0` pin resolved, but PyPI marked it as withdrawn. FixProof blocks a patch for this target. |

These are [recorded results](reports/showcase.json). A solve tests dependency compatibility only. It cannot establish security, behavior at runtime or whether a particular wheel contains the fix.

## Run locally

With [uv](https://docs.astral.sh/uv/getting-started/installation/) and Git, paste this into PowerShell or a POSIX shell. It runs the tagged CLI in a tool environment and writes a self-contained report to the current directory.

```sh
uvx --python 3.11 --from git+https://github.com/wjy-yimih/FixProof.git@v0.3.1 fixproof 'psf/requests#7328 Python 3.9 and 3.11' --html fixproof-report.html
```

Open `fixproof-report.html` locally. The viewer also works offline. New checks need network access. The CLI needs Python 3.11 or newer to run, independently of the target versions being checked.

For repeated checks, install once in an active virtual environment from this repository.

```sh
python -m pip install .
fixproof 'requests==2.34.0 Python 3.11' --follow-up 'add constraint urllib3<1.20'
fixproof 'httpx==0.28.1 anyio<5 Python 3.11 and 3.12 macos' --json
```

## Plan a requirements change

Start with the [included input](examples/requirements.txt) from the repository root.

```sh
fixproof 'psf/requests#7328 Python 3.11 and 3.12' -r examples/requirements.txt --patch fixproof-change.patch --html fixproof-plan.html
git apply --check --directory=examples fixproof-change.patch
```

The original file is untouched. The second command only checks whether Git could apply the patch. Here is the dependency edit from this example.

```diff
-urllib3<1.20
+urllib3<1.27
```

For your own project, replace `examples/requirements.txt` with its file path. You can also read a public GitHub file directly.

```sh
fixproof 'requests==2.34.0 Python 3.11 and 3.12' -r https://github.com/wjy-yimih/FixProof/blob/v0.3.1/examples/requirements.txt --json
```

- The **target** must have its own line in a UTF-8 `.txt` or `.in` file. FixProof checks the requested target against every other line. It can pin that target and change at most one conflicting direct dependency. It only exports a patch after solving the revised file again on every requested interpreter.
- Use at most **50 plain public PyPI requirements** and 64 KiB. Blank lines and comments are supported. Extras, markers, direct URLs, local paths, options, includes, hashes, duplicate names and continuations are rejected. For public GitHub blob links use a simple branch, tag or commit SHA. Remote files are fetched anonymously. FixProof allows 15 seconds for public input retrieval, including TLS setup. A transient error or a five-second primary read deadline triggers one attempt through GitHub's Contents API. The verification budget starts after the file is read.
- A patch is relative to the input file's **basename**. For a nested path use `git apply --check --directory=DIR` from the repository root. Review edits and test the application before applying. Existing report and patch files are never overwritten.
- Use **public dependencies only**. Package names reach the public registries. Saved HTML and JSON include package names, pins, evidence and recheck commands. A patch may include comments near an edit. Inspect artifacts before sharing them.

### Exit codes for CI

```sh
fixproof 'requests==2.34.0 Python 3.11 and 3.12' -r requirements.txt --check --json
```

`--check` evaluates the requested target with the original dependency limits. A successful suggested edit does not erase an original conflict.

| Code | Meaning |
| --- | --- |
| `0` | All requested checks passed, with no yanked target. |
| `1` | A conflict, interpreter mismatch, unmerged PR, unreleased fix or yanked target was found. |
| `2` | Invalid input, unreadable file or output error. |
| `3` | Evidence or resolution was inconclusive. |

By default the CLI is descriptive. An explicit `--patch` request also exits nonzero when verification blocks the patch. A file already pinned to the requested version that resolves needs no output patch.

## Try it in one message

[Chat with @fixproof on ASI:One](https://asi1.ai/ai/fixproof) · [Agentverse profile](https://agentverse.ai/agents/details/agent1qwtcz8eydfvp08aelxfrz2ud3tk77j03wg9k0ml8hh8xefkx5lqk2dnd7gt/profile)

Agent address `agent1qwtcz8eydfvp08aelxfrz2ud3tk77j03wg9k0ml8hh8xefkx5lqk2dnd7gt`

Sign in for chat. If an embedded tester is blank, open the direct link in a new tab. File plans and HTML export are CLI features.

```text
Can the judges install the fix in psf/requests#7328 on Python 3.9? Check Python 3.11 too.
```

Then send `add constraint urllib3<1.20` in the same chat. For a withdrawn release, try `requests==2.32.0 Python 3.11 and 3.12`. Exact pins can resolve with a warning. Ranges and automatic upgrades skip fully yanked releases.

## Reproduce and develop

In a Python 3.11 or 3.12 virtual environment, run these commands from the repository root.

```sh
python -m pip install -c constraints-tested.txt -e '.[agent,test]'
ruff check .
python -m pytest -m 'not live' -q
python -m pytest -q
```

The full suite uses GitHub, PyPI, uv and local ACP messages. A live test can fail during a registry outage. For repeated GitHub checks, optionally set `GITHUB_TOKEN` in the process environment with public read access. The CLI does not load a project's `.env`. No LLM or Agentverse account is required for local checks.

```sh
python scripts/build_showcase.py --offline
python -m pip install '.[browser]'
python -m playwright install chromium
python scripts/check_viewer.py
```

Omit `--offline` to replace the public snapshots after all three live examples pass their acceptance checks. See the [original launch report](reports/acceptance.md) for earlier baseline checks.

To rerun the successful Python 3.11 case directly in a POSIX shell with uv on PATH, run the following.

```sh
printf '%s\n' requests==2.34.0 | uv pip compile --no-config --no-python-downloads --no-build --no-sources --index-url https://pypi.org/simple --no-header --no-annotate --python-version 3.11 --python-platform x86_64-unknown-linux-gnu -
```

The solver targets Linux x86-64 by default. Use `windows` for Windows x64, `macos` for Apple Silicon or `linux` to reset. Reproduction commands in the report use POSIX shell syntax.

## Check a fix

1. Paste a public GitHub pull request URL, an owner/repo#number, or a public commit URL. If the PyPI name differs, include `pypi:distribution-name`. For a package-only check, put the target first and list any additional version limits on separate lines.
2. Include one to four Python targets from 3.7 through 3.15. Specify up to ten additional public requirements. Keep extras, environment markers, file paths, VCS requirements and pip options out of the request.
3. In the same conversation, use `change Python 3.11`, `add constraint urllib3<1.20`, `change urllib3<2` or `clear limits`. An unpinned package selects the newest non-yanked stable release in range. Incompatibility never causes an automatic downgrade.

## Read the result

| Verdict | Meaning |
| --- | --- |
| SOLVED | uv found a set of pins for the target and explicit limits on the selected target platform. |
| PYTHON_INCOMPATIBLE | The published Requires-Python excludes this interpreter. |
| CONFLICT | Dependency constraints clash. A verified repair requires a separate successful solve. |
| NOT_MERGED | The PR has no verified merge. |
| UNRELEASED | No containing stable GitHub release was found in the checked history, or its exact version is missing on PyPI. See the evidence for the distinction. |
| VERSION_ONLY_NOT_SOLVED | Missing evidence, source build uncertainty, network failure or a deadline prevented a decision. Check the evidence to see how far the request got. |

The engine checks stable GitHub Releases by publication time, in a window of 50 releases with at most nine ancestry checks. It requires the merge or commit SHA as the GitHub merge base and checks the repository against PyPI project links. Bare tags, cherry-picks, backports, later reverts and exact artifact provenance need separate review. Resolution uses uv with source builds disabled in a temporary directory. Source-only results remain undecided. No user repository is modified and no target package is installed or run.

## Components

- `src/fixproof/core` parses input, fetches independent evidence concurrently, solves each Python target, then renders Markdown and JSON. Public metadata may be reused for 120 seconds. Each follow-up reruns the solver when the interpreter and artifacts are eligible.
- `src/fixproof/agent` acknowledges each ACP envelope first, isolates state by sender and session for 20 minutes, and ignores control-only turns and duplicate message IDs for counting. The handler allows up to 13 seconds for verification and keeps time for transport. The public launch test measured both responses within 20 seconds.
- `src/fixproof/telemetry` records outcome metrics in ignored local JSONL. CLI logging requires an explicit `FIXPROOF_LOG` path. The [event counter](https://github.com/nerdconf/shipmas-starter/blob/main/fetch-agent/fetch_users_ping.py) is optional. Only the live handler with MS_TELEMETRY_ENABLED=true and both event credentials sends a project-scoped pseudonym. CLI runs and local tests are excluded.

## Inspect usage on a Linux worker

Run `fixproof-metrics` on the host for cumulative estimates from v0.1.4 onward. The read-only summary counts unique sending addresses locally. It cannot identify outside users, verify a human or confirm official event credit. It includes greetings and unparsed text. Empty text and protocol-only envelopes do not count.

Each turn contributes one worker latency, measured from receipt through the reply transport attempt. PR includes commits. A change to prior dependency limits goes under constraint follow-up. A single turn can show multiple outcomes across Python versions. A detected conflict is a verification result. Issues include input mistakes, missing evidence and transport failures.

With live counting enabled, the worker keeps a separate set of keyed sender digests and aggregate histograms in its private state directory. It never stores a prompt, address or user-to-query mapping in the metrics database. Rotating JSONL logs does not erase these totals. Replacing the event credentials changes the deduplication key. CLI runs and tests do not contribute to production metrics.

## Running a Mailbox worker

See the [Agentverse profile text](AGENT_PROFILE.md), [initial launch report](reports/launch.md), [Linux deployment notes](云端部署.md) and [service templates](deploy/). Keep credentials outside the repository. Use an independent identity for development and leave event counting off during tests. Run only one Mailbox consumer per identity.
