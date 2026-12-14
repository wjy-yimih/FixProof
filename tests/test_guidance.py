import secrets

import pytest

from fixproof.agent.guidance import EXAMPLES, WELCOME, guide, is_welcome, suggestion
from fixproof.core.parse import parse
from fixproof.telemetry.metrics import latency, local_id, record_turn, summary


@pytest.mark.parametrize(
    "text",
    [
        "hi",
        "Hello!",
        "HELP",
        "你好！",
        "在吗？",
        "您好",
        "👋",
        "",
        "Python 3.12",
        "Tell me what you were created to do",
    ],
)
def test_welcome(text):
    assert is_welcome(text)
    for cmd in EXAMPLES:
        assert cmd in WELCOME
        assert parse(cmd).pythons


@pytest.mark.parametrize(
    "text,reason,fragment",
    [
        ("https://github.com/psf/requests", "repo_only", "requests Python 3.11"),
        ("https://github.com/encode/httpx.git/ Python 3.12", "repo_only", "httpx Python 3.12"),
        ("psf/requests#7328", "missing_python", "psf/requests#7328 Python 3.11"),
        (
            "https://github.com/psf/requests/commit/ef439eb7",
            "missing_python",
            "psf/requests/commit/ef439eb7",
        ),
        ("requests==2.34.0 urllib3<2", "missing_python", "requests==2.34.0 urllib3<2"),
        ("can you please check httpx for me on Python 3.10?", "free_text", "httpx Python 3.10"),
        ("requests Python 3.99", "python_range", "requests Python 3.11"),
        ("https://example.com/private", "unsupported_input", "httpx"),
        ("x" * 2050, "too_long", "httpx"),
        ("I have some build issues", "free_text", "httpx"),
        ("requests==bad Python 3.10", "unsupported_requirement", "requests Python 3.10"),
        ("requests[security] Python 3.11", "unsupported_requirement", "requests Python 3.11"),
    ],
)
def test_rewrites(text, reason, fragment):
    kind, _, line = suggestion(text)
    assert kind == reason and fragment in line
    assert parse(line)
    assert line in guide(text)[1]


def test_feedback_followups():
    original = parse(EXAMPLES[0])
    limited = parse("add constraint urllib3<1.20", original)
    assert limited.limit_followup
    assert not is_welcome("Python 3.12", limited)
    assert parse("check on Python 3.12", limited).limits == limited.limits
    assert parse("switch to macos", limited).platform.startswith("aarch64-apple")
    assert not parse("Check requests==2.34.0 with urllib3<1.20 on Python 3.11", limited).repo
    for cmd in EXAMPLES:
        assert parse(cmd, limited) == parse(cmd)


def test_local_counts_persist_without_linking_messages(tmp_path, monkeypatch):
    db = tmp_path / "metrics.sqlite3"
    assert "waiting" in summary(db) and not db.exists()
    monkeypatch.setenv("STATE_DIRECTORY", str(tmp_path))
    monkeypatch.setenv("MS_PROJECT_ID", secrets.token_hex(8))
    monkeypatch.setenv("MS_INGEST_KEY", secrets.token_hex(32))
    person = secrets.token_hex(24)
    monkeypatch.setenv("MS_TELEMETRY_ENABLED", "false")
    assert local_id(person) is None
    monkeypatch.setenv("MS_TELEMETRY_ENABLED", "true")
    for dt in (7, 18, 7, 20):
        record_turn(local_id(person), "pr", dt, {"SOLVED", "PYTHON_INCOMPATIBLE"}, set())
    record_turn(local_id(person + "2"), "unparsed", 20, set(), {"repo_only", person})
    before = db.read_bytes()
    out = summary(db)
    assert before == db.read_bytes() and person.encode() not in before
    assert person not in out and local_id(person).hex() not in out
    assert "Unique senders (local estimate): 2" in out
    assert "pr 4 12.5 20" in " ".join(out.split())
    assert "Parse misses: repo_only=1" in out and "SOLVED=4" in out
    assert latency({3: 1, 9: 2}) == ("3", "9", "9")
    assert latency({}) == ("0", "-", "-")
