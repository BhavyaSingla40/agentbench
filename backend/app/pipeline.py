import hashlib
import json
import pandas as pd
from sqlalchemy import select
from .models import Dataset, Version, Environment, Task
from .schema import TaskSpec


def prepare(rows):
    if not 1 <= len(rows) <= 1000:
        raise ValueError("A version must contain 1 to 1000 tasks")
    frame = pd.DataFrame(rows)
    missing = {k: int(v) for k, v in frame.isna().sum().items() if v}
    clean, seen, keys = [], set(), set()
    for row in rows:
        spec = TaskSpec.model_validate(row).model_dump()
        strategy = spec["evaluation_criteria"].get("strategy", "exact")
        if strategy not in {
            "exact",
            "case_insensitive",
            "numeric",
            "schema",
            "keywords",
            "structured",
            "unit_tests",
            "sql_results",
        }:
            raise ValueError("Unsupported evaluation strategy")
        criteria = spec["evaluation_criteria"]
        sequence = criteria.get("sequence", [])
        if not isinstance(sequence, list) or any(
            not isinstance(t, str) or t not in spec["allowed_tools"] for t in sequence
        ):
            raise ValueError("Required action sequence must use permitted tools")
        if not isinstance(criteria.get("state", {}), dict):
            raise ValueError("Required state must be an object")
        if strategy in {"unit_tests", "sql_results"}:
            cases = criteria.get("cases", [])
            if (
                spec["domain"] != "software_engineering"
                or criteria.get("path")
                not in spec["initial_environment_state"].get("files", {})
                or not 1 <= len(cases) <= 8
            ):
                raise ValueError(
                    "Each code grader needs a virtual file and one to eight cases"
                )
            if (
                strategy == "unit_tests"
                and not str(criteria.get("function", "")).isidentifier()
            ):
                raise ValueError("Specify the function under test")
            if any(
                not isinstance(c, dict)
                or "expected" not in c
                or ("args" if strategy == "unit_tests" else "tables") not in c
                for c in cases
            ):
                raise ValueError("Invalid test vector")
        if strategy == "numeric" and (
            type(spec["expected_output"]) not in (int, float)
            or type(criteria.get("tolerance", 0)) not in (int, float)
            or criteria.get("tolerance", 0) < 0
        ):
            raise ValueError(
                "Numerical evaluation requires a numerical target and nonnegative tolerance"
            )
        if strategy == "keywords" and (
            not isinstance(criteria.get("keywords"), list)
            or not criteria["keywords"]
            or not all(isinstance(w, str) and w for w in criteria["keywords"])
        ):
            raise ValueError("Specify required keywords")
        if strategy == "schema":
            from jsonschema import Draft202012Validator

            from jsonschema.exceptions import SchemaError

            schema = criteria.get("schema")
            pending = [schema]
            while pending:
                node = pending.pop()
                if isinstance(node, dict):
                    if any(k in node for k in ("$ref", "$dynamicRef", "$recursiveRef")):
                        raise ValueError("Use an inline grading schema")
                    pending.extend(node.values())
                elif isinstance(node, list):
                    pending.extend(node)
            try:
                Draft202012Validator.check_schema(schema)
            except SchemaError:
                raise ValueError("Invalid JSON grading schema") from None
        fingerprint = json.dumps(
            [
                spec[k]
                for k in (
                    "domain",
                    "instructions",
                    "input_data",
                    "initial_environment_state",
                )
            ],
            sort_keys=True,
        )
        if fingerprint in seen:
            continue
        if spec["task_id"] in keys:
            raise ValueError("Conflicting task IDs")
        keys.add(spec["task_id"])
        seen.add(fingerprint)
        group = str(spec["metadata"].get("family") or fingerprint)
        split = (
            "development"
            if int(hashlib.sha256(group.encode()).hexdigest(), 16) % 5 == 0
            else "evaluation"
        )
        clean.append((spec, split))
    return clean, dict(
        input_rows=len(rows),
        valid_rows=len(clean),
        duplicates_removed=len(rows) - len(clean),
        missing=missing,
        development=sum(split == "development" for _, split in clean),
        evaluation=sum(split == "evaluation" for _, split in clean),
    )


def save_version(db, dataset, rows):
    clean, quality = prepare(rows)
    db.flush()
    db.scalar(select(Dataset).where(Dataset.id == dataset.id).with_for_update())
    prev = db.scalar(
        select(Version)
        .where(Version.dataset_id == dataset.id)
        .order_by(Version.number.desc())
    )
    version = Version(
        dataset_id=dataset.id, number=prev.number + 1 if prev else 1, quality=quality
    )
    db.add(version)
    db.flush()
    environments = {e.name: e.id for e in db.scalars(select(Environment))}
    for spec, split in clean:
        db.add(
            Task(
                version_id=version.id,
                key=spec["task_id"],
                spec=spec,
                split=split,
                environment_id=environments[spec["domain"]],
            )
        )
    db.flush()
    return version
