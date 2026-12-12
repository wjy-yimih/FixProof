import asyncio
import platform
import time
from collections import OrderedDict
from copy import deepcopy

import httpx

from .evidence import Stop, lookup, parallel
from .solver import solve
from .types import UNKNOWN, Check, Evidence, Report, Status


def degraded(q, ev, reason, status=UNKNOWN):
    advice = "Retry after the evidence becomes available."
    if status == Status.UNRELEASED:
        advice = "Wait for a verified stable distribution or inspect backport evidence."
    if status == Status.NOT_MERGED:
        advice = "Recheck after the PR is merged."
    return [Check(py, status, reason, advice) for py in q.pythons]


# Cache only verified public metadata, never verdicts or private input.
_public = OrderedDict()


async def metadata(q, ev):
    key = (q.package, q.spec, q.kind, q.repo, q.ref)
    saved = _public.get(key)
    if saved and time.monotonic() - saved[0] < 120:
        clone = deepcopy(saved[1])
        clone.notes.append("Public metadata reused for at most 120 seconds. Resolver rerun.")
        return clone, saved[2]
    # TLS roots and OS proxy discovery may block the Windows event loop.
    client = await asyncio.to_thread(
        httpx.AsyncClient,
        timeout=httpx.Timeout(6.0, connect=4.0),
        follow_redirects=False,
        headers={"User-Agent": "FixProof/0.1 (public compatibility check)"},
    )
    async with client:
        deps = await lookup(client, q, ev)
    _public[key] = (time.monotonic(), deepcopy(ev), deps)
    _public.move_to_end(key)
    if len(_public) > 128:
        _public.popitem(last=False)
    return ev, deps


async def verify(q, *, seconds=15.0, solver_seconds=12.0):
    start = time.monotonic()
    duration = min(15.0, max(0.001, seconds))
    ev = Evidence()
    try:
        async with asyncio.timeout(duration):
            ev, deps = await metadata(q, ev)
            remaining = min(solver_seconds, start + duration - time.monotonic() - 0.15)
            checks = await parallel(*(solve(q, ev, deps, py, remaining) for py in q.pythons))
    except Stop as exc:
        checks = degraded(q, ev, str(exc), exc.status)
    except httpx.TimeoutException:
        checks = degraded(q, ev, "Public metadata request timed out twice. No result inferred.")
    except TimeoutError:
        checks = degraded(q, ev, "Evidence or solver deadline reached. No result inferred.")
    except (httpx.HTTPError, ValueError, KeyError, TypeError, OSError) as exc:
        checks = degraded(
            q, ev, "Public metadata could not be verified (" + type(exc).__name__ + ")."
        )
    return Report(
        q,
        ev,
        checks,
        round((time.monotonic() - start) * 1000),
        platform.system() + " " + platform.machine(),
    )
