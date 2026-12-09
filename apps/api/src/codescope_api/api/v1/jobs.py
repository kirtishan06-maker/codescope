"""Persisted asynchronous repository analysis jobs."""

from collections.abc import Generator
from datetime import datetime
from pathlib import Path
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from codescope_api.api.v1.repositories import _inventory_limits
from codescope_api.core.config import Settings, get_settings
from codescope_api.database.connection import SessionLocal, get_db
from codescope_api.database.models import AnalysisRun
from codescope_api.parsing import AnalyzeRepositoryRequest, ParsingService

router = APIRouter(prefix="/jobs", tags=["analysis-jobs"])


class AnalysisJobAccepted(BaseModel):
    id: UUID
    repository_name: str
    status: Literal["queued"]
    created_at: datetime
    status_url: str


class AnalysisJobStatus(BaseModel):
    id: UUID
    repository_name: str
    status: Literal["queued", "running", "completed", "failed"]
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


def execute_analysis_job(
    run_id: UUID,
    repository_path: str,
    languages: list[str] | None,
    settings: Settings,
) -> None:
    """Execute analysis and persist its lifecycle and result."""
    if SessionLocal is None:
        return

    session = SessionLocal()
    try:
        record = session.get(AnalysisRun, run_id)
        if record is None:
            return

        record.status = "running"
        record.analysis_data = {"message": "Repository analysis is running."}
        session.commit()

        try:
            if settings.codescope_workspace_root is None:
                raise RuntimeError("Repository workspace root is not configured.")

            result = ParsingService().analyze_repository(
                repository_path,
                limits=_inventory_limits(settings),
                allowed_roots=[settings.codescope_workspace_root],
                languages=languages,
            )

            record = session.get(AnalysisRun, run_id)
            if record is None:
                return

            record.status = "completed"
            record.analysis_data = result.model_dump(mode="json")
            session.commit()

        except Exception as exc:
            session.rollback()
            record = session.get(AnalysisRun, run_id)
            if record is not None:
                record.status = "failed"
                record.analysis_data = {"error": str(exc)[:1000] or "Analysis failed."}
                session.commit()
    finally:
        session.close()


@router.post(
    "",
    response_model=AnalysisJobAccepted,
    status_code=status.HTTP_202_ACCEPTED,
)
def create_analysis_job(
    payload: AnalyzeRepositoryRequest,
    background_tasks: BackgroundTasks,
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> AnalysisJobAccepted:
    """Persist a queued job and schedule repository analysis."""
    if settings.codescope_workspace_root is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Repository workspace root is not configured.",
        )

    if SessionLocal is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is not configured. Set DATABASE_URL.",
        )

    repository_name = (Path(payload.path.replace("\\", "/")).name or "repository")[:255]

    with SessionLocal() as session:
        record = AnalysisRun(
            repository_name=repository_name,
            status="queued",
            analysis_data={"message": "Repository analysis is queued."},
        )
        session.add(record)
        session.commit()
        session.refresh(record)

        job_id = record.id
        created_at = record.created_at

    background_tasks.add_task(
        execute_analysis_job,
        job_id,
        payload.path,
        payload.languages,
        settings,
    )

    return AnalysisJobAccepted(
        id=job_id,
        repository_name=repository_name,
        status="queued",
        created_at=created_at,
        status_url=f"/api/v1/jobs/{job_id}",
    )


@router.get("/{job_id}", response_model=AnalysisJobStatus)
def get_analysis_job(
    job_id: UUID,
    session: Session = Depends(database_session),  # noqa: B008
) -> AnalysisRun:
    """Retrieve persisted job state and analysis output."""
    record = session.get(AnalysisRun, job_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Analysis job not found.",
        )
    return record
