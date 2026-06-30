from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from stayquery.config import get_settings


def make_engine():
    """Create the SQLAlchemy engine for the configured Postgres database."""

    return create_engine(get_settings().database_url, future=True)


SessionLocal = sessionmaker(bind=make_engine(), expire_on_commit=False, class_=Session)


@contextmanager
def session_scope() -> Iterator[Session]:
    """Provide a transaction-scoped database session that commits or rolls back as one unit."""

    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
