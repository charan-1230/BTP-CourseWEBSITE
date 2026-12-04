"""Re-exports get_db. Auth dependencies (get_current_user, require_role) live in app/routers/deps.py."""
from sqlalchemy.orm import Session  # noqa: F401  (re-exported for routers: Depends(get_db))

from app.core.database import get_db  # noqa: F401
