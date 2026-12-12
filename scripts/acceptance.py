"""Run four checks via the CLI, assert live results and preserve complete reports."""

import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from fixproof.core.render import markdown
from fixproof.core.types import Check, Evidence, Query, Report, Status

DEMO = "Can the judges install the fix in psf/requests#7328 on Python 3.9? Check Python 3.11 too."


def cli(text, *opts):
    command = [sys.executable, "-m", "fixproof.cli", text, *opts, "--json"]
    start = time.monotonic()
    run = subprocess.run(
        command,
        check=True,
        capture_output=True,
        encoding="utf-8",
        timeout=39,
        env={**os.environ, "PYTHONUTF8": "1"},
    )
    print(f"CLI {time.monotonic() - start:.2f}s | {text!r} {opts!r}")
    return json.loads(run.stdout)


def decode(obj):
    return Report(
        Query(**obj["query"]),
        Evidence(**obj["evidence"]),
        [Check(**{**c, "status": Status(c["status"])}) for c in obj["checks"]],
        obj["elapsed_ms"],
        obj["platform"],
    )


def main():
    out = Path("reports")
    out.mkdir(exist_ok=True)
    cases = cli(DEMO, "--follow-up", "add constraint urllib3<1.20")
    cases.append(cli("requests==2.34.0 Python 3.11", "--solver-timeout", "0.002"))
    cases.append(cli("requests==2.34.0\nurllib3<2\nPython 3.11"))
    titles = [
        "PR to first stable release",
        "Same session · add urllib3<1.20",
        "Forced 2 ms solver deadline · real PyPI metadata",
        "Direct requirements · urllib3<2",
    ]
    expected = [
        ["PYTHON_INCOMPATIBLE", "SOLVED"],
        ["PYTHON_INCOMPATIBLE", "CONFLICT"],
        ["VERSION_ONLY_NOT_SOLVED"],
        ["SOLVED"],
    ]
    doc = [
        "# FixProof · Live CLI acceptance",
        datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "Four real queries using public APIs and uv. The third deliberately shortens the resolver deadline.",
    ]
    ok = True
    for idx, (c, title, want) in enumerate(zip(cases, titles, expected, strict=True), 1):
        r = decode(c)
        actual = [x.status.value for x in r.checks]
        passed = actual == want and r.elapsed_ms < 20000 and r.evidence.version == "2.34.0"
        if idx < 3:
            passed &= r.evidence.tag == "v2.34.0" and r.evidence.sha.startswith("ef439eb7")
        if idx == 2:
            passed &= r.checks[1].repair_verified and "urllib3<1.20" in r.checks[1].reason
        if idx == 3:
            passed &= "deadline" in r.checks[0].reason and not r.checks[0].pins
        if idx == 4:
            passed &= r.checks[0].pins.get("urllib3", "").startswith("1.")
        print(f"{'PASS' if passed else 'FAIL'} {idx} | {r.elapsed_ms} ms | {', '.join(actual)}")
        doc.extend([f"## {idx} · {title}", markdown(r)])
        ok &= passed
    rendered = "\n\n".join(doc)
    print(rendered)
    if not ok:
        raise SystemExit("Live check failed. Report was not promoted.")
    (out / "acceptance.md").write_text(rendered, encoding="utf8")
    (out / "acceptance.json").write_text(
        json.dumps(cases, indent=2, ensure_ascii=False) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    main()
