import argparse
import importlib.util
import shlex
from pathlib import Path

import pytest
from dotenv import dotenv_values

from fixproof.core.engine import verify
from fixproof.core.parse import parse
from fixproof.core.render import markdown
from fixproof.core.solver import arguments, command
from fixproof.core.types import PLATFORMS
from fixproof.telemetry.counter import Counter, enabled, post


def test_platform_session():
    q = parse("psf/requests#7328 Python 3.9 and 3.11 with urllib3<2")
    assert q.platform == "x86_64-unknown-linux-gnu"
    for msg, platform in (
        ("switch to Windows", "windows"),
        ("macos", "macos"),
        ("切换到 linux", "linux"),
    ):
        q = parse(msg, q)
        assert q.platform == PLATFORMS[platform] and q.repo == "psf/requests"
        assert q.limits == ("urllib3<2",) and q.pythons == ("3.9", "3.11")
    q = parse("requests==2.34.0 Python 3.11 on macos")
    assert parse("add constraint urllib3<1.20", q).platform == PLATFORMS["macos"]
    assert parse("windows/myproject#123 Python 3.11").repo == "windows/myproject"
    with pytest.raises(ValueError):
        parse("windows linux", q)


def test_command_reuses_argv():
    reqs = ["requests==2.34.0", "urllib3<1.20"]
    for target in PLATFORMS.values():
        left, right = command(reqs, "3.11", target).split(" | ")
        assert shlex.split(left) == ["printf", r"%s\n", *reqs]
        assert shlex.split(right) == ["uv", *arguments("3.11", target)]


async def test_opt_in_required(monkeypatch):
    for bad in ("", "false", "0", "yes", "1", "invalid"):
        monkeypatch.setenv("MS_TELEMETRY_ENABLED", bad)
        counter = Counter()
        counter.track("local")
        assert not enabled() and not counter.tasks
        assert not await post("local")
    monkeypatch.delenv("MS_TELEMETRY_ENABLED")
    assert not enabled()
    monkeypatch.setenv("MS_TELEMETRY_ENABLED", "true")
    assert enabled()


def test_identity_preserves_existing_config(tmp_path, capsys):
    script = Path(__file__).parents[1] / "scripts" / "identity.py"
    spec = importlib.util.spec_from_file_location("fp_identity", script)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    ap = argparse.ArgumentParser()
    dst = tmp_path / ".env"
    dst.write_bytes(b"ONE=preserve\r\nAGENT_SEED=\r\nTWO=keep\r\n")
    helper.initialize(dst, None, ap)
    result = dotenv_values(dst)
    assert result["ONE"] == "preserve" and result["TWO"] == "keep"
    assert len(result["AGENT_SEED"]) == 64
    with pytest.raises(SystemExit):
        helper.initialize(dst, None, ap)
    capsys.readouterr()
    assert result == dotenv_values(dst)


@pytest.mark.live
async def test_real_target_switches():
    q = parse("requests==2.34.0 Python 3.11")
    for platform, target in PLATFORMS.items():
        q = parse(platform, q)
        r = await verify(q)
        assert r.platform == target and r.checks[0].pins.get("requests") == "2.34.0", r
        md = markdown(r)
        assert (
            "--python-platform " + target in md and "POSIX shell" in md and "PowerShell" not in md
        )
        print("uv", target, r.checks[0].status, r.elapsed_ms)


def test_routing_prefix_is_scoped():
    from fixproof.agent.chat import strip_recipient

    prompt = "psf/requests#7328 Python 3.9 and 3.11"
    assert strip_recipient("@fixproof " + prompt, "local", "fixproof") == prompt
    assert strip_recipient("@local", "local", "fixproof") == ""
    for other in [
        "@someone " + prompt,
        "@localother " + prompt,
        "requests @ https://example.org Python 3.11",
    ]:
        assert strip_recipient(other, "local", "fixproof") == other
        with pytest.raises(ValueError):
            parse(strip_recipient(other, "local", "fixproof"))
