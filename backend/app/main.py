"""
SkillSprint Backend Application Entry Point

AI-Powered Gamified Placement Preparation and Readiness Platform
"""

from contextlib import asynccontextmanager
import asyncio
import sys

# psycopg async requires the selector event loop on Windows.
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.core.config import settings, validate_production_settings
from app.core.database import database, init_db, close_db
from app.services.coding_practice_service import get_coding_practice_service


from app.api.v1 import auth, users, institutions, profiles, questions, coding, assessments, gamification, analytics, ai, admin, supabase_auth, analytics_student, learning_journey, competitions




@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager for startup and shutdown events."""
    # Fail before serving traffic when production secrets or origins are unsafe.
    validate_production_settings()
    await init_db()
    yield
    # Shutdown: Close database connections
    await close_db()


def create_application() -> FastAPI:
    """Create and configure the FastAPI application."""
    is_production = settings.APP_ENV.strip().lower() in {"prod", "production"}
    application = FastAPI(
        title="SkillSprint",
        version="1.0.0",
        description="AI-Powered Gamified Placement Preparation and Readiness Platform",
        lifespan=lifespan,
        docs_url=None if is_production else "/docs",
        redoc_url=None if is_production else "/redoc",
        openapi_url=None if is_production else "/openapi.json",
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
    application.include_router(learning_journey.router, prefix=settings.API_PREFIX)
    application.include_router(competitions.router, prefix=settings.API_PREFIX)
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
    """Liveness check: confirm only that the application process is running."""
    return {
        "status": "healthy",
        "service": "skillsprint-api",
        "version": "1.0.0",
    }


@app.get("/ready")
async def readiness_check():
    """Readiness check for required runtime dependencies, with bounded waits."""
    checks = {"database": "unavailable", "execution_provider": "unavailable"}

    try:
        async def check_database():
            async with database.engine.connect() as connection:
                await connection.execute(text("SELECT 1"))

        await asyncio.wait_for(check_database(), timeout=2.0)
        checks["database"] = "available"
    except Exception:
        pass

    environment = settings.APP_ENV.strip().lower()
    if environment in {"development", "dev", "test", "testing"}:
        try:
            service = get_coding_practice_service()
            provider_available = await asyncio.wait_for(
                service.execution_provider.health_check(), timeout=2.0
            )
            if provider_available:
                checks["execution_provider"] = "available"
        except Exception:
            pass

    ready = all(value == "available" for value in checks.values())
    return JSONResponse(
        status_code=200 if ready else 503,
        content={"status": "ready" if ready else "not_ready", "checks": checks},
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
