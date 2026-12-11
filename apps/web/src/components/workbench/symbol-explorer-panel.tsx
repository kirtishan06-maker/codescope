
"use client";

import { useCallback, useState } from "react";
import {
  browseRepositorySymbols,
  type RepositorySymbol,
  type SymbolBrowseResponse,
} from "@/lib/api/workbench";

interface SymbolExplorerPanelProps {
  repositoryPath?: string;
}

const PAGE_SIZE = 25;

export default function SymbolExplorerPanel({
  repositoryPath = "",
}: SymbolExplorerPanelProps) {
  const [path, setPath] = useState(repositoryPath);
  const [query, setQuery] = useState("");
  const [kind, setKind] = useState("");
  const [language, setLanguage] = useState("");
  const [filePath, setFilePath] = useState("");

  const [page, setPage] = useState(1);
  const [result, setResult] = useState<SymbolBrowseResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const browse = useCallback(
    async (requestedPage = 1) => {
      if (!path.trim()) {
        setError("Enter a repository path first.");
        return;
      }

      setLoading(true);
      setError("");

      try {
        const response = await browseRepositorySymbols({
          path: path.trim(),
          query: query.trim() || undefined,
          kind: kind || undefined,
          language: language.trim() || undefined,
          file_path: filePath.trim() || undefined,
          page: requestedPage,
          page_size: PAGE_SIZE,
        });

        if (!response.ok) {
          setError(
            response.message || "Unable to browse repository symbols.",
          );
          setResult(null);
          return;
        }

        setResult(response.data);
        setPage(requestedPage);
      } catch {
        setError("An unexpected error occurred while browsing symbols.");
        setResult(null);
      } finally {
        setLoading(false);
      }
    },
    [path, query, kind, language, filePath],
  );

  function handleSearch() {
    void browse(1);
  }

  function handlePrevious() {
    if (page > 1) {
      void browse(page - 1);
    }
  }

  function handleNext() {
    if (result && page < result.total_pages) {
      void browse(page + 1);
    }
  }

  return (
    <section className="space-y-5 rounded-xl border border-border bg-card p-5">
      <header>
        <h2 className="text-lg font-semibold">Symbol Explorer</h2>
        <p className="mt-1 text-sm text-muted-foreground">
          Browse extracted definitions across your repository.
        </p>
      </header>

      <div className="grid gap-3">
        <label className="grid gap-1 text-sm">
          Repository path
          <input
            value={path}
            onChange={(event) => setPath(event.target.value)}
            placeholder="Absolute repository path"
            className="rounded-md border border-border bg-background px-3 py-2"
          />
        </label>

        <label className="grid gap-1 text-sm">
          Symbol search
          <input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search symbol name or qualified name"
            className="rounded-md border border-border bg-background px-3 py-2"
          />
        </label>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <label className="grid gap-1 text-sm">
            Symbol kind
            <select
              value={kind}
              onChange={(event) => setKind(event.target.value)}
              className="rounded-md border border-border bg-background px-3 py-2"
            >
              <option value="">All kinds</option>
              <option value="function">Function</option>
              <option value="class">Class</option>
              <option value="method">Method</option>
              <option value="variable">Variable</option>
              <option value="constant">Constant</option>
            </select>
          </label>

          <label className="grid gap-1 text-sm">
            Language
            <input
              value={language}
              onChange={(event) => setLanguage(event.target.value)}
              placeholder="e.g. python"
              className="rounded-md border border-border bg-background px-3 py-2"
            />
          </label>

          <label className="grid gap-1 text-sm">
            File path contains
            <input
              value={filePath}
              onChange={(event) => setFilePath(event.target.value)}
              placeholder="e.g. src/"
              className="rounded-md border border-border bg-background px-3 py-2"
            />
          </label>
        </div>

        <div>
          <button
            type="button"
            onClick={handleSearch}
            disabled={loading}
            className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground disabled:cursor-not-allowed disabled:opacity-50"
          >
            {loading ? "Searching..." : "Browse symbols"}
          </button>
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-md border border-destructive/40 bg-destructive/5 p-3 text-sm text-destructive"
        >
          {error}
        </div>
      )}

      {result && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 text-sm text-muted-foreground">
            <span>
              Repository: <strong>{result.repository}</strong>
            </span>
            <span>
              {result.total} symbols · Page {result.page} of{" "}
              {result.total_pages}
            </span>
          </div>

          {result.results.length === 0 ? (
            <p className="rounded-md border border-border p-4 text-sm text-muted-foreground">
              No symbols matched the selected filters.
            </p>
          ) : (
            <div className="divide-y divide-border rounded-md border border-border">
              {result.results.map((symbol, index) => (
                <SymbolRow
                  key={`${symbol.relative_path ?? "file"}-${symbol.start_line ?? 0}-${symbol.qualified_name ?? symbol.name}-${index}`}
                  symbol={symbol}
                />
              ))}
            </div>
          )}

          <div className="flex items-center justify-between">
            <button
              type="button"
              onClick={handlePrevious}
              disabled={loading || page <= 1}
              className="rounded-md border border-border px-3 py-2 text-sm disabled:opacity-40"
            >
              Previous
            </button>

            <span className="text-sm text-muted-foreground">
              Page {result.page} / {result.total_pages}
            </span>

            <button
              type="button"
              onClick={handleNext}
              disabled={loading || page >= result.total_pages}
              className="rounded-md border border-border px-3 py-2 text-sm disabled:opacity-40"
            >
              Next
            </button>
          </div>
        </div>
      )}
    </section>
  );
}

function SymbolRow({ symbol }: { symbol: RepositorySymbol }) {
  return (
    <article className="space-y-1 p-4">
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-mono text-sm font-semibold">
          {symbol.qualified_name || symbol.name}
        </span>

        {symbol.kind && (
          <span className="rounded-full border border-border px-2 py-0.5 text-xs text-muted-foreground">
            {symbol.kind}
          </span>
        )}

        {symbol.language && (
          <span className="rounded-full bg-muted px-2 py-0.5 text-xs text-muted-foreground">
            {symbol.language}
          </span>
        )}
      </div>

      <p className="break-all text-xs text-muted-foreground">
        {symbol.relative_path || "Unknown file"}
        {typeof symbol.start_line === "number" &&
          ` : line ${symbol.start_line}`}
      </p>
    </article>
  );
}
