"""Jinja2 environment shared by all routers, and `notify` (the toast message sent with an HTMX response)."""
import json
from pathlib import Path

from fastapi.templating import Jinja2Templates

from app.utils import limits
from app.utils.markdown import render_markdown
from app.utils.time import to_display_tz

BASE_DIR = Path(__file__).resolve().parent.parent


def _auth_context(request) -> dict:
    """Every template gets the logged-in user (set by get_current_user), the CSRF token, the current
    path (active nav link) and the length limits (input maxlength, same source as the service checks)."""
    return {
        "current_user": getattr(request.state, "user", None),
        "current_path": request.url.path,
        "limits": limits,
        "csrf_token": request.session.get("csrf_token", "") if "session" in request.scope else "",
    }


templates = Jinja2Templates(directory=str(BASE_DIR / "templates"), context_processors=[_auth_context])
templates.env.filters["markdown"] = render_markdown
templates.env.filters["local_time"] = lambda dt, fmt="%d %b %Y, %H:%M": (
    to_display_tz(dt).strftime(fmt) if dt else ""
)


def notify(response, message: str, kind: str = "success", focus: str | None = None):
    """Ask the page (static/js/app.js) to show a toast; `focus` is an element id to scroll to and highlight."""
    # After the swap (so `focus` exists); an error response is never swapped, so it fires at once.
    header = "HX-Trigger" if kind == "danger" else "HX-Trigger-After-Swap"
    response.headers[header] = json.dumps({"toast": {"kind": kind, "message": message, "focus": focus}})
    return response


def flash(request, message: str, kind: str = "success") -> None:
    """A toast for the NEXT full page (used before an HX-Redirect); shown once by base.html."""
    request.session["toast"] = {"kind": kind, "message": message, "focus": None}


def _take_toast(request) -> str:
    toast = request.session.pop("toast", None) if "session" in request.scope else None
    return json.dumps(toast) if toast else ""


templates.env.globals["take_toast"] = _take_toast
