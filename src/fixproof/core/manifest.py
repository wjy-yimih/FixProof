"""A bounded, strictly parsed subset of requirements files.

Only the normalized dependencies go to the resolver. Keep comments, whitespace,
file location and original bytes outside the report and out of generated commands.
"""

import asyncio
import difflib
import re
import stat
from dataclasses import dataclass, replace
from pathlib import Path

import httpx
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

from .network import public_client
from .parse import requirement
from .types import Query

MAX_BYTES = 65536
MAX_ENTRIES = 50
FILENAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,119}\.(?:txt|in)")
GITHUB_FILE = re.compile(
    r"https://github\.com/(?P<repo>[a-zA-Z0-9-]{1,39}/[a-zA-Z0-9_.-]{1,100})"
    r"/blob/(?P<ref>[\w.-]{1,100})/(?P<path>(?:[\w.-]{1,100}/){0,12}[\w.-]{1,128})",
    re.ASCII,
)
BOM = "\ufeff"


@dataclass(frozen=True)
class Entry:
    number: int
    # Offsets within this line, excluding indentation, comments and trailing whitespace.
    start: int
    end: int
    spec: str


@dataclass(frozen=True)
class Manifest:
    filename: str
    lines: tuple[str, ...]
    entries: dict[str, Entry]

    def bind(self, target: Query) -> Query:
        if target.limits:
            raise ValueError("Put all extra constraints in the file. Use one target in the query.")
        if target.package not in self.entries:
            raise ValueError("The requested package must already have a line in the file.")
        return replace(
            target, limits=tuple(e.spec for k, e in self.entries.items() if k != target.package)
        )

    def rewrite(self, replacements: dict[str, str]) -> "Manifest":
        lines = list(self.lines)
        for name, spec in replacements.items():
            entry = self.entries[name]
            if canonicalize_name(Requirement(spec).name) != name:
                raise ValueError("A proposed edit changed the package name.")
            line = lines[entry.number - 1]
            lines[entry.number - 1] = line[: entry.start] + spec + line[entry.end :]
        return parse_manifest(self.filename, "".join(lines).encode("utf-8"))

    def diff(self, revised: "Manifest") -> bytes:
        # Preserve CRLF and git's missing-final-newline marker. Patch only the basename.
        output = []
        for line in difflib.unified_diff(
            self.lines, revised.lines, "a/" + self.filename, "b/" + self.filename
        ):
            output.append(line)
            if not line.endswith("\n"):
                output.append("\n\\ No newline at end of file\n")
        return "".join(output).encode("utf-8")


def parse_manifest(filename: str, raw: bytes) -> Manifest:
    if not FILENAME.fullmatch(filename):
        raise ValueError("Use a simple .txt or .in filename with letters, digits, dots, _ or -.")
    if len(raw) > MAX_BYTES:
        raise ValueError("Requirements files are limited to 64 KiB.")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise ValueError("Save the requirements file as UTF-8.") from None
    if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\x85\u2028\u2029]|\r(?!\n)", text):
        raise ValueError("Use plain text with LF or CRLF line endings.")
    lines = tuple(text.splitlines(keepends=True))
    entries = {}
    for number, line in enumerate(lines, 1):
        if number == 1:
            line = line.removeprefix(BOM)
        if number <= 2 and re.match(r"^\s*#.*?coding[=:]", line):
            raise ValueError("Encoding declarations are unsupported. Use plain UTF-8.")
        body = re.split(r"(?:^|[ \t]+)#", line, maxsplit=1)[0].strip(" \t\r\n")
        if not body:
            continue
        try:
            # Reject text a more permissive chat parser might shorten or reinterpret.
            if len(body) > 256 or not body.isascii() or body.endswith((".", ",", "?")):
                raise ValueError
            normalized = requirement(body)
            req = Requirement(body)
            name = canonicalize_name(req.name, validate=True)
            if req.url or req.extras or req.marker or normalized != name + str(req.specifier):
                raise ValueError
        except ValueError:
            raise ValueError(
                f"Unsupported requirement on line {number}. Use a plain public PyPI name "
                "and optional version limits. No URLs, options, markers, extras or includes."
            ) from None
        if name in entries:
            raise ValueError(f"Duplicate package on line {number}. Combine its limits on one line.")
        if len(entries) >= MAX_ENTRIES:
            raise ValueError(f"Use at most {MAX_ENTRIES} public requirements.")
        start = lines[number - 1].index(body)
        entries[name] = Entry(number, start, start + len(body), normalized)
    if not entries:
        raise ValueError("The file has no supported requirements.")
    return Manifest(filename, lines, entries)


def public_source(source: str) -> tuple[str, str, str]:
    match = GITHUB_FILE.fullmatch(source)
    if (
        not match
        or any(part in (".", "..") for part in source.split("/"))
        or not FILENAME.fullmatch(match["path"].split("/")[-1])
    ):
        raise ValueError(
            "Use a public https://github.com/owner/repo/blob/ref/requirements.txt URL."
        )
    url = "https://raw.githubusercontent.com/{repo}/{ref}/{path}".format(**match.groupdict())
    api = "https://api.github.com/repos/{repo}/contents/{path}?ref={ref}".format(
        **match.groupdict()
    )
    return match["path"].split("/")[-1], url, api


def retryable(status: int, headers: httpx.Headers) -> bool:
    return status in {408, 500, 502, 503, 504} and "retry-after" not in headers


async def _read(client: httpx.AsyncClient, url: str) -> bytes:
    headers = {"Accept-Encoding": "identity"}
    if url.startswith("https://api.github.com/"):
        headers["Accept"] = "application/vnd.github.raw+json"
    # No event credentials, GitHub token, third-party URLs or redirects.
    async with client.stream("GET", url, headers=headers) as response:
        if retryable(response.status_code, response.headers):
            response.raise_for_status()
        if response.status_code != 200:
            raise ValueError(f"Public file returned HTTP {response.status_code}. Check the URL.")
        data = bytearray()
        async for chunk in response.aiter_raw(8192):
            data.extend(chunk)
            if len(data) > MAX_BYTES:
                raise ValueError("Requirements files are limited to 64 KiB.")
        return bytes(data)


async def fetch_manifest(source: str, *, primary_seconds: float = 5.0) -> Manifest:
    name, raw, api = public_source(source)
    try:
        # One shared budget covers TLS setup, the primary request and one fallback.
        async with asyncio.timeout(15), await public_client() as client:
            try:
                async with asyncio.timeout(primary_seconds):
                    data = await _read(client, raw)
            except (
                TimeoutError,
                httpx.TimeoutException,
                httpx.NetworkError,
                httpx.RemoteProtocolError,
                httpx.HTTPStatusError,
            ):
                data = await _read(client, api)
    except (TimeoutError, httpx.TimeoutException):
        raise ValueError("The public file request timed out. Try a local copy.") from None
    except (httpx.HTTPError, OSError):
        raise ValueError(
            "Could not fetch the public requirements file. Try a local copy."
        ) from None
    return parse_manifest(name, data)


async def load_manifest(source: str) -> Manifest:
    if "://" in source:
        return await fetch_manifest(source)
    path = Path(source)
    if not FILENAME.fullmatch(path.name) or source.startswith(("//", "\\\\")):
        raise ValueError("Select a local .txt or .in file or a public GitHub blob URL.")
    try:
        if not stat.S_ISREG(path.lstat().st_mode):
            raise ValueError("Select a regular requirements file.")
        with path.open("rb") as f:
            raw = f.read(MAX_BYTES + 1)
    except OSError:
        raise ValueError("Cannot read the requirements file.") from None
    return parse_manifest(path.name, raw)
