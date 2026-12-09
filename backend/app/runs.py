import hashlib
import json
from collections import defaultdict
from typing import Literal
import numpy as np
from fastapi import HTTPException, Query
from sqlalchemy import func, select
from sklearn.metrics import accuracy_score
from .api import router, get, config, audit, row, download, db_dep, user_dep
from . import models as m
from .schema import RunSpec
from .engine import schedule, jobs


@router.post("/runs", status_code=202)
async def launch(data: RunSpec, user=user_dep, db=db_dep):
    model = get(db, m.Model, data.model_id)
    version = get(db, m.Version, data.version_id)
    if not model.enabled or db.get(m.Dataset, version.dataset_id).archived:
        raise HTTPException(409, "Disabled model or archived dataset")
    if len(jobs) >= 8:
        raise HTTPException(429, "Worker queue is full")
    stmt = select(m.Task).where(
        m.Task.version_id == version.id, m.Task.split == data.split
    )
    if data.domain:
        stmt = stmt.join(m.Environment).where(m.Environment.name == data.domain)
    if data.task_ids is not None:
        stmt = stmt.where(m.Task.id.in_(data.task_ids))
    ids = sorted(t.id for t in db.scalars(stmt))
    if not ids or (data.task_ids and set(ids) != set(data.task_ids)):
        raise HTTPException(422, "No matching tasks or selection crosses dataset split")
    settings = data.model_dump()
    judge = None
    if data.judge_model_id:
        jm = get(db, m.Model, data.judge_model_id)
        jc = config(db, jm.id)
        if not jm.enabled or jc.settings["provider"] != "gemini":
            raise HTTPException(422, "Select an enabled Gemini judge")
        judge = jc.id
    settings["judge_config_id"] = judge
    rubric = db.scalar(select(m.Rubric))
    cohort = [
        version.id,
        ids,
        data.weights,
        data.repeats,
        data.seed,
        rubric.id,
        judge,
        data.concurrency,
    ]
    settings["cohort"] = hashlib.sha256(
        json.dumps(cohort, sort_keys=True).encode()
    ).hexdigest()[:20]
    run = m.Run(
        version_id=version.id,
        user_id=user.id,
        config_id=config(db, model.id).id,
        rubric_id=rubric.id,
        status="queued",
        settings=settings,
    )
    db.add(run)
    db.flush()
    db.add_all(
        [
            m.Execution(run_id=run.id, task_id=i, status="queued")
            for i in ids
            for _ in range(data.repeats)
        ]
    )
    audit(db, user, run.id, "run queued")
    db.commit()
    schedule(run.id)
    return row(run)


def run_info(db, r):
    cfg = db.get(m.Config, r.config_id).settings
    version = db.get(m.Version, r.version_id)
    return {
        **row(r),
        "model": cfg["name"],
        "provider": cfg["provider"],
        "dataset": db.get(m.Dataset, version.dataset_id).name,
        "version": version.number,
    }


@router.get("/runs")
def runs(
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    user=user_dep,
    db=db_dep,
):
    return [
        run_info(db, r)
        for r in db.scalars(
            select(m.Run).order_by(m.Run.created_at.desc()).offset(offset).limit(limit)
        )
    ]


@router.get("/runs/{id}")
def run(id: str, user=user_dep, db=db_dep):
    return run_info(db, get(db, m.Run, id))


@router.post("/runs/{id}/cancel")
async def cancel(id: str, user=user_dep, db=db_dep):
    r = get(db, m.Run, id)
    if r.user_id != user.id and db.get(m.Role, user.role_id).name != "administrator":
        raise HTTPException(403, "Only run owner or administrator can cancel")
    if id in jobs:
        jobs[id].cancel()
    return {"status": r.status}


@router.get("/runs/{id}/executions")
def executions(id: str, user=user_dep, db=db_dep):
    get(db, m.Run, id)
    return [
        {**row(e), "title": t.spec["title"]}
        for e, t in db.execute(
            select(m.Execution, m.Task)
            .join(m.Task, m.Execution.task_id == m.Task.id)
            .where(m.Execution.run_id == id)
            .order_by(m.Task.key)
        )
    ]


@router.get("/executions/{id}/trace")
def trace(id: str, user=user_dep, db=db_dep):
    e = get(db, m.Execution, id)
    task = db.get(m.Task, e.task_id)
    steps = [
        {**row(s), "tool_call": row(c)}
        for s, c in db.execute(
            select(m.Step, m.ToolCall)
            .join(m.ToolCall)
            .where(m.Step.execution_id == id)
            .order_by(m.Step.number)
        )
    ]
    score = db.scalar(select(m.Result).where(m.Result.execution_id == id))
    return dict(
        execution=row(e),
        task=task.spec,
        steps=steps,
        evaluation=score.scores if score else None,
    )


@router.get("/executions/{id}/peers")
def peers(id: str, user=user_dep, db=db_dep):
    execution = get(db, m.Execution, id)
    statement = (
        select(m.Execution, m.Result, m.Config)
        .join(m.Result, m.Result.execution_id == m.Execution.id)
        .join(m.Run, m.Run.id == m.Execution.run_id)
        .join(m.Config, m.Config.id == m.Run.config_id)
        .where(m.Execution.task_id == execution.task_id, m.Execution.id != id)
        .order_by(m.Execution.created_at.desc())
        .limit(100)
    )
    return [
        dict(
            id=e.id,
            model=c.settings["name"],
            provider=c.settings["provider"],
            success=r.scores["success"],
            created_at=e.created_at,
        )
        for e, r, c in db.execute(statement)
    ]


def records(db, run_id=None):
    stmt = (
        select(
            m.Execution,
            m.Task,
            m.Run,
            m.Config,
            m.Metric,
            m.Result,
            m.Version,
            m.Dataset,
        )
        .select_from(m.Execution)
        .join(m.Task, m.Execution.task_id == m.Task.id)
        .join(m.Run, m.Execution.run_id == m.Run.id)
        .join(m.Config, m.Run.config_id == m.Config.id)
        .join(m.Metric, m.Execution.id == m.Metric.execution_id)
        .join(m.Result, m.Execution.id == m.Result.execution_id)
        .join(m.Version, m.Run.version_id == m.Version.id)
        .join(m.Dataset, m.Version.dataset_id == m.Dataset.id)
        .order_by(m.Execution.created_at)
    )
    if run_id:
        stmt = stmt.where(m.Run.id == run_id)
    return [
        dict(
            run_id=r.id,
            run_status=r.status,
            execution_id=e.id,
            task_id=t.id,
            title=t.spec["title"],
            domain=t.spec["domain"],
            difficulty=t.spec["difficulty"],
            status=e.status,
            error=e.error,
            executed_at=e.created_at.isoformat(),
            dataset=d.name,
            version=v.number,
            version_id=v.id,
            config_id=c.id,
            configuration=c.settings,
            methodology="deterministic-v1",
            weights=r.settings["weights"],
            cohort=r.settings["cohort"],
            **metric.values,
            **result.scores,
        )
        for e, t, r, c, metric, result, v, d in db.execute(stmt)
    ]


@router.get("/runs/{id}/results")
def results(id: str, user=user_dep, db=db_dep):
    get(db, m.Run, id)
    return records(db, id)


def aggregate(items):
    n = len(items)

    def mean(k):
        return float(np.mean([r[k] for r in items])) if n else None

    steps = sum(r["steps"] for r in items)
    invalid = sum(r["invalid_actions"] for r in items)
    costs = [r["cost_usd"] for r in items]
    repeats = defaultdict(list)
    for record in items:
        repeats[record["run_id"], record["task_id"]].append(record["overall"])
    agreement = [
        1 - np.std(scores) / 50 for scores in repeats.values() if len(scores) > 1
    ]
    return dict(
        samples=n,
        unique_tasks=len({record["task_id"] for record in items}),
        repeat_score_consistency=float(np.mean(agreement)) if agreement else None,
        failure_rate=sum(not r["success"] for r in items) / n if n else None,
        tool_call_accuracy=(steps - invalid) / steps if steps else None,
        accuracy=float(accuracy_score([True] * n, [r["exact_match"] for r in items]))
        * 100
        if n
        else None,
        success_rate=100 * mean("success") if n else None,
        overall=mean("overall"),
        latency_ms=mean("latency_ms"),
        p95_latency_ms=float(np.percentile([r["latency_ms"] for r in items], 95))
        if n
        else None,
        reliability=100 * (1 - invalid / steps) if steps else None,
        invalid_action_rate=invalid / steps if steps else None,
        avg_steps=mean("steps"),
        average_reward=mean("average_reward"),
        tokens=sum(r["input_tokens"] + r["output_tokens"] for r in items),
        failed=sum(not r["success"] for r in items),
        timeout_rate=sum(r["status"] == "timeout" for r in items) / n if n else None,
        cost_usd=sum(costs) if n and None not in costs else None,
    )


@router.get("/analytics/overview")
def overview(user=user_dep, db=db_dep):
    items = records(db)
    data = aggregate(items)

    def count(cls):
        return db.scalar(select(func.count()).select_from(cls))

    data.update(
        datasets=db.scalar(
            select(func.count()).select_from(m.Dataset).where(~m.Dataset.archived)
        ),
        models=count(m.Model),
        tasks=sum(
            latest.quality["valid_rows"]
            for ds in db.scalars(select(m.Dataset).where(~m.Dataset.archived))
            if (
                latest := db.scalar(
                    select(m.Version)
                    .where(m.Version.dataset_id == ds.id)
                    .order_by(m.Version.number.desc())
                )
            )
        ),
        completed_runs=db.scalar(
            select(func.count()).select_from(m.Run).where(m.Run.status == "completed")
        ),
    )
    groups = {}
    for key in ("domain", "difficulty", "executed_at"):
        buckets = defaultdict(list)
        for item in items:
            buckets[item[key][:10] if key == "executed_at" else item[key]].append(item)
        groups[key] = [
            dict(label=name, **aggregate(vals))
            for name, vals in sorted(buckets.items())
        ]
    return {**data, "series": groups}


@router.get("/analytics/leaderboard")
@router.get("/analytics/comparison")
def leaderboard(cohort: str | None = None, user=user_dep, db=db_dep):
    groups = defaultdict(list)
    for item in records(db):
        if item["run_status"] == "completed" and (
            cohort is None or item["cohort"] == cohort
        ):
            groups[item["cohort"], item["config_id"]].append(item)
    rows = []
    for (group, cid), items in groups.items():
        item = items[0]
        rows.append(
            dict(
                cohort=group,
                config_id=cid,
                configuration=item["configuration"],
                dataset=item["dataset"],
                version=item["version"],
                components={
                    k: float(np.mean([i["components"][k] for i in items]))
                    for k in item["components"]
                },
                **aggregate(items),
            )
        )
    return sorted(rows, key=lambda r: (r["cohort"], -r["overall"]))


@router.get("/analytics/failures")
def failures(user=user_dep, db=db_dep):
    return [r for r in records(db) if not r["success"]]


@router.get("/reports")
def report(
    kind: Literal["execution", "model", "comparison", "failures", "quality"],
    format: Literal["csv", "json"],
    run_id: str | None = None,
    config_id: str | None = None,
    cohort: str | None = None,
    user=user_dep,
    db=db_dep,
):
    if kind == "quality":
        rows = [
            {**row(v), "dataset": db.get(m.Dataset, v.dataset_id).name}
            for v in db.scalars(select(m.Version))
        ]
    else:
        rows = records(db, run_id)
        if kind == "comparison" and not cohort:
            raise HTTPException(422, "Select a comparison cohort")
        if kind == "comparison":
            rows = [r for r in rows if r["run_status"] == "completed"]
        if cohort:
            rows = [r for r in rows if r["cohort"] == cohort]
        if kind == "model":
            rows = [r for r in rows if r["config_id"] == config_id]
        if kind == "failures":
            rows = [r for r in rows if not r["success"]]
    return download(rows, format, kind)
