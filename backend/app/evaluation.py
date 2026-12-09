import math
from jsonschema import Draft202012Validator


def contains(actual, expected):
    if isinstance(expected, list):
        return (
            isinstance(actual, list)
            and len(actual) == len(expected)
            and all(contains(a, e) for a, e in zip(actual, expected))
        )
    if isinstance(expected, dict):
        return isinstance(actual, dict) and all(
            k in actual and contains(actual[k], v) for k, v in expected.items()
        )
    return type(actual) is type(expected) and actual == expected


def exact_match(actual, expected):
    return contains(actual, expected) and contains(expected, actual)


def evaluate(env, weights, invalid, count, case_rate=None):
    spec = env.task
    criteria = spec["evaluation_criteria"]
    expected, actual = spec["expected_output"], env.answer
    exact = exact_match(actual, expected)
    strategy = criteria.get("strategy", "exact")
    correct = exact
    if strategy == "case_insensitive":
        correct = (
            isinstance(actual, str) and actual.casefold() == str(expected).casefold()
        )
    elif strategy == "numeric":
        correct = type(actual) in (int, float) and math.isclose(
            actual, expected, rel_tol=0, abs_tol=criteria.get("tolerance", 0.001)
        )
    elif strategy == "schema":
        correct = Draft202012Validator(criteria["schema"]).is_valid(actual)
    elif strategy == "keywords":
        correct = isinstance(actual, str) and all(
            word.casefold() in actual.casefold() for word in criteria["keywords"]
        )
    elif strategy == "structured":
        correct = contains(actual, expected)
    elif strategy in ("unit_tests", "sql_results"):
        correct = case_rate == 1
    sequence = iter(env.history)
    ordered = all(
        any(action == required for action in sequence)
        for required in criteria.get("sequence", [])
    )
    state_ok = contains(env.state, criteria.get("state", {}))
    success = bool(env.done and correct and ordered and state_ok and invalid == 0)
    components = dict(
        correctness=100.0 * bool(env.done and correct),
        completion=100.0 * success,
        instruction_following=100.0 * bool(env.done and ordered and state_ok),
        reliability=100 * (count - invalid) / max(1, count),
        efficiency=100 * max(0, 1 - (count - 1) / spec["max_steps"]) if success else 0,
    )
    if case_rate is not None:
        components["correctness"] = case_rate * 100
    return dict(
        components=components,
        test_pass_rate=case_rate,
        overall=round(sum(weights[k] * v for k, v in components.items()), 3),
        success=success,
        exact_match=bool(env.done and exact),
        sequence_passed=ordered,
        state_passed=state_ok,
    )
