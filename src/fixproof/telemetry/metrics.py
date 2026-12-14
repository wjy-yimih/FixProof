"""Production-only aggregate counts, independent of JSONL retention and event delivery."""

import hmac
import os
import sqlite3
from collections import Counter
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

from ..core.types import Status
from .counter import enabled

MODES = ("pr", "constraint_followup", "package", "unparsed", "welcome")
MISSES = {
    "repo_only",
    "missing_python",
    "multiple_refs",
    "python_range",
    "too_many_limits",
    "unsupported_input",
    "too_long",
    "free_text",
    "unsupported_requirement",
}
REASONS = MISSES | {
    "timeout",
    "access_or_rate_limit",
    "missing_metadata",
    "source_only",
    "resolver",
    "evidence",
    "ack_failed",
    "delivery_failed",
    "internal",
}
VERDICTS = {s.value for s in Status}


def local_id(sender):
    """Domain separation prevents linking local digests to the official counter."""
    key = os.getenv("MS_INGEST_KEY", "").strip()
    project = os.getenv("MS_PROJECT_ID", "").strip()
    if not (enabled() and key and project and sender.strip()):
        return None
    data = f"fixproof:metrics:v1:{project}:fetch:{sender.strip()}".encode()
    return hmac.digest(key.encode(), data, "sha256")[:16]


def classify(report):
    verdicts, reasons = set(), set()
    if report:
        for row in report.checks:
            verdicts.add(row.status.value)
            if row.status != Status.VERSION_ONLY_NOT_SOLVED:
                continue
            reason = row.reason.lower()
            if "deadline" in reason or "timed out" in reason:
                reasons.add("timeout")
            elif "http 429" in reason or "http 403" in reason:
                reasons.add("access_or_rate_limit")
            elif "http 404" in reason or "no non-yanked" in reason:
                reasons.add("missing_metadata")
            elif report.evidence.source_only:
                reasons.add("source_only")
            elif "resolver" in reason or "wheel" in reason or "uv " in reason:
                reasons.add("resolver")
            else:
                reasons.add("evidence")
    return verdicts, reasons


def record_turn(identity, mode, elapsed, verdicts, reasons):
    """One transaction per unique text envelope. Durations are a millisecond histogram."""
    if not identity or mode not in MODES:
        return
    base = Path(os.getenv("STATE_DIRECTORY") or "runtime")
    try:
        base.mkdir(exist_ok=True, parents=True, mode=0o700)
        with closing(sqlite3.connect(base / "metrics.sqlite3", timeout=2)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS people (digest BLOB PRIMARY KEY) WITHOUT ROWID")
            db.execute("CREATE TABLE IF NOT EXISTS start (id INTEGER PRIMARY KEY, utc TEXT)")
            db.execute(
                "CREATE TABLE IF NOT EXISTS totals "
                "(mode TEXT, bucket TEXT, label TEXT, n INTEGER, PRIMARY KEY(mode,bucket,label)) WITHOUT ROWID"
            )
            db.execute(
                "INSERT OR IGNORE INTO start VALUES(1,?)",
                (datetime.now(UTC).isoformat(timespec="seconds"),),
            )
            db.execute("INSERT OR IGNORE INTO people VALUES(?)", (identity,))
            data = [(mode, "ms", str(elapsed))]
            data.extend((mode, "verdict", x) for x in verdicts & VERDICTS)
            data.extend((mode, "reason", x) for x in reasons & REASONS)
            db.executemany(
                "INSERT INTO totals VALUES(?,?,?,1) ON CONFLICT(mode,bucket,label) DO UPDATE SET n=n+1",
                data,
            )
    except (OSError, sqlite3.Error):
        print("Local metrics write unavailable.", flush=True)


def latency(hist):
    n = sum(hist.values())
    if not n:
        return "0", "-", "-"
    rank1, rank2 = (n - 1) // 2, n // 2
    total = 0
    for k in sorted(hist):
        if total <= rank1 < total + hist[k]:
            a = k
        total += hist[k]
        if total > rank2:
            return str(n), f"{(a + k) / 2:g}", str(max(hist))


def counts(values):
    return ", ".join(f"{k}={v}" for k, v in sorted(values.items())) or "-"


def summary(path):
    """Only read aggregate counts. Never fetch any individual digest."""
    people = 0
    since = None
    hist = {m: Counter() for m in MODES}
    reasons = {m: Counter() for m in MODES}
    verdicts = {m: Counter() for m in MODES}
    misses = Counter()
    if path.exists():
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
            db.execute("BEGIN")
            people = db.execute("SELECT COUNT(*) FROM people").fetchone()[0]
            since = db.execute("SELECT MIN(utc) FROM start").fetchone()[0]
            for mode, kind, k, n in db.execute("SELECT mode,bucket,label,n FROM totals"):
                if mode not in MODES or type(n) is not int or n <= 0:
                    continue
                if kind == "ms" and k.isascii() and k.isdecimal() and len(k) < 10:
                    hist[mode][int(k)] += n
                if kind == "reason" and k in REASONS:
                    reasons[mode][k] += n
                    if k in MISSES:
                        misses[k] += n
                if kind == "verdict" and k in VERDICTS:
                    verdicts[mode][k] += n
    stamp = (
        datetime.fromisoformat(since).isoformat(timespec="seconds")
        if since
        else "waiting for first turn"
    )
    lines = [
        f"v0.1.4+ | first recorded UTC: {stamp}",
        f"Unique senders (local estimate): {people}",
        f"{'mode':<21} {'calls':>6} {'p50_ms':>9} {'max_ms':>9}  issues",
    ]
    for m in MODES:
        n, p50, peak = latency(hist[m])
        lines.append(f"{m:<21} {n:>6} {p50:>9} {peak:>9}  {counts(reasons[m])}")
        if verdicts[m]:
            lines.append("  outcomes: " + counts(verdicts[m]))
    lines.append("Parse misses: " + counts(misses))
    return "\n".join(lines)


def main():
    try:
        print(summary(Path("/var/lib/fixproof/metrics.sqlite3")))
    except (OSError, sqlite3.Error, ValueError, TypeError):
        raise SystemExit(
            "Metrics unavailable. Check service storage and read permissions."
        ) from None
