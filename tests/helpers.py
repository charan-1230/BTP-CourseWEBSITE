"""Small helpers shared by the sweep and workflow tests (HTTP level)."""
import re

TOKEN = re.compile(r'name="csrf_token" value="([^"]+)"')


def login(client, email: str, password: str = "pw") -> dict:
    """Log in (replacing any current session) and return the CSRF header for further writes."""
    client.post("/logout", headers={"X-CSRF-Token": ""})
    token = TOKEN.search(client.get("/login").text).group(1)
    client.post("/login", data={"email": email, "password": password, "csrf_token": token})
    return {"X-CSRF-Token": TOKEN.search(client.get("/").text).group(1)}


def anonymous_csrf(client) -> dict:
    """A valid CSRF token for a visitor who is not logged in (the login page creates one)."""
    return {"X-CSRF-Token": TOKEN.search(client.get("/login").text).group(1)}


def first_id(pattern: str, html: str) -> int:
    return int(re.search(pattern, html).group(1))


def created_id(response) -> int:
    """The id of what a create call made, read from its HX-Redirect (/<kind>/<id>)."""
    return int(response.headers["HX-Redirect"].rsplit("/", 1)[1])
