"""Maps AppError and database errors to user-friendly responses (HTML, HTMX fragment or JSON)."""
import logging

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from sqlalchemy.exc import IntegrityError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.exceptions import AppError, Conflict, NotAuthenticated
from app.core.templating import notify, templates

log = logging.getLogger(__name__)

TITLES = {403: "Not allowed", 404: "Not found", 405: "Not allowed", 409: "Not possible", 500: "Something went wrong"}

FK_VIOLATION = "23503"
UNIQUE_VIOLATION = "23505"


def translate_integrity_error(exc: IntegrityError) -> AppError:
    """Turn a raw DB integrity error into a friendly AppError (B26)."""
    code = getattr(exc.orig, "pgcode", None)
    if code == FK_VIOLATION:
        return Conflict("Cannot delete or change this item because other records depend on it.")
    if code == UNIQUE_VIOLATION:
        return Conflict("This item already exists.")
    return Conflict("The change conflicts with existing data.")


def _respond(request: Request, status_code: int, message: str) -> Response:
    if request.headers.get("hx-request"):
        # HTMX: the page does not swap error responses; app.js shows the toast sent in HX-Trigger.
        html = f'<div class="alert alert-danger" role="alert">{_escape(message)}</div>'
        return notify(HTMLResponse(html, status_code=status_code), message, "danger")
    if "text/html" in request.headers.get("accept", ""):
        context = {"status_code": status_code, "title": TITLES.get(status_code, "Request refused"), "message": message}
        return templates.TemplateResponse(request, "errors/error.html", context, status_code=status_code)
    return JSONResponse({"detail": message}, status_code=status_code)


def _escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(NotAuthenticated)
    async def _not_authenticated(request: Request, exc: NotAuthenticated):
        if request.headers.get("hx-request"):
            return Response(status_code=401, headers={"HX-Redirect": "/login"})
        if "text/html" in request.headers.get("accept", ""):
            return RedirectResponse("/login", status_code=303)
        return _respond(request, exc.status_code, exc.message)

    @app.exception_handler(AppError)
    async def _app_error(request: Request, exc: AppError):
        return _respond(request, exc.status_code, exc.message)

    @app.exception_handler(IntegrityError)
    async def _integrity_error(request: Request, exc: IntegrityError):
        err = translate_integrity_error(exc)
        return _respond(request, err.status_code, err.message)

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(request: Request, exc: StarletteHTTPException):
        # Unknown URL (404) or wrong method (405): never show Starlette's plain text.
        message = "That page does not exist." if exc.status_code == 404 else "This action is not allowed here."
        return _respond(request, exc.status_code, message)

    @app.exception_handler(Exception)
    async def _unexpected(request: Request, exc: Exception):
        log.exception("Unhandled error on %s %s", request.method, request.url.path)
        return _respond(request, 500, "Something went wrong on our side. Please try again.")
