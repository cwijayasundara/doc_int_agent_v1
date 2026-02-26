from fastapi import APIRouter

from .endpoints import documents, review, processing, search, schemas, evolution, health

api_router = APIRouter()
api_router.include_router(health.router, prefix="/health", tags=["health"])
api_router.include_router(documents.router, prefix="/documents", tags=["documents"])
api_router.include_router(review.router, prefix="/documents", tags=["review"])
api_router.include_router(processing.router, prefix="/documents", tags=["processing"])
api_router.include_router(search.router, prefix="/search", tags=["search"])
api_router.include_router(schemas.router, prefix="/schemas", tags=["schemas"])
api_router.include_router(evolution.router, prefix="/evolution", tags=["evolution"])
