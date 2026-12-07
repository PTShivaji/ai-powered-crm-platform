import logging
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

from app import models  # noqa: F401  (register models with metadata)
from app.api.routes import activities, ai, auth, customers, dashboard, leads, opportunities
from app.core.config import get_settings
from app.database.session import Base, SessionLocal, engine
from app.services.ai_client import AIServiceError
from app.services.seed import seed_demo_data

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("crm")
settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    logger.info(
        "Database: %s (environment=%s)", engine.url.render_as_string(hide_password=True).split("@")[-1], settings.environment
    )
    if settings.create_tables_on_startup:
        # create_all only creates missing tables/indexes; it never alters or drops existing ones.
        Base.metadata.create_all(bind=engine)
    else:
        # Read-only check: fail fast instead of serving 500s against an incomplete schema.
        missing = set(Base.metadata.tables) - set(inspect(engine).get_table_names())
        if missing:
            raise RuntimeError(f"Database is missing tables: {', '.join(sorted(missing))}")
    if settings.seed_demo_data and settings.is_production:
        logger.warning("SEED_DEMO_DATA is ignored in production; demo data is never seeded there")
    elif settings.seed_demo_data:
        with SessionLocal() as db:
            seed_demo_data(db)
    logger.info("AI mode: %s", "live" if settings.ai_live else "demo")
    yield


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="AI-powered CRM: customers, leads, pipeline, activities and AI assistance.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_origin_regex=settings.cors_origin_regex,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
    expose_headers=["X-Total-Count"],
)


@app.exception_handler(AIServiceError)
async def ai_error_handler(_: Request, exc: AIServiceError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": str(exc)})


@app.exception_handler(IntegrityError)
async def integrity_error_handler(_: Request, exc: IntegrityError) -> JSONResponse:
    logger.warning("Integrity error: %s", type(exc.orig).__name__)
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={"detail": "The request conflicts with existing data (duplicate or invalid reference)."},
    )


@app.exception_handler(Exception)
async def unhandled_error_handler(_: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled error: %s", type(exc).__name__)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


api = APIRouter(prefix="/api")
for r in (
    auth.router,
    auth.users_router,
    dashboard.router,
    customers.router,
    leads.router,
    opportunities.router,
    activities.router,
    ai.router,
    ai.faq_router,
):
    api.include_router(r)


@api.get("/health", tags=["health"])
def health() -> dict:
    with SessionLocal() as db:
        db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "ok", "ai_mode": "live" if settings.ai_live else "demo"}


app.include_router(api)
