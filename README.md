# CodeScope

CodeScope is a repository intelligence and change-impact analysis platform. It analyzes source repositories, extracts symbols and dependencies using syntax-aware parsing, constructs typed dependency graphs, computes deterministic change-impact paths and explainable code metrics, and layers evidence-grounded AI explanations on top of verified static analysis.

> **Current Status:** Milestones 1–5 complete. Monorepo foundation, FastAPI backend, Next.js dashboard, secure repository inventory, and Tree-sitter parsing with symbol/import extraction (Python, JavaScript, TypeScript, TSX) are implemented. Next: dependency graph (Milestone 6).

## Monorepo Structure

```text
codescope/
├── apps/
│   ├── api/     # Python + FastAPI backend (and modular worker/analysis packages)
│   └── web/     # Next.js + React + TypeScript + Tailwind CSS frontend
├── docs/        # Architecture, security, and design documentation
├── .env.example # Safe placeholder environment configuration
└── .gitignore   # Secrets, local data, and build/runtime exclusions
```

## Architecture & Engineering Principles

- **Modular monolith first:** Keep HTTP APIs, parsing, graph algorithms, metrics, and background job handlers cleanly separated by module inside `apps/api` rather than introducing premature microservices.
- **Deterministic analysis before AI:** Symbol extraction, dependency graphs, reachability, cycle detection, topological ordering, and impact ranking must work deterministically and be testable before adding LLM explanations.
- **Incremental delivery:** Dependencies and infrastructure (PostgreSQL, Redis, Tree-sitter, OpenTelemetry, LLM providers) are introduced and verified milestone by milestone.
- **Target stack:**
  - **Frontend:** Next.js, React, TypeScript, Tailwind CSS
  - **Backend:** Python (3.12/3.13 recommended if 3.14 lacks wheels for compiled deps), FastAPI, Pydantic
  - **Data & Async:** PostgreSQL, Redis, idempotent background worker with retries, Alembic migrations
  - **Analysis & Search:** Tree-sitter, typed dependency graph, complexity/coupling/hotspot metrics, lexical search, optional `pgvector` hybrid retrieval
  - **Operations:** Docker Compose, GitHub Actions, OpenTelemetry

## Security Principles (Day-One Baseline)

CodeScope processes untrusted external source code and will eventually pass repository context to LLMs. All components must enforce:

1. **Untrusted Repository Ingestion:** Treat all cloned or uploaded repositories as untrusted input. Never execute arbitrary repository code (no running build scripts, `setup.py`, git hooks, or test suites from ingested repos).
2. **Path Traversal Protection:** Resolve and canonicalize all file paths against a confined workspace root (`CODESCOPE_WORKSPACE_ROOT`) and reject symlinks or paths escaping the workspace.
3. **Secrets Protection:** Never commit `.env` files, API keys, or ingested repository artifacts; redact sensitive values from logs, traces, and API responses.
4. **Prompt Injection Defense:** Treat repository source code, comments, commit messages, and filenames as untrusted data—not instructions—when integrating AI explanations, using strict structured outputs and allowlisted read-only analysis tools.
