"""Database plumbing: engine, sessions and schema reset."""

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.repositories.tables import Base


def create_db_engine(url: str) -> Engine:
    # FastAPI serves requests from worker threads, so a SQLite connection may be used by a
    # thread other than the one that created it.
    return create_engine(url, connect_args={"check_same_thread": False})


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, expire_on_commit=False)


def reset_database(engine: Engine) -> None:
    """Drop and recreate every table. Runs on each startup: the data files are the source."""
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
