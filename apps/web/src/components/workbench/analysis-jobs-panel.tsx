"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  getAnalysisHistory,
  getAnalysisJob,
  isRepositoryAnalysis,
  listAnalysisHistory,
  submitAnalysisJob,
  type AnalysisHistory,
  type RepositoryAnalysis,
} from "@/lib/api/workbench";

type Props = {
  path: string;
  onLoaded: (path: string, analysis: RepositoryAnalysis) => void;
};

function wait(ms: number, signal: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    if (signal.aborted) {
      reject(new DOMException("Polling stopped.", "AbortError"));
      return;
    }

    const timer = setTimeout(() => {
      signal.removeEventListener("abort", abort);
      resolve();
    }, ms);

    function abort() {
      clearTimeout(timer);
      signal.removeEventListener("abort", abort);
      reject(new DOMException("Polling stopped.", "AbortError"));
    }

    signal.addEventListener("abort", abort, { once: true });
  });
}

export function AnalysisJobsPanel({ path, onLoaded }: Props) {
  const controllerRef = useRef<AbortController | null>(null);
  const [busy, setBusy] = useState(false);
  const [historyBusy, setHistoryBusy] = useState(false);
  const [history, setHistory] = useState<AnalysisHistory[]>([]);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const refreshHistory = useCallback(async () => {
    setHistoryBusy(true);
    try {
      const result = await listAnalysisHistory(20);
      if (!result.ok) {
        setError(result.message);
        return;
      }
      setHistory(result.data);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load history.");
    } finally {
      setHistoryBusy(false);
    }
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void refreshHistory();
    }, 0);

    return () => {
      window.clearTimeout(timer);
      controllerRef.current?.abort();
    };
  }, [refreshHistory]);

  async function startJob() {
    if (!path.trim()) {
      setError("Enter a repository path above first.");
      return;
    }

    controllerRef.current?.abort();
    const controller = new AbortController();
    controllerRef.current = controller;

    setBusy(true);
    setError("");
    setNotice("");

    try {
      const accepted = await submitAnalysisJob(path.trim(), {
        signal: controller.signal,
      });

      if (!accepted.ok) throw new Error(accepted.message);

      setNotice(`Job ${accepted.data.id} queued. Waiting for analysisâ€¦`);

      // Poll for up to ten minutes.
      for (let attempt = 0; attempt < 500; attempt++) {
        await wait(1200, controller.signal);

        const result = await getAnalysisJob(accepted.data.id, {
          signal: controller.signal,
        });

        if (!result.ok) throw new Error(result.message);

        const job = result.data;

        if (job.status === "failed") {
          const detail = job.analysis_data.error;
          throw new Error(
            typeof detail === "string" ? detail : "Background analysis failed.",
          );
        }

        if (job.status === "completed") {
          if (!isRepositoryAnalysis(job.analysis_data)) {
            throw new Error("The completed job returned invalid analysis data.");
          }

          onLoaded(path.trim(), job.analysis_data);
          setNotice("Background analysis completed successfully.");
          await refreshHistory();
          return;
        }

        setNotice(`Job ${job.id}: ${job.status}â€¦`);
      }

      throw new Error("Polling timed out after ten minutes. The server job may still be running.");
    } catch (e) {
      if (e instanceof Error && e.name === "AbortError") {
        setNotice("Browser polling stopped. The server job may continue running.");
      } else {
        setError(e instanceof Error ? e.message : "Background analysis failed.");
      }
    } finally {
      if (controllerRef.current === controller) {
        controllerRef.current = null;
        setBusy(false);
      }
    }
  }

  async function loadHistory(id: string) {
    setError("");
    setNotice("");

    try {
      const result = await getAnalysisHistory(id);
      if (!result.ok) throw new Error(result.message);

      const entry = result.data;

      if (entry.status !== "completed") {
        throw new Error(`This history entry is ${entry.status}, not completed.`);
      }

      if (!isRepositoryAnalysis(entry.analysis_data)) {
        throw new Error("History entry does not contain valid repository analysis.");
      }

      // History stores the repository name, not necessarily its original absolute path.
      onLoaded(entry.repository_name, entry.analysis_data);
      setNotice(`Loaded saved analysis for ${entry.repository_name}.`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load history entry.");
    }
  }

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
      <h2 className="mb-3 text-lg font-semibold">Background Jobs & History</h2>

      <div className="flex flex-wrap gap-3">
        <button
          type="button"
          onClick={startJob}
          disabled={busy || !path.trim()}
          className="rounded-lg bg-indigo-600 px-4 py-2 font-medium text-white disabled:opacity-50"
        >
          {busy ? "Analysis runningâ€¦" : "Analyze in background"}
        </button>

        {busy && (
          <button
            type="button"
            onClick={() => controllerRef.current?.abort()}
            className="rounded-lg border px-4 py-2 text-sm dark:border-slate-700"
          >
            Stop polling
          </button>
        )}

        <button
          type="button"
          onClick={() => void refreshHistory()}
          disabled={historyBusy}
          className="rounded-lg border px-4 py-2 text-sm disabled:opacity-50 dark:border-slate-700"
        >
          {historyBusy ? "Refreshingâ€¦" : "Refresh history"}
        </button>
      </div>

      {notice && <p role="status" className="mt-3 text-sm text-emerald-700 dark:text-emerald-300">{notice}</p>}
      {error && <p role="alert" className="mt-3 rounded-lg bg-rose-50 p-3 text-sm text-rose-800 dark:bg-rose-950 dark:text-rose-200">{error}</p>}

      <div className="mt-5">
        <h3 className="font-medium">Recent analyses</h3>

        {history.length === 0 ? (
          <p className="mt-2 text-sm text-slate-500">No history entries found.</p>
        ) : (
          <ul className="mt-3 divide-y dark:divide-slate-800">
            {history.map((entry) => (
              <li key={entry.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
                <div className="min-w-0">
                  <p className="break-all text-sm font-medium">{entry.repository_name}</p>
                  <p className="text-xs text-slate-500">
                    {entry.status} Â· {new Date(entry.created_at).toLocaleString()}
                  </p>
                  <p className="text-xs text-slate-400">Job ID: {entry.id}</p>
                </div>
                <button
                  type="button"
                  onClick={() => void loadHistory(entry.id)}
                  className="rounded-lg border px-3 py-2 text-sm dark:border-slate-700"
                >
                  Load analysis
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}