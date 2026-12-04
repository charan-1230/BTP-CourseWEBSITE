from datetime import datetime, timedelta, timezone

import pytest

from app.core.exceptions import Forbidden, NotFound, RuleViolation, ValidationFailed
from app.models import CourseModule, ResearchPaper, SubmissionReview
from app.services import modules, papers
from app.services import submissions as subs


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


def test_only_students_submit(db, make_user, ta, ann, paper):  # B2
    prof = make_user("prof@example.com", role="professor")
    for who in (ta, prof):
        with pytest.raises(Forbidden):
            subs.save_submission(db, who, paper.paper_id, "text")
    assert subs.save_submission(db, ann, paper.paper_id, " text ").content == "text"


def test_create_then_edit_keeps_one_row(db, ta, ann, paper):
    first = subs.save_submission(db, ann, paper.paper_id, "v1")
    assert first.updated_at is None
    second = subs.save_submission(db, ann, paper.paper_id, "v2")
    assert second.submission_id == first.submission_id and second.content == "v2" and second.updated_at is not None
    assert len(subs.list_for_paper(db, ta, paper.paper_id)[1]) == 1


def test_validation(db, ann, paper):  # B26
    for content in (" ", "x" * 20_001):
        with pytest.raises(ValidationFailed):
            subs.save_submission(db, ann, paper.paper_id, content)


def test_window_rules(db, ta, ann, paper):  # B13
    subs.set_settings(db, ta, paper.paper_id, False, "")
    with pytest.raises(RuleViolation, match="disabled"):
        subs.save_submission(db, ann, paper.paper_id, "x")
    subs.set_settings(db, ta, paper.paper_id, True, "2000-01-01T10:00")
    with pytest.raises(RuleViolation, match="deadline"):
        subs.save_submission(db, ann, paper.paper_id, "x")
    future = (datetime.now() + timedelta(days=3)).strftime("%Y-%m-%dT%H:%M")
    subs.set_settings(db, ta, paper.paper_id, True, future)
    s = subs.save_submission(db, ann, paper.paper_id, "ok")
    subs.set_settings(db, ta, paper.paper_id, True, "")  # no deadline
    assert paper.submission_deadline is None
    subs.set_settings(db, ta, paper.paper_id, False, "")
    with pytest.raises(RuleViolation, match="disabled"):  # editing is closed too
        subs.save_submission(db, ann, paper.paper_id, "edit")
    assert s.content == "ok"


def test_graded_submission_cannot_be_edited(db, ta, ann, paper):  # B13 / B20
    s = subs.save_submission(db, ann, paper.paper_id, "v1")
    db.add(SubmissionReview(submission_id=s.submission_id, reviewer_user_id=ta.user_id, grade=None))
    db.flush()
    subs.save_submission(db, ann, paper.paper_id, "still ungraded, editable")
    db.query(SubmissionReview).update({"grade": 8})
    db.commit()
    with pytest.raises(RuleViolation, match="graded"):
        subs.save_submission(db, ann, paper.paper_id, "too late")
    assert subs.get_panel(db, ann, paper.paper_id).closed_reason.startswith("This summary has been graded")


def test_settings_staff_only_and_deadline_is_stored_in_utc(db, ann, ta, paper):
    with pytest.raises(Forbidden):
        subs.set_settings(db, ann, paper.paper_id, True, "")
    subs.set_settings(db, ta, paper.paper_id, True, "2030-06-01T12:00")  # Asia/Kolkata = UTC+5:30
    assert paper.submission_deadline == datetime(2030, 6, 1, 6, 30, tzinfo=timezone.utc)
    with pytest.raises(ValidationFailed):
        subs.set_settings(db, ta, paper.paper_id, True, "next friday")


def test_visibility_and_list(db, make_user, ta, ann, paper):
    bob = make_user("bob@example.com")
    s = subs.save_submission(db, ann, paper.paper_id, "mine")
    subs.save_submission(db, bob, paper.paper_id, "his")
    assert subs.get_submission(db, ann, s.submission_id)[0] is s
    assert subs.get_submission(db, ta, s.submission_id)[1] == "Test User"
    with pytest.raises(Forbidden):
        subs.get_submission(db, bob, s.submission_id)
    with pytest.raises(Forbidden):
        subs.list_for_paper(db, ann, paper.paper_id)
    _, rows, names = subs.list_for_paper(db, ta, paper.paper_id)
    assert len(rows) == 2 and set(names) == {ann.user_id, bob.user_id}


def test_semester_isolation(db, make_user, ann):
    other = make_user("o@example.com", role="TA", semester="Old2020")
    m = CourseModule(module_name="Old", module_order=1, created_by_user_id=other.user_id)
    db.add(m)
    db.flush()
    p = ResearchPaper(title="Old", paper_url="https://e.org", module_id=m.module_id, position=1,
                      added_by_user_id=other.user_id, placed_by_user_id=other.user_id)
    db.add(p)
    db.flush()
    with pytest.raises(NotFound):
        subs.save_submission(db, ann, p.paper_id, "x")
    from app.models import PaperSubmission
    old = PaperSubmission(paper_id=p.paper_id, student_user_id=other.user_id, content="c")
    db.add(old)
    db.flush()
    with pytest.raises(NotFound):
        subs.get_submission(db, other, old.submission_id)
