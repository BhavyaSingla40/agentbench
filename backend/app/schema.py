from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from .environments import ENVIRONMENTS


class Input(BaseModel):
    model_config = ConfigDict(
        extra="forbid", str_strip_whitespace=True, allow_inf_nan=False
    )


class TaskSpec(Input):
    task_id: str = Field(min_length=1, max_length=100)
    title: str = Field(min_length=2, max_length=200)
    domain: Literal["software_engineering", "ecommerce", "data_analytics", "healthcare"]
    difficulty: Literal["easy", "medium", "hard"]
    instructions: str = Field(min_length=5, max_length=8000)
    input_data: dict = Field(default_factory=dict)
    expected_output: Any
    evaluation_criteria: dict = Field(default_factory=dict)
    allowed_tools: list[str]
    initial_environment_state: dict
    max_steps: int = Field(default=8, ge=1, le=30)
    max_seconds: int = Field(default=60, ge=1, le=300)
    metadata: dict = Field(default_factory=dict)

    @model_validator(mode="after")
    def verify_tools(self):
        allowed = {*ENVIRONMENTS[self.domain].actions, "submit"}
        if "submit" not in self.allowed_tools or set(self.allowed_tools) - allowed:
            raise ValueError("Invalid tool permissions")
        return self


class Credentials(Input):
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=254)
    password: str = Field(min_length=10, max_length=128)


class ModelSpec(Input):
    name: str = Field(min_length=2, max_length=100)
    provider: Literal["mock", "gemini"]
    model: str = Field(pattern=r"^[a-zA-Z0-9._-]{1,100}$")
    temperature: float = Field(default=0, ge=0, le=2)
    max_tokens: int = Field(default=1024, ge=32, le=8192)
    system_prompt: str = Field(default="", max_length=3000)
    input_price_per_million: float | None = Field(default=None, ge=0)
    output_price_per_million: float | None = Field(default=None, ge=0)
    enabled: bool = True


class DatasetSpec(Input):
    name: str = Field(min_length=2, max_length=100)
    source: Literal["human", "ai", "hybrid"] = "human"
    tasks: list[TaskSpec] = Field(min_length=1, max_length=1000)


WEIGHTS = dict(
    correctness=0.35,
    completion=0.25,
    instruction_following=0.15,
    reliability=0.15,
    efficiency=0.10,
)


class RunSpec(Input):
    model_id: str
    version_id: str
    domain: str | None = None
    split: Literal["development", "evaluation"] = "evaluation"
    task_ids: list[str] | None = None
    concurrency: int = Field(default=2, ge=1, le=8)
    repeats: int = Field(default=1, ge=1, le=5)
    seed: int = Field(default=42, ge=0, le=2147483647)
    weights: dict[str, float] = Field(default_factory=lambda: WEIGHTS.copy())
    judge_model_id: str | None = None

    @field_validator("weights")
    @classmethod
    def validate_weights(cls, value):
        if (
            set(value) != set(WEIGHTS)
            or min(value.values()) < 0
            or abs(sum(value.values()) - 1) > 1e-6
        ):
            raise ValueError("Supply all five weights summing to one")
        return value
