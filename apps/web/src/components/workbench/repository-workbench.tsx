

"use client";

import {
  useEffect,
  useMemo,
  useState,
  type FormEvent,
  type ReactNode,
} from "react";
import Link from "next/link";
import { AnalysisJobsPanel } from "@/components/workbench/analysis-jobs-panel";
import { SymbolReferencePanel } from "@/components/workbench/symbol-reference-panel";
import SymbolExplorerPanel from "@/components/workbench/symbol-explorer-panel";
import {
  analyzeGraph,
  analyzeImpact,
  analyzeRepository,
  searchRepositorySymbols,
  type GraphResult,
  type ImpactResult,
  type RepositoryAnalysis,
  type RepositorySymbol,
} from "@/lib/api/workbench";

type Mode = "repositories" | "dependencies" | "impact";

const STORAGE_KEY = "codescope:m8:workspace";

function readWorkspace(): {
  path: string;
  analysis: RepositoryAnalysis;
} | null {
  try {
    const raw = sessionStorage.getItem(STORAGE_KEY);
    if (!raw) return null;

    const value = JSON.parse(raw) as {
      path?: unknown;
      analysis?: RepositoryAnalysis;
    };

    if (
      typeof value.path === "string" &&
      value.analysis &&
      Array.isArray(value.analysis.files)
    ) {
      return { path: value.path, analysis: value.analysis };
    }
  } catch {
    // Ignore stale or malformed session data.
  }

  return null;
}

function saveWorkspace(path: string, analysis: RepositoryAnalysis) {
  try {
    sessionStorage.setItem(
      STORAGE_KEY,
      JSON.stringify({ path, analysis }),
    );
  } catch {
    // Storage may be unavailable.
  }
}

function Panel({
  title,
  children,
}: {
  title: string;
  children: ReactNode;
}) {
  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
      <h2 className="mb-3 text-lg font-semibold">{title}</h2>
      {children}
    </section>
  );
}

function ErrorBox({ message }: { message: string }) {
  return (
    <div
      role="alert"
      className="rounded-lg border border-rose-300 bg-rose-50 p-3 text-sm text-rose-800 dark:border-rose-900 dark:bg-rose-950 dark:text-rose-200"
    >
      {message}
    </div>
  );
}

function Stat({
  label,
  value,
}: {
  label: string;
  value: string | number;
}) {
  return (
    <div className="rounded-lg bg-slate-50 p-4 dark:bg-slate-800">
      <div className="text-sm text-slate-500">{label}</div>
      <div className="mt-1 text-2xl font-semibold">{value}</div>
    </div>
  );
}

function SymbolResult({ symbol }: { symbol: RepositorySymbol }) {
  return (
    <article className="rounded-lg border border-slate-200 p-4 dark:border-slate-700">
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="break-all font-semibold">{symbol.name}</h3>

        {symbol.kind && (
          <span className="rounded-full bg-indigo-50 px-2 py-1 text-xs text-indigo-700 dark:bg-indigo-950 dark:text-indigo-200">
            {symbol.kind}
          </span>
        )}

        {symbol.is_exported !== undefined && (
          <span className="rounded-full bg-slate-100 px-2 py-1 text-xs dark:bg-slate-800">
            {symbol.is_exported ? "Exported" : "Not exported"}
          </span>
        )}
      </div>

      {symbol.qualified_name &&
        symbol.qualified_name !== symbol.name && (
          <p className="mt-1 break-all text-sm text-slate-500">
            {symbol.qualified_name}
          </p>
        )}

      <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-500">
        {symbol.relative_path && (
          <span className="break-all">{symbol.relative_path}</span>
        )}

        {symbol.language && <span>{symbol.language}</span>}

        {symbol.start_line !== undefined && (
          <span>
            Line {symbol.start_line}
            {symbol.end_line !== undefined &&
            symbol.end_line !== symbol.start_line
              ? `â€“${symbol.end_line}`
              : ""}
          </span>
        )}
      </div>
    </article>
  );
}

export function RepositoryWorkbench({
  mode,
}: {
  mode: Mode;
}) {
  const [path, setPath] = useState("");
  const [analysis, setAnalysis] =
    useState<RepositoryAnalysis | null>(null);
  const [graph, setGraph] = useState<GraphResult | null>(null);
  const [impact, setImpact] = useState<ImpactResult | null>(null);
  const [changed, setChanged] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  // M13 symbol-search state
  const [symbolQuery, setSymbolQuery] = useState("");
  const [symbolKind, setSymbolKind] = useState("");
  const [symbolLanguage, setSymbolLanguage] = useState("");
  const [symbolFilePath, setSymbolFilePath] = useState("");
  const [symbolExact, setSymbolExact] = useState(false);
  const [symbolBusy, setSymbolBusy] = useState(false);
  const [symbolError, setSymbolError] = useState("");
  const [symbolNotice, setSymbolNotice] = useState("");
  const [symbolResults, setSymbolResults] =
    useState<RepositorySymbol[] | null>(null);
  const [symbolTotal, setSymbolTotal] = useState(0);

  useEffect(() => {
    const saved = readWorkspace();

    if (saved) {
      // Restoring tab state from sessionStorage is intentional.
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setPath(saved.path);
      setAnalysis(saved.analysis);
    }
  }, []);

  function clearWorkspace() {
    try {
      sessionStorage.removeItem(STORAGE_KEY);
    } catch {
      // Storage may be unavailable.
    }

    setPath("");
    setAnalysis(null);
    setGraph(null);
    setImpact(null);
    setChanged("");
    setError("");
    setNotice("");
    setSymbolQuery("");
    setSymbolResults(null);
    setSymbolTotal(0);
    setSymbolError("");
    setSymbolNotice("Workspace cleared for this browser tab.");
  }

  function handleBackgroundAnalysisLoaded(
    loadedPath: string,
    loadedAnalysis: RepositoryAnalysis,
  ) {
    setPath(loadedPath);
    setAnalysis(loadedAnalysis);
    setGraph(null);
    setImpact(null);
    setChanged("");
    setError("");
    setSymbolResults(null);
    setSymbolTotal(0);
    setSymbolError("");
    saveWorkspace(loadedPath, loadedAnalysis);
    setNotice("Analysis loaded into the current workspace.");
  }

  const diagnostics = useMemo(
    () =>
      analysis?.files.reduce(
        (sum, file) => sum + file.diagnostics.length,
        0,
      ) ?? 0,
    [analysis],
  );

  async function runRepositoryAnalysis(event: FormEvent) {
    event.preventDefault();

    if (busy || symbolBusy) return;

    setError("");
    setNotice("");
    setGraph(null);
    setImpact(null);
    setSymbolResults(null);
    setSymbolTotal(0);

    if (!path.trim()) {
      setError(
        "Enter an absolute repository path allowed by the backend workspace configuration.",
      );
      return;
    }

    setBusy(true);

    try {
      const result = await analyzeRepository(path.trim());

      if (!result.ok) {
        setError(result.message);
        return;
      }

      setGraph(null);
      setImpact(null);
      setChanged("");
      setAnalysis(result.data);
      saveWorkspace(path.trim(), result.data);
      setNotice(
        "Repository analysis completed and saved for this browser tab.",
      );
    } catch (e) {
      setError(
        e instanceof Error ? e.message : "Analysis failed.",
      );
    } finally {
      setBusy(false);
    }
  }

  async function runSymbolSearch(event: FormEvent) {
    event.preventDefault();

    if (busy || symbolBusy) return;

    setSymbolError("");
    setSymbolNotice("");
    setSymbolResults(null);
    setSymbolTotal(0);

    if (!analysis) {
      setSymbolError("Analyze a repository before searching symbols.");
      return;
    }

    if (!symbolQuery.trim()) {
      setSymbolError("Enter a symbol name or search query.");
      return;
    }

    setSymbolBusy(true);

    try {
      const result = await searchRepositorySymbols({
        path: path.trim(),
        query: symbolQuery.trim(),
        exact: symbolExact,
        kind: symbolKind || undefined,
        language: symbolLanguage || undefined,
        file_path: symbolFilePath.trim() || undefined,
        limit: 100,
      });

      if (!result.ok) {
        setSymbolError(result.message);
        return;
      }

      setSymbolResults(result.data.results);
      setSymbolTotal(result.data.total_matches);
      setSymbolNotice(
        `Search completed. ${result.data.total_matches} matching symbol(s) found.`,
      );
    } catch (e) {
      setSymbolError(
        e instanceof Error
          ? e.message
          : "Symbol search failed.",
      );
    } finally {
      setSymbolBusy(false);
    }
  }

  async function runGraph() {
    if (!analysis || busy || symbolBusy) return;

    setBusy(true);
    setError("");
    setNotice("");
    setGraph(null);

    try {
      const result = await analyzeGraph(analysis);

      if (!result.ok) {
        setError(result.message);
      } else {
        setGraph(result.data);
        setNotice("Dependency graph calculated.");
      }
    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "Graph analysis failed.",
      );
    } finally {
      setBusy(false);
    }
  }

  async function runImpact(event: FormEvent) {
    event.preventDefault();

    if (!analysis || busy || symbolBusy) return;

    const changedFiles = [
      ...new Set(
        changed
          .split(/\r?\n/)
          .map((s) => s.trim().replace(/\\/g, "/"))
          .filter(Boolean),
      ),
    ];

    if (!changedFiles.length) {
      setError(
        "Enter at least one changed file path, one per line.",
      );
      return;
    }

    const known = new Set(
      analysis.files.map((f) =>
        f.relative_path.replace(/\\/g, "/"),
      ),
    );

    const unknown = changedFiles.filter((f) => !known.has(f));

    if (unknown.length) {
      setError(
        `These paths were not found in the analyzed repository: ${unknown.join(", ")}`,
      );
      return;
    }

    setBusy(true);
    setError("");
    setNotice("");
    setImpact(null);

    try {
      const result = await analyzeImpact(analysis, changedFiles);

      if (!result.ok) {
        setError(result.message);
      } else {
        setImpact(result.data);
        setNotice("Change impact calculated.");
      }
    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "Impact analysis failed.",
      );
    } finally {
      setBusy(false);
    }
  }

  const headings: Record<Mode, string> = {
    repositories: "Repository analysis",
    dependencies: "Dependency graph",
    impact: "Change impact",
  };

  return (
    <div className="mx-auto w-full max-w-6xl space-y-6">
      <header>
        <p className="text-sm font-medium uppercase tracking-wide text-indigo-600">
          CodeScope Â· Milestone 14
        </p>

        <h1 className="mt-1 text-3xl font-bold tracking-tight">
          {headings[mode]}
        </h1>

        <p className="mt-2 text-slate-600 dark:text-slate-300">
          Run real FastAPI-backed analysis against a repository
          path permitted by your configured workspace.
        </p>
      </header>

      {error && <ErrorBox message={error} />}

      {notice && (
        <p
          role="status"
          className="rounded-lg bg-emerald-50 p-3 text-sm text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200"
        >
          {notice}
        </p>
      )}

      {mode === "repositories" && (
        <Panel title="Analyze local repository">
          <form
            onSubmit={runRepositoryAnalysis}
            className="space-y-3"
          >
            <label
              htmlFor="repo-path"
              className="block text-sm font-medium"
            >
              Absolute path on the API server
            </label>

            <input
              id="repo-path"
              value={path}
              onChange={(e) => setPath(e.target.value)}
              placeholder="C:\workspace\my-project"
              className="w-full rounded-lg border border-slate-300 bg-transparent px-3 py-2 outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-200 dark:border-slate-700"
            />

            <p className="text-xs text-slate-500">
              This path is resolved by the backend machine, not
              the browser. The API restricts it to its configured
              workspace root.
            </p>

            <button
              disabled={busy || symbolBusy}
              className="rounded-lg bg-indigo-600 px-4 py-2 font-medium text-white disabled:cursor-not-allowed disabled:opacity-60"
            >
              {busy ? "Analyzingâ€¦" : "Analyze repository"}
            </button>
          </form>
        </Panel>
      )}

      {mode === "repositories" && (
        <AnalysisJobsPanel
          path={path}
          onLoaded={handleBackgroundAnalysisLoaded}
        />
      )}

      {mode !== "repositories" && !analysis && (
        <Panel title="No analyzed repository">
          <p className="text-sm text-slate-600 dark:text-slate-300">
            Analyze a repository first. The result is kept in
            this browser tabâ€™s session storage.
          </p>

          <Link
            className="mt-3 inline-block text-indigo-600 underline"
            href="/repositories"
          >
            Go to Repositories
          </Link>
        </Panel>
      )}

      {analysis && (
        <Panel title={`Current workspace: ${analysis.root_name}`}>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <Stat
              label="Files analyzed"
              value={analysis.summary.analyzed_files}
            />
            <Stat
              label="Symbols"
              value={analysis.summary.total_symbols}
            />
            <Stat
              label="Imports"
              value={analysis.summary.total_imports}
            />
            <Stat label="Diagnostics" value={diagnostics} />
          </div>

          <p className="mt-3 break-all text-xs text-slate-500">
            {path}
          </p>

          <button
            type="button"
            onClick={clearWorkspace}
            disabled={busy || symbolBusy}
            className="mt-3 rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 disabled:opacity-50"
          >
            Clear workspace
          </button>

          {mode === "repositories" && (
            <div className="mt-4 flex flex-wrap gap-3">
              <Link
                href="/dependencies"
                className="rounded-lg border px-4 py-2 text-sm dark:border-slate-700"
              >
                Explore dependencies â†’
              </Link>

              <Link
                href="/impact"
                className="rounded-lg border px-4 py-2 text-sm dark:border-slate-700"
              >
                Run impact analysis â†’
              </Link>
            </div>
          )}
        </Panel>
      )}

      {/* M13 Symbol Search */}
      {mode === "repositories" && analysis && (
        <Panel title="M13 Â· Symbol search">
          <p className="mb-4 text-sm text-slate-600 dark:text-slate-300">
            Search parsed repository symbols by name, with
            optional kind, language, and file-path filters.
          </p>

          <form
            onSubmit={runSymbolSearch}
            className="space-y-4"
          >
            <div>
              <label
                htmlFor="symbol-query"
                className="mb-1 block text-sm font-medium"
              >
                Symbol name or query
              </label>

              <input
                id="symbol-query"
                value={symbolQuery}
                onChange={(e) => setSymbolQuery(e.target.value)}
                placeholder="Example: RepositoryWorkbench"
                className="w-full rounded-lg border border-slate-300 bg-transparent px-3 py-2 dark:border-slate-700"
              />
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label
                  htmlFor="symbol-kind"
                  className="mb-1 block text-sm font-medium"
                >
                  Symbol kind
                </label>

                <input
                  id="symbol-kind"
                  value={symbolKind}
                  onChange={(e) => setSymbolKind(e.target.value)}
                  placeholder="function, class, method..."
                  className="w-full rounded-lg border border-slate-300 bg-transparent px-3 py-2 dark:border-slate-700"
                />
              </div>

              <div>
                <label
                  htmlFor="symbol-language"
                  className="mb-1 block text-sm font-medium"
                >
                  Language
                </label>

                <input
                  id="symbol-language"
                  value={symbolLanguage}
                  onChange={(e) => setSymbolLanguage(e.target.value)}
                  placeholder="python, typescript..."
                  className="w-full rounded-lg border border-slate-300 bg-transparent px-3 py-2 dark:border-slate-700"
                />
              </div>
            </div>

            <div>
              <label
                htmlFor="symbol-file"
                className="mb-1 block text-sm font-medium"
              >
                File path filter
              </label>

              <input
                id="symbol-file"
                value={symbolFilePath}
                onChange={(e) => setSymbolFilePath(e.target.value)}
                placeholder="Optional: src/components/"
                className="w-full rounded-lg border border-slate-300 bg-transparent px-3 py-2 dark:border-slate-700"
              />
            </div>

            <label className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={symbolExact}
                onChange={(e) => setSymbolExact(e.target.checked)}
              />
              Exact name match
            </label>

            <button
              disabled={symbolBusy || busy}
              className="rounded-lg bg-indigo-600 px-4 py-2 font-medium text-white disabled:cursor-not-allowed disabled:opacity-60"
            >
              {symbolBusy ? "Searchingâ€¦" : "Search symbols"}
            </button>
          </form>

          {symbolError && (
            <div className="mt-4">
              <ErrorBox message={symbolError} />
            </div>
          )}

          {symbolNotice && (
            <p
              role="status"
              className="mt-4 rounded-lg bg-emerald-50 p-3 text-sm text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200"
            >
              {symbolNotice}
            </p>
          )}

          {symbolResults && (
            <div className="mt-5 space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="font-semibold">Search results</h3>
                <span className="text-sm text-slate-500">
                  {symbolTotal} match(es)
                </span>
              </div>

              {symbolResults.length > 0 ? (
                <div className="space-y-3">
                  {symbolResults.map((symbol, index) => (
                    <SymbolResult
                      key={`${symbol.relative_path ?? ""}:${symbol.name}:${symbol.start_line ?? index}`}
                      symbol={symbol}
                    />
                  ))}
                </div>
              ) : (
                <p className="text-sm text-slate-500">
                  No matching symbols were found.
                </p>
              )}
            </div>
          )}
        </Panel>
      )}

      {/* M14 Symbol Reference Search */}
      {mode === "repositories" && analysis && (
        <SymbolReferencePanel path={path} />
      )}

      {/* M15 Symbol Explorer */}
      {mode === "repositories" && analysis && (
        <SymbolExplorerPanel repositoryPath={path} />
      )}

      {mode === "repositories" && analysis && (
        <Panel title="Language breakdown">
          <div className="flex flex-wrap gap-2">
            {Object.entries(analysis.summary.languages).map(
              ([language, count]) => (
                <span
                  key={language}
                  className="rounded-full bg-slate-100 px-3 py-1 text-sm dark:bg-slate-800"
                >
                  {language}: {count}
                </span>
              ),
            )}
          </div>

          {analysis.summary.files_with_syntax_errors > 0 && (
            <p className="mt-3 text-sm text-amber-700">
              Some files contain syntax errors; inspect the parser
              diagnostics in the API response.
            </p>
          )}

          <div className="mt-4 max-h-80 overflow-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b dark:border-slate-700">
                  <th className="py-2">File</th>
                  <th>Language</th>
                  <th>Size</th>
                  <th>Parse</th>
                </tr>
              </thead>

              <tbody>
                {analysis.files.map((file) => (
                  <tr
                    key={file.relative_path}
                    className="border-b last:border-0 dark:border-slate-800"
                  >
                    <td className="break-all py-2 pr-3">
                      {file.relative_path}
                    </td>
                    <td>{file.language}</td>
                    <td>{file.size_bytes.toLocaleString()} B</td>
                    <td>{file.parse_ok ? "OK" : "Issues"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>
      )}

      {mode === "dependencies" && analysis && (
        <Panel title="Build dependency graph">
          <p className="mb-4 text-sm text-slate-600 dark:text-slate-300">
            Import targets are resolved against the returned
            repository inventory using common source extensions
            and index/package conventions. Unresolved imports
            may remain external.
          </p>

          <button
            onClick={runGraph}
            disabled={busy || symbolBusy}
            className="rounded-lg bg-indigo-600 px-4 py-2 font-medium text-white disabled:opacity-60"
          >
            {busy ? "Calculatingâ€¦" : "Analyze dependency graph"}
          </button>

          {graph && (
            <div className="mt-5 space-y-4">
              <div className="grid gap-3 sm:grid-cols-3">
                <Stat label="Graph nodes" value={graph.nodes.length} />
                <Stat label="Edges" value={graph.edges.length} />
                <Stat label="Cycles" value={graph.cycles.length} />
              </div>

              {graph.cycles.length > 0 ? (
                <div>
                  <h3 className="font-semibold">Detected cycles</h3>
                  <ul className="mt-2 list-disc space-y-1 pl-5 text-sm">
                    {graph.cycles.map((cycle, i) => (
                      <li key={i} className="break-all">
                        {cycle.join(" â†’ ")}
                      </li>
                    ))}
                  </ul>
                </div>
              ) : (
                <p className="text-sm text-emerald-700">
                  No dependency cycles reported.
                </p>
              )}

              <div>
                <h3 className="font-semibold">
                  Topological order ({graph.topological_order.length})
                </h3>
                <ol className="mt-2 max-h-72 list-decimal overflow-auto pl-5 text-sm">
                  {graph.topological_order.map((id) => (
                    <li key={id} className="break-all">
                      {id}
                    </li>
                  ))}
                </ol>
              </div>
            </div>
          )}
        </Panel>
      )}

      {mode === "impact" && analysis && (
        <Panel title="Select changed files">
          <form onSubmit={runImpact} className="space-y-3">
            <label
              htmlFor="changed-files"
              className="block text-sm font-medium"
            >
              Repository-relative paths (one per line)
            </label>

            <textarea
              id="changed-files"
              rows={5}
              value={changed}
              onChange={(e) => setChanged(e.target.value)}
              placeholder={"src/module.py\nsrc/routes.ts"}
              className="w-full rounded-lg border border-slate-300 bg-transparent px-3 py-2 font-mono text-sm outline-none focus:border-indigo-500 dark:border-slate-700"
            />

            <button
              disabled={busy || symbolBusy}
              className="rounded-lg bg-indigo-600 px-4 py-2 font-medium text-white disabled:opacity-60"
            >
              {busy ? "Calculatingâ€¦" : "Calculate change impact"}
            </button>
          </form>

          {impact && (
            <div className="mt-5 space-y-4">
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <Stat
                  label="Risk score"
                  value={`${impact.risk_score}/100`}
                />
                <Stat label="Risk level" value={impact.risk_level} />
                <Stat
                  label="Direct dependents"
                  value={impact.direct_count}
                />
                <Stat
                  label="Total impacted"
                  value={impact.total_impacted}
                />
              </div>

              {impact.truncated && (
                <p className="text-sm text-amber-700">
                  Results were truncated at the configured traversal depth.
                </p>
              )}

              {impact.risk_factors.length > 0 && (
                <div>
                  <h3 className="font-semibold">Risk factors</h3>
                  <ul className="list-disc pl-5 text-sm">
                    {impact.risk_factors.map((factor, i) => (
                      <li key={i}>{factor}</li>
                    ))}
                  </ul>
                </div>
              )}

              <div>
                <h3 className="font-semibold">Impacted files</h3>

                {impact.impacted_files.length ? (
                  <div className="mt-2 overflow-auto">
                    <table className="w-full text-left text-sm">
                      <thead>
                        <tr className="border-b dark:border-slate-700">
                          <th className="py-2">Path</th>
                          <th>Distance</th>
                          <th>Relationship</th>
                        </tr>
                      </thead>

                      <tbody>
                        {impact.impacted_files.map((file) => (
                          <tr
                            key={file.path}
                            className="border-b dark:border-slate-800"
                          >
                            <td className="break-all py-2 pr-3">
                              {file.path}
                            </td>
                            <td>{file.distance}</td>
                            <td>
                              {file.direct ? "Direct" : "Transitive"}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <p className="mt-2 text-sm text-slate-500">
                    No downstream files were returned.
                  </p>
                )}
              </div>
            </div>
          )}
        </Panel>
      )}
    </div>
  );
}

