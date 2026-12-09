import os
from pathlib import Path
from urllib.parse import quote
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import JSON, DateTime, String, create_engine, event
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

URL = os.getenv("DATABASE_URL", "sqlite:///agentbench.db")
if os.getenv("DATABASE_PASSWORD_FILE") and not os.getenv("DATABASE_URL"):
    password = Path(os.environ["DATABASE_PASSWORD_FILE"]).read_text().strip()
    URL = (
        "postgresql+psycopg://agentbench:"
        + quote(password, safe="")
        + "@db:5432/agentbench"
    )
engine = create_engine(URL, pool_pre_ping=True)
if URL.startswith("sqlite"):

    @event.listens_for(engine, "connect")
    def sqlite_setup(connection, record):
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA busy_timeout=10000")
        connection.execute("PRAGMA journal_mode=WAL")


Session = sessionmaker(engine, expire_on_commit=False)
Document = JSON().with_variant(JSONB(), "postgresql")


def now():
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Record(Base):
    __abstract__ = True
    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid4())
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


def session():
    with Session() as db:
        yield db
