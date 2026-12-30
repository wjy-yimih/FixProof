"""Command line entry point. File edits are proposed only and output is opt-in."""

import argparse
import asyncio
import json
import math
import os
import sys
from pathlib import Path

from . import __version__
from .core.engine import verify
from .core.manifest import load_manifest
from .core.parse import parse
from .core.planner import plan
from .core.render import markdown
from .core.types import UNKNOWN, PlanState, Report, Status
from .telemetry.counter import record
from .viewer import snapshot, standalone


def output_path(path: Path | None, suffix: str):
    if not path:
        return
    if path.suffix.lower() != suffix or path.exists() or path.is_symlink():
        raise ValueError(f"Choose a new {suffix} file. Existing files are never overwritten.")
    if not path.parent.is_dir():
        raise ValueError("Select an existing output directory.")


def write_new(path: Path, content: bytes):
    try:
        with open(path, "xb", opener=lambda name, flags: os.open(name, flags, 0o600)) as out:
            out.write(content)
    except OSError:
        raise ValueError(
            f"Cannot create the {path.suffix} file. Choose a new writable path."
        ) from None


def verdict(reports: list[Report]) -> int:
    """A repair never erases a failure in the requested, pre-repair check."""
    if any(r.evidence.yanked for r in reports) or any(
        c.status not in (Status.SOLVED, UNKNOWN) for r in reports for c in r.checks
    ):
        return 1
    if any(c.status == UNKNOWN for r in reports for c in r.checks) or any(
        r.plan and r.plan.state == PlanState.BLOCKED for r in reports
    ):
        return 3
    return 0


async def run(args):
    if args.patch and not args.requirements:
        raise ValueError("--patch requires --requirements.")
    if args.requirements and args.follow_up:
        raise ValueError("Run one file plan per command. Put limits directly in the file.")
    for value in (args.timeout, args.solver_timeout):
        if not math.isfinite(value) or value <= 0:
            raise ValueError("Timeouts must be positive finite numbers.")
    output_path(args.patch, ".patch")
    output_path(args.html, ".html")
    q = None
    reports = []
    patch = b""
    options = dict(seconds=args.timeout, solver_seconds=args.solver_timeout)
    for text in [args.query, *args.follow_up]:
        q = parse(text, q)
        if args.requirements:
            try:
                async with asyncio.timeout(8):
                    manifest = await load_manifest(args.requirements)
            except TimeoutError:
                raise ValueError("The public file request timed out. Try a local copy.") from None
            r, patch = await plan(q, manifest, **options)
        else:
            r = await verify(q, **options)
        if os.getenv("FIXPROOF_LOG") and not record(r):
            print("Metrics file unavailable.", file=sys.stderr)
        reports.append(r)
    if args.json:
        data = [r.data() for r in reports]
        print(json.dumps(data if args.follow_up else data[0], ensure_ascii=False, indent=2))
    else:
        for report in reports:
            print(markdown(report))
    if args.html:
        write_new(args.html, standalone(snapshot(reports)))
        print("Portable report written. Open the HTML file in your browser.", file=sys.stderr)
    if args.patch:
        if patch:
            write_new(args.patch, patch)
            print("Verified patch written. The input file is unchanged.", file=sys.stderr)
        else:
            print("No patch written. " + reports[0].plan.summary, file=sys.stderr)
            if reports[0].plan.state == PlanState.BLOCKED:
                return verdict(reports) or 3
    return verdict(reports) if args.check else 0


def main():
    # A third-party project may supply an untrusted .env. Only use explicit process settings.
    ap = argparse.ArgumentParser(
        description="Trace a public Python fix and resolve its dependencies without installing it.",
        allow_abbrev=False,
    )
    ap.add_argument("query", help="'psf/requests#7328 Python 3.11 and 3.12' or a PyPI requirement")
    ap.add_argument("--follow-up", action="append", default=[], help="Recalculate in this session")
    ap.add_argument(
        "-r", "--requirements", metavar="FILE", help="Local public requirements or GitHub blob URL"
    )
    ap.add_argument(
        "--patch", type=Path, help="Write a new .patch after every target passes a recheck"
    )
    ap.add_argument(
        "--check", action="store_true", help="CI exit codes 0 pass, 1 blocked, 2 input, 3 unknown"
    )
    ap.add_argument(
        "--timeout",
        type=float,
        default=15.0,
        help="Seconds per check, including file rechecks (max 15)",
    )
    ap.add_argument("--solver-timeout", type=float, default=12.0)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--html", type=Path, help="Save a portable interactive .html report")
    ap.add_argument("--version", action="version", version="FixProof " + __version__)
    try:
        return asyncio.run(run(ap.parse_args()))
    except ValueError as err:
        ap.error(str(err))


if __name__ == "__main__":
    sys.exit(main())
