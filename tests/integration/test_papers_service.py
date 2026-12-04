import pytest

from app.core.exceptions import Conflict, Forbidden, NotFound, RuleViolation, ValidationFailed
from app.models import Discussion, PaperSubmission, SubmissionReview
from app.services import modules, papers

URL = "https://example.org/p"


@pytest.fixture()
def ta(make_user):
    return make_user("ta@example.com", role="TA")


@pytest.fixture()
def mod(db, ta):
    return modules.create_module(db, ta, "M1", None)


def _add(db, ta, mod, title="P", **kw):
    return papers.add_paper(db, ta, mod.module_id, title, URL, **kw)


def _titles(db, mod):
    return [(p.position, p.title) for p in papers.list_by_module(db)[mod.module_id]]


def test_only_staff_can_write_but_anyone_can_view(db, make_user, ta, mod):  # B6
    p = _add(db, ta, mod)
    st = make_user("st@example.com")
    for call in (
        lambda: papers.add_paper(db, st, mod.module_id, "X", URL),
        lambda: papers.update_paper(db, st, p.paper_id, "X", URL),
        lambda: papers.reorder_paper(db, st, p.paper_id, "down"),
        lambda: papers.move_paper(db, st, p.paper_id, mod.module_id),
        lambda: papers.delete_paper(db, st, p.paper_id),
    ):
        with pytest.raises(Forbidden):
            call()
    assert papers.get_paper(db, p.paper_id).title == "P"


def test_add_appends_and_validates(db, ta, mod):
    for t in "ABC":
        _add(db, ta, mod, t)
    assert _titles(db, mod) == [(1, "A"), (2, "B"), (3, "C")]
    bad = [dict(title=" "), dict(title="x" * 501), dict(paper_url="ftp://x"), dict(pdf_url="nope"),
           dict(publication_year="1800"), dict(publication_year="abc"), dict(doi="not-a-doi"), dict(abstract="x" * 5001)]
    for kw in bad:
        args = {"title": "T", "paper_url": URL, **kw}
        with pytest.raises(ValidationFailed):
            papers.add_paper(db, ta, mod.module_id, **args)


def test_doi_is_bare_lowercase_and_unique_in_semester(db, make_user, ta, mod):  # B9
    p = _add(db, ta, mod, "A", doi="https://doi.org/10.1234/ABC")
    assert p.doi == "10.1234/abc"
    with pytest.raises(Conflict):
        _add(db, ta, mod, "B", doi="10.1234/Abc")
    other = _add(db, ta, mod, "C", doi="10.1234/other")
    with pytest.raises(Conflict):
        papers.update_paper(db, ta, other.paper_id, "C", URL, doi="10.1234/abc")
    papers.update_paper(db, ta, p.paper_id, "A2", URL, doi="10.1234/abc")  # keeping its own DOI is fine
    assert papers.get_paper(db, p.paper_id).title == "A2"


def test_doi_in_other_semester_is_not_a_duplicate(db, make_user, ta, mod):
    other_ta = make_user("o@example.com", role="TA", semester="Old2020")
    from app.models import CourseModule, ResearchPaper
    m = CourseModule(module_name="Old", module_order=1, created_by_user_id=other_ta.user_id)
    db.add(m)
    db.flush()
    db.add(ResearchPaper(title="Old", paper_url=URL, doi="10.1234/abc", module_id=m.module_id, position=1,
                         added_by_user_id=other_ta.user_id, placed_by_user_id=other_ta.user_id))
    db.flush()
    assert _add(db, ta, mod, "New", doi="10.1234/abc").doi == "10.1234/abc"
    with pytest.raises(NotFound):
        papers.get_paper(db, db.query(ResearchPaper).filter_by(title="Old").one().paper_id)


def test_reorder_swaps_and_ends_are_noops(db, make_user, ta, mod):  # B8
    a, b, c = (_add(db, ta, mod, t) for t in "ABC")
    other = make_user("ta2@example.com", role="TA")
    papers.reorder_paper(db, other, b.paper_id, "up")
    assert (a.placed_by_user_id, b.placed_by_user_id, c.placed_by_user_id) == (other.user_id, other.user_id, ta.user_id)
    assert _titles(db, mod) == [(1, "B"), (2, "A"), (3, "C")]
    papers.reorder_paper(db, ta, b.paper_id, "up")
    papers.reorder_paper(db, ta, c.paper_id, "down")
    assert _titles(db, mod) == [(1, "B"), (2, "A"), (3, "C")]
    with pytest.raises(ValidationFailed):
        papers.reorder_paper(db, ta, a.paper_id, "sideways")


def test_delete_renumbers(db, ta, mod):  # B8
    a, b, c = (_add(db, ta, mod, t) for t in "ABC")
    papers.delete_paper(db, ta, a.paper_id)
    assert _titles(db, mod) == [(1, "B"), (2, "C")]


def test_move_between_modules(db, ta, mod):  # B8
    m2 = modules.create_module(db, ta, "M2", None)
    a, b = _add(db, ta, mod, "A"), _add(db, ta, mod, "B")
    x = _add(db, ta, m2, "X")
    papers.move_paper(db, ta, a.paper_id, m2.module_id)
    assert _titles(db, mod) == [(1, "B")]
    assert _titles(db, m2) == [(1, "X"), (2, "A")]
    assert papers.get_paper(db, a.paper_id).placed_by_user_id == ta.user_id
    with pytest.raises(ValidationFailed):
        papers.move_paper(db, ta, a.paper_id, m2.module_id)
    with pytest.raises(NotFound):
        papers.move_paper(db, ta, a.paper_id, 999999)


def test_locked_module_freezes_papers_but_not_metadata(db, ta, mod):  # B7
    m2 = modules.create_module(db, ta, "M2", None)
    a, b = _add(db, ta, mod, "A"), _add(db, ta, mod, "B")
    y = _add(db, ta, m2, "Y")
    modules.update_module(db, ta, mod.module_id, "M1", None, True)
    for call in (
        lambda: _add(db, ta, mod, "N"),
        lambda: papers.reorder_paper(db, ta, a.paper_id, "down"),
        lambda: papers.delete_paper(db, ta, a.paper_id),
        lambda: papers.move_paper(db, ta, a.paper_id, m2.module_id),  # source locked
        lambda: papers.move_paper(db, ta, y.paper_id, mod.module_id),  # destination locked
    ):
        with pytest.raises(RuleViolation, match="locked"):
            call()
    assert papers.update_paper(db, ta, a.paper_id, "A2", URL).title == "A2"
    assert _titles(db, mod) == [(1, "A2"), (2, "B")]


def _submission(db, paper, student, grade):
    s = PaperSubmission(paper_id=paper.paper_id, student_user_id=student.user_id, content="c")
    db.add(s)
    db.flush()
    db.add(SubmissionReview(submission_id=s.submission_id, reviewer_user_id=student.user_id, grade=grade))
    db.flush()


def test_delete_blocked_by_graded_submission_but_ungraded_cascades(db, make_user, ta, mod):  # B10
    st1, st2 = make_user("s1@example.com"), make_user("s2@example.com")
    p = _add(db, ta, mod, "A")
    db.add(Discussion(paper_id=p.paper_id, author_user_id=st1.user_id, title="d", body="b"))
    _submission(db, p, st1, None)
    assert papers.delete_impact(db, p.paper_id) == {"discussions": 1, "comments": 0, "submissions": 1}
    _submission(db, p, st2, 7)
    with pytest.raises(RuleViolation, match="graded"):
        papers.delete_paper(db, ta, p.paper_id)
    db.query(SubmissionReview).filter(SubmissionReview.grade.is_not(None)).delete()
    db.query(PaperSubmission).filter_by(student_user_id=st2.user_id).delete()
    papers.delete_paper(db, ta, p.paper_id)
    with pytest.raises(NotFound):
        papers.get_paper(db, p.paper_id)
