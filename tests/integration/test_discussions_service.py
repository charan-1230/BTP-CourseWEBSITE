import pytest

from app.core.exceptions import Forbidden, NotFound, RuleViolation, ValidationFailed
from app.models import CourseModule, ResearchPaper
from app.services import discussions as d
from app.services import modules, papers


@pytest.fixture()
def ta(make_user):
    return make_user("ta@example.com", role="TA")


@pytest.fixture()
def paper(db, ta):
    m = modules.create_module(db, ta, "M", None)
    return papers.add_paper(db, ta, m.module_id, "P", "https://e.org/p")


@pytest.fixture()
def ann(make_user):
    return make_user("ann@example.com")


@pytest.fixture()
def bob(make_user):
    return make_user("bob@example.com")


def test_every_role_can_post_and_reply(db, ta, ann, paper):
    disc = d.create_discussion(db, ann, paper.paper_id, " Q ", "body")
    assert disc.title == "Q"
    top = d.add_comment(db, ta, disc.discussion_id, "answer")
    reply = d.add_comment(db, ann, disc.discussion_id, "thanks", top.comment_id)
    thread = d.get_thread(db, disc.discussion_id)
    assert thread.children[None] == [top] and thread.children[top.comment_id] == [reply]
    assert thread.replies == {top.comment_id: 1, reply.comment_id: 0}
    row = d.list_for_paper(db, paper.paper_id)[0]
    assert (row.comments, row.author.full_name) == (2, "Test User")


def test_validation(db, ann, paper):  # B26
    for title, body in (("", "b"), ("x" * 201, "b"), ("t", " "), ("t", "x" * 10_001)):
        with pytest.raises(ValidationFailed):
            d.create_discussion(db, ann, paper.paper_id, title, body)
    disc = d.create_discussion(db, ann, paper.paper_id, "t", "b")
    for body in ("", "x" * 5_001):
        with pytest.raises(ValidationFailed):
            d.add_comment(db, ann, disc.discussion_id, body)


def test_reply_must_be_in_same_discussion_and_edit_keeps_parent(db, ann, paper):  # B11
    d1 = d.create_discussion(db, ann, paper.paper_id, "one", "b")
    d2 = d.create_discussion(db, ann, paper.paper_id, "two", "b")
    c1 = d.add_comment(db, ann, d1.discussion_id, "c1")
    with pytest.raises(ValidationFailed):
        d.add_comment(db, ann, d2.discussion_id, "x", c1.comment_id)
    with pytest.raises(ValidationFailed):
        d.add_comment(db, ann, d1.discussion_id, "x", 999999)
    child = d.add_comment(db, ann, d1.discussion_id, "child", c1.comment_id)
    d.update_comment(db, ann, child.comment_id, "edited")
    assert child.parent_comment_id == c1.comment_id and child.updated_at is not None


def test_only_author_edits(db, ta, ann, bob, paper):
    disc = d.create_discussion(db, ann, paper.paper_id, "t", "b")
    c = d.add_comment(db, ann, disc.discussion_id, "c")
    for who in (bob, ta):
        with pytest.raises(Forbidden):
            d.update_discussion(db, who, disc.discussion_id, "x", "y")
        with pytest.raises(Forbidden):
            d.update_comment(db, who, c.comment_id, "x")
    assert d.update_discussion(db, ann, disc.discussion_id, "t2", "b2").updated_at is not None


def test_author_delete_discussion_only_if_nobody_else_commented(db, ann, bob, paper):  # B12
    disc = d.create_discussion(db, ann, paper.paper_id, "t", "b")
    d.add_comment(db, ann, disc.discussion_id, "mine")
    d.add_comment(db, bob, disc.discussion_id, "theirs")
    with pytest.raises(RuleViolation):
        d.delete_discussion(db, ann, disc.discussion_id)
    with pytest.raises(Forbidden):
        d.delete_discussion(db, bob, disc.discussion_id)
    solo = d.create_discussion(db, ann, paper.paper_id, "t", "b")
    d.add_comment(db, ann, solo.discussion_id, "own comment")
    assert d.delete_discussion(db, ann, solo.discussion_id) == paper.paper_id
    with pytest.raises(NotFound):
        d.get_thread(db, solo.discussion_id)


def test_author_delete_comment_only_without_replies(db, ann, bob, paper):  # B12
    disc = d.create_discussion(db, ann, paper.paper_id, "t", "b")
    top = d.add_comment(db, ann, disc.discussion_id, "top")
    d.add_comment(db, bob, disc.discussion_id, "reply", top.comment_id)
    with pytest.raises(RuleViolation):
        d.delete_comment(db, ann, top.comment_id)
    with pytest.raises(Forbidden):
        d.delete_comment(db, bob, top.comment_id)


def test_leaf_delete_and_staff_moderation_cascades(db, ta, ann, bob, paper):  # B12
    disc = d.create_discussion(db, ann, paper.paper_id, "t", "b")
    top = d.add_comment(db, ann, disc.discussion_id, "top")
    leaf = d.add_comment(db, bob, disc.discussion_id, "leaf", top.comment_id)
    assert d.delete_comment(db, bob, leaf.comment_id) == disc.discussion_id
    leaf2 = d.add_comment(db, bob, disc.discussion_id, "leaf2", top.comment_id)
    d.delete_comment(db, ta, top.comment_id)  # staff: subtree goes
    thread = d.get_thread(db, disc.discussion_id)
    assert thread.children == {}
    d.add_comment(db, bob, disc.discussion_id, "again")
    d.delete_discussion(db, ta, disc.discussion_id)
    with pytest.raises(NotFound):
        d.get_thread(db, disc.discussion_id)


def test_semester_isolation(db, make_user, ann, paper):
    other = make_user("o@example.com", role="TA", semester="Old2020")
    m = CourseModule(module_name="Old", module_order=1, created_by_user_id=other.user_id)
    db.add(m)
    db.flush()
    p = ResearchPaper(title="Old", paper_url="https://e.org", module_id=m.module_id, position=1,
                      added_by_user_id=other.user_id, placed_by_user_id=other.user_id)
    db.add(p)
    db.flush()
    with pytest.raises(NotFound):
        d.create_discussion(db, ann, p.paper_id, "t", "b")
    from app.models import Discussion, DiscussionComment
    old = Discussion(paper_id=p.paper_id, author_user_id=other.user_id, title="t", body="b")
    db.add(old)
    db.flush()
    c = DiscussionComment(discussion_id=old.discussion_id, author_user_id=other.user_id, body="c")
    db.add(c)
    db.flush()
    with pytest.raises(NotFound):
        d.get_thread(db, old.discussion_id)
    with pytest.raises(NotFound):
        d.update_comment(db, other, c.comment_id, "x")
