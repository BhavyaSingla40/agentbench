# Running and interpreting evaluations

## Task contract

Every JSON import is an array of task objects. Export a seeded dataset for a working template. CSV uses the same header names and encodes nested fields and expected outputs as JSON inside cells. Import normalizes surrounding whitespace, validates types and tool permissions, reports missing values, and removes duplicate prompts with identical input and state. Conflicting task IDs fail the import. Each record is linked to its dataset through its immutable version.

A task defines task_id, title, domain, difficulty, instructions, input_data, expected_output, evaluation_criteria, allowed_tools, initial_environment_state, max_steps, max_seconds and metadata. Domain selects the environment class. The schema served by Swagger documents the limits. Metadata.family groups related examples for split assignment.

## Environment interface

reset() deep-copies the initial state and clears the response and action history. get_state() returns an independent observation. get_available_actions() intersects the domain methods with the task allowlist. step() binds supplied arguments to a permitted method before mutation. submit(answer) ends the episode. calculate_reward() exposes terminal exact-answer reward. is_terminated() reports submission. The engine separately enforces step and time budgets. A binary terminal reward can differ from policy-aware final success.

## Grading

The default score is 35% correctness, 25% task completion, 15% instruction following, 15% reliability and 10% efficiency. Each component ranges from 0 to 100. Save alternative weights with a run. Exact, case-insensitive, numeric, JSON Schema, keywords and structured-subset graders handle response correctness. A required ordered subsequence of actions and a nested partial final state enforce workflow constraints.

Completion requires a submitted, correct response, the required sequence, the required final state and zero invalid actions. Instruction following checks sequence and state after submission. Reliability is the valid-action percentage. Efficiency awards successful tasks a fraction of the step budget saved after the first action. A timeout or provider failure loses completion, reliability and efficiency credit. A wrong but well-formed answer may still earn process credit. Inspect the component breakdown and raw metrics alongside the weighted score.

Latency measures the entire attempt and includes provider waiting, retry backoff and grading. Provider usage comes from Gemini response metadata. Mock usage is zero. Cost remains null until both per-million token prices are configured. Judge usage is recorded independently. Score consistency for repeated samples is one minus their score standard deviation divided by 50, averaged over repeated run/task pairs.

## Isolated Python and SQL cases

A trusted runner operator installs the Docker CLI, points it to a dedicated disposable Docker daemon and prebuilds the image with `docker build -t agentbench-grader:1 sandbox`. Set ENABLE_CODE_RUNNER=1 only on that worker. Keep a remote daemon behind authenticated TLS. The default Compose backend has no Docker socket. On an unavailable runner a code-scored attempt records a failure. File editing benchmarks included in the seed corpus use deterministic content and final-state checks.

For `unit_tests`, set evaluation_criteria.path to a virtual file, function to the function name and cases to objects containing args (array) and expected. For `sql_results`, each case contains tables (mapping of table name to record list) and expected (ordered rows). Each case runs in its own non-root, read-only container with networking disabled, no mounted host paths, dropped capabilities and CPU, process, memory, file descriptor, output and time limits. Grading compares JSON outside the container. The measured fraction of passing cases supplies the correctness component.

## Comparison and subjective judging

The cohort fingerprint includes the dataset version, exact task selection, repetitions, seed, concurrency, scoring weights, rubric and optional judge configuration. Only finished runs enter leaderboards. Sample counts include repetitions. The reference policy is an integration fixture tailored to the seed corpus. Its scores demonstrate the evaluator and carry no evidence about Gemini capability.

The optional judge produces six bounded dimensions and stores its configuration revision and rubric identifier. Judge scores are supplementary. A judge may favor fluent answers, verbosity or its own model family. Calibrate against independent reviewer scores on the same examples, inspect per-domain errors, and preserve a held-out sample before treating judge scores as a quality signal.

In the reviewer dashboard, select a judged attempt and independently rate its answer on the same six dimensions. The form presents the answer and reference before the reviewer sees aggregate error. Each reviewer has one editable rating per execution. The dashboard reports the sample count and mean absolute error for each dimension within a judge configuration and rubric. Review coverage and contributor counts are available alongside calibration.
