"""Real races: each thread has its own committed session and they all start together.

The normal tests run in one rolled-back session, so the locks that guard order numbers, DOIs, status flips and
check-then-delete rules are never contested there. These tests contest them.
"""
import threading

import pytest
from sqlalchemy.orm import Session

from app.core.exceptions import AppError, Conflict, NotFound, RuleViolation
from app.core.security import hash_password
from app.models import (CollaborationRequest, CourseModule, Discussion, DiscussionComment, PaperSubmission, Proposal,
                        ResearchPaper, TermPaper, TermPaperCollaborator, User)
from app.core.config import get_settings
from app.services import collaboration, discussions, modules, papers, proposals, submissions, term_papers

URL = "https://example.org/x"


def _user(engine, email, role="student"):
    with Session(engine) as s:
        u = User(full_name="U", email=email, role=role, semester=get_settings().current_semester, password_hash=hash_password("pw"))
        s.add(u)
        s.commit()
        return u.user_id


def _race(engine, *jobs):
    """Run each job(session) in its own thread, released together. Returns [(True, result) | (False, exception)]."""
    barrier = threading.Barrier(len(jobs))
    out = [None] * len(jobs)

    def run(i, job):
        with Session(engine) as s:
            barrier.wait()
            try:
                out[i] = (True, job(s))
            except Exception as exc:  # noqa: BLE001 - the test inspects every kind of failure
                out[i] = (False, exc)

    threads = [threading.Thread(target=run, args=(i, j)) for i, j in enumerate(jobs)]
    [t.start() for t in threads]
    [t.join(timeout=30) for t in threads]
    assert all(o is not None for o in out), "a thread did not finish (deadlock?)"
    return out


def _as(s, user_id):
    return s.get(User, user_id)


def _failures(results):
    return [r[1] for r in results if not r[0]]


def test_concurrent_module_creation_keeps_order_gap_free(committed):  # B8
    ta = _user(committed, "ta@example.com", "TA")
    results = _race(committed, *[lambda s, i=i: modules.create_module(s, _as(s, ta), f"M{i}", None) for i in range(6)])
    assert not _failures(results)
    with Session(committed) as s:
        assert sorted(m.module_order for m in s.query(CourseModule)) == [1, 2, 3, 4, 5, 6]


def test_concurrent_paper_adds_keep_positions_and_dois_unique(committed):  # B8, B9
    ta = _user(committed, "ta@example.com", "TA")
    with Session(committed) as s:
        module = modules.create_module(s, _as(s, ta), "M", None).module_id
    adds = [lambda s, i=i: papers.add_paper(s, _as(s, ta), module, f"P{i}", URL) for i in range(4)]
    dupes = [lambda s, i=i: papers.add_paper(s, _as(s, ta), module, f"D{i}", URL, doi="10.1000/same") for i in range(3)]
    results = _race(committed, *adds, *dupes)
    assert len(_failures(results)) == 2 and all(isinstance(e, Conflict) for e in _failures(results))  # one DOI wins
    with Session(committed) as s:
        assert sorted(p.position for p in s.query(ResearchPaper)) == [1, 2, 3, 4, 5]


def test_only_one_term_paper_can_take_a_proposal(committed):  # B19
    author = _user(committed, "author@example.com")
    rivals = [_user(committed, f"r{i}@example.com") for i in range(3)]
    with Session(committed) as s:
        pid = proposals.create_proposal(s, _as(s, author), "Idea", "d").proposal_id
    results = _race(committed, *[lambda s, u=u: term_papers.create_term_paper(s, _as(s, u), pid, "TP", None, URL) for u in rivals])
    assert sum(ok for ok, _ in results) == 1
    assert all(isinstance(e, RuleViolation) for e in _failures(results))
    with Session(committed) as s:
        assert s.query(TermPaper).count() == 1 and s.get(Proposal, pid).proposal_status == "taken"


def test_double_submit_of_a_first_summary_is_one_row(committed):  # B13 + unique
    ta = _user(committed, "ta@example.com", "TA")
    student = _user(committed, "s@example.com")
    with Session(committed) as s:
        module = modules.create_module(s, _as(s, ta), "M", None).module_id
        paper = papers.add_paper(s, _as(s, ta), module, "P", URL).paper_id
    results = _race(committed, *[lambda s, i=i: submissions.save_submission(s, _as(s, student), paper, f"text {i}") for i in range(2)])
    assert not _failures(results), _failures(results)
    with Session(committed) as s:
        assert s.query(PaperSubmission).count() == 1


def test_accept_versus_cancel_ends_consistent(committed):  # B22 / B23
    owner, asker = _user(committed, "o@example.com"), _user(committed, "a@example.com")
    with Session(committed) as s:
        pid = proposals.create_proposal(s, _as(s, owner), "Idea", "d").proposal_id
        tid = term_papers.create_term_paper(s, _as(s, owner), pid, "TP", None, URL).term_paper_id
        rid = collaboration.request_collaboration(s, _as(s, asker), tid, None).collaboration_request_id
    results = _race(
        committed,
        lambda s: collaboration.resolve_request(s, _as(s, owner), rid, "accept"),
        lambda s: collaboration.cancel_request(s, _as(s, asker), rid),
    )
    assert sum(ok for ok, _ in results) == 1 and all(isinstance(e, AppError) for e in _failures(results))
    with Session(committed) as s:
        member = s.query(TermPaperCollaborator).count()
        request = s.query(CollaborationRequest).one_or_none()
        assert (request is not None and request.request_status == "accepted" and member == 1) or (request is None and member == 0)


def test_author_delete_versus_comment_never_leaves_a_deleted_thread_with_comments(committed):  # B12
    ta = _user(committed, "ta@example.com", "TA")
    author, other = _user(committed, "a@example.com"), _user(committed, "b@example.com")
    with Session(committed) as s:
        module = modules.create_module(s, _as(s, ta), "M", None).module_id
        paper = papers.add_paper(s, _as(s, ta), module, "P", URL).paper_id
        did = discussions.create_discussion(s, _as(s, author), paper, "Q", "b").discussion_id
    results = _race(
        committed,
        lambda s: discussions.delete_discussion(s, _as(s, author), did),
        lambda s: discussions.add_comment(s, _as(s, other), did, "hello"),
    )
    assert all(isinstance(e, (RuleViolation, NotFound)) for e in _failures(results))
    with Session(committed) as s:
        deleted_ok = results[0][0]
        if deleted_ok:  # the delete won: nothing of the thread may remain
            assert s.query(Discussion).count() == 0 and s.query(DiscussionComment).count() == 0
        else:  # the comment won: the author was refused and the thread is intact
            assert s.query(Discussion).count() == 1 and s.query(DiscussionComment).count() == 1
