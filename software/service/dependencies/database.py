from typing import Protocol

from fastapi import FastAPI
from sqlalchemy import Engine, create_engine

from config.settings import db_config


class DatabaseFactory(Protocol):
    def __call__(self) -> Engine: ...


def postgres_database():
    cfg = db_config()
    db_url = f'postgresql://{cfg["user"]}:{cfg["password"]}@{cfg["host"]}:{cfg["port"]}/{cfg["database"]}'

    engine = create_engine(
        db_url,
        pool_size=cfg['pool_size'],
        max_overflow=cfg['max_overflow'],
        pool_timeout=cfg['pool_timeout'],
        pool_recycle=cfg['pool_recycle'],
    )
    return engine


def sqlite_database():
    """mock sqlite database for testing purposes"""

    db_url = 'sqlite:///test.db'
    engine = create_engine(db_url)
    return engine


def get_db(app: FastAPI):
    """
    Usage
    .. code-block:: python
        with get_db(request.app) as conn:
            # some database operations
    or
    .. code-block:: python
        conn = get_db(request.app)
        # request.app can be app (FastAPI) outside request context
        try:
            # some database operations
        finally:
            conn.close()
    """
    if not hasattr(app.state, 'db'):
        raise RuntimeError('Database not initialized')

    db = app.state.db
    if not isinstance(db, Engine):
        raise RuntimeError('Invalid database instance')

    return db.connect()
