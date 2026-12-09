import React, { useState } from "react";
import { Link } from "react-router-dom";
import { CalibrationPanel } from "./calibration";
import { api, download, useWorkspace, useData } from "./services";
import { Card, Page, Field, Json, Load, Status, Empty } from "./ui";
export function Reviews({ reviewer = false }) {
  let q = useData("/reviews"),
    tasks = useData("/tasks?limit=1000"),
    { act, user } = useWorkspace(),
    assignees = useData(
      user.role === "contributor" ? null : "/reviews/assignees",
    );
  const post = (path, data) =>
    act(async () => {
      await api.post(path, data);
      q.refresh();
    }, "Workspace updated");
  return (
    <Page
      title={reviewer ? "Reviewer dashboard" : "Annotation workspace"}
      description="Track assignments, review expected answers and record feedback."
    >
      {!reviewer && (
        <Card title="Create assignment">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const data = Object.fromEntries(new FormData(e.target));
              if (!data.assignee_id) delete data.assignee_id;
              post("/reviews", data);
            }}
          >
            <Field label="Benchmark task">
              <select required name="task_id">
                {tasks.data?.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.spec.title}
                  </option>
                ))}
              </select>
            </Field>
            {user.role !== "contributor" && (
              <Field label="Contributor">
                <select name="assignee_id">
                  <option value="">Myself</option>
                  {assignees.data?.map((a) => (
                    <option key={a.id} value={a.id}>
                      {a.email}
                    </option>
                  ))}
                </select>
              </Field>
            )}
            <button className="primary">Create assignment</button>
          </form>
        </Card>
      )}
      {reviewer && user.role !== "contributor" && <CalibrationPanel />}
      <Load query={q}>
        {(rows) =>
          rows.length ? (
            rows.map((r) => (
              <Card
                key={r.id}
                title={r.title}
                action={<Status>{r.status}</Status>}
              >
                <p>{r.assignee}</p>
                {r.submission.execution_id && (
                  <Link to={"/replay/" + r.submission.execution_id}>
                    Inspect answer and trace
                  </Link>
                )}
                <details>
                  <summary>Submission and audit history</summary>
                  <Json
                    value={{
                      submission: r.submission,
                      annotations: r.annotations,
                      audit: r.audit,
                    }}
                  />
                </details>
                {r.assignee_id === user.id &&
                  ["draft", "rejected"].includes(r.status) && (
                    <form
                      onSubmit={(e) => {
                        e.preventDefault();
                        let fd = new FormData(e.target);
                        act(async () => {
                          await api.post("/reviews/" + r.id + "/submit", {
                            expected_output: JSON.parse(fd.get("expected")),
                            rubric: fd.get("rubric"),
                          });
                          q.refresh();
                        }, "Submitted for review");
                      }}
                    >
                      <Field label="Expected output (JSON)">
                        <input required name="expected" />
                      </Field>
                      <Field label="Evaluation rubric">
                        <textarea name="rubric" required />
                      </Field>
                      <button>Submit for review</button>
                    </form>
                  )}
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    post("/annotations", {
                      ...Object.fromEntries(new FormData(e.target)),
                      review_id: r.id,
                    });
                  }}
                >
                  <Field label="Review feedback">
                    <input required name="text" />
                  </Field>
                  <Field label="Task quality (0–100)">
                    <input
                      required
                      type="number"
                      name="quality"
                      min="0"
                      max="100"
                    />
                  </Field>
                  <button>Save annotation</button>
                </form>
                {reviewer && user.role !== "contributor" && (
                  <div className="actions">
                    {(
                      {
                        submitted: ["claim"],
                        under_review: ["approve", "reject"],
                        approved: ["publish"],
                      }[r.status] || []
                    ).map((s) => (
                      <button
                        key={s}
                        onClick={() => post("/reviews/" + r.id + "/" + s)}
                      >
                        {s}
                      </button>
                    ))}
                  </div>
                )}
              </Card>
            ))
          ) : (
            <Empty>No review assignments yet.</Empty>
          )
        }
      </Load>
    </Page>
  );
}
export function Reports() {
  let [kind, set] = useState("execution"),
    runs = useData("/runs"),
    models = useData("/models"),
    cohorts = useData("/analytics/leaderboard"),
    { act } = useWorkspace();
  return (
    <Page
      title="Reports & exports"
      description="Download measured outcomes with their model settings, dataset version and scoring methodology."
    >
      <Card title="Generate report">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const search = new URLSearchParams(new FormData(e.target));
            act(() => download("/reports?" + search), "Report exported");
          }}
        >
          <Field label="Report type">
            <select
              name="kind"
              value={kind}
              onChange={(e) => set(e.target.value)}
            >
              {["execution", "model", "comparison", "failures", "quality"].map(
                (x) => (
                  <option key={x}>{x}</option>
                ),
              )}
            </select>
          </Field>
          {kind === "execution" && (
            <Field label="Benchmark run">
              <select required name="run_id">
                {runs.data?.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.dataset} · {r.model} · {r.created_at}
                  </option>
                ))}
              </select>
            </Field>
          )}
          {kind === "model" && (
            <Field label="Configuration">
              <select required name="config_id">
                {models.data?.map((m) => (
                  <option value={m.config_id} key={m.id}>
                    {m.name}
                  </option>
                ))}
              </select>
            </Field>
          )}
          {kind === "comparison" && (
            <Field label="Comparison cohort">
              <select required name="cohort">
                {[...new Set(cohorts.data?.map((r) => r.cohort))].map((c) => (
                  <option key={c}>{c}</option>
                ))}
              </select>
            </Field>
          )}
          <Field label="Format">
            <select name="format">
              <option>csv</option>
              <option>json</option>
            </select>
          </Field>
          <button className="primary">Download report</button>
        </form>
      </Card>
    </Page>
  );
}
