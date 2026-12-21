"""Two real local uAgents, protocol dispatch and wire models, no registration and no contest pings."""

import asyncio
import json
import secrets
import time
from contextlib import chdir
from uuid import uuid4

import pytest
from uagents import Agent
from uagents.context import dispatch_local_message
from uagents.dispatch import dispatcher
from uagents_core.contrib.protocols.chat import (
    ChatAcknowledgement,
    ChatMessage,
    StartSessionContent,
    TextContent,
)

from fixproof.agent.chat import Chat, now
from fixproof.agent.server import protocol


@pytest.mark.live
async def test_acp_local(tmp_path):
    with chdir(tmp_path):

        def identity():
            return Agent(
                seed=secrets.token_hex(32),
                enable_agent_inspector=False,
                report_events=False,
                publish_agent_details=False,
                store_message_history=False,
                loop=asyncio.get_running_loop(),
            )

        server = identity()
        sender = identity()
        log = tmp_path / "trials.jsonl"
        chat = Chat(log_path=log)
        server.include(protocol(chat), publish_manifest=False)
        session = uuid4()
        worker = asyncio.create_task(server._process_message_queue())

        async def send(content, mid):
            msg = ChatMessage(timestamp=now(), msg_id=mid, content=[content])
            await dispatch_local_message(
                sender.address,
                server.address,
                ChatMessage.build_schema_digest(msg),
                msg.model_dump_json(),
                session,
            )

        async def receive(model):
            schema, remote, body, received_session = await asyncio.wait_for(
                sender._message_queue.get(), 19.6
            )
            assert received_session == session and remote == server.address
            assert schema == model.build_schema_digest(model.model_validate_json(body))
            return model.model_validate_json(body)

        try:
            mid = uuid4()
            await send(StartSessionContent(type="start-session"), mid)
            assert (await receive(ChatAcknowledgement)).acknowledged_msg_id == mid
            assert not log.exists() and sender._message_queue.empty()
            for question, goal in [
                ("hi", "Welcome to FixProof"),
                ("@fixproof", "Welcome to FixProof"),
                ("你好！", "Welcome to FixProof"),
                ("https://github.com/psf/requests", "requests Python 3.11"),
                ("psf/requests#7328", "psf/requests#7328 Python 3.11"),
            ]:
                mid = uuid4()
                await send(TextContent(type="text", text=question), mid)
                assert (await receive(ChatAcknowledgement)).acknowledged_msg_id == mid
                assert goal in (await receive(ChatMessage)).content[0].text
            assert not log.exists()
            for question, goal in [
                (f"@{server.address} requests==2.34.0 Python 3.11", "**SOLVED**"),
                (f"@{server.address} add constraint urllib3<1.20", "**CONFLICT**"),
                ("change Python 3.9", "**PYTHON_INCOMPATIBLE**"),
                ("requests==2.32.0 Python 3.11 and 3.12", "**YANKED**"),
            ]:
                mid = uuid4()
                started = time.perf_counter()
                await send(TextContent(type="text", text=question), mid)
                assert (await receive(ChatAcknowledgement)).acknowledged_msg_id == mid
                ack = time.perf_counter() - started
                answer = (await receive(ChatMessage)).content[0].text
                assert "share feedback" in answer
                if goal == "**YANKED**":
                    assert "requests==2.32.0" in answer and answer.count("**SOLVED**") == 2
                    assert "add constraint urllib3<2" not in answer
                    assert "requests Python 3.11 and 3.12" in answer
                else:
                    assert "check on Python 3.12" in answer
                dt = time.perf_counter() - started
                print(f"ACP {goal} ACK={ack * 1000:.1f}ms total={dt:.3f}s")
                assert ack < 1 and dt < 20 and goal in answer, answer
            # Re-delivery of a text envelope gets an ACK but no duplicate solve.
            await send(TextContent(type="text", text=question), mid)
            assert (await receive(ChatAcknowledgement)).acknowledged_msg_id == mid
            assert sender._message_queue.empty()
            for _ in range(100):
                if log.exists() and len(log.read_text().splitlines()) == 4:
                    break
                await asyncio.sleep(0.01)
            raw = log.read_text()
            assert all(json.loads(line)["acp"]["ack_ms"] < 1000 for line in raw.splitlines())
            assert all(json.loads(line)["acp"]["ack_start_ms"] < 100 for line in raw.splitlines())
            assert len(raw.splitlines()) == 4
            for item in [server.address, sender.address, "requests", "urllib3", str(session)]:
                assert item not in raw
            assert json.loads(raw.splitlines()[0])["outcomes"][0]["passed"]
        finally:
            worker.cancel()
            await asyncio.gather(worker, return_exceptions=True)
            for agent in (server, sender):
                dispatcher.unregister(agent.address, agent)
