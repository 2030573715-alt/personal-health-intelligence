from fastapi import APIRouter

from app.api.v1 import assessments, imports, metrics, system

api_router = APIRouter()
api_router.include_router(system.router)
api_router.include_router(imports.router)
api_router.include_router(metrics.router)
api_router.include_router(assessments.router)
