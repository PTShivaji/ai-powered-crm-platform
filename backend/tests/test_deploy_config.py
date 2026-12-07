"""Deployment configuration: DATABASE_URL handling, Supabase SSL, production safety guards."""

import asyncio

import pytest
from sqlalchemy import make_url, text

from app import main
from app.core.config import Settings
from app.database import session as db_session
from app.database.session import engine

STRONG_SECRET = "a-strong-random-secret-value-for-tests-0123456789"
SUPABASE_URL = "postgresql://postgres.abcd:pw@aws-0-ap-southeast-1.pooler.supabase.com:5432/postgres"


def _settings(monkeypatch, **kwargs) -> Settings:
    """Settings isolated from the developer's backend/.env and the test env vars."""
    for var in ("DATABASE_URL", "LOCAL_DATABASE_URL", "ENVIRONMENT", "JWT_SECRET"):
        monkeypatch.delenv(var, raising=False)
    kwargs.setdefault("jwt_secret", STRONG_SECRET)
    return Settings(_env_file=None, **kwargs)


# ---------------------------------------------------------------- DATABASE_URL


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        ("postgres://u:p@h:5432/db", "postgresql+psycopg://u:p@h:5432/db"),
        ("postgresql://u:p@h:5432/db?sslmode=require", "postgresql+psycopg://u:p@h:5432/db?sslmode=require"),
        ("postgresql+psycopg://u:p@h:5432/db", "postgresql+psycopg://u:p@h:5432/db"),
        ("sqlite:///./crm.db", "sqlite:///./crm.db"),
    ],
)
def test_database_url_always_uses_psycopg_driver(monkeypatch, given, expected):
    assert _settings(monkeypatch, database_url=given).database_url == expected


def test_database_url_takes_precedence_over_local_fallback(monkeypatch):
    for var in ("DATABASE_URL", "LOCAL_DATABASE_URL"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("LOCAL_DATABASE_URL", "postgresql+psycopg://crm:x@db:5432/crm")
    assert "@db:5432" in Settings(_env_file=None).database_url  # local Docker default

    monkeypatch.setenv("DATABASE_URL", SUPABASE_URL)
    assert "pooler.supabase.com" in Settings(_env_file=None).database_url  # backend/.env / Render wins


def test_supabase_host_gets_ssl_and_bounded_pool(monkeypatch):
    monkeypatch.setattr(db_session.settings, "database_sslmode", None)
    kwargs = db_session._postgres_engine_kwargs(make_url(SUPABASE_URL))
    assert kwargs["connect_args"] == {"sslmode": "require"}
    assert kwargs["pool_pre_ping"] is True
    assert kwargs["pool_size"] == db_session.settings.database_pool_size


def test_explicit_sslmode_is_respected(monkeypatch):
    monkeypatch.setattr(db_session.settings, "database_sslmode", None)
    # sslmode already in the URL: left to libpq, not overridden
    assert "connect_args" not in db_session._postgres_engine_kwargs(make_url(SUPABASE_URL + "?sslmode=verify-full"))
    # local Docker database: no SSL forced
    assert "connect_args" not in db_session._postgres_engine_kwargs(make_url("postgresql+psycopg://crm:x@db:5432/crm"))
    monkeypatch.setattr(db_session.settings, "database_sslmode", "verify-full")
    assert db_session._postgres_engine_kwargs(make_url(SUPABASE_URL))["connect_args"] == {"sslmode": "verify-full"}


# ---------------------------------------------------------------- production guards


def test_production_rejects_placeholder_jwt_secret(monkeypatch):
    with pytest.raises(ValueError, match="JWT_SECRET"):
        _settings(monkeypatch, environment="production", database_url=SUPABASE_URL,
                  jwt_secret="change-this-to-a-long-random-secret-in-production")


def test_production_rejects_sqlite(monkeypatch):
    with pytest.raises(ValueError, match="SQLite"):
        _settings(monkeypatch, environment="production", database_url="sqlite:///./crm.db")


def test_table_creation_defaults(monkeypatch):
    assert _settings(monkeypatch).create_tables_on_startup is True
    prod = _settings(monkeypatch, environment="production", database_url=SUPABASE_URL)
    assert prod.create_tables_on_startup is False
    assert _settings(monkeypatch, environment="production", database_url=SUPABASE_URL,
                     auto_create_tables=True).create_tables_on_startup is True


def test_cors_origins_tolerate_trailing_slash(monkeypatch):
    s = _settings(monkeypatch, cors_origins="https://nimbus.vercel.app/, http://localhost:3000")
    assert s.cors_origin_list == ["https://nimbus.vercel.app", "http://localhost:3000"]


# ---------------------------------------------------------------- startup behaviour


def _run_lifespan():
    async def _go():
        async with main.lifespan(main.app):
            pass

    asyncio.run(_go())


def test_production_startup_never_creates_tables_or_seeds(monkeypatch):
    calls = []
    monkeypatch.setattr(main.settings, "environment", "production")
    monkeypatch.setattr(main.settings, "auto_create_tables", None)
    monkeypatch.setattr(main.settings, "seed_demo_data", True)
    monkeypatch.setattr(main.Base.metadata, "create_all", lambda **kw: calls.append("create_all"))
    monkeypatch.setattr(main, "seed_demo_data", lambda db: calls.append("seed"))
    _run_lifespan()  # all tables exist (conftest), so the read-only check passes
    assert calls == []


def test_startup_fails_fast_when_tables_are_missing(monkeypatch):
    monkeypatch.setattr(main.settings, "auto_create_tables", False)
    with engine.begin() as conn:
        conn.execute(text("DROP TABLE faq_chunks"))
    with pytest.raises(RuntimeError, match="faq_chunks"):
        _run_lifespan()


def test_local_startup_still_creates_tables_and_seeds(monkeypatch):
    calls = []
    monkeypatch.setattr(main.settings, "seed_demo_data", True)
    monkeypatch.setattr(main, "seed_demo_data", lambda db: calls.append("seed"))
    _run_lifespan()
    assert calls == ["seed"]


def test_cors_allows_configured_origin(client):
    r = client.options(
        "/api/health", headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"}
    )
    assert r.headers.get("access-control-allow-origin") == "http://localhost:5173"
