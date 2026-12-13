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
from ..core.parse import HINT, parse
from ..core.render import markdown
from ..telemetry.counter import record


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
        if not text:
            await pending_ack
            return
        if self.counter is not None:
            self.counter.track(sender)
        report = None
        last = self.sessions.get(sid)
        old = last[1] if last and start - last[0] < 1200 else None
        try:
            q = parse(text, old)
            self.sessions[sid] = (start, q)
            self.sessions.move_to_end(sid)
            if len(self.sessions) > 256:
                self.sessions.popitem(last=False)
            async with asyncio.timeout(max(0.01, 13.6 - (time.monotonic() - start))):
                async with self.capacity:
                    report = await verify(q, seconds=13 - (time.monotonic() - start))
                reply = markdown(report, compact=True)
        except ValueError:
            reply = "FixProof · " + HINT
        except Exception:
            reply = "FixProof · VERSION_ONLY_NOT_SOLVED · Verification unavailable. Retry shortly."
        if any(isinstance(it, EndSessionContent) for it in msg.content):
            self.sessions.pop(sid, None)
        ack_start_ms, ack_ms = await pending_ack
        result = ChatMessage(
            timestamp=now(), msg_id=uuid4(), content=[TextContent(type="text", text=reply)]
        )
        async with asyncio.timeout(max(0.01, 19.5 - (time.monotonic() - start))):
            delivery = await ctx.send(sender, result, timeout=4)
        if report is not None:
            elapsed = round((time.monotonic() - start) * 1000)
            await asyncio.to_thread(
                record,
                report,
                self.log_path,
                ack_ms=ack_ms,
                ack_start_ms=ack_start_ms,
                reply_ms=elapsed,
                delivered=getattr(delivery.status, "name", "") == "DELIVERED",
            )
