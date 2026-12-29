"""Propose one pinned target and at most one independently verified dependency edit."""

import time
from dataclasses import replace

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

from .engine import verify
from .evidence import parallel
from .manifest import Manifest
from .solver import satisfies, solve
from .types import Edit, Plan, PlanState, Query, Report, Status


def candidate(report: Report, manifest: Manifest) -> dict[str, str]:
    """Never combine unrelated per-interpreter repairs or guess a fix for an unknown."""
    if report.evidence.yanked:
        raise ValueError("The selected release is yanked. No patch will be generated.")
    if not report.evidence.version or not report.checks:
        raise ValueError("Target version or evidence missing.")
    edits = {}
    target = report.query.package
    pin = target + "==" + report.evidence.version
    if manifest.entries[target].spec != pin:
        edits[target] = pin

    dependency = None
    for row in report.checks:
        if row.status == Status.SOLVED:
            continue
        change = row.change
        if row.status != Status.CONFLICT or not row.repair_verified or not change:
            raise ValueError(f"Python {row.python} has no verified solution. No shared patch.")
        name = canonicalize_name(Requirement(change.before).name)
        if (
            name == target
            or name not in manifest.entries
            or manifest.entries[name].spec != change.before
        ):
            raise ValueError("The candidate does not match a dependency line in the file.")
        if dependency and dependency != (name, change.after):
            raise ValueError("The Python targets need different edits. No shared patch.")
        dependency = name, change.after
        edits[name] = change.after
    return edits


async def plan(
    target: Query, manifest: Manifest, *, seconds=15.0, solver_seconds=12.0
) -> tuple[Report, bytes]:
    """Check the requested target against every other line, then prove the exact edit."""
    start = time.monotonic()
    report = await verify(manifest.bind(target), seconds=seconds, solver_seconds=solver_seconds)
    result = Plan(
        PlanState.BLOCKED, "", manifest.entries[target.package].spec, len(manifest.entries)
    )
    report.plan = result
    try:
        changes = candidate(report, manifest)
        if not changes:
            result.state = PlanState.UNCHANGED
            result.summary = "The file already pins this target and resolves on every interpreter."
            return report, b""
        revised = manifest.rewrite(changes)
        pin = target.package + "==" + report.evidence.version
        if revised.entries[target.package].spec != pin:
            raise ValueError("The requested pin could not be preserved.")
        # Reparse the exact file we would emit and solve its complete set again.
        # The first report retains the PR, ancestry, constraints and original verdicts.
        exact = replace(target, spec=pin, repo="", ref="", kind="package")
        remaining = min(seconds, 15.0) - (time.monotonic() - start)
        if remaining <= 0:
            raise ValueError("The recheck deadline elapsed. No shared patch.")
        # Reuse this run's pinned release metadata. Only fresh solver results count.
        # No further repair suggestions are attempted on the second pass.
        final_query = revised.bind(exact)
        result.rechecks = await parallel(
            *(
                solve(final_query, report.evidence, [], py, min(remaining, solver_seconds))
                for py in target.pythons
            )
        )
        specs = [entry.spec for entry in revised.entries.values()]
        if tuple(c.python for c in result.rechecks) != target.pythons or not all(
            row.status == Status.SOLVED and satisfies(specs, row.pins) for row in result.rechecks
        ):
            raise ValueError("The revised file failed full verification on at least one target.")
        patch = manifest.diff(revised)
        if not patch:
            raise ValueError("No verifiable change to write.")
        result.edits = sorted(
            (
                Edit(manifest.entries[k].number, manifest.entries[k].spec, spec)
                for k, spec in changes.items()
            ),
            key=lambda edit: edit.line,
        )
        result.state = PlanState.VERIFIED
        result.summary = (
            "The revised file resolved on every requested Python version. Review before applying."
        )
        return report, patch
    except ValueError as exc:
        result.summary = str(exc)
        return report, b""
    finally:
        report.elapsed_ms = round((time.monotonic() - start) * 1000)
