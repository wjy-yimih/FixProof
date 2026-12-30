"""Check reproducibility, output privacy and the boundary between data and executable code."""

import json
import re
import tomllib
from pathlib import Path

import pytest

from fixproof import __version__
from fixproof.cli import main
from fixproof.viewer import digest, snapshot, standalone

ROOT = Path(__file__).resolve().parents[1]


def recorded():
    return json.loads((ROOT / "reports" / "showcase.json").read_text(encoding="utf-8"))


def extract(html):
    text = re.search(r'<script type="application/json" id="reports">(.*?)</script>', html)[1]
    return json.loads(text)


def test_shipped_page_is_reproducible():
    data = recorded()
    source = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert source["project"]["version"] == data["version"] == __version__
    page = (ROOT / "docs" / "index.html").read_bytes()
    assert page == standalone(data)
    assert extract(page.decode()) == data
    trace, conflict, yanked = data["reports"]
    assert trace["evidence"]["sha"].startswith("ef439eb7")
    assert [c["status"] for c in trace["checks"]] == ["PYTHON_INCOMPATIBLE", "SOLVED"]
    assert conflict["plan"]["state"] == "VERIFIED"
    assert all(c["status"] == "SOLVED" for c in conflict["plan"]["rechecks"])
    assert yanked["evidence"]["yanked"] is True


def test_no_remote_assets_or_active_input():
    data = recorded()
    marker = '</script><script>alert("unexpected")</script>\n<&>'
    data["reports"][0]["evidence"]["notes"].append(marker)
    data["reports"][0]["query"]["package"] = marker
    output = standalone(data).decode()
    assert "<script src" not in output and output.count("</script>") == 2
    assert marker not in output
    assert extract(output) == data
    assert "default-src 'none'" in output
    assert "unsafe-inline" not in output and "unsafe-eval" not in output
    for tag, directive in [("style", "style"), ("script", "script")]:
        source = re.search(f"<{tag}>(.*?)</{tag}>", output, flags=re.S)[1]
        assert f"{directive}-src 'sha256-{digest(source)}'" in output
    with pytest.raises(ValueError):
        snapshot([])


@pytest.mark.parametrize(
    "options",
    [
        ["--patch", "missing.patch"],
        ["-r", "requirements.txt", "--follow-up", "Python 3.9"],
        ["--html", "requirements.txt"],
        ["--timeout", "nan"],
        ["--solver-timeout", "inf"],
    ],
)
def test_invalid_options_fail_before_network(monkeypatch, options):
    monkeypatch.setattr("sys.argv", ["fixproof", "requests Python 3.11", *options])
    with pytest.raises(SystemExit) as err:
        main()
    assert err.value.code == 2


@pytest.mark.live
def test_portable_report_and_followup(tmp_path, monkeypatch, capsys):
    output = tmp_path / "report.html"
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("FIXPROOF_LOG", raising=False)
    monkeypatch.setattr(
        "sys.argv",
        [
            "fixproof",
            "requests==2.34.0 Python 3.11",
            "--follow-up",
            "add constraint urllib3<1.20",
            "--json",
            "--html",
            str(output),
        ],
    )
    assert main() == 0
    data = extract(output.read_text(encoding="utf8"))
    assert not data["examples"]
    initial, followup = data["reports"]
    assert initial["checks"][0]["status"] == "SOLVED"
    assert followup["checks"][0]["change"]["after"] == "urllib3<1.27"
    assert json.loads(capsys.readouterr().out) == data["reports"]
    assert list(tmp_path.iterdir()) == [output]
