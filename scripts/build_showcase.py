"""Record public evidence, then render the same single-file viewer shipped in the wheel."""

import argparse
import asyncio
import json
from pathlib import Path

from fixproof.core.engine import verify
from fixproof.core.manifest import load_manifest
from fixproof.core.parse import parse
from fixproof.core.planner import plan
from fixproof.core.types import PlanState, Status
from fixproof.viewer import snapshot, standalone

ROOT = Path(__file__).resolve().parents[1]
RECORD = ROOT / "reports" / "showcase.json"


async def collect():
    trace = await verify(parse("psf/requests#7328 Python 3.9 and 3.11"))
    manifest = await load_manifest(str(ROOT / "examples" / "requirements.txt"))
    conflict, diff = await plan(parse("psf/requests#7328 Python 3.11 and 3.12"), manifest)
    withdrawn = await verify(parse("requests==2.32.0 Python 3.11 and 3.12"))
    for report in (trace, conflict, withdrawn):
        print(
            report.query.package,
            report.evidence.version,
            report.elapsed_ms,
            "ms",
            *(f"{c.python} {c.status}" for c in report.checks),
        )
    if not (
        trace.evidence.tag == "v2.34.0"
        and trace.evidence.sha.startswith("ef439eb7")
        and [c.status for c in trace.checks] == [Status.PYTHON_INCOMPATIBLE, Status.SOLVED]
        and all(c.status == Status.CONFLICT for c in conflict.checks)
        and conflict.plan.state == PlanState.VERIFIED
        and len(conflict.plan.edits) == 1
        and all(c.status == Status.SOLVED for c in conflict.plan.rechecks)
        and diff
        and withdrawn.evidence.yanked
        and all(c.status == Status.SOLVED for c in withdrawn.checks)
    ):
        raise SystemExit("Live verification differed from the demo. Previous snapshot preserved.")
    return snapshot([trace, conflict, withdrawn], examples=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--offline", action="store_true", help="Re-render the checked-in results")
    args = ap.parse_args()
    data = json.loads(RECORD.read_text(encoding="utf8")) if args.offline else asyncio.run(collect())
    page = standalone(data)
    if not args.offline:
        RECORD.write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf8", newline="\n"
        )
    docs = ROOT / "docs"
    docs.mkdir(exist_ok=True)
    (docs / ".nojekyll").touch()
    (docs / "index.html").write_bytes(page)
    print("Built docs/index.html", len(page), "bytes")


if __name__ == "__main__":
    main()
