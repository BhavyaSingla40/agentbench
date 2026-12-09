# Architecture decisions

## Deployment unit and concurrency

One FastAPI process owns a bounded asynchronous scheduler. Each task execution receives a fresh simulator and database session. A run references a fixed configuration, rubric and version. Steps commit individually so another request can replay a running task. A crash leaves committed traces intact. Startup marks interrupted work failed. Run one API worker per database with this scheduler. A horizontally scaled deployment needs a database-backed job lease or external queue before adding workers.

## Dataset identity

A dataset is a mutable catalog entry. Each edit writes a full immutable version and new task rows. Runs continue to resolve the exact rows they used. PostgreSQL row locks serialize new versions. A unique dataset/version number rejects collisions. A task's public task_id is stable within a collection and its database UUID identifies one revision. Archiving retains historical references.

The split hashes a scenario family when supplied. All variants in a family stay together. Without a family, the pipeline hashes the normalized task content. The percentage is approximate for small collections. Use independent held-out families when interpreting results. Administrators and contributors in this shared workspace can inspect both splits.

## Execution and trust boundaries

```mermaid
flowchart LR
  Browser[React console] --> API[FastAPI / JWT and roles]
  API --> Catalog[Dataset pipeline and review]
  API --> Scheduler[Bounded run scheduler]
  Scheduler --> Provider[Gemini or mock adapter]
  Scheduler --> Sim[Fresh task environment]
  Sim --> Grader[Deterministic evaluator]
  Grader --> Runner[Optional disposable code containers]
  Scheduler --> Judge[Optional Gemini judge]
  Scheduler --> DB[(PostgreSQL)]
  Catalog --> DB
  DB --> Analytics[Reports and replay]
  Analytics --> API
```

The adapter receives instructions, input, a state snapshot, permitted action signatures and public action history. The deterministic grader alone consumes expected output and hidden grading criteria. The judge receives the answer and reference under a separate request. Tool methods operate on in-memory synthetic records. The file map never resolves a host pathname. Generated instructions cannot add a callable tool.

## Database relationships

```mermaid
erDiagram
  roles ||--o{ users : grants
  model_providers ||--o{ ai_models : supplies
  ai_models ||--o{ model_configurations : versions
  datasets ||--o{ dataset_versions : versions
  dataset_versions ||--o{ benchmark_tasks : freezes
  environments ||--o{ benchmark_tasks : simulates
  users ||--o{ benchmark_runs : starts
  model_configurations ||--o{ benchmark_runs : pins
  evaluation_rubrics ||--o{ benchmark_runs : grades
  dataset_versions ||--o{ benchmark_runs : samples
  benchmark_runs ||--o{ task_executions : schedules
  benchmark_tasks ||--o{ task_executions : attempts
  task_executions ||--o{ execution_steps : records
  execution_steps ||--o{ tool_calls : invokes
  task_executions ||--o| evaluation_results : earns
  task_executions ||--o| performance_metrics : measures
  benchmark_tasks ||--o{ review_submissions : reviews
  users ||--o{ review_submissions : owns
  review_submissions ||--o{ annotations : collects
  users ||--o{ annotations : writes
  users ||--o{ audit_logs : acts
  task_executions ||--o{ judge_calibrations : calibrates
  users ||--o{ judge_calibrations : rates
```

Structured configuration, grading criteria, metrics and state use JSONB in PostgreSQL and JSON in SQLite. Foreign keys restrict deletion of referenced records. Uniqueness on task/version, dataset/version number, step position and per-execution result prevents ambiguous replay. The initial Alembic revision contains explicit DDL. SQLite provides a lightweight local integration path.

## Authentication and deployment

Public registration grants contributor access. Local operators assign the reviewer and administrator roles using the CLI. Passwords use per-user salts and scrypt. Signed tokens expire after eight hours. The browser stores tokens in session storage. Compose generates the PostgreSQL password in a private volume and persists the JWT signing secret in the backend runtime volume. Frontend traffic uses a same-origin reverse proxy. The API enforces request and upload byte limits, write throttling, role requirements and provider rate limits. This is a shared lab workspace. Separate organizations would require tenant-scoped authorization.

## Repository layout

The existing Git repository is the monorepo root. Small backend modules keep provider, simulation, evaluation, data, authorization and orchestration responsibilities separate without empty scaffolding. The HTTP API composes those modules through FastAPI dependencies. The React console shares request state and authentication through hooks and Context. A deployment can move the scheduler behind a queue without changing the task contract.
