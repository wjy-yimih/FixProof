import argparse
import asyncio
import json
import sys

from dotenv import load_dotenv

from .core.engine import verify
from .core.parse import parse
from .core.render import markdown
from .telemetry.counter import record


async def run(args):
    q = None
    out = []
    for text in [args.query, *args.follow_up]:
        q = parse(text, q)
        r = await verify(q, seconds=args.timeout, solver_seconds=args.solver_timeout)
        if not record(r):
            print("Metrics file unavailable.", file=sys.stderr)
        if args.json:
            out.append(r.data())
        else:
            print(markdown(r))
    if args.json:
        print(json.dumps(out if args.follow_up else out[0], ensure_ascii=False, indent=2))


def main():
    load_dotenv(".env", override=False)
    ap = argparse.ArgumentParser(
        description="Check public package constraints without installing anything."
    )
    ap.add_argument("query")
    ap.add_argument("--follow-up", action="append", default=[])
    ap.add_argument("--timeout", type=float, default=15.0)
    ap.add_argument("--solver-timeout", type=float, default=12.0)
    ap.add_argument("--json", action="store_true")
    try:
        asyncio.run(run(ap.parse_args()))
    except ValueError as err:
        ap.error(str(err))


if __name__ == "__main__":
    main()
