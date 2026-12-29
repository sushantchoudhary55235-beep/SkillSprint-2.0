"""
Gamification API Routes

Student-facing endpoints for progress, XP/level, streak, achievements, and reward history.
Uses existing auth dependencies and ownership checks.
"""

from datetime import datetime
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_

from app.core.database import get_db
from app.core.dependencies import get_current_student, get_current_active_user
from app.models.user import User, UserRole
from app.services.gamification_service import (
    GamificationService,
    get_gamification_service,
    GamificationError,
    XpAwardDuplicateError,
    AchievementAlreadyUnlockedError,
)
from app.services.assessment_service import AssessmentService, get_assessment_service
from app.schemas.gamification import (
    StudentProgressSummary,
    CategoryProgress,
    CategoryProgressList,
    ProgressQueryParams,
    XpAndLevelResponse,
    StreakInfoResponse,
    AchievementCollectionResponse,
    AchievementResponse,
    BadgeResponse,
    StudentAchievementResponse,
    RewardHistoryListResponse,
    RewardHistoryResponse,
    RewardHistoryParams,
    LearningRoadmapResponse,
    LeaderboardResponse,
)

router = APIRouter(prefix="/gamification", tags=["Gamification"])


# ==================== Helpers ====================


async def _build_category_progress(
    db: AsyncSession,
    student_id: UUID,
    assessment_type: Optional[str],
    from_date: Optional[datetime],
    to_date: Optional[datetime],
) -> CategoryProgressList:
    """Build category-wise progress from assessment attempts.

    This aggregates per-question responses by question category.
    """
    from app.models.question import (
        AssessmentAttempt,
        AssessmentAttemptStatus,
        Assessment,
        AssessmentQuestion,
        Question,
        QuestionCategory,
    )
    from sqlalchemy import select, func, and_, or_, text
    from sqlalchemy.orm import selectinload

    # Fetch attempts with assessment -> questions -> category
    query = (
        select(AssessmentAttempt)
        .where(AssessmentAttempt.student_id == student_id)
        .options(
            selectinload(AssessmentAttempt.assessment)
            .selectinload(Assessment.questions)
            .selectinload(AssessmentQuestion.question)
            .selectinload(Question.category),
        )
    )

    if assessment_type:
        query = query.join(Assessment).where(Assessment.assessment_type == assessment_type)

    if from_date:
        query = query.where(AssessmentAttempt.started_at >= from_date)
    if to_date:
        query = query.where(AssessmentAttempt.started_at <= to_date)

    result = await db.execute(query)
    attempts = list(result.scalars().all())

    # Aggregate per category
    from collections import defaultdict

    cat_stats: dict[str, dict] = defaultdict(lambda: {
        "questions_attempted": 0,
        "questions_answered": 0,
        "questions_correct": 0,
        "questions_incorrect": 0,
        "category_id": None,
        "category_name": None,
        "category_path": None,
    })

    for attempt in attempts:
        assessment = attempt.assessment
        if assessment is None:
            continue
        questions = assessment.questions or []
        for link in questions:
            question = link.question
            if question is None:
                continue
            cat = question.category
            cat_id = str(cat.id) if cat else None
            cat_name = cat.name if cat else None
            cat_path = cat.path if cat else None

            stats = cat_stats[cat_id or "__none__"]
            if stats["category_id"] is None:
                stats["category_id"] = cat_id
                stats["category_name"] = cat_name
                stats["category_path"] = cat_path

            stats["questions_attempted"] += 1
            if attempt.responses and str(question.id) in attempt.responses:
                stats["questions_answered"] += 1
                resp = attempt.responses[str(question.id)]
                if resp.get("is_correct"):
                    stats["questions_correct"] += 1
                else:
                    stats["questions_incorrect"] += 1

    items = []
    for cat_id, stats in cat_stats.items():
        if cat_id == "__none__":
            continue
        answered = stats["questions_answered"]
        accuracy = None
        if answered > 0:
            accuracy = (stats["questions_correct"] / answered) * 100
        items.append(CategoryProgress(
            category_id=stats["category_id"],
            category_name=stats["category_name"],
            category_path=stats["category_path"],
            questions_attempted=stats["questions_attempted"],
            questions_answered=stats["questions_answered"],
            questions_correct=stats["questions_correct"],
            questions_incorrect=stats["questions_incorrect"],
            accuracy=accuracy,
        ))

    return CategoryProgressList(items=items, total=len(items))


# ==================== Progress ====================


@router.get("/progress/summary", response_model=StudentProgressSummary)
async def get_student_progress_summary(
    assessment_type: Optional[str] = Query(None),
    from_date: Optional[datetime] = Query(None),
    to_date: Optional[datetime] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
    gamification_service: GamificationService = Depends(get_gamification_service),
) -> StudentProgressSummary:
    """Get overall student progress summary computed from attempts."""
    params = ProgressQueryParams(
        assessment_type=assessment_type,
        from_date=from_date,
        to_date=to_date,
    )
    return await gamification_service.compute_student_progress(
        db,
        current_user.id,
        assessment_type=params.assessment_type,
        from_date=params.from_date,
        to_date=params.to_date,
    )


@router.get("/progress/categories", response_model=CategoryProgressList)
async def get_student_category_progress(
    assessment_type: Optional[str] = Query(None),
    from_date: Optional[datetime] = Query(None),
    to_date: Optional[datetime] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
) -> CategoryProgressList:
    """Get category-wise progress summary for the current student."""
    return await _build_category_progress(
        db,
        current_user.id,
        assessment_type=assessment_type,
        from_date=from_date,
        to_date=to_date,
    )


@router.get("/roadmap", response_model=LearningRoadmapResponse)
async def get_personalized_learning_roadmap(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
    gamification_service: GamificationService = Depends(get_gamification_service),
) -> LearningRoadmapResponse:
    """Prioritize active topics using the student's recorded assessment results."""
    from sqlalchemy import func
    from app.models.question import AssessmentAttempt, QuestionCategory

    progress = await _build_category_progress(
        db,
        current_user.id,
        assessment_type=None,
        from_date=None,
        to_date=None,
    )
    progress_by_id = {item.category_id: item for item in progress.items if item.category_id}
    categories_result = await db.execute(
        select(QuestionCategory)
        .where(QuestionCategory.is_active.is_(True))
        .order_by(QuestionCategory.sort_order, QuestionCategory.name)
    )
    categories = list(categories_result.scalars().all())
    attempt_count_result = await db.execute(
        select(func.count(AssessmentAttempt.id)).where(
            AssessmentAttempt.student_id == current_user.id
        )
    )
    attempt_count = attempt_count_result.scalar() or 0

    priority_order = {"high": 0, "medium": 1, "maintain": 2}
    items = []
    for category in categories:
        stats = progress_by_id.get(category.id)
        accuracy = stats.accuracy if stats else None
        questions_attempted = stats.questions_attempted if stats else 0
        questions_answered = stats.questions_answered if stats else 0
        questions_correct = stats.questions_correct if stats else 0
        if accuracy is None:
            priority = "medium"
            recommendation = "Start with a short practice set to establish your baseline."
        elif accuracy < 60:
            priority = "high"
            recommendation = "Review the fundamentals, then retry focused questions."
        elif accuracy < 80:
            priority = "medium"
            recommendation = "Build consistency with a targeted practice set."
        else:
            priority = "maintain"
            recommendation = "Keep this strength fresh with a mixed review set."
        items.append({
            "category_id": category.id,
            "category_name": category.name,
            "category_path": category.path,
            "questions_attempted": questions_attempted,
            "questions_answered": questions_answered,
            "questions_correct": questions_correct,
            "accuracy": accuracy,
            "priority": priority,
            "recommendation": recommendation,
            "suggested_questions": 15 if priority == "high" else 10,
            "estimated_minutes": 30 if priority == "high" else 20,
        })
    items.sort(key=lambda item: (
        priority_order[item["priority"]],
        item["accuracy"] if item["accuracy"] is not None else -1,
        item["category_name"].casefold(),
    ))
    return LearningRoadmapResponse(
        items=items,
        total=len(items),
        based_on_attempts=attempt_count,
    )


@router.get("/leaderboard", response_model=LeaderboardResponse)
async def get_student_leaderboard(
    scope: str = Query("global", pattern="^(global|institution)$"),
    period: str = Query("all", pattern="^(all|weekly|monthly)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
    gamification_service: GamificationService = Depends(get_gamification_service),
) -> LeaderboardResponse:
    """Rank active students by XP; only names, levels, and XP are disclosed."""
    data = await gamification_service.get_leaderboard(
        db,
        current_user.id,
        scope=scope,
        period=period,
        page=page,
        page_size=page_size,
    )
    return LeaderboardResponse(**data)


# ==================== XP / level ====================


@router.get("/xp", response_model=XpAndLevelResponse)
async def get_student_xp_and_level(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
    gamification_service: GamificationService = Depends(get_gamification_service),
) -> XpAndLevelResponse:
    """Get current student XP and level info."""
    summary = await gamification_service.get_student_summary(db, current_user.id)
    level_rows = await gamification_service.ensure_level_table(db)

    # Find next level threshold
    current_level = summary["level"]
    next_threshold = 0
    xp_to_next = 0
    for row in level_rows:
        if row.level == current_level + 1:
            next_threshold = row.xp_required
            xp_to_next = next_threshold - summary["total_xp"]
            break
    if next_threshold == 0 and current_level < 50:
        # extrapolate simple linear curve
        next_lvl = current_level + 1
        next_threshold = next_lvl * 100
        xp_to_next = max(0, next_threshold - summary["total_xp"])

    return XpAndLevelResponse(
        student_id=current_user.id,
        total_xp=summary["total_xp"],
        level=summary["level"],
        xp_to_next_level=xp_to_next,
        level_up_threshold=next_threshold,
    )


# ==================== Streak ====================


@router.get("/streak", response_model=StreakInfoResponse)
async def get_student_streak(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
    gamification_service: GamificationService = Depends(get_gamification_service),
) -> StreakInfoResponse:
    """Get current student streak information."""
    streak_row = await gamification_service._get_streak_row(db, current_user.id)
    if streak_row is None:
        return StreakInfoResponse(
            student_id=current_user.id,
            current_streak=0,
            longest_streak=0,
            last_active_date=None,
        )
    return StreakInfoResponse(
        student_id=current_user.id,
        current_streak=streak_row.current_streak,
        longest_streak=streak_row.longest_streak,
        last_active_date=streak_row.last_active_date,
    )


# ==================== Achievements ====================


@router.get("/achievements/available", response_model=list[AchievementResponse])
async def list_available_achievements(
    category: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    gamification_service: GamificationService = Depends(get_gamification_service),
) -> list[AchievementResponse]:
    """List available achievements (all users)."""
    achievements = await gamification_service.list_achievement_definitions(db, category=category)
    return [
        AchievementResponse(
            id=a.id,
            code=a.code,
            title=a.title,
            description=a.description,
            category=a.category,
            badge=BadgeResponse(
                id=a.badge.id,
                slug=a.badge.slug,
                title=a.badge.title,
                description=a.badge.description,
                icon=a.badge.icon,
                is_system=a.badge.is_system,
                created_at=a.badge.created_at,
            ) if a.badge else None,
            is_system=a.is_system,
            created_at=a.created_at,
        )
        for a in achievements
    ]


@router.get("/achievements/earned", response_model=list[StudentAchievementResponse])
async def list_earned_achievements(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
    gamification_service: GamificationService = Depends(get_gamification_service),
) -> list[StudentAchievementResponse]:
    """List achievements earned by the current student."""
    earned = await gamification_service.get_earned_achievements_for_student(db, current_user.id)
    return [
        StudentAchievementResponse(
            id=sa.id,
            student_id=sa.student_id,
            achievement_id=sa.achievement_id,
            achievement=AchievementResponse(
                id=sa.achievement.id,
                code=sa.achievement.code,
                title=sa.achievement.title,
                description=sa.achievement.description,
                category=sa.achievement.category,
                badge=BadgeResponse(
                    id=sa.achievement.badge.id,
                    slug=sa.achievement.badge.slug,
                    title=sa.achievement.badge.title,
                    description=sa.achievement.badge.description,
                    icon=sa.achievement.badge.icon,
                    is_system=sa.achievement.badge.is_system,
                    created_at=sa.achievement.badge.created_at,
                ) if sa.achievement.badge else None,
                is_system=sa.achievement.is_system,
                created_at=sa.achievement.created_at,
            ) if sa.achievement else None,
            unlocked_at=sa.unlocked_at,
        )
        for sa in earned
    ]


@router.get("/achievements", response_model=AchievementCollectionResponse)
async def get_student_achievement_collection(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
    gamification_service: GamificationService = Depends(get_gamification_service),
) -> AchievementCollectionResponse:
    """Get available and earned achievements for the current student."""
    available = await gamification_service.list_achievement_definitions(db)
    earned = await gamification_service.get_earned_achievements_for_student(db, current_user.id)
    return AchievementCollectionResponse(
        available=[
            AchievementResponse(
                id=a.id,
                code=a.code,
                title=a.title,
                description=a.description,
                category=a.category,
                badge=BadgeResponse(
                    id=a.badge.id,
                    slug=a.badge.slug,
                    title=a.badge.title,
                    description=a.badge.description,
                    icon=a.badge.icon,
                    is_system=a.badge.is_system,
                    created_at=a.badge.created_at,
                ) if a.badge else None,
                is_system=a.is_system,
                created_at=a.created_at,
            )
            for a in available
        ],
        earned=[
            StudentAchievementResponse(
                id=sa.id,
                student_id=sa.student_id,
                achievement_id=sa.achievement_id,
                achievement=AchievementResponse(
                    id=sa.achievement.id,
                    code=sa.achievement.code,
                    title=sa.achievement.title,
                    description=sa.achievement.description,
                    category=sa.achievement.category,
                    badge=BadgeResponse(
                        id=sa.achievement.badge.id,
                        slug=sa.achievement.badge.slug,
                        title=sa.achievement.badge.title,
                        description=sa.achievement.badge.description,
                        icon=sa.achievement.badge.icon,
                        is_system=sa.achievement.badge.is_system,
                        created_at=sa.achievement.badge.created_at,
                    ) if sa.achievement.badge else None,
                    is_system=sa.achievement.is_system,
                    created_at=sa.achievement.created_at,
                ) if sa.achievement else None,
                unlocked_at=sa.unlocked_at,
            )
            for sa in earned
        ],
    )


# ==================== Reward history ====================


@router.get("/rewards/history", response_model=RewardHistoryListResponse)
async def get_reward_history(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
    gamification_service: GamificationService = Depends(get_gamification_service),
) -> RewardHistoryListResponse:
    """Get paginated reward history for the current student."""
    params = RewardHistoryParams(page=page, page_size=page_size)
    items, total = await gamification_service.get_reward_history(
        db,
        current_user.id,
        limit=params.page_size,
        offset=(params.page - 1) * params.page_size,
    )
    return RewardHistoryListResponse(
        items=[
            RewardHistoryResponse(
                id=r.id,
                student_id=r.student_id,
                reward_type=r.reward_type,
                title=r.title,
                description=r.description,
                amount=r.amount,
                source_type=r.source_type,
                source_id=r.source_id,
                created_at=r.created_at,
            )
            for r in items
        ],
        total=total,
        page=params.page,
        page_size=params.page_size,
    )
