def markdown(report, compact=False):
    q, e = report.query, report.evidence
    target = q.package + ("==" + e.version if e.version else " (version unverified)")
    rows = report.checks
    lines = [f"### FixProof · {target}", ""]
    if report.plan:
        plan = report.plan
        lines += [
            f"**File plan · {plan.state}** · {plan.entries} requirements",
            f"Requested target replaces `{plan.original_target}` for this check.",
            plan.summary,
            "",
        ]
        for edit in plan.edits:
            lines.append(f"- Line {edit.line} · `{edit.before}` → `{edit.after}`")
        if plan.rechecks:
            lines += [
                "",
                "Full-file recheck · "
                + " · ".join(f"Python {c.python} **{c.status}**" for c in plan.rechecks),
            ]
        lines += ["", "#### Requested target with the original dependency limits", ""]
    if e.yanked:
        lines += [
            "**YANKED** · PyPI maintainers withdrew this release. "
            "A successful solve does not make it safe to use. See the release notice.",
            "",
        ]
    if e.sha:
        lines.append(f"Commit `{e.sha[:12]}` · Release `{e.tag or 'not established'}`  ")
    if e.requires_python:
        lines.append(f"Requires-Python `{e.requires_python}`  ")
    if q.limits:
        lines.append("Constraints " + ", ".join(f"`{s}`" for s in q.limits) + "  ")
    lines += [" · ".join(f"[{k}]({url})" for k, url in e.urls.items()), ""]

    def line(items):
        return "| " + " | ".join(x.replace("|", "&#124;").replace("\n", " ") for x in items) + " |"

    lines.append(line([f"Python {r.python}" for r in rows]))
    lines.append(line(["---"] * len(rows)))
    lines.append(line([f"**{r.status.value}**" for r in rows]))
    lines.append(line([r.reason for r in rows]))
    lines.append(line([r.advice for r in rows]))
    if any(r.pins for r in rows):
        lines.append(
            line(
                [
                    ", ".join(
                        f"`{k}=={v}`" for k, v in sorted(r.pins.items())[: (5 if compact else 12)]
                    )
                    + (" …" if len(r.pins) > (5 if compact else 12) else "")
                    if r.pins
                    else "—"
                    for r in rows
                ]
            )
        )
    lines += [
        "",
        f"{report.platform} · {report.elapsed_ms} ms · Resolution only. No installation or runtime test.",
    ]
    if not compact:
        lines.extend([""] + e.notes)
    elif q.repo:
        lines.append("Ancestry alone cannot exclude backports or reverts.")
    if any(r.command for r in rows):
        lines += ["", "**Recheck · POSIX shell**", "```sh"]
        for r in rows:
            if r.command:
                lines.append(r.command)
            if r.repair:
                lines += ["# Alternative verified separately", r.repair]
        if report.plan:
            commands = {rc.command for rc in rows} | {rc.repair for rc in rows}
            for c in report.plan.rechecks:
                if c.command and c.command not in commands:
                    lines += ["# Full-file recheck", c.command]
        lines.append("```")
    return "\n".join(lines).strip() + "\n"
