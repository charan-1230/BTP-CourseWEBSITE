"""Shared FastAPI dependencies. get_current_user / require_role are implemented in Phase 1."""
from sqlalchemy.orm import Session  # noqa: F401  (re-exported for routers: Depends(get_db))

from app.core.database import get_db  # noqa: F401
