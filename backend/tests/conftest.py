import asyncio
import os
import re
from collections.abc import AsyncIterator

import asyncpg
import pytest
from httpx import ASGITransport, AsyncClient
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import text, update
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool


class _TestSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    test_database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/auth_db_test"


TEST_DATABASE_URL = _TestSettings().test_database_url

# Must be set before the app is imported (settings and engine are created at import time).
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["JWT_SECRET_KEY"] = "test-secret-key-that-is-definitely-long-enough"
os.environ["LOGIN_MAX_FAILED_ATTEMPTS"] = "3"
os.environ["LOGIN_MAX_FAILED_ATTEMPTS_PER_ACCOUNT"] = "5"
os.environ["BLOCK_DISPOSABLE_EMAILS"] = "true"

from pgqueuer.adapters.persistence.qb import QueryBuilderEnvironment  # noqa: E402
from pgqueuer.domain.settings import DBSettings  # noqa: E402

from app.api.deps import get_email_sender  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import User, UserRole  # noqa: E402
from app.services.email_service import EmailMessage  # noqa: E402

# Each test runs in its own event loop, so pooled connections can't be reused across tests.
test_engine = create_async_engine(TEST_DATABASE_URL, poolclass=NullPool)
TestSessionFactory = async_sessionmaker(test_engine, expire_on_commit=False)

DEFAULT_PASSWORD = "Secret123"


class FakeEmailSender:
    def __init__(self) -> None:
        self.sent: list[EmailMessage] = []

    async def send(self, message: EmailMessage) -> None:
        self.sent.append(message)

    def last_token(self) -> str:
        match = re.search(r"token=([\w-]+)", self.sent[-1].text)
        assert match, "no token link in the last email"
        return match.group(1)


async def _ensure_database_exists() -> None:
    url = make_url(TEST_DATABASE_URL)
    conn = await asyncpg.connect(
        user=url.username,
        password=url.password,
        host=url.host,
        port=url.port,
        database="postgres",
    )
    try:
        exists = await conn.fetchval("SELECT 1 FROM pg_database WHERE datname = $1", url.database)
        if not exists:
            await conn.execute(f'CREATE DATABASE "{url.database}"')
    finally:
        await conn.close()


QUEUE_TABLES = "pgqueuer, pgqueuer_log, pgqueuer_statistics"


async def _reset_schema() -> None:
    await _ensure_database_exists()
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
        queue_ddl = QueryBuilderEnvironment(DBSettings())
        raw = await conn.get_raw_connection()
        await raw.driver_connection.execute(queue_ddl.build_uninstall_query())
        await raw.driver_connection.execute(queue_ddl.build_install_query())


@pytest.fixture(scope="session", autouse=True)
def database_schema() -> None:
    asyncio.run(_reset_schema())


@pytest.fixture(autouse=True)
async def clean_tables() -> None:
    tables = ", ".join(t.name for t in Base.metadata.sorted_tables)
    async with test_engine.begin() as conn:
        await conn.execute(text(f"TRUNCATE {tables}, {QUEUE_TABLES} CASCADE"))


@pytest.fixture
def emails() -> FakeEmailSender:
    return FakeEmailSender()


@pytest.fixture
async def client(emails: FakeEmailSender) -> AsyncIterator[AsyncClient]:
    async def _get_test_db():
        async with TestSessionFactory() as session:
            yield session

    app.dependency_overrides[get_db] = _get_test_db
    app.dependency_overrides[get_email_sender] = lambda: emails
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as c:
        yield c
    app.dependency_overrides.clear()


def client_from_ip(ip_address: str) -> AsyncClient:
    """A client whose requests come from the given IP (use alongside the `client` fixture)."""
    transport = ASGITransport(app=app, client=(ip_address, 50000))
    return AsyncClient(transport=transport, base_url="http://testserver")


async def register(
    client: AsyncClient,
    email: str = "jane@acme.io",
    password: str = DEFAULT_PASSWORD,
    name: str = "Jane Doe",
):
    return await client.post(
        "/api/v1/auth/register", json={"name": name, "email": email, "password": password}
    )


async def login(client: AsyncClient, email: str = "jane@acme.io", password: str = DEFAULT_PASSWORD):
    return await client.post("/api/v1/auth/login", json={"email": email, "password": password})


async def make_admin(email: str) -> None:
    async with TestSessionFactory() as session:
        await session.execute(
            update(User)
            .where(User.email == email)
            .values(role=UserRole.ADMIN, is_email_verified=True)
        )
        await session.commit()
