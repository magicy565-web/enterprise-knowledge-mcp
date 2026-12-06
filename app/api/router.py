from fastapi import APIRouter

from app.api.routes import companies, health, knowledge, sources
from app.core.config import settings

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(companies.router, prefix=settings.api_v1_prefix)
api_router.include_router(sources.router, prefix=settings.api_v1_prefix)
api_router.include_router(knowledge.router, prefix=settings.api_v1_prefix)
