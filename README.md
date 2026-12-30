# FixProof
![tag:innovationlab](https://img.shields.io/badge/innovationlab-3D8BD3)
![tag:hackathon](https://img.shields.io/badge/hackathon-5F43F1)
[![CI](https://github.com/wjy-yimih/FixProof/actions/workflows/ci.yml/badge.svg)](https://github.com/wjy-yimih/FixProof/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-059669.svg)](LICENSE)

Which PyPI release contains a GitHub fix, and will its dependencies resolve on your Python version? FixProof traces the merge, checks the package metadata and runs uv for each target. You can try it with a public PR or just two lines from your requirements file.

**[Chat with @fixproof on ASI:One](https://asi1.ai/ai/fixproof)** · [Agentverse](https://agentverse.ai/agents/details/agent1qwtcz8eydfvp08aelxfrz2ud3tk77j03wg9k0ml8hh8xefkx5lqk2dnd7gt/profile) · [Iteration log](ITERATION_LOG.md)

Agent address `agent1qwtcz8eydfvp08aelxfrz2ud3tk77j03wg9k0ml8hh8xefkx5lqk2dnd7gt`

## Try it in one message

In the Merry Shipmas tester, choose **New tab** if the embedded app looks blank. Open [FixProof](https://asi1.ai/ai/fixproof), sign in to ASI:One and send `help` for three copyable examples, or paste this line.

```text
Can the judges install the fix in psf/requests#7328 on Python 3.9? Check Python 3.11 too.
```

The first matching release was Requests 2.34.0. It excluded Python 3.9 and resolved on 3.11. In the same chat, send `add constraint urllib3<1.20` to see the conflict and a separately verified alternative.

These standalone requests also work without a GitHub link.

- **Debug a pin** · `Check requests==2.34.0 with urllib3<1.20 on Python 3.11`
- **Check an upgrade** · `Upgrade httpx==0.28.1 anyio<5 on Python 3.11 and 3.12`

## Check a withdrawn release

Try `requests==2.32.0 Python 3.11 and 3.12`. FixProof shows the exact pin, a **YANKED** warning and the [PyPI release notice](https://pypi.org/project/requests/2.32.0/). Each column reports what uv actually resolved. A successful solve is no assurance of safety. Use `requests Python 3.11 and 3.12` to compare the newest stable release that has a non-yanked distribution. Version ranges and automatic upgrades skip fully yanked releases.

## Run locally

Use Python 3.11 or 3.12 in the repository root. The CLI works without an Agentverse account. It checks dependency resolution only. It never installs your target packages or executes their code.

### Linux and macOS

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -c constraints-tested.txt -e '.[agent,test]'
python -m fixproof.cli 'psf/requests#7328 Python 3.9 and 3.11' --follow-up 'add constraint urllib3<1.20'
python -m pytest -q
```

For an independent check, copy the POSIX command in a report into a shell with uv installed. Here is the successful Python 3.11 case.

```sh
printf '%s\n' requests==2.34.0 | uv pip compile --no-config --no-python-downloads --no-build --no-sources --index-url https://pypi.org/simple --no-header --no-annotate --python-version 3.11 --python-platform x86_64-unknown-linux-gnu -
```

### Windows PowerShell

```powershell
py -3.11 -m venv .venv
$py = '.\.venv\Scripts\python.exe'
& $py -m pip install -c constraints-tested.txt -e '.[agent,test]'
& $py -m fixproof.cli 'Can the judges install the fix in psf/requests#7328 on Python 3.9? Check Python 3.11 too.' --follow-up 'add constraint urllib3<1.20'
& $py -m fixproof.cli "requests==2.34.0`nurllib3<2`nPython 3.11" --json
& $py -m pytest -q -s
& $py scripts/acceptance.py
```

The solver targets Linux x86-64 by default. Follow up with `windows` for Windows x64, `macos` for Apple Silicon or `linux` to reset. Reproduction commands use POSIX shell syntax and require uv on PATH.

The core alone installs with `pip install -e .`. No LLM key is required. The live tests need network access to GitHub and PyPI, plus the uv executable installed by the project. The CLI emits diagnostic statuses for inconclusive checks. The acceptance runner exits nonzero if the expected live verdicts or time limits fail. See [the Markdown report](reports/acceptance.md), [machine-readable results](reports/acceptance.json), [direct uv output](reports/uv.txt) and [local ACP timings](reports/pytest.txt).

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
- `src/fixproof/telemetry` records only outcome metrics in ignored local JSONL. The [event counter](https://github.com/nerdconf/shipmas-starter/blob/main/fetch-agent/fetch_users_ping.py) is optional. Only the live handler with MS_TELEMETRY_ENABLED=true and both event credentials sends a project-scoped pseudonym. CLI runs and local tests are excluded.

## Inspect usage on a Linux worker

Run `fixproof-metrics` on the host for cumulative estimates from v0.1.4 onward. The read-only summary counts unique sending addresses locally. It cannot identify outside users, verify a human or confirm official event credit. It includes greetings and unparsed text. Empty text and protocol-only envelopes do not count.

Each turn contributes one worker latency, measured from receipt through the reply transport attempt. PR includes commits. A change to prior dependency limits goes under constraint follow-up. A single turn can show multiple outcomes across Python versions. A detected conflict is a verification result. Issues include input mistakes, missing evidence and transport failures.

With live counting enabled, the worker keeps a separate set of keyed sender digests and aggregate histograms in its private state directory. It never stores a prompt, address or user-to-query mapping in the metrics database. Rotating JSONL logs does not erase these totals. Replacing the event credentials changes the deduplication key. CLI runs and tests do not contribute to production metrics.

## Running a Mailbox worker

See the [Agentverse profile text](AGENT_PROFILE.md), [initial launch report](reports/launch.md), [Linux deployment notes](云端部署.md) and [service templates](deploy/). Keep credentials outside the repository. Use an independent identity for development and leave event counting off during tests. Run only one Mailbox consumer per identity.
