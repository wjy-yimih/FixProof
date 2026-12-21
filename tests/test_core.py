import hashlib
import hmac
import json
import secrets

import pytest

from fixproof.core.parse import parse
from fixproof.telemetry.counter import payload


def test_inputs():
    q = parse("https://github.com/psf/requests/pull/7328 Python 3.9, 3.10, 3.11 with urllib3<2")
    assert q.pythons == ("3.9", "3.10", "3.11") and q.ref == "7328"
    assert parse("change Python 3.12", q).limits == ("urllib3<2",)
    assert parse("change urllib3<1.20", q).limits == ("urllib3<1.20",)
    assert parse("clear limits", q).limits == ()
    assert parse("requests on Python 3.11").spec == "requests"
    assert parse("requests 2.34.0 Python 3.11").spec == "requests==2.34.0"
    assert parse("requests>=2,<3\nurllib3<2\nPython 3.11").limits == ("urllib3<2",)


@pytest.mark.parametrize(
    "text",
    [
        "--index-url https://example.com",
        "-r requirements.txt",
        "requests @ file:///tmp/a",
        "requests; calc",
        "requests | echo",
        "requests[security]",
        "requests==bad",
        "../requests",
        "-e .",
    ],
)
def test_reject_options(text):
    with pytest.raises(ValueError):
        parse(text + " Python 3.11")


def test_counter_bytes():
    key = secrets.token_hex(32)
    sender = secrets.token_hex(24)
    pid = secrets.token_hex(8)
    p = payload(pid, key, sender)
    check = hmac.new(
        key.encode(), (":".join([pid, "fetch", sender])).encode(), hashlib.sha256
    ).hexdigest()
    assert p == {"project_id": pid, "channel": "fetch", "hashed_person_id": "u_" + check[:24]}
    assert sender not in json.dumps(p) and key not in json.dumps(p)
    assert p == payload(pid, key, " " + sender + " ")
    assert p != payload(pid + "2", key, sender)


def test_chinese_and_multiversion():
    q = parse("psf/requests#7328 Python 3.9 和 3.11")
    assert q.pythons == ("3.9", "3.11")
    assert parse("增加限制 urllib3<2", q).limits == ("urllib3<2",)
    assert parse("改为 Python 3.10", q).pythons == ("3.10",)
    assert parse("requests==2.34.0, urllib3<2 Python 3.11").limits == ("urllib3<2",)


def test_opt_in_to_yanked_is_strict():
    from packaging.specifiers import SpecifierSet

    from fixproof.core.evidence import exact_pin

    assert exact_pin(SpecifierSet("==2.32.0")) == "2.32.0"
    for raw in ("", "==2.32.*", ">=2.32.0", "==2.32.0rc1", "==2.32.0,<3", "!=2.31.0"):
        assert exact_pin(SpecifierSet(raw)) is None
