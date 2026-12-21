"""Live public registry checks. No network responses are replaced."""

import pytest

from fixproof.agent.guidance import follow_up
from fixproof.core.engine import verify
from fixproof.core.parse import parse
from fixproof.core.render import markdown
from fixproof.core.types import UNKNOWN, Status

pytestmark = pytest.mark.live
DEMO = "Can the judges install the fix in psf/requests#7328 on Python 3.9? Check Python 3.11 too."


async def test_released_pull():
    r = await verify(parse(DEMO))
    assert r.evidence.sha.startswith("ef439eb7"), r
    assert r.evidence.tag == "v2.34.0" and r.evidence.version == "2.34.0"
    assert [c.status for c in r.checks] == [Status.PYTHON_INCOMPATIBLE, Status.SOLVED], r
    assert r.checks[1].pins["requests"] == "2.34.0"
    assert "| Python 3.9 | Python 3.11 |" in markdown(r)
    assert r.elapsed_ms < 20000


async def test_recompute():
    r = await verify(parse("add constraint urllib3<1.20", parse(DEMO)))
    assert r.checks[1].status == Status.CONFLICT, r
    assert r.checks[1].repair_verified and "urllib3<1.27" in r.checks[1].repair
    assert "urllib3<1.20" in r.checks[1].command
    assert not r.checks[1].pins


async def test_actual_deadline():
    r = await verify(parse("requests==2.34.0 Python 3.11"), solver_seconds=0.002)
    assert r.evidence.version == "2.34.0"
    assert (
        r.checks[0].status == UNKNOWN and "deadline" in r.checks[0].reason and not r.checks[0].pins
    ), r


async def test_requirements():
    r = await verify(parse("requests==2.34.0\nurllib3<2\nPython 3.11"))
    assert r.checks[0].status == Status.SOLVED and r.checks[0].pins["urllib3"].startswith("1."), r


async def test_source_only():
    r = await verify(parse("docopt==0.6.2 Python 3.11"))
    assert r.evidence.source_only and r.checks[0].status == UNKNOWN, r
    assert "sdist" in r.checks[0].reason


async def test_commit():
    r = await verify(
        parse(
            "https://github.com/psf/requests/commit/ef439eb779c1eba7cbdeeeb302b11e1e061b4b7d Python 3.11"
        )
    )
    assert r.evidence.tag == "v2.34.0" and r.checks[0].status == Status.SOLVED, r


async def test_withdrawn_pin_explicit_only():
    r = await verify(parse("requests==2.32.0 Python 3.11 and 3.12"))
    assert r.evidence.version == "2.32.0" and r.evidence.yanked, r
    assert r.evidence.urls["Release notice"] == "https://pypi.org/project/requests/2.32.0/"
    assert [c.status for c in r.checks] == [Status.SOLVED, Status.SOLVED], r
    for c in r.checks:
        assert c.pins["requests"] == "2.32.0" and "Keep these constraints" not in c.advice
    for compact in (True, False):
        answer = markdown(r, compact=compact) + follow_up(r)
        assert "**YANKED**" in answer and "version unverified" not in answer
        assert "add constraint urllib3<2" not in answer
        assert "requests Python 3.11 and 3.12" in answer
    ranged = await verify(parse("requests>=2.31.0,<=2.32.0 Python 3.11"))
    assert ranged.evidence.version == "2.31.0" and not ranged.evidence.yanked, ranged
    assert ranged.checks[0].pins["requests"] == "2.31.0"
