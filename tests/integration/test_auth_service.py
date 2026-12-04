import pytest

from app.core.exceptions import NotAuthenticated
from app.services import auth


def test_login_ok_with_mixed_case_email(db, make_user):  # B5
    u = make_user("Alice@Example.com")
    assert auth.authenticate(db, " ALICE@example.com ", "pw").user_id == u.user_id


@pytest.mark.parametrize("email,password", [("nobody@example.com", "pw"), ("s@example.com", "wrong"), ("bad", "pw")])
def test_bad_credentials_give_generic_error(db, make_user, email, password):
    make_user("s@example.com")
    with pytest.raises(NotAuthenticated, match="Invalid email or password"):
        auth.authenticate(db, email, password)


def test_user_without_password_cannot_login(db, make_user):
    make_user("s@example.com", password=None)
    with pytest.raises(NotAuthenticated, match="Invalid"):
        auth.authenticate(db, "s@example.com", "")


def test_deactivated_user_cannot_login(db, make_user):  # B4
    make_user("s@example.com", is_active=False)
    with pytest.raises(NotAuthenticated, match="deactivated"):
        auth.authenticate(db, "s@example.com", "pw")


def test_other_semester_row_is_not_used(db, make_user):  # B5
    make_user("s@example.com", semester="OldSem1999")
    with pytest.raises(NotAuthenticated):
        auth.authenticate(db, "s@example.com", "pw")


def test_get_active_user_rejects_deactivated_and_old_semester(db, make_user):
    ok = make_user("a@example.com")
    assert auth.get_active_user(db, ok.user_id) is ok
    for u in (make_user("b@example.com", is_active=False), make_user("c@example.com", semester="OldSem1999")):
        with pytest.raises(NotAuthenticated):
            auth.get_active_user(db, u.user_id)
    with pytest.raises(NotAuthenticated):
        auth.get_active_user(db, None)
