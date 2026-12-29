"""Schemas for competitions, daily challenges, weekly missions and rankings."""

from datetime import datetime
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.learning_journey import LearningQuestionResponse


class CompetitionCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)
    description: Optional[str] = Field(None, max_length=1000)
    kind: str = Field("tournament", pattern="^(daily_challenge|weekly_mission|weekly_competition|monthly_competition|tournament)$")
    scope: str = Field("institution", pattern="^(global|institution)$")
    start_at: datetime
    end_at: datetime
    difficulty: Optional[str] = Field(None, pattern="^(easy|medium|hard)$")
    question_count: int = Field(5, ge=1, le=30)
    xp_reward: int = Field(20, ge=0, le=1000)
    bonus_xp: int = Field(0, ge=0, le=1000)


class CompetitionSummary(BaseModel):
    id: UUID
    title: str
    description: Optional[str] = None
    kind: str
    scope: str
    status: str
    start_at: datetime
    end_at: datetime
    difficulty: Optional[str] = None
    question_count: int
    xp_reward: int
    bonus_xp: int
    joined: bool = False
    participant_status: Optional[str] = None
    score: Optional[float] = None
    rank: Optional[int] = None


class CompetitionListResponse(BaseModel):
    items: List[CompetitionSummary] = []
    total: int = 0


class CompetitionDetailResponse(CompetitionSummary):
    questions: List[LearningQuestionResponse] = []
    answered_count: int = 0
    correct_count: int = 0


class CompetitionJoinResponse(BaseModel):
    participant_id: UUID
    competition_id: UUID
    status: str


class CompetitionAnswerRequest(BaseModel):
    question_id: UUID
    selected_option_ids: List[UUID] = []


class CompetitionAnswerResponse(BaseModel):
    question_id: UUID
    is_correct: bool
    points_earned: float
    score: float
    answered_count: int
    correct_count: int
    total_questions: int


class CompetitionCompleteResponse(BaseModel):
    participant_id: UUID
    competition_id: UUID
    score: float
    correct_count: int
    answered_count: int
    total_questions: int
    rank: int
    xp_awarded: int
    bonus_xp: int
    newly_unlocked_achievements: List[str] = []


class CompetitionLeaderboardEntry(BaseModel):
    rank: int
    student_id: UUID
    display_name: str
    score: float
    correct_count: int
    is_current_student: bool = False


class CompetitionLeaderboardResponse(BaseModel):
    competition_id: UUID
    items: List[CompetitionLeaderboardEntry] = []
    total_participants: int = 0


class RankingHistoryItem(BaseModel):
    id: UUID
    competition_id: Optional[UUID] = None
    competition_title: Optional[str] = None
    scope: str
    period_type: str
    period_key: str
    rank: int
    score: float
    xp_awarded: int
    recorded_at: datetime


class CompetitionHistoryResponse(BaseModel):
    ranking_history: List[RankingHistoryItem] = []
    rewards: List[dict] = []
