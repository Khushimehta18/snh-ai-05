"""Application factory: health endpoint and the application and evidence API."""
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI

from backend.app.api.applications import router as applications_router
from backend.app.api.audit import router as audit_router
from backend.app.api.auth import require_token
from backend.app.api.decisions import router as decisions_router
from backend.app.api.feedback import router as feedback_router
from backend.app.api.params import BodyLimitMiddleware
from backend.app.api.ratelimit import RateLimitMiddleware
from backend.app.audit.anchor import default_anchor_path
from backend.app.confidence.config import (
    DEFAULT_CALIBRATOR_PATH,
    DEFAULT_CONFIDENCE_PATH,
    load_calibrator_config,
    load_confidence_config,
)
from backend.app.config import Settings, get_settings
from backend.app.db.connection import session
from backend.app.db.migrate import apply_migrations
from backend.app.errors import register_error_handlers
from backend.app.feedback.config import load_outcome_rules
from backend.app.logging_setup import configure_logging
from backend.app.policy.config import DEFAULT_CONFIG_PATH, V2_CONFIG_PATH, load_config


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)
    # A bad file stops startup. Both packaged versions stay selectable so Phase 5 decisions replay; a configured file
    # replaces its version and becomes the default.
    policies = {c.version: c for c in (load_config(DEFAULT_CONFIG_PATH), load_config(V2_CONFIG_PATH))}
    default = load_config(settings.policy_config_path or V2_CONFIG_PATH)
    policies[default.version] = default
    confidence = load_confidence_config(settings.confidence_config_path or DEFAULT_CONFIDENCE_PATH)
    calibrator = load_calibrator_config(settings.calibrator_config_path or DEFAULT_CALIBRATOR_PATH)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        with session(settings.database_path) as db:  # create or upgrade the schema at startup
            apply_migrations(db)
        yield

    app = FastAPI(title="TrustChain AI", version="0.0.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.policies = policies
    app.state.default_rules_version = default.version
    app.state.confidence = confidence
    app.state.calibrator = calibrator
    app.state.outcome_rules = load_outcome_rules()
    app.state.anchor_path = default_anchor_path(settings.database_path, settings.audit_head_path)
    register_error_handlers(app)
    app.add_middleware(BodyLimitMiddleware)
    app.add_middleware(RateLimitMiddleware, limit=settings.rate_limit_per_minute)  # added last, so it runs first
    app.include_router(applications_router, dependencies=[Depends(require_token)])
    app.include_router(decisions_router, dependencies=[Depends(require_token)])
    app.include_router(audit_router, dependencies=[Depends(require_token)])
    app.include_router(feedback_router, dependencies=[Depends(require_token)])

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "llm_provider": settings.llm_provider}

    return app


app = create_app
