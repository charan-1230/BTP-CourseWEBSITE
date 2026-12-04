"""Jinja2 environment shared by all routers."""
from pathlib import Path

from fastapi.templating import Jinja2Templates

from app.utils.markdown import render_markdown
from app.utils.time import to_display_tz

BASE_DIR = Path(__file__).resolve().parent.parent

templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))
templates.env.filters["markdown"] = render_markdown
templates.env.filters["local_time"] = lambda dt, fmt="%d %b %Y, %H:%M": (
    to_display_tz(dt).strftime(fmt) if dt else ""
)
