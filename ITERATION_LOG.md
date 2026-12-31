# FixProof iteration log

## Changes and evidence

| Version | Problem | Change | Evidence |
| --- | --- | --- | --- |
| `v0.1.0-launch` | A merged fix can still fail on a judge's Python version. | Trace the first matching release, check PyPI metadata and resolve for explicit Linux, Windows or macOS targets. Include POSIX rechecks and keep counting opt-in. | [Four live CLI cases](reports/acceptance.md) · [Launch tests](reports/pytest-launch.txt) |
| `v0.1.1-launch` | ASI:One can prefix a request with the agent handle. | Accept FixProof's own routing prefix and reject other mentions. | [ACP regression tests](reports/pytest-launch-acp.txt) |
| `v0.1.2-launch` → `v0.1.2` | Waiting for ACK delivery delayed verification. | Start the ACK immediately and resolve while it travels. Measure send and confirmation separately. Publish the direct links and a single-worker deployment recipe. | [ACK tests](reports/pytest-launch-ack.txt) · [First public run](reports/launch.md) |
| `v0.1.3` | A sleeping laptop interrupts live chats. | Move the same identity to a Linux service, add restart and rotation policies, and provide a read-only status command. | [Service files](deploy/) and the public retest below |
| `v0.1.4` | First-time visitors may send only a greeting or a repository link. | Offer three examples, suggest a parseable edit, and invite a follow-up. Count anonymous senders, outcomes, response times and parse misses separately. | [Input and privacy checks](tests/test_guidance.py) · [Local ACP tests](tests/test_acp.py) |
| `v0.2.0` | A tester could not distinguish a yanked release from a missing version. A second tester found the embedded login confusing. | Check exact pins against the PyPI version endpoint, flag withdrawals, and suggest a comparison without the pin. Put New tab before sign-in. | [Live regression](tests/test_live.py) · [Launch instructions](README.md#try-it-in-one-message) |
| `v0.3.0` | Readers needed a result before signing in. A suggested change needed proof across the whole input file. | Add a bilingual no-login report, offline HTML export, file checks, a verified patch and explicit CI exit codes. | [Saved runs](reports/showcase.json) · [Planner tests](tests/test_planner_live.py) · [Browser checks](scripts/check_viewer.py) |
| `v0.3.1` | Loading trusted certificate roots on Windows consumed most of the public file deadline. | Reuse verified TLS roots, isolate client state and allow one bounded fallback to the GitHub Contents API. | [TLS and fallback tests](tests/test_public_file.py) · [Updated recorded runs](reports/showcase.json) |

## Public retest · 2026-12-13

The Windows worker was stopped before the Linux worker started. These two messages were sent in one [ASI:One chat](https://asi1.ai/ai/fixproof) with event counting disabled. Browser time covers sending through the appearance of the verdicts and reproduction commands. Worker times start when the message arrives. These are two observations, with no uptime or latency guarantee.

| Message | Python 3.9 | Python 3.11 | ACK started / confirmed | Worker reply | Browser |
| --- | --- | --- | --- | --- | --- |
| `psf/requests#7328` on both interpreters | PYTHON_INCOMPATIBLE | SOLVED | 0 / 578 ms | 2.736 s | 7.621 s |
| `add constraint urllib3<1.20` | PYTHON_INCOMPATIBLE | CONFLICT | 0 / 280 ms | 0.713 s | 6.298 s |

The solver checked `urllib3<1.27` separately as a possible repair. No project files were modified. Counting was enabled after the retest. Self-tests are excluded from the feedback log.

## Merry Shipmas peer feedback · 2026-12-21

A V1 tester tried `requests==2.32.0 Python 3.11 and 3.12`. The old report said “version unverified” and suggested an unrelated dependency cap. In a real uv recheck, both interpreters resolved 2.32.0. The report now shows [the withdrawal](https://pypi.org/project/requests/2.32.0/), preserves the exact pin, and offers a comparison without it. The regression also checks that `requests>=2.31.0,<=2.32.0` still selects 2.31.0.

Another tester thought the app link was broken until they found New tab. The launch instructions now lead with that step. These are peer reviews and are tracked separately from external users.

## Release verification · v0.3.0

The [public replay](https://wjy-yimih.github.io/FixProof/) pairs the first matching release of `psf/requests#7328` with two additional checks. One shows the conflicting line, then verifies a proposed edit against all three direct requirements on Python 3.11 and 3.12. The other preserves the warning for an explicitly pinned, withdrawn release. The results come from public metadata and real uv runs. These are internal regression cases and do not count as external feedback.

## External feedback

Record only anonymized, reproducible cases. Link each fix to a regression test and add the result of the follow-up with the user. Leave the rows empty until real feedback arrives.

| Date | Problem and public reproduction | Change or issue | Test and release | User follow-up |
| --- | --- | --- | --- | --- |
