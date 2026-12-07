from collections.abc import Generator

from sqlalchemy import URL, create_engine, event, make_url
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings

settings = get_settings()

_SUPABASE_HOST_SUFFIXES = (".supabase.com", ".supabase.co")


def _postgres_engine_kwargs(url: URL) -> dict:
    kwargs: dict = {
        "pool_pre_ping": True,  # poolers (e.g. Supabase Session Pooler) close idle connections
        "pool_size": settings.database_pool_size,
        "max_overflow": settings.database_max_overflow,
    }
    sslmode = settings.database_sslmode
    if sslmode is None and "sslmode" not in url.query and (url.host or "").endswith(_SUPABASE_HOST_SUFFIXES):
        sslmode = "require"
    if sslmode is not None:
        kwargs["connect_args"] = {"sslmode": sslmode}
    return kwargs


_url = make_url(settings.database_url)
_engine_kwargs: dict = _postgres_engine_kwargs(_url) if _url.get_backend_name() == "postgresql" else {}
if settings.database_url.startswith("sqlite"):
    # SQLite is only used for tests / quick local runs.
    _engine_kwargs = {"connect_args": {"check_same_thread": False}}
    if ":memory:" in settings.database_url or settings.database_url.rstrip("/") == "sqlite:":
        _engine_kwargs["poolclass"] = StaticPool

engine = create_engine(settings.database_url, **_engine_kwargs)

if engine.dialect.name == "sqlite":

    @event.listens_for(engine, "connect")
    def _enable_sqlite_fks(dbapi_connection, _record):  # pragma: no cover - sqlite only
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
