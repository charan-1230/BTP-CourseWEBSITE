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
    st = make_user("st@example.com")
    assert users.set_active(db, prof, st.user_id, False).is_active is False


def test_cannot_deactivate_self(db, prof):
    with pytest.raises(RuleViolation):
        users.set_active(db, prof, prof.user_id, False)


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
