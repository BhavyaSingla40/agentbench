import React, { useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  ArrowRight,
  ArrowUpRight,
  Box,
  CheckCheck,
  Clock3,
  Database,
  FlaskConical,
  Play,
  Plus,
  Target,
  Zap,
} from "lucide-react";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  LineChart,
  Line,
  RadarChart,
  Radar,
  PolarGrid,
  PolarAngleAxis,
} from "recharts";
import { fmt, useData } from "./services";
import {
  Page,
  Card,
  Table,
  Status,
  Load,
  Empty,
  Jump,
  EnvIcon,
  pretty,
} from "./ui";
export function Plot({ rows, field = "accuracy", type = "bar", unit = "" }) {
  if (!rows.length)
    return <Empty>Charts appear after a measured execution.</Empty>;
  let Chart = type === "line" ? LineChart : BarChart;
  return (
    <ResponsiveContainer width="100%" height={200}>
      <Chart data={rows} margin={{ left: -16, right: 15, top: 10 }}>
        <CartesianGrid
          vertical={false}
          strokeDasharray="3 4"
          stroke="#dce2df"
        />
        <XAxis
          dataKey="label"
          tickFormatter={pretty}
          tick={{ fontSize: 11, fill: "#77847b" }}
        />
        <YAxis tick={{ fontSize: 10, fill: "#77847b" }} unit={unit} />
        <Tooltip />
        {type === "line" ? (
          <Line
            type="monotone"
            dataKey={field}
            stroke="#12946a"
            strokeWidth={3}
          />
        ) : (
          <Bar
            dataKey={field}
            fill="#25936e"
            radius={[5, 5, 0, 0]}
            maxBarSize={46}
          />
        )}
      </Chart>
    </ResponsiveContainer>
  );
}
export function RunTable({ rows }) {
  return (
    <Table
      rows={rows}
      columns={[
        [
          "Benchmark",
          (r) => (
            <Link to={"/runs/" + r.id}>
              <b>{r.dataset}</b>
            </Link>
          ),
        ],
        [
          "Configuration",
          (r) => (
            <>
              {r.model} <Status>{r.provider}</Status>
            </>
          ),
        ],
        ["Version", (r) => "v" + r.version],
        ["Status", (r) => <Status>{r.status}</Status>],
        ["Created", (r) => new Date(r.created_at).toLocaleString()],
      ]}
    />
  );
}
export function Dashboard() {
  let overview = useData("/analytics/overview", 10000),
    runs = useData("/runs?limit=6", 10000),
    envs = useData("/environments");
  let [field, setField] = useState("accuracy");
  return (
    <Page
      title="Evaluation overview"
      description="Monitor benchmark activity and inspect agent performance."
      action={
        <Link className="primary" to="/configure">
          <Plus size={16} />
          New benchmark
        </Link>
      }
    >
      <Load query={overview}>
        {(d) => (
          <>
            <div className="stats">
              {[
                [FlaskConical, "Benchmark tasks", d.tasks],
                [Database, "Datasets", d.datasets],
                [Box, "Registered models", d.models],
                [CheckCheck, "Completed runs", d.completed_runs],
              ].map(([Icon, label, value]) => (
                <div className="stat" key={label}>
                  <div>
                    <span>{label}</span>
                    <Icon size={17} />
                  </div>
                  <strong>{fmt(value, 0)}</strong>
                </div>
              ))}
            </div>
            <div className="cols">
              <Card
                title="Performance trends"
                action={
                  <select
                    aria-label="Trend metric"
                    value={field}
                    onChange={(e) => setField(e.target.value)}
                  >
                    <option value="accuracy">Exact match %</option>
                    <option value="success_rate">Task success %</option>
                    <option value="tokens">Tokens</option>
                    <option value="latency_ms">Latency (ms)</option>
                  </select>
                }
              >
                <Plot rows={d.series.executed_at} field={field} type="line" />
              </Card>
              <Card title="Execution metrics">
                {[
                  [Target, "Exact match", fmt(d.accuracy), "%"],
                  [Activity, "Success rate", fmt(d.success_rate), "%"],
                  [Clock3, "Mean latency", fmt(d.latency_ms), " ms"],
                  [Zap, "Total tokens", fmt(d.tokens), ""],
                  [
                    Box,
                    "Estimated cost",
                    d.cost_usd == null ? "Unpriced" : "$" + fmt(d.cost_usd, 6),
                    "",
                  ],
                  [FlaskConical, "Failed tasks", d.failed, ""],
                ].map(([Icon, k, v, s]) => (
                  <div key={k} className="metric">
                    <Icon size={15} />
                    <span>{k}</span>
                    <b>
                      {v}
                      {v === "—" ? "" : s}
                    </b>
                  </div>
                ))}
              </Card>
            </div>
          </>
        )}
      </Load>
      <Card title="Recent benchmarks" action={<Jump to="/runs">All runs</Jump>}>
        <Load query={runs}>{(rows) => <RunTable rows={rows} />}</Load>
      </Card>
      {overview.data?.samples > 0 && (
        <details className="card">
          <summary>Performance breakdown</summary>
          <div className="grid2">
            <Card title="Success by domain">
              <Plot
                rows={overview.data.series.domain}
                field="success_rate"
                unit="%"
              />
            </Card>
            <Card title="Accuracy by difficulty">
              <Plot rows={overview.data.series.difficulty} unit="%" />
            </Card>
            <Card title="Execution outcomes">
              <Plot
                rows={[
                  {
                    label: "Success",
                    count: overview.data.samples - overview.data.failed,
                  },
                  { label: "Failure", count: overview.data.failed },
                ]}
                field="count"
              />
            </Card>
          </div>
        </details>
      )}
      <section>
        <div className="sectionhead">
          <h2>Simulation environments</h2>
          <Jump to="/environments">Explore</Jump>
        </div>
        <Load query={envs}>
          {(rows) => (
            <div className="envgrid">
              {rows.map((e) => (
                <Link
                  className="envtile"
                  key={e.id}
                  to={"/environments#" + e.id}
                >
                  <EnvIcon name={e.name} />
                  <b>{pretty(e.name)}</b>
                  <small>{e.tools.length} available tools</small>
                  <ArrowUpRight size={14} />
                </Link>
              ))}
            </div>
          )}
        </Load>
      </section>
    </Page>
  );
}
export function Leaderboard({ compare = false }) {
  const q = useData("/analytics/" + (compare ? "comparison" : "leaderboard"));
  return (
    <Page
      title={compare ? "Model comparison" : "Model leaderboard"}
      description="Each table shares a dataset version, task sample and evaluation configuration."
    >
      <Load query={q}>
        {(rows) => <Cohorts rows={rows} compare={compare} />}
      </Load>
    </Page>
  );
}
function Cohorts({ rows, compare }) {
  const [selected, set] = useState("");
  const keys = [...new Set(rows.map((r) => r.cohort))];
  if (!keys.length)
    return <Empty>Complete a benchmark to compare configurations.</Empty>;
  const group = rows.filter((r) => r.cohort === (selected || keys[0]));
  return (
    <>
      <label>
        Cohort{" "}
        <select
          value={selected || keys[0]}
          onChange={(e) => set(e.target.value)}
        >
          {keys.map((k) => (
            <option key={k}>{k}</option>
          ))}
        </select>
      </label>
      <Card title={group[0].dataset + " · v" + group[0].version}>
        <Table
          rows={group}
          columns={[
            [
              "Configuration",
              (r) => (
                <>
                  {r.configuration.name}{" "}
                  <Status>{r.configuration.provider}</Status>
                </>
              ),
            ],
            ...[
              "overall",
              "accuracy",
              "success_rate",
              "latency_ms",
              "reliability",
              "cost_usd",
              "samples",
            ].map((k) => [pretty(k), (r) => fmt(r[k], 3)]),
          ]}
        />
      </Card>
      {compare && (
        <>
          <Card title="Configuration scores">
            <Plot
              rows={group.map((r) => ({ ...r, label: r.configuration.name }))}
              field="overall"
            />
          </Card>
          <Card title="Mean execution latency (ms)">
            <Plot
              rows={group.map((r) => ({ ...r, label: r.configuration.name }))}
              field="latency_ms"
            />
          </Card>
          <Card title="Score components">
            <ResponsiveContainer width="100%" height={250}>
              <RadarChart
                data={Object.keys(group[0].components).map((k) => ({
                  label: pretty(k),
                  ...Object.fromEntries(
                    group.map((r) => [r.config_id, r.components[k]]),
                  ),
                }))}
              >
                <PolarGrid />
                <PolarAngleAxis dataKey="label" />
                <Tooltip />
                {group.map((r, i) => (
                  <Radar
                    key={r.config_id}
                    name={r.configuration.name}
                    dataKey={r.config_id}
                    stroke={["#15966d", "#696ac5"][i % 2]}
                    fill="#15966d"
                    fillOpacity={0.1}
                  />
                ))}
              </RadarChart>
            </ResponsiveContainer>
          </Card>
        </>
      )}
    </>
  );
}
