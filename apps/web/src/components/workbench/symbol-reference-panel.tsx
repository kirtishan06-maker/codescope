
"use client";

import { useState, type FormEvent } from "react";
import {
  searchSymbolReferences,
  type SymbolReferenceResponse,
} from "@/lib/api/workbench";

interface SymbolReferencePanelProps {
  path: string;
}

export function SymbolReferencePanel({
  path,
}: SymbolReferencePanelProps) {
  const [query, setQuery] = useState("");
  const [result, setResult] = useState<SymbolReferenceResponse | null>(
    null,
  );
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (busy) return;

    const trimmedQuery = query.trim();

    setError("");
    setResult(null);

    if (!path.trim()) {
      setError("Select a repository before searching.");
      return;
    }

    if (!trimmedQuery) {
      setError("Enter an identifier to search.");
      return;
    }

    setBusy(true);

    try {
      const response = await searchSymbolReferences(
        path,
        trimmedQuery,
      );

      if (!response.ok) {
        setError(response.message);
        return;
      }

      setResult(response.data);
    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "Reference search failed.",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <section
      className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900"
      aria-labelledby="symbol-reference-heading"
    >
      <h2
        id="symbol-reference-heading"
        className="mb-3 text-lg font-semibold"
      >
        Symbol Reference Search
      </h2>

      <form onSubmit={submit} className="flex flex-wrap gap-3">
        <input
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder="Identifier, e.g. greet"
          aria-label="Identifier to search"
          aria-describedby="symbol-reference-help"
          autoComplete="off"
          spellCheck={false}
          disabled={busy}
          className="min-w-0 flex-1 rounded-lg border border-slate-300 bg-transparent px-3 py-2 disabled:opacity-60 dark:border-slate-700"
        />

        <button
          type="submit"
          disabled={busy || !path.trim()}
          className="rounded-lg bg-indigo-600 px-4 py-2 font-medium text-white disabled:cursor-not-allowed disabled:opacity-60"
        >
          {busy ? "Searching…" : "Find references"}
        </button>
      </form>

      <p
        id="symbol-reference-help"
        className="mt-2 text-xs text-slate-500"
      >
        Search for identifier occurrences throughout the selected
        repository.
      </p>

      {error && (
        <p
          role="alert"
          className="mt-3 text-sm text-rose-700 dark:text-rose-400"
        >
          {error}
        </p>
      )}

      {busy && (
        <p role="status" className="mt-3 text-sm text-slate-500">
          Searching repository references…
        </p>
      )}

      {result && !busy && (
        <div className="mt-4">
          <p className="text-sm">
            {result.total_matches} lexical occurrence(s)
            {result.truncated
              ? " — displayed results limited."
              : ""}
          </p>

          <div className="mt-3 max-h-96 space-y-3 overflow-auto">
            {result.references.map((item, index) => (
              <article
                key={`${item.relative_path}:${item.line}:${item.column}:${index}`}
                className="rounded-lg border border-slate-200 p-3 dark:border-slate-700"
              >
                <p className="break-all text-sm font-medium">
                  {item.relative_path}:{item.line}:{item.column}
                </p>

                <pre className="mt-1 whitespace-pre-wrap break-all text-xs text-slate-600 dark:text-slate-300">
                  {item.context}
                </pre>
              </article>
            ))}

            {result.references.length === 0 && (
              <p className="text-sm text-slate-500">
                No occurrences found.
              </p>
            )}
          </div>
        </div>
      )}

      <p className="mt-3 text-xs text-slate-500">
        Lexical identifier matches; comments and declarations may
        also match. This is not semantic call resolution.
      </p>
    </section>
  );
}
