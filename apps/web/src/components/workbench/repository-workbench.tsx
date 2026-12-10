 "use client";

import { useEffect, useMemo, useState, type FormEvent, type ReactNode } from "react";
import Link from "next/link";
import { AnalysisJobsPanel } from "@/components/workbench/analysis-jobs-panel";
import {
  analyzeGraph, analyzeImpact, analyzeRepository,
  type GraphResult, type ImpactResult, type RepositoryAnalysis,
} from "@/lib/api/workbench";

type Mode = "repositories" | "dependencies" | "impact";
const STORAGE_KEY = "codescope:m8:workspace";

function readWorkspace(): { path: string; analysis: RepositoryAnalysis } | null {
  try {
    const raw = sessionStorage.getItem(STORAGE_KEY);
    if (!raw) return null;
    const value = JSON.parse(raw) as { path?: unknown; analysis?: RepositoryAnalysis };
    if (typeof value.path === "string" && value.analysis && Array.isArray(value.analysis.files)) {
      return { path: value.path, analysis: value.analysis };
    }
  } catch { /* Ignore stale or malformed session data. */ }
  return null;
}
function saveWorkspace(path: string, analysis: RepositoryAnalysis) {
  try { sessionStorage.setItem(STORAGE_KEY, JSON.stringify({ path, analysis })); } catch { /* Storage may be unavailable. */ }
}
function Panel({ title, children }: { title: string; children: ReactNode }) {
  return <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900"><h2 className="mb-3 text-lg font-semibold">{title}</h2>{children}</section>;
}
function ErrorBox({ message }: { message: string }) {
  return <div role="alert" className="rounded-lg border border-rose-300 bg-rose-50 p-3 text-sm text-rose-800 dark:border-rose-900 dark:bg-rose-950 dark:text-rose-200">{message}</div>;
}
function Stat({ label, value }: { label: string; value: string | number }) {
  return <div className="rounded-lg bg-slate-50 p-4 dark:bg-slate-800"><div className="text-sm text-slate-500">{label}</div><div className="mt-1 text-2xl font-semibold">{value}</div></div>;
}

export function RepositoryWorkbench({ mode }: { mode: Mode }) {
  const [path, setPath] = useState("");
  const [analysis, setAnalysis] = useState<RepositoryAnalysis | null>(null);
  const [graph, setGraph] = useState<GraphResult | null>(null);
  const [impact, setImpact] = useState<ImpactResult | null>(null);
  const [changed, setChanged] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    const saved = readWorkspace();
    if (saved) {
      // Restoring persisted tab state is intentional; this effect synchronizes with sessionStorage.
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setPath(saved.path);
      setAnalysis(saved.analysis);
    }
  }, []);

  function clearWorkspace() {
    try { sessionStorage.removeItem(STORAGE_KEY); } catch { /* Storage may be unavailable. */ }
    setPath("");
    setAnalysis(null);
    setGraph(null);
    setImpact(null);
    setChanged("");
    setError("");
    setNotice("Workspace cleared for this browser tab.");
  }
  function handleBackgroundAnalysisLoaded(loadedPath: string, loadedAnalysis: RepositoryAnalysis) {
    setPath(loadedPath);
    setAnalysis(loadedAnalysis);
    setGraph(null);
    setImpact(null);
    setChanged("");
    setError("");
    saveWorkspace(loadedPath, loadedAnalysis);
    setNotice("Analysis loaded into the current workspace.");
  }
  const diagnostics = useMemo(() => analysis?.files.reduce((sum, f) => sum + f.diagnostics.length, 0) ?? 0, [analysis]);

  async function runRepositoryAnalysis(event: FormEvent) {
    event.preventDefault(); setError(""); setNotice(""); setGraph(null); setImpact(null);
    if (!path.trim()) { setError("Enter an absolute repository path allowed by the backend workspace configuration."); return; }
    setBusy(true);
    try {
      const result = await analyzeRepository(path.trim());
      if (!result.ok) { setError(result.message); return; }
      setGraph(null); setImpact(null); setChanged("");
      setAnalysis(result.data);
      saveWorkspace(path.trim(), result.data);
      setNotice("Repository analysis completed and saved for this browser tab.");
    } catch (e) { setError(e instanceof Error ? e.message : "Analysis failed."); }
    finally { setBusy(false); }
  }

  async function runGraph() {
    if (!analysis) return;
    setBusy(true); setError(""); setNotice(""); setGraph(null);
    try {
      const result = await analyzeGraph(analysis);
      if (!result.ok) setError(result.message);
      else { setGraph(result.data); setNotice("Dependency graph calculated."); }
    } catch (e) { setError(e instanceof Error ? e.message : "Graph analysis failed."); }
    finally { setBusy(false); }
  }

  async function runImpact(event: FormEvent) {
    event.preventDefault();
    if (!analysis) return;
    const changedFiles = [...new Set(changed.split(/\r?\n/).map(s => s.trim().replace(/\\/g, "/")).filter(Boolean))];
    if (!changedFiles.length) { setError("Enter at least one changed file path, one per line."); return; }
    const known = new Set(analysis.files.map(f => f.relative_path.replace(/\\/g, "/")));
    const unknown = changedFiles.filter(f => !known.has(f));
    if (unknown.length) { setError(`These paths were not found in the analyzed repository: ${unknown.join(", ")}`); return; }
    setBusy(true); setError(""); setNotice(""); setImpact(null);
    try {
      const result = await analyzeImpact(analysis, changedFiles);
      if (!result.ok) setError(result.message);
      else { setImpact(result.data); setNotice("Change impact calculated."); }
    } catch (e) { setError(e instanceof Error ? e.message : "Impact analysis failed."); }
    finally { setBusy(false); }
  }

  const headings: Record<Mode, string> = {
    repositories: "Repository analysis",
    dependencies: "Dependency graph",
    impact: "Change impact",
  };

  return <div className="mx-auto w-full max-w-6xl space-y-6">
    <header><p className="text-sm font-medium uppercase tracking-wide text-indigo-600">CodeScope Â· Milestone 8</p><h1 className="mt-1 text-3xl font-bold tracking-tight">{headings[mode]}</h1><p className="mt-2 text-slate-600 dark:text-slate-300">Run real FastAPI-backed analysis against a repository path permitted by your configured workspace.</p></header>
    {error && <ErrorBox message={error} />}
    {notice && <p role="status" className="rounded-lg bg-emerald-50 p-3 text-sm text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200">{notice}</p>}

    {mode === "repositories" && <Panel title="Analyze local repository">
      <form onSubmit={runRepositoryAnalysis} className="space-y-3">
        <label htmlFor="repo-path" className="block text-sm font-medium">Absolute path on the API server</label>
        <input id="repo-path" value={path} onChange={e => setPath(e.target.value)} placeholder="C:\workspace\my-project" className="w-full rounded-lg border border-slate-300 bg-transparent px-3 py-2 outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-200 dark:border-slate-700" />
        <p className="text-xs text-slate-500">This path is resolved by the backend machine, not the browser. The API restricts it to its configured workspace root.</p>
        <button disabled={busy} className="rounded-lg bg-indigo-600 px-4 py-2 font-medium text-white disabled:cursor-not-allowed disabled:opacity-60">{busy ? "Analyzingâ€¦" : "Analyze repository"}</button>
      </form>
    </Panel>}

    {mode === "repositories" && <AnalysisJobsPanel path={path} onLoaded={handleBackgroundAnalysisLoaded} />}
    {mode !== "repositories" && !analysis && <Panel title="No analyzed repository"><p className="text-sm text-slate-600 dark:text-slate-300">Analyze a repository first. The result is kept in this browser tabâ€™s session storage.</p><Link className="mt-3 inline-block text-indigo-600 underline" href="/repositories">Go to Repositories</Link></Panel>}

    {analysis && <Panel title={`Current workspace: ${analysis.root_name}`}>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Stat label="Files analyzed" value={analysis.summary.analyzed_files} />
        <Stat label="Symbols" value={analysis.summary.total_symbols} />
        <Stat label="Imports" value={analysis.summary.total_imports} />
        <Stat label="Diagnostics" value={diagnostics} />
      </div>
      <p className="mt-3 break-all text-xs text-slate-500">{path}</p>
      <button type="button" onClick={clearWorkspace} disabled={busy} className="mt-3 rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 disabled:opacity-50">Clear workspace</button>
      {mode === "repositories" && <div className="mt-4 flex flex-wrap gap-3"><Link href="/dependencies" className="rounded-lg border px-4 py-2 text-sm dark:border-slate-700">Explore dependencies â†’</Link><Link href="/impact" className="rounded-lg border px-4 py-2 text-sm dark:border-slate-700">Run impact analysis â†’</Link></div>}
    </Panel>}

    {mode === "repositories" && analysis && <Panel title="Language breakdown">
      <div className="flex flex-wrap gap-2">{Object.entries(analysis.summary.languages).map(([language, count]) => <span key={language} className="rounded-full bg-slate-100 px-3 py-1 text-sm dark:bg-slate-800">{language}: {count}</span>)}</div>
      {analysis.summary.files_with_syntax_errors > 0 && <p className="mt-3 text-sm text-amber-700">Some files contain syntax errors; inspect the parser diagnostics in the API response.</p>}
      <div className="mt-4 max-h-80 overflow-auto"><table className="w-full text-left text-sm"><thead><tr className="border-b dark:border-slate-700"><th className="py-2">File</th><th>Language</th><th>Size</th><th>Parse</th></tr></thead><tbody>{analysis.files.map(f => <tr key={f.relative_path} className="border-b last:border-0 dark:border-slate-800"><td className="break-all py-2 pr-3">{f.relative_path}</td><td>{f.language}</td><td>{f.size_bytes.toLocaleString()} B</td><td>{f.parse_ok ? "OK" : "Issues"}</td></tr>)}</tbody></table></div>
    </Panel>}

    {mode === "dependencies" && analysis && <Panel title="Build dependency graph">
      <p className="mb-4 text-sm text-slate-600 dark:text-slate-300">Import targets are resolved against the returned repository inventory using common source extensions and index/package conventions. Unresolved imports may remain external.</p>
      <button onClick={runGraph} disabled={busy} className="rounded-lg bg-indigo-600 px-4 py-2 font-medium text-white disabled:opacity-60">{busy ? "Calculatingâ€¦" : "Analyze dependency graph"}</button>
      {graph && <div className="mt-5 space-y-4">
        <div className="grid gap-3 sm:grid-cols-3"><Stat label="Graph nodes" value={graph.nodes.length}/><Stat label="Edges" value={graph.edges.length}/><Stat label="Cycles" value={graph.cycles.length}/></div>
        {graph.cycles.length > 0 ? <div><h3 className="font-semibold">Detected cycles</h3><ul className="mt-2 list-disc space-y-1 pl-5 text-sm">{graph.cycles.map((cycle, i) => <li key={i} className="break-all">{cycle.join(" â†’ ")}</li>)}</ul></div> : <p className="text-sm text-emerald-700">No dependency cycles reported.</p>}
        <div><h3 className="font-semibold">Topological order ({graph.topological_order.length})</h3><ol className="mt-2 max-h-72 list-decimal overflow-auto pl-5 text-sm">{graph.topological_order.map(id => <li key={id} className="break-all">{id}</li>)}</ol></div>
      </div>}
    </Panel>}

    {mode === "impact" && analysis && <Panel title="Select changed files">
      <form onSubmit={runImpact} className="space-y-3">
        <label htmlFor="changed-files" className="block text-sm font-medium">Repository-relative paths (one per line)</label>
        <textarea id="changed-files" rows={5} value={changed} onChange={e => setChanged(e.target.value)} placeholder={"src/module.py\nsrc/routes.ts"} className="w-full rounded-lg border border-slate-300 bg-transparent px-3 py-2 font-mono text-sm outline-none focus:border-indigo-500 dark:border-slate-700"/>
        <button disabled={busy} className="rounded-lg bg-indigo-600 px-4 py-2 font-medium text-white disabled:opacity-60">{busy ? "Calculatingâ€¦" : "Calculate change impact"}</button>
      </form>
      {impact && <div className="mt-5 space-y-4">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4"><Stat label="Risk score" value={`${impact.risk_score}/100`}/><Stat label="Risk level" value={impact.risk_level}/><Stat label="Direct dependents" value={impact.direct_count}/><Stat label="Total impacted" value={impact.total_impacted}/></div>
        {impact.truncated && <p className="text-sm text-amber-700">Results were truncated at the configured traversal depth.</p>}
        {impact.risk_factors.length > 0 && <div><h3 className="font-semibold">Risk factors</h3><ul className="list-disc pl-5 text-sm">{impact.risk_factors.map((f,i)=><li key={i}>{f}</li>)}</ul></div>}
        <div><h3 className="font-semibold">Impacted files</h3>{impact.impacted_files.length ? <div className="mt-2 overflow-auto"><table className="w-full text-left text-sm"><thead><tr className="border-b dark:border-slate-700"><th className="py-2">Path</th><th>Distance</th><th>Relationship</th></tr></thead><tbody>{impact.impacted_files.map(f=><tr key={f.path} className="border-b dark:border-slate-800"><td className="break-all py-2 pr-3">{f.path}</td><td>{f.distance}</td><td>{f.direct ? "Direct" : "Transitive"}</td></tr>)}</tbody></table></div> : <p className="mt-2 text-sm text-slate-500">No downstream files were returned.</p>}</div>
      </div>}
    </Panel>}
  </div>;
}







