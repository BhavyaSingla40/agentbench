# AgentBench project status

Updated December 10, 2026. The local application, database migrations, seed corpus, browser workflow and real-provider execution are verified. Deployment checks requiring a Docker daemon remain open on this machine.

| Phase | Delivered | Verification |
| --- | --- | --- |
| Foundation | FastAPI, React/Vite, 20 relational tables including reviewer calibration, JSONB, Alembic, Compose and persistent volumes | Fresh migrations on PostgreSQL 16 and SQLite |
| Core | Registration, JWT, role assignment, provider registry, immutable configuration revisions, CSV/JSON, generation, versioning and quality reports | Authentication, authorization, CSV round trip, generated-input validation, provider tests |
| Simulation and execution | Four resettable environments, 100 synthetic tasks in 20 scenario families, bounded runs, deadlines, cancellation, retry/backoff and traces | All 100 reference cases and a second 100-task pass through the scheduler on each database |
| Evaluation | Deterministic graders, optional isolated code and SQL checks, six-dimension judge, independent calibration, raw metrics and weighted scores | Reference, failure, timeout, cancellation, malformed response, retry and calibration tests |
| Frontend | Landing, authentication, dashboard, models, datasets, task builder, quality reports, configuration, monitoring, results, replay, comparison, annotation, review, reports, preferences and docs | Vite production build, four Vitest checks, two Playwright workflows including mobile navigation |
| Advanced workflows | Three-role review workflow, feedback, contributor counts, approved export, comparable cohorts and execution comparison | Review audit integration, configuration-scoped aggregation and CSV report tests |
| Delivery | Dockerfiles, health checks, Compose, local setup, CI, release-image workflow, architecture and methodology | Lint and local verification complete. Container execution and hosted CI pending |

## Acceptance checklist

- [x] Register, authenticate and resolve authenticated roles.
- [x] Configure a Gemini model and execute a real task through the provider adapter.
- [x] Create, upload, validate, version and export benchmark tasks.
- [x] Select a domain, version, split, model configuration and execution limits.
- [x] Inspect measured scores, tool calls, state changes, timestamps and errors.
- [x] Compare model configurations within a matched cohort and inspect sample sizes.
- [x] Submit, independently review, approve and publish work with an audit trail.
- [x] Export measured run, model, quality, comparison and failure reports.
- [x] Persist records in a file-backed local database or PostgreSQL.
- [x] Run backend, frontend and browser tests and save their actual results.
- [ ] Verify the Compose stack and execute the two isolated code-container cases on a Docker host.
- [ ] Observe the GitHub-hosted CI and release workflow after the repository owner publishes the project.

## Deployment scope

This release targets one trusted lab workspace and a single scheduler process. It includes no fabricated reviewer labels. Statistical validation of the judge requires independent human ratings. The calibration dashboard accepts those ratings and computes per-dimension mean absolute error by judge revision and rubric. Broader model rankings require more independent task families and repeated runs.

See the [test report](docs/test-report.md), [architecture decisions](docs/architecture-decisions.md) and [setup guide](README.md).
