"""Personalized learning journey API routes (opt-in)."""

from uuid import UUID
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_student
from app.models.user import User
from app.schemas.learning_journey import (
    LearningAnswerRequest,
    LearningAnswerResponse,
    LearningCompleteResponse,
    LearningSessionCreateRequest,
    LearningSessionListResponse,
    LearningSessionResponse,
    LearningStatusResponse,
)
from app.services.learning_journey_service import (
    LearningJourneyService,
    LearningPermissionError,
    LearningValidationError,
    get_learning_journey_service,
)

router = APIRouter(prefix="/learning", tags=["Personalized Learning"])


def _handle_error(exc: Exception) -> HTTPException:
    if isinstance(exc, LearningPermissionError):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    if isinstance(exc, LearningValidationError):
        return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.get("/status", response_model=LearningStatusResponse)
async def get_learning_status(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
    service: LearningJourneyService = Depends(get_learning_journey_service),
) -> LearningStatusResponse:
    data = await service.get_status(db, current_user.id)
    return LearningStatusResponse(**data)


@router.post("/activate", response_model=LearningStatusResponse)
async def activate_learning(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
    service: LearningJourneyService = Depends(get_learning_journey_service),
) -> LearningStatusResponse:
    await service.activate(db, current_user.id)
    data = await service.get_status(db, current_user.id)
    return LearningStatusResponse(**data)


@router.post("/pause", response_model=LearningStatusResponse)
async def pause_learning(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
    service: LearningJourneyService = Depends(get_learning_journey_service),
) -> LearningStatusResponse:
    try:
        await service.pause(db, current_user.id)
    except Exception as exc:
        raise _handle_error(exc)
    data = await service.get_status(db, current_user.id)
    return LearningStatusResponse(**data)


@router.post("/resume", response_model=LearningStatusResponse)
async def resume_learning(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
    service: LearningJourneyService = Depends(get_learning_journey_service),
) -> LearningStatusResponse:
    try:
        await service.resume(db, current_user.id)
    except Exception as exc:
        raise _handle_error(exc)
    data = await service.get_status(db, current_user.id)
    return LearningStatusResponse(**data)


@router.post("/diagnostic/complete", response_model=LearningStatusResponse)
async def complete_diagnostic(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
    service: LearningJourneyService = Depends(get_learning_journey_service),
) -> LearningStatusResponse:
    try:
        await service.complete_diagnostic(db, current_user.id)
    except Exception as exc:
        raise _handle_error(exc)
    data = await service.get_status(db, current_user.id)
    return LearningStatusResponse(**data)


@router.get("/sessions/today", response_model=LearningSessionResponse)
async def get_today_session(
    mode: str = Query("daily", pattern="^(daily|practice|challenge|revision)$"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
    service: LearningJourneyService = Depends(get_learning_journey_service),
) -> LearningSessionResponse:
    try:
        session = await service.get_or_create_today_session(db, current_user.id, mode)
        data = await service._serialize_session(db, session, include_questions=True)
    except Exception as exc:
        raise _handle_error(exc)
    return LearningSessionResponse(**data)


@router.post("/sessions", response_model=LearningSessionResponse, status_code=status.HTTP_201_CREATED)
async def create_session(
    data: LearningSessionCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
    service: LearningJourneyService = Depends(get_learning_journey_service),
) -> LearningSessionResponse:
    try:
        session = await service.create_session(db, current_user.id, data.mode)
        payload = await service._serialize_session(db, session, include_questions=True)
    except Exception as exc:
        raise _handle_error(exc)
    return LearningSessionResponse(**payload)


@router.get("/sessions/history", response_model=LearningSessionListResponse)
async def get_session_history(
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
    service: LearningJourneyService = Depends(get_learning_journey_service),
) -> LearningSessionListResponse:
    items = await service.get_history(db, current_user.id, limit=limit)
    return LearningSessionListResponse(
        items=[LearningSessionResponse(**item) for item in items],
        total=len(items),
    )


@router.get("/sessions/{session_id}", response_model=LearningSessionResponse)
async def get_session(
    session_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
    service: LearningJourneyService = Depends(get_learning_journey_service),
) -> LearningSessionResponse:
    try:
        data = await service.get_session(db, current_user.id, session_id)
    except Exception as exc:
        raise _handle_error(exc)
    return LearningSessionResponse(**data)


@router.post("/sessions/{session_id}/answer", response_model=LearningAnswerResponse)
async def submit_session_answer(
    session_id: UUID,
    data: LearningAnswerRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
    service: LearningJourneyService = Depends(get_learning_journey_service),
) -> LearningAnswerResponse:
    try:
        result = await service.submit_answer(
            db,
            current_user.id,
            session_id,
            data.question_id,
            data.selected_option_ids,
            time_spent_seconds=data.time_spent_seconds,
        )
    except Exception as exc:
        raise _handle_error(exc)
    return LearningAnswerResponse(**result)


@router.post("/sessions/{session_id}/complete", response_model=LearningCompleteResponse)
async def complete_session(
    session_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
    service: LearningJourneyService = Depends(get_learning_journey_service),
) -> LearningCompleteResponse:
    try:
        result = await service.complete_session(db, current_user.id, session_id)
    except Exception as exc:
        raise _handle_error(exc)
    return LearningCompleteResponse(**result)
