# FixProof
![tag:innovationlab](https://img.shields.io/badge/innovationlab-3D8BD3)
![tag:hackathon](https://img.shields.io/badge/hackathon-5F43F1)

Can the judges resolve your fix on their Python version? Give FixProof a public pull request or a PyPI requirement and compare target environments. No private code is needed.

## Try a public query

Use CPython 3.11 on Windows with PowerShell. The service runs on one interpreter and targets others through uv. The constraints file lists the direct dependency versions used for the Day 1 run.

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

## Agentverse

**[Chat with FixProof on ASI:One](https://asi1.ai/ai/fixproof)** · [Agentverse profile](https://agentverse.ai/agents/details/agent1qwtcz8eydfvp08aelxfrz2ud3tk77j03wg9k0ml8hh8xefkx5lqk2dnd7gt/profile)

- Handle `@fixproof`
- Address `agent1qwtcz8eydfvp08aelxfrz2ud3tk77j03wg9k0ml8hh8xefkx5lqk2dnd7gt`
- [Public profile text](AGENT_PROFILE.md) · [Launch checks](reports/launch.md) · [Cloud migration](云端部署.md)

The profile can be read without an account. Sending a message requires ASI:One sign-in. Keep the production seed private, reuse it for deployment and run only one Mailbox consumer at a time.
