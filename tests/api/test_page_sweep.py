"""Every page, every role: it renders, its links resolve and its markup is sound.

A new GET route that is not listed in PAGES fails `test_every_get_route_is_in_the_sweep`, so a future phase cannot skip it.
"""
import re
from html.parser import HTMLParser

import pytest

from app.main import app
from app.models import PaperSubmission
from app.services import collaboration, discussions, modules, papers, proposals, submissions, term_papers
from tests.helpers import login

URL = "https://example.org/x"
PAGES = {"/", "/login", "/profile", "/users", "/modules", "/proposals", "/proposals/new", "/term-papers",
         "/papers/{paper_id}", "/papers/{paper_id}/submission", "/papers/{paper_id}/submissions",
         "/submissions/{submission_id}", "/discussions/{discussion_id}", "/proposals/{proposal_id}",
         "/term-papers/{term_paper_id}"}
NOT_PAGES = {"/health", "/docs", "/redoc", "/openapi.json", "/docs/oauth2-redirect"}


@pytest.fixture()
def scene(db, make_user):
    """One of everything: two modules, a thread with nested replies, a summary, both proposal states, a term paper
    with a member and an open request."""
    prof, ta = make_user("prof@example.com", role="professor"), make_user("ta@example.com", role="TA")
    ann, bob, cat = (make_user(f"{n}@example.com") for n in ("ann", "bob", "cat"))
    open_module = modules.create_module(db, ta, "Basics", "intro **text**")
    second = modules.create_module(db, ta, "Second", None)
    paper = papers.add_paper(db, ta, open_module.module_id, "Paxos", URL, abstract="abstract", publication_year="2001", doi="10.1000/xyz")
    papers.add_paper(db, ta, second.module_id, "Raft", URL)
    submissions.set_settings(db, ta, paper.paper_id, True, "2099-01-01T10:00")
    sub = PaperSubmission(paper_id=paper.paper_id, student_user_id=ann.user_id, content="my summary")
    db.add(sub)
    thread = discussions.create_discussion(db, ann, paper.paper_id, "Why?", "body")
    top = discussions.add_comment(db, bob, thread.discussion_id, "first")
    discussions.add_comment(db, ann, thread.discussion_id, "reply", top.comment_id)
    idea = proposals.create_proposal(db, ann, "Idea", "d", URL)
    proposals.create_proposal(db, bob, "Open idea", "d")
    tp = term_papers.create_term_paper(db, ann, idea.proposal_id, "TP", "desc", URL)
    collaboration.resolve_request(db, ann, collaboration.request_collaboration(db, bob, tp.term_paper_id, "hi").collaboration_request_id, "accept")
    collaboration.request_collaboration(db, cat, tp.term_paper_id, "me too")
    db.commit()
    return {"paper_id": paper.paper_id, "submission_id": sub.submission_id, "discussion_id": thread.discussion_id,
            "proposal_id": idea.proposal_id, "term_paper_id": tp.term_paper_id}


def _fill(path: str, ids: dict) -> str:
    return re.sub(r"\{(\w+)\}", lambda m: str(ids[m.group(1)]), path)


def _expected(role: str, path: str) -> int:
    staff = role in ("ta", "professor")
    if path == "/users":
        return 200 if role == "professor" else 403
    if path.endswith("/submissions"):
        return 200 if staff else 403
    if path.endswith("/submission"):
        return 403 if staff else 200
    if path.startswith("/submissions/"):
        return 403 if role == "cat" else 200
    return 200


class _Page(HTMLParser):
    """Collects what the checks need: headings, ids, form controls, labels and links."""

    def __init__(self):
        super().__init__()
        self.h1 = 0
        self.ids, self.labels, self.controls, self.links, self.external = [], set(), [], [], []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "h1":
            self.h1 += 1
        if a.get("id"):
            self.ids.append(a["id"])
        if tag == "label" and a.get("for"):
            self.labels.add(a["for"])
        if tag in ("input", "textarea", "select") and a.get("type") not in ("hidden", "submit", "button"):
            self.controls.append(a)
        if tag == "a" and a.get("href"):
            href = a["href"]
            if href.startswith("/") and not href.startswith("//"):
                self.links.append(href.split("#")[0].split("?")[0])
            elif href.startswith("http"):
                self.external.append(a)


def _check_markup(path: str, html: str) -> list[str]:
    page = _Page()
    page.feed(html)
    problems = []
    if page.h1 != 1:
        problems.append(f"{path}: {page.h1} <h1> elements")
    problems += [f"{path}: duplicate id {i!r}" for i in {i for i in page.ids if page.ids.count(i) > 1}]
    problems += [f"{path}: control {c.get('name')!r} has no label" for c in page.controls
                 if c.get("id") not in page.labels and not c.get("aria-label")]
    problems += [f"{path}: external link {a['href']} lacks rel=noopener" for a in page.external if "noopener" not in a.get("rel", "")]
    return problems


def test_every_get_route_is_in_the_sweep():
    found = {p for p, methods in app.openapi()["paths"].items() if "get" in methods and not p.startswith("/_")} - NOT_PAGES  # "/_..." = test-only routes
    assert found == PAGES, f"GET routes not covered by the page sweep: {found ^ PAGES}"


@pytest.mark.parametrize("role,email", [("ann", "ann@example.com"), ("cat", "cat@example.com"),
                                        ("ta", "ta@example.com"), ("professor", "prof@example.com")])
def test_every_page_renders_links_resolve_and_markup_is_sound(client, scene, role, email):
    login(client, email)
    problems, links = [], {}
    for path in sorted(PAGES - {"/login"}):  # /login is the anonymous page; covered below
        url = _fill(path, scene)
        r = client.get(url, headers={"accept": "text/html"})
        if r.status_code != _expected(role, path):
            problems.append(f"{url}: {r.status_code}, expected {_expected(role, path)}")
        elif r.status_code == 200:
            problems += _check_markup(path, r.text)
            page = _Page()
            page.feed(r.text)
            links.update({link: url for link in page.links})
    for link, found_on in sorted(links.items()):
        status = client.get(link, headers={"accept": "text/html"}).status_code
        if status != 200:
            problems.append(f"link {link} (on {found_on}) returns {status}")
    assert not problems, "\n".join(problems)


def test_login_page_markup_and_error_pages_keep_the_layout(client):
    html = client.get("/login").text
    assert not _check_markup("/login", html)
    assert 'name="htmx-config"' in html and 'href="#main"' in html and 'id="main"' in html  # error swap + skip link
    assert "Not found" in client.get("/no-such-page", headers={"accept": "text/html"}).text
