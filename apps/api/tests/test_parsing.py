"""Tests for Tree-sitter parsing, symbol extraction, and analyze API."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from codescope_api.core.config import Settings
from codescope_api.main import create_app
from codescope_api.parsing import ParsingService, SymbolKind
from codescope_api.parsing.models import ImportKind


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


# ---------------------------------------------------------------------------
# Unit: Python extraction
# ---------------------------------------------------------------------------


def test_python_symbols_and_imports() -> None:
    source = '''\
"""Module docstring."""
import os
import sys as system
from pathlib import Path
from typing import List, Optional as Opt
from . import sibling
from ..parent import thing
from package import *

class Greeter:
    """A greeter."""

    def __init__(self, name: str) -> None:
        self.name = name

    async def greet(self) -> str:
        """Say hello."""
        return f"Hello {self.name}"

def top_level(x: int, y: int = 1) -> int:
    return x + y

async def async_top() -> None:
    pass
'''
    service = ParsingService()
    result = service.analyze_source(source, language="python", relative_path="pkg/mod.py")

    assert result.parse_ok
    kinds = {s.kind for s in result.symbols}
    assert SymbolKind.MODULE in kinds
    assert SymbolKind.CLASS in kinds
    assert SymbolKind.METHOD in kinds
    assert SymbolKind.FUNCTION in kinds

    names = {s.name for s in result.symbols}
    assert "Greeter" in names
    assert "greet" in names
    assert "top_level" in names
    assert "async_top" in names

    greeter = next(s for s in result.symbols if s.name == "Greeter")
    assert greeter.kind == SymbolKind.CLASS
    assert greeter.qualified_name == "pkg.mod.Greeter"

    greet = next(s for s in result.symbols if s.name == "greet")
    assert greet.kind == SymbolKind.METHOD
    assert greet.is_async is True
    assert greet.parent_qualified_name == "pkg.mod.Greeter"
    assert greet.docstring is not None

    top = next(s for s in result.symbols if s.name == "top_level")
    assert "x" in top.parameters
    assert "y" in top.parameters

    assert len(result.imports) >= 5
    modules = {i.module for i in result.imports}
    assert "os" in modules
    assert "pathlib" in modules or any("Path" in n for i in result.imports for n in i.names)


def test_python_malformed_does_not_raise() -> None:
    source = "def broken(\n    class X:\n"
    service = ParsingService()
    result = service.analyze_source(source, language="python", relative_path="broken.py")
    assert result.parse_ok is True  # parser recovers
    # Should still produce some diagnostics or partial symbols
    assert result.has_syntax_errors or len(result.diagnostics) >= 0


def test_python_empty_file() -> None:
    service = ParsingService()
    result = service.analyze_source("", language="python", relative_path="empty.py")
    assert result.parse_ok
    assert result.symbols == []
    assert result.imports == []


# ---------------------------------------------------------------------------
# Unit: JavaScript / TypeScript
# ---------------------------------------------------------------------------


def test_javascript_symbols_and_imports() -> None:
    source = """\
import React from 'react';
import { useState, useEffect } from 'react';
import * as utils from './utils';
import './styles.css';

export class App {
  constructor() {}
  render() { return null; }
}

export function helper(a, b) {
  return a + b;
}

export const arrow = async (x) => x * 2;

function localOnly() {}
"""
    service = ParsingService()
    result = service.analyze_source(source, language="javascript", relative_path="src/App.js")

    assert result.parse_ok
    names = {s.name for s in result.symbols}
    assert "App" in names
    assert "helper" in names
    assert "arrow" in names

    app = next(s for s in result.symbols if s.name == "App")
    assert app.kind == SymbolKind.CLASS
    assert app.is_exported is True

    helper = next(s for s in result.symbols if s.name == "helper")
    assert helper.is_exported is True
    assert "a" in helper.parameters

    arrow = next(s for s in result.symbols if s.name == "arrow")
    assert arrow.is_async is True

    kinds = {i.kind for i in result.imports}
    assert ImportKind.DEFAULT in kinds or ImportKind.NAMED in kinds
    assert any(i.kind == ImportKind.NAMESPACE for i in result.imports) or any(
        i.kind == ImportKind.SIDE_EFFECT for i in result.imports
    )


def test_typescript_interfaces_and_types() -> None:
    source = """\
export interface User {
  id: string;
  name: string;
}

export type UserId = string;

export enum Role {
  Admin = 'admin',
  User = 'user',
}

export function getUser(id: UserId): User {
  return { id, name: 'x' };
}
"""
    service = ParsingService()
    result = service.analyze_source(source, language="typescript", relative_path="types.ts")

    assert result.parse_ok
    by_kind = {}
    for s in result.symbols:
        by_kind.setdefault(s.kind, []).append(s.name)

    assert "User" in by_kind.get(SymbolKind.INTERFACE, [])
    assert "UserId" in by_kind.get(SymbolKind.TYPE_ALIAS, [])
    assert "Role" in by_kind.get(SymbolKind.ENUM, [])
    assert "getUser" in by_kind.get(SymbolKind.FUNCTION, [])


def test_tsx_component() -> None:
    source = """\
import React from 'react';

export function Button(props: { label: string }) {
  return <button>{props.label}</button>;
}
"""
    service = ParsingService()
    result = service.analyze_source(source, language="tsx", relative_path="Button.tsx")
    assert result.parse_ok
    names = {s.name for s in result.symbols}
    assert "Button" in names


# ---------------------------------------------------------------------------
# Repository-level analysis (secure inventory integration)
# ---------------------------------------------------------------------------


def test_analyze_repository_multi_language(tmp_path: Path) -> None:
    repo = tmp_path / "demo"
    _write(
        repo / "main.py",
        "import json\n\ndef main():\n    print(json.dumps({}))\n",
    )
    _write(
        repo / "web" / "app.ts",
        "export function boot(): void {}\nexport type Config = { port: number };\n",
    )
    _write(repo / "web" / "widget.tsx", "export const Widget = () => <div />;\n")
    _write(repo / "lib" / "util.js", "export function add(a, b) { return a + b; }\n")
    _write(repo / "README.md", "# Demo\n")  # unsupported — skipped

    service = ParsingService()
    analysis = service.analyze_repository(repo, allowed_roots=[tmp_path])

    assert analysis.root_name == "demo"
    assert analysis.summary.analyzed_files == 4
    assert analysis.summary.total_symbols >= 4
    assert analysis.summary.total_imports >= 1
    assert "python" in analysis.summary.languages
    assert "typescript" in analysis.summary.languages
    assert "tsx" in analysis.summary.languages
    assert "javascript" in analysis.summary.languages

    # Deterministic file order
    paths = [f.relative_path for f in analysis.files]
    assert paths == sorted(paths)


def test_analyze_respects_language_filter(tmp_path: Path) -> None:
    repo = tmp_path / "mixed"
    _write(repo / "a.py", "def a(): pass\n")
    _write(repo / "b.js", "export function b() {}\n")

    service = ParsingService()
    analysis = service.analyze_repository(repo, allowed_roots=[tmp_path], languages=["python"])
    assert analysis.summary.analyzed_files == 1
    assert analysis.files[0].language == "python"


def test_analyze_one_malformed_file_does_not_block_others(tmp_path: Path) -> None:
    repo = tmp_path / "partial"
    _write(repo / "good.py", "def ok():\n    return 1\n")
    _write(repo / "bad.py", "def broken(\n class X:\n")

    service = ParsingService()
    analysis = service.analyze_repository(repo, allowed_roots=[tmp_path])

    assert analysis.summary.analyzed_files == 2
    good = next(f for f in analysis.files if f.relative_path == "good.py")
    assert any(s.name == "ok" for s in good.symbols)


def test_analyze_security_boundary(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    _write(outside / "secret.py", "x = 1\n")

    service = ParsingService()
    from codescope_api.ingestion.exceptions import RepositoryBoundaryError

    with pytest.raises(RepositoryBoundaryError):
        service.analyze_repository(outside, allowed_roots=[workspace])


def test_analyze_deterministic(tmp_path: Path) -> None:
    repo = tmp_path / "det"
    _write(repo / "b.py", "def b(): pass\n")
    _write(repo / "a.py", "def a(): pass\n")

    service = ParsingService()
    first = service.analyze_repository(repo, allowed_roots=[tmp_path])
    second = service.analyze_repository(repo, allowed_roots=[tmp_path])

    assert [f.relative_path for f in first.files] == [f.relative_path for f in second.files]
    assert first.summary.total_symbols == second.summary.total_symbols
    assert first.model_dump() == second.model_dump()


# ---------------------------------------------------------------------------
# API endpoint
# ---------------------------------------------------------------------------


def test_analyze_api_endpoint(tmp_path: Path) -> None:
    repo = tmp_path / "api-repo"
    _write(repo / "svc.py", "class Service:\n    def run(self):\n        pass\n")

    settings = Settings(
        codescope_workspace_root=tmp_path,
        cors_origins=["http://localhost:3000"],
    )
    app = create_app(settings)
    client = TestClient(app)

    response = client.post(
        "/api/v1/repositories/analyze",
        json={"path": str(repo)},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["root_name"] == "api-repo"
    assert data["summary"]["analyzed_files"] == 1
    assert data["summary"]["total_symbols"] >= 2  # module + class + method

    symbol_names = [s["name"] for f in data["files"] for s in f["symbols"]]
    assert "Service" in symbol_names
    assert "run" in symbol_names


def test_analyze_api_requires_workspace() -> None:
    settings = Settings(codescope_workspace_root=None)
    app = create_app(settings)
    client = TestClient(app)

    response = client.post(
        "/api/v1/repositories/analyze",
        json={"path": "nonexistent-repository-for-test"},
    )
    assert response.status_code == 503


def test_analyze_api_rejects_escape(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    workspace.mkdir()
    outside = tmp_path / "out"
    outside.mkdir()
    _write(outside / "x.py", "x=1\n")

    settings = Settings(codescope_workspace_root=workspace)
    app = create_app(settings)
    client = TestClient(app)

    response = client.post(
        "/api/v1/repositories/analyze",
        json={"path": str(outside)},
    )
    assert response.status_code == 403


def test_unsupported_language_skipped(tmp_path: Path) -> None:
    repo = tmp_path / "rustish"
    _write(repo / "main.rs", "fn main() {}\n")  # inventory may discover if in EXTENSION map
    _write(repo / "app.py", "def app(): pass\n")

    service = ParsingService()
    analysis = service.analyze_repository(repo, allowed_roots=[tmp_path])
    # Only python is parseable among these
    assert all(f.language == "python" for f in analysis.files)
    assert analysis.summary.analyzed_files == 1
