# CodeScope

CodeScope is a repository intelligence platform that analyzes source code, extracts symbols and dependencies, builds dependency graphs, and provides change-impact analysis and code metrics.

It combines deterministic static analysis with a web-based repository workbench to help developers understand codebases and assess the potential impact of changes.

## Project Status

Core repository analysis, parsing, dependency graph construction, graph algorithms, impact analysis, and frontend integration have been implemented.

The project has passed its current backend and frontend validation checks.

## Features

- Repository inventory and source-file scanning
- Syntax-aware parsing using Tree-sitter
- Symbol and import extraction
- Python, JavaScript, TypeScript, TSX parsing support
- Typed dependency graph construction
- Dependency resolution
- Graph traversal and reachability
- Strongly connected component detection
- Topological ordering
- Cycle analysis
- Change-impact analysis
- Code metrics
- Repository workbench and dashboard
- Dedicated dependency, impact, metrics, repository, and settings pages

## Architecture

CodeScope is organized as a monorepo.

```text
codescope/
├── apps/
│   ├── api/
│   │   ├── src/codescope_api/
│   │   │   ├── api/
│   │   │   ├── graph/
│   │   │   └── ...
│   │   └── tests/
│   └── web/
│       └── src/
├── docs/
├── .env.example
├── .gitignore
└── README.md