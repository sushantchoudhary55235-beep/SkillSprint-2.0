"""Schemas for opt-in personalized daily learning."""

from datetime import date, datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class LearningStatusResponse(BaseModel):
    activated: bool
    status: str
    skill_profile: Dict[str, Any] = {}
    current_difficulty: str = "easy"
    daily_goal_questions: int = 5
    diagnostic_attempt_id: Optional[UUID] = None
    activated_at: Optional[datetime] = None
    paused_at: Optional[datetime] = None
    last_session_date: Optional[date] = None


class LearningQuestionOption(BaseModel):
    id: UUID
    text: str
    sort_order: int = 0


class LearningQuestionResponse(BaseModel):
    id: UUID
    title: str
    stem: str
    question_type: str
    difficulty: str
    category_id: Optional[UUID] = None
    category_name: Optional[str] = None
    points: int = 1
    options: List[LearningQuestionOption] = []
    selected_option_ids: List[UUID] = []
    answered: bool = False
    is_correct: Optional[bool] = None


class LearningSessionResponse(BaseModel):
    id: UUID
    session_date: date
    mode: str
    difficulty: str
    topic_id: UUID
    topic_name: str
    total_questions: int
    answered_questions: int
    correct_count: int
    completed: bool
    xp_awarded: int
    time_limit_seconds: Optional[int] = None
    created_at: datetime
    completed_at: Optional[datetime] = None
    questions: List[LearningQuestionResponse] = []


class LearningSessionListResponse(BaseModel):
    items: List[LearningSessionResponse] = []
    total: int = 0


class LearningSessionCreateRequest(BaseModel):
    mode: str = Field("practice", pattern="^(daily|practice|challenge|revision)$")


class LearningAnswerRequest(BaseModel):
    question_id: UUID
    selected_option_ids: List[UUID] = []
    time_spent_seconds: int = Field(0, ge=0, le=3600)


class LearningAnswerResponse(BaseModel):
    question_id: UUID
    is_correct: bool
    score: float
    answered_questions: int
    total_questions: int


class LearningCompleteResponse(BaseModel):
    session_id: UUID
    score: float
    correct_count: int
    total_questions: int
    xp_awarded: int
    newly_unlocked_achievements: List[str] = []
    difficulty_updated: Optional[str] = None


class SkillTopicSummary(BaseModel):
    category_id: UUID
    category_name: str
    accuracy: Optional[float] = None
