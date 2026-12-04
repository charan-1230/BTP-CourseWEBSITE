"""Sweeps over every route: a new feature that forgets login or CSRF fails here automatically."""
import re

import pytest

from app.main import app
from tests.helpers import anonymous_csrf, login

PUBLIC = {("GET", "/health"), ("GET", "/login"), ("POST", "/login")}
SKIP_PREFIXES = ("/docs", "/redoc", "/openapi.json", "/static")


def _routes():
    found = []
    for path, methods in app.openapi()["paths"].items():
        for method in methods:
            if method.upper() in ("GET", "POST", "DELETE", "PUT", "PATCH") and (method.upper(), path) not in PUBLIC \
                    and not path.startswith(SKIP_PREFIXES):
                found.append((method.upper(), _fill(path)))
    return found


def _fill(path: str) -> str:
    return re.sub(r"\{[^}]+\}", "1", path)


ROUTES = _routes()


def test_the_sweep_actually_finds_the_routes():
    assert len(ROUTES) >= 30 and ("POST", "/modules") in ROUTES and ("DELETE", "/term-papers/1/collaborators/1") in ROUTES


@pytest.mark.parametrize("method,path", [r for r in ROUTES if r != ("POST", "/logout")])  # logging out twice just redirects
def test_anonymous_requests_are_refused(client, method, path):
    r = client.request(method, path, headers=anonymous_csrf(client))
    assert r.status_code == 401, f"{method} {path} is reachable without logging in"


@pytest.mark.parametrize("method,path", [(m, p) for m, p in ROUTES if m in ("POST", "DELETE", "PUT", "PATCH")])
def test_writes_without_csrf_token_are_refused(client, make_user, method, path):
    make_user("s@example.com")
    login(client, "s@example.com")
    r = client.request(method, path)  # logged in, but no token
    assert r.status_code == 403, f"{method} {path} accepts a request without a CSRF token"


STAFF_ONLY = [
    ("POST", "/modules", {"module_name": "M"}),
    ("POST", "/modules/1", {"module_name": "M"}),
    ("POST", "/modules/order", {"modules": "1", "papers": "1:"}),
    ("DELETE", "/modules/1", None),
    ("POST", "/modules/1/papers", {"title": "T", "paper_url": "https://e.org"}),
    ("POST", "/papers/1", {"title": "T", "paper_url": "https://e.org"}),
    ("DELETE", "/papers/1", None),
    ("POST", "/papers/1/submission-settings", {}),
    ("GET", "/papers/1/submissions", None),
]
PROFESSOR_ONLY = [
    ("GET", "/users", None),
    ("POST", "/users/tas", {"full_name": "T", "email": "t@example.com"}),
    ("POST", "/users/1/active", {"active": "false"}),
]


@pytest.mark.parametrize("method,path,data", STAFF_ONLY)
def test_students_cannot_use_staff_routes(client, make_user, method, path, data):  # B6
    make_user("s@example.com")
    h = login(client, "s@example.com")
    assert client.request(method, path, data=data, headers=h).status_code == 403


@pytest.mark.parametrize("method,path,data", PROFESSOR_ONLY)
@pytest.mark.parametrize("role", ["student", "TA"])
def test_only_the_professor_manages_the_team(client, make_user, role, method, path, data):  # B1
    make_user("x@example.com", role=role)
    h = login(client, "x@example.com")
    assert client.request(method, path, data=data, headers=h).status_code == 403


@pytest.mark.parametrize("role", ["TA", "professor"])
def test_only_students_submit_summaries(client, make_user, role):  # B2
    make_user("x@example.com", role=role)
    h = login(client, "x@example.com")
    assert client.post("/papers/1/submission", data={"content": "text"}, headers=h).status_code == 403
    assert client.get("/papers/1/submission").status_code == 403
