"""Use the real uv resolver in a scratch directory. Never invoke build hooks."""

import asyncio
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from functools import lru_cache
from pathlib import Path

from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet
from packaging.utils import canonicalize_name
from packaging.version import Version

from .types import DEFAULT_PLATFORM, PLATFORMS, UNKNOWN, Check, Repair, Status

OPTIONS = [
    "pip",
    "compile",
    "--no-config",
    "--no-python-downloads",
    "--no-build",
    "--no-sources",
    "--index-url",
    "https://pypi.org/simple",
    "--no-header",
    "--no-annotate",
    "--python-version",
]


def arguments(py, platform):
    if platform not in PLATFORMS.values():
        raise ValueError("Unsupported target platform")
    return [*OPTIONS, py, "--python-platform", platform, "-"]


def command(requirements, py, platform=DEFAULT_PLATFORM):
    source = shlex.join(["printf", r"%s\n", *requirements])
    return source + " | " + shlex.join(["uv", *arguments(py, platform)])


@lru_cache(maxsize=1)
def environment():
    allow = {
        "PATH",
        "SYSTEMROOT",
        "WINDIR",
        "APPDATA",
        "LOCALAPPDATA",
        "HOME",
        "USERPROFILE",
        "TMP",
        "TEMP",
        "TMPDIR",
        "SSL_CERT_FILE",
        "XDG_CACHE_HOME",
        "LANG",
        "LC_ALL",
    }
    env = {k: v for k, v in os.environ.items() if k.upper() in allow}
    for key, proxy in urllib.request.getproxies().items():
        if key in ("https", "http", "no"):
            env[key.upper() + "_PROXY"] = proxy
    env.update(
        UV_HTTP_TIMEOUT="6",
        UV_HTTP_RETRIES="0",
        UV_NO_PROGRESS="1",
        UV_KEYRING_PROVIDER="disabled",
        UV_NO_PYTHON_DOWNLOADS="1",
        UV_NO_COLOR="1",
    )
    return env


async def run_uv(reqs, py, platform=DEFAULT_PLATFORM):
    tool = shutil.which("uv", path=str(Path(sys.executable).parent)) or shutil.which("uv")
    if not tool:
        raise OSError("uv missing")
    with tempfile.TemporaryDirectory(prefix="fp-") as folder:
        p = await asyncio.create_subprocess_exec(
            tool,
            *arguments(py, platform),
            cwd=folder,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
            env=await asyncio.to_thread(environment),
        )
        try:
            stdout, stderr = await p.communicate(("\n".join(reqs) + "\n").encode("ascii"))
        finally:
            if p.returncode is None:
                try:
                    p.kill()
                except ProcessLookupError:
                    pass
                await p.wait()
        if p.returncode != 0:
            return {}, stderr.decode("utf8", "replace").lower()
        pins = {}
        for line in stdout.decode("utf8").splitlines():
            if not line.strip() or line.startswith("#"):
                continue
            hit = re.fullmatch(r"([\w.-]+)==([A-Za-z0-9.+!-]+)", line.strip())
            if not hit:
                return {}, "unexpected output"
            pins[canonicalize_name(hit[1])] = hit[2]
        if not satisfies(reqs, pins):
            return {}, "partial result"
        return pins, ""


def satisfies(reqs, pins):
    for s in reqs:
        r = Requirement(s)
        value = pins.get(canonicalize_name(r.name))
        if not value or not r.specifier.contains(value, prereleases=True):
            return False
    return True


def concrete_conflict(q, ev, requires, py):
    # Only propose changes grounded in unconditional package metadata.
    policy = {q.package: "==" + ev.version}
    for item in requires:
        try:
            r = Requirement(item)
        except ValueError:
            continue
        if not r.marker and not r.url:
            key = canonicalize_name(r.name)
            policy[key] = ",".join(filter(None, [policy.get(key, ""), str(r.specifier)]))
    for i, limit in enumerate(q.limits):
        r = Requirement(limit)
        name = canonicalize_name(r.name)
        if name not in policy:
            continue
        specs = SpecifierSet(policy[name])
        for a in sorted(specs, key=str):
            for b in sorted(r.specifier, key=str):
                if "*" in b.version or "*" in a.version or "===" in (a.operator, b.operator):
                    continue
                va, vb = Version(a.version), Version(b.version)
                clash = (a.operator == "==" and not r.specifier.contains(va)) or (
                    b.operator == "==" and not specs.contains(vb)
                )
                if a.operator in (">=", ">") and b.operator in ("<=", "<"):
                    clash |= va > vb or va == vb and (">" == a.operator or "<" == b.operator)
                if a.operator in ("<=", "<") and b.operator in (">=", ">"):
                    clash |= va < vb or va == vb and ("<" == a.operator or ">" == b.operator)
                if clash:
                    proposal = name + str(
                        SpecifierSet(
                            ",".join([str(specs), *(str(x) for x in r.specifier if x != b)])
                        )
                    )
                    if a.operator == ">=" and b.operator in ("<=", "<"):
                        # Preserve all other clauses and allow patches in the required minor line.
                        proposal = name + str(
                            SpecifierSet(
                                ",".join(
                                    [str(x) for x in r.specifier if x != b]
                                    + ["<" + str(va.major) + "." + str(va.minor + 1)]
                                )
                            )
                        )
                    return i, limit, name + str(specs), proposal
    return None


async def solve(q, ev, requires, py, remaining):
    started = time.monotonic()
    reqs = [q.package + "==" + ev.version, *q.limits]

    def row(status, reason, advice, **kw):
        return Check(
            py,
            status,
            reason,
            "Use a non-yanked release for new deployments."
            if ev.yanked and status == Status.SOLVED
            else advice,
            command=command(reqs, py, q.platform),
            solve_ms=round((time.monotonic() - started) * 1000),
            **kw,
        )

    if ev.requires_python and not SpecifierSet(ev.requires_python).contains(py):
        return row(
            Status.PYTHON_INCOMPATIBLE,
            f"Requires-Python {ev.requires_python} excludes {py}.",
            f"Use a supported interpreter ({ev.requires_python}) and repeat the check.",
        )
    if ev.source_only:
        return row(
            UNKNOWN,
            "Only a source archive (sdist) is published. No build was executed.",
            "Build and test inside a disposable sandbox before deciding compatibility.",
        )
    try:
        async with asyncio.timeout(remaining):
            pins, err = await run_uv(reqs, py, q.platform)
            if pins:
                return row(
                    Status.SOLVED,
                    "uv resolved the pinned target and constraints.",
                    "Keep these constraints. Test the project before shipping.",
                    pins=pins,
                )
            if "no solution found" not in err:
                return row(
                    UNKNOWN,
                    "Resolver unavailable, interrupted or returned incomplete output.",
                    "Retry with network access and an installed uv.",
                )
            clash = concrete_conflict(q, ev, requires, py)
            if clash:
                i, limit, needs, replacement = clash
                alt = reqs.copy()
                alt[i + 1] = replacement
                # A failed or unverified repair is never advertised as working.
                answer = row(
                    Status.CONFLICT,
                    f"{limit} conflicts with {needs}.",
                    f"Review {limit}. No replacement has been verified.",
                )
                try:
                    retry, _ = await run_uv(alt, py, q.platform)
                    if (
                        not retry
                        and replacement != needs
                        and len(Requirement(limit).specifier) == 1
                    ):
                        replacement = needs
                        alt[i + 1] = replacement
                        retry, _ = await run_uv(alt, py, q.platform)
                except OSError:
                    return answer
                if retry:
                    return row(
                        Status.CONFLICT,
                        answer.reason,
                        f"Replace {limit} with {replacement}. Recheck passed for this change only.",
                        repair=command(alt, py, q.platform),
                        repair_verified=True,
                        change=Repair(limit, replacement, needs, retry),
                    )
                return answer
            if any(
                k in err
                for k in (
                    "wheel",
                    "source distribution",
                    "no-build",
                    "building",
                    "no versions",
                    "registry",
                    "network",
                    "download",
                    "metadata",
                    "not found",
                )
            ):
                return row(
                    UNKNOWN,
                    "Wheel or metadata coverage uncertain. An sdist might still work.",
                    "Check available artifacts. Verify source builds only in a disposable sandbox.",
                )
            if "unsatisfiable" in err and "depends on" in err:
                focus = [c for c in q.limits if Requirement(c).name in err]
                if focus:
                    return row(
                        Status.CONFLICT,
                        "uv found incompatible version requirements.",
                        "Review " + ", ".join(focus) + ". No relaxation was applied or verified.",
                    )
            return row(
                UNKNOWN,
                "uv could not establish a wheel-only solution.",
                "Review constraints and source-build support.",
            )
    except TimeoutError:
        return row(
            UNKNOWN, "Resolver deadline reached.", "Retry the command locally. No result inferred."
        )
    except (OSError, ValueError, NotImplementedError):
        return row(
            UNKNOWN, "Resolver or metadata unavailable.", "Check uv and the published metadata."
        )
