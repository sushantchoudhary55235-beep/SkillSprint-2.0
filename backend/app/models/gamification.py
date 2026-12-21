"""
Gamification Models

XP, levels, streaks, achievements and rewards tied to student activity.
"""

import uuid
from datetime import datetime
from typing import Optional, List

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class XpLevel(Base):
    """Level thresholds. One row per level; XP required to reach it."""

    __tablename__ = "xp_levels"
    __table_args__ = (
        Index("ix_xp_levels_level", "level"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        comment="Primary key",
    )
    level: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        unique=True,
        comment="Level number (1-based)",
    )
    xp_required: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Cumulative XP required to reach this level",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
    )

    def __repr__(self) -> str:
        return f"<XpLevel(level={self.level}, xp_required={self.xp_required})>"


class Badge(Base):
    """Badge definition (title, icon, description)."""

    __tablename__ = "badges"
    __table_args__ = (
        UniqueConstraint("slug", name="uq_badges_slug"),
        Index("ix_badges_slug", "slug"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        comment="Primary key",
    )
    slug: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        unique=True,
        comment="Unique slug for the badge",
    )
    title: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
        comment="Badge title",
    )
    description: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
    )
    icon: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        comment="Icon identifier (frontend-driven)",
    )
    is_system: Mapped[bool] = mapped_column(
        default=True,
        comment="System vs custom badge",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
    )

    def __repr__(self) -> str:
        return f"<Badge(slug={self.slug}, title={self.title})>"


class Achievement(Base):
    """Achievement definition, linked to one badge."""

    __tablename__ = "achievements"
    __table_args__ = (
        UniqueConstraint("code", name="uq_achievements_code"),
        Index("ix_achievements_code", "code"),
        Index("ix_achievements_badge_id", "badge_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        comment="Primary key",
    )
    code: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        unique=True,
        comment="Machine-readable achievement code",
    )
    title: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
    )
    description: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
    )
    badge_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("badges.id", ondelete="CASCADE"),
        nullable=False,
    )
    category: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="e.g. practice, assessment, streak",
    )
    is_system: Mapped[bool] = mapped_column(
        default=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
    )

    badge: Mapped["Badge"] = relationship("Badge", backref="achievements")

    def __repr__(self) -> str:
        return f"<Achievement(code={self.code}, title={self.title})>"


class AchievementBadge(Base):
    """Link table between achievements and badges (denormalized convenience + many-to-many if needed)."""

    __tablename__ = "achievement_badges"
    __table_args__ = (
        UniqueConstraint("achievement_id", "badge_id", name="uq_achievement_badges"),
        Index("ix_achievement_badges_achievement_id", "achievement_id"),
        Index("ix_achievement_badges_badge_id", "badge_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    achievement_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("achievements.id", ondelete="CASCADE"),
        nullable=False,
    )
    badge_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("badges.id", ondelete="CASCADE"),
        nullable=False,
    )

    achievement: Mapped["Achievement"] = relationship("Achievement", backref="badge_links")
    badge: Mapped["Badge"] = relationship("Badge", backref="achievement_links")

    def __repr__(self) -> str:
        return f"<AchievementBadge(achievement_id={self.achievement_id}, badge_id={self.badge_id})>"


class StudentAchievement(Base):
    """Records unlocked achievements per student (prevents duplicates)."""

    __tablename__ = "student_achievements"
    __table_args__ = (
        UniqueConstraint("student_id", "achievement_id", name="uq_student_achievement"),
        Index("ix_student_achievements_student_id", "student_id"),
        Index("ix_student_achievements_achievement_id", "achievement_id"),
        Index("ix_student_achievements_unlocked_at", "unlocked_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    achievement_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("achievements.id", ondelete="CASCADE"),
        nullable=False,
    )
    unlocked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
    )

    achievement: Mapped["Achievement"] = relationship("Achievement", backref="student_unlocks")

    def __repr__(self) -> str:
        return f"<StudentAchievement(student_id={self.student_id}, achievement_id={self.achievement_id})>"


class XpAward(Base):
    """Immutable XP award records. Used for duplicate prevention and reward history."""

    __tablename__ = "xp_awards"
    __table_args__ = (
        UniqueConstraint("student_id", "event_type", "event_key", name="uq_xp_award_event"),
        Index("ix_xp_awards_student_id", "student_id"),
        Index("ix_xp_awards_event_type", "event_type"),
        Index("ix_xp_awards_created_at", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    xp_earned: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )
    event_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="e.g. attempt_submitted, attempt_passed, practice_completed, streak_milestone",
    )
    event_key: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Deterministic key identifying the event to prevent duplicates",
    )
    description: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
    )
    source_type: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
        comment="assessment, practice, streak, etc.",
    )
    source_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
    )

    def __repr__(self) -> str:
        return f"<XpAward(student_id={self.student_id}, event_type={self.event_type}, xp_earned={self.xp_earned})>"


class StudentXpLevel(Base):
    """Student's current level (denormalized for fast reads)."""

    __tablename__ = "student_xp_levels"
    __table_args__ = (
        UniqueConstraint("student_id", name="uq_student_xp_level"),
        Index("ix_student_xp_levels_student_id", "student_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    level: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
    )
    total_xp: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
    )

    def __repr__(self) -> str:
        return f"<StudentXpLevel(student_id={self.student_id}, level={self.level}, total_xp={self.total_xp})>"


class Streak(Base):
    """Daily learning streak per student."""

    __tablename__ = "streaks"
    __table_args__ = (
        UniqueConstraint("student_id", name="uq_streak_student"),
        Index("ix_streak_student_id", "student_id"),
        Index("ix_streak_last_active_date", "last_active_date"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    current_streak: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )
    longest_streak: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )
    last_active_date: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="UTC date of last activity",
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
    )

    def __repr__(self) -> str:
        return f"<Streak(student_id={self.student_id}, current_streak={self.current_streak})>"


class RewardHistory(Base):
    """Unified reward history: XP awards and achievement unlocks in one timeline."""

    __tablename__ = "reward_history"
    __table_args__ = (
        Index("ix_reward_history_student_id", "student_id"),
        Index("ix_reward_history_created_at", "created_at"),
        Index("ix_reward_history_type", "reward_type"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    reward_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="xp_award, achievement_unlock, streak_milestone",
    )
    title: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
    )
    description: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
    )
    amount: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        comment="XP amount for xp_award; milestone number for streak milestones",
    )
    source_type: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
    )
    source_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
    )

    def __repr__(self) -> str:
        return f"<RewardHistory(student_id={self.student_id}, reward_type={self.reward_type}, title={self.title})>"
