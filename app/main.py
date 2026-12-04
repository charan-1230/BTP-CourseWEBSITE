"""Application factory. Feature routers are registered in app/routers/__init__.py (one line per feature)."""
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app.core.config import get_settings
from app.core.database import get_engine
from app.core.error_handlers import register_error_handlers
from app.core.templating import BASE_DIR
from app.routers import register_routers


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="BTP Course Website", docs_url=None if settings.is_production else "/docs")
    app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
    register_error_handlers(app)
    register_routers(app)

    @app.get("/health", tags=["system"])
    def health():
        """Liveness + database connectivity check."""
        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
        return {"status": "ok", "semester": settings.current_semester}

    return app


app = create_app()
