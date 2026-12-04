import pytest

from app.core.exceptions import Forbidden, NotFound, RuleViolation, ValidationFailed
from app.models import ResearchPaper
from app.services import modules


@pytest.fixture()
def ta(make_user):
    return make_user("ta@example.com", role="TA")


def _names(db):
    return [(m.module_order, m.module_name) for m in modules.list_modules(db)]


def _three(db, ta):
    return [modules.create_module(db, ta, n, None) for n in "ABC"]


def test_only_staff_can_write_but_anyone_can_list(db, make_user, ta):  # B6
    m = modules.create_module(db, ta, "A", None)
    st = make_user("st@example.com")
    for call in (
        lambda: modules.create_module(db, st, "X", None),
        lambda: modules.update_module(db, st, m.module_id, "X", None),
        lambda: modules.save_order(db, st, [m.module_id], {m.module_id: []}),
        lambda: modules.delete_module(db, st, m.module_id),
    ):
        with pytest.raises(Forbidden):
            call()
    assert len(modules.list_modules(db)) == 1


def test_create_appends_and_update(db, ta):
    a, b, _ = _three(db, ta)
    assert _names(db) == [(1, "A"), (2, "B"), (3, "C")]
    modules.update_module(db, ta, b.module_id, " B2 ", " desc ")
    assert (b.module_name, b.module_description) == ("B2", "desc")
    modules.update_module(db, ta, b.module_id, "B2", "")
    assert b.module_description is None


@pytest.mark.parametrize("name,desc", [("", None), ("x" * 201, None), ("ok", "d" * 2001)])
def test_validation(db, ta, name, desc):  # B26
    with pytest.raises(ValidationFailed):
        modules.create_module(db, ta, name, desc)


def _paper(db, ta, module, title, position):
    paper = ResearchPaper(title=title, paper_url="https://x.org/p", added_by_user_id=ta.user_id, module_id=module.module_id,
                          position=position, placed_by_user_id=ta.user_id)
    db.add(paper)
    db.flush()
    return paper


def test_save_order_reorders_modules_and_moves_papers(db, make_user, ta):  # B8
    a, b, c = _three(db, ta)
    other = make_user("ta2@example.com", role="TA")
    p1, p2, p3 = _paper(db, ta, a, "P1", 1), _paper(db, ta, a, "P2", 2), _paper(db, ta, b, "P3", 1)
    modules.save_order(db, other, [c.module_id, a.module_id, b.module_id],
                       {a.module_id: [p2.paper_id], b.module_id: [p3.paper_id, p1.paper_id], c.module_id: []})
    assert _names(db) == [(1, "C"), (2, "A"), (3, "B")]
    assert [(p.module_id, p.position) for p in (p1, p2, p3)] == [(b.module_id, 2), (a.module_id, 1), (b.module_id, 1)]
    assert p1.placed_by_user_id == other.user_id and p3.placed_by_user_id == ta.user_id  # only changed rows are re-stamped


@pytest.mark.parametrize("bad", ["missing module", "duplicate module", "missing paper", "unknown module", "duplicate paper"])
def test_save_order_rejects_a_list_that_does_not_match(db, ta, bad):
    a, b, _ = _three(db, ta)
    p = _paper(db, ta, a, "P", 1)
    ids, by = [a.module_id, b.module_id, _.module_id], {a.module_id: [p.paper_id]}
    if bad == "missing module":
        ids = ids[:2]
    elif bad == "duplicate module":
        ids = [a.module_id, a.module_id, b.module_id]
    elif bad == "missing paper":
        by = {}
    elif bad == "unknown module":
        by = {999999: [p.paper_id]}
    else:
        by = {a.module_id: [p.paper_id, p.paper_id]}
    with pytest.raises(ValidationFailed, match="changed"):
        modules.save_order(db, ta, ids, by)
    assert _names(db) == [(1, "A"), (2, "B"), (3, "C")]


def test_locked_flag_is_ignored(db, ta):  # B7 is superseded: the column stays but nothing reads it
    a, b, c = _three(db, ta)
    b.ordering_locked = True
    modules.save_order(db, ta, [b.module_id, a.module_id, c.module_id], {})
    assert _names(db) == [(1, "B"), (2, "A"), (3, "C")]
    modules.delete_module(db, ta, b.module_id)
    assert _names(db) == [(1, "A"), (2, "C")]


def test_delete_renumbers_without_gaps(db, ta):  # B8
    a, b, c = _three(db, ta)
    modules.delete_module(db, ta, a.module_id)
    assert _names(db) == [(1, "B"), (2, "C")]


def test_delete_refused_when_it_has_papers(db, ta):  # R7
    a, b, _ = _three(db, ta)
    _paper(db, ta, b, "P", 1)
    with pytest.raises(RuleViolation, match="1 paper"):
        modules.delete_module(db, ta, b.module_id)


def test_other_semester_is_isolated(db, make_user, ta):
    old_user = make_user("old@example.com", role="TA", semester="OldSem1999")
    old = modules.create_module(db, old_user, "Old", None)
    first = modules.create_module(db, ta, "Mine", None)
    assert first.module_order == 1 and old.module_order == 1
    assert _names(db) == [(1, "Mine")]
    for call in (lambda: modules.update_module(db, ta, old.module_id, "X", None),
                 lambda: modules.delete_module(db, ta, old.module_id)):
        with pytest.raises(NotFound):
            call()
