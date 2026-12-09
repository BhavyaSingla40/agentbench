import asyncio
import time
from sqlalchemy import select
from app.db import Session
from app.models import Task, Model
from app.providers import PROVIDERS
from conftest import account


def short_run(client, headers):
    with Session() as db:
        task = db.scalar(select(Task))
        spec = {**task.spec, "max_seconds": 1}
        model = db.scalar(select(Model))
        model_id = model.id
    dataset = client.post(
        "/api/v1/datasets",
        headers=headers,
        json={"name": "Deadline fixture", "tasks": [spec]},
    ).json()
    version = dataset["latest"]["id"]
    task = client.get(
        "/api/v1/tasks", params={"version_id": version}, headers=headers
    ).json()[0]
    response = client.post(
        "/api/v1/runs",
        headers=headers,
        json={"model_id": model_id, "version_id": version, "split": task["split"]},
    )
    assert response.status_code == 202
    return "/api/v1/runs/" + response.json()["id"]


def finish(client, path, headers):
    for _ in range(100):
        run = client.get(path, headers=headers).json()
        if run["status"] not in ("queued", "running"):
            return run
        time.sleep(0.03)
    raise AssertionError("Run failed to terminate")


async def slow(*args):
    await asyncio.sleep(15)


def test_timeout(client, monkeypatch):
    monkeypatch.setattr(PROVIDERS["mock"], "act", slow)
    h, _ = account(client)
    path = short_run(client, h)
    finish(client, path, h)
    rows = client.get(path + "/results", headers=h).json()
    assert rows[0]["status"] == "timeout" and rows[0]["overall"] == 0


def test_cancellation_ownership(client, monkeypatch):
    monkeypatch.setattr(PROVIDERS["mock"], "act", slow)
    h, _ = account(client)
    other, _ = account(client)
    path = short_run(client, h)
    assert client.post(path + "/cancel", headers=other).status_code == 403
    assert client.post(path + "/cancel", headers=h).status_code == 200
    assert finish(client, path, h)["status"] == "cancelled"
    assert (
        client.get(path + "/executions", headers=h).json()[0]["status"] == "cancelled"
    )


def test_body_limit(client):
    response = client.post("/api/v1/datasets/upload", content=b"x" * 2_100_001)
    assert response.status_code == 413
