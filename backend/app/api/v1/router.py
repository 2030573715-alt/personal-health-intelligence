from fastapi import APIRouter

from app.api.v1 import imports, metrics, system

api_router = APIRouter()
api_router.include_router(system.router)
api_router.include_router(imports.router)
api_router.include_router(metrics.router)
