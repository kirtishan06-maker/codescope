"""Repository analysis history endpoints."""

from collections.abc import Generator
from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from codescope_api.database.connection import SessionLocal, get_db
from codescope_api.database.models import AnalysisRun

router = APIRouter(prefix="/history", tags=["analysis-history"])


class AnalysisRunCreate(BaseModel):
    repository_name: str = Field(min_length=1, max_length=255)
    analysis_data: dict[str, Any]


class AnalysisRunResponse(BaseModel):
    id: UUID
    repository_name: str
    status: str
    analysis_data: dict[str, Any]
    created_at: datetime

    model_config = {"from_attributes": True}


def database_session() -> Generator[Session, None, None]:
    """Require configured database and yield a session."""
    if SessionLocal is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is not configured. Set DATABASE_URL.",
        )
    yield from get_db()


@router.post(
    "",
    response_model=AnalysisRunResponse,
    status_code=status.HTTP_201_CREATED,
)
def save_analysis(
    payload: AnalysisRunCreate,
    session: Session = Depends(database_session),  # noqa: B008
) -> AnalysisRun:
    """Save a completed repository analysis."""
    record = AnalysisRun(
        repository_name=payload.repository_name,
        status="completed",
        analysis_data=payload.analysis_data,
    )
    session.add(record)
    session.commit()
    session.refresh(record)
    return record


@router.get("", response_model=list[AnalysisRunResponse])
def list_analyses(
    limit: int = Query(default=20, ge=1, le=100),
    session: Session = Depends(database_session),  # noqa: B008
) -> list[AnalysisRun]:
    """List recent saved analyses."""
    statement = select(AnalysisRun).order_by(AnalysisRun.created_at.desc()).limit(limit)
    return list(session.scalars(statement).all())


@router.get("/{run_id}", response_model=AnalysisRunResponse)
def get_analysis(
    run_id: UUID,
    session: Session = Depends(database_session),  # noqa: B008
) -> AnalysisRun:
    """Retrieve one saved analysis."""
    record = session.get(AnalysisRun, run_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Analysis history entry not found.",
        )
    return record
