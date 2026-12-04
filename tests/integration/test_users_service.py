import pytest

from app.core.exceptions import Conflict, Forbidden, NotAuthenticated, NotFound, RuleViolation, ValidationFailed
from app.services import auth, users


@pytest.fixture()
def prof(make_user):
    return make_user("prof@example.com", role="professor")


def test_only_professor_can_add_ta_or_manage(db, make_user, prof):  # B1
    ta, student = make_user("ta@example.com", role="TA"), make_user("st@example.com")
    for actor in (ta, student):
        with pytest.raises(Forbidden):
            users.add_ta(db, actor, "X", "x@example.com")
        with pytest.raises(Forbidden):
            users.set_active(db, actor, student.user_id, False)
        with pytest.raises(Forbidden):
            users.list_users(db, actor)


def test_add_ta_creates_loginable_account(db, prof):
    ta, password = users.add_ta(db, prof, " New TA ", "New.TA@Example.com")
    assert (ta.role, ta.email, ta.full_name, ta.semester) == ("TA", "new.ta@example.com", "New TA", prof.semester)
    assert auth.authenticate(db, "new.ta@example.com", password).user_id == ta.user_id


def test_duplicate_email_refused(db, make_user, prof):  # B2/B5
    make_user("st@example.com")
    with pytest.raises(Conflict):
        users.add_ta(db, prof, "Dup", "ST@example.com")


@pytest.mark.parametrize("name,email", [("", "a@example.com"), ("A", "not-an-email"), ("x" * 151, "a@example.com")])
def test_invalid_input_refused(db, prof, name, email):  # B26
    with pytest.raises(ValidationFailed):
        users.add_ta(db, prof, name, email)


def test_deactivate_and_reactivate(db, make_user, prof):  # B4
    ta, _ = users.add_ta(db, prof, "TA", "ta@example.com")
    users.set_active(db, prof, ta.user_id, False)
    with pytest.raises(NotAuthenticated):
        auth.get_active_user(db, ta.user_id)
    users.set_active(db, prof, ta.user_id, True)
    assert auth.get_active_user(db, ta.user_id) is ta


def test_only_tas_can_be_switched_and_listed(db, make_user, prof):
    st = make_user("st@example.com")
    for target in (st, prof):  # students and the professor are not managed here (also: no self-deactivation)
        with pytest.raises(NotFound):
            users.set_active(db, prof, target.user_id, False)
    ta, _ = users.add_ta(db, prof, "TA", "ta@example.com")
    assert users.list_users(db, prof) == [prof, ta]


def test_other_semester_user_not_found_and_not_listed(db, make_user, prof):
    old = make_user("old@example.com", semester="OldSem1999")
    with pytest.raises(NotFound):
        users.set_active(db, prof, old.user_id, False)
    assert old not in users.list_users(db, prof)


def test_update_github(db, make_user):
    st = make_user()
    assert users.update_github(db, st, "octocat").github_username == "octocat"
    assert users.update_github(db, st, "").github_username is None
    with pytest.raises(ValidationFailed):
        users.update_github(db, st, "-bad name")


def test_bootstrap_professor(db):
    p = users.bootstrap_professor(db, "Prof", "p@example.com", "longenough")
    assert p.role == "professor"
    with pytest.raises(RuleViolation):
        users.bootstrap_professor(db, "Prof2", "p2@example.com", "longenough")


def test_bootstrap_rejects_short_password(db):
    with pytest.raises(ValidationFailed):
        users.bootstrap_professor(db, "Prof", "p@example.com", "short")


def test_users_by_id_returns_users_with_roles(db, make_user):
    from app.repositories import users as users_repo

    ta, st = make_user("ta@example.com", role="TA"), make_user("st@example.com")
    found = users_repo.users_by_id(db, {ta.user_id, st.user_id})
    assert {u.role for u in found.values()} == {"TA", "student"} and found[ta.user_id] is ta


def test_change_password(db, make_user):
    st = make_user("st@example.com", password="old-password")
    for current, new, confirm, words in (
        ("wrong", "new-password", "new-password", "current password"),
        ("old-password", "short", "short", "at least"),
        ("old-password", "new-password", "different", "do not match"),
        ("old-password", "old-password", "old-password", "different"),
    ):
        with pytest.raises(ValidationFailed, match=words):
            users.change_password(db, st, current, new, confirm)
    users.change_password(db, st, "old-password", "new-password", "new-password")
    assert auth.authenticate(db, "st@example.com", "new-password").user_id == st.user_id
    with pytest.raises(NotAuthenticated):
        auth.authenticate(db, "st@example.com", "old-password")
