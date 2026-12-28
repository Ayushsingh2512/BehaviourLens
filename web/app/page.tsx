"use client";
import React, { useState, useEffect } from "react";
import {
  Activity,
  Boxes,
  Settings2,
  ShieldCheck,
  ChartSpline,
  PanelTop,
  GitBranch,
  FlaskConical,
  ScanLine,
  Clock3,
  Wallet,
  Radio,
  AlertTriangle,
  Plus,
  Play,
  ArrowUpRight,
  LogOut,
  Timer,
  Coins,
  Target,
  Network,
} from "lucide-react";
import {
  AreaChart,
  Area,
  ResponsiveContainer,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  ReferenceLine,
} from "recharts";
import { Button } from "../components/ui/button";

const pages = [
  "Overview",
  "Models",
  "Providers",
  "Fingerprint",
  "Probe suites",
  "Baselines",
  "Drift analytics",
  "Investigations",
  "Incidents",
  "Run history",
  "Benchmarks",
  "Costs & tokens",
  "Settings",
];
const icons = [
  PanelTop,
  Boxes,
  Network,
  ScanLine,
  FlaskConical,
  ShieldCheck,
  ChartSpline,
  GitBranch,
  AlertTriangle,
  Clock3,
  Target,
  Wallet,
  Settings2,
];
const address = process.env.NEXT_PUBLIC_API || "http://127.0.0.1:8000";
type Row = Record<string, any>;
const fmt = (x: number) =>
  x == null ? "—" : x.toLocaleString(undefined, { maximumFractionDigits: 3 });
const pct = (x: number) => (x == null ? "—" : (x * 100).toFixed(1) + "%");
const date = (t: number) => new Date(t * 1000).toLocaleString();
function Brand() {
  return (
    <div className="brand">
      <div className="logo">
        <Activity size={21} />
      </div>
      BehaviourLens
    </div>
  );
}
function Tag({ s }: { s: string }) {
  return (
    <span
      className={
        "tag " +
        (["Open", "CONFIRMED", "OPERATIONAL_DEGRADATION"].includes(s)
          ? "bad"
          : ["HEALTHY", "Resolved", "Ready"].includes(s)
            ? ""
            : s === "CANDIDATE"
              ? "warn"
              : "blue")
      }
    >
      {s?.replaceAll("_", " ")}
    </span>
  );
}
function Table({ cols, rows }: { cols: string[]; rows: React.ReactNode[][] }) {
  return rows.length ? (
    <div style={{ overflowX: "auto" }}>
      <table>
        <thead>
          <tr>
            {cols.map((c) => (
              <th key={c}>{c}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>
              {r.map((x, j) => (
                <td key={j}>{x}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  ) : (
    <p>No records yet.</p>
  );
}
function Stat({
  title,
  value,
  icon: Icon,
}: {
  title: string;
  value: string;
  icon: typeof Activity;
}) {
  return (
    <article>
      <div className="row">
        <p>{title}</p>
        <Icon className="push" size={17} />
      </div>
      <div className="value">{value}</div>
    </article>
  );
}
function Evidence({ data }: { data: Row }) {
  const blockEvidence = data?.policy === "family-block-v1";
  return (
    <>
      <p>
        {data?.tests && `${data.tests.length} comparisons · `}
        {data?.missing || 0} missing responses
        {blockEvidence && ` · Comparison alpha ${data.alpha}`}
      </p>
      <Table
        cols={[
          blockEvidence ? "Probe family" : "Probe",
          "Feature",
          "Reference",
          "Current",
          "Effect",
          "95% CI",
          ...(blockEvidence
            ? ["Bonferroni p", "Decision interval", "Reference / current blocks"]
            : ["BH q", "Permutation p", "JS divergence"]),
        ]}
        rows={(data?.signals || []).map((t: Row) => [
          t.probe,
          t.metric,
          fmt(t.baseline),
          fmt(t.current),
          fmt(t.effect),
          t.ci?.map(fmt).join(" to "),
          t.q.toExponential(2),
          ...(blockEvidence
            ? [t.simultaneous_ci?.map(fmt).join(" to "), `${t.n_reference} / ${t.n_current}`]
            : [t.permutation_p, fmt(t.js)]),
        ])}
      />
    </>
  );
}
const sample =
  '- id: arithmetic-1\n  category: Reasoning\n  prompt: "What is 7 + 9? Return the number only."\n  expected: "16"\n  evaluator: exact\n  repetitions: 18';
export default function Dashboard() {
  const [d, set] = useState<Row>(),
    [token, key] = useState(""),
    [msg, note] = useState(""),
    [page, go] = useState(0),
    [eid, choose] = useState(""),
    [sid, suite] = useState(""),
    [bid, baseline] = useState(""),
    [provider, change] = useState("Simulator"),
    [busy, wait] = useState(false),
    [detail, view] = useState<Row>(),
    [content, edit] = useState(sample);
  async function api(path: string, data?: Row, auth = token) {
    const resp = await fetch(address + path, {
      method: data ? "POST" : "GET",
      headers: {
        Authorization: "Bearer " + auth,
        ...(data ? { "Content-Type": "application/json" } : {}),
      },
      body: data ? JSON.stringify(data) : undefined,
      cache: "no-store",
    });
    if (!resp.ok)
      throw Error(
        (await resp.json().catch(() => ({}))).detail ||
          "Request failed (" + resp.status + ")",
      );
    return resp.json();
  }
  async function refresh(auth = token) {
    try {
      const result = await api("/state", undefined, auth);
      set(result);
      key(auth);
      sessionStorage.setItem("lens", auth);
    } catch (e) {
      note(String(e));
    }
  }
  useEffect(() => {
    const hash = () =>
      go(
        Math.max(
          0,
          pages.findIndex(
            (p) => p === decodeURIComponent(location.hash.slice(1)),
          ),
        ),
      );
    hash();
    window.addEventListener("hashchange", hash);
    const k = sessionStorage.getItem("lens");
    if (k) refresh(k);
    return () => window.removeEventListener("hashchange", hash);
  }, []);
  useEffect(() => {
    if (msg.startsWith("Run queued") && d?.run?.[0]?.done) note("");
  }, [d, msg]);
  useEffect(() => {
    if (!token) return;
    const i = setInterval(() => refresh(), 3500);
    return () => clearInterval(i);
  }, [token]);
  function jump(i: number) {
    location.hash = pages[i];
  }
  function select(id: string) {
    choose(id);
    baseline("");
    view(undefined);
  }
  async function act(op: string, data: Row = {}) {
    wait(true);
    note("");
    try {
      const res = await api("/actions/" + op, data);
      if (op === "register") {
        select(res.id);
        jump(5);
      }
      if (op === "suite") {
        suite(res.id);
        jump(5);
      }
      if (["baseline", "monitor"].includes(op)) {
        view(undefined);
        if (op === "baseline") baseline(res.id);
        jump(7);
      }
      await refresh();
      note(
        op === "simulate"
          ? "Simulator updated. Run a check or wait for the next scheduled observation."
          : op === "monitor" || op === "baseline"
            ? "Run queued. Progress updates automatically."
            : "Saved successfully.",
      );
    } catch (e) {
      note(String(e));
    } finally {
      wait(false);
    }
  }
  async function open(id: string) {
    try {
      view(await api("/runs/" + id));
      jump(7);
    } catch (e) {
      note(String(e));
    }
  }
  if (!d)
    return (
      <div className="login">
        <Brand />
        <article>
          <h1>Open workspace</h1>
          <p>Enter the project access token from your local .env file.</p>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              note("");
              refresh(String(new FormData(e.currentTarget).get("token")));
            }}
          >
            <label>
              Project token
              <input name="token" type="password" required />
            </label>
            <Button className="w-full">Connect</Button>
          </form>
          {msg && <p role="alert">{msg}</p>}
        </article>
      </div>
    );
  const endpoints: Row[] = d.endpoint,
    suites: Row[] = d.suite,
    ep = endpoints.find((e) => e.id === eid) || endpoints[0],
    su = suites.find((x) => x.id === sid) || suites[0],
    runs: Row[] = d.run.filter((r: Row) => r.endpoint === ep?.id),
    refs = runs.filter((r) => !r.base && r.done && r.status === "HEALTHY"),
    ref =
      refs.find((r) => r.id === bid) || refs.find((r) => r.suite === su?.id),
    args = { endpoint: ep?.id, suite: su?.id, base: ref?.id },
    last = runs.find((r) => r.done && r.suite === su?.id),
    active = detail || runs[0],
    inc: Row[] = d.incident.filter((r: Row) => r.endpoint === ep?.id),
    bench = d.benchmark[0];
  const history = runs
    .filter((r) => r.score != null && r.done && r.suite === su?.id)
    .reverse()
    .map((r, i) => ({
      name: "R" + (i + 1),
      score: +(r.score * 100).toFixed(2),
      time: date(r.created),
    }));
  const total = (field: string) =>
    runs.reduce((n, r) => n + (r[field] || 0) + (r.extra?.[field] || 0), 0);
  const form = (
    op: string,
    fields: React.ReactNode,
    label: string,
    extra: Row = {},
  ) => (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        const values: Row = Object.fromEntries(new FormData(e.currentTarget));
        for (const n of ["budget", "price", "limit", "interval"])
          if (n in values) values[n] = Number(values[n]);
        act(op, { ...values, ...extra });
      }}
    >
      {fields}
      <Button disabled={busy}>{label}</Button>
    </form>
  );
  const controls = (
    <article>
      <h2>Measurement settings</h2>
      <div className="grid2">
        <label>
          Probe suite
          <select
            value={su?.id}
            onChange={(e) => {
              suite(e.target.value);
              baseline("");
            }}
          >
            {suites.map((x) => (
              <option key={x.id} value={x.id}>
                {x.name} · v{x.version}
              </option>
            ))}
          </select>
        </label>
        <label>
          Reference
          <select
            value={ref?.id || ""}
            onChange={(e) => baseline(e.target.value)}
          >
            <option disabled value="">
              Collect a baseline first
            </option>
            {refs.map((r) => (
              <option key={r.id} value={r.id}>
                {date(r.created)} · {r.id.slice(0, 6)}
              </option>
            ))}
          </select>
        </label>
      </div>
      <div className="row">
        <Button
          disabled={busy || !ep}
          onClick={() => act("baseline", { endpoint: ep.id, suite: su.id })}
        >
          Collect baseline
        </Button>
        <Button
          variant="outline"
          disabled={busy || !ref}
          onClick={() => act("monitor", args)}
        >
          <Play size={14} />
          Run check
        </Button>
      </div>
    </article>
  );
  const scenario = ep?.provider === "Simulator" && (
    <article>
      <h2>Simulator intervention</h2>
      <p>
        Applies to future observations. The detector sees only measured
        responses.
      </p>
      {form(
        "simulate",
        <label>
          Scenario
          <select name="mode" key={ep.id + ep.mode} defaultValue={ep.mode}>
            {d.modes.map((m: string) => (
              <option key={m}>{m}</option>
            ))}
          </select>
        </label>,
        "Apply scenario",
        { endpoint: ep.id },
      )}
    </article>
  );
  const chart = (
    <article>
      <div className="row">
        <h2>Behavioral reliability</h2>
        <small className="push">{history.length} runs</small>
      </div>
      <p>
        Pass rate · {su.name} v{su.version}
      </p>
      {history.length ? (
        <ResponsiveContainer width="100%" height={229}>
          <AreaChart data={history} margin={{ top: 18, left: -15, right: 16 }}>
            <defs>
              <linearGradient id="area" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0" stopColor="#4587ff" stopOpacity={0.37} />
                <stop offset="1" stopColor="#4587ff" stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid stroke="#263140" vertical={false} />
            <XAxis dataKey="name" stroke="#8495af" fontSize={11} />
            <YAxis domain={[0, 100]} stroke="#8495af" fontSize={11} unit="%" />
            <Tooltip
              contentStyle={{ background: "#111b29", borderColor: "#30415d" }}
              labelFormatter={(_, p) => p[0]?.payload.time}
            />
            {ref && (
              <ReferenceLine
                y={ref.score * 100}
                stroke="#49dbbe"
                strokeDasharray="5 5"
              />
            )}
            <Area
              isAnimationActive={false}
              type="linear"
              dataKey="score"
              name="Pass rate"
              unit="%"
              stroke="#699aff"
              strokeWidth={2.5}
              fill="url(#area)"
              dot={{ r: 4, fill: "#86afff" }}
            />
          </AreaChart>
        </ResponsiveContainer>
      ) : (
        <p>Collect observations to see the trend.</p>
      )}
      <p>Blue · Observations　 Teal · Selected baseline</p>
    </article>
  );
  const fingerprint = (
    <article>
      <h2>Behavioral fingerprint</h2>
      <p>Current pass rate · Blue markers show baseline</p>
      {Object.keys(last?.families || {}).map((c) => (
        <div key={c}>
          <div className="row">
            {c}
            <strong className="push">{pct(last?.families[c])}</strong>
          </div>
          <div className="track">
            <b style={{ width: pct(last?.families[c]) }} />
            {ref?.families[c] != null && (
              <i style={{ left: pct(ref.families[c]) }} />
            )}
          </div>
        </div>
      ))}
      {!last && <p>Awaiting first run.</p>}
    </article>
  );
  const runTable = (rows: Row[]) => (
    <article>
      <h2>Measurements</h2>
      <Table
        cols={[
          "Started",
          "Run",
          "Type",
          "Status",
          "Pass rate",
          "Observations",
          "Latency",
        ]}
        rows={rows.map((r) => [
          date(r.created),
          <button className="text-blue-300" onClick={() => open(r.id)}>
            {r.id.slice(0, 8)} ↗
          </button>,
          r.base ? "Monitor" : "Baseline",
          <Tag s={r.status} />,
          pct(r.score),
          r.count ?? "—",
          fmt(r.latency) + " ms",
        ])}
      />
    </article>
  );
  const setup = (
    <article>
      <small>Getting started</small>
      <h1>Establish a behavioral baseline</h1>
      <p>
        Register a model, select a probe suite and collect repeated
        observations. The offline simulator works without provider credentials.
      </p>
      <Button onClick={() => jump(2)}>
        <Plus size={16} />
        Register endpoint
      </Button>
    </article>
  );
  return (
    <>
      <aside>
        <Brand />
        <nav>
          {pages.map((p, i) => {
            const Icon = icons[i];
            return (
              <React.Fragment key={p}>
                {[0, 3, 7, 10].includes(i) && (
                  <div className="groupname">
                    {
                      (
                        {
                          0: "Workspace",
                          3: "Monitoring",
                          7: "Response",
                          10: "Operations",
                        } as Row
                      )[i]
                    }
                  </div>
                )}
                <a
                  href={"#" + p}
                  onClick={() => view(undefined)}
                  className={page === i ? "active" : ""}
                >
                  <Icon size={16} />
                  {p}
                </a>
              </React.Fragment>
            );
          })}
        </nav>
      </aside>
      <main>
        <header>
          <Radio size={16} color="#52dabe" />
          {d.project} / {pages[page]}
          <div className="push row">
            {ep && (
              <>
                <Tag s={ep.provider} />
                <select
                  aria-label="Model"
                  value={ep.id}
                  onChange={(e) => select(e.target.value)}
                >
                  {endpoints.map((x) => (
                    <option value={x.id} key={x.id}>
                      {x.name} · {x.model}
                    </option>
                  ))}
                </select>
              </>
            )}
            <button
              title="Disconnect"
              onClick={() => {
                sessionStorage.removeItem("lens");
                location.reload();
              }}
            >
              <LogOut size={16} />
            </button>
          </div>
        </header>
        <section>
          <div className="title">
            <div>
              <small>BehaviourLens / {d.project}</small>
              <h1>{pages[page]}</h1>
            </div>
            {ep && (
              <div className="row">
                <Button variant="outline" onClick={() => jump(5)}>
                  Baselines
                </Button>
                <Button
                  disabled={busy || !ref}
                  onClick={() => act("monitor", args)}
                >
                  <Play size={15} />
                  Run now
                </Button>
              </div>
            )}
          </div>
          {msg && (
            <div role="status" className="notice">
              {msg}
              <button aria-label="Dismiss" onClick={() => note("")}>
                ×
              </button>
            </div>
          )}
          {!ep && ![2, 4, 10, 12].includes(page) ? (
            setup
          ) : page === 0 ? (
            <>
              {!ref && controls}
              <div className="stats">
                <Stat
                  title="Latest pass rate"
                  value={pct(last?.score)}
                  icon={Activity}
                />
                <Stat
                  title="Open incidents"
                  value={String(inc.filter((i) => i.state === "Open").length)}
                  icon={AlertTriangle}
                />
                <Stat
                  title="Mean latency"
                  value={last?.latency ? fmt(last.latency) + " ms" : "—"}
                  icon={Timer}
                />
                <Stat
                  title="Tokens used"
                  value={fmt(total("tokens"))}
                  icon={Coins}
                />
              </div>
              <div className="split">
                {chart}
                {fingerprint}
              </div>
              {runTable(runs.slice(0, 5))}
            </>
          ) : page === 1 ? (
            <>
              <article>
                <div className="row">
                  <h2>Registered endpoints</h2>
                  <Button className="push" onClick={() => jump(2)}>
                    Add model
                  </Button>
                </div>
                <Table
                  cols={[
                    "Name",
                    "Provider",
                    "Model",
                    "Schedule",
                    "Request cap",
                    "",
                  ]}
                  rows={endpoints.map((x) => [
                    x.name,
                    x.provider,
                    x.model,
                    x.interval ? x.interval + " min" : "Paused",
                    x.limit,
                    <Button
                      variant="outline"
                      onClick={() => {
                        select(x.id);
                        jump(5);
                      }}
                    >
                      Manage
                    </Button>,
                  ])}
                />
              </article>
              {scenario}
            </>
          ) : page === 2 ? (
            <div className="split">
              <article>
                <h2>Register endpoint</h2>
                {form(
                  "register",
                  <>
                    <label>
                      Display name
                      <input required name="name" defaultValue="Offline lab" />
                    </label>
                    <label>
                      Provider
                      <select
                        name="provider"
                        value={provider}
                        onChange={(e) => change(e.target.value)}
                      >
                        {d.providers.map((x: Row) => (
                          <option key={x.name}>{x.name}</option>
                        ))}
                      </select>
                    </label>
                    <label>
                      Model ID
                      <input
                        required
                        name="model"
                        key={provider}
                        defaultValue={provider === "Simulator" ? "sim-1" : ""}
                      />
                    </label>
                    {provider === "Compatible" && (
                      <label>
                        HTTPS chat completions URL
                        <input type="url" required name="url" />
                      </label>
                    )}
                    {!["Simulator", "Ollama"].includes(provider) && (
                      <>
                        <label>
                          API key
                          <input required type="password" name="key" />
                        </label>
                        <label>
                          Upper price · USD per million tokens
                          <input
                            required
                            type="number"
                            min=".001"
                            step="any"
                            name="price"
                          />
                        </label>
                      </>
                    )}
                    <div className="grid2">
                      <label>
                        Requests per run
                        <input name="limit" type="number" defaultValue="1200" />
                      </label>
                      <label>
                        USD per run
                        <input
                          name="budget"
                          step="any"
                          type="number"
                          defaultValue="1"
                        />
                      </label>
                    </div>
                  </>,
                  "Register endpoint",
                )}
              </article>
              <article>
                <h2>Adapter capabilities</h2>
                <Table
                  cols={["Provider", "Protocol", "Key"]}
                  rows={d.providers.map((x: Row) => [
                    x.name,
                    x.protocol,
                    x.credentials ? "Required" : "Optional",
                  ])}
                />
              </article>
            </div>
          ) : page === 3 ? (
            <>
              {controls}
              {fingerprint}
              {runTable(runs.filter((r) => r.suite === su.id))}
            </>
          ) : page === 4 ? (
            <div className="grid2">
              <article>
                <h2>Suite library</h2>
                {suites.map((x) => (
                  <details key={x.id}>
                    <summary>
                      {x.name} · v{x.version} · {x.probes.length} probes
                    </summary>
                    <Button
                      variant="outline"
                      onClick={() => edit(JSON.stringify(x.probes, null, 2))}
                    >
                      Load into editor
                    </Button>
                    {x.probes.map((p: Row) => (
                      <details key={p.id}>
                        <summary>
                          {p.id} · {p.category}
                        </summary>
                        <pre>{JSON.stringify(p, null, 2)}</pre>
                      </details>
                    ))}
                  </details>
                ))}
              </article>
              <article>
                <h2>Create suite version</h2>
                <p>
                  Paste YAML or JSON, or load a file. Reuse a suite name to
                  publish a revision.
                </p>
                {form(
                  "suite",
                  <>
                    <label>
                      Suite name
                      <input name="name" required defaultValue="Custom suite" />
                    </label>
                    <input
                      aria-label="Import file"
                      type="file"
                      accept=".json,.yml,.yaml"
                      onChange={async (e) => {
                        const f = e.target.files?.[0];
                        if (f) edit(await f.text());
                      }}
                    />
                    <label>
                      Probe definitions
                      <textarea
                        value={content}
                        onChange={(e) => edit(e.target.value)}
                      />
                    </label>
                  </>,
                  "Save suite",
                  { content },
                )}
              </article>
            </div>
          ) : page === 5 ? (
            <>
              {controls}
              <div className="grid2">
                <article>
                  <h2>Monitoring schedule</h2>
                  <p>
                    {ep.due ? "Next check " + date(ep.due) : "Paused"} · Set 0
                    to pause
                  </p>
                  {form(
                    "schedule",
                    <label>
                      Interval in minutes
                      <input
                        type="number"
                        name="interval"
                        min="0"
                        key={ep.id}
                        defaultValue={ep.interval || 60}
                      />
                    </label>,
                    "Save schedule",
                    args,
                  )}
                </article>
                {scenario}
              </div>
              {runTable(refs)}
            </>
          ) : page === 6 ? (
            <>
              {chart}
              <article>
                <h2>
                  Latest comparison · {last?.drift_type || last?.trend || "Awaiting observations"}
                </h2>
                <Evidence data={last?.evidence} />
              </article>
              {runTable(runs.filter((r) => r.base))}
            </>
          ) : page === 7 ? (
            <>
              {active && (
                <article>
                  <div className="row">
                    <h2>
                      {active.base ? "Investigation" : "Baseline collection"} ·{" "}
                      {active.id.slice(0, 8)}
                    </h2>
                    <Tag s={active.status} />
                  </div>
                  <p>{active.report || active.error || "Waiting for worker"}</p>
                  <div className="flow">
                    {active.trace.map((t: string, i: number) => (
                      <span key={t}>
                        {i + 1}　{t}
                      </span>
                    ))}
                  </div>
                  {active.candidate_at && (
                    <p>
                      Candidate detected {date(active.candidate_at)} ·{" "}
                      {active.targets?.length || 0} targeted probes
                    </p>
                  )}
                  <p>
                    Configuration <code>{active.hash}</code>
                  </p>
                  {active.evidence && (
                    <>
                      <h2>Initial evidence</h2>
                      <Evidence data={active.evidence} />
                    </>
                  )}
                  {active.confirmation && (
                    <>
                      <h2>
                        Independent confirmation · {active.extra.count}{" "}
                        observations
                      </h2>
                      <Evidence data={active.confirmation} />
                    </>
                  )}
                  <Button variant="outline" onClick={() => open(active.id)}>
                    Load full evidence
                  </Button>
                  {active.observations && (
                    <details>
                      <summary>Observation batches</summary>
                      <pre>{JSON.stringify(active.observations, null, 2)}</pre>
                    </details>
                  )}
                </article>
              )}
              {runTable(runs)}
            </>
          ) : page === 8 ? (
            <article>
              <h2>Incident timeline</h2>
              {!inc.length && <p>No confirmed incidents.</p>}
              {inc.map((x) => (
                <article key={x.id}>
                  <div className="row">
                    <Tag s={x.state} />
                    {date(x.created)}
                    <Button className="push" onClick={() => open(x.run)}>
                      View evidence <ArrowUpRight size={14} />
                    </Button>
                    {x.state === "Open" && (
                      <Button
                        variant="outline"
                        onClick={() => act("resolve", { id: x.id })}
                      >
                        Resolve
                      </Button>
                    )}
                  </div>
                  <p>{runs.find((r) => r.id === x.run)?.report}</p>
                  {x.resolved && <p>Resolved {date(x.resolved)}</p>}
                </article>
              ))}
            </article>
          ) : page === 9 ? (
            runTable(runs)
          ) : page === 10 ? (
            <article>
              <h2>Live evaluations</h2>
              <p>Campaigns verified against exact provider models appear when their quota-gated runner reaches this workspace.</p>
              {!(d.live_campaigns || []).length && <p>No live campaign results have been recorded.</p>}
              {!!d.live_campaigns?.length && (
                <Table
                  cols={["Provider and model", "Profile", "Split", "Status", "Precision / recall", "F1", "Attempts", "Observed tokens", "Inference p95", "Evidence"]}
                  rows={d.live_campaigns.map((c: Row) => [
                    `${c.provider} · ${c.model}`,
                    c.profile,
                    c.split,
                    c.state,
                    `${fmt(c.metrics.precision.value)} / ${fmt(c.metrics.recall.value)}`,
                    fmt(c.metrics.f1),
                    c.metrics.attempts,
                    c.metrics.input_tokens_observed + c.metrics.output_tokens_observed,
                    c.latest_latency?.p95 == null ? "—" : `${fmt(c.latest_latency.p95)} ms`,
                    c.latest_run ? <button onClick={() => open(c.latest_run)}>Open run</button> : "—",
                  ])}
                />
              )}
              <h2>Offline evaluation</h2>
              <p>
                Quick simulator check using the original detector · two trials
                per scenario · no external requests
              </p>
              <Button disabled={busy} onClick={() => act("benchmark")}>
                {busy ? "Evaluating…" : "Run benchmark"}
              </Button>
              {bench && (
                <>
                  <p>
                    {date(bench.created)} · seed {bench.seed}
                  </p>
                  {["methods", "categories"].map((k) => (
                    <Table
                      key={k}
                      cols={[
                        k,
                        "N",
                        "Precision",
                        "Recall",
                        "F1",
                        "FPR",
                        "Delay (runs)",
                        "Inconclusive",
                        "Monitor calls",
                        "Extra calls",
                      ]}
                      rows={Object.keys(bench[k]).map((m) => {
                        const x = bench[k][m];
                        return [
                          m,
                          x.n,
                          pct(x.precision),
                          pct(x.recall),
                          fmt(x.f1),
                          pct(x.fpr),
                          fmt(x.delay),
                          pct(x.inconclusive),
                          x.monitor,
                          x.confirmation,
                        ];
                      })}
                    />
                  ))}
                </>
              )}
            </article>
          ) : page === 11 ? (
            <>
              <div className="stats">
                <Stat
                  title="Requests"
                  value={fmt(total("count"))}
                  icon={Activity}
                />
                <Stat
                  title="Tokens"
                  value={fmt(total("tokens"))}
                  icon={Coins}
                />
                <Stat
                  title="Estimated spend"
                  value={"$" + total("cost").toFixed(4)}
                  icon={Wallet}
                />
                <Stat
                  title="Failures"
                  value={fmt(total("errors"))}
                  icon={AlertTriangle}
                />
              </div>
              <article>
                <h2>Recent usage · up to 100 project runs</h2>
                <Table
                  cols={[
                    "Run",
                    "Initial tokens",
                    "Confirmation tokens",
                    "Estimated USD",
                  ]}
                  rows={runs.map((r) => [
                    r.id.slice(0, 8),
                    fmt(r.tokens),
                    fmt(r.extra?.tokens || 0),
                    ((r.cost || 0) + (r.extra?.cost || 0)).toFixed(6),
                  ])}
                />
              </article>
            </>
          ) : (
            <>
              <article>
                <h2>Incident notifications</h2>
                <p>
                  {d.hook[0]?.enabled ? "Webhook enabled" : "Dashboard only"} ·
                  Only approved HTTPS hosts are accepted. Save an empty address
                  to disable.
                </p>
                {form(
                  "hook",
                  <>
                    <label>Webhook URL<input name="url" type="url" /></label>
                    <label>Signing key<input name="key" type="password" autoComplete="new-password" placeholder="At least 32 characters" /></label>
                  </>,
                  "Save alerts",
                )}
              </article>
              <article>
                <h2>Audit log</h2>
                <Table
                  cols={["Time", "Action", "Resource"]}
                  rows={d.audit.map((x: Row) => [
                    date(x.created),
                    x.action,
                    x.resource,
                  ])}
                />
              </article>
            </>
          )}
        </section>
      </main>
    </>
  );
}

