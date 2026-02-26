"""Health check endpoints."""

from fastapi import APIRouter, Depends

from ....core.config import Settings, get_settings

router = APIRouter()


@router.get("/")
async def health_check():
    """Basic health check."""
    return {"status": "healthy", "version": "3.0.0"}


@router.get("/providers")
async def provider_info(settings: Settings = Depends(get_settings)):
    """Return current provider configuration."""
    return {
        "parsing_provider": settings.parsing_provider,
        "vector_provider": settings.vector_provider,
        "llm_provider": settings.llm_provider,
    }
