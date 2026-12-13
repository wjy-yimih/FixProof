"""Build a uAgent only on explicit startup. Tests do not register or contact Agentverse."""

import os
from pathlib import Path

from dotenv import load_dotenv
from uagents import Agent, Context, Protocol, asgi
from uagents_core.contrib.protocols.chat import ChatAcknowledgement, ChatMessage, chat_protocol_spec

from ..telemetry.counter import Counter, enabled
from .chat import Chat


def protocol(chat):
    proto = Protocol(spec=chat_protocol_spec)

    @proto.on_message(ChatMessage)
    async def message(ctx: Context, sender: str, msg: ChatMessage):
        await chat.handle(ctx, sender, msg)

    @proto.on_message(ChatAcknowledgement)
    async def ack(ctx: Context, sender: str, msg: ChatAcknowledgement):
        return None

    return proto


def make_agent():
    seed = os.environ.get("AGENT_SEED", "").strip()
    if len(seed) < 32:
        raise SystemExit("Set a persistent random AGENT_SEED before starting.")
    agent = Agent(
        name=os.getenv("AGENT_NAME") or "FixProof",
        seed=seed,
        handle=(os.getenv("AGENT_HANDLE") or "fixproof").strip().lstrip("@"),
        description="Check Python fixes from GitHub to PyPI, compare Python versions and verify dependency limits using uv.",
        readme_path="AGENT_PROFILE.md" if Path("AGENT_PROFILE.md").is_file() else None,
        enable_agent_inspector=os.getenv("AGENT_INSPECTOR", "true").lower() == "true",
        port=int(os.getenv("AGENT_PORT") or 8001),
        mailbox=os.getenv("AGENT_MAILBOX", "true").lower() == "true",
        store_message_history=False,
        report_events=False,
        handle_messages_concurrently=True,
    )
    agent.include(protocol(Chat(Counter() if enabled() else None)), publish_manifest=True)
    return agent


def main():
    load_dotenv(".env", override=False)
    # The mailbox transports public traffic. Inspector is local only.
    asgi.HOST = "127.0.0.1"
    print("Event counting " + ("ON" if enabled() else "OFF"), flush=True)
    make_agent().run()


if __name__ == "__main__":
    main()
