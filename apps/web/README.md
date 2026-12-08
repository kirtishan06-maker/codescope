# CodeScope Web (`apps/web`)

Next.js App Router frontend for CodeScope. Currently implements the Milestone 3 foundation: responsive application shell, accessible navigation, Overview empty state, and live `GET /api/v1/health` integration.

## Prerequisites

- Node.js `20+` (verified with `v24.17.0`)
- `npm` (verified with `11.13.0`)

## Setup & Installation

Run commands from `apps/web`:

```powershell
cd apps/web
npm install
```

## Configuration

The frontend reads `NEXT_PUBLIC_API_BASE_URL` and defaults to `http://127.0.0.1:8001` for local development.

To override it locally, copy `.env.example` to `.env.local` inside `apps/web`:

```powershell
Copy-Item .env.example .env.local
```

## Running Locally

Start the FastAPI backend on port `8001` (from `apps/api` with `.venv` activated):

```powershell
uvicorn codescope_api.main:app --reload --host 127.0.0.1 --port 8001
```

Then start the Next.js development server (from `apps/web`):

```powershell
npm run dev
```

Open `http://localhost:3000` in your browser. Note that the backend CORS default allows `http://localhost:3000`.

## Linting, Type-Checking, and Production Build

```powershell
# ESLint check
npm run lint

# TypeScript type-check
npm run typecheck

# Production build
npm run build

# Serve production build locally
npm run start
```
