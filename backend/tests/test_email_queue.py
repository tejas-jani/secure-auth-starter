import asyncio
import json

import pytest
from httpx import AsyncClient
from pgqueuer.types import QueueExecutionMode
from sqlalchemy import text

from app import worker
from app.api.deps import get_email_sender
from app.main import app
from app.services.email_service import EmailMessage, QueuedEmailSender
from tests.conftest import TestSessionFactory, register


async def queued_jobs() -> list[dict]:
    async with TestSessionFactory() as session:
        rows = await session.execute(text("SELECT entrypoint, payload FROM pgqueuer ORDER BY id"))
        return [{"entrypoint": r.entrypoint, **json.loads(r.payload)} for r in rows]


def message(to: str) -> EmailMessage:
    return EmailMessage(to=to, subject="Hello", text="Hi", html="<p>Hi</p>")


async def enqueue(count: int) -> None:
    async with TestSessionFactory() as session:
        sender = QueuedEmailSender(session)
        for i in range(count):
            await sender.send(message(f"user{i}@acme.io"))
        await session.commit()


async def run_worker_until_queue_is_empty() -> None:
    async with worker.create_worker() as pgq:
        await asyncio.wait_for(pgq.run(mode=QueueExecutionMode.drain), timeout=30)


async def test_register_queues_the_email_and_returns_immediately(client: AsyncClient) -> None:
    app.dependency_overrides.pop(get_email_sender)  # use the real queue

    response = await register(client)

    assert response.status_code == 201
    [job] = await queued_jobs()
    assert job["entrypoint"] == "send_email"
    assert job["to"] == "jane@acme.io"
    assert "token=" in job["text"]
    assert "token=" in job["html"]


async def test_queued_email_is_discarded_when_the_transaction_rolls_back() -> None:
    async with TestSessionFactory() as session:
        await QueuedEmailSender(session).send(message("jane@acme.io"))
        await session.rollback()

    assert await queued_jobs() == []


async def test_worker_sends_at_most_two_emails_at_a_time(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    delivered: list[str] = []
    in_flight = 0
    max_in_flight = 0

    async def slow_delivery(email: EmailMessage) -> None:
        nonlocal in_flight, max_in_flight
        in_flight += 1
        max_in_flight = max(max_in_flight, in_flight)
        await asyncio.sleep(0.3)
        delivered.append(email.to)
        in_flight -= 1

    monkeypatch.setattr(worker, "deliver_email", slow_delivery)
    await enqueue(6)

    await run_worker_until_queue_is_empty()

    assert sorted(delivered) == sorted(f"user{i}@acme.io" for i in range(6))
    assert max_in_flight == 2
    assert await queued_jobs() == []
