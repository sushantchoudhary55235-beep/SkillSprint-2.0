"""
Student analytics response schemas.
"""
from datetime import datetime
from typing import Optional, List
from uuid import UUID

from pydantic import BaseModel


class StudentAnalyticsMeCodingStats(BaseModel):
    student_id: UUID
    total_submissions: int = 0
    completed_submissions: int = 0
    successful_submissions: int = 0
    success_rate: float = 0.0
    average_score: float = 0.0
    by_language: dict = {}


class StudentAnalyticsMeStreakRow(BaseModel):
    student_id: UUID
    current_streak: int = 0
    longest_streak: int = 0
    last_active_date: Optional[datetime] = None


class StudentAnalyticsMeAchievement(BaseModel):
    id: UUID
    student_id: UUID
    achievement_id: UUID
    unlocked_at: datetime


class StudentAnalyticsMeReward(BaseModel):
    id: UUID
    student_id: UUID
    reward_type: str
    title: str
    description: Optional[str] = None
    amount: Optional[int] = None
    source_type: Optional[str] = None
    source_id: Optional[UUID] = None
    created_at: datetime


class StudentAnalyticsMeItems(BaseModel):
    student_id: UUID
    summary: dict
    category_strengths: List[dict] = []
    trend: List[dict] = []
    total_trend_points: int = 0
    coding_stats: StudentAnalyticsMeCodingStats | None = None
    streak_row: StudentAnalyticsMeStreakRow | None = None
    earned_achievements: List[StudentAnalyticsMeAchievement] = []
    rewards: List[StudentAnalyticsMeReward] = []
    page: int = 1
    page_size: int = 20
