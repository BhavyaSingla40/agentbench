import asyncio
import os
import shutil
import pytest
from app.sandbox import run_case, PYTHON_DRIVER, SQL_DRIVER


def test_disabled_runner_fails_closed(monkeypatch):
    monkeypatch.delenv("ENABLE_CODE_RUNNER", raising=False)
    with pytest.raises(RuntimeError, match="unavailable"):
        asyncio.run(run_case({}, 1, PYTHON_DRIVER))


@pytest.mark.skipif(
    not shutil.which("docker") or os.getenv("ENABLE_CODE_RUNNER") != "1",
    reason="Requires isolated Docker grader image",
)
@pytest.mark.parametrize(
    "driver,payload,expected",
    [
        (
            PYTHON_DRIVER,
            {
                "source": "def double(value): return 2*value",
                "function": "double",
                "args": [7],
            },
            14,
        ),
        (
            SQL_DRIVER,
            {
                "source": "SELECT sum(units) FROM products",
                "tables": {"products": [{"units": 2}, {"units": 5}]},
            },
            [[7]],
        ),
    ],
)
def test_disposable_container(driver, payload, expected):
    assert asyncio.run(run_case(payload, expected, driver))
