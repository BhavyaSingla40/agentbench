# Verification report

Executed December 10, 2026 on Windows with Python 3.12, Node 24 and headless Microsoft Edge.

| Check | Passed | Failed | Skipped | Evidence |
| --- | ---: | ---: | ---: | --- |
| Pytest on SQLite | 121 | 0 | 2 | [JUnit XML](pytest.xml) |
| Same suite on PostgreSQL 16.16 | 121 | 0 | 2 | [JUnit XML](pytest-postgres.xml) |
| Vitest | 4 | 0 | 0 | [JUnit XML](vitest.xml) |
| Playwright | 2 | 0 | 0 | [JUnit XML](playwright.xml), [dashboard screenshot](screenshots/dashboard.png) |

Each backend suite covers all 100 seed tasks individually. The batch test also launches eight runs through the authenticated API, evaluates both splits in all four domains, and checks that every execution produced a passing result. Both Python runs reported a Starlette/AnyIO deprecation warning. The two skips exercise actual disposable Python and SQL containers and require a Docker daemon.

The browser workflow registered a user, launched an e-commerce run, inspected its evaluation and replay, and navigated to datasets at a mobile viewport. A separate browser check verified sign-in redirects, native required-field validation and the invalid-credentials error. Ruff passed. The Vite production build generated deployable assets.

## Measured execution results

| Database | Provider | Tasks | Runs | Concurrent task limit per run | Elapsed | Tasks/second |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| PostgreSQL | Mock reference policy | 100 | 8 | 4 | 6.853 s | 14.59 |
| SQLite | Mock reference policy | 100 | 8 | 4 | 4.281 s | 23.36 |

The timings include local API calls, scheduling, polling, grading and persistence. They describe one local workload. Machine-readable records are available for [PostgreSQL](batch-postgresql.json) and [SQLite](batch-sqlite.json).

One live Gemini 3.1 Flash-Lite execution read the requested value from a virtual JSON file and submitted the correct integer. It used two actions, 238 input tokens and 41 output tokens in 5.984 seconds. Pricing was left unconfigured, so estimated cost is null. An earlier attempt using the listed Gemini 2.5 Flash-Lite model received HTTP 404 before any action. Both outcomes are retained. [Successful live result](gemini-probe.json) · [Failed live result](gemini-probe-2.5.json)

## Unexecuted checks

Container image builds, Compose boot and volume restart, live code-container grading and GitHub-hosted CI/release publication were unexecuted locally. Docker is absent. The CI configuration provisions the grader, exercises PostgreSQL, runs the browser workflow and performs a Compose smoke check. Live Gemini dataset generation and live subjective judging were outside the single-task provider probe. Judge calibration logic was tested using a stubbed judge.
