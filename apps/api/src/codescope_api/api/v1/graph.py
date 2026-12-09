"""Optional FastAPI router for graph analysis endpoints."""

from fastapi import APIRouter, HTTPException

from codescope_api.graph.algorithms import adjacency, dfs_preorder, reachable
from codescope_api.graph.builder import build_graph
from codescope_api.graph.models import GraphRequest, GraphResponse
from codescope_api.graph.service import analyze_graph

router = APIRouter(prefix="/graph", tags=["graph"])


@router.post("/analyze", response_model=GraphResponse)
def analyze(request: GraphRequest) -> GraphResponse:
    try:
        return analyze_graph(request)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/reachability")
def reachability(payload: dict[str, object]) -> dict[str, object]:
    start = payload.get("start")
    if not isinstance(start, str) or not start:
        raise HTTPException(status_code=422, detail="start is required")
    depth = payload.get("max_depth", 10)
    if not isinstance(depth, int) or depth < 0 or depth > 100:
        raise HTTPException(status_code=422, detail="max_depth must be between 0 and 100")
    try:
        request = GraphRequest.model_validate(payload)
        nodes, edges = build_graph(request.files, request.imports, request.include_external)
        g = adjacency(
            [n.id for n in nodes], [(e.source, e.target) for e in edges if e.kind == "imports"]
        )
        if start not in g:
            raise HTTPException(status_code=404, detail="start node not found")
        return {
            "start": start,
            "reachable": reachable(g, start, depth),
            "dfs": dfs_preorder(g, start),
        }
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
