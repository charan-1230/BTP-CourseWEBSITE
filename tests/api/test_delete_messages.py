"""Every refused delete answers 409 with a plain sentence and never leaks database text (R7, B26)."""
import pytest

from app.models import PaperSubmission, SubmissionReview, TermPaperReview
from app.services import discussions, modules, papers, proposals, term_papers
from tests.helpers import login

URL = "https://example.org/x"
LEAKS = ("violates", "constraint", "psycopg", "sqlalchemy", "traceback", "select ", "foreign key")


@pytest.fixture()
def scene(db, make_user):
    ta, ann, bob = make_user("ta@example.com", role="TA"), make_user("ann@example.com"), make_user("bob@example.com")
    m1 = modules.create_module(db, ta, "Open", None)
    p1 = papers.add_paper(db, ta, m1.module_id, "Graded paper", URL)
    sub = PaperSubmission(paper_id=p1.paper_id, student_user_id=bob.user_id, content="c")
    db.add(sub)
    db.flush()
    db.add(SubmissionReview(submission_id=sub.submission_id, reviewer_user_id=ta.user_id, grade=9))
    m2 = modules.create_module(db, ta, "Locked", None)
    p2 = papers.add_paper(db, ta, m2.module_id, "Frozen paper", URL)
    modules.update_module(db, ta, m2.module_id, "Locked", None, True)
    prop = proposals.create_proposal(db, ann, "Idea", "d")
    tp = term_papers.create_term_paper(db, bob, prop.proposal_id, "TP", None, URL)
    db.add(TermPaperReview(term_paper_id=tp.term_paper_id, reviewer_user_id=ta.user_id, grade=8))
    disc = discussions.create_discussion(db, ann, p1.paper_id, "Q", "b")
    top = discussions.add_comment(db, ann, disc.discussion_id, "mine")
    discussions.add_comment(db, bob, disc.discussion_id, "reply", top.comment_id)
    db.commit()
    return {"m1": m1.module_id, "m2": m2.module_id, "p1": p1.paper_id, "p2": p2.paper_id, "prop": prop.proposal_id,
            "tp": tp.term_paper_id, "disc": disc.discussion_id, "top": top.comment_id}


CASES = [  # (actor, path, words that must appear)
    ("ta", "/modules/{m1}", "paper(s)"),
    ("ta", "/modules/{m2}", "locked"),
    ("ta", "/papers/{p2}", "locked"),
    ("ta", "/papers/{p1}", "graded"),
    ("ann", "/proposals/{prop}", "term paper"),
    ("bob", "/term-papers/{tp}", "graded"),
    ("ann", "/discussions/{disc}", "commented"),
    ("ann", "/comments/{top}", "replies"),
]


@pytest.mark.parametrize("actor,path,words", CASES)
def test_refused_deletes_are_friendly(client, scene, actor, path, words):
    h = login(client, f"{actor}@example.com")
    r = client.delete(path.format(**scene), headers=h)
    assert r.status_code == 409 and words in r.text
    assert not any(leak in r.text.lower() for leak in LEAKS)
