"""Shared test fixtures.

DATABASE_URL is pointed at a throwaway SQLite file *before* any app module is
imported, so the app engine never touches the development database. Each test
gets a freshly created and seeded schema.
"""

import os
import secrets
import tempfile

_TEST_DB_DIR = tempfile.mkdtemp(prefix="furven-test-")
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB_DIR}/test.db"

os.environ["JWT_SECRET"] = secrets.token_urlsafe(48)
os.environ["SEED_ADMIN_PASSWORD"] = secrets.token_urlsafe(24)
os.environ["SEED_USER_PASSWORD"] = secrets.token_urlsafe(24)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.routers.auth import _failed_logins  # noqa: E402

ADMIN = {"email": "admin@example.com", "password": os.environ["SEED_ADMIN_PASSWORD"]}
USER = {"email": "user@example.com", "password": os.environ["SEED_USER_PASSWORD"]}


@pytest.fixture()
def client():
    """TestClient against a fresh, seeded database (lifespan runs the seed)."""
    Base.metadata.drop_all(bind=engine)
    _failed_logins.clear()
    with TestClient(app) as c:
        yield c


def login(client: TestClient, credentials: dict[str, str]) -> None:
    res = client.post("/api/auth/login", json=credentials)
    assert res.status_code == 200, res.text


@pytest.fixture()
def user_client(client: TestClient) -> TestClient:
    login(client, USER)
    return client


@pytest.fixture()
def admin_client(client: TestClient) -> TestClient:
    login(client, ADMIN)
    return client


def get_ids(admin_client: TestClient) -> tuple[dict[str, int], dict[str, int]]:
    """Return ({email: user_id}, {service_code: service_id}) from admin APIs."""
    users = {u["email"]: u["id"] for u in admin_client.get("/api/admin/users").json()}
    services = {s["code"]: s["id"] for s in admin_client.get("/api/admin/services").json()}
    return users, services
