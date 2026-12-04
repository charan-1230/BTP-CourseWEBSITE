"""Errors render a friendly page for browsers, an alert fragment for HTMX and JSON otherwise (R7/B26)."""
import json

import pytest
from fastapi.testclient import TestClient

from app.main import app
from tests.helpers import login

HTML = {"accept": "text/html"}
RAW_DB_TEXT = ("violates", "constraint", "psycopg", "Traceback", "SELECT ")


def _student(client, make_user):
    make_user("st@example.com")
    return login(client, "st@example.com")


def test_forbidden_page_for_browser(client, make_user):
    _student(client, make_user)
    r = client.get("/users", headers=HTML)
    assert r.status_code == 403 and "Not allowed" in r.text and 'href="/"' in r.text


def test_not_found_page_for_missing_object_and_unknown_url(client, make_user):
    _student(client, make_user)
    assert "Not found" in client.get("/papers/999999", headers=HTML).text
    r = client.get("/no-such-page", headers=HTML)
    assert r.status_code == 404 and "That page does not exist." in r.text


def test_conflict_page_has_friendly_message(client, make_user, db):
    from app.services import modules, papers

    ta = make_user("ta@example.com", role="TA")
    module = modules.create_module(db, ta, "M", None)
    papers.add_paper(db, ta, module.module_id, "P", "https://example.org/x")
    db.commit()
    csrf = login(client, "ta@example.com")
    r = client.delete(f"/modules/{module.module_id}", headers={**csrf, **HTML})
    assert r.status_code == 409 and "Not possible" in r.text and "paper(s)" in r.text
    assert not any(t in r.text for t in RAW_DB_TEXT)


def test_htmx_and_json_responses_are_unchanged(client, make_user):
    _student(client, make_user)
    r = client.get("/users", headers={"hx-request": "true", **HTML})
    assert r.status_code == 403 and json.loads(r.headers["HX-Trigger"])["toast"]["kind"] == "danger" and "<html" not in r.text
    r = client.get("/users", headers={"accept": "application/json"})
    assert r.status_code == 403 and "detail" in r.json()


def test_unexpected_error_shows_fixed_message_only():
    @app.get("/_boom")
    def boom():
        raise RuntimeError("secret internal detail")

    try:
        with TestClient(app, raise_server_exceptions=False) as c:
            r = c.get("/_boom", headers=HTML)
    finally:
        app.router.routes[:] = [x for x in app.router.routes if getattr(x, "path", "") != "/_boom"]
    assert r.status_code == 500 and "Something went wrong" in r.text
    assert "secret internal detail" not in r.text
