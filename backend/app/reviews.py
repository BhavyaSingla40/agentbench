from sqlalchemy import select
from fastapi import HTTPException
from pydantic import Field
from .api import router, db_dep, user_dep, reviewer, audit, get, row
from . import models as m
from .schema import Input


class Assignment(Input):
    task_id: str
    assignee_id: str | None = None
    execution_id: str | None = None


class Note(Input):
    review_id: str
    text: str = Field(min_length=1, max_length=4000)
    quality: int = Field(ge=0, le=100)


@router.post("/reviews", status_code=201)
def assign(data: Assignment, user=user_dep, db=db_dep):
    get(db, m.Task, data.task_id)
    if (
        data.assignee_id
        and data.assignee_id != user.id
        and db.get(m.Role, user.role_id).name == "contributor"
    ):
        raise HTTPException(403, "Reviewer role required to assign others")
    who = get(db, m.User, data.assignee_id or user.id)
    submission = {}
    if data.execution_id:
        execution = get(db, m.Execution, data.execution_id)
        if execution.task_id != data.task_id:
            raise HTTPException(422, "Execution belongs to a different task")
        submission["execution_id"] = execution.id
    item = m.Review(
        task_id=data.task_id, assignee_id=who.id, status="draft", submission=submission
    )
    db.add(item)
    db.flush()
    audit(db, user, item.id, "draft")
    db.commit()
    return row(item)


@router.get("/reviews")
def reviews(user=user_dep, db=db_dep):
    return [
        {
            **row(r),
            "title": db.get(m.Task, r.task_id).spec["title"],
            "assignee": db.get(m.User, r.assignee_id).email,
            "annotations": [
                row(a)
                for a in db.scalars(
                    select(m.Annotation).where(m.Annotation.review_id == r.id)
                )
            ],
            "audit": [
                row(a)
                for a in db.scalars(
                    select(m.Audit)
                    .where(m.Audit.entity_id == r.id)
                    .order_by(m.Audit.created_at)
                )
            ],
        }
        for r in db.scalars(select(m.Review).order_by(m.Review.created_at.desc()))
    ]


@router.post("/annotations", status_code=201)
def annotate(data: Note, user=user_dep, db=db_dep):
    get(db, m.Review, data.review_id)
    item = m.Annotation(user_id=user.id, **data.model_dump())
    db.add(item)
    db.commit()
    return row(item)


def transition(db, user, id, allowed, target, submission=None):
    r = db.scalar(select(m.Review).where(m.Review.id == id).with_for_update())
    if not r:
        raise HTTPException(404, "Unknown review")
    if r.status not in allowed:
        raise HTTPException(409, "Invalid workflow transition")
    if target == "submitted" and r.assignee_id != user.id:
        raise HTTPException(403, "Only the assignee may submit")
    if target in ("approved", "rejected") and r.assignee_id == user.id:
        raise HTTPException(403, "Independent reviewer required")
    r.status = target
    if submission is not None:
        r.submission = {
            **r.submission,
            "expected_output": submission["expected_output"],
            "rubric": submission["rubric"],
        }
    audit(db, user, id, target)
    db.commit()
    return row(r)


@router.post("/reviews/{id}/submit")
def submit(id: str, data: dict, user=user_dep, db=db_dep):
    if "expected_output" not in data or not data.get("rubric"):
        raise HTTPException(422, "Expected output and rubric required")
    return transition(db, user, id, ["draft", "rejected"], "submitted", data)


@router.post("/reviews/{id}/claim")
def claim(id: str, user=reviewer, db=db_dep):
    return transition(db, user, id, ["submitted"], "under_review")


@router.post("/reviews/{id}/approve")
def approve(id: str, user=reviewer, db=db_dep):
    return transition(db, user, id, ["under_review"], "approved")


@router.post("/reviews/{id}/reject")
def reject(id: str, user=reviewer, db=db_dep):
    return transition(db, user, id, ["under_review"], "rejected")


@router.post("/reviews/{id}/publish")
def publish(id: str, user=reviewer, db=db_dep):
    return transition(db, user, id, ["approved"], "published")


@router.get("/reviews/assignees")
def assignees(user=reviewer, db=db_dep):
    return [
        dict(id=u.id, email=u.email)
        for u in db.scalars(select(m.User).order_by(m.User.email))
    ]
