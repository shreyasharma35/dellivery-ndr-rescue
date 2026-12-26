from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import uvicorn

from agents.gemini_provider import gemini_provider
from config import settings
from database import close_db
from routes.agent import router as agent_router
from routes.analytics import router as analytics_router
from routes.data import router as data_router
from routes.eval import router as eval_router
from routes.health import router as health_router
from routes.tms import router as tms_router
from tms_client import tms_client

logging.basicConfig(
    level=logging.DEBUG if settings.DEBUG else logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("dellivery-ndr-rescue")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    logger.info(
        "Starting %s v%s (env=%s, tms_configured=%s, database_configured=%s, gemini_configured=%s)",
        settings.APP_NAME,
        settings.APP_VERSION,
        settings.APP_ENV,
        settings.is_tms_configured(),
        settings.is_database_configured(),
        settings.is_gemini_configured(),
    )
    yield
    await gemini_provider.aclose()
    await tms_client.aclose()
    await close_db()
    logger.info("Shut down %s cleanly.", settings.APP_NAME)


app = FastAPI(
    title=settings.APP_NAME,
    description="AI-powered delivery recovery platform",
    version=settings.APP_VERSION,
    lifespan=lifespan,
)

# Configure CORS for the Vite frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": True,
            "status_code": exc.status_code,
            "detail": exc.detail,
            "path": str(request.url.path),
        },
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={
            "error": True,
            "status_code": 500,
            "detail": "Internal server error",
            "path": str(request.url.path),
        },
    )


@app.get("/", tags=["Root"])
def home():
    """Root endpoint confirming the API is running."""
    return {
        "message": "Dellivery NDR Rescue API is running",
        "version": settings.APP_VERSION,
        "docs": "/docs",
        "health": "/health",
    }


app.include_router(health_router)
app.include_router(tms_router)
app.include_router(data_router)
app.include_router(analytics_router)
app.include_router(agent_router)
app.include_router(eval_router)


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
    )
