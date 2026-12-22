"""
AI API Routes

AI-assisted learning endpoints for students and teachers.

Every endpoint returns an AiResponse-style payload so callers can distinguish
real AI content from graceful fallback behavior when the provider is unavailable.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_active_user, require_role
from app.models.user import User, UserRole
from app.services.ai_service import AiService, AiProviderUnavailable
from app.schemas.ai import (
    AiResponseSchema,
    ExplanationRequest,
    ExplanationResponse,
    FeedbackRequest,
    FeedbackResponse,
    RecommendationsRequest,
    RecommendationsResponse,
    WeakTopicsRequest,
    WeakTopicsResponse,
    LearningPathRequest,
    LearningPathResponse,
    PracticeContextRequest,
    PracticeContextResponse,
    QuizGenerateRequest,
    QuizGenerateResponse,
)

router = APIRouter(prefix="/ai", tags=["AI Learning"])

_AI_SERVICE_KEY = "ai_service"


def _get_ai_service() -> AiService:
    return AiService()


# ------------------------------------------------------------------
# Helper: build real-performance payloads from request input
# ------------------------------------------------------------------


def _category_strengths_from_list(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for item in items:
        out.append(
            {
                "category_id": item.get("category_id"),
                "category_name": item.get("category_name"),
                "category_path": item.get("category_path"),
                "questions_attempted": item.get("questions_attempted", 0),
                "questions_answered": item.get("questions_answered", 0),
                "questions_correct": item.get("questions_correct", 0),
                "questions_incorrect": item.get("questions_incorrect", 0),
                "accuracy_percent": item.get("accuracy_percent"),
            }
        )
    return out


async def _weak_topics_response(ai: AiService, data: WeakTopicsRequest) -> AiResponseSchema:
    category_strengths = _category_strengths_from_list(data.category_strengths or [])
    ai_result = await ai.generate_weak_topics(
        category_strengths=category_strengths,
        min_accuracy_threshold=data.min_accuracy_threshold,
    )
    return AiResponseSchema(
        available=ai_result.available,
        content=ai_result.content,
        error=ai_result.error,
        provider=ai_result.provider,
        metadata=ai_result.metadata,
    )


# ------------------------------------------------------------------
# Question explanations and learning assistance
# ------------------------------------------------------------------


@router.post(
    "/explain",
    response_model=ExplanationResponse,
    summary="AI question explanation",
    description="Get an AI-generated explanation for a question. "
    "This endpoint is available to students and teachers.",
)
async def ai_explain(
    request: ExplanationRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    ai_service: AiService = Depends(_get_ai_service),
) -> ExplanationResponse:
    try:
        result = await ai_service.generate_explanation(
            question_text=request.question_text,
            correct_answer=request.correct_answer,
            student_answer=request.student_answer,
            context=request.context,
        )
    except AiProviderUnavailable:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI service is not configured",
        )

    return ExplanationResponse(
        available=result.available,
        content=result.content,
        error=result.error,
        provider=result.provider,
        metadata=result.metadata,
    )


# ------------------------------------------------------------------
# Personalized learning recommendations
# ------------------------------------------------------------------


@router.post(
    "/recommendations",
    response_model=RecommendationsResponse,
    summary="Personalized learning recommendations",
    description="Get personalized learning recommendations based on real student "
    "performance data provided by the caller.",
)
async def ai_recommendations(
    request: RecommendationsRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    ai_service: AiService = Depends(_get_ai_service),
) -> RecommendationsResponse:
    try:
        result = await ai_service.generate_recommendations(
            student_name=request.student_name,
            attempted_categories=_category_strengths_from_list(
                request.attempted_categories or []
            ),
            attempted_questions=request.attempted_questions or [],
            recent_attempts_summary=request.recent_attempts_summary or {},
            max_recommendations=request.max_recommendations,
        )
    except AiProviderUnavailable:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI service is not configured",
        )

    return RecommendationsResponse(
        available=result.available,
        content=result.content,
        error=result.error,
        provider=result.provider,
        metadata=result.metadata,
    )


# ------------------------------------------------------------------
# Weak-topic identification
# ------------------------------------------------------------------


@router.post(
    "/weak-topics",
    response_model=WeakTopicsResponse,
    summary="Weak-topic identification",
    description="Identify weak topics from actual category performance. "
    "Input should come from real student analytics data.",
)
async def ai_weak_topics(
    request: WeakTopicsRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    ai_service: AiService = Depends(_get_ai_service),
) -> WeakTopicsResponse:
    try:
        result = await ai_service.generate_weak_topics(
            category_strengths=_category_strengths_from_list(
                request.category_strengths or []
            ),
            min_accuracy_threshold=request.min_accuracy_threshold,
        )
    except AiProviderUnavailable:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI service is not configured",
        )

    return WeakTopicsResponse(
        available=result.available,
        content=result.content,
        error=result.error,
        provider=result.provider,
        metadata=result.metadata,
    )


# ------------------------------------------------------------------
# Personalized learning paths
# ------------------------------------------------------------------


@router.post(
    "/learning-path",
    response_model=LearningPathResponse,
    summary="Personalized learning path",
    description="Generate a personalized learning path from real strengths, weak "
    "topics, and recent activity provided by the caller.",
)
async def ai_learning_path(
    request: LearningPathRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    ai_service: AiService = Depends(_get_ai_service),
) -> LearningPathResponse:
    try:
        result = await ai_service.generate_learning_path(
            student_name=request.student_name,
            goal=request.goal,
            weak_topics=request.weak_topics or [],
            strong_topics=request.strong_topics or [],
            recent_attempts_summary=request.recent_attempts_summary or {},
        )
    except AiProviderUnavailable:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI service is not configured",
        )

    return LearningPathResponse(
        available=result.available,
        content=result.content,
        error=result.error,
        provider=result.provider,
        metadata=result.metadata,
    )


# ------------------------------------------------------------------
# Context-aware practice recommendations
# ------------------------------------------------------------------


@router.post(
    "/practice-context",
    response_model=PracticeContextResponse,
    summary="Context-aware practice recommendation",
    description="Get a short context-aware hint or study focus for the current "
    "question based on recent category performance.",
)
async def ai_practice_context(
    request: PracticeContextRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    ai_service: AiService = Depends(_get_ai_service),
) -> PracticeContextResponse:
    try:
        result = await ai_service.generate_practice_context(
            current_question_text=request.current_question_text,
            current_category=request.current_category,
            recent_performance_by_category=request.recent_performance_by_category
            or {},
            recommended_focus=request.recommended_focus,
        )
    except AiProviderUnavailable:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI service is not configured",
        )

    return PracticeContextResponse(
        available=result.available,
        content=result.content,
        error=result.error,
        provider=result.provider,
        metadata=result.metadata,
    )


# ------------------------------------------------------------------
# AI-generated feedback
# ------------------------------------------------------------------


@router.post(
    "/feedback",
    response_model=FeedbackResponse,
    summary="AI-generated feedback",
    description="Generate personalized post-assessment feedback for a student "
    "from real summary data provided by the caller.",
)
async def ai_feedback(
    request: FeedbackRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    ai_service: AiService = Depends(_get_ai_service),
) -> FeedbackResponse:
    try:
        result = await ai_service.generate_feedback(
            student_name=request.student_name,
            assessment_title=request.assessment_title,
            summary=request.summary or {},
            tone=request.tone,
        )
    except AiProviderUnavailable:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI service is not configured",
        )

    return FeedbackResponse(
        available=result.available,
        content=result.content,
        error=result.error,
        provider=result.provider,
        metadata=result.metadata,
    )


# ------------------------------------------------------------------
# AI quiz question generation
# ------------------------------------------------------------------


@router.post(
    "/generate-quiz",
    response_model=QuizGenerateResponse,
    summary="Generate AI quiz questions",
    description="Generate a set of AI-powered quiz questions based on topic, "
    "difficulty, and question count. Returns structured quiz data or a "
    "graceful fallback when the AI provider is unavailable.",
)
async def ai_generate_quiz(
    request: QuizGenerateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    ai_service: AiService = Depends(_get_ai_service),
) -> QuizGenerateResponse:
    try:
        result = await ai_service.generate_quiz_questions(
            topic=request.topic,
            difficulty=request.difficulty,
            question_count=request.question_count,
            category_strengths=request.category_strengths,
            student_name=request.student_name,
        )
    except AiProviderUnavailable:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI service is not configured",
        )

    return QuizGenerateResponse(
        available=result.available,
        content=result.content,
        error=result.error,
        provider=result.provider,
        metadata=result.metadata,
    )
