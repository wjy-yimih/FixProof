"""Short ACP responses. Only include suggestions that pass the real parser."""

import re

from ..core.parse import GH, NAME, PY, REPO, TOKEN, parse, requirement

EXAMPLES = (
    "psf/requests#7328 Python 3.9 and 3.11",
    "requests==2.34.0 urllib3<1.20 Python 3.11",
    "httpx==0.28.1 anyio<5 Python 3.11 and 3.12",
)
WELCOME = (
    "**Welcome to FixProof!** I check public Python fixes and dependency limits with uv. "
    "Copy one line to try it.\n\n"
    + "\n\n".join(
        f"**{label}**\n" + "```text\n" + example + "\n```"
        for label, example in zip(("Trace a PR", "Find a conflict", "Test an upgrade"), EXAMPLES)
    )
)
FOLLOW_UP = (
    "\nTry `add constraint urllib3<2`, `check on Python 3.12` or `switch to macos`, "
    "or [share feedback](https://github.com/wjy-yimih/FixProof/issues/new).\n"
)


def follow_up(report):
    if report.evidence.yanked:
        q = report.query
        check = " ".join([q.package, *q.limits, "Python", " and ".join(q.pythons)])
        return (
            f"\nCompare a non-yanked release with `{check}`, "
            "or [share feedback](https://github.com/wjy-yimih/FixProof/issues/new).\n"
        )
    return FOLLOW_UP


HELLO = re.compile(
    r"(?:(?:hi|hello|hey|help|start|howdy|yo|你好呀?|您好|嗨|哈[啰喽]|早上好|晚上好|在吗|帮助|"
    r"怎么用|你能做什么|你是谁|试试|测试|开始|用法|使用说明|打个招呼)(?:\s+(?:there|fixproof))?"
    r"|/help|/start|what (?:can|do) you do|how (?:do i|to) use (?:this|fixproof|you)"
    r"|tell me what you were created to do|check|test|python|requirements|upgrade|ping)",
    re.I,
)
REPO_ONLY = re.compile(
    r"(?<![\w./])(?:(?:https?://)?(?:www\.)?github\.com/)?" + REPO + r"/?(?=$|[\s?#])", re.I
)
UNSAFE = re.compile(
    r"(?i)@|[;|$\\\x00]|(?:https?://(?!github\.com/))|(?:^|\s)(?:--?\w|[A-Z]:/|\.{0,2}/)"
    r"|(?:gh[pousr]_|github_pat_|sk-|agent1q|bearer\s|password|api[_-]?key|token=)"
)


def is_welcome(text, previous=None):
    if len(text) > 2048:
        return False
    clean = text.strip(" \t\r\n.!?。！？，,👋~～")
    return (
        not clean
        or bool(HELLO.fullmatch(clean))
        or (not previous and bool(PY.fullmatch(clean)))
        or (
            bool(PY.search(clean))
            and bool(HELLO.fullmatch(PY.sub("", clean).strip()))
            and not previous
        )
    )


def suggestion(text):
    """Preserve a public target when possible. Never invent a PR number."""
    if len(text) > 2048:
        return (
            "too_long",
            "Shorten this to one target and up to ten dependency limits.",
            EXAMPLES[2],
        )
    if UNSAFE.search(text):
        return (
            "unsupported_input",
            "Use public packages only. Omit paths, options and secrets.",
            EXAMPLES[2],
        )
    versions = [v for m in PY.finditer(text) for v in re.findall(r"3\.\d{1,2}(?:\.\d+)?", m[0])]
    valid = list(dict.fromkeys(v for v in versions if 7 <= int(v.split(".")[1]) <= 15))
    py = " Python " + " and ".join(valid[:4] or ["3.11"])
    rest = PY.sub(" ", text)
    limits = []
    for item in TOKEN.finditer(rest):
        try:
            limits.append(requirement(item[0]))
        except ValueError:
            continue
    hit = GH.search(rest)
    repo = REPO_ONLY.search(rest)
    issue = "free_text"
    reason = "Send one public PR, commit or PyPI requirement with a Python version."
    target = ""
    if hit:
        target = hit["repo"] + ("#" + hit["pr"] if hit["pr"] else "/commit/" + hit["sha"])
        if len(GH.findall(rest)) > 1:
            issue, reason = "multiple_refs", "Check one public pull request or commit at a time."
    elif repo:
        target = re.sub(r"\.git$", "", repo["repo"].split("/")[-1], flags=re.I)
        issue = "repo_only"
        reason = (
            "A repository alone cannot identify a fix. Send owner/repo#123 or a commit URL. "
            "For a package check, try this if the PyPI name matches."
        )
    elif not limits and (
        invalid := re.search(r"(?<![\w./-])(" + NAME + r")\s*(?:[<>=!~]|\[)", rest)
    ):
        target = invalid[1]
        issue, reason = (
            "unsupported_requirement",
            "Use a plain PyPI package or version range. This example drops the unsupported constraint.",
        )
    elif limits:
        target = limits.pop(0)
    else:
        bare = re.fullmatch(
            r"(?:check\s+|upgrade\s+|pip install\s+)?(" + NAME + r")(?:\s+v?(\d+(?:\.\d+)+))?",
            rest.strip(),
            re.I,
        )
        named = re.search(
            r"(?i)\b(?:upgrade|package|install|check|pypi|does|using)\s+(" + NAME + r")\b", rest
        )
        if bare:
            target = bare[1] + ("==" + bare[2] if bare[2] else "")
        elif named and named[1].lower() not in {
            "my",
            "the",
            "a",
            "this",
            "with",
            "if",
            "to",
            "on",
            "it",
        }:
            target = named[1]
    if target and issue == "free_text":
        if not versions:
            issue, reason = (
                "missing_python",
                "Add the Python version to check. Change the example version if needed.",
            )
        elif len(valid) != len(versions) or len(valid) > 4:
            issue, reason = (
                "python_range",
                "Choose up to four Python versions from 3.7 through 3.15.",
            )
        elif len(limits) > 10:
            issue, reason = "too_many_limits", "Keep at most ten additional limits."
    cmd = " ".join([target, *limits[:10]]) + py
    if not target:
        cmd = "httpx==0.28.1 anyio<5" + py
    try:
        parse(cmd)
    except ValueError:
        cmd = EXAMPLES[0] if hit or repo else EXAMPLES[2]
    return issue, reason, cmd


def guide(text):
    issue, reason, cmd = suggestion(text)
    return issue, f"**FixProof** · {reason}\n\nCopy and edit this line\n\n```text\n{cmd}\n```"
