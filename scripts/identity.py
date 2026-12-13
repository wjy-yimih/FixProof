"""Offline identity helper. Fill a single empty AGENT_SEED once, preserving existing credentials."""

import argparse
import os
import re
import secrets
from pathlib import Path

from dotenv import dotenv_values
from uagents.crypto import Identity

ROOT = Path(__file__).resolve().parents[1]


def initialize(dest, template, ap):
    if dest.is_symlink():
        ap.error("Refusing a linked configuration file.")
    if not dest.exists():
        fd = os.open(dest, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as out:
            out.write(template.read_bytes())
    with dest.open("r+b") as out:
        data = out.read()
        blanks = list(re.finditer(rb"(?m)^AGENT_SEED=(?=\r?$)", data))
        fields = re.findall(rb"(?m)^[ \t]*(?:export[ \t]+)?AGENT_SEED\b", data)
        if len(blanks) != 1 or len(fields) != 1 or dotenv_values(dest).get("AGENT_SEED") != "":
            ap.error("A single empty seed field is required. Existing identity preserved.")
        # Preserve the original file permissions. Append first, then disable the old
        # empty declaration without rewriting any credentials, even on interruption.
        out.seek(0, os.SEEK_END)
        out.write(b"\nAGENT_SEED=" + secrets.token_hex(32).encode("ascii") + b"\n")
        out.flush()
        os.fsync(out.fileno())
        out.seek(blanks[0].start())
        out.write(b"# seed set.")
        out.flush()
        os.fsync(out.fileno())


def main():
    ap = argparse.ArgumentParser(description="Print public FixProof identity, without registering.")
    ap.add_argument(
        "--init",
        action="store_true",
        help="Initialize a new identity only when the seed field is blank",
    )
    args = ap.parse_args()
    dest = ROOT / ".env"
    if args.init:
        if "AGENT_SEED" in os.environ:
            ap.error("A shell seed is set. Do not create another identity.")
        initialize(dest, ROOT / ".env.example", ap)
    local = (dotenv_values(dest).get("AGENT_SEED") or "").strip() if dest.exists() else ""
    effective = os.environ.get("AGENT_SEED", local).strip()
    if local and local != effective:
        ap.error("Shell and local seeds differ. Check the identity before starting.")
    if len(effective) < 32:
        ap.error("No valid seed. Run --init only for a new identity.")
    address = Identity.from_seed(effective, 0).address
    print(address)
    print(f"https://agentverse.ai/agents/details/{address}/profile")
    print("Local derivation only. Check the public link after connecting Mailbox.")


if __name__ == "__main__":
    main()
