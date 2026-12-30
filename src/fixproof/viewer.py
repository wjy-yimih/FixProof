"""Build a portable, no-network HTML report with inline, integrity-pinned assets."""

import base64
import hashlib
import html
import json
from datetime import UTC, datetime
from importlib import metadata, resources

from . import __version__
from .core.types import Report


def snapshot(reports: list[Report], *, examples=False) -> dict:
    if not reports:
        raise ValueError("Select at least one report.")
    try:
        uv = metadata.version("uv")
    except metadata.PackageNotFoundError:
        uv = ""
    return {
        "version": __version__,
        "uv": uv,
        "captured": datetime.now(UTC).isoformat(timespec="seconds"),
        "examples": examples,
        "reports": [r.data() for r in reports],
    }


def digest(source: str) -> str:
    return base64.b64encode(hashlib.sha256(source.encode("utf-8")).digest()).decode("ascii")


def standalone(data: dict) -> bytes:
    """Inline JSON is non-executable. Escape markup even inside raw-text script elements."""
    root = resources.files("fixproof").joinpath("assets")
    page, css, js = (
        root.joinpath(name).read_text(encoding="utf-8")
        for name in ("index.html", "site.css", "site.js")
    )
    encoded = (
        json.dumps(data, ensure_ascii=True, separators=(",", ":"), allow_nan=False)
        .replace("<", r"\u003c")
        .replace(">", r"\u003e")
        .replace("&", r"\u0026")
    )
    # Leave a short, human-readable verdict even when scripts are disabled.
    fallback = []
    for report in data["reports"]:
        pin = report["query"]["package"] + " " + report["evidence"]["version"]
        status = " · ".join(f"Python {c['python']} {c['status']}" for c in report["checks"])
        if report["evidence"]["yanked"]:
            status = "YANKED · " + status
        fallback.append(f"<p><strong>{html.escape(pin)}</strong> · {html.escape(status)}</p>")
    for marker, value in (
        ("CSS_HASH", digest(css)),
        ("JS_HASH", digest(js)),
        ("CSS_SOURCE", css),
        ("JS_SOURCE", js),
        ("FALLBACK", "\n".join(fallback)),
        ("REPORT_DATA", encoded),
    ):
        page = page.replace("{{" + marker + "}}", value)
    return page.encode("utf-8")
