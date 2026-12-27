import os
import time
import uuid
from typing import Any

from dotenv import load_dotenv
from sqlalchemy import (
    JSON,
    BigInteger,
    Float,
    Index,
    Integer,
    String,
    UniqueConstraint,
    create_engine,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

load_dotenv()
url = os.getenv("DATABASE_URL", "sqlite:///lens.db")
engine = create_engine(url, pool_pre_ping=True)
Session = sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


class Record(Base):
    __tablename__ = "records"
    __table_args__ = (
        Index("ix_records_project_kind_created", "project", "kind", "created"),
        Index("ix_records_kind_due", "kind", "due"),
    )
    id: Mapped[str] = mapped_column(
        String, primary_key=True, default=lambda: uuid.uuid4().hex
    )
    project: Mapped[str] = mapped_column(String, nullable=False, index=True)
    kind: Mapped[str] = mapped_column(String, nullable=False, index=True)
    created: Mapped[float] = mapped_column(Float, default=time.time, index=True)
    data: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    secret: Mapped[str | None] = mapped_column(String)
    due: Mapped[float | None] = mapped_column(Float)
    lease: Mapped[float | None] = mapped_column(Float)


class Batch(Base):
    __tablename__ = "batches"
    run: Mapped[str] = mapped_column(String, primary_key=True)
    phase: Mapped[str] = mapped_column(String, primary_key=True)
    rows: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)
    reserved: Mapped[int] = mapped_column(Integer, nullable=False)
    __table_args__ = (UniqueConstraint("run", "phase"),)


class Quota(Base):
    __tablename__ = "quota"
    project: Mapped[str] = mapped_column(String, primary_key=True)
    day: Mapped[int] = mapped_column(Integer, primary_key=True)
    calls: Mapped[int] = mapped_column(Integer, nullable=False)
    micros: Mapped[int] = mapped_column(BigInteger, nullable=False)
