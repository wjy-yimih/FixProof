"""Read-only public metadata. Missing or ambiguous evidence never becomes a verdict."""

import asyncio
import os
from urllib.parse import quote, urlsplit

import httpx
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name
from packaging.version import InvalidVersion, Version

from .types import UNKNOWN, Evidence, Query, Status


class Stop(Exception):
    def __init__(self, reason, status=UNKNOWN):
        super().__init__(reason)
        self.status = status


def ver(value):
    try:
        return Version(value)
    except InvalidVersion:
        return None


def stable(v):
    return v is not None and not v.is_prerelease and not v.is_devrelease and not v.local


def published(files):
    return [
        f for f in files if not f.get("yanked") and f.get("packagetype") in ("bdist_wheel", "sdist")
    ]


async def get(client, url):
    headers = {}
    if url.startswith("https://api.github.com/"):
        headers["Accept"] = "application/vnd.github+json"
        token = os.getenv("GITHUB_TOKEN", "").strip()
        if token:
            headers["Authorization"] = "Bearer " + token
    r = await client.get(url, headers=headers)
    if not r.is_success:
        where = "GitHub" if "github.com" in url else "PyPI"
        raise Stop(f"{where} HTTP {r.status_code}. Metadata unavailable or rate limited.")
    return r.json()


async def matching_release(client, q, ev):
    root = f"https://api.github.com/repos/{q.repo}"
    web = f"https://github.com/{q.repo}"
    ispr = q.kind == "pr"
    ev.urls["PR" if ispr else "Commit"] = f"{web}/{'pull' if ispr else 'commit'}/{q.ref}"
    ev.urls["Releases"] = f"{web}/releases"
    data, rel = await parallel(
        get(client, root + ("/pulls/" if ispr else "/commits/") + q.ref),
        get(client, root + "/releases?per_page=50"),
    )
    if ispr and not data.get("merged"):
        raise Stop("PR is not merged. No merge commit to verify.", Status.NOT_MERGED)
    ev.sha = data["merge_commit_sha"] if ispr else data["sha"]
    when = data["merged_at"] if ispr else data["commit"]["committer"]["date"]
    ev.notes.append(
        "Stable GitHub releases by publication time. Ancestry cannot rule out a cherry-pick, backport or later revert."
    )
    if not ev.sha or not when or not rel:
        raise Stop("No usable commit or release history.")
    if len(rel) == 50 and min(r["published_at"] for r in rel if r.get("published_at")) > when:
        raise Stop("Commit predates the bounded release window. Earliest inclusion is unknown.")
    versions = []
    for item in rel:
        date = item.get("published_at")
        if item["draft"] or item["prerelease"] or not date or date < when:
            continue
        tag = item["tag_name"]
        number = ver(tag)
        if number is None:
            raise Stop("Release tag is not a Python version. Manual mapping needed.")
        if stable(number):
            versions.append((date, tag, str(number)))

    async def check(tag):
        cmp = ev.sha + "..." + quote(tag, safe="")
        url = f"{root}/compare/{cmp}?per_page=1"
        result = await get(client, url)
        if result.get("status") not in ("ahead", "identical", "behind", "diverged"):
            raise Stop("GitHub returned incomplete ancestry.")
        return (
            result["status"] in ("ahead", "identical")
            and result["merge_base_commit"]["sha"] == ev.sha
        )

    ordered = sorted(versions)
    for i in range(0, min(len(ordered), 9), 3):
        batch = ordered[i : i + 3]
        matches = await asyncio.gather(*(check(t[1]) for t in batch), return_exceptions=True)
        for (_, tag, v), hit in zip(batch, matches):
            if isinstance(hit, BaseException):
                raise hit
            if hit:
                ev.tag = tag
                ev.urls["Ancestry"] = f"{web}/compare/{ev.sha}...{quote(tag, safe='')}"
                return v
    if len(ordered) > 9:
        raise Stop("Comparison budget exhausted. Earliest inclusion is unconfirmed.")
    raise Stop(
        "No stable GitHub release containing this exact commit was found. A backport may exist.",
        Status.UNRELEASED,
    )


async def parallel(*calls):
    tasks = [asyncio.create_task(c) for c in calls]
    try:
        return await asyncio.gather(*tasks)
    finally:
        for t in tasks:
            if not t.done():
                t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


async def lookup(client: httpx.AsyncClient, q: Query, ev: Evidence):
    index = f"https://pypi.org/pypi/{q.package}"
    ev.urls["PyPI"] = index + "/json"
    if q.repo:
        version, meta = await parallel(
            matching_release(client, q, ev), get(client, index + "/json")
        )
        urls = (meta["info"].get("project_urls") or {}).values()

        def same_repo(url):
            parsed = urlsplit(url or "")
            path = "/".join(parsed.path.strip("/").split("/")[:2]).lower().removesuffix(".git")
            return parsed.hostname == "github.com" and path == q.repo

        if not any(same_repo(u) for u in urls):
            raise Stop("PyPI project URLs do not verify the repository. Check the mapping.")
    else:
        meta = await get(client, index + "/json")
        spec = Requirement(q.spec).specifier
        candidates = [
            (ver(s), s)
            for s, files in meta["releases"].items()
            if stable(ver(s)) and spec.contains(s) and published(files)
        ]
        if not candidates:
            raise Stop("No non-yanked stable PyPI target satisfies this requirement.")
        version = max(candidates)[1]
        ev.notes.append(
            "Target = newest non-yanked stable version within the requested range. No automatic downgrade."
        )
    available = meta["releases"]
    name = next((s for s in available if ver(s) == Version(version)), None)
    ev.version = name or version
    if name is None:
        raise Stop(
            "Matching GitHub tag is not published under this version on PyPI.", Status.UNRELEASED
        )
    ev.urls["PyPI"] = f"{index}/{name}/json"
    exact = meta if meta["info"]["version"] == name else await get(client, ev.urls["PyPI"])
    if canonicalize_name(exact["info"]["name"]) != q.package or ver(
        exact["info"]["version"]
    ) != Version(name):
        raise Stop("PyPI identity mismatch.")
    ev.requires_python = exact["info"].get("requires_python") or ""
    files = published(exact["urls"])
    if not files:
        raise Stop("Release withdrawn or missing distributions.")
    ev.source_only = all(f["packagetype"] == "sdist" for f in files)
    if q.repo:
        ev.notes.append(
            "Tag and PyPI version matched. Artifact provenance has not been independently audited."
        )
    return exact["info"].get("requires_dist") or []
