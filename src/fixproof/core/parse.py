"""Only accept public PyPI requirements. Never evaluate user options, URLs or paths."""

import re

from packaging.requirements import InvalidRequirement, Requirement
from packaging.utils import canonicalize_name

from .types import DEFAULT_PLATFORM, PLATFORMS, Query

REPO = r"(?P<repo>[A-Za-z0-9_.-]{1,64}/[A-Za-z0-9_.-]{1,100})"
GH = re.compile(
    r"(?:https://github\.com/)?"
    + REPO
    + r"(?:(?:/pull/|#)(?P<pr>[1-9]\d{0,8})|/commit/(?P<sha>[0-9a-fA-F]{7,40}))(?![\w/])",
    re.IGNORECASE,
)
PY = re.compile(
    r"\b(?:python|py|cpython)\s*[:=]?\s*3\.\d{1,2}(?:\.\d+)?(?:(?:\s*(?:and|vs\.?|or|,|/|&|、)\s*)(?:python\s*)?3\.\d{1,2}(?:\.\d+)?)*",
    re.IGNORECASE,
)
NAME = r"[a-zA-Z0-9][\w.-]{0,99}"
REL = r"(?:==|!=|<=|>=|~=|<|>)"
V = r"[0-9][a-zA-Z0-9.*+!-]*"
TOKEN = re.compile(
    r"(?<![\w./-])" + NAME + r"\s*" + REL + r"\s*" + V + r"(?:\s*,\s*" + REL + r"\s*" + V + r")*"
)
HINT = "Use psf/requests#7328 on Python 3.9 and 3.11, or requests==2.34.0 urllib3<2 on Python 3.11."


def requirement(s):
    s = s.strip().rstrip(".?,")
    if not s.isascii() or not re.fullmatch(
        NAME + r"(?:\s*" + REL + r"\s*" + V + r"(?:\s*,\s*" + REL + r"\s*" + V + r")*)?", s
    ):
        raise ValueError(HINT)
    try:
        r = Requirement(s)
    except InvalidRequirement:
        raise ValueError(HINT) from None
    return canonicalize_name(r.name) + str(r.specifier)


def parse(text: str, previous: Query | None = None) -> Query:
    if (
        not text.strip()
        or len(text) > 2048
        or any(c in text for c in (";", "|", "$", "@", "\\", "\0"))
    ):
        raise ValueError(HINT)
    text = re.sub(r"(?m)(?:^|\s+)#[^\n]*", " ", text.strip())
    if re.search(r"(^|\s)-\S", text) or re.search(
        r"https?://(?!github\.com/)", text, re.IGNORECASE
    ):
        raise ValueError(HINT)
    if any(s in text for s in ("[", "]", "===")):
        raise ValueError(HINT)
    text = re.sub(r"增加|加上|添加|改成|改为|更改|改用|限制|上限|换成", " change ", text)
    text = re.sub(r"仅用|依赖|约束|再试|请用|用|在|测试|版本|，|。|：|能否安装|吗|？", " ", text)
    text = text.replace("和", " and ")
    # Match whole platform words only, outside GitHub references and dependency names.
    platform_words = re.compile(r"(?<![\w./-])(?:linux|windows|macos)(?![\w/<>=!~-]|\.[\w])", re.I)
    targets = {PLATFORMS[x.lower()] for x in platform_words.findall(text)}
    if len(targets) > 1:
        raise ValueError("Choose one platform per check.")
    platform = next(iter(targets), previous.platform if previous else DEFAULT_PLATFORM)
    if targets:
        text = platform_words.sub(" ", text)
        text = re.sub(
            r"\b(?:switch|target|platform|os)\b|切换到|切换至|切换|平台", " ", text, flags=re.I
        )
    py = []

    def collect(m):
        py.extend(re.findall(r"3\.\d{1,2}(?:\.\d+)?", m.group()))
        return " "

    rest = PY.sub(collect, text)
    if not py and previous and re.fullmatch(r"3\.\d{1,2}", rest):
        py.append(rest)
        rest = ""
    py = tuple(dict.fromkeys(py)) or (previous.pythons if previous else ())
    if not py or len(py) > 4 or any(not 7 <= int(v.split(".")[1]) <= 15 for v in py):
        raise ValueError("Specify 1–4 Python versions (3.7–3.15). " + HINT)
    m = GH.search(rest)
    if m:
        repo = m["repo"].lower()
        if any(x in (".", "..") for x in repo.split("/")):
            raise ValueError(HINT)
        kind, ref = ("pr", m["pr"]) if m["pr"] else ("commit", m["sha"].lower())
        rest = rest[: m.start()] + " " + rest[m.end() :]
        override = re.search(r"\bpypi\s*:\s*(" + NAME + r")", rest, re.IGNORECASE)
        pkg = canonicalize_name((override[1] if override else repo.split("/")[1]).strip("."))
        requirement(pkg)
        primary = pkg
    else:
        if "://" in rest or "/" in rest or "#" in rest:
            raise ValueError(HINT)
        rest = re.sub(r"\b(" + NAME + r")\s+(?:v)?(\d+\.\d+(?:\.\d+)?)(?=\s|$)", r"\1==\2", rest)
    if re.search(r"[<>=!~]", TOKEN.sub("", rest)):
        raise ValueError(HINT)
    if m and GH.search(rest):
        raise ValueError("One GitHub reference per check.")
    parts = [requirement(x.group()) for x in TOKEN.finditer(rest)]
    bare = []
    for line in TOKEN.sub(" ", rest).splitlines():
        line = re.sub(
            r"\b(?:python|requirements|pypi|can|the|judges|install|check|test|please|on|for|at|too|and|with|using|limit|add|constraint[s]?|change|to|only|now|instead|compare|try|use|set|clear|remove|limits|upgrade|package|pip|of|run|recheck|recalculate)\b",
            " ",
            line,
            flags=re.IGNORECASE,
        )
        line = line.strip(" :,?.\t")
        if not m and line:
            if re.fullmatch(NAME, line) and not line[0].isdigit():
                bare.append(requirement(line))
            elif not (previous and re.search("增加|限制|改|去掉|删除", rest)):
                raise ValueError(HINT)
    limit_followup = False
    if not m:
        incremental = (
            previous
            and not bare
            and (
                not parts
                or re.match(
                    r"(?i)^\s*(?:\b(?:add|with|constraint|limit|change|set|instead|now)\b|增加|限制|改)",
                    rest,
                )
                or all(canonicalize_name(Requirement(p).name) != previous.package for p in parts)
                and (
                    not PY.search(text)
                    or all(
                        Requirement(p).name in {Requirement(old).name for old in previous.limits}
                        for p in parts
                    )
                )
            )
        )
        if incremental:
            pkg, primary, repo, kind, ref = (
                previous.package,
                previous.spec,
                previous.repo,
                previous.kind,
                previous.ref,
            )
            limit_followup = bool(parts or re.search(r"(?i)\b(clear|remove)\b|去掉|删除", rest))
            changed = {canonicalize_name(Requirement(s).name) for s in parts}
            if not re.search(r"(?i)\b(clear|remove)\b|去掉|删除", rest):
                parts = [
                    s
                    for s in previous.limits
                    if canonicalize_name(Requirement(s).name) not in changed
                ] + parts
        else:
            parts += bare
            if not parts:
                raise ValueError(HINT)
            # Keep the first requirement as the target, even when it is unpinned.
            if bare and rest.strip().lower().startswith(bare[0]):
                parts.insert(0, parts.pop(len(parts) - len(bare)))
            primary = parts.pop(0)
            pkg = canonicalize_name(Requirement(primary).name)
            repo, ref, kind = "", "", "package"
    if len(parts) > 10:
        raise ValueError("At most 10 additional requirements.")
    return Query(
        pkg, primary, py, tuple(dict.fromkeys(parts)), repo, ref, kind, platform, limit_followup
    )
