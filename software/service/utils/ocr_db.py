# # utils/ocr_db.py
# from sqlalchemy import create_engine, Column, String, Integer, Enum, Text
# from sqlalchemy.ext.declarative import declarative_base
# from sqlalchemy.orm import sessionmaker
# import enum
# from pathlib import Path

# # Using /data/ocr for Phase 1
# BASE_DIR = Path("/data/ocr")
# BASE_DIR.mkdir(parents=True, exist_ok=True)

# DB_PATH = BASE_DIR / "jobs.sqlite"
# DB_URL = f"sqlite:///{DB_PATH}"

# engine = create_engine(DB_URL, connect_args={"check_same_thread": False})
# SessionLocal = sessionmaker(bind=engine)
# Base = declarative_base()

# class JobStatus(enum.Enum):
#     PENDING = "pending"
#     RUNNING = "running"
#     DONE = "done"
#     FAILED = "failed"

# class Job(Base):
#     __tablename__ = "ocr_jobs"
#     id = Column(Integer, primary_key=True, index=True)
#     job_id = Column(String, unique=True, index=True)
#     status = Column(Enum(JobStatus), default=JobStatus.PENDING)
#     input_path = Column(Text)
#     output_path = Column(Text)

# def init_db():
#     DB_PATH.parent.mkdir(parents=True, exist_ok=True)
#     Base.metadata.create_all(bind=engine)


# utils/ocr_db.py
import enum
from pathlib import Path
from datetime import datetime

from sqlalchemy import (
    create_engine,
    Column,
    String,
    Integer,
    Enum,
    Text,
    Boolean,
    DateTime,
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import os

# -------------------------------------------
# BASE DIR (allows override) - matches worker & API
# -------------------------------------------
BASE_DIR = Path("/data/ocr")
BASE_DIR.mkdir(parents=True, exist_ok=True)

DB_PATH = BASE_DIR / "jobs.sqlite"
DB_URL = f"sqlite:///{DB_PATH}"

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
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(bind=engine)
