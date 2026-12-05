"""Application factory: health endpoint and the application and evidence API."""
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from backend.app.api.applications import router as applications_router
from backend.app.api.decisions import router as decisions_router
from backend.app.config import Settings, get_settings
from backend.app.db.connection import session
from backend.app.db.migrate import apply_migrations
from backend.app.errors import register_error_handlers
from backend.app.logging_setup import configure_logging
from backend.app.policy.config import DEFAULT_CONFIG_PATH, load_config


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)
    policy = load_config(settings.policy_config_path or DEFAULT_CONFIG_PATH)  # a bad file stops startup

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        with session(settings.database_path) as db:  # create or upgrade the schema at startup
            apply_migrations(db)
        yield

    app = FastAPI(title="TrustChain AI", version="0.0.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.policy = policy
    register_error_handlers(app)
    app.include_router(applications_router)
    app.include_router(decisions_router)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "llm_provider": settings.llm_provider}

    return app


app = create_app
