"""Persisted opt-in personalized learning journeys."""

import uuid
from datetime import date, datetime
from typing import Optional

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, JSON, String, UniqueConstraint, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class LearningProfile(Base):
    __tablename__ = "learning_profiles"
    __table_args__ = (
        UniqueConstraint("student_id", name="uq_learning_profiles_student"),
        Index("ix_learning_profiles_status", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    student_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    # pending_diagnostic -> active <-> paused
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="pending_diagnostic")
    diagnostic_attempt_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("assessment_attempts.id", ondelete="SET NULL"), nullable=True)
    skill_profile: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    daily_goal_questions: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    current_difficulty: Mapped[str] = mapped_column(String(20), nullable=False, default="easy")
    activated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    paused_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_session_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)


class DailyLearningSession(Base):
    __tablename__ = "daily_learning_sessions"
    __table_args__ = (
        Index("ix_daily_learning_student_date", "student_id", "session_date"),
        Index("ix_daily_learning_student_mode", "student_id", "mode"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    student_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    session_date: Mapped[date] = mapped_column(Date, nullable=False)
    topic_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("question_categories.id", ondelete="CASCADE"), nullable=False)
    # daily, practice, challenge, revision
    mode: Mapped[str] = mapped_column(String(20), nullable=False, default="daily")
    difficulty: Mapped[str] = mapped_column(String(20), nullable=False, default="easy")
    question_ids: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    responses: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    total_questions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    correct_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    completed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    xp_awarded: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
