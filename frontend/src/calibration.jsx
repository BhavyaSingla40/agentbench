import React, { useState } from "react";
import { useData, useWorkspace, api } from "./services";
import { Card, Field, Load, Table, Json } from "./ui";
export function CalibrationPanel() {
  const { act } = useWorkspace(),
    summary = useData("/calibration"),
    productivity = useData("/reviews/productivity/summary"),
    runs = useData("/runs");
  const [run, setRun] = useState(""),
    [execution, setExecution] = useState(""),
    results = useData(run ? "/runs/" + run + "/results" : null),
    trace = useData(execution ? "/executions/" + execution + "/trace" : null);
  return (
    <>
      <Card title="Contributor activity">
        <Load query={productivity}>
          {(rows) => (
            <Table
              rows={rows}
              columns={[
                ["Contributor", (r) => r.email],
                ["Status", (r) => r.status],
                ["Tasks", (r) => r.count],
              ]}
            />
          )}
        </Load>
      </Card>
      <Card title="Judge calibration">
        <Field label="Benchmark run">
          <select
            value={run}
            onChange={(e) => {
              setRun(e.target.value);
              setExecution("");
            }}
          >
            <option value="">Choose a run</option>
            {runs.data?.map((r) => (
              <option key={r.id} value={r.id}>
                {r.dataset} · {r.model} · {r.created_at}
              </option>
            ))}
          </select>
        </Field>
        <Field label="Judged answer">
          <select
            value={execution}
            onChange={(e) => setExecution(e.target.value)}
          >
            <option value="">Choose an execution</option>
            {results.data
              ?.filter((r) => r.judge)
              .map((r) => (
                <option key={r.execution_id} value={r.execution_id}>
                  {r.title}
                </option>
              ))}
          </select>
        </Field>
        {execution && trace.data?.task && (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const scores = Object.fromEntries(new FormData(e.target));
              act(async () => {
                await api.post("/calibration", {
                  execution_id: execution,
                  ...scores,
                });
                summary.refresh();
              }, "Human rating recorded");
            }}
          >
            <p>{trace.data.task.instructions}</p>
            <Json
              value={{
                expected: trace.data.task.expected_output,
                answer: trace.data.steps.at(-1)?.action.arguments?.answer,
              }}
            />
            <div className="formgrid">
              {[
                "relevance",
                "correctness",
                "completeness",
                "instruction_following",
                "clarity",
                "groundedness",
              ].map((d) => (
                <Field label={d.replaceAll("_", " ") + " (0–100)"} key={d}>
                  <input type="number" min="0" max="100" name={d} required />
                </Field>
              ))}
            </div>
            <button>Save independent rating</button>
          </form>
        )}
        <Load query={summary}>
          {(rows) => (
            <Table
              rows={rows}
              columns={[
                ["Judge revision", (r) => r.config_id],
                ["Rubric", (r) => r.rubric],
                ["Ratings", (r) => r.human_ratings],
                [
                  "Mean absolute error by dimension",
                  (r) => <Json value={r.mean_absolute_error} />,
                ],
              ]}
            />
          )}
        </Load>
      </Card>
    </>
  );
}
