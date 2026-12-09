import asyncio
import logging
import time
from sqlalchemy import select, update
from .db import Session
from .models import Run, Execution, Config, Step, ToolCall, Task, Result, Metric
from .environments import ENVIRONMENTS
from .evaluation import evaluate
from .sandbox import grade
from .providers import PROVIDERS, ProviderError

jobs = {}
capacity = asyncio.Semaphore(8)
log = logging.getLogger("agentbench.worker")


async def execute(execution_id):
    with Session() as db:
        ex = db.get(Execution, execution_id)
        run = db.get(Run, ex.run_id)
        spec = db.get(Task, ex.task_id).spec
        config = db.get(Config, run.config_id).settings
        env = ENVIRONMENTS[spec["domain"]](spec)
        ex.status = "running"
        db.commit()
        start = time.monotonic()
        history = []
        count = invalid = input_tokens = output_tokens = 0
        rewards = []
        judge = None
        case_rate = None
        try:
            async with asyncio.timeout(spec["max_seconds"]):
                for number in range(1, spec["max_steps"] + 1):
                    before = env.get_state()
                    obs = dict(
                        instructions=spec["instructions"],
                        input=spec["input_data"],
                        state=before,
                        tools=env.get_available_actions(),
                        history=history.copy(),
                    )
                    raw, usage = await PROVIDERS[config["provider"]].act(
                        config, obs, run.settings["seed"]
                    )
                    input_tokens += usage["input_tokens"]
                    output_tokens += usage["output_tokens"]
                    count += 1
                    valid = True
                    try:
                        if (
                            not isinstance(raw, dict)
                            or set(raw) != {"tool", "arguments"}
                            or not isinstance(raw["arguments"], dict)
                        ):
                            raise ValueError("Invalid action envelope")
                        response = {"value": env.step(raw)}
                    except (
                        KeyError,
                        IndexError,
                        TypeError,
                        ValueError,
                        AttributeError,
                    ):
                        invalid += 1
                        valid = False
                        response = {
                            "error": "Invalid tool, parameters or policy precondition"
                        }
                    action = raw if isinstance(raw, dict) else {"output": raw}
                    reward = env.calculate_reward()
                    rewards.append(reward)
                    step = Step(
                        execution_id=ex.id,
                        number=number,
                        observation=obs,
                        action=action,
                        state=env.get_state(),
                        reward=reward,
                    )
                    db.add(step)
                    db.flush()
                    tool = str(action.get("tool", "invalid"))
                    db.add(
                        ToolCall(
                            step_id=step.id, name=tool, response=response, valid=valid
                        )
                    )
                    db.commit()
                    history.append(
                        {
                            "tool": tool,
                            "arguments": action.get("arguments"),
                            "response": response,
                        }
                    )
                    if env.done:
                        break
                    await asyncio.sleep(0)
                if env.done and spec["evaluation_criteria"].get("strategy") in (
                    "unit_tests",
                    "sql_results",
                ):
                    case_rate = await grade(env)
                if run.settings.get("judge_config_id") and env.done:
                    jc = db.get(Config, run.settings["judge_config_id"]).settings
                    dimensions = [
                        "relevance",
                        "correctness",
                        "completeness",
                        "instruction_following",
                        "clarity",
                        "groundedness",
                    ]
                    verdict, judge_usage = await PROVIDERS["gemini"].generate(
                        jc,
                        dict(
                            rubric="Rate each dimension 0-100. Return JSON of numeric scores.",
                            dimensions=dimensions,
                            instructions=spec["instructions"],
                            expected=spec["expected_output"],
                            answer=env.answer,
                        ),
                    )
                    if (
                        not isinstance(verdict, dict)
                        or set(verdict) != set(dimensions)
                        or any(
                            type(v) not in (int, float) or not 0 <= v <= 100
                            for v in verdict.values()
                        )
                    ):
                        raise ProviderError("Invalid judge rubric output")
                    judge = dict(
                        scores=verdict,
                        config_id=run.settings["judge_config_id"],
                        rubric="subjective-v1",
                        usage=judge_usage,
                    )
            ex.status = "completed" if env.done else "failed"
            if not env.done:
                ex.error = "Step budget exhausted"
        except TimeoutError:
            ex.status, ex.error = "timeout", "Task deadline reached"
        except asyncio.CancelledError:
            ex.status, ex.error = "cancelled", "Run cancelled"
        except (ValueError, KeyError, TypeError, RuntimeError, ProviderError) as error:
            ex.status = "failed"
            ex.error = (
                str(error)
                if isinstance(error, (ProviderError, RuntimeError))
                else "Invalid provider response or environment input"
            )
        scores = evaluate(env, run.settings["weights"], invalid, count, case_rate)
        if ex.status != "completed":
            scores["success"] = False
            for key in ("completion", "efficiency", "reliability"):
                scores["components"][key] = 0
            scores["overall"] = round(
                sum(
                    run.settings["weights"][k] * v
                    for k, v in scores["components"].items()
                ),
                3,
            )
        scores["judge"] = judge
        prices = [config.get(k + "_price_per_million") for k in ("input", "output")]
        cost = (
            (input_tokens * prices[0] + output_tokens * prices[1]) / 1e6
            if None not in prices
            else None
        )
        ex.final_state = env.get_state()
        db.add(Result(execution_id=ex.id, scores=scores))
        db.add(
            Metric(
                execution_id=ex.id,
                values=dict(
                    latency_ms=round((time.monotonic() - start) * 1000, 2),
                    steps=count,
                    invalid_actions=invalid,
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    cost_usd=cost,
                    average_reward=sum(rewards) / max(1, count),
                ),
            )
        )
        db.commit()
        log.info(
            '{"event":"execution_finished","execution_id":"%s","status":"%s"}',
            ex.id,
            ex.status,
        )


async def process(run_id):
    with Session() as db:
        run = db.get(Run, run_id)
        run.status = "running"
        db.commit()
        ids = list(db.scalars(select(Execution.id).where(Execution.run_id == run_id)))
        limit = asyncio.Semaphore(run.settings["concurrency"])

    async def one(eid):
        async with limit, capacity:
            await execute(eid)

    status = "completed"
    try:
        async with asyncio.TaskGroup() as group:
            for eid in ids:
                group.create_task(one(eid))
    except asyncio.CancelledError:
        status = "cancelled"
    except Exception:
        log.exception("Run orchestration failure")
        status = "failed"
    finally:
        with Session() as db:
            db.execute(
                update(Execution)
                .where(
                    Execution.run_id == run_id,
                    Execution.status.in_(["running", "queued"]),
                )
                .values(
                    status="cancelled" if status == "cancelled" else "failed",
                    error="Execution interrupted",
                )
            )
            db.get(Run, run_id).status = status
            db.commit()
        jobs.pop(run_id, None)


def schedule(run_id):
    jobs[run_id] = asyncio.create_task(process(run_id))
