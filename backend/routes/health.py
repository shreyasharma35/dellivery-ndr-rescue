from fastapi import APIRouter

from config import settings

router = APIRouter(tags=["Health"])


@router.get("/health")
def health_check():
    """Basic health check endpoint."""
    return {
        "status": "healthy",
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.APP_ENV,
    }


@router.get("/api/health")
def api_health_check():
    """API-prefixed health check endpoint for frontend and monitoring."""
    return {
        "status": "healthy",
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.APP_ENV,
        "tms_configured": settings.is_tms_configured(),
        "database_configured": settings.is_database_configured(),
        "gemini_configured": settings.is_gemini_configured(),
    }
