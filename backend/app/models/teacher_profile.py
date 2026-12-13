"""
Teacher Profile Model

Extended profile information specific to teacher users.
Includes approval workflow for teacher accounts.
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


class TeacherProfile(Base):
    """
    Teacher-specific profile information.

    Linked one-to-one with User model where role=TEACHER.
    Contains employment and institutional information.
    Includes approval workflow fields.
    """
    __tablename__ = "teacher_profiles"
    __table_args__ = (
        UniqueConstraint("employee_id", name="uq_teacher_profiles_employee_id"),
        UniqueConstraint("user_id", name="uq_teacher_profiles_user_id"),
        Index("ix_teacher_profiles_employee_id", "employee_id"),
        Index("ix_teacher_profiles_institution_id", "institution_id"),
        Index("ix_teacher_profiles_approval_status", "approval_status"),
    )

    # Primary Key
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        comment="Unique identifier for the teacher profile"
    )

    # Foreign Key to User
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        comment="Reference to the associated user"
    )

    # Teacher Specific Fields
    employee_id: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        unique=True,
        index=True,
        comment="Institution-issued employee ID"
    )
    institution_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("institutions.id", ondelete="SET NULL"),
        nullable=True,
        comment="Reference to the teacher's institution"
    )
    department: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        comment="Teacher's department or faculty"
    )
    designation: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        comment="Teacher's designation (e.g., Professor, Lecturer)"
    )

    # Approval Workflow
    approval_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="pending",
        comment="Approval status: pending, approved, rejected"
    )
    approved_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        comment="Admin user who approved this teacher account"
    )
    approved_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Timestamp when teacher account was approved"
    )
    rejection_reason: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
        comment="Reason for rejection if applicable"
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
        back_populates="teacher_profile"
    )
    institution: Mapped[Optional["Institution"]] = relationship(
        "Institution",
        back_populates="teacher_profiles"
    )
    approver: Mapped[Optional["User"]] = relationship(
        "User",
        foreign_keys=[approved_by],
        backref="approved_teachers"
    )

    def __repr__(self) -> str:
        return f"<TeacherProfile(id={self.id}, employee_id={self.employee_id}, approval_status={self.approval_status})>"