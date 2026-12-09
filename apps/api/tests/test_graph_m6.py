from codescope_api.graph.algorithms import (
    adjacency,
    cycle_components,
    reachable,
    tarjan_scc,
    topological_sort,
)
from codescope_api.graph.builder import build_graph
from codescope_api.graph.models import GraphRequest, ImportRecord
from codescope_api.graph.service import analyze_graph


def test_reachability_and_depth():
    g = adjacency(["a", "b", "c"], [("a", "b"), ("b", "c")])
    assert reachable(g, "a", 1) == ["b"]
    assert reachable(g, "a", 3) == ["b", "c"]


def test_tarjan_and_cycle_detection():
    g = adjacency(["a", "b", "c"], [("a", "b"), ("b", "a"), ("b", "c")])
    assert ["a", "b"] in tarjan_scc(g)
    assert ["a", "b"] in cycle_components(g)


def test_self_loop_is_cycle():
    g = adjacency(["a"], [("a", "a")])
    assert cycle_components(g) == [["a"]]


def test_topological_partial_and_residual():
    g = adjacency(["a", "b", "c"], [("a", "b"), ("b", "a")])
    order, residual = topological_sort(g)
    assert order == ["c"] and residual == ["a", "b"]


def test_builder_resolved_and_external():
    nodes, edges = build_graph(
        ["src/a.py", "src/b.py"],
        [
            ImportRecord(source="src/a.py", module="b", candidates=["src/b.py"]),
            ImportRecord(source="src/a.py", module="requests", external=True),
        ],
    )
    assert {n.kind for n in nodes} == {"file", "external"}
    assert {e.confidence for e in edges} == {"exact", "external"}


def test_analyze_response():
    req = GraphRequest(
        files=["a.py", "b.py"],
        imports=[ImportRecord(source="a.py", module="b", candidates=["b.py"])],
    )
    result = analyze_graph(req)
    assert any(e.source == "a.py" and e.target == "b.py" for e in result.edges)
