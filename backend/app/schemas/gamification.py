"""
Gamification Schemas

Pydantic models for student progress, XP/level, streak, achievements, and reward history.
"""

from datetime import datetime
from typing import Optional, List
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.gamification import (
    XpLevel,
    Badge,
    Achievement,
    StudentAchievement,
    XpAward,
    StudentXpLevel,
    Streak,
    RewardHistory,
)


# ==================== Student progress ====================


class StudentProgressSummary(BaseModel):
    """Overall student progress summary computed from attempt data."""

    student_id: UUID
    questions_attempted: int = 0
    questions_answered: int = 0
    questions_correct: int = 0
    questions_incorrect: int = 0
    questions_unanswered: int = 0
    accuracy: Optional[float] = None
    total_practice_time_seconds: int = 0
    completed_assessments: int = 0
    avg_assessment_score: Optional[float] = None
    total_assessment_points_earned: Optional[float] = None
    total_assessment_max_score: Optional[int] = None


class CategoryProgress(BaseModel):
    """Progress aggregated for a single category."""

    category_id: Optional[UUID] = None
    category_name: Optional[str] = None
    category_path: Optional[str] = None
    questions_attempted: int = 0
    questions_answered: int = 0
    questions_correct: int = 0
    questions_incorrect: int = 0
    accuracy: Optional[float] = None


class CategoryProgressList(BaseModel):
    items: List[CategoryProgress]
    total: int


class ProgressQueryParams(BaseModel):
    """Optional filters for progress queries."""

    assessment_type: Optional[str] = None
    from_date: Optional[datetime] = None
    to_date: Optional[datetime] = None

    class Config:
        populate_by_name = True


# ==================== XP / level ====================


class XpLevelResponse(BaseModel):
    id: UUID
    level: int
    xp_required: int
    created_at: datetime

    class Config:
        from_attributes = True


class StudentXpLevelResponse(BaseModel):
    id: UUID
    student_id: UUID
    level: int
    total_xp: int
    updated_at: datetime

    class Config:
        from_attributes = True


class XpAndLevelResponse(BaseModel):
    student_id: UUID
    total_xp: int
    level: int
    xp_to_next_level: int = 0
    level_up_threshold: int = 0


# ==================== Streak ====================


class StreakResponse(BaseModel):
    id: UUID
    student_id: UUID
    current_streak: int
    longest_streak: int
    last_active_date: Optional[datetime] = None
    updated_at: datetime

    class Config:
        from_attributes = True


class StreakInfoResponse(BaseModel):
    student_id: UUID
    current_streak: int
    longest_streak: int
    last_active_date: Optional[datetime] = None


# ==================== Badge / achievement ====================



class BadgeResponse(BaseModel):
    id: UUID
    slug: str
    title: str
    description: Optional[str] = None
    icon: Optional[str] = None
    is_system: bool = True
    created_at: datetime

    class Config:
        from_attributes = True


class AchievementResponse(BaseModel):
    id: UUID
    code: str
    title: str
    description: Optional[str] = None
    category: str
    badge: Optional[BadgeResponse] = None
    is_system: bool = True
    created_at: datetime

    class Config:
        from_attributes = True


class StudentAchievementResponse(BaseModel):
    id: UUID
    student_id: UUID
    achievement_id: UUID
    achievement: Optional[AchievementResponse] = None
    unlocked_at: datetime

    class Config:
        from_attributes = True


class AchievementCollectionResponse(BaseModel):
    available: List[AchievementResponse] = []
    earned: List[StudentAchievementResponse] = []


# ==================== Reward history ====================


class RewardHistoryResponse(BaseModel):
    id: UUID
    student_id: UUID
    reward_type: str
    title: str
    description: Optional[str] = None
    amount: Optional[int] = None
    source_type: Optional[str] = None
    source_id: Optional[UUID] = None
    created_at: datetime

    class Config:
        from_attributes = True


class RewardHistoryListResponse(BaseModel):
    items: List[RewardHistoryResponse]
    total: int
    page: int
    page_size: int

    class Config:
        from_attributes = True


class RewardHistoryParams(BaseModel):
    page: int = Field(1, ge=1)
    page_size: int = Field(20, ge=1, le=100)

    class Config:
        populate_by_name = True


class LearningRoadmapItem(BaseModel):
    category_id: UUID
    category_name: str
    category_path: str
    questions_attempted: int = 0
    questions_answered: int = 0
    questions_correct: int = 0
    accuracy: Optional[float] = None
    priority: str
    recommendation: str
    suggested_questions: int = 10
    estimated_minutes: int = 20


class LearningRoadmapResponse(BaseModel):
    items: List[LearningRoadmapItem] = []
    total: int = 0
    based_on_attempts: int = 0


class LeaderboardEntry(BaseModel):
    rank: int
    student_id: UUID
    display_name: str
    total_xp: int = 0
    level: int = 1
    is_current_student: bool = False


class LeaderboardResponse(BaseModel):
    scope: str
    period: str = "all"
    items: List[LeaderboardEntry] = []
    total_students: int = 0
    current_student_rank: Optional[int] = None
    page: int = 1
    page_size: int = 20
