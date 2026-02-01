"""FastAPI application factory."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from algerian_rag_bot.config import get_settings
from algerian_rag_bot.api.routers import query, admin, health
from algerian_rag_bot.utils.logger import configure_logging, get_logger

settings = get_settings()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    # Startup
    configure_logging(settings.DEBUG)
    logger.info("Starting Algerian RAG Bot API...")
    
    yield
    
    # Shutdown
    logger.info("Shutting down...")


def create_app() -> FastAPI:
    """Create FastAPI application."""
    app = FastAPI(
        title="Algerian RAG Bot API",
        description="AI-powered legal assistant for Algerian public service laws",
        version="1.0.0",
        lifespan=lifespan
    )
    
    # Middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    # Routers
    app.include_router(health.router, prefix="/health", tags=["Health"])
    app.include_router(query.router, prefix="/api/v1", tags=["Query"])
    app.include_router(admin.router, prefix="/admin", tags=["Admin"])
    
    @app.get("/")
    async def root():
        return {
            "name": "Algerian RAG Bot",
            "version": "1.0.0",
            "status": "operational",
            "docs": "/docs"
        }
    
    return app


app = create_app()