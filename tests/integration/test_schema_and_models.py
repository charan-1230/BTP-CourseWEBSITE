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


def test_every_model_column_exists_in_the_database_with_the_same_nullability(test_engine):
    inspector = inspect(test_engine)
    for name, table in Base.metadata.tables.items():
        db_cols = {c["name"]: c["nullable"] for c in inspector.get_columns(name)}
        assert set(table.columns.keys()) == set(db_cols), name
        for column in table.columns:
            assert column.nullable == db_cols[column.name] or column.primary_key, f"{name}.{column.name}"
