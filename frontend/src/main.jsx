import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  BrowserRouter as Router,
  Routes,
  Route,
  Link,
  NavLink,
  Navigate,
  Outlet,
  useLocation,
  useNavigate,
} from "react-router-dom";
import {
  Activity,
  ArrowRight,
  BookOpen,
  Boxes,
  CheckCheck,
  ChevronRight,
  CircleDot,
  ClipboardCheck,
  Code2,
  Database,
  FileBarChart2,
  FlaskConical,
  Gauge,
  GitCompareArrows,
  Layers,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  Network,
  PanelLeft,
  Plus,
  Settings,
  SlidersHorizontal,
  SquarePen,
  Sun,
  Trophy,
  X,
} from "lucide-react";
import { Workspace, api, useData, useWorkspace, errorText } from "./services";
import { Page, Card, Logo, Field, Load, Json } from "./ui";
import { Dashboard, Leaderboard } from "./dashboard";
import {
  Models,
  Datasets,
  DatasetDetail,
  NewDataset,
  Builder,
  Environments,
} from "./catalog";
import { Configure, Runs, RunDetail, Results, Replay } from "./execution";
import { Reviews, Reports } from "./workspace";
import "./style.css";
const nav = [
  [
    "Workspace",
    [
      ["/dashboard", "Overview", LayoutDashboard],
      ["/runs", "Benchmark runs", FlaskConical],
      ["/leaderboard", "Leaderboard", Trophy],
      ["/compare", "Comparison", GitCompareArrows],
    ],
  ],
  [
    "Resources",
    [
      ["/models", "Model registry", Boxes],
      ["/datasets", "Dataset explorer", Database],
      ["/builder", "Task builder", SquarePen],
      ["/environments", "Environments", Network],
    ],
  ],
  [
    "Evaluation",
    [
      ["/annotations", "Annotations", ClipboardCheck],
      ["/reviews", "Review queue", CheckCheck],
      ["/reports", "Reports", FileBarChart2],
    ],
  ],
];
function App() {
  const [user, setUser] = useState(null),
    [loaded, setLoaded] = useState(false),
    [notice, setNotice] = useState(""),
    [theme, setTheme] = useState(localStorage.getItem("theme") || "light");
  useEffect(() => {
    if (sessionStorage.getItem("token"))
      api
        .get("/auth/me")
        .then((r) => setUser(r.data))
        .catch(() => sessionStorage.removeItem("token"))
        .finally(() => setLoaded(true));
    else setLoaded(true);
  }, []);
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem("theme", theme);
  }, [theme]);
  useEffect(() => {
    if (notice) {
      const t = setTimeout(() => setNotice(""), 5500);
      return () => clearTimeout(t);
    }
  }, [notice]);
  async function act(fn, msg) {
    try {
      await fn();
      setNotice(msg);
    } catch (e) {
      setNotice(errorText(e));
    }
  }
  return (
    <Workspace.Provider value={{ user, setUser, act, theme, setTheme }}>
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/login" element={<Auth />} />
        <Route path="/register" element={<Auth register />} />
        <Route
          element={
            !loaded ? (
              <div className="skeleton" />
            ) : user ? (
              <Layout />
            ) : (
              <Navigate replace to="/login" />
            )
          }
        >
          {[
            ["dashboard", <Dashboard />],
            ["models", <Models />],
            ["datasets", <Datasets />],
            ["datasets/new", <NewDataset />],
            ["datasets/:id", <DatasetDetail />],
            ["builder", <Builder />],
            ["environments", <Environments />],
            ["configure", <Configure />],
            ["runs", <Runs />],
            ["runs/:id", <RunDetail />],
            ["results/:id", <Results />],
            ["replay/:id", <Replay />],
            ["leaderboard", <Leaderboard />],
            ["compare", <Leaderboard compare />],
            ["annotations", <Reviews />],
            ["reviews", <Reviews reviewer />],
            ["reports", <Reports />],
            ["settings", <Preferences />],
            ["api-docs", <ApiDocs />],
          ].map(([path, element]) => (
            <Route key={path} path={path} element={element} />
          ))}
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
      {notice && (
        <div role="status" className="toast">
          {notice}
          <button
            aria-label="Dismiss notification"
            onClick={() => setNotice("")}
          >
            <X size={14} />
          </button>
        </div>
      )}
    </Workspace.Provider>
  );
}
function Layout() {
  let { user, theme, setTheme, setUser } = useWorkspace(),
    [open, setOpen] = useState(false),
    loc = useLocation();
  useEffect(() => setOpen(false), [loc.pathname]);
  return (
    <div className="shell">
      <aside className={open ? "open" : ""}>
        <Link to="/dashboard">
          <Logo />
        </Link>
        <div className="workspace-name">
          <span className="avatar">AB</span>
          <span>
            Benchmark workspace<small>Shared workspace</small>
          </span>
        </div>
        <nav>
          {nav.map(([name, links]) => (
            <section key={name}>
              <h3>{name}</h3>
              {links.map(([path, label, I]) => (
                <NavLink key={path} to={path}>
                  <I size={17} />
                  {label}
                </NavLink>
              ))}
            </section>
          ))}
        </nav>
        <div className="sidebottom">
          <NavLink to="/api-docs">
            <BookOpen size={16} />
            API documentation
          </NavLink>
          <NavLink to="/settings">
            <Settings size={16} />
            Settings
          </NavLink>
          <div className="profile">
            <span className="avatar">
              {user.email.slice(0, 2).toUpperCase()}
            </span>
            <span>
              {user.email}
              <small>{user.role}</small>
            </span>
            <button
              title="Sign out"
              onClick={() => {
                sessionStorage.removeItem("token");
                setUser(null);
              }}
            >
              <LogOut size={15} />
            </button>
          </div>
        </div>
      </aside>
      {open && (
        <button
          className="scrim"
          aria-label="Close navigation"
          onClick={() => setOpen(false)}
        />
      )}
      <main>
        <div className="topbar">
          <button
            className="mobile"
            aria-label="Open navigation"
            onClick={() => setOpen(true)}
          >
            <Menu size={20} />
          </button>
          <PanelLeft size={16} /> Workspace <ChevronRight size={13} />
          <b>{loc.pathname.split("/")[1].replaceAll("-", " ")}</b>
          <button
            className="theme"
            aria-label="Switch theme"
            onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
          >
            {theme === "dark" ? <Sun size={17} /> : <Moon size={17} />}
          </button>
        </div>
        <div className="content">
          <Outlet />
        </div>
      </main>
    </div>
  );
}
function Landing() {
  const { user } = useWorkspace();
  return (
    <div className="landing">
      <header>
        <Logo />
        <Link to={user ? "/dashboard" : "/login"}>
          Open workspace <ArrowRight size={16} />
        </Link>
      </header>
      <div className="hero">
        <div className="heroicon">
          <FlaskConical size={30} />
        </div>
        <h1>
          Benchmark agents in
          <br />
          <em>realistic workflows.</em>
        </h1>
        <p>
          Run agents against versioned tasks, inspect every tool call, and
          compare model configurations across four simulated environments.
        </p>
        <div className="actions">
          <Link className="primary" to={user ? "/dashboard" : "/register"}>
            Enter workspace <ArrowRight size={16} />
          </Link>
          <Link className="secondary" to="/login">
            Sign in
          </Link>
        </div>
      </div>
      <div className="flow">
        {[
          [Database, "Versioned dataset"],
          [Network, "Environment"],
          [Activity, "Execution trace"],
          [Gauge, "Evaluation"],
        ].map(([I, n]) => (
          <div key={n}>
            <I />
            <span>{n}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
function Auth({ register = false }) {
  let { setUser, act } = useWorkspace(),
    navigate = useNavigate(),
    [busy, set] = useState(false);
  return (
    <div className="auth">
      <Link to="/">
        <Logo />
      </Link>
      <Card title={register ? "Create your account" : "Sign in to AgentBench"}>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const d = Object.fromEntries(new FormData(e.target));
            set(true);
            act(async () => {
              const { data } = await api.post(
                "/auth/" + (register ? "register" : "login"),
                d,
              );
              sessionStorage.setItem("token", data.access_token);
              setUser(data.user);
              navigate("/dashboard");
            }, "Signed in").finally(() => set(false));
          }}
        >
          <Field label="Email address">
            <input type="email" name="email" autoComplete="email" required />
          </Field>
          <Field label="Password">
            <input
              type="password"
              name="password"
              autoComplete={register ? "new-password" : "current-password"}
              minLength="10"
              required
            />
          </Field>
          <button className="primary" disabled={busy}>
            {busy ? "Signing in…" : register ? "Create account" : "Sign in"}
          </button>
        </form>
        <Link className="jump" to={register ? "/login" : "/register"}>
          {register ? "Already registered? Sign in" : "Create an account"}
        </Link>
      </Card>
    </div>
  );
}
function Preferences() {
  let { theme, setTheme } = useWorkspace(),
    q = useData("/auth/me");
  return (
    <Page title="Settings">
      <Card title="Workspace profile">
        <Load query={q}>
          {(u) => (
            <p>
              {u.email} · {u.role}
            </p>
          )}
        </Load>
        <Field label="Appearance">
          <select value={theme} onChange={(e) => setTheme(e.target.value)}>
            <option>light</option>
            <option>dark</option>
          </select>
        </Field>
      </Card>
    </Page>
  );
}
function ApiDocs() {
  return (
    <Page
      title="API documentation"
      description="Inspect request schemas and try authenticated endpoints in Swagger UI."
    >
      <a className="primary" href="/docs" target="_blank" rel="noreferrer">
        Open Swagger UI <ArrowRight size={16} />
      </a>
      <iframe title="Interactive API documentation" src="/docs" />
    </Page>
  );
}
createRoot(document.getElementById("root")).render(
  <Router>
    <App />
  </Router>,
);
