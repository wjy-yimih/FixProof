"""Exercise the full-file solver against PyPI and the installed uv binary."""

import json

import pytest

from fixproof.cli import main, verdict
from fixproof.core.manifest import parse_manifest
from fixproof.core.parse import parse
from fixproof.core.planner import plan
from fixproof.core.render import markdown
from fixproof.core.types import UNKNOWN, PlanState, Status

pytestmark = pytest.mark.live
SAMPLE = b"# local note\nrequests==2.31.0\nurllib3<1.20\nidna>=3\n"


async def test_verified_target_and_dependency_edit():
    manifest = parse_manifest("requirements.txt", SAMPLE)
    report, patch = await plan(parse("requests==2.34.0 Python 3.11 and 3.12"), manifest)
    assert report.plan.state == PlanState.VERIFIED, report
    assert [e.line for e in report.plan.edits] == [2, 3]
    assert b"+requests==2.34.0\n" in patch and b"+urllib3<1.27\n" in patch
    assert all(c.status == Status.CONFLICT and c.change for c in report.checks)
    assert [c.python for c in report.plan.rechecks] == ["3.11", "3.12"]
    assert all(c.status == Status.SOLVED for c in report.plan.rechecks)
    assert all(c.pins["idna"].startswith("3.") for c in report.plan.rechecks)
    assert all(c.pins["urllib3"].startswith("1.26.") for c in report.plan.rechecks)
    assert "local note" not in markdown(report) + json.dumps(report.data())
    assert "Full-file recheck" in markdown(report) and "Line 3" in markdown(report)
    # A later verification cannot turn the original conflict into a passing CI verdict.
    assert verdict([report]) == 1


async def test_no_shared_patch_for_mixed_interpreters():
    report, patch = await plan(
        parse("requests==2.34.0 Python 3.9 and 3.11"),
        parse_manifest("requirements.in", SAMPLE),
    )
    assert [c.status for c in report.checks] == [Status.PYTHON_INCOMPATIBLE, Status.CONFLICT]
    assert report.checks[1].repair_verified
    assert report.plan.state == PlanState.BLOCKED and not patch and not report.plan.edits
    assert verdict([report]) == 1


async def test_no_patch_for_a_withdrawn_release_or_timeout():
    manifest = parse_manifest("requirements.in", b"requests\n")
    r, patch = await plan(parse("requests==2.32.0 Python 3.11"), manifest)
    assert r.evidence.yanked and r.plan.state == PlanState.BLOCKED
    assert not patch and verdict([r]) == 1
    r, patch = await plan(parse("requests==2.34.0 Python 3.11"), manifest, solver_seconds=0.001)
    assert r.checks[0].status == UNKNOWN and r.plan.state == PlanState.BLOCKED
    assert not patch and verdict([r]) == 3


async def test_new_pin_and_already_pinned():
    target = parse("requests==2.34.0 Python 3.11")
    m = parse_manifest("deps.txt", b"requests\nurllib3>=2\n")
    r, patch = await plan(target, m)
    assert len(r.plan.edits) == 1 and r.plan.state == PlanState.VERIFIED
    assert b"+requests==2.34.0" in patch and verdict([r]) == 0
    same, patch = await plan(target, m.rewrite({"requests": "requests==2.34.0"}))
    assert not patch and same.plan.state == PlanState.UNCHANGED and verdict([same]) == 0


def test_cli_patch_and_check(tmp_path, monkeypatch, capsys):
    manifest = tmp_path / "deps.txt"
    patch = tmp_path / "change.patch"
    manifest.write_bytes(SAMPLE)
    argv = [
        "fixproof",
        "requests==2.34.0 Python 3.11",
        "-r",
        str(manifest),
        "--patch",
        str(patch),
        "--json",
        "--check",
    ]
    monkeypatch.setattr("sys.argv", argv)
    assert main() == 1
    out = capsys.readouterr()
    assert "local note" not in out.out and str(tmp_path) not in out.out + out.err
    assert json.loads(out.out)["plan"]["state"] == "VERIFIED"
    assert patch.exists() and manifest.read_bytes() == SAMPLE
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 2
    assert "never overwritten" in capsys.readouterr().err
