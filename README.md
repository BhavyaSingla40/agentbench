# AgentBench

![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB) ![FastAPI](https://img.shields.io/badge/API-FastAPI-009688) ![PostgreSQL 16](https://img.shields.io/badge/PostgreSQL-16-4169E1) ![React](https://img.shields.io/badge/UI-React-149eca)

AgentBench tests whether an agent can complete a workflow under explicit constraints. Each attempt starts with fresh synthetic records, a list of permitted actions, a deadline and a grading contract. The platform saves each observation, requested action, response, state transition and measured result for replay.

## Quick start

Install Docker with Compose v2. From the repository root run:

```sh
docker compose up --build
```

Open [the local workspace](http://localhost:8080), register, and choose **New benchmark → Reference policy → Ecommerce → Evaluation → Launch benchmark**. Follow **Evaluation results** and open a task to replay its steps. The dashboard starts with zero executions. Launching a run produces its first measurements. Database and signing-key volumes persist across `docker compose down` and subsequent startup.

The bundled mock provider is deterministic and requires no credentials. To use Gemini, copy `.env.example` to `.env`, set your backend API key and recreate the backend. Register an account, then grant the operator role locally:

```sh
docker compose exec backend python -m app.access you@example.com administrator
```

Open **Model registry → Register model**, enter a Gemini model ID available to your account, configure temperature and token budget, save and test connectivity. A Gemini run calls Google directly from the backend. The model identifier is an operator choice because availability varies by account. Reviewers can be assigned with the same CLI using the role `reviewer`.

## Local development without Docker

Use Python 3.12, Node 22 and PostgreSQL 16. Create an empty PostgreSQL database and a login with schema privileges. Set DATABASE_URL to `postgresql+psycopg://USER:PASSWORD@localhost:5432/agentbench`. For a single-machine demo, leaving DATABASE_URL unset selects a persistent SQLite database in the backend working directory.

```sh
python -m venv .venv
# Activate the environment. On Windows use .venv\Scripts\Activate.ps1.
# On macOS/Linux use source .venv/bin/activate.
python -m pip install -r backend/requirements.txt
cd backend
python -m alembic upgrade head
python -m app.seed
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In a second terminal:

```sh
cd frontend
npm ci
npm run dev
```

Open the URL printed by Vite. Vite proxies requests to loopback port 8000. Set API_ORIGIN for another backend port. [Swagger UI](http://localhost:8000/docs) and [OpenAPI JSON](http://localhost:8000/openapi.json) describe the request bodies, filters and routes. Environment variables for local runs belong in the terminal or deployment secret store. Compose automatically reads the root .env file.

## Demonstration

![AgentBench evaluation dashboard after a measured mock benchmark](docs/screenshots/dashboard.png)

1. Run the reference configuration on a fixed version. Inspect a refund or scheduling trace, including the required action order and final state.
2. Export the collection as CSV, import it as a new dataset, and inspect its quality report. Edit a task and compare the immutable version numbers.
3. Register a second configuration. Run both configurations against the same dataset version, split, seed, concurrency and evaluation weights. Open **Comparison** and select their cohort.
4. Create a review assignment. The contributor submits an expected output and rubric. A separate reviewer claims the submission, leaves scored feedback, approves it and publishes it. Export reviewed tasks using the dataset export endpoint's approved filter.
5. Use **Reports** to export JSON or CSV with the model revision, task IDs, dataset version, date, grading method and measurements.

## Repository guide

| Location | Responsibility |
| --- | --- |
| backend/app | API, database models, authentication, provider adapters, simulations, evaluation, scheduling, review and reporting |
| backend/migrations | Explicit Alembic schema revisions |
| frontend/src | React Router console, Context, Axios client, Recharts and Tailwind styling |
| datasets | 100 synthetic examples in 20 scenario families |
| sandbox | Minimal image for optional isolated Python and SQL grading |
| backend/tests, frontend/tests | Reference validation, integration, unit and browser checks |
| .github/workflows | PostgreSQL CI suite, browser workflow, production build and Compose smoke check |

The initial corpus contains 30 software engineering, 25 e-commerce, 25 analytics and 20 healthcare administration tasks. All patient records are synthetic. Related task variants share a split. The reference policy is deliberately specialized to this corpus. Use independent, held-out workflows and multiple models before drawing conclusions about model capability.

Read the [architecture and ER diagram](docs/architecture-decisions.md), [task contract and scoring methodology](docs/evaluation.md), [verification report](docs/test-report.md) and [progress checklist](PROJECT_STATUS.md).

## Tests and deployment

```sh
cd backend
python -m pytest -q --junitxml=../docs/pytest.xml
ruff check app tests
cd ../frontend
npm test
npm run build
npx playwright install chromium
# Start the backend with migrations and seeds, then run:
npm run e2e
```

By default tests use a fresh temporary SQLite database. Set TEST_DATABASE_URL to a **dedicated, empty test database** for PostgreSQL integration. CI runs that configuration. Playwright creates a contributor and launches a measured mock run in its target workspace. Use a local or dedicated test deployment.

For a small hosted deployment, run the frontend behind HTTPS and a single API process with managed PostgreSQL, backups and a persistent JWT secret. Keep the application and database on a private network. Compose publishes the local console on loopback. Run Alembic before starting the new backend revision. The scheduler has a global eight-task concurrency limit, per-run limits and an eight-run queue limit. Larger deployments need a durable leased job queue, paginated analytical aggregation and per-tenant quotas.

## Implementation references

The implementation uses the Gemini generateContent REST contract, FastAPI bearer authentication, SQLAlchemy 2 declarative models and the Vite build workflow. [Gemini API](https://ai.google.dev/api/generate-content) · [FastAPI security](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/) · [SQLAlchemy ORM](https://docs.sqlalchemy.org/en/20/orm/quickstart.html) · [Vite](https://vite.dev/guide/)
