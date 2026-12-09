from conftest import account
from app.providers import PROVIDERS
from test_api import launch


def test_calibration_with_stubbed_judge(client, monkeypatch):
    reviewer, _ = account(client, "reviewer")
    admin, _ = account(client, "administrator")
    model = client.post(
        "/api/v1/models",
        headers=admin,
        json={"name": "Test judge", "provider": "gemini", "model": "test-judge"},
    )
    assert model.status_code == 201
    scores = {
        d: 85
        for d in [
            "relevance",
            "correctness",
            "completeness",
            "instruction_following",
            "clarity",
            "groundedness",
        ]
    }

    async def judge(*args, **kwargs):
        return scores, {"input_tokens": 7, "output_tokens": 8}

    monkeypatch.setattr(PROVIDERS["gemini"], "generate", judge)
    r = launch(client, admin, judge_model_id=model.json()["id"])
    rated = client.post(
        "/api/v1/calibration",
        headers=reviewer,
        json={"execution_id": r["execution_id"], **{k: 80 for k in scores}},
    )
    assert rated.status_code == 201, rated.text
    result = client.get("/api/v1/calibration", headers=reviewer).json()
    assert result[0]["mean_absolute_error"]["correctness"] == 5
