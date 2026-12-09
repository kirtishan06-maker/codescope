"""API endpoints for change-impact analysis."""

from fastapi import APIRouter, HTTPException

from codescope_api.impact.models import ImpactRequest, ImpactResponse
from codescope_api.impact.service import analyze_impact

router = APIRouter(prefix="/impact", tags=["impact-analysis"])


@router.post("/analyze", response_model=ImpactResponse)
def impact_analysis(request: ImpactRequest) -> ImpactResponse:
    """Find direct/transitive dependents of the submitted changed files."""
    try:
        return analyze_impact(request)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
