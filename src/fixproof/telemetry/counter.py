"""Event counters never receive prompts, credentials in URLs or unkeyed addresses."""

import asyncio
import hmac
import json
import os
from datetime import UTC, datetime
from pathlib import Path

import httpx

from ..core.types import Status

ENDPOINT = "https://app.merryshipmas.com/api/v1/public/users"


def payload(project_id: str, key: str, sender: str):
    project_id, key, sender = project_id.strip(), key.strip(), sender.strip()
    if not all([project_id, key, sender]):
        raise ValueError("Missing counter configuration.")
    digest = hmac.digest(key.encode(), f"{project_id}:fetch:{sender}".encode(), "sha256").hex()
    return dict(project_id=project_id, channel="fetch", hashed_person_id="u_" + digest[:24])


def enabled():
    return os.getenv("MS_TELEMETRY_ENABLED", "").strip().lower() == "true"


async def post(sender):
    if not enabled():
        return False
    project = os.getenv("MS_PROJECT_ID", "").strip()
    key = os.getenv("MS_INGEST_KEY", "").strip()
    endpoint = (os.getenv("MS_USERS_ENDPOINT") or ENDPOINT).strip()
    if not project or not key or not sender.strip() or endpoint != ENDPOINT:
        return False
    try:
        async with asyncio.timeout(3):
            client = await asyncio.to_thread(httpx.AsyncClient, timeout=3, follow_redirects=False)
            async with client:
                r = await client.post(
                    endpoint,
                    headers={"Content-Type": "application/json", "X-MS-Ingest-Key": key},
                    json=payload(project, key, sender),
                )
            return r.is_success
    except (OSError, ValueError, httpx.HTTPError, TimeoutError):
        return False


class Counter:
    def __init__(self):
        self.tasks = set()
        self.delivered = 0
        self.skipped_or_failed = 0

    def track(self, sender):
        if not enabled():
            return

        async def send():
            if await post(sender):
                self.delivered += 1
            else:
                self.skipped_or_failed += 1

        if len(self.tasks) >= 32:
            self.skipped_or_failed += 1
            return
        task = asyncio.create_task(send())
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)


def record(report, path=None, *, ack_start_ms=None, ack_ms=None, reply_ms=None, delivered=None):
    """Allowlisted metrics only. No raw requirements, identifiers, URLs, response text or tokens."""
    dst = Path(path or os.getenv("FIXPROOF_LOG") or "runtime/trials.jsonl")
    q = report.query
    obj = dict(
        utc=datetime.now(UTC).isoformat(timespec="seconds"),
        mode=q.kind,
        params=dict(
            platform=q.platform,
            python=q.pythons,
            limit_count=len(q.limits),
            target_pinned="==" in q.spec,
        ),
        elapsed_ms=report.elapsed_ms,
        outcomes=[
            dict(
                python=c.python,
                status=c.status.value,
                passed=c.status == Status.SOLVED,
                verified_repair=c.repair_verified,
                solver_ms=c.solve_ms,
            )
            for c in report.checks
        ],
    )
    if reply_ms is not None:
        obj["acp"] = dict(
            ack_start_ms=ack_start_ms, ack_ms=ack_ms, reply_ms=reply_ms, delivered=delivered
        )
    try:
        dst.parent.mkdir(parents=True, exist_ok=True)
        with dst.open("a", encoding="utf8") as out:
            out.write(json.dumps(obj, separators=(",", ":")) + "\n")
        return True
    except OSError:
        return False
