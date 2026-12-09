import time
from conftest import account
from app.providers import PROVIDERS, ProviderError


def launch(client, headers, **options):
    base = "/api/v1"
    ds = client.get(base + "/datasets", headers=headers).json()[0]
    model = next(
        m
        for m in client.get(base + "/models", headers=headers).json()
        if m["provider"] == "mock"
    )
    tasks = client.get(
        base + "/tasks", params={"version_id": ds["latest"]["id"]}, headers=headers
    ).json()
    t = tasks[0]
    data = dict(
        model_id=model["id"],
        version_id=t["version_id"],
        task_ids=[t["id"]],
        split=t["split"],
        **options,
    )
    r = client.post(base + "/runs", headers=headers, json=data)
    assert r.status_code == 202, r.text
    for _ in range(180):
        runs = client.get(base + "/runs/" + r.json()["id"], headers=headers).json()
        if runs["status"] in ("failed", "completed", "cancelled"):
            break
        time.sleep(0.03)
    results = client.get(
        base + "/runs/" + r.json()["id"] + "/results", headers=headers
    ).json()
    assert len(results) == data.get("repeats", 1)
    return results[0]


def test_auth_roles(client):
    headers, credentials = account(client)
    assert client.get("/api/v1/models").status_code == 401
    assert client.post("/api/v1/auth/login", json=credentials).status_code == 200
    assert (
        client.post(
            "/api/v1/auth/login", json={**credentials, "password": "incorrect-password"}
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/v1/models",
            headers=headers,
            json={"name": "test", "provider": "mock", "model": "test"},
        ).status_code
        == 403
    )


def test_run_trace_report(client):
    h, _ = account(client)
    r = launch(client, h, repeats=2)
    assert r["success"] and r["configuration"]["provider"] == "mock"
    trace = client.get(
        "/api/v1/executions/" + r["execution_id"] + "/trace", headers=h
    ).json()
    assert len(trace["steps"]) == r["steps"]
    assert trace["steps"][-1]["action"]["tool"] == "submit"
    assert (
        client.get(
            "/api/v1/reports?kind=execution&format=csv&run_id=" + r["run_id"], headers=h
        ).text.count("deterministic-v1")
        == 2
    )
    leaderboard = client.get("/api/v1/analytics/leaderboard", headers=h).json()
    assert any(i["cohort"] == r["cohort"] and i["samples"] == 2 for i in leaderboard)


def test_denied_actions_and_loops(client, monkeypatch):
    async def invalid(*args):
        return {"tool": "write_host", "arguments": {}}, {
            "input_tokens": 0,
            "output_tokens": 0,
        }

    monkeypatch.setattr(PROVIDERS["mock"], "act", invalid)
    h, _ = account(client)
    r = launch(client, h)
    assert (
        r["invalid_actions"] == r["steps"]
        and not r["success"]
        and r["status"] == "failed"
    )


def test_outage(client, monkeypatch):
    async def offline(*args):
        raise ProviderError("Gemini network failure")

    monkeypatch.setattr(PROVIDERS["mock"], "act", offline)
    h, _ = account(client)
    r = launch(client, h)
    assert not r["success"] and r["error"] == "Gemini network failure"


def test_versioned_upload(client):
    h, _ = account(client)
    ds = client.get("/api/v1/datasets", headers=h).json()[0]
    csv = client.get(
        "/api/v1/datasets/" + ds["id"] + "/export?format=csv", headers=h
    ).content
    uploaded = client.post(
        "/api/v1/datasets/upload",
        headers=h,
        data={"name": "Round trip"},
        files={"file": ("tasks.csv", csv, "text/csv")},
    )
    assert uploaded.status_code == 201, uploaded.text
    assert uploaded.json()["latest"]["quality"] == ds["latest"]["quality"]


def test_review_audit(client):
    h, _ = account(client)
    reviewer, _ = account(client, "reviewer")
    task = client.get("/api/v1/tasks?limit=1", headers=h).json()[0]
    path = (
        "/api/v1/reviews/"
        + client.post(
            "/api/v1/reviews", headers=h, json={"task_id": task["id"]}
        ).json()["id"]
    )
    assert client.post(path + "/approve", headers=reviewer).status_code == 409
    assert (
        client.post(
            path + "/submit",
            headers=h,
            json={
                "expected_output": task["spec"]["expected_output"],
                "rubric": "Check answer",
            },
        ).status_code
        == 200
    )
    for verb in ("claim", "approve", "publish"):
        assert client.post(path + "/" + verb, headers=reviewer).status_code == 200
    review = client.get("/api/v1/reviews", headers=h).json()[0]
    assert [a["event"] for a in review["audit"]] == [
        "draft",
        "submitted",
        "under_review",
        "approved",
        "published",
    ]
