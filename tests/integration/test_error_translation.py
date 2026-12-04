import pytest
from sqlalchemy.exc import IntegrityError

from app.core.error_handlers import translate_integrity_error
from app.models import CourseModule


def test_fk_violation_becomes_friendly_message(db):
    db.add(CourseModule(module_name="M", module_order=1, created_by_user_id=999999))
    with pytest.raises(IntegrityError) as ei:
        db.flush()
    err = translate_integrity_error(ei.value)
    assert "other records depend" in err.message or "conflicts" in err.message
    assert "violates" not in err.message  # no raw DB text reaches the user
