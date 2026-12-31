"""Deterministic file safety tests. Resolution and end-to-end tests use the real network."""

import shutil
import subprocess

import pytest

from fixproof.cli import output_path, write_new
from fixproof.core.manifest import MAX_BYTES, load_manifest, parse_manifest, public_source
from fixproof.core.parse import parse


def test_exact_input_is_bound_without_comments_or_location():
    m = parse_manifest(
        "requirements.txt",
        b"\xef\xbb\xbf# project\n# ignore\n  Requests == 2.31.0 \t# keep\nIDNA\nurllib3 < 2\n",
    )
    q = m.bind(parse("psf/requests#7328 Python 3.9 and 3.11"))
    assert q.limits == ("idna", "urllib3<2")
    assert m.entries["requests"].number == 3
    assert "project" not in repr(q)
    with pytest.raises(ValueError, match="already have a line"):
        m.bind(parse("pandas Python 3.11"))
    with pytest.raises(ValueError, match="extra constraints"):
        m.bind(parse("requests==2.34.0 idna<4 Python 3.11"))
    with pytest.raises(ValueError, match="changed the package"):
        m.rewrite({"idna": "other==1"})


@pytest.mark.parametrize(
    "invalid",
    [
        b"--extra-index-url https://example.org/private",
        b"requests @ https://example.org/private",
        b"pkg @ file:///private",
        b"git+https://example.org/private",
        b"requests[extra]",
        b"requests; python_version < '3.10'",
        b"-r more.txt",
        b"--require-hashes",
        b"pkg==2 \\",
        b"version==1,",
        b"pkg==1.0?",
        b"pkg==1.0.",
        b"pkg===1",
        b"pkg==1#no-space",
        b"pkg==1 --hash=sha256:abc",
        b"pkg \x00 disabled",
        b"pack.age\npack-age",
        b"urllib3\nUrllib3",
        b"\xff",
        b"# coding: latin1\npkg",
        b"# only a comment\n",
        b"#" * (MAX_BYTES + 1),
        b"\n".join(b"pkg%d" % i for i in range(51)),
    ],
)
def test_reject_without_printing_input(invalid):
    with pytest.raises(ValueError) as err:
        parse_manifest("deps.in", invalid)
    assert "example.org" not in str(err.value)
    assert "private" not in str(err.value)


@pytest.mark.parametrize("end", [b"\n", b"\r\n", b""])
@pytest.mark.parametrize("bom", [b"", b"\xef\xbb\xbf"])
def test_diff_applies_and_preserves_untouched_bytes(tmp_path, end, bom):
    if not shutil.which("git"):
        pytest.skip("git required for patch checks")
    raw = bom + b"  Requests == 2.31.0 \t# keep\r\n\r\nidna>=3\r\nurllib3<1.20" + end
    expected = raw.replace(b"Requests == 2.31.0", b"requests==2.34.0").replace(b"<1.20", b"<1.27")
    m = parse_manifest("requirements.txt", raw)
    revised = m.rewrite({"requests": "requests==2.34.0", "urllib3": "urllib3<1.27"})
    patch = m.diff(revised)
    assert m.diff(m) == b""
    f = tmp_path / "requirements.txt"
    f.write_bytes(raw)
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    for options in (["--check"], []):
        subprocess.run(
            ["git", "-c", "core.autocrlf=false", "apply", *options, "-"],
            input=patch,
            cwd=tmp_path,
            check=True,
        )
    assert f.read_bytes() == expected


@pytest.mark.parametrize(
    "source",
    [
        "http://github.com/a/b/blob/main/deps.txt",
        "https://github.com.example.org/a/b/blob/main/deps.txt",
        "https://github.com/a/b/blob/../deps.txt",
        "https://github.com/a/b/blob/x/../deps.txt",
        "https://github.com/a/b/blob/main/%2e%2e/deps.txt",
        "https://@github.com/a/b/blob/main/deps.txt",
        "https://github.com/a/b/blob/main/deps.txt?key=private",
        "https://github.com/a/b/blob/main/deps.txt#fragment",
        "https://github.com/a/b/blob/main/data.py",
        "https://github.com/a/b/blob/main/.env",
        "https://localhost/a/b/blob/main/deps.txt",
        "file:///requirements.txt",
    ],
)
def test_remote_files_fail_closed(source):
    with pytest.raises(ValueError):
        public_source(source)


def test_remote_only_uses_raw_public_host():
    name, url, api = public_source("https://github.com/a/b/blob/v1.0/examples/requirements.txt")
    assert name == "requirements.txt"
    assert url == "https://raw.githubusercontent.com/a/b/v1.0/examples/requirements.txt"
    assert api == "https://api.github.com/repos/a/b/contents/examples/requirements.txt?ref=v1.0"


async def test_local_file_read_and_output_protection(tmp_path):
    f = tmp_path / "requirements.in"
    f.write_bytes(b"requests==2.34.0\n")
    assert (await load_manifest(str(f))).entries["requests"].spec == "requests==2.34.0"
    with pytest.raises(ValueError):
        await load_manifest(str(tmp_path / "absent.txt"))
    with pytest.raises(ValueError):
        await load_manifest(str(tmp_path / ".env"))
    with pytest.raises(ValueError):
        output_path(f, ".patch")
    patch = tmp_path / "upgrade.patch"
    output_path(patch, ".patch")
    write_new(patch, b"keep")
    with pytest.raises(ValueError):
        output_path(patch, ".patch")
    with pytest.raises(ValueError):
        write_new(patch, b"replacement")
    assert patch.read_bytes() == b"keep"
