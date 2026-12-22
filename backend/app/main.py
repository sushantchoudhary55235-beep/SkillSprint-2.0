"""
SkillSprint Backend Application Entry Point

AI-Powered Gamified Placement Preparation and Readiness Platform
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.database import init_db, close_db


def _startup_safe() -> None:
    """Application startup hook.

    Normal startup does not perform any schema modifications. Database
    table creation is gated behind AUTO_CREATE_SCHEMA and is only
    permitted for a disposable development database.
    """
    pass
from app.api.v1 import auth, users, institutions, profiles, questions, coding, assessments, gamification, analytics, ai, admin, supabase_auth, analytics_student




@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager for startup and shutdown events."""
    # Startup: initialize database connections only.
    # Schema creation is disabled by default and is never performed
    # against a production database such as the Supabase PostgreSQL
    # instance. Enable AUTO_CREATE_SCHEMA only for a disposable
    # development database if table creation is required.
    await init_db()
    yield
    # Shutdown: Close database connections
    await close_db()


def create_application() -> FastAPI:
    """Create and configure the FastAPI application."""
    application = FastAPI(
        title="SkillSprint",
        version="1.0.0",
        description="AI-Powered Gamified Placement Preparation and Readiness Platform",
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )

    # CORS middleware
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Include API routes
    application.include_router(auth.router, prefix=settings.API_PREFIX)
    application.include_router(users.router, prefix=settings.API_PREFIX)
    application.include_router(institutions.router, prefix=settings.API_PREFIX)
    application.include_router(profiles.router, prefix=settings.API_PREFIX)
    application.include_router(questions.router, prefix=settings.API_PREFIX)
    application.include_router(coding.router, prefix=settings.API_PREFIX)
    application.include_router(assessments.router, prefix=settings.API_PREFIX)
    application.include_router(gamification.router, prefix=settings.API_PREFIX)
    application.include_router(analytics.router, prefix=settings.API_PREFIX)
    application.include_router(analytics_student.router, prefix=settings.API_PREFIX)
    application.include_router(ai.router, prefix=settings.API_PREFIX)
    application.include_router(admin.router, prefix=settings.API_PREFIX)
    application.include_router(supabase_auth.router, prefix=settings.API_PREFIX)

    return application


app = create_application()


@app.get("/")
async def root():
    """Root endpoint returning basic application information."""
    return {
        "name": "SkillSprint",
        "version": "1.0.0",
        "description": "AI-Powered Gamified Placement Preparation and Readiness Platform",
        "status": "running",
    }


@app.get("/health")
async def health_check():
    """Health check endpoint for monitoring and load balancers."""
    return {
        "status": "healthy",
        "service": "skillsprint-api",
        "version": "1.0.0",
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)