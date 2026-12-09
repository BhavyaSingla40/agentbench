import React from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  ArrowUpRight,
  Blocks,
  ChartNoAxesCombined,
  Database,
  FileText,
  HeartPulse,
  ShoppingBag,
  Terminal,
  Layers3,
} from "lucide-react";
export const domainIcons = {
  software_engineering: Terminal,
  ecommerce: ShoppingBag,
  data_analytics: ChartNoAxesCombined,
  healthcare: HeartPulse,
};
export const pretty = (s) => s?.replaceAll("_", " ");
export function Logo() {
  return (
    <span className="logo">
      <i>
        <Layers3 size={21} />
      </i>
      AgentBench
    </span>
  );
}
export function Page({ title, description, action, children }) {
  return (
    <>
      <header className="pagehead">
        <div>
          <h1>{title}</h1>
          {description && <p>{description}</p>}
        </div>
        {action}
      </header>
      {children}
    </>
  );
}
export function Card({ title, children, action }) {
  return (
    <section className="card">
      {title && (
        <header className="cardhead">
          <h2>{title}</h2>
          {action}
        </header>
      )}
      {children}
    </section>
  );
}
export function Status({ children }) {
  return (
    <span className={"status " + String(children).toLowerCase()}>
      {pretty(String(children))}
    </span>
  );
}
export function Load({ query, children }) {
  if (query.error)
    return (
      <div role="alert" className="empty">
        {query.error} <button onClick={query.refresh}>Retry</button>
      </div>
    );
  if (query.loading || query.data === undefined)
    return <div className="skeleton" aria-label="Loading" />;
  return children(query.data);
}
export function Empty({ children }) {
  return (
    <div className="empty">
      <Activity size={20} />
      <span>{children}</span>
    </div>
  );
}
export function Table({ columns, rows }) {
  return !rows.length ? (
    <Empty>No matching records.</Empty>
  ) : (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            {columns.map(([label]) => (
              <th key={label}>{label}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={r.id || r.execution_id || i}>
              {columns.map(([k, render]) => (
                <td key={k}>{render(r)}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
export function Field({ label, children }) {
  const labelId = React.useId();
  return (
    <label className="field">
      <span id={labelId}>{label}</span>
      {React.isValidElement(children)
        ? React.cloneElement(children, { "aria-labelledby": labelId })
        : children}
    </label>
  );
}
export function Json({ value }) {
  return <pre>{JSON.stringify(value, null, 2)}</pre>;
}
export function Jump({ to, children }) {
  return (
    <Link className="jump" to={to}>
      {children}
      <ArrowUpRight size={15} />
    </Link>
  );
}
export function EnvIcon({ name }) {
  let Icon = domainIcons[name] || Blocks;
  return (
    <span className={"envicon " + name}>
      <Icon size={20} />
    </span>
  );
}
export const quickLinks = [
  [Database, "Datasets", "/datasets"],
  [Blocks, "Environments", "/environments"],
  [FileText, "Reports", "/reports"],
];
