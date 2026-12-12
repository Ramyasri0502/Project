import os
from pathlib import Path
import shutil
import tempfile
import uuid

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings
from app.database import get_db
from app.main import app
from app.models.user import User, UserRole
from app.security.password import hash_password

DEFAULT_TEST_DB_URL = (
    "postgresql+psycopg://postgres:postgres@localhost:5432/trustvault_test"
)


def _get_test_db_url() -> str:
    settings = get_settings()
    return (
        os.environ.get("TEST_DATABASE_URL")
        or settings.TEST_DATABASE_URL
        or DEFAULT_TEST_DB_URL
    )


@pytest.fixture(scope="session")
def test_storage_dir():
    tmp_dir = tempfile.mkdtemp(prefix="trustvault_test_storage_")
    os.environ["STORAGE_BACKEND"] = "local"
    os.environ["STORAGE_LOCAL_DIR"] = tmp_dir
    get_settings.cache_clear()
    yield tmp_dir
    shutil.rmtree(tmp_dir, ignore_errors=True)


@pytest.fixture(scope="session")
def test_engine(test_storage_dir):
    db_url = _get_test_db_url()
    os.environ["DATABASE_URL"] = db_url
    get_settings.cache_clear()

    engine = create_engine(db_url, pool_pre_ping=True, future=True)

    # Verify real PostgreSQL connectivity and run Alembic migrations.
    alembic_cfg = Config(str(Path(__file__).resolve().parent.parent / "alembic.ini"))
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(alembic_cfg, "head")

    yield engine
    engine.dispose()


@pytest.fixture()
def db_session(test_engine) -> Session:
    """Provide a clean PostgreSQL state per test by resetting tables safely."""
    with test_engine.begin() as conn:
        # Temporarily disable append-only triggers ONLY in test cleanup so each
        # test starts with a deterministic empty audit_logs table and genesis hash.
        conn.execute(text("ALTER TABLE audit_logs DISABLE TRIGGER ALL"))
        conn.execute(
            text(
                "TRUNCATE TABLE document_shares, documents, user_sessions, users, audit_logs RESTART IDENTITY CASCADE"
            )
        )
        conn.execute(text("ALTER TABLE audit_logs ENABLE TRIGGER ALL"))

    TestingSessionLocal = sessionmaker(
        bind=test_engine, autocommit=False, autoflush=False, expire_on_commit=False
    )
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client_factory(db_session, test_engine):
    """Create independent TestClient instances (separate cookie jars) bound to test PostgreSQL."""
    TestingSessionLocal = sessionmaker(
        bind=test_engine, autocommit=False, autoflush=False, expire_on_commit=False
    )

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    clients: list[TestClient] = []

    def _make_client() -> TestClient:
        c = TestClient(app)
        clients.append(c)
        return c

    yield _make_client

    for c in clients:
        c.close()
    app.dependency_overrides.clear()


def register_and_login(
    client: TestClient, *, email: str, full_name: str, password: str = "StrongPass123!"
) -> tuple[dict, str]:
    resp = client.post(
        "/api/auth/register",
        json={"email": email, "full_name": full_name, "password": password},
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    return data["user"], data["csrf_token"]


def create_admin_and_login(
    db_session: Session,
    client: TestClient,
    *,
    email: str = "admin@trustvault.local",
    password: str = "AdminSecret123!",
) -> tuple[User, str]:
    admin = User(
        id=uuid.uuid4(),
        email=email,
        full_name="Security Admin",
        password_hash=hash_password(password),
        role=UserRole.ADMIN.value,
        is_active=True,
    )
    db_session.add(admin)
    db_session.commit()

    resp = client.post(
        "/api/auth/login",
        json={"email": email, "password": password},
    )
    assert resp.status_code == 200, resp.text
    return admin, resp.json()["csrf_token"]
