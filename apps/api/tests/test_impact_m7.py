"""Tests for Milestone 7 change-impact analysis."""

from codescope_api.graph.models import ImportRecord
from codescope_api.impact.models import ImpactRequest
from codescope_api.impact.service import analyze_impact


def _request(changed: list[str], depth: int = 10) -> ImpactRequest:
    return ImpactRequest(
        files=["src/core.py", "src/service.py", "src/api.py", "src/other.py"],
        imports=[
            ImportRecord(source="src/service.py", module="core", candidates=["src/core.py"]),
            ImportRecord(source="src/api.py", module="service", candidates=["src/service.py"]),
            ImportRecord(source="src/other.py", module="core", candidates=["src/core.py"]),
        ],
        changed_files=changed,
        max_depth=depth,
    )


def test_direct_and_transitive_dependents_are_reported():
    result = analyze_impact(_request(["src/core.py"]))
    assert result.direct_count == 2
    assert result.transitive_count == 1
    assert result.total_impacted == 3
    assert {item.path for item in result.impacted_files} == {
        "src/service.py",
        "src/api.py",
        "src/other.py",
    }


def test_changed_file_is_not_listed_as_its_own_impact():
    result = analyze_impact(_request(["src/core.py"]))
    assert "src/core.py" not in {item.path for item in result.impacted_files}


def test_depth_limit_truncates_transitive_walk():
    result = analyze_impact(_request(["src/core.py"], depth=1))
    assert result.total_impacted == 2
    assert result.truncated is True


def test_unknown_changed_file_is_rejected():
    try:
        analyze_impact(_request(["missing.py"]))
    except ValueError as exc:
        assert "not present" in str(exc)
    else:
        raise AssertionError("expected unknown changed file to be rejected")


def test_no_dependents_returns_low_risk():
    result = analyze_impact(_request(["src/api.py"]))
    assert result.total_impacted == 0
    assert result.risk_level == "low"


def test_risk_score_is_bounded():
    result = analyze_impact(_request(["src/core.py"]))
    assert 0 <= result.risk_score <= 100
