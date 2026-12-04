"""Declarative base and shared column helpers.

The schema is created by db/init_db.sql, not by Alembic; models must mirror it exactly
(names included) so `alembic revision --autogenerate` reports no differences.
"""
from datetime import datetime
from decimal import Decimal

from sqlalchemy import BigInteger, Identity, MetaData, Numeric, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.types import DateTime

NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "%(constraint_name)s",  # every CHECK is named explicitly
    "fk": "fk_%(table_name)s_%(column_0_N_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


# Reusable column types
Timestamp = DateTime(timezone=True)
Grade = Numeric(4, 2)


def pk_column() -> Mapped[int]:
    """BIGINT GENERATED ALWAYS AS IDENTITY primary key. Never insert an explicit id."""
    return mapped_column(BigInteger, Identity(always=True), primary_key=True)


def now_column(nullable: bool = False) -> Mapped[datetime]:
    return mapped_column(Timestamp, server_default=text("now()"), nullable=nullable)


__all__ = ["Base", "Timestamp", "Grade", "pk_column", "now_column", "Decimal"]
