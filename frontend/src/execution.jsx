import React, { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Play } from "lucide-react";
import { api, download, useData, useWorkspace, fmt } from "./services";
import {
  Page,
  Card,
  Load,
  Table,
  Field,
  Status,
  Json,
  Empty,
  pretty,
} from "./ui";
import { Plot, RunTable } from "./dashboard";
export function Configure() {
  let models = useData("/models"),
    datasets = useData("/datasets"),
    [ds, setDs] = useState(""),
    versions = useData(ds ? "/datasets/" + ds + "/versions" : null),
    [chosenVersion, chooseVersion] = useState(""),
    [split, chooseSplit] = useState("evaluation"),
    version = chosenVersion || versions.data?.[0]?.id,
    candidates = useData(
      version ? "/tasks?limit=1000&version_id=" + version : null,
    ),
    { act } = useWorkspace(),
    nav = useNavigate(),
    envs = useData("/environments");
  return (
    <Page
      title="Configure benchmark"
      description="Select a model, a frozen task collection and execution limits."
    >
      <Card title="Run configuration">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            let d = Object.fromEntries(new FormData(e.target));
            if (!d.domain) delete d.domain;
            if (!d.judge_model_id) delete d.judge_model_id;
            act(async () => {
              if (d.task_id) d.task_ids = [d.task_id];
              delete d.task_id;
              if (d.weights) d.weights = JSON.parse(d.weights);
              else delete d.weights;
              let { data } = await api.post("/runs", d);
              nav("/runs/" + data.id);
            }, "Benchmark queued");
          }}
        >
          <div className="formgrid">
            <Field label="Model configuration">
              <select required name="model_id">
                {models.data
                  ?.filter((m) => m.enabled)
                  .map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.name} · {m.provider}
                    </option>
                  ))}
              </select>
            </Field>
            <Field label="Dataset">
              <select
                required
                value={ds}
                onChange={(e) => {
                  setDs(e.target.value);
                  chooseVersion("");
                }}
              >
                <option value="">Choose a dataset</option>
                {datasets.data?.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name}
                  </option>
                ))}
              </select>
            </Field>
            <Field label="Version">
              <select
                required
                name="version_id"
                value={version || ""}
                onChange={(e) => chooseVersion(e.target.value)}
              >
                {versions.data?.map((v) => (
                  <option key={v.id} value={v.id}>
                    v{v.number} · {v.quality.valid_rows} tasks
                  </option>
                ))}
              </select>
            </Field>
            <Field label="Task split">
              <select
                name="split"
                value={split}
                onChange={(e) => chooseSplit(e.target.value)}
              >
                <option>evaluation</option>
                <option>development</option>
              </select>
            </Field>
            <Field label="Environment">
              <select
                name="domain"
                defaultValue={
                  new URLSearchParams(location.search).get("domain") || ""
                }
              >
                <option value="">All in dataset</option>
                {envs.data?.map((e) => (
                  <option key={e.id} value={e.name}>
                    {pretty(e.name)}
                  </option>
                ))}
              </select>
            </Field>
            <Field label="Optional Gemini judge">
              <select name="judge_model_id">
                <option value="">Deterministic evaluation only</option>
                {models.data
                  ?.filter((m) => m.enabled && m.provider === "gemini")
                  .map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.name}
                    </option>
                  ))}
              </select>
            </Field>
            <Field label="Task selection">
              <select name="task_id">
                <option value="">All matching tasks</option>
                {candidates.data
                  ?.filter((t) => t.split === split)
                  .map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.spec.title}
                    </option>
                  ))}
              </select>
            </Field>
            {[
              ["concurrency", "Parallel tasks", 2, 8],
              ["repeats", "Repetitions", 1, 5],
              ["seed", "Random seed", 42, 2147483647],
            ].map(([k, l, val, max]) => (
              <Field key={k} label={l}>
                <input
                  type="number"
                  min={k === "seed" ? 0 : 1}
                  max={max}
                  defaultValue={val}
                  name={k}
                  required
                />
              </Field>
            ))}
          </div>
          <details>
            <summary>Scoring weights</summary>
            <Field label="Component weights (JSON)">
              <textarea
                name="weights"
                defaultValue={JSON.stringify({
                  correctness: 0.35,
                  completion: 0.25,
                  instruction_following: 0.15,
                  reliability: 0.15,
                  efficiency: 0.1,
                })}
              />
            </Field>
          </details>
          <button className="primary">
            <Play size={15} />
            Launch benchmark
          </button>
        </form>
      </Card>
    </Page>
  );
}
export function Runs() {
  const q = useData("/runs", 4000);
  return (
    <Page
      title="Benchmark runs"
      description="Track queued, active and completed evaluations."
      action={
        <Link className="primary" to="/configure">
          New benchmark
        </Link>
      }
    >
      <Card title="Run history">
        <Load query={q}>{(rows) => <RunTable rows={rows} />}</Load>
      </Card>
    </Page>
  );
}
export function RunDetail() {
  const { id } = useParams(),
    r = useData("/runs/" + id, 3000),
    tasks = useData("/runs/" + id + "/executions", 3000),
    scores = useData("/runs/" + id + "/results", 3000),
    { act } = useWorkspace();
  return (
    <Page
      title="Execution monitor"
      description={r.data?.dataset + " · " + (r.data?.model || "Loading")}
      action={
        <Link className="secondary" to={"/results/" + id}>
          Evaluation results
        </Link>
      }
    >
      <Card title="Run status">
        <Load query={r}>
          {(run) => (
            <div className="actions">
              <Status>{run.status}</Status>
              <Status>{run.provider}</Status>
              <span>
                {scores.data?.length || 0} of {tasks.data?.length || 0} scored
              </span>
              {["queued", "running"].includes(run.status) && (
                <button
                  onClick={() =>
                    confirm("Cancel this benchmark?") &&
                    act(
                      () => api.post("/runs/" + id + "/cancel"),
                      "Cancellation requested",
                    )
                  }
                >
                  Cancel benchmark
                </button>
              )}
            </div>
          )}
        </Load>
      </Card>
      <Card title="Task executions">
        <Load query={tasks}>
          {(rows) => (
            <Table
              rows={rows}
              columns={[
                ["Task", (x) => x.title],
                ["Status", (x) => <Status>{x.status}</Status>],
                ["Error", (x) => x.error || "—"],
                ["Trace", (x) => <Link to={"/replay/" + x.id}>Inspect →</Link>],
              ]}
            />
          )}
        </Load>
      </Card>
    </Page>
  );
}
export function Results() {
  const { id } = useParams(),
    q = useData("/runs/" + id + "/results", 3000),
    { act } = useWorkspace();
  return (
    <Page
      title="Evaluation results"
      description="Raw measurements and normalized scores for each execution."
      action={
        <button
          onClick={() =>
            act(
              () => download("/reports?kind=execution&format=csv&run_id=" + id),
              "Report exported",
            )
          }
        >
          Export CSV
        </button>
      }
    >
      <Card title="Measured outcomes">
        <Load query={q}>
          {(rows) => (
            <Table
              rows={rows}
              columns={[
                [
                  "Task",
                  (r) => (
                    <Link to={"/replay/" + r.execution_id}>{r.title}</Link>
                  ),
                ],
                ["Success", (r) => String(r.success)],
                ["Score", (r) => fmt(r.overall)],
                ["Latency", (r) => fmt(r.latency_ms) + " ms"],
                ["Steps", (r) => r.steps],
                ["Tokens", (r) => r.input_tokens + r.output_tokens],
                ["Reward", (r) => fmt(r.average_reward)],
              ]}
            />
          )}
        </Load>
      </Card>
    </Page>
  );
}
export function Replay() {
  const { id } = useParams(),
    q = useData("/executions/" + id + "/trace"),
    peers = useData("/executions/" + id + "/peers"),
    [peer, setPeer] = useState(""),
    comparison = useData(peer ? "/executions/" + peer + "/trace" : null),
    { act } = useWorkspace(),
    [step, set] = useState(0);
  return (
    <Page
      title="Execution replay"
      description="Inspect the observation, tool response and state at each step."
    >
      <Load query={q}>
        {(d) => (
          <>
            <Card title={d.task.title}>
              <p>{d.task.instructions}</p>
              <button
                onClick={() =>
                  act(
                    () =>
                      api.post("/reviews", {
                        task_id: d.execution.task_id,
                        execution_id: id,
                      }),
                    "Answer assigned to your annotation workspace",
                  )
                }
              >
                Review this answer
              </button>
              <details>
                <summary>Initial state and expected result</summary>
                <Json
                  value={{
                    initial: d.task.initial_environment_state,
                    expected: d.task.expected_output,
                  }}
                />
              </details>
            </Card>
            <Card title="Execution timeline">
              {d.steps.length ? (
                <>
                  <div className="tabs">
                    {d.steps.map((s, i) => (
                      <button
                        key={s.id}
                        className={i === step ? "selected" : ""}
                        onClick={() => set(i)}
                      >
                        {s.number} · {s.tool_call.name}
                      </button>
                    ))}
                  </div>
                  <Json value={d.steps[step]} />
                </>
              ) : (
                <Empty>No recorded actions.</Empty>
              )}
            </Card>
            <Card title="Step rewards">
              <Plot
                rows={d.steps.map((s) => ({
                  label: String(s.number),
                  reward: s.reward,
                }))}
                field="reward"
                type="line"
              />
            </Card>
            <Card title="Final evaluation">
              <Json
                value={{
                  final_state: d.execution.final_state,
                  error: d.execution.error,
                  ...d.evaluation,
                }}
              />
            </Card>
            <Card title="Compare executions">
              <Field label="Other attempt on the same task version">
                <select value={peer} onChange={(e) => setPeer(e.target.value)}>
                  <option value="">Choose an attempt</option>
                  {peers.data?.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.model} · {p.provider} ·{" "}
                      {p.success ? "passed" : "failed"} · {p.created_at}
                    </option>
                  ))}
                </select>
              </Field>
              {peer && (
                <Load query={comparison}>
                  {(other) => (
                    <div className="grid2">
                      {[d, other].map((t, i) => (
                        <div key={t.execution.id}>
                          <h2>{i ? "Comparison" : "Current"}</h2>
                          <Json
                            value={{
                              actions: t.steps.map((s) => s.action),
                              final: t.execution.final_state,
                              error: t.execution.error,
                              scores: t.evaluation,
                            }}
                          />
                        </div>
                      ))}
                    </div>
                  )}
                </Load>
              )}
            </Card>
          </>
        )}
      </Load>
    </Page>
  );
}
