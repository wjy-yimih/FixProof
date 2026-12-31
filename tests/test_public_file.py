"""Use an immutable public example and a real primary timeout for fallback coverage."""

import ssl
from pathlib import Path

import httpx
import pytest

from fixproof.core.manifest import fetch_manifest, load_manifest, retryable
from fixproof.core.network import public_client, verified_context

# Pin this test to the published fixture so it can run before the next release.
PUBLIC = (
    "https://github.com/wjy-yimih/FixProof/blob/"
    "a430513ce2298265e175c0708e0e16f14e9de60b/examples/requirements.txt"
)


async def test_verified_roots_are_reused_but_clients_are_isolated():
    tls = verified_context()
    assert tls is verified_context() and tls.check_hostname and tls.verify_mode == ssl.CERT_REQUIRED
    async with await public_client() as first, await public_client() as second:
        assert first is not second
        assert not first.follow_redirects and not second.follow_redirects
        assert "Authorization" not in first.headers and "Authorization" not in second.headers
        first.cookies.set("scope", "one")
        assert "scope" not in second.cookies


def test_only_transient_responses_can_trigger_a_fallback():
    for status in (301, 302, 307, 308, 400, 401, 403, 404, 413, 429):
        assert not retryable(status, httpx.Headers())
    for status in (408, 500, 502, 503, 504):
        assert retryable(status, httpx.Headers())
        assert not retryable(status, httpx.Headers({"Retry-After": "3"}))


@pytest.mark.live
async def test_live_anonymous_contents_fallback_preserves_bytes():
    # An immediate deadline cancels the primary read before a network response
    # can arrive. The second request uses the real unauthenticated Contents API.
    remote = await fetch_manifest(PUBLIC, primary_seconds=0.0)
    root = Path(__file__).resolve().parents[1]
    local = await load_manifest(str(root / "examples" / "requirements.txt"))
    assert remote.lines == local.lines and remote.entries == local.entries
    assert remote.entries["urllib3"].spec == "urllib3<1.20"
