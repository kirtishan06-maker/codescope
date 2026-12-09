"""API v1 router registration."""

from fastapi import APIRouter

from codescope_api.api.v1.graph import router as graph_router
from codescope_api.api.v1.health import router as health_router
from codescope_api.api.v1.history import router as history_router
from codescope_api.api.v1.impact import router as impact_router
from codescope_api.api.v1.jobs import router as jobs_router
from codescope_api.api.v1.repositories import router as repositories_router

api_v1_router = APIRouter(prefix="/api/v1")

api_v1_router.include_router(health_router)
api_v1_router.include_router(repositories_router)
api_v1_router.include_router(graph_router)
api_v1_router.include_router(impact_router)
api_v1_router.include_router(history_router)
api_v1_router.include_router(jobs_router)
