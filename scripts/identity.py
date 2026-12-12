"""Offline identity helper. Explicit --init writes a new local .env exactly once."""

import argparse
import os
import secrets
from pathlib import Path

from dotenv import dotenv_values
from uagents.crypto import Identity

ROOT = Path(__file__).resolve().parents[1]


def main():
    ap = argparse.ArgumentParser(description="Print public FixProof identity, without registering.")
    ap.add_argument("--init", action="store_true", help="Create .env only if absent")
    args = ap.parse_args()
    dest = ROOT / ".env"
    if args.init:
        if "AGENT_SEED" in os.environ:
            ap.error("A shell seed is set. Do not create another identity.")
        template = (ROOT / ".env.example").read_text(encoding="utf8")
        if template.splitlines().count("AGENT_SEED=") != 1:
            ap.error("Review the blank seed field in .env.example.")
        try:
            fd = os.open(dest, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            ap.error("Existing .env preserved. Run without --init to check its address.")
        with os.fdopen(fd, "w", encoding="utf8") as out:
            out.write(
                template.replace("AGENT_SEED=\n", "AGENT_SEED=" + secrets.token_hex(32) + "\n")
            )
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
