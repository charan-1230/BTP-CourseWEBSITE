"""Jinja2 environment shared by all routers."""
from pathlib import Path

from fastapi.templating import Jinja2Templates

from app.utils.markdown import render_markdown
from app.utils.time import to_display_tz

BASE_DIR = Path(__file__).resolve().parent.parent



def _auth_context(request) -> dict:
    """Every template gets the logged-in user (set by get_current_user) and the CSRF token."""
    return {
        "current_user": getattr(request.state, "user", None),
        "csrf_token": request.session.get("csrf_token", "") if "session" in request.scope else "",
    }


templates = Jinja2Templates(directory=str(BASE_DIR / "templates"), context_processors=[_auth_context])
templates.env.filters["markdown"] = render_markdown
templates.env.filters["local_time"] = lambda dt, fmt="%d %b %Y, %H:%M": (
    to_display_tz(dt).strftime(fmt) if dt else ""
)
