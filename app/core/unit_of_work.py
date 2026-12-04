"""Transaction boundary. Services own commit/rollback; repositories never commit.

    with transaction(db):
        repo.add(...)
        repo.update(...)      # commits when the block ends, rolls back on any exception
"""
from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy.orm import Session


@contextmanager
def transaction(db: Session) -> Iterator[Session]:
    try:
        yield db
        db.commit()
    except BaseException:
        db.rollback()
        raise
