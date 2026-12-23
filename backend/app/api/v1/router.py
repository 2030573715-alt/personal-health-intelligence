from fastapi import APIRouter

from app.api.v1 import ai, analytics, assessments, imports, insights, metrics, system, v3

api_router = APIRouter()
api_router.include_router(system.router)
api_router.include_router(imports.router)
api_router.include_router(metrics.router)
api_router.include_router(assessments.router)
api_router.include_router(ai.router)
api_router.include_router(insights.router)
api_router.include_router(v3.router)
api_router.include_router(analytics.router)
