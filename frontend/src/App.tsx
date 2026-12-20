import { useMemo, useState, type ComponentType, type CSSProperties } from "react";
import { ReactFlow, Background, Controls, MiniMap, type Edge, type Node, type ReactFlowProps } from "@xyflow/react";
import {
  Activity, AlertTriangle, Boxes, Braces, ChevronRight, CircleDot,
  FolderSearch, GitBranch, LayoutDashboard, RefreshCw, Search,
  ShieldCheck, TerminalSquare
} from "lucide-react";

const configuredApi = (
  import.meta.env.VITE_API_URL ||
  "https://codegraph-api-u0tz.onrender.com/api/v1"
).replace(/\/$/, "");
const API = configuredApi.startsWith("http")
  ? configuredApi
  : `https://${configuredApi}/api/v1`;

type ModuleNode = {
  id: string;
  path: string;
  fan_in: number;
  fan_out: number;
  loc: number;
};

type Analysis = {
  repository: string;
  source?: { type: string; url: string | null; ref: string | null };
  metrics: {
    files: number;
    functions: number;
    classes: number;
    dependencies: number;
    cycles: number;
    lines_of_code: number;
  };
  nodes: ModuleNode[];
  edges: { source: string; target: string; type: string }[];
  functions: { module: string; name: string; line: number; id: string }[];
  classes: { module: string; name: string; line: number }[];
  calls: { module: string; function: string; call: string; line: number }[];
  cycles: string[][];
  errors: { file: string; error: string }[];
};

type Impact = {
  node: string;
  direct_dependents: string[];
  transitive_dependents: string[];
  structural_exposure_count: number;
  interpretation: string;
};

type View = "overview" | "graph" | "architecture" | "diagnostics";

export default function App() {
  const Flow = ReactFlow as unknown as ComponentType<ReactFlowProps<Node, Edge>>;
  const [path, setPath] = useState("https://github.com/pallets/flask");
  const [data, setData] = useState<Analysis | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [impact, setImpact] = useState<Impact | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [view, setView] = useState<View>("overview");
  const [moduleQuery, setModuleQuery] = useState("");

  async function analyse() {
    setLoading(true);
    setError("");
    setImpact(null);
    setSelected(null);
    try {
      const response = await fetch(`${API}/analyze`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ path })
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail || "Analysis failed");
      setData(body);
      setView("overview");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unable to connect to CODEGRAPH API");
    } finally {
      setLoading(false);
    }
  }

  const visibleNodes = useMemo(() => {
    if (!data) return [];
    const query = moduleQuery.trim().toLowerCase();
    return query ? data.nodes.filter((node) =>
      node.id.toLowerCase().includes(query) || node.path.toLowerCase().includes(query)
    ) : data.nodes;
  }, [data, moduleQuery]);

  const visibleIds = useMemo(() => new Set(visibleNodes.map((node) => node.id)), [visibleNodes]);

  const nodes: Node[] = useMemo(() => visibleNodes.map((node, i) => {
    const cycleMember = data?.cycles.some((cycle) => cycle.includes(node.id));
    const central = node.fan_in + node.fan_out;
    return {
      id: node.id,
      position: {
        x: 70 + (i % 4) * 230,
        y: 55 + Math.floor(i / 4) * 145
      },
      data: {
        label: (
          <div className="node-label">
            <div className="node-label-head">
              <span className={cycleMember ? "node-dot warning-dot" : "node-dot"} />
              <strong>{node.id === "__root__" ? "__root__" : node.id.split(".").pop()}</strong>
            </div>
            <small>{node.fan_in} in · {node.fan_out} out · {node.loc} LOC</small>
            {central >= 4 && <em>highly connected</em>}
          </div>
        )
      },
      style: {
        background: selected === node.id ? "#172d51" : "#111827",
        color: "#edf4ff",
        border: selected === node.id
          ? "1px solid #60a5fa"
          : cycleMember
            ? "1px solid #a16207"
            : "1px solid #2a3950",
        borderRadius: 10,
        padding: 12,
        width: 190,
        boxShadow: selected === node.id ? "0 0 0 3px rgba(96,165,250,.10)" : "none"
      }
    };
  }), [data, selected, visibleNodes]);

  const edges: Edge[] = useMemo(() => (data?.edges ?? [])
    .filter((edge) => visibleIds.has(edge.source) && visibleIds.has(edge.target))
    .map((edge, i) => ({
      id: `e-${i}`,
      source: edge.source,
      target: edge.target,
      animated: selected === edge.source || selected === edge.target,
      label: edge.type,
      style: {
        stroke: selected === edge.source || selected === edge.target ? "#60a5fa" : "#41516a",
        strokeWidth: selected === edge.source || selected === edge.target ? 2.2 : 1.3
      }
    })), [data, selected, visibleIds]);

  async function inspect(nodeId: string) {
    setSelected(nodeId);
    setImpact(null);
    try {
      const response = await fetch(`${API}/impact/${encodeURIComponent(nodeId)}`);
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail || "Impact analysis failed");
      setImpact(body);
    } catch {
      setImpact(null);
    }
  }

  const repositoryName = data?.repository.split("/").filter(Boolean).pop() || "Repository";

  const navItems: { id: View; label: string; icon: typeof LayoutDashboard }[] = [
    { id: "overview", label: "Overview", icon: LayoutDashboard },
    { id: "graph", label: "Dependency graph", icon: GitBranch },
    { id: "architecture", label: "Architecture", icon: Boxes },
    { id: "diagnostics", label: "Diagnostics", icon: Activity }
  ];

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark"><Braces size={19} /></div>
          <div><b>CODEGRAPH</b><small>CODE INTELLIGENCE</small></div>
        </div>

        <div className="nav-label">WORKSPACE</div>
        <nav className="nav-list" aria-label="Main navigation">
          {navItems.map(({ id, label, icon: Icon }) => (
            <button
              className={view === id ? "nav-item active" : "nav-item"}
              key={id}
              onClick={() => setView(id)}
            >
              <Icon size={17} />
              <span>{label}</span>
              {view === id && <ChevronRight className="nav-chevron" size={14} />}
            </button>
          ))}
        </nav>

        <div className="engine-card">
          <div className="engine-card-head"><span className="status-dot" />ENGINE ONLINE</div>
          <p>AST analysis · GitHub URLs</p>
          <small>Python · v0.2.0</small>
        </div>
        <div className="sidebar-footer">
          <ShieldCheck size={14} />
          <span>PUBLIC GITHUB REPOS</span>
        </div>
      </aside>

      <main className="main">
        <header className="topbar">
          <div>
            <span className="eyebrow">DEVELOPER TOOLING / REPOSITORY ANALYSIS</span>
            <h1>{data ? repositoryName : "Repository Intelligence"}</h1>
          </div>
          <div className="topbar-actions">
            {data && <span className="analysis-state"><span className="status-dot" />Analysis complete</span>}
            <span className="local-pill"><TerminalSquare size={13} />{data?.source?.type === "github" ? "GitHub source" : "Local or GitHub"}</span>
          </div>
        </header>

        <section className="scan-panel">
          <div className="scan-copy">
            <div className="scan-icon"><FolderSearch size={18} /></div>
            <div>
              <b>Analyse repository</b>
              <p>Paste a public GitHub URL, or a directory inside CODEGRAPH_SCAN_ROOT.</p>
            </div>
          </div>
          <div className="scan-controls">
            <div className="path-input-wrap">
              <TerminalSquare size={14} />
              <input
                value={path}
                onChange={(e) => setPath(e.target.value)}
                aria-label="Repository path or GitHub URL"
                placeholder="https://github.com/owner/repository"
              />
            </div>
            <button onClick={analyse} disabled={loading || !path.trim()}>
              {loading ? <RefreshCw className="spin" size={16} /> : <Activity size={16} />}
              {loading ? "Analysing" : "Run analysis"}
            </button>
          </div>
          {error && <p className="error"><AlertTriangle size={15} />{error}</p>}
        </section>

        {!data ? (
          <section className="welcome">
            <div className="welcome-grid" />
            <div className="welcome-icon"><GitBranch size={29} /></div>
            <span className="eyebrow">LOCAL-FIRST CODE INTELLIGENCE</span>
            <h2>See the structure behind your code.</h2>
            <p>CODEGRAPH parses Python source files, resolves internal imports, and maps how modules and changes may affect one another.</p>
            <div className="capability-grid">
              <article><Braces size={17} /><b>AST extraction</b><span>Modules, classes, functions and calls</span></article>
              <article><GitBranch size={17} /><b>Dependency graph</b><span>Directed import relationships</span></article>
              <article><Activity size={17} /><b>Impact analysis</b><span>Direct and transitive exposure</span></article>
            </div>
          </section>
        ) : (
          <>
            {view === "overview" && (
              <div className="view-content">
                <div className="section-heading">
                  <div><span className="eyebrow">ANALYSIS SUMMARY</span><h2>System overview</h2></div>
                  <span className="muted">{data.nodes.length} modules indexed</span>
                </div>

                <section className="metric-grid">
                  {[
                    ["Python files", data.metrics.files, "Source modules", "files"],
                    ["Functions", data.metrics.functions, "Parsed definitions", "functions"],
                    ["Dependencies", data.metrics.dependencies, "Resolved imports", "dependencies"],
                    ["Circular groups", data.metrics.cycles, "Cycle candidates", "cycles"]
                  ].map(([label, value, note, kind]) => (
                    <div className={`metric-card metric-${kind}`} key={String(label)}>
                      <div className="metric-card-top"><span>{label}</span><CircleDot size={15} /></div>
                      <strong>{value}</strong>
                      <small>{note}</small>
                    </div>
                  ))}
                </section>

                <div className="overview-grid">
                  <section className="panel graph-preview">
                    <div className="panel-head">
                      <div><span className="eyebrow">STRUCTURAL MAP</span><h3>Dependency explorer</h3></div>
                      <button className="text-button" onClick={() => setView("graph")}>Open full graph <ChevronRight size={14} /></button>
                    </div>
                    <div className="preview-visual">
                      {data.nodes.slice(0, 12).map((node, i) => (
                        <button
                          className={selected === node.id ? "preview-node selected" : "preview-node"}
                          style={{ "--i": i } as CSSProperties}
                          key={node.id}
                          onClick={() => { setSelected(node.id); setView("graph"); inspect(node.id); }}
                        >
                          <span>{node.id === "__root__" ? "root" : node.id.split(".").pop()}</span>
                          <small>{node.fan_out} out</small>
                        </button>
                      ))}
                      <div className="preview-lines" />
                    </div>
                  </section>

                  <section className="panel health-panel">
                    <div className="panel-head"><div><span className="eyebrow">ARCHITECTURE HEALTH</span><h3>Risk signals</h3></div></div>
                    <div className="health-score">
                      <div className="score-ring" style={{ "--score": data.metrics.cycles > 0 ? "72%" : "96%" } as CSSProperties}>
                        <strong>{data.metrics.cycles > 0 ? "72" : "96"}</strong><span>/100</span>
                      </div>
                      <div><b>{data.metrics.cycles > 0 ? "Review needed" : "Healthy structure"}</b><p>{data.metrics.cycles} circular groups and {data.errors.length} parse issues detected.</p></div>
                    </div>
                    <div className="health-list">
                      <div><span>Lines of code</span><strong>{data.metrics.lines_of_code.toLocaleString()}</strong></div>
                      <div><span>Classes</span><strong>{data.metrics.classes}</strong></div>
                      <div><span>Function calls</span><strong>{data.calls.length}</strong></div>
                    </div>
                  </section>
                </div>
              </div>
            )}

            {view === "graph" && (
              <div className="view-content">
                <div className="section-heading">
                  <div><span className="eyebrow">MODULE RELATIONS</span><h2>Dependency graph</h2></div>
                  <div className="module-search"><Search size={14} /><input value={moduleQuery} onChange={(e) => setModuleQuery(e.target.value)} placeholder="Filter modules" /></div>
                </div>
                <section className="graph-layout">
                  <div className="graph-panel">
                    {nodes.length ? (
                      <Flow nodes={nodes} edges={edges} fitView onNodeClick={(_, node) => inspect(node.id)}>
                        <Background color="#273449" gap={22} /><Controls /><MiniMap nodeColor="#2563eb" maskColor="rgba(8,12,20,.82)" />
                      </Flow>
                    ) : (
                      <div className="empty-state"><Search size={22} /><b>No matching modules</b><span>Try a different module name.</span></div>
                    )}
                  </div>
                  <aside className="impact-panel">
                    <span className="eyebrow">CHANGE IMPACT</span>
                    <h3>{selected || "Select a module"}</h3>
                    {impact ? (
                      <>
                        <div className="exposure-score"><strong>{impact.structural_exposure_count}</strong><span>potentially dependent modules</span></div>
                        <div className="impact-section"><b>Direct dependents</b>{impact.direct_dependents.length ? impact.direct_dependents.map((item) => <span key={item}>{item}</span>) : <small>None detected</small>}</div>
                        <div className="impact-section"><b>Transitive dependents</b>{impact.transitive_dependents.slice(0, 8).map((item) => <span key={item}>{item}</span>)}{impact.transitive_dependents.length > 8 && <small>+{impact.transitive_dependents.length - 8} more</small>}</div>
                        <p className="impact-note"><AlertTriangle size={14} />{impact.interpretation}</p>
                      </>
                    ) : (
                      <div className="impact-empty"><GitBranch size={24} /><p>Click a module node to calculate structural change exposure.</p></div>
                    )}
                  </aside>
                </section>
              </div>
            )}

            {view === "architecture" && (
              <div className="view-content">
                <div className="section-heading"><div><span className="eyebrow">SYSTEM STRUCTURE</span><h2>Architecture</h2></div><span className="muted">{data.metrics.lines_of_code.toLocaleString()} lines analysed</span></div>
                <div className="architecture-grid">
                  <section className="panel inventory-panel">
                    <div className="panel-head"><div><span className="eyebrow">CODE INVENTORY</span><h3>Parsed symbols</h3></div></div>
                    <div className="inventory-list">
                      <div><Braces size={16} /><span>Modules</span><strong>{data.metrics.files}</strong></div>
                      <div><Braces size={16} /><span>Classes</span><strong>{data.metrics.classes}</strong></div>
                      <div><Activity size={16} /><span>Functions</span><strong>{data.metrics.functions}</strong></div>
                      <div><GitBranch size={16} /><span>Dependencies</span><strong>{data.metrics.dependencies}</strong></div>
                    </div>
                  </section>
                  <section className="panel cycle-panel">
                    <div className="panel-head"><div><span className="eyebrow">CYCLE DETECTION</span><h3>Strongly connected groups</h3></div></div>
                    {data.cycles.length ? data.cycles.map((cycle, i) => (
                      <div className="cycle-row" key={i}><AlertTriangle size={15} /><span>{cycle.join(" → ")}</span></div>
                    )) : <div className="clean-state"><ShieldCheck size={22} /><div><b>No cycles detected</b><span>The module graph is acyclic.</span></div></div>}
                  </section>
                </div>
              </div>
            )}

            {view === "diagnostics" && (
              <div className="view-content">
                <div className="section-heading"><div><span className="eyebrow">PARSER OUTPUT</span><h2>Diagnostics</h2></div><span className="muted">{data.errors.length} issues</span></div>
                <section className="diagnostic-list panel">
                  {data.errors.length ? data.errors.map((item, i) => (
                    <div className="diagnostic-row" key={`${item.file}-${i}`}><div className="diagnostic-icon"><AlertTriangle size={16} /></div><div><b>{item.file}</b><p>{item.error}</p></div><span>PARSE ISSUE</span></div>
                  )) : (
                    <div className="clean-state large"><ShieldCheck size={26} /><div><b>All files parsed successfully</b><span>No syntax or file-size issues were reported.</span></div></div>
                  )}
                </section>
              </div>
            )}
          </>
        )}

        <footer><span>CODEGRAPH</span><small>LOCAL-FIRST CODE INTELLIGENCE</small></footer>
      </main>
    </div>
  );
}
