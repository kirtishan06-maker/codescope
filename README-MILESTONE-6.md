# CodeScope Milestone 6 — Dependency Graph

This package introduces deterministic file-level dependency graph construction and analysis. It is deliberately framework-independent except for the optional FastAPI router.

## Contents
- `codescope_api/graph`: Pydantic graph records, graph builder, conservative path normalization, reachability/DFS, Tarjan SCC, cycle identification, and Kahn topological sort.
- `codescope_api/api/v1/graph.py`: optional `/graph/analyze` and `/graph/reachability` router.
- `tests/test_graph_m6.py`: focused graph algorithm tests.

## Integration
1. Copy the package into `apps/api/src/codescope_api/graph/` and router into `apps/api/src/codescope_api/api/v1/graph.py`.
2. In the existing `apps/api/src/codescope_api/api/v1/router.py`, add:
   ```python
   from codescope_api.api.v1.graph import router as graph_router
   api_router.include_router(graph_router)
   ```
   Use the router variable name that the existing module actually exports; do not replace the router file wholesale.
3. Ensure `pydantic` and `fastapi` are existing API dependencies (they are expected in CodeScope's API).
4. Run the API tests and Ruff. Review integration with the existing version and adjust import conventions if needed.

## Contract
`POST /graph/analyze` accepts `{files: [...], imports: [{source, module, candidates, external}], include_external: true}`. Import extraction and language-aware resolution remain the responsibility of the existing parser milestone; this milestone consumes resolved candidate paths and labels uncertainty rather than guessing.

`POST /graph/reachability` accepts the same graph input plus `start` and optional `max_depth` (0–100).

No repository source is executed. Paths are validated as relative and upward traversal is rejected.
