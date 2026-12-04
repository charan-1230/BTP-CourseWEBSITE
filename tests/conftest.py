"""Test fixtures. Tests run against TEST_DATABASE_URL (a separate database), never the real one."""
import os
import re
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

ROOT = Path(__file__).resolve().parent.parent

# Settings are read at import time by app code, so set sane defaults before importing the app.
os.environ.setdefault("CURRENT_SEMESTER", "TestSem2026")
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DATABASE_URL", "postgresql://general_user:user@localhost:5432/course_test")


def _test_url() -> str | None:
    from dotenv import dotenv_values  # provided by pydantic-settings' python-dotenv

    url = os.environ.get("TEST_DATABASE_URL") or dotenv_values(ROOT / ".env").get("TEST_DATABASE_URL")
    if url and url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg2://", 1)
    return url


@pytest.fixture(scope="session")
def test_engine():
    url = _test_url()
    if not url:
        pytest.skip("TEST_DATABASE_URL is not set (see docs/SETUP.md)")
    if not re.search(r"/[^/?]*test[^/?]*($|\?)", url):
        pytest.fail("TEST_DATABASE_URL must point at a database whose name contains 'test' (it is wiped)")
    engine = create_engine(url)
    # Build the schema once from the same DDL the real DB uses (skip the CREATE DATABASE/connect lines).
    ddl = (ROOT / "db" / "init_db.sql").read_text(encoding="utf-8")
    ddl = ddl.split("\\connect course", 1)[1]
    ddl = re.sub(r"^\s*(BEGIN|COMMIT);\s*$", "", ddl, flags=re.MULTILINE)
    raw = engine.raw_connection()
    try:
        cur = raw.cursor()
        cur.execute("""DO $$ DECLARE t text; BEGIN
            FOR t IN SELECT tablename FROM pg_tables WHERE schemaname = 'public' LOOP
              EXECUTE format('DROP TABLE IF EXISTS public.%I CASCADE', t); END LOOP; END $$;""")
        cur.execute(ddl)
        raw.commit()
    finally:
        raw.close()
    yield engine
    engine.dispose()


@pytest.fixture()
def db(test_engine):
    """A session whose work is rolled back after each test (savepoint-style isolation)."""
    conn = test_engine.connect()
    trans = conn.begin()
    session = Session(bind=conn, join_transaction_mode="create_savepoint", autoflush=False)
    try:
        yield session
    finally:
        session.close()
        trans.rollback()
        conn.close()
