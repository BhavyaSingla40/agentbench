import json
import os
from pathlib import Path
from sqlalchemy import select
from .db import Session
from .environments import ENVIRONMENTS
from .models import Role, Provider, Environment, Rubric, Model, Config, Dataset
from .pipeline import save_version
from .schema import WEIGHTS, ModelSpec


def seed(db):
    for cls, names in [
        (Role, ["administrator", "contributor", "reviewer"]),
        (Provider, ["mock", "gemini"]),
        (Environment, ENVIRONMENTS),
    ]:
        for name in names:
            if not db.scalar(select(cls).where(cls.name == name)):
                db.add(cls(name=name))
    db.flush()
    if not db.scalar(select(Rubric)):
        db.add(Rubric(name="deterministic-v1", definition={"weights": WEIGHTS}))
    if not db.scalar(select(Model)):
        provider = db.scalar(select(Provider).where(Provider.name == "mock"))
        model = Model(name="Reference policy", provider_id=provider.id)
        db.add(model)
        db.flush()
        db.add(
            Config(
                model_id=model.id,
                settings=ModelSpec(
                    name=model.name, provider="mock", model="reference-v1"
                ).model_dump(),
            )
        )
    if not db.scalar(select(Dataset)):
        root = Path(
            os.getenv("DATASETS_DIR", Path(__file__).resolve().parents[2] / "datasets")
        )
        for domain in ENVIRONMENTS:
            dataset = Dataset(name=domain.replace("_", " ").title(), source="ai")
            db.add(dataset)
            save_version(
                db,
                dataset,
                json.loads((root / domain / "tasks.json").read_text(encoding="utf-8")),
            )
    db.commit()


if __name__ == "__main__":
    with Session() as db:
        seed(db)
