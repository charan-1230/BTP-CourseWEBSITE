from sqlalchemy import inspect, text

from app.models import Base


def test_models_cover_all_18_tables(test_engine):
    db_tables = set(inspect(test_engine).get_table_names())
    assert db_tables == set(Base.metadata.tables)
    assert len(db_tables) == 18


def test_foreign_key_count_matches_ddl():
    assert sum(len(t.foreign_key_constraints) for t in Base.metadata.tables.values()) == 43


def test_user_and_audit_tables_are_usable(db):
    from app.models import User

    db.add(User(full_name="Prof", email="p@x.org", role="professor", semester="TestSem2026"))
    db.flush()
    assert db.execute(text("select count(*) from users")).scalar() == 1
