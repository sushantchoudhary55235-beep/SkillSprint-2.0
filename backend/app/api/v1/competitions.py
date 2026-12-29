"""Competition, daily challenge, weekly mission and ranking API routes."""

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_active_user, get_current_student
from app.models.teacher_profile import TeacherProfile
from app.models.user import User
from app.schemas.competition import (
    CompetitionAnswerRequest,
    CompetitionAnswerResponse,
    CompetitionCompleteResponse,
    CompetitionCreate,
    CompetitionDetailResponse,
    CompetitionHistoryResponse,
    CompetitionJoinResponse,
    CompetitionLeaderboardResponse,
    CompetitionListResponse,
    CompetitionSummary,
)
from app.services.competition_service import (
    CompetitionPermissionError,
    CompetitionService,
    CompetitionValidationError,
    get_competition_service,
)

router = APIRouter(prefix="/competitions", tags=["Competitions & Missions"])


def _handle_error(exc: Exception) -> HTTPException:
    if isinstance(exc, CompetitionPermissionError):
        return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    if isinstance(exc, CompetitionValidationError):
        return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.get("", response_model=CompetitionListResponse)
async def list_competitions(
    kind: Optional[str] = Query(None, pattern="^(daily_challenge|weekly_mission|weekly_competition|monthly_competition|tournament)$"),
    status_filter: Optional[str] = Query(None, alias="status", pattern="^(active|scheduled|completed)$"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
    service: CompetitionService = Depends(get_competition_service),
) -> CompetitionListResponse:
    items = await service.list_competitions(db, current_user.id, kind=kind, status_filter=status_filter)
    return CompetitionListResponse(
        items=[CompetitionSummary(**item) for item in items],
        total=len(items),
    )


@router.post("", response_model=CompetitionSummary, status_code=status.HTTP_201_CREATED)
async def create_competition(
    data: CompetitionCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    service: CompetitionService = Depends(get_competition_service),
) -> CompetitionSummary:
    from app.services.assessment_service import AssessmentService

    tp = await AssessmentService()._get_teacher_profile(db, current_user.id)
    try:
        competition = await service.create_competition(db, data, current_user, tp)
    except Exception as exc:
        raise _handle_error(exc)
    return CompetitionSummary(
        id=competition.id,
        title=competition.title,
        description=competition.description,
        kind=competition.kind,
        scope=competition.scope,
        status=competition.status,
        start_at=competition.start_at,
        end_at=competition.end_at,
        difficulty=competition.difficulty,
        question_count=competition.question_count,
        xp_reward=competition.xp_reward,
        bonus_xp=competition.bonus_xp,
    )


@router.get("/me/history", response_model=CompetitionHistoryResponse)
async def get_my_competition_history(
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
    service: CompetitionService = Depends(get_competition_service),
) -> CompetitionHistoryResponse:
    data = await service.get_history(db, current_user.id, limit=limit)
    return CompetitionHistoryResponse(**data)


@router.get("/{competition_id}", response_model=CompetitionDetailResponse)
async def get_competition_detail(
    competition_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
    service: CompetitionService = Depends(get_competition_service),
) -> CompetitionDetailResponse:
    try:
        data = await service.get_detail(db, current_user.id, competition_id)
    except Exception as exc:
        raise _handle_error(exc)
    return CompetitionDetailResponse(**data)


@router.post("/{competition_id}/join", response_model=CompetitionJoinResponse)
async def join_competition(
    competition_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
    service: CompetitionService = Depends(get_competition_service),
) -> CompetitionJoinResponse:
    try:
        participant = await service.join(db, current_user.id, competition_id)
    except Exception as exc:
        raise _handle_error(exc)
    return CompetitionJoinResponse(
        participant_id=participant.id,
        competition_id=participant.competition_id,
        status=participant.status,
    )


@router.post("/{competition_id}/answer", response_model=CompetitionAnswerResponse)
async def submit_competition_answer(
    competition_id: UUID,
    data: CompetitionAnswerRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
    service: CompetitionService = Depends(get_competition_service),
) -> CompetitionAnswerResponse:
    try:
        result = await service.submit_answer(
            db, current_user.id, competition_id, data.question_id, data.selected_option_ids
        )
    except Exception as exc:
        raise _handle_error(exc)
    return CompetitionAnswerResponse(**result)


@router.post("/{competition_id}/complete", response_model=CompetitionCompleteResponse)
async def complete_competition(
    competition_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
    service: CompetitionService = Depends(get_competition_service),
) -> CompetitionCompleteResponse:
    try:
        result = await service.complete(db, current_user.id, competition_id)
    except Exception as exc:
        raise _handle_error(exc)
    return CompetitionCompleteResponse(**result)


@router.get("/{competition_id}/leaderboard", response_model=CompetitionLeaderboardResponse)
async def get_competition_leaderboard(
    competition_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
    service: CompetitionService = Depends(get_competition_service),
) -> CompetitionLeaderboardResponse:
    try:
        data = await service.get_leaderboard(db, current_user.id, competition_id)
    except Exception as exc:
        raise _handle_error(exc)
    return CompetitionLeaderboardResponse(**data)
