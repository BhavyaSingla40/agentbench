# ruff: noqa: E402
# Set the temporary database before importing application modules that bind the engine.
import os
import tempfile
from pathlib import Path
from uuid import uuid4
import pytest

folder = Path(tempfile.mkdtemp(prefix="agentbench-tests-"))
os.environ["DATABASE_URL"] = os.getenv(
    "TEST_DATABASE_URL", "sqlite:///" + (folder / "test.db").as_posix()
)
os.environ["RUNTIME_DIR"] = str(folder)
from alembic import command
from alembic.config import Config
from sqlalchemy import select
from fastapi.testclient import TestClient
from app.db import Session
from app.models import User, Role
from app.main import app, requests
from app.seed import seed


@pytest.fixture(scope="session", autouse=True)
def database():
    command.upgrade(Config("alembic.ini"), "head")
    with Session() as db:
        seed(db)


@pytest.fixture
def client(database):
    requests.clear()
    with TestClient(app) as c:
        yield c


def account(c, role="contributor"):
    credentials = dict(
        email=uuid4().hex + "@example.test", password="passphrase-for-testing"
    )
    response = c.post("/api/v1/auth/register", json=credentials)
    assert response.status_code == 201, response.text
    data = response.json()
    if role != "contributor":
        with Session() as db:
            db.get(User, data["user"]["id"]).role_id = db.scalar(
                select(Role.id).where(Role.name == role)
            )
            db.commit()
    return {"Authorization": "Bearer " + data["access_token"]}, credentials
