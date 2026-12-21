"""
Teacher Analytics API Routes

Read-only analytics endpoints for teachers and admins.
"""

from datetime import datetime
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_active_user, require_role
from app.models.user import User, UserRole
from app.services.analytics_service import (
    TeacherAnalyticsService,
    get_teacher_analytics_service,
    AnalyticsPermissionError,
)
from app.schemas.analytics import (
    DashboardResponse,
    AssessmentAnalyticsListResponse,
    AssessmentQuestionPerformanceResponse,
    AssessmentDifficultyPerformanceResponse,
    StudentAnalyticsResponse,
    ClassAnalyticsResponse,
    InstitutionAnalyticsResponse,
)

router = APIRouter(prefix="/analytics", tags=["Teacher Analytics"])


# ==================== Dashboard ====================


@router.get("/dashboard", response_model=DashboardResponse)
async def get_teacher_dashboard(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    analytics_service: TeacherAnalyticsService = Depends(get_teacher_analytics_service),
) -> DashboardResponse:
    """Teacher dashboard analytics scoped to permitted students and assessments."""
    if current_user.role == UserRole.STUDENT:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Students cannot view analytics")
    try:
        return await analytics_service.get_dashboard(db, current_user, page=page, page_size=page_size)
    except AnalyticsPermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))


# ==================== Assessment analytics ====================


@router.get("/assessments", response_model=AssessmentAnalyticsListResponse)
async def get_assessment_analytics(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    assessment_type: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    q: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    analytics_service: TeacherAnalyticsService = Depends(get_teacher_analytics_service),
) -> AssessmentAnalyticsListResponse:
    """Assessment-wise analytics for the current teacher/admin scope."""
    if current_user.role == UserRole.STUDENT:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Students cannot view analytics")
    try:
        return await analytics_service.get_assessment_analytics(
            db,
            current_user,
            page=page,
            page_size=page_size,
            assessment_type=assessment_type,
            status=status,
            q=q,
        )
    except AnalyticsPermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))


@router.get("/assessments/{assessment_id}/questions/performance", response_model=AssessmentQuestionPerformanceResponse)
async def get_assessment_question_performance(
    assessment_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    analytics_service: TeacherAnalyticsService = Depends(get_teacher_analytics_service),
) -> AssessmentQuestionPerformanceResponse:
    """Question-wise performance for one assessment."""
    if current_user.role == UserRole.STUDENT:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Students cannot view analytics")
    try:
        return await analytics_service.get_question_performance(db, current_user, assessment_id)
    except AnalyticsPermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))


@router.get("/assessments/{assessment_id}/difficulty/performance", response_model=AssessmentDifficultyPerformanceResponse)
async def get_assessment_difficulty_performance(
    assessment_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    analytics_service: TeacherAnalyticsService = Depends(get_teacher_analytics_service),
) -> AssessmentDifficultyPerformanceResponse:
    """Difficulty-wise performance for one assessment."""
    if current_user.role == UserRole.STUDENT:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Students cannot view analytics")
    try:
        return await analytics_service.get_difficulty_performance(db, current_user, assessment_id)
    except AnalyticsPermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))


# ==================== Student analytics ====================


@router.get("/students/{student_id}/analytics", response_model=StudentAnalyticsResponse)
async def get_student_analytics(
    student_id: UUID,
    assessment_id: Optional[UUID] = Query(None),
    category_id: Optional[UUID] = Query(None),
    from_date: Optional[datetime] = Query(None),
    to_date: Optional[datetime] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    analytics_service: TeacherAnalyticsService = Depends(get_teacher_analytics_service),
) -> StudentAnalyticsResponse:
    """Analytics for one student in the current teacher/admin scope."""
    if current_user.role == UserRole.STUDENT:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Students cannot view analytics")
    try:
        return await analytics_service.get_student_analytics(
            db,
            current_user,
            student_id,
            assessment_id=assessment_id,
            category_id=category_id,
            from_date=from_date,
            to_date=to_date,
            page=page,
            page_size=page_size,
        )
    except AnalyticsPermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))


# ==================== Class analytics ====================


@router.get("/classes/{class_identifier}/analytics", response_model=ClassAnalyticsResponse)
async def get_class_analytics(
    class_identifier: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    analytics_service: TeacherAnalyticsService = Depends(get_teacher_analytics_service),
) -> ClassAnalyticsResponse:
    """Class-level analytics for the current teacher/admin scope."""
    if current_user.role == UserRole.STUDENT:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Students cannot view analytics")
    try:
        return await analytics_service.get_class_analytics(
            db,
            current_user,
            class_identifier,
            page=page,
            page_size=page_size,
        )
    except AnalyticsPermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))


# ==================== Institution analytics ====================


@router.get("/institution/analytics", response_model=InstitutionAnalyticsResponse)
async def get_institution_analytics(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    analytics_service: TeacherAnalyticsService = Depends(get_teacher_analytics_service),
) -> InstitutionAnalyticsResponse:
    """Institution-level analytics for the current teacher/admin."""
    if current_user.role == UserRole.STUDENT:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Students cannot view analytics")
    try:
        return await analytics_service.get_institution_analytics(
            db,
            current_user,
            page=page,
            page_size=page_size,
        )
    except AnalyticsPermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
