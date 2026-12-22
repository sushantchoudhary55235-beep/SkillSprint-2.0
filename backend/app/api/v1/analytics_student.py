"""
Student Analytics API Routes

Student-facing analytics, progress, and reports endpoints.
Uses existing auth dependencies and ownership checks.
"""

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_student
from app.models.user import User
from app.services.gamification_service import (
    GamificationService,
    get_gamification_service,
)

from app.api.v1.gamification import _build_category_progress
from app.services.assessment_service import (
    AssessmentService,
    get_assessment_service,
)
from app.services.coding_practice_service import (
    CodingPracticeService,
    get_coding_practice_service,
)
from app.schemas.gamification import (
    CategoryProgressList,
    ProgressQueryParams,
)
from app.schemas.analytics import StudentAnalyticsResponse

from app.api.v1.gamification import _build_category_progress

router = APIRouter(prefix="/analytics", tags=["Student Analytics"])


# ==================== Student analytics ====================

@router.get("/me", response_model=StudentAnalyticsResponse)
async def get_my_analytics(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
    gamification_service: GamificationService = Depends(get_gamification_service),
    assessment_service: AssessmentService = Depends(get_assessment_service),
    coding_service: CodingPracticeService = Depends(get_coding_practice_service),
) -> StudentAnalyticsResponse:
    """Get full student analytics for the current student.

    Combines progress, category strengths, assessment history, coding
    statistics, XP/level, streak and achievements in a single response
    built from real backend data. All data is scoped to the authenticated
    student.
    """
    params = ProgressQueryParams(assessment_type=None, from_date=None, to_date=None)

    progress = await gamification_service.compute_student_progress(
        db,
        current_user.id,
        assessment_type=params.assessment_type,
        from_date=params.from_date,
        to_date=params.to_date,
    )
    category_progress = await _build_category_progress(db, current_user.id)
    xp_summary = await gamification_service.get_student_summary(db, current_user.id)
    streak_row = await gamification_service._get_streak_row(db, current_user.id)
    earned_achievements = await gamification_service.get_earned_achievements_for_student(db, current_user.id)

    rewards, total_rewards = await gamification_service.get_reward_history(
        db,
        current_user.id,
        limit=page_size,
        offset=(page - 1) * page_size,
    )

    attempts, total_attempts = await assessment_service.get_student_attempt_history(
        db,
        current_user.id,
        params,
    )
    attempt_list = assessment_service.build_attempt_history_response(
        attempts,
        total_attempts,
        page,
        page_size,
    )

    coding_stats = await coding_service.get_student_submission_stats(db, current_user.id)

    return StudentAnalyticsResponse(
        student_id=current_user.id,
        summary=progress.__dict__,
        category_strengths=[cat.__dict__ for cat in category_progress.items],
        trend=[at.__dict__ for at in attempt_list.items],
        total_trend_points=len(attempt_list.items),
        page=page,
        page_size=page_size,
    )
