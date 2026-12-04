import re

from tests.api.test_modules_routes import _login
from tests.helpers import created_id


def _as(client, make_user, email, role="student"):
    make_user(email, role=role)
    return {"X-CSRF-Token": _login(client, email)}


def test_flow(client, make_user):
    h = _as(client, make_user, "ann@example.com")
    r = client.post("/proposals", data={"title": "Graph nets", "description": "**why**", "reference_links": "https://e.org/p"}, headers=h)
    pid = created_id(r)
    client.post("/proposals", data={"title": "Other thing", "description": "d"}, headers=h)
    page = client.get("/proposals", params={"q": "graph"})
    assert "Graph nets" in page.text and "Other thing" not in page.text.split('id="proposals-table"')[1].split("New proposal")[0]
    assert "available" in client.get("/proposals", params={"status": "available"}).text
    detail = client.get(f"/proposals/{pid}")
    assert "<strong>why</strong>" in detail.text and 'href="https://e.org/p"' in detail.text and "Delete" in detail.text
    r = client.post(f"/proposals/{pid}", data={"title": "Graph nets v2", "description": "d2"}, headers=h)
    assert "Graph nets v2" in r.text and "edited" in r.text
    assert client.post(f"/proposals/{pid}", data={"title": "x", "description": "y", "reference_links": "http://bad"}, headers=h).status_code == 422
    r = client.delete(f"/proposals/{pid}", headers=h)
    assert r.status_code == 200 and r.headers["HX-Redirect"] == "/proposals"
    assert client.get(f"/proposals/{pid}").status_code == 404


def test_others_cannot_edit_or_delete_and_professor_can_delete(client, make_user):
    h = _as(client, make_user, "ann@example.com")
    r = client.post("/proposals", data={"title": "T", "description": "d"}, headers=h)
    pid = created_id(r)
    client.post("/logout", headers=h)
    h2 = _as(client, make_user, "bob@example.com")
    page = client.get(f"/proposals/{pid}")
    assert page.status_code == 200 and "Delete" not in page.text
    assert client.post(f"/proposals/{pid}", data={"title": "x", "description": "y"}, headers=h2).status_code == 403
    assert client.delete(f"/proposals/{pid}", headers=h2).status_code == 403
    client.post("/logout", headers=h2)
    hp = _as(client, make_user, "prof@example.com", "professor")
    assert client.delete(f"/proposals/{pid}", headers=hp).status_code == 200


def test_anonymous_is_401(client):
    assert client.get("/proposals").status_code == 401


def test_new_page_form_for_every_role_and_anonymous(client, make_user):
    assert client.get("/proposals/new").status_code == 401
    for role in ("student", "TA", "professor"):
        client.cookies.clear()
        _as(client, make_user, f"{role}@example.com", role)
        page = client.get("/proposals/new").text
        assert 'maxlength="300"' in page and 'maxlength="20000"' in page
        assert "Cancel and return to proposals" in page and "Submit proposal" in page


def test_create_redirects_to_the_new_proposal_and_invalid_creates_nothing(client, make_user):
    h = _as(client, make_user, "ann@example.com")
    r = client.post("/proposals", data={"title": "Idea", "description": "d"}, headers=h)
    pid = created_id(r)
    assert r.status_code == 200 and "Idea" in client.get(f"/proposals/{pid}").text
    r = client.post("/proposals", data={"title": "Bad", "description": "d", "reference_links": "http://x.org"}, headers=h)
    assert r.status_code == 422 and "Bad" not in client.get("/proposals").text


def test_list_cards_show_creator_excerpt_badge_and_new_button(client, make_user):
    h = _as(client, make_user, "ann@example.com")
    client.post("/proposals", data={"title": "Graph nets", "description": "<b>x</b> " + "y" * 300}, headers=h)
    page = client.get("/proposals").text
    assert "by Test User" in page and "&lt;b&gt;x&lt;/b&gt;" in page and "available" in page
    assert 'href="/proposals/new"' in page and 'hx-post="/proposals"' not in page
    assert "No proposals found." in client.get("/proposals", params={"q": "zzz"}).text


def test_mine_filter_only_lists_own(client, make_user):
    ha = _as(client, make_user, "ann@example.com")
    client.post("/proposals", data={"title": "Annie idea", "description": "d"}, headers=ha)
    client.post("/logout", headers=ha)
    hb = _as(client, make_user, "bob@example.com")
    client.post("/proposals", data={"title": "Bobby idea", "description": "d"}, headers=hb)
    table = client.get("/proposals", params={"view": "mine"}).text.split('id="proposals-table"')[1]
    assert "Bobby idea" in table and "Annie idea" not in table


def test_detail_side_cards_by_viewer_and_state(client, make_user):
    h = _as(client, make_user, "ann@example.com")
    pid = created_id(client.post("/proposals", data={"title": "Idea", "description": "d", "reference_links": "https://e.org/p"}, headers=h))
    own = client.get(f"/proposals/{pid}").text
    assert "Start term paper" in own and 'aria-label="Edit proposal"' in own and 'aria-label="Delete proposal"' in own and "Manage" not in own and "arrive in a later version" in own
    r = client.post(f"/proposals/{pid}", data={"title": "Idea2", "description": "d"}, headers=h)
    assert "Proposal saved." in r.headers["HX-Trigger-After-Swap"]
    client.post(f"/proposals/{pid}/term-paper", data={"title": "TP", "github_repo_url": "https://github.com/x/y"}, headers=h)
    taken = client.get(f"/proposals/{pid}").text
    assert "Started by Test User" in taken and "Start term paper" not in taken and "taken" in taken
    client.post("/logout", headers=h)
    _as(client, make_user, "bob@example.com")
    other = client.get(f"/proposals/{pid}").text
    assert 'aria-label="Delete proposal"' not in other and 'aria-label="Edit proposal"' not in other and "Manage" not in other


def test_graded_proposal_shows_lock_notice_and_no_edit_form(client, make_user, db):
    from app.models import ProposalReview
    from app.services import proposals

    ann, ta = make_user("ann@example.com"), make_user("ta@example.com", role="TA")
    p = proposals.create_proposal(db, ann, "Idea", "d")
    db.add(ProposalReview(proposal_id=p.proposal_id, reviewer_user_id=ta.user_id, grade=8))
    db.commit()
    _login(client, "ann@example.com")
    page = client.get(f"/proposals/{p.proposal_id}").text
    assert "has been graded and can no longer be changed" in page and "edit-proposal" not in page


def test_view_dropdown_defaults_to_available_and_has_my_proposals(client, make_user):
    ha = _as(client, make_user, "ann@example.com")
    taken = created_id(client.post("/proposals", data={"title": "Taken idea", "description": "d"}, headers=ha))
    client.post("/proposals", data={"title": "Free idea", "description": "d"}, headers=ha)
    client.post(f"/proposals/{taken}/term-paper", data={"title": "TP", "github_repo_url": "https://github.com/x/y"}, headers=ha)
    page = client.get("/proposals").text
    table = page.split('id="proposals-table"')[1]
    assert "Free idea" in table and "Taken idea" not in table  # available first by default
    assert 'value="available" selected' in page and "My proposals" in page and 'name="mine"' not in page
    for view, shown in (("all", {"Free idea", "Taken idea"}), ("taken", {"Taken idea"}), ("mine", {"Free idea", "Taken idea"}), ("bogus", {"Free idea"})):
        table = client.get("/proposals", params={"view": view}).text.split('id="proposals-table"')[1]
        assert {t for t in ("Free idea", "Taken idea") if t in table} == shown, view


def test_proposal_can_link_papers_from_the_app(client, make_user, db):
    from app.services import modules, papers

    ta = make_user("ta@example.com", role="TA")
    module = modules.create_module(db, ta, "Basics", None)
    paper = papers.add_paper(db, ta, module.module_id, "Paxos Made Simple", "https://e.org/p")
    db.commit()
    client.cookies.clear()
    h = _as(client, make_user, "ann@example.com")
    assert "Paxos Made Simple" in client.get("/proposals/new").text
    r = client.post("/proposals", data={"title": "T", "description": "d", "paper_ids": [paper.paper_id], "reference_links": "https://e.org/x"}, headers=h)
    pid = created_id(r)
    page = client.get(f"/proposals/{pid}").text
    assert f'href="/papers/{paper.paper_id}">Paxos Made Simple</a>' in page and 'href="https://e.org/x"' in page
    assert f'value="{paper.paper_id}" id="pp-edit-{paper.paper_id}" checked' in page  # the edit form pre-checks it
    r = client.post(f"/proposals/{pid}", data={"title": "T", "description": "d"}, headers=h)  # unchecked and no links: all removed
    assert f'href="/papers/{paper.paper_id}"' not in r.text and "checked" not in r.text
    assert client.post("/proposals", data={"title": "T", "description": "d", "paper_ids": [999999]}, headers=h).status_code == 422
    papers.delete_paper(db, ta, paper.paper_id)
    db.commit()
    r = client.post(f"/proposals/{pid}", data={"title": "T", "description": "d", "paper_ids": [paper.paper_id]}, headers=h)
    assert r.status_code == 422


def test_removed_paper_link_is_shown_as_removed(client, make_user, db):
    from app.models import Proposal

    st = make_user("ann@example.com")
    p = Proposal(title="T", description="d", created_by_user_id=st.user_id, reference_links="/papers/987654")
    db.add(p)
    db.commit()
    _login(client, "ann@example.com")
    assert "Removed paper" in client.get(f"/proposals/{p.proposal_id}").text


def test_toast_survives_a_redirect_once(client, make_user):
    h = _as(client, make_user, "ann@example.com")
    r = client.post("/proposals", data={"title": "T", "description": "d"}, headers=h)
    page = client.get(r.headers["HX-Redirect"]).text
    assert "Proposal created." in page
    assert "Proposal created." not in client.get("/proposals").text


def test_reference_links_must_be_one_per_line(client, make_user):
    h = _as(client, make_user, "ann@example.com")
    for bad in ("https://a.org https://b.org", "https://a.org, https://b.org", "https://a.org see this"):
        r = client.post("/proposals", data={"title": "T", "description": "d", "reference_links": bad}, headers=h)
        assert r.status_code == 422 and "one https link on each line" in r.text, bad
    r = client.post("/proposals", data={"title": "T", "description": "d", "reference_links": "https://a.org\nhttps://b.org"}, headers=h)
    assert r.status_code == 200


def test_search_is_an_icon_inside_the_search_box(client, make_user):
    _as(client, make_user, "ann@example.com")
    page = client.get("/proposals").text
    assert 'class="input-group"' in page and 'aria-label="Search"' in page and "bi-search" in page and "col-md-9" in page and "col-md-3" in page
