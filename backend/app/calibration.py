from collections import defaultdict
from fastapi import HTTPException
from pydantic import Field
from sqlalchemy import select, func
from .api import router, get, reviewer, db_dep, user_dep, audit
from .models import Calibration, Execution, Result, Review, User
from .schema import Input


class HumanScores(Input):
    execution_id: str
    relevance: int = Field(ge=0, le=100)
    correctness: int = Field(ge=0, le=100)
    completeness: int = Field(ge=0, le=100)
    instruction_following: int = Field(ge=0, le=100)
    clarity: int = Field(ge=0, le=100)
    groundedness: int = Field(ge=0, le=100)


@router.post("/calibration", status_code=201)
def calibrate(data: HumanScores, user=reviewer, db=db_dep):
    get(db, Execution, data.execution_id)
    result = db.scalar(select(Result).where(Result.execution_id == data.execution_id))
    if not result or not result.scores.get("judge"):
        raise HTTPException(409, "This execution has no judge rating")
    scores = data.model_dump(exclude={"execution_id"})
    previous = db.scalar(
        select(Calibration).where(
            Calibration.execution_id == data.execution_id,
            Calibration.reviewer_id == user.id,
        )
    )
    if previous:
        previous.scores = scores
    else:
        db.add(
            Calibration(
                execution_id=data.execution_id, reviewer_id=user.id, scores=scores
            )
        )
    audit(db, user, data.execution_id, "human calibration recorded")
    db.commit()
    return {"execution_id": data.execution_id, "scores": scores}


@router.get("/calibration")
def calibration(user=user_dep, db=db_dep):
    samples = defaultdict(list)
    for rating, result in db.execute(
        select(Calibration, Result).join(
            Result, Result.execution_id == Calibration.execution_id
        )
    ):
        judge = result.scores["judge"]
        samples[judge["config_id"], judge["rubric"]].append(
            (judge["scores"], rating.scores)
        )
    return [
        dict(
            config_id=key[0],
            rubric=key[1],
            human_ratings=len(pairs),
            mean_absolute_error={
                d: round(sum(abs(j[d] - h[d]) for j, h in pairs) / len(pairs), 2)
                for d in pairs[0][0]
            },
        )
        for key, pairs in samples.items()
    ]


@router.get("/reviews/productivity/summary")
def productivity(user=reviewer, db=db_dep):
    return [
        dict(email=email, status=status, count=count)
        for email, status, count in db.execute(
            select(User.email, Review.status, func.count(Review.id))
            .join(Review, Review.assignee_id == User.id)
            .group_by(User.email, Review.status)
        )
    ]
