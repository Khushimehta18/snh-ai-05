"""Application factory. Only the health endpoint exists in Phase 3."""
from fastapi import FastAPI

from backend.app.config import Settings, get_settings
from backend.app.errors import register_error_handlers
from backend.app.logging_setup import configure_logging


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)
    app = FastAPI(title="TrustChain AI", version="0.0.0")
    app.state.settings = settings
    register_error_handlers(app)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "llm_provider": settings.llm_provider}

    return app


app = create_app
