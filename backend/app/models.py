from sqlalchemy import CheckConstraint, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from .db import Document, Record


def link(table, **kwargs):
    return mapped_column(
        ForeignKey(table + ".id", ondelete="RESTRICT"), index=True, **kwargs
    )


class Role(Record):
    __tablename__ = "roles"
    name: Mapped[str] = mapped_column(unique=True)


class User(Record):
    __tablename__ = "users"
    email: Mapped[str] = mapped_column(unique=True)
    password_hash: Mapped[str]
    role_id: Mapped[str] = link("roles")


class Provider(Record):
    __tablename__ = "model_providers"
    name: Mapped[str] = mapped_column(unique=True)


class Model(Record):
    __tablename__ = "ai_models"
    provider_id: Mapped[str] = link("model_providers")
    name: Mapped[str]
    enabled: Mapped[bool] = mapped_column(default=True)


class Config(Record):
    __tablename__ = "model_configurations"
    model_id: Mapped[str] = link("ai_models")
    settings: Mapped[dict] = mapped_column(Document)


class Environment(Record):
    __tablename__ = "environments"
    name: Mapped[str] = mapped_column(unique=True)


class Dataset(Record):
    __tablename__ = "datasets"
    name: Mapped[str]
    source: Mapped[str]
    archived: Mapped[bool] = mapped_column(default=False)


class Version(Record):
    __tablename__ = "dataset_versions"
    __table_args__ = (UniqueConstraint("dataset_id", "number"),)
    dataset_id: Mapped[str] = link("datasets")
    number: Mapped[int]
    quality: Mapped[dict] = mapped_column(Document)


class Task(Record):
    __tablename__ = "benchmark_tasks"
    __table_args__ = (UniqueConstraint("version_id", "key"),)
    version_id: Mapped[str] = link("dataset_versions")
    environment_id: Mapped[str] = link("environments")
    key: Mapped[str]
    split: Mapped[str]
    spec: Mapped[dict] = mapped_column(Document)


class Rubric(Record):
    __tablename__ = "evaluation_rubrics"
    name: Mapped[str] = mapped_column(unique=True)
    definition: Mapped[dict] = mapped_column(Document)


class Run(Record):
    __tablename__ = "benchmark_runs"
    version_id: Mapped[str] = link("dataset_versions")
    config_id: Mapped[str] = link("model_configurations")
    rubric_id: Mapped[str] = link("evaluation_rubrics")
    user_id: Mapped[str] = link("users")
    status: Mapped[str] = mapped_column(index=True)
    settings: Mapped[dict] = mapped_column(Document)


class Execution(Record):
    __tablename__ = "task_executions"
    run_id: Mapped[str] = link("benchmark_runs")
    task_id: Mapped[str] = link("benchmark_tasks")
    status: Mapped[str]
    final_state: Mapped[dict] = mapped_column(Document, default=dict)
    error: Mapped[str | None]


class Step(Record):
    __tablename__ = "execution_steps"
    __table_args__ = (UniqueConstraint("execution_id", "number"),)
    execution_id: Mapped[str] = link("task_executions")
    number: Mapped[int]
    observation: Mapped[dict] = mapped_column(Document)
    action: Mapped[dict] = mapped_column(Document)
    state: Mapped[dict] = mapped_column(Document)
    reward: Mapped[float]


class ToolCall(Record):
    __tablename__ = "tool_calls"
    step_id: Mapped[str] = link("execution_steps")
    name: Mapped[str]
    response: Mapped[dict] = mapped_column(Document)
    valid: Mapped[bool]


class Result(Record):
    __tablename__ = "evaluation_results"
    execution_id: Mapped[str] = link("task_executions", unique=True)
    scores: Mapped[dict] = mapped_column(Document)


class Metric(Record):
    __tablename__ = "performance_metrics"
    execution_id: Mapped[str] = link("task_executions", unique=True)
    values: Mapped[dict] = mapped_column(Document)


class Review(Record):
    __tablename__ = "review_submissions"
    task_id: Mapped[str] = link("benchmark_tasks")
    assignee_id: Mapped[str] = link("users")
    status: Mapped[str]
    submission: Mapped[dict] = mapped_column(Document, default=dict)


class Annotation(Record):
    __tablename__ = "annotations"
    review_id: Mapped[str] = link("review_submissions")
    user_id: Mapped[str] = link("users")
    text: Mapped[str]
    quality: Mapped[int]
    __table_args__ = (CheckConstraint("quality BETWEEN 0 AND 100"),)


class Audit(Record):
    __tablename__ = "audit_logs"
    user_id: Mapped[str] = link("users")
    entity_id: Mapped[str] = mapped_column(index=True)
    event: Mapped[str]


class Calibration(Record):
    __tablename__ = "judge_calibrations"
    __table_args__ = (UniqueConstraint("execution_id", "reviewer_id"),)
    execution_id: Mapped[str] = link("task_executions")
    reviewer_id: Mapped[str] = link("users")
    scores: Mapped[dict] = mapped_column(Document)
