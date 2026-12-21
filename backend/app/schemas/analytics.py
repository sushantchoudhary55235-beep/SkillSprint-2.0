"""
Teacher Analytics Schemas

Read-only analytics responses for teachers and admins.
"""

from datetime import datetime
from typing import Optional, List
from uuid import UUID

from pydantic import BaseModel, Field


# ==================== Dashboard ====================


class TeacherDashboardSummary(BaseModel):
    total_students: int = 0
    active_students: int = 0
    total_assessments_created: int = 0
    assessment_participation_count: int = 0
    completed_assessment_count: int = 0
    completion_rate_percent: Optional[float] = None
    average_score_percent: Optional[float] = None
    total_attempts: int = 0
    submitted_attempts: int = 0
    in_progress_attempts: int = 0


class StudentPerformanceSnapshot(BaseModel):
    student_id: UUID
    full_name: Optional[str] = None
    email: Optional[str] = None
    total_attempts: int = 0
    submitted_attempts: int = 0
    average_score_percent: Optional[float] = None
    best_score_percent: Optional[float] = None
    worst_score_percent: Optional[float] = None
    completed_assessment_count: int = 0
    last_activity_at: Optional[datetime] = None
    needs_attention: bool = False


class DashboardResponse(BaseModel):
    teacher_id: UUID
    institution_id: Optional[UUID] = None
    summary: TeacherDashboardSummary
    student_summaries: List[StudentPerformanceSnapshot] = []
    page: int = 1
    page_size: int = 20
    total_students_returned: int = 0


# ==================== Assessment analytics ====================


class AssessmentAnalyticsItem(BaseModel):
    assessment_id: UUID
    title: str
    assessment_type: str
    status: str
    visibility: str
    owner_type: str
    owner_id: Optional[UUID] = None
    total_participants: int = 0
    total_attempts: int = 0
    submitted_attempts: int = 0
    average_score_percent: Optional[float] = None
    highest_score_percent: Optional[float] = None
    lowest_score_percent: Optional[float] = None
    completed_count: int = 0
    pending_evaluation_count: int = 0
    completion_rate_percent: Optional[float] = None
    correct_response_rate_percent: Optional[float] = None
    incorrect_response_rate_percent: Optional[float] = None


class AssessmentAnalyticsListResponse(BaseModel):
    items: List[AssessmentAnalyticsItem] = []
    total: int = 0
    page: int = 1
    page_size: int = 20


class QuestionPerformanceItem(BaseModel):
    question_id: UUID
    question_title: str
    question_type: str
    difficulty: str
    category_id: Optional[UUID] = None
    category_name: Optional[str] = None
    total_answers: int = 0
    correct_answers: int = 0
    incorrect_answers: int = 0
    correct_rate_percent: Optional[float] = None
    incorrect_rate_percent: Optional[float] = None


class AssessmentQuestionPerformanceResponse(BaseModel):
    assessment_id: UUID
    assessment_title: str
    items: List[QuestionPerformanceItem] = []
    total_questions: int = 0
    total_answers: int = 0
    overall_correct_rate_percent: Optional[float] = None
    overall_incorrect_rate_percent: Optional[float] = None


class DifficultyPerformanceItem(BaseModel):
    difficulty: str
    total_answers: int = 0
    correct_answers: int = 0
    incorrect_answers: int = 0
    correct_rate_percent: Optional[float] = None
    incorrect_rate_percent: Optional[float] = None


class AssessmentDifficultyPerformanceResponse(BaseModel):
    assessment_id: UUID
    assessment_title: str
    items: List[DifficultyPerformanceItem] = []
    total_answers: int = 0
    overall_correct_rate_percent: Optional[float] = None
    overall_incorrect_rate_percent: Optional[float] = None


# ==================== Student analytics ====================


class StudentAnalyticsQueryParams(BaseModel):
    assessment_id: Optional[UUID] = None
    category_id: Optional[UUID] = None
    from_date: Optional[datetime] = None
    to_date: Optional[datetime] = None
    page: int = Field(1, ge=1)
    page_size: int = Field(20, ge=1, le=100)


class StudentAnalyticsSummary(BaseModel):
    student_id: UUID
    full_name: Optional[str] = None
    email: Optional[str] = None
    total_attempts: int = 0
    submitted_attempts: int = 0
    average_score_percent: Optional[float] = None
    best_score_percent: Optional[float] = None
    worst_score_percent: Optional[float] = None
    completed_assessment_count: int = 0
    last_activity_at: Optional[datetime] = None
    needs_attention: bool = False


class StudentTrendPoint(BaseModel):
    occurred_at: datetime
    assessment_id: UUID
    assessment_title: str
    score_percent: Optional[float] = None
    max_score: Optional[int] = None
    points_earned: Optional[float] = None
    status: str


class StudentCategoryStrengthItem(BaseModel):
    category_id: Optional[UUID] = None
    category_name: Optional[str] = None
    category_path: Optional[str] = None
    questions_attempted: int = 0
    questions_answered: int = 0
    questions_correct: int = 0
    questions_incorrect: int = 0
    accuracy_percent: Optional[float] = None


class StudentAnalyticsResponse(BaseModel):
    student_id: UUID
    summary: StudentAnalyticsSummary
    trend: List[StudentTrendPoint] = []
    category_strengths: List[StudentCategoryStrengthItem] = []
    total_trend_points: int = 0
    page: int = 1
    page_size: int = 20


# ==================== Class / institution analytics ====================


class ClassAnalyticsSummary(BaseModel):
    class_identifier: str
    class_type: str
    institution_id: Optional[UUID] = None
    total_students: int = 0
    active_students: int = 0
    total_assessments_created: int = 0
    total_attempts: int = 0
    submitted_attempts: int = 0
    average_score_percent: Optional[float] = None
    completion_rate_percent: Optional[float] = None


class ClassStudentComparisonItem(BaseModel):
    student_id: UUID
    full_name: Optional[str] = None
    email: Optional[str] = None
    total_attempts: int = 0
    submitted_attempts: int = 0
    average_score_percent: Optional[float] = None
    best_score_percent: Optional[float] = None
    completed_assessment_count: int = 0
    last_activity_at: Optional[datetime] = None
    rank: Optional[int] = None


class ClassAnalyticsResponse(BaseModel):
    summary: ClassAnalyticsSummary
    student_comparison: List[ClassStudentComparisonItem] = []
    category_performances: List[StudentCategoryStrengthItem] = []
    page: int = 1
    page_size: int = 20
    total_students_returned: int = 0


class InstitutionAnalyticsSummary(BaseModel):
    institution_id: Optional[UUID] = None
    institution_name: Optional[str] = None
    total_students: int = 0
    active_students: int = 0
    total_assessments_created: int = 0
    total_attempts: int = 0
    submitted_attempts: int = 0
    average_score_percent: Optional[float] = None
    completion_rate_percent: Optional[float] = None


class InstitutionAnalyticsResponse(BaseModel):
    summary: InstitutionAnalyticsSummary
    student_summaries: List[StudentPerformanceSnapshot] = []
    assessment_summaries: List[AssessmentAnalyticsItem] = []
    category_performances: List[StudentCategoryStrengthItem] = []
    page: int = 1
    page_size: int = 20
    total_students_returned: int = 0
