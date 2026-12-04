"""Base layout: role-aware navigation, active link, CSRF header, toast area."""
import pytest

from tests.helpers import login


def _home(client, make_user, role):
    make_user(f"{role}@example.com", role=role)
    login(client, f"{role}@example.com")
    return client.get("/").text


@pytest.mark.parametrize("role", ["professor", "TA", "student"])
def test_nav_links_per_role(client, make_user, role):
    html = _home(client, make_user, role)
    for href in ('href="/modules"', 'href="/proposals"', 'href="/term-papers"', 'href="/profile"'):
        assert href in html
    assert ('href="/users"' in html) is (role == "professor")
    assert 'id="toasts"' in html and "X-CSRF-Token" in html and "Log out" in html


def test_active_link_follows_current_path(client, make_user):
    _home(client, make_user, "student")
    html = client.get("/modules").text
    assert 'class="nav-link active" href="/modules"' in html
    assert 'class="nav-link " href="/proposals"' in html


def test_login_page_has_no_navigation(client):
    html = client.get("/login").text
    assert 'href="/modules"' not in html and "Log out" not in html


def test_page_has_toasts_confirm_dialog_progress_bar_and_no_inline_code(client, make_user):
    html = _home(client, make_user, "student")
    assert 'id="confirm-modal"' in html and 'id="progress"' in html and "js/app.js" in html
    assert "onclick=" not in html and "hx-on" not in html and "style=" not in html
    assert '"swap": false' in html  # error responses are shown as toasts, never swapped into the page


def test_logout_button_has_no_border_and_discussions_have_a_gap(client, make_user):
    html = _home(client, make_user, "student")
    logout = html.split("Log out")[0].rsplit("<button", 1)[1]
    assert "btn-link" in logout and "outline" not in logout
    assert 'id="discussions-list" class="mt-5"' in open("app/templates/discussions/_list.html").read()


def test_professor_badge_is_purple_and_others_are_not(client, make_user):
    for role, purple in (("professor", True), ("TA", False), ("student", False)):
        client.cookies.clear()
        html = _home(client, make_user, role)
        assert ("text-bg-purple" in html) is purple, role


def test_edit_and_delete_icons_are_boxless(client, make_user, db):
    from app.services import modules, papers

    ta = make_user("ta@example.com", role="TA")
    m = modules.create_module(db, ta, "M", None)
    p = papers.add_paper(db, ta, m.module_id, "Paper", "https://e.org/p")
    db.commit()
    login(client, "ta@example.com")
    for page in (client.get(f"/papers/{p.paper_id}").text, client.get("/modules").text):
        icons = [b for b in page.split("<button")[1:] if "bi-pencil\"" in b.split("</button>")[0] or "bi-trash\"" in b.split("</button>")[0]]
        assert icons, "no icon buttons found"
        assert all("icon-btn" in b.split(">")[0] and "btn-outline" not in b.split(">")[0] for b in icons)
