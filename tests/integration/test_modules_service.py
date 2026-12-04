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
        lambda: modules.update_module(db, st, m.module_id, "X", None, False),
        lambda: modules.move_module(db, st, m.module_id, "down"),
        lambda: modules.delete_module(db, st, m.module_id),
    ):
        with pytest.raises(Forbidden):
            call()
    assert len(modules.list_modules(db)) == 1


def test_create_appends_and_update(db, ta):
    a, b, _ = _three(db, ta)
    assert _names(db) == [(1, "A"), (2, "B"), (3, "C")]
    modules.update_module(db, ta, b.module_id, " B2 ", " desc ", True)
    assert (b.module_name, b.module_description, b.ordering_locked) == ("B2", "desc", True)
    modules.update_module(db, ta, b.module_id, "B2", "", False)
    assert b.module_description is None


@pytest.mark.parametrize("name,desc", [("", None), ("x" * 201, None), ("ok", "d" * 2001)])
def test_validation(db, ta, name, desc):  # B26
    with pytest.raises(ValidationFailed):
        modules.create_module(db, ta, name, desc)


def test_move_swaps_and_noops_at_ends(db, ta):  # B8
    a, b, c = _three(db, ta)
    modules.move_module(db, ta, c.module_id, "up")
    assert _names(db) == [(1, "A"), (2, "C"), (3, "B")]
    modules.move_module(db, ta, a.module_id, "up")
    modules.move_module(db, ta, b.module_id, "down")
    assert _names(db) == [(1, "A"), (2, "C"), (3, "B")]
    with pytest.raises(ValidationFailed):
        modules.move_module(db, ta, a.module_id, "sideways")
    with pytest.raises(NotFound):
        modules.move_module(db, ta, 999999, "up")


def test_locked_module_cannot_be_moved_or_swapped_past(db, ta):  # B7
    a, b, c = _three(db, ta)
    modules.update_module(db, ta, b.module_id, "B", None, True)
    for mid, d in ((b.module_id, "up"), (b.module_id, "down"), (a.module_id, "down"), (c.module_id, "up")):
        with pytest.raises(RuleViolation, match="locked"):
            modules.move_module(db, ta, mid, d)
    assert _names(db) == [(1, "A"), (2, "B"), (3, "C")]
    modules.move_module(db, ta, c.module_id, "down")  # end of list: still a no-op, not an error


def test_delete_renumbers_without_gaps(db, ta):  # B8
    a, b, c = _three(db, ta)
    modules.delete_module(db, ta, a.module_id)
    assert _names(db) == [(1, "B"), (2, "C")]


def test_delete_refused_when_locked_or_has_papers(db, ta):  # B7, R7
    a, b, _ = _three(db, ta)
    modules.update_module(db, ta, a.module_id, "A", None, True)
    with pytest.raises(RuleViolation, match="locked"):
        modules.delete_module(db, ta, a.module_id)
    db.add(ResearchPaper(title="P", paper_url="https://x.org/p", added_by_user_id=ta.user_id, module_id=b.module_id,
                         position=1, placed_by_user_id=ta.user_id))
    db.flush()
    with pytest.raises(RuleViolation, match="1 paper"):
        modules.delete_module(db, ta, b.module_id)


def test_other_semester_is_isolated(db, make_user, ta):
    old_user = make_user("old@example.com", role="TA", semester="OldSem1999")
    old = modules.create_module(db, old_user, "Old", None)
    first = modules.create_module(db, ta, "Mine", None)
    assert first.module_order == 1 and old.module_order == 1
    assert _names(db) == [(1, "Mine")]
    for call in (lambda: modules.update_module(db, ta, old.module_id, "X", None, False),
                 lambda: modules.delete_module(db, ta, old.module_id)):
        with pytest.raises(NotFound):
            call()
