"""
Student Profile Model

Extended profile information specific to student users.
"""
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class StudentProfile(Base):
    """
    Student-specific profile information.

    Linked one-to-one with User model where role=STUDENT.
    Contains academic and institutional information.
    """
    __tablename__ = "student_profiles"
    __table_args__ = (
        UniqueConstraint("student_id", name="uq_student_profiles_student_id"),
        UniqueConstraint("user_id", name="uq_student_profiles_user_id"),
        Index("ix_student_profiles_student_id", "student_id"),
        Index("ix_student_profiles_institution_id", "institution_id"),
    )

    # Primary Key
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        comment="Unique identifier for the student profile"
    )

    # Foreign Key to User
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        comment="Reference to the associated user"
    )

    # Student Specific Fields
    student_id: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        unique=True,
        index=True,
        comment="Institution-issued student ID"
    )
    institution_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("institutions.id", ondelete="SET NULL"),
        nullable=True,
        comment="Reference to the student's institution"
    )

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
        comment="Profile creation timestamp"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        comment="Last update timestamp"
    )

    # Relationships
    user: Mapped["User"] = relationship(
        "User",
        back_populates="student_profile"
    )
    institution: Mapped[Optional["Institution"]] = relationship(
        "Institution",
        back_populates="student_profiles"
    )

    def __repr__(self) -> str:
        return f"<StudentProfile(id={self.id}, student_id={self.student_id}, user_id={self.user_id})>"