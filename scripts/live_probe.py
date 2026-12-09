"""Opt-in, single-task Gemini evaluation in a fresh local database."""

import argparse
import json
import os
from pathlib import Path
import secrets
import sys
import tempfile
import time


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True)
    args = parser.parse_args()
    if not os.getenv("GEMINI_API_KEY"):
        parser.error("Set the backend GEMINI_API_KEY")
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "backend"))
    with tempfile.TemporaryDirectory(prefix="agentbench-live-") as tmp:
        os.environ["DATABASE_URL"] = "sqlite:///" + (Path(tmp) / "probe.db").as_posix()
        os.environ["RUNTIME_DIR"] = tmp
        os.chdir(root / "backend")
        from alembic import command
        from alembic.config import Config
        from fastapi.testclient import TestClient
        from sqlalchemy import select
        from app.main import app
        from app.db import Session, engine
        from app.models import User, Role
        from app.seed import seed

        command.upgrade(Config("alembic.ini"), "head")
        with Session() as db:
            seed(db)
        with TestClient(app) as client:
            base = "/api/v1"
            account = client.post(
                base + "/auth/register",
                json={
                    "email": "probe@example.test",
                    "password": secrets.token_urlsafe(32),
                },
            ).json()
            with Session() as db:
                db.get(User, account["user"]["id"]).role_id = db.scalar(
                    select(Role.id).where(Role.name == "administrator")
                )
                db.commit()
            client.headers["Authorization"] = "Bearer " + account["access_token"]
            model = client.post(
                base + "/models",
                json={
                    "provider": "gemini",
                    "model": args.model,
                    "name": "Gemini live probe",
                    "max_tokens": 1024,
                },
            ).json()
            body = dict(
                task_id="probe",
                title="Read retry budget",
                domain="software_engineering",
                difficulty="easy",
                instructions="Read retries from config.json using read_json, then submit its integer value.",
                input_data={},
                expected_output=4,
                evaluation_criteria={"sequence": ["read_json"]},
                allowed_tools=["read_json", "submit"],
                initial_environment_state={"files": {"config.json": {"retries": 4}}},
                max_steps=3,
                max_seconds=60,
                metadata={"synthetic": True},
            )
            ds = client.post(
                base + "/datasets", json={"name": "Live probe", "tasks": [body]}
            ).json()
            task = client.get(
                base + "/tasks", params={"version_id": ds["latest"]["id"]}
            ).json()[0]
            run = client.post(
                base + "/runs",
                json={
                    "model_id": model["id"],
                    "version_id": task["version_id"],
                    "split": task["split"],
                },
            ).json()
            path = base + "/runs/" + run["id"]
            for _ in range(150):
                if client.get(path).json()["status"] in (
                    "completed",
                    "failed",
                    "cancelled",
                ):
                    break
                time.sleep(0.5)
            results = client.get(path + "/results").json()
            if not results:
                raise RuntimeError("Probe ended without an execution result")
            result = results[0]
            (root / "docs" / "gemini-probe.json").write_text(
                json.dumps(result, indent=2, default=str) + "\n"
            )
            print(
                json.dumps(
                    {
                        k: result[k]
                        for k in (
                            "status",
                            "success",
                            "steps",
                            "input_tokens",
                            "output_tokens",
                            "error",
                        )
                    }
                )
            )
        engine.dispose()
    return 0 if result["success"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
