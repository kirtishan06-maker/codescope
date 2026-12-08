# CodeScope API (`apps/api`)

FastAPI backend service for CodeScope. Currently implements the Milestone 2 foundation: typed settings, CORS configuration, and the `GET /api/v1/health` endpoint.

## Prerequisites

- Python `3.12`, `3.13`, or `3.14` (foundation verified on Python `3.14.0`; if future compiled dependencies lack 3.14 wheels, use Python `3.12` or `3.13`).

## Setup & Installation

Run all commands from `apps/api`:

```powershell
cd apps/api
```

Create the virtual environment (if it does not already exist) and activate it:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

On macOS/Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install runtime and development dependencies in editable mode:

```powershell
python -m pip install -e ".[dev]"
```

## Running the API

Start the development server on loopback (`127.0.0.1:8000`):

```powershell
uvicorn codescope_api.main:app --reload --host 127.0.0.1 --port 8000
```

Available endpoints:
- Health check: `GET http://127.0.0.1:8000/api/v1/health`
- Interactive OpenAPI docs: `http://127.0.0.1:8000/docs`

## Tests & Quality Checks

Run from `apps/api` with `.venv` activated:

```powershell
# Automated tests
pytest

# Lint and formatting checks
ruff check .
ruff format --check .

# Static type checking
mypy
```
