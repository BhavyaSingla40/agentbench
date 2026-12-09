import time
import json
from pathlib import Path
from conftest import account
from app.db import engine


def test_corpus_through_scheduler(client):
    headers, _ = account(client)
    dataset_names = {
        "Software Engineering",
        "Ecommerce",
        "Data Analytics",
        "Healthcare",
    }
    datasets = client.get("/api/v1/datasets", headers=headers).json()
    model = next(
        m
        for m in client.get("/api/v1/models", headers=headers).json()
        if m["provider"] == "mock"
    )
    started = time.perf_counter()
    samples = []
    for ds in datasets:
        if ds["name"] not in dataset_names:
            continue
        for split in ("development", "evaluation"):
            payload = dict(
                model_id=model["id"],
                version_id=ds["latest"]["id"],
                split=split,
                concurrency=4,
            )
            response = client.post("/api/v1/runs", headers=headers, json=payload)
            assert response.status_code == 202, response.text
            path = "/api/v1/runs/" + response.json()["id"]
            deadline = time.monotonic() + 90
            while time.monotonic() < deadline:
                if client.get(path, headers=headers).json()["status"] == "completed":
                    break
                time.sleep(0.03)
            samples.extend(client.get(path + "/results", headers=headers).json())
    elapsed = time.perf_counter() - started
    assert len(samples) == 100 and all(s["success"] for s in samples)
    metrics = dict(
        database=engine.dialect.name,
        provider="mock",
        runs=8,
        concurrency=4,
        tasks=len(samples),
        elapsed_seconds=round(elapsed, 3),
        tasks_per_second=round(len(samples) / elapsed, 2),
        timestamp=samples[-1]["executed_at"],
    )
    (Path("../docs") / ("batch-" + engine.dialect.name + ".json")).write_text(
        json.dumps(metrics, indent=2) + "\n"
    )
