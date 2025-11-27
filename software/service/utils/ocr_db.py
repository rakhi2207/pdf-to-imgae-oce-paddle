# utils/ocr_db.py
import enum
import logging
import os
from pathlib import Path
from datetime import datetime

import sqlalchemy
from sqlalchemy import (
    create_engine,
    Column,
    String,
    Integer,
    Enum,
    Text,
    Boolean,
    DateTime,
    inspect,
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

# -------------------------------------------
# configure logging
# -------------------------------------------
log = logging.getLogger("ocr_db")
if not log.handlers:
    handler = logging.StreamHandler()
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    handler.setFormatter(formatter)
    log.addHandler(handler)
log.setLevel(logging.INFO)

# -------------------------------------------
# BASE DIR (allows override) - matches worker & API
# -------------------------------------------
BASE_DIR = Path(os.getenv("OCR_BASE_DIR", "/data/ocr"))
BASE_DIR.mkdir(parents=True, exist_ok=True)

DB_PATH = BASE_DIR / "jobs.sqlite"
DB_URL = f"sqlite:///{DB_PATH}"

# When using sqlite and multiple processes, enabling WAL can help concurrency.
# But enabling pragmas should be done when creating engine/connection if needed.
engine = create_engine(DB_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine)

Base = declarative_base()


# -------------------------------------------
# ENUM FOR JOB STATUS
# -------------------------------------------
class JobStatus(enum.Enum):
    PENDING = "pending"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"


# -------------------------------------------
# OCR JOB MODEL (Phase-1)
# -------------------------------------------
class Job(Base):
    __tablename__ = "ocr_jobs"

    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(String, unique=True, index=True)

    status = Column(Enum(JobStatus), default=JobStatus.PENDING)
    input_path = Column(Text, nullable=False)
    output_path = Column(Text, default="")

    # NEW: whether annotation was requested
    annotate = Column(Boolean, default=False)

    # OPTIONAL: helpful for debugging failures and monitoring
    error_message = Column(Text, default="")

    # OPTIONAL: timestamps (safe, no behavior change)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# -------------------------------------------
# INITIALIZE DB (idempotent)
# -------------------------------------------
def init_db():
    """
    Idempotent DB init:
    - Ensures parent dir exists
    - Uses a file lock (fcntl) to avoid race conditions across processes on Unix
    - Inspects existing tables and returns early if ocr_jobs exists
    - Calls create_all(checkfirst=True) and tolerates 'already exists' OperationalError
    """
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    lock_path = BASE_DIR / ".db_init.lock"
    with open(lock_path, "w") as lock_fh:
        locked = False
        try:
            import fcntl

            try:
                fcntl.flock(lock_fh, fcntl.LOCK_EX)
                locked = True
                log.debug("Acquired fcntl lock for DB init.")
            except Exception as e:
                log.warning("Failed to acquire fcntl lock while initializing DB: %s", e)
                locked = False
        except Exception:
            # fcntl not available (e.g. Windows). Continue without file lock.
            log.debug("fcntl not available; continuing without exclusive file lock.")

        try:
            # Recreate inspector inside the lock to avoid stale cached view
            insp = inspect(engine)
            try:
                existing = insp.get_table_names()
            except Exception as e:
                # If inspection fails, log and attempt create_all anyway
                log.warning("Inspector.get_table_names() failed: %s", e)
                existing = []

            log.info("Existing DB tables before create_all: %s", existing)

            if "ocr_jobs" in existing:
                log.info("ocr_jobs already exists -> skipping create_all")
                return

            # Attempt to create tables (safe-guard with checkfirst)
            try:
                Base.metadata.create_all(engine, checkfirst=True)
            except Exception as exc:
                # Handle SQLAlchemy/DB-specific OperationalError where another process created table
                err_str = str(exc).lower()
                if "already exists" in err_str or isinstance(exc, sqlalchemy.exc.OperationalError):
                    log.warning("Ignored OperationalError during create_all (possible race): %s", exc)
                else:
                    # Unexpected error -> re-raise for caller to handle
                    log.exception("Unexpected error during create_all")
                    raise

            # final verification
            try:
                final_tables = inspect(engine).get_table_names()
                log.info("Existing DB tables after create_all: %s", final_tables)
            except Exception as e:
                log.warning("Failed to list tables after create_all: %s", e)

        finally:
            # release lock
            if locked:
                try:
                    import fcntl

                    fcntl.flock(lock_fh, fcntl.LOCK_UN)
                    log.debug("Released fcntl lock for DB init.")
                except Exception:
                    pass
