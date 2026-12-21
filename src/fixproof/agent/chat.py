"""Transport-independent ACP handler shared by the uAgent and local loopback test."""

import asyncio
import hmac
import os
import re
import secrets
import time
from collections import OrderedDict
from datetime import UTC, datetime
from uuid import uuid4

from uagents_core.contrib.protocols.chat import (
    ChatAcknowledgement,
    ChatMessage,
    EndSessionContent,
    StartSessionContent,
    TextContent,
)

from ..core.engine import verify
from ..core.parse import parse
from ..core.render import markdown
from ..telemetry.counter import record
from ..telemetry.metrics import classify, local_id, record_turn
from .guidance import WELCOME, follow_up, guide, is_welcome


def now():
    return datetime.now(UTC)


def strip_recipient(text, address, handle):
    """Remove only the leading ASI:One routing mention for this specific uAgent."""
    recipients = {address.lower(), handle.lower().strip().lstrip("@")}
    match = re.match(r"^@([a-zA-Z0-9_-]+)(?=\s|$)", text)
    if match and match[1].lower() in recipients:
        return text[match.end() :].strip()
    return text


class Chat:
    def __init__(self, counter=None, log_path=None):
        self.counter = counter
        self.log_path = log_path
        self.salt = secrets.token_bytes(32)
        self.sessions = OrderedDict()
        self.seen = OrderedDict()
        self.capacity = asyncio.Semaphore(6)

    async def handle(self, ctx, sender, msg):
        start = time.monotonic()
        ack = ChatAcknowledgement(timestamp=now(), acknowledged_msg_id=msg.msg_id)

        # The ACK must precede state changes, telemetry, parsing and all network lookups.
        async def acknowledge():
            sent_ms = round((time.monotonic() - start) * 1000)
            try:
                async with asyncio.timeout(5):
                    receipt = await ctx.send(sender, ack, timeout=4)
                    if receipt.status.value != "failed":
                        return sent_ms, round((time.monotonic() - start) * 1000)
            except (TimeoutError, OSError):
                pass
            return sent_ms, None

        # Start the outbound ACK before parsing. Let the resolver run while
        # the transport confirms delivery, then await the ACK before replying.
        pending_ack = asyncio.create_task(acknowledge())
        await asyncio.sleep(0)
        sid = hmac.digest(self.salt, f"{sender}:{ctx.session}".encode(), "sha256")
        key = (sid, msg.msg_id)
        if key in self.seen:
            await pending_ack
            return
        self.seen[key] = True
        if len(self.seen) > 2048:
            self.seen.popitem(last=False)
        if any(isinstance(item, (StartSessionContent, EndSessionContent)) for item in msg.content):
            self.sessions.pop(sid, None)
        text = " ".join(
            item.text.strip() for item in msg.content if isinstance(item, TextContent)
        ).strip()
        text = strip_recipient(text, ctx.agent.address, os.getenv("AGENT_HANDLE") or "fixproof")
        # Control-only envelopes still get an ACK, never a welcome or a ping.
        if not any(isinstance(it, TextContent) for it in msg.content):
            await pending_ack
            return
        identity = None
        if self.counter is not None and text:
            self.counter.track(sender)
            identity = local_id(sender)
        report = None
        last = self.sessions.get(sid)
        old = last[1] if last and start - last[0] < 1200 else None
        mode = "welcome"
        issues = set()
        reply = WELCOME
        if not is_welcome(text, old):
            try:
                q = parse(text, old)
            except ValueError:
                mode = "unparsed"
                issue, reply = guide(text)
                issues.add(issue)
            else:
                mode = (
                    "constraint_followup" if q.limit_followup else ("pr" if q.repo else "package")
                )
                self.sessions[sid] = (start, q)
                self.sessions.move_to_end(sid)
                if len(self.sessions) > 256:
                    self.sessions.popitem(last=False)
                try:
                    async with asyncio.timeout(max(0.01, 13.6 - (time.monotonic() - start))):
                        async with self.capacity:
                            report = await verify(q, seconds=13 - (time.monotonic() - start))
                        reply = markdown(report, compact=True) + follow_up(report)
                except Exception as exc:
                    issues.add("timeout" if isinstance(exc, TimeoutError) else "internal")
                    reply = "FixProof · VERSION_ONLY_NOT_SOLVED · Verification unavailable. Retry shortly."
        if any(isinstance(it, EndSessionContent) for it in msg.content):
            self.sessions.pop(sid, None)
        ack_start_ms, ack_ms = await pending_ack
        if ack_ms is None:
            issues.add("ack_failed")
        result = ChatMessage(
            timestamp=now(), msg_id=uuid4(), content=[TextContent(type="text", text=reply)]
        )
        delivered = False
        try:
            async with asyncio.timeout(max(0.01, 19.5 - (time.monotonic() - start))):
                delivery = await ctx.send(sender, result, timeout=4)
                delivered = getattr(delivery.status, "name", "") == "DELIVERED"
        except (TimeoutError, OSError):
            pass
        finally:
            elapsed = round((time.monotonic() - start) * 1000)
            if not delivered:
                issues.add("delivery_failed")
            if identity:
                verdicts, reasons = classify(report)
                await asyncio.to_thread(
                    record_turn, identity, mode, elapsed, verdicts, issues | reasons
                )
            if report is not None:
                await asyncio.to_thread(
                    record,
                    report,
                    self.log_path,
                    ack_ms=ack_ms,
                    ack_start_ms=ack_start_ms,
                    reply_ms=elapsed,
                    delivered=delivered,
                )
