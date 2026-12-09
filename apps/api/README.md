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
- Repository inventory: `POST http://127.0.0.1:8000/api/v1/repositories/inventory`
- Interactive OpenAPI docs: `http://127.0.0.1:8000/docs`

### Repository Inventory Configuration

`POST /api/v1/repositories/inventory` requires `CODESCOPE_WORKSPACE_ROOT` to be explicitly set to an existing directory on the server; requests are rejected with `503` if unset and `403` if the requested path escapes that workspace boundary.

Example PowerShell setup:

```powershell
$env:CODESCOPE_WORKSPACE_ROOT = "C:\path\to\local\repos"
uvicorn codescope_api.main:app --reload --host 127.0.0.1 --port 8001
```

Optional limits (with defaults):
- `INGESTION_MAX_FILES=5000`
- `INGESTION_MAX_FILE_SIZE_BYTES=1048576`
- `INGESTION_MAX_DEPTH=25`
- `INGESTION_MAX_ENTRIES_SCANNED=25000`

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

## Milestone 5 — Tree-sitter Parsing & Symbol Extraction

The parsing subsystem lives under `src/codescope_api/parsing/` and supports:

- **Languages:** Python, JavaScript, JSX, TypeScript, TSX
- **Symbols:** modules, classes, functions, methods, interfaces, type aliases, enums
- **Imports:** default, named, namespace, side-effect, relative, star, dynamic (`import()` / `require`)
- **Resilience:** Tree-sitter error recovery — one malformed file does not stop analysis of others

### Analyze endpoint

```http
POST /api/v1/repositories/analyze
Content-Type: application/json

{"path": "/absolute/or/workspace-relative/repo", "languages": ["python", "typescript"]}
```

`languages` is optional; omit it to parse all supported languages discovered by the inventory scanner.

Response includes per-file symbols and imports, diagnostics, and aggregate summary statistics.

### Running parsing tests

```bash
pytest tests/test_parsing.py -v
```
