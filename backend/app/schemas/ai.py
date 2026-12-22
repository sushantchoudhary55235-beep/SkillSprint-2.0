"""
AI Request/Response Schemas

Schemas for AI-assisted learning endpoints.

All AI responses include an `available` flag and optional error so callers can
distinguish real AI content from graceful fallback responses.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class AiResponseSchema(BaseModel):
    """Common shape for AI responses."""

    available: bool = Field(
        description="Whether this response contains real AI content."
    )
    content: Optional[str] = Field(
        default=None,
        description="AI-generated content if available.",
    )
    error: Optional[str] = Field(
        default=None,
        description="User-facing error message if AI is unavailable.",
    )
    provider: str = Field(
        default="gemini",
        description="AI provider identifier.",
    )
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Provider or response metadata.",
    )


# ------------------------------------------------------------------
# Explanation and learning assistance
# ------------------------------------------------------------------


class ExplanationRequest(BaseModel):
    question_text: str = Field(
        description="Question stem or prompt to explain."
    )
    correct_answer: str = Field(
        description="Correct answer or correct reasoning for the question."
    )
    student_answer: Optional[str] = Field(
        default=None,
        description="Optional student answer for targeted explanation.",
    )
    context: Optional[str] = Field(
        default=None,
        description="Optional context, such as category or topic.",
    )


class ExplanationResponse(AiResponseSchema):
    """AI-generated question explanation response."""


# ------------------------------------------------------------------
# Personalized learning recommendations
# ------------------------------------------------------------------


class RecommendationsRequest(BaseModel):
    student_name: str = Field(
        description="Name of the student to personalize for."
    )
    attempted_categories: Optional[List[Dict[str, Any]]] = Field(
        default=None,
        description="Real category performance data.",
    )
    attempted_questions: Optional[List[Dict[str, Any]]] = Field(
        default=None,
        description="Real question-level performance data.",
    )
    recent_attempts_summary: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Recent activity summary from real data.",
    )
    max_recommendations: int = Field(
        default=5,
        ge=1,
        le=10,
        description="Maximum number of recommendations to request.",
    )


class RecommendationsResponse(AiResponseSchema):
    """Personalized learning recommendations response."""


# ------------------------------------------------------------------
# Weak-topic identification
# ------------------------------------------------------------------


class WeakTopicsRequest(BaseModel):
    category_strengths: Optional[List[Dict[str, Any]]] = Field(
        default=None,
        description="Real category performance data from student analytics.",
    )
    min_accuracy_threshold: float = Field(
        default=60.0,
        ge=0,
        le=100,
        description="Accuracy below this value is treated as weak.",
    )


class WeakTopicsResponse(AiResponseSchema):
    """Weak-topic identification response."""


# ------------------------------------------------------------------
# Personalized learning paths
# ------------------------------------------------------------------


class LearningPathRequest(BaseModel):
    student_name: str = Field(
        description="Name of the student to personalize for."
    )
    goal: str = Field(
        description="Learning goal, such as exam topic focus."
    )
    weak_topics: Optional[List[Dict[str, Any]]] = Field(
        default=None,
        description="Real weak-topic data.",
    )
    strong_topics: Optional[List[Dict[str, Any]]] = Field(
        default=None,
        description="Real strong-topic data.",
    )
    recent_attempts_summary: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Recent activity summary from real data.",
    )


class LearningPathResponse(AiResponseSchema):
    """Personalized learning path response."""


# ------------------------------------------------------------------
# Context-aware practice recommendations
# ------------------------------------------------------------------


class PracticeContextRequest(BaseModel):
    current_question_text: str = Field(
        description="Current question text for context-aware help."
    )
    current_category: Optional[str] = Field(
        default=None,
        description="Current question category if known.",
    )
    recent_performance_by_category: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Recent performance grouped by category.",
    )
    recommended_focus: Optional[str] = Field(
        default=None,
        description="Optional focus area for this session.",
    )


class PracticeContextResponse(AiResponseSchema):
    """Context-aware practice recommendation response."""


# ------------------------------------------------------------------
# AI-generated feedback
# ------------------------------------------------------------------


class FeedbackRequest(BaseModel):
    student_name: str = Field(
        description="Name of the student to personalize feedback for."
    )
    assessment_title: str = Field(
        description="Assessment title for context."
    )
    summary: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Real performance summary for the assessment.",
    )
    tone: str = Field(
        default="supportive",
        description="Requested feedback tone.",
    )


class FeedbackResponse(AiResponseSchema):
    """AI-generated feedback response."""


# ------------------------------------------------------------------
# AI quiz question generation
# ------------------------------------------------------------------


class QuizGenerateRequest(BaseModel):
    topic: Optional[str] = Field(
        default=None,
        description="Optional topic or category for quiz focus.",
    )
    difficulty: Optional[str] = Field(
        default=None,
        description="Optional difficulty filter: easy, medium, hard.",
    )
    question_count: int = Field(
        default=5,
        ge=1,
        le=20,
        description="Number of quiz questions to generate.",
    )
    category_strengths: Optional[List[Dict[str, Any]]] = Field(
        default=None,
        description="Optional real category performance data for context.",
    )
    student_name: Optional[str] = Field(
        default=None,
        description="Optional student name for personalization.",
    )


class QuizGenerateResponse(AiResponseSchema):
    """AI-generated quiz questions response.

    The `content` field contains a JSON string representing an array of
    quiz question objects when available.
    """
