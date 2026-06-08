"""
Shared test fixtures — loaded automatically by pytest for every test file.

Key concepts used here:
  - fixture: a function that sets up (and tears down) something a test needs.
  - yield: everything before yield is "setup", everything after is "teardown".
  - scope="session": the fixture is created once for the whole test run.
  - scope="function" (default): recreated fresh for every single test.
"""
from __future__ import annotations
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from typing import TYPE_CHECKING
# The FastAPI app and the dependency we want to override
from prixwatch.api.main import app
from prixwatch.core.database import get_db

# All models must be imported before create_all so SQLAlchemy knows about them.
from prixwatch.models import Base  # noqa: F401 — side-effect import

# ---------------------------------------------------------------------------
# Test database
# ---------------------------------------------------------------------------
# Use a separate database so tests never touch your real data.
# Create it once: `createdb prixwatch_test`
# Then set TEST_DATABASE_URL in your shell or a .env.test file.
#
# Example:
#   export TEST_DATABASE_URL="postgresql+asyncpg://postgres:postgres@localhost/prixwatch_test"
#
import os
TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://postgres:postgres@localhost/prixwatch_test",
)

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncEngine
# ---------------------------------------------------------------------------
# Session-scoped engine — created once per pytest run
# ---------------------------------------------------------------------------
@pytest.fixture(scope="session")
def engine():
    """Create the async SQLAlchemy engine pointing at the test database."""
    return create_async_engine(TEST_DATABASE_URL, echo=False)


# ---------------------------------------------------------------------------
# Create / drop all tables around the test session
# ---------------------------------------------------------------------------
@pytest_asyncio.fixture(scope="session", autouse=True)
async def create_tables(engine: AsyncEngine):
    """
    Before the session: create every table.
    After  the session: drop every table.
    autouse=True means this runs automatically — you never have to request it.
    """
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


# ---------------------------------------------------------------------------
# Per-test DB session with automatic rollback
# ---------------------------------------------------------------------------
@pytest_asyncio.fixture()
async def db_session(engine: AsyncEngine):
    """
    Provides a database session for one test.

    The trick: we wrap everything in a transaction and roll it back after
    the test, so each test starts with a clean database.  No manual cleanup!
    """
    async with engine.connect() as conn:
        # Start a transaction that we will roll back at the end
        await conn.begin()

        # Create a session bound to this connection
        session_factory = async_sessionmaker(conn, expire_on_commit=False)
        session = session_factory()

        yield session  # <-- the test runs here

        # Rollback undoes everything the test wrote
        await session.close()
        await conn.rollback()


# ---------------------------------------------------------------------------
# Override the FastAPI get_db dependency
# ---------------------------------------------------------------------------
@pytest_asyncio.fixture()
async def client(db_session: AsyncSession):
    """
    An HTTP test client wired to the FastAPI app.

    We override get_db so that every route handler uses the same session
    as the test — meaning routes and assertions see the same data, and
    everything is rolled back together after the test.
    """

    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    # ASGITransport lets httpx talk directly to the app (no real server needed)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        yield ac

    # Remove the override so it doesn't leak into other tests
    app.dependency_overrides.clear()
