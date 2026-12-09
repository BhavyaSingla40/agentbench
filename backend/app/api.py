import csv
import io
import json
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, Form
from fastapi.responses import Response
from pydantic import Field
from sqlalchemy import select
from .auth import current, roles, token, password_hash, matches
from .db import session
from . import models as m
from .schema import Input, Credentials, DatasetSpec, ModelSpec, TaskSpec
from .providers import PROVIDERS
from .pipeline import save_version, prepare
from .environments import ENVIRONMENTS

router = APIRouter(prefix="/api/v1")
db_dep = Depends(session)
user_dep = Depends(current)
admin = Depends(roles("administrator"))
reviewer = Depends(roles("administrator", "reviewer"))


def get(db, cls, key):
    item = db.get(cls, key)
    if not item:
        raise HTTPException(404, "Record not found")
    return item


def row(item):
    return {k: getattr(item, k) for k in item.__table__.columns.keys()}


def latest(db, ds):
    return db.scalar(
        select(m.Version)
        .where(m.Version.dataset_id == ds)
        .order_by(m.Version.number.desc())
    )


def config(db, mid):
    return db.scalar(
        select(m.Config)
        .where(m.Config.model_id == mid)
        .order_by(m.Config.created_at.desc())
    )


def audit(db, user, entity, event):
    db.add(m.Audit(user_id=user.id, entity_id=entity, event=event))


def profile(db, user):
    return dict(id=user.id, email=user.email, role=db.get(m.Role, user.role_id).name)


@router.post("/auth/register", status_code=201)
def register(data: Credentials, db=db_dep):
    email = data.email.casefold()
    if db.scalar(select(m.User).where(m.User.email == email)):
        raise HTTPException(409, "Email already registered")
    user = m.User(
        email=email,
        password_hash=password_hash(data.password),
        role_id=db.scalar(select(m.Role.id).where(m.Role.name == "contributor")),
    )
    db.add(user)
    db.flush()
    audit(db, user, user.id, "registered")
    db.commit()
    return dict(access_token=token(user), user=profile(db, user))


@router.post("/auth/login")
def login(data: Credentials, db=db_dep):
    user = db.scalar(select(m.User).where(m.User.email == data.email.casefold()))
    if not user or not matches(data.password, user.password_hash):
        raise HTTPException(401, "Invalid credentials")
    return dict(access_token=token(user), user=profile(db, user))


@router.get("/auth/me")
def me(user=user_dep, db=db_dep):
    return profile(db, user)


@router.get("/models")
def models(user=user_dep, db=db_dep):
    return [
        model_detail(i.id, user, db)
        for i in db.scalars(select(m.Model).order_by(m.Model.created_at.desc()))
    ]


@router.get("/models/{id}")
def model_detail(id: str, user=user_dep, db=db_dep):
    item = get(db, m.Model, id)
    cfg = config(db, id)
    return {**cfg.settings, "id": id, "enabled": item.enabled, "config_id": cfg.id}


@router.post("/models", status_code=201)
def add_model(data: ModelSpec, user=admin, db=db_dep):
    item = m.Model(
        name=data.name,
        enabled=data.enabled,
        provider_id=db.scalar(
            select(m.Provider.id).where(m.Provider.name == data.provider)
        ),
    )
    db.add(item)
    db.flush()
    db.add(m.Config(model_id=item.id, settings=data.model_dump()))
    audit(db, user, item.id, "model registered")
    db.commit()
    return model_detail(item.id, user, db)


@router.patch("/models/{id}")
def patch_model(id: str, data: dict, user=admin, db=db_dep):
    item = get(db, m.Model, id)
    new = ModelSpec.model_validate({**config(db, id).settings, **data})
    item.name, item.enabled = new.name, new.enabled
    item.provider_id = db.scalar(
        select(m.Provider.id).where(m.Provider.name == new.provider)
    )
    db.add(m.Config(model_id=id, settings=new.model_dump()))
    audit(db, user, id, "model revised")
    db.commit()
    return model_detail(id, user, db)


@router.delete("/models/{id}")
def disable_model(id: str, user=admin, db=db_dep):
    return patch_model(id, {"enabled": False}, user, db)


@router.post("/models/{id}/test")
async def test_model(id: str, user=user_dep, db=db_dep):
    item = model_detail(id, user, db)
    if not item["enabled"]:
        raise HTTPException(409, "Model disabled")
    result, _ = await PROVIDERS[item["provider"]].act(
        item,
        dict(
            instructions="Submit ok", input={}, history=[], tools={"submit": "(answer)"}
        ),
        42,
    )
    return dict(provider=item["provider"], connected=isinstance(result, dict))


@router.get("/environments")
def environments(user=user_dep, db=db_dep):
    return [
        {**row(e), "tools": [*ENVIRONMENTS[e.name].actions, "submit"]}
        for e in db.scalars(select(m.Environment))
    ]


@router.get("/environments/{id}")
def environment(id: str, user=user_dep, db=db_dep):
    e = get(db, m.Environment, id)
    return {**row(e), "tools": [*ENVIRONMENTS[e.name].actions, "submit"]}


@router.get("/datasets")
def datasets(
    q: str = "",
    limit: int = Query(100, ge=1, le=200),
    offset: int = Query(0, ge=0),
    user=user_dep,
    db=db_dep,
):
    items = db.scalars(
        select(m.Dataset)
        .where(~m.Dataset.archived, m.Dataset.name.ilike("%" + q + "%"))
        .order_by(m.Dataset.name)
        .offset(offset)
        .limit(limit)
    )
    return [{**row(ds), "latest": row(latest(db, ds.id))} for ds in items]


@router.post("/datasets", status_code=201)
def create_dataset(data: DatasetSpec, user=user_dep, db=db_dep):
    ds = m.Dataset(name=data.name, source=data.source)
    db.add(ds)
    ver = save_version(db, ds, [t.model_dump() for t in data.tasks])
    audit(db, user, ds.id, "dataset created")
    db.commit()
    return {**row(ds), "latest": row(ver)}


@router.patch("/datasets/{id}")
def rename_dataset(
    id: str, name: str = Query(min_length=2, max_length=100), user=admin, db=db_dep
):
    ds = get(db, m.Dataset, id)
    ds.name = name
    audit(db, user, id, "dataset renamed")
    db.commit()
    return row(ds)


@router.delete("/datasets/{id}")
def archive_dataset(id: str, user=admin, db=db_dep):
    ds = get(db, m.Dataset, id)
    ds.archived = True
    audit(db, user, id, "dataset archived")
    db.commit()
    return row(ds)


@router.post("/datasets/upload", status_code=201)
async def upload(
    file: UploadFile,
    name: str = Form(min_length=2, max_length=100),
    user=user_dep,
    db=db_dep,
):
    raw = await file.read(2_000_001)
    if len(raw) > 2_000_000:
        raise HTTPException(413, "File exceeds 2 MB")
    content = raw.decode("utf-8-sig")
    if (file.filename or "").lower().endswith(".json"):
        records = json.loads(content)
    elif (file.filename or "").lower().endswith(".csv"):
        records = list(csv.DictReader(io.StringIO(content)))
        for record in records:
            for key in (
                "input_data",
                "expected_output",
                "evaluation_criteria",
                "allowed_tools",
                "initial_environment_state",
                "metadata",
            ):
                if key in record:
                    record[key] = json.loads(record[key])
    else:
        raise HTTPException(415, "Upload CSV or JSON")
    return create_dataset(DatasetSpec(name=name, tasks=records), user, db)


class Generate(Input):
    model_id: str
    name: str = Field(min_length=2, max_length=100)
    domain: Literal["software_engineering", "ecommerce", "healthcare", "data_analytics"]
    count: int = Field(default=3, ge=1, le=10)


@router.post("/datasets/generate")
async def generate(data: Generate, user=admin, db=db_dep):
    item = model_detail(data.model_id, user, db)
    if not item["enabled"] or item["provider"] != "gemini":
        raise HTTPException(422, "Choose an enabled Gemini configuration")
    example = db.scalar(
        select(m.Task).join(m.Environment).where(m.Environment.name == data.domain)
    )
    records, _ = await PROVIDERS["gemini"].generate(
        item,
        dict(
            instruction="Generate synthetic tasks as a JSON array following this example, its action schemas and state structure.",
            domain=data.domain,
            count=data.count,
            example=example.spec,
        ),
    )
    if not isinstance(records, list) or len(records) != data.count:
        raise HTTPException(422, "Generated task count mismatch")
    return create_dataset(
        DatasetSpec(name=data.name, source="ai", tasks=records), user, db
    )


@router.get("/datasets/{id}/versions")
def versions(id: str, user=user_dep, db=db_dep):
    get(db, m.Dataset, id)
    return [
        row(v)
        for v in db.scalars(
            select(m.Version)
            .where(m.Version.dataset_id == id)
            .order_by(m.Version.number.desc())
        )
    ]


def version_tasks(db, id):
    return list(
        db.scalars(select(m.Task).where(m.Task.version_id == id).order_by(m.Task.key))
    )


@router.post("/datasets/{id}/validate")
def validate(id: str, user=user_dep, db=db_dep):
    get(db, m.Dataset, id)
    ver = latest(db, id)
    _, quality = prepare([t.spec for t in version_tasks(db, ver.id)])
    return {"version": ver.number, "stored_import": ver.quality, "validation": quality}


def download(records, fmt, name):
    if fmt == "json":
        content = json.dumps(records, default=str, indent=2)
    else:
        buffer = io.StringIO()
        if records:
            writer = csv.DictWriter(buffer, fieldnames=list(records[0]))
            writer.writeheader()
            for record in records:
                writer.writerow(
                    {
                        k: json.dumps(v, default=str)
                        if isinstance(v, (dict, list, bool, int, float))
                        or v is None
                        or k == "expected_output"
                        else str(v)
                        for k, v in record.items()
                    }
                )
        content = buffer.getvalue()
    return Response(
        content,
        media_type="application/json" if fmt == "json" else "text/csv",
        headers={"Content-Disposition": f'attachment; filename="{name}.{fmt}"'},
    )


@router.get("/datasets/{id}/export")
def export(
    id: str,
    format: Literal["json", "csv"] = "json",
    version_id: str | None = None,
    approved: bool = False,
    user=user_dep,
    db=db_dep,
):
    get(db, m.Dataset, id)
    ver = get(db, m.Version, version_id) if version_id else latest(db, id)
    if ver.dataset_id != id:
        raise HTTPException(404, "Unknown version")
    items = version_tasks(db, ver.id)
    if approved:
        approved_reviews = db.scalars(
            select(m.Review)
            .where(
                m.Review.task_id.in_([t.id for t in items]),
                m.Review.status.in_(["approved", "published"]),
            )
            .order_by(m.Review.created_at)
        )
        by_task = {r.task_id: r.submission for r in approved_reviews}
        approved_rows = [
            {
                **t.spec,
                "expected_output": by_task[t.id]["expected_output"],
                "metadata": {
                    **t.spec["metadata"],
                    "reviewed_rubric": by_task[t.id]["rubric"],
                },
            }
            for t in items
            if t.id in by_task
        ]
        return download(approved_rows, format, "approved-dataset")
    return download([t.spec for t in items], format, "dataset")


@router.get("/tasks")
def tasks(
    version_id: str | None = None,
    domain: str | None = None,
    q: str = "",
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    user=user_dep,
    db=db_dep,
):
    stmt = select(m.Task).where(m.Task.spec["title"].as_string().ilike("%" + q + "%"))
    if version_id:
        stmt = stmt.where(m.Task.version_id == version_id)
    if domain:
        stmt = stmt.join(m.Environment).where(m.Environment.name == domain)
    return [
        row(t)
        for t in db.scalars(stmt.order_by(m.Task.key).offset(offset).limit(limit))
    ]


@router.get("/tasks/{id}")
def task(id: str, user=user_dep, db=db_dep):
    return row(get(db, m.Task, id))


def revise(db, user, ds_id, old=None, new=None):
    ds = get(db, m.Dataset, ds_id)
    db.scalar(select(m.Dataset).where(m.Dataset.id == ds_id).with_for_update())
    ver = latest(db, ds_id)
    if old and old.version_id != ver.id:
        raise HTTPException(409, "Edit the current version")
    records = [t.spec for t in version_tasks(db, ver.id) if not old or t.id != old.id]
    if new:
        records.append(new.model_dump())
        if ds.source == "ai":
            ds.source = "hybrid"
    ver = save_version(db, ds, records)
    audit(db, user, ds_id, "dataset revised")
    db.commit()
    return row(ver)


@router.post("/tasks", status_code=201)
def add_task(dataset_id: str, data: TaskSpec, user=user_dep, db=db_dep):
    return revise(db, user, dataset_id, new=data)


@router.patch("/tasks/{id}")
def edit_task(id: str, data: dict, user=user_dep, db=db_dep):
    old = get(db, m.Task, id)
    return revise(
        db,
        user,
        db.get(m.Version, old.version_id).dataset_id,
        old,
        TaskSpec.model_validate({**old.spec, **data}),
    )


@router.delete("/tasks/{id}")
def delete_task(id: str, user=admin, db=db_dep):
    old = get(db, m.Task, id)
    return revise(db, user, db.get(m.Version, old.version_id).dataset_id, old)
