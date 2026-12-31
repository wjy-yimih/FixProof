"""Reuse verified TLS roots, with a separate client and cookie jar for each operation."""

import asyncio
import os
import ssl
from functools import lru_cache

import httpx


@lru_cache(maxsize=1)
def _roots(cafile: str | None, capath: str | None) -> ssl.SSLContext:
    # HTTPX observes these two settings. Key the cache on them so a changed
    # trust configuration cannot silently reuse an earlier context.
    return httpx.create_ssl_context(verify=True, trust_env=True)


def verified_context() -> ssl.SSLContext:
    return _roots(os.getenv("SSL_CERT_FILE"), os.getenv("SSL_CERT_DIR"))


def _client() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        verify=verified_context(),
        timeout=httpx.Timeout(6.0, connect=4.0),
        follow_redirects=False,
        headers={"User-Agent": "FixProof (public compatibility check)"},
    )


async def public_client() -> httpx.AsyncClient:
    # TLS root loading and OS proxy discovery can block the Windows event loop.
    return await asyncio.to_thread(_client)
