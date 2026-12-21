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


def published(files, *, include_yanked=False):
    return [
        f
        for f in files
        if (include_yanked or not f.get("yanked"))
        and f.get("packagetype") in ("bdist_wheel", "sdist")
    ]


def exact_pin(spec):
    """Only an explicit stable == pin may opt into resolving a withdrawn release."""
    if len(spec) == 1:
        clause = next(iter(spec))
        if clause.operator == "==" and "*" not in clause.version and stable(ver(clause.version)):
            return clause.version
    return None


async def get(client, url):
    headers = {}
    if url.startswith("https://api.github.com/"):
        headers["Accept"] = "application/vnd.github+json"
        token = os.getenv("GITHUB_TOKEN", "").strip()
        if token:
            headers["Authorization"] = "Bearer " + token
    # One retry for transient read/connect failures. The outer deadline still wins.
    try:
        r = await client.get(url, headers=headers)
    except (httpx.TimeoutException, httpx.ConnectError, httpx.RemoteProtocolError):
        await asyncio.sleep(0.08)
        r = await client.get(url, headers=headers)
    else:
        if r.status_code in (502, 503, 504) and not r.headers.get("retry-after"):
            await asyncio.sleep(0.15)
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
    if ispr and data.get("merged") is None:
        raise Stop("PR merge status was not supplied.")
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
    # Most fixes ship in the first candidate. Fetch its PyPI evidence in parallel.
    # Check later tags only if the earlier ones do not contain the commit.
    for start, stop in ((0, 1), (1, 3), (3, 6), (6, 9)):
        batch = ordered[start:stop]
        if not batch:
            break
        first_url = f"https://pypi.org/pypi/{q.package}/{batch[0][2]}/json"
        results = await asyncio.gather(
            *(check(t[1]) for t in batch), get(client, first_url), return_exceptions=True
        )
        for pos, (_, tag, v) in enumerate(batch):
            hit = results[pos]
            if isinstance(hit, BaseException):
                raise hit
            if hit:
                ev.tag = tag
                ev.urls["Ancestry"] = f"{web}/compare/{ev.sha}...{quote(tag, safe='')}"
                exact = results[-1] if pos == 0 and isinstance(results[-1], dict) else None
                return v, exact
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
    pin = None if q.repo else exact_pin(Requirement(q.spec).specifier)
    if pin:
        # The version endpoint is smaller and preserves explicitly pinned yanked releases.
        ev.urls["PyPI"] = f"{index}/{pin}/json"
        try:
            exact = await get(client, ev.urls["PyPI"])
        except Stop as exc:
            if not str(exc).startswith("PyPI HTTP 404."):
                raise
            # PEP 440 equivalent spellings (e.g. 1.0 and 1.0.0) can have different URLs.
            meta = await get(client, index + "/json")
            canonical = next((s for s in meta["releases"] if ver(s) == Version(pin)), None)
            if not canonical:
                raise Stop(f"PyPI lists no release matching {q.package}=={pin}. Check the pin.")
            ev.urls["PyPI"] = f"{index}/{canonical}/json"
            exact = await get(client, ev.urls["PyPI"])
        name = pin
    elif q.repo:
        (version, prefetched), meta = await parallel(
            matching_release(client, q, ev), get(client, index + "/json")
        )
        urls = (meta["info"].get("project_urls") or {}).values()

        def same_repo(url):
            parsed = urlsplit(url or "")
            path = "/".join(parsed.path.strip("/").split("/")[:2]).lower().removesuffix(".git")
            return parsed.hostname == "github.com" and path == q.repo

        if not any(same_repo(u) for u in urls):
            raise Stop("PyPI project URLs do not verify the repository. Check the mapping.")
        name = next((s for s in meta["releases"] if ver(s) == Version(version)), None)
        if name is None:
            ev.version = version
            raise Stop(
                "Matching GitHub tag is not published under this version on PyPI.",
                Status.UNRELEASED,
            )
        ev.urls["Tag"] = f"https://github.com/{q.repo}/releases/tag/{quote(ev.tag, safe='')}"
        ev.urls["PyPI"] = f"{index}/{name}/json"
        exact = prefetched or (
            meta if meta["info"]["version"] == name else await get(client, ev.urls["PyPI"])
        )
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
        name = max(candidates)[1]
        ev.notes.append(
            "Target = newest non-yanked stable version within the requested range. No automatic downgrade."
        )
        ev.urls["PyPI"] = f"{index}/{name}/json"
        exact = meta if meta["info"]["version"] == name else await get(client, ev.urls["PyPI"])
    if canonicalize_name(exact["info"]["name"]) != q.package or ver(
        exact["info"]["version"]
    ) != Version(name):
        raise Stop("PyPI identity mismatch.")
    ev.version = exact["info"]["version"]
    ev.requires_python = exact["info"].get("requires_python") or ""
    files = published(exact["urls"])
    if not files:
        files = published(exact["urls"], include_yanked=True)
        if not files:
            raise Stop("No wheel or source archive is available for this release.")
        ev.yanked = True
        ev.urls["Release notice"] = f"https://pypi.org/project/{q.package}/{ev.version}/"
        if not pin:
            raise Stop("PyPI yanked this release. No exact user pin, so resolution was skipped.")
    ev.source_only = all(f["packagetype"] == "sdist" for f in files)
    if q.repo:
        ev.notes.append(
            "Tag and PyPI version matched. Artifact provenance has not been independently audited."
        )
    return exact["info"].get("requires_dist") or []
