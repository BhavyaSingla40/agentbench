import React, { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Database, Plus, Search, Upload } from "lucide-react";
import { api, useWorkspace, useData, download } from "./services";
import {
  Card,
  Page,
  Load,
  Table,
  Status,
  Field,
  Json,
  EnvIcon,
  pretty,
} from "./ui";
export function Models() {
  const q = useData("/models"),
    { act, user } = useWorkspace(),
    [edit, setEdit] = useState(null);
  return (
    <Page
      title="Model registry"
      description="Manage provider settings and inspect immutable configuration revisions."
      action={
        user.role === "administrator" && (
          <button
            className="primary"
            onClick={() =>
              setEdit({ provider: "gemini", temperature: 0, max_tokens: 1024 })
            }
          >
            <Plus size={16} />
            Register model
          </button>
        )
      }
    >
      {edit && (
        <Card title="Model configuration">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const v = Object.fromEntries(new FormData(e.target));
              for (const key of [
                "input_price_per_million",
                "output_price_per_million",
              ])
                if (v[key] === "") v[key] = null;
              act(async () => {
                await api.request({
                  method: edit.id ? "patch" : "post",
                  url: "/models" + (edit.id ? "/" + edit.id : ""),
                  data: { ...v, enabled: v.enabled === "true" },
                });
                setEdit(null);
                q.refresh();
              }, "Configuration saved");
            }}
          >
            <div className="formgrid">
              {[
                ["name", "Display name"],
                ["model", "Provider model ID"],
                ["temperature", "Temperature"],
                ["max_tokens", "Maximum output tokens"],
              ].map(([k, l]) => (
                <Field key={k} label={l}>
                  <input name={k} defaultValue={edit[k]} required />
                </Field>
              ))}
              <Field label="Provider">
                <select name="provider" defaultValue={edit.provider}>
                  <option>gemini</option>
                  <option>mock</option>
                </select>
              </Field>
              <Field label="Enabled">
                <select
                  name="enabled"
                  defaultValue={String(edit.enabled ?? true)}
                >
                  <option>true</option>
                  <option>false</option>
                </select>
              </Field>
              {["input", "output"].map((direction) => (
                <Field
                  key={direction}
                  label={direction + " price (USD per million tokens)"}
                >
                  <input
                    type="number"
                    min="0"
                    step="any"
                    name={direction + "_price_per_million"}
                    defaultValue={edit[direction + "_price_per_million"] ?? ""}
                  />
                </Field>
              ))}
            </div>
            <Field label="System prompt">
              <textarea
                name="system_prompt"
                defaultValue={edit.system_prompt}
              />
            </Field>
            <button className="primary">Save configuration</button>{" "}
            <button type="button" onClick={() => setEdit(null)}>
              Cancel
            </button>
          </form>
        </Card>
      )}
      <Card title="Registered configurations">
        <Load query={q}>
          {(rows) => (
            <Table
              rows={rows}
              columns={[
                ["Model", (r) => <b>{r.name}</b>],
                ["Provider", (r) => <Status>{r.provider}</Status>],
                ["Model ID", (r) => r.model],
                ["Temperature", (r) => r.temperature],
                [
                  "Availability",
                  (r) => <Status>{r.enabled ? "enabled" : "disabled"}</Status>,
                ],
                [
                  "Actions",
                  (r) => (
                    <>
                      <button
                        onClick={() =>
                          act(async () => {
                            const { data } = await api.post(
                              "/models/" + r.id + "/test",
                            );
                            if (!data.connected)
                              throw Error("Unexpected provider response");
                          }, "Provider connected")
                        }
                      >
                        Test connection
                      </button>{" "}
                      {user.role === "administrator" && (
                        <button onClick={() => setEdit(r)}>Edit</button>
                      )}
                    </>
                  ),
                ],
              ]}
            />
          )}
        </Load>
      </Card>
    </Page>
  );
}
export function Datasets() {
  const [q, set] = useState(""),
    data = useData("/datasets?q=" + encodeURIComponent(q));
  return (
    <Page
      title="Dataset explorer"
      description="Browse benchmark collections and inspect their version history."
      action={
        <Link to="/datasets/new" className="primary">
          <Plus size={16} />
          Create dataset
        </Link>
      }
    >
      <Card
        title="Collections"
        action={
          <label className="search">
            <Search size={15} />
            <input
              aria-label="Search datasets"
              placeholder="Search datasets"
              value={q}
              onChange={(e) => set(e.target.value)}
            />
          </label>
        }
      >
        <Load query={data}>
          {(rows) => (
            <Table
              rows={rows}
              columns={[
                [
                  "Dataset",
                  (r) => (
                    <Link to={"/datasets/" + r.id}>
                      <Database size={15} /> {r.name}
                    </Link>
                  ),
                ],
                ["Source", (r) => r.source],
                ["Version", (r) => "v" + r.latest.number],
                ["Tasks", (r) => r.latest.quality.valid_rows],
                ["Development", (r) => r.latest.quality.development],
                ["Evaluation", (r) => r.latest.quality.evaluation],
              ]}
            />
          )}
        </Load>
      </Card>
    </Page>
  );
}
export function NewDataset() {
  const { act, user } = useWorkspace(),
    nav = useNavigate(),
    [mode, set] = useState("Upload"),
    models = useData("/models");
  return (
    <Page
      title="Create dataset"
      description="Import a task collection or generate synthetic examples for review."
    >
      <Card title="Dataset source">
        <div className="tabs">
          {[
            "Upload",
            "Manual",
            ...(user.role === "administrator" ? ["Gemini"] : []),
          ].map((m) => (
            <button
              key={m}
              className={mode === m ? "selected" : ""}
              onClick={() => set(m)}
            >
              {m}
            </button>
          ))}
        </div>
        <form
          key={mode}
          onSubmit={(e) => {
            e.preventDefault();
            const fd = new FormData(e.target);
            act(async () => {
              let res;
              if (mode === "Upload")
                res = await api.post("/datasets/upload", fd);
              else if (mode === "Manual")
                res = await api.post("/datasets", {
                  name: fd.get("name"),
                  tasks: JSON.parse(fd.get("tasks")),
                });
              else
                res = await api.post(
                  "/datasets/generate",
                  Object.fromEntries(fd),
                );
              nav("/datasets/" + res.data.id);
            }, "Dataset created");
          }}
        >
          <Field label="Dataset name">
            <input required minLength="2" name="name" />
          </Field>
          {mode === "Upload" ? (
            <Field label="JSON or CSV file · up to 2 MB">
              <input name="file" type="file" accept=".json,.csv" required />
            </Field>
          ) : mode === "Manual" ? (
            <Field label="Task array (JSON)">
              <textarea name="tasks" rows="12" required />
            </Field>
          ) : (
            <>
              <Field label="Gemini configuration">
                <select name="model_id" required>
                  {models.data
                    ?.filter((m) => m.enabled && m.provider === "gemini")
                    .map((m) => (
                      <option key={m.id} value={m.id}>
                        {m.name}
                      </option>
                    ))}
                </select>
              </Field>
              <Field label="Environment">
                <DomainSelect />
              </Field>
            </>
          )}
          <button className="primary">Create dataset</button>
        </form>
      </Card>
    </Page>
  );
}
export function DomainSelect() {
  return (
    <select name="domain">
      {[
        "software_engineering",
        "ecommerce",
        "data_analytics",
        "healthcare",
      ].map((d) => (
        <option value={d} key={d}>
          {pretty(d)}
        </option>
      ))}
    </select>
  );
}
export function DatasetDetail() {
  const { id } = useParams(),
    versions = useData("/datasets/" + id + "/versions"),
    [vid, select] = useState(""),
    [validation, set] = useState(null),
    v = vid || versions.data?.[0]?.id,
    q = useData(v ? "/tasks?version_id=" + v : null),
    { act, user } = useWorkspace(),
    nav = useNavigate();
  return (
    <Page
      title="Dataset quality"
      description="Inspect an immutable version and its development and evaluation splits."
      action={
        <Link className="primary" to={"/builder?dataset=" + id}>
          Add task
        </Link>
      }
    >
      <Card
        title="Version report"
        action={
          <select
            aria-label="Dataset version"
            value={v || ""}
            onChange={(e) => {
              select(e.target.value);
              set(null);
            }}
          >
            {versions.data?.map((v) => (
              <option key={v.id} value={v.id}>
                Version {v.number}
              </option>
            ))}
          </select>
        }
      >
        <Load query={versions}>
          {(vs) => (
            <>
              <Json value={validation || vs.find((x) => x.id === v)?.quality} />
              <div className="actions">
                <button
                  onClick={() =>
                    act(
                      async () =>
                        set(
                          (await api.post("/datasets/" + id + "/validate"))
                            .data,
                        ),
                      "Latest version validated",
                    )
                  }
                >
                  Validate latest
                </button>
                <button
                  onClick={() =>
                    act(
                      () =>
                        download(
                          "/datasets/" +
                            id +
                            "/export?approved=true&version_id=" +
                            v,
                        ),
                      "Approved tasks exported",
                    )
                  }
                >
                  Export approved
                </button>
                {["csv", "json"].map((f) => (
                  <button
                    key={f}
                    onClick={() =>
                      act(
                        () =>
                          download(
                            "/datasets/" +
                              id +
                              "/export?version_id=" +
                              v +
                              "&format=" +
                              f,
                          ),
                        "Export ready",
                      )
                    }
                  >
                    Export {f.toUpperCase()}
                  </button>
                ))}
              </div>
            </>
          )}
        </Load>
      </Card>
      {user.role === "administrator" && (
        <details className="card">
          <summary>Manage collection</summary>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const name = new FormData(e.target).get("name");
              act(
                () => api.patch("/datasets/" + id, null, { params: { name } }),
                "Collection renamed",
              );
            }}
          >
            <Field label="New collection name">
              <input name="name" minLength="2" maxLength="100" required />
            </Field>
            <button>Rename collection</button>
          </form>
          <button
            onClick={() =>
              confirm(
                "Archive this collection and keep its historical runs?",
              ) &&
              act(async () => {
                await api.delete("/datasets/" + id);
                nav("/datasets");
              }, "Collection archived")
            }
          >
            Archive collection
          </button>
        </details>
      )}
      <Card title="Benchmark tasks">
        <Load query={q}>
          {(rows) => (
            <Table
              rows={rows}
              columns={[
                [
                  "Task",
                  (r) => (
                    <Link to={"/builder?dataset=" + id + "&task=" + r.id}>
                      {r.spec.title}
                    </Link>
                  ),
                ],
                ["Difficulty", (r) => <Status>{r.spec.difficulty}</Status>],
                ["Split", (r) => r.split],
                ["Steps", (r) => r.spec.max_steps],
              ]}
            />
          )}
        </Load>
      </Card>
    </Page>
  );
}
export function Builder() {
  const params = new URLSearchParams(location.search),
    ds = params.get("dataset"),
    id = params.get("task"),
    q = useData(id ? "/tasks/" + id : "/tasks?limit=1"),
    datasets = useData("/datasets"),
    { act, user } = useWorkspace(),
    nav = useNavigate();
  return (
    <Page
      title="Benchmark task builder"
      description="Define the task contract, permitted tools and expected result. Saving creates a dataset version."
    >
      <Card title="Task specification">
        <Load query={q}>
          {(data) => (
            <form
              onSubmit={(e) => {
                e.preventDefault();
                const fd = new FormData(e.target);
                act(async () => {
                  let spec = JSON.parse(fd.get("spec"));
                  await api.request({
                    method: id ? "patch" : "post",
                    url: id
                      ? "/tasks/" + id
                      : "/tasks?dataset_id=" + fd.get("dataset"),
                    data: spec,
                  });
                  nav("/datasets/" + fd.get("dataset"));
                }, "Version saved");
              }}
            >
              <Field label="Dataset">
                <select name="dataset" defaultValue={ds || undefined} required>
                  {datasets.data
                    ?.filter((d) => !id || d.id === ds)
                    .map((d) => (
                      <option key={d.id} value={d.id}>
                        {d.name}
                      </option>
                    ))}
                </select>
              </Field>
              <Field label="Task definition (JSON)">
                <textarea
                  rows="20"
                  className="code"
                  required
                  name="spec"
                  defaultValue={JSON.stringify(
                    id
                      ? data.spec
                      : { ...data[0]?.spec, task_id: "", title: "" },
                    null,
                    2,
                  )}
                />
              </Field>
              <button className="primary">Save task</button>
              {id && user.role === "administrator" && (
                <button
                  type="button"
                  onClick={() =>
                    confirm(
                      "Remove this task from the next dataset version?",
                    ) &&
                    act(async () => {
                      await api.delete("/tasks/" + id);
                      nav("/datasets/" + ds);
                    }, "Task removed from latest version")
                  }
                >
                  Remove task
                </button>
              )}
            </form>
          )}
        </Load>
      </Card>
    </Page>
  );
}
export function Environments() {
  let q = useData("/environments");
  return (
    <Page
      title="Simulation environments"
      description="Inspect the action space available to benchmark tasks."
    >
      <Load query={q}>
        {(rows) => (
          <div className="grid2">
            {rows.map((e) => (
              <section className="card" key={e.id} id={e.id}>
                <EnvIcon name={e.name} />
                <h2 className="capitalize">{pretty(e.name)}</h2>
                <div className="chips">
                  {e.tools.map((a) => (
                    <code key={a}>{a}</code>
                  ))}
                </div>
                <Link className="jump" to={"/configure?domain=" + e.name}>
                  Configure benchmark →
                </Link>
              </section>
            ))}
          </div>
        )}
      </Load>
    </Page>
  );
}
