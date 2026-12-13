"""
Institution Model

Represents educational institutions in the system.
"""
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import (
    DateTime,
    Index,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Institution(Base):
    """
    Educational institution model.

    Stores institution information for student and teacher associations.
    """
    __tablename__ = "institutions"
    __table_args__ = (
        UniqueConstraint("code", name="uq_institutions_code"),
        UniqueConstraint("email_domain", name="uq_institutions_email_domain"),
        Index("ix_institutions_code", "code"),
        Index("ix_institutions_email_domain", "email_domain"),
    )

    # Primary Key
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        comment="Unique identifier for the institution"
    )

    # Institution Fields
    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Institution name"
    )
    code: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        unique=True,
        index=True,
        comment="Unique institution code"
    )
    email_domain: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        unique=True,
        comment="Official email domain for verification"
    )
    address: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
        comment="Institution address"
    )
    city: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        comment="City"
    )
    state: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        comment="State/Province"
    )
    country: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        comment="Country"
    )
    is_active: Mapped[bool] = mapped_column(
        nullable=False,
        default=True,
        comment="Whether institution is active"
    )

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
        comment="Creation timestamp"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        comment="Last update timestamp"
    )

    # Relationships
    student_profiles: Mapped[list["StudentProfile"]] = relationship(
        "StudentProfile",
        back_populates="institution"
    )
    teacher_profiles: Mapped[list["TeacherProfile"]] = relationship(
        "TeacherProfile",
        back_populates="institution"
    )

    def __repr__(self) -> str:
        return f"<Institution(id={self.id}, name={self.name}, code={self.code})>"