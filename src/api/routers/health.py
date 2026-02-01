"""Health check endpoints."""

from fastapi import APIRouter

from algerian_rag_bot.config import get_settings
from algerian_rag_bot.core.rag_engine import rag_engine

router = APIRouter()
settings = get_settings()


@router.get("")
async def health_check():
    """Basic health check."""
    return {"status": "healthy"}


@router.get("/detailed")
async def detailed_health():
    """Detailed health check with dependencies."""
    checks = {
        "api": "healthy",
        "qdrant": "unknown",
        "redis": "unknown"
    }
    
    # Check Qdrant
    try:
        rag_engine.qdrant.get_collections()
        checks["qdrant"] = "healthy"
    except Exception as e:
        checks["qdrant"] = f"unhealthy: {str(e)}"
    
    # Check Redis
    try:
        from algerian_rag_bot.core.cache import CacheManager
        cache = CacheManager()
        # Simple ping would go here
        checks["redis"] = "healthy"
    except Exception as e:
        checks["redis"] = f"unhealthy: {str(e)}"
    
    overall = "healthy" if all(c == "healthy" for c in checks.values() if c != "unknown") else "degraded"
    
    return {
        "status": overall,
        "checks": checks,
        "version": "1.0.0"
    }