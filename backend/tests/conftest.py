"""Test configuration: an isolated in-memory SQLite database, demo-mode AI."""

import os

# Must be set before the app is imported.
os.environ["DATABASE_URL"] = "sqlite+pysqlite:///:memory:"
os.environ["SEED_DEMO_DATA"] = "false"
os.environ["ANTHROPIC_API_KEY"] = ""
os.environ["JWT_SECRET"] = "test-secret-key-that-is-long-enough-0123456789"

import pytest
from fastapi.testclient import TestClient

from app.core.security import create_access_token, hash_password
from app.database.session import Base, SessionLocal, engine
from app.main import app
from app.models import User
from app.services import ai_service


@pytest.fixture(autouse=True)
def _reset_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    ai_service.get_llm.cache_clear()
    yield
    ai_service.get_llm.cache_clear()


@pytest.fixture
def client() -> TestClient:
    with TestClient(app) as c:
        yield c


def _make_user(email: str, role: str) -> User:
    with SessionLocal() as db:
        user = User(email=email, full_name=email.split("@")[0].title(), role=role, hashed_password=hash_password("Secret123!"))
        db.add(user)
        db.commit()
        db.refresh(user)
        return user


@pytest.fixture
def admin_user() -> User:
    return _make_user("admin@test.dev", "admin")


@pytest.fixture
def rep_user() -> User:
    return _make_user("rep@test.dev", "sales_rep")


@pytest.fixture
def admin_headers(admin_user: User) -> dict:
    return {"Authorization": f"Bearer {create_access_token(admin_user.id, admin_user.role)}"}


@pytest.fixture
def rep_headers(rep_user: User) -> dict:
    return {"Authorization": f"Bearer {create_access_token(rep_user.id, rep_user.role)}"}


@pytest.fixture
def make_customer(client: TestClient, admin_headers: dict):
    counter = {"n": 0}

    def _make(**overrides) -> dict:
        counter["n"] += 1
        payload = {
            "name": f"Customer {counter['n']}",
            "email": f"customer{counter['n']}@example.com",
            "phone": "+1 555 0100",
            "company": "Acme Corp",
            "industry": "Technology",
            "location": "Seattle, WA",
            "status": "active",
        } | overrides
        r = client.post("/api/customers", json=payload, headers=admin_headers)
        assert r.status_code == 201, r.text
        return r.json()

    return _make
