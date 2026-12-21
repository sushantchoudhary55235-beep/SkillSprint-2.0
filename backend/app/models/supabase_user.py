"""
Supabase User Mapping

Links a Supabase Auth user id (sub) to the corresponding application User id.
This allows Supabase Auth JWTs to resolve to existing application users without
changing the User table primary key or schema.
"""

from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Index
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class SupabaseUser(Base):
    """Mapping between a Supabase Auth user and an application user."""

    __tablename__ = "supabase_users"
    __table_args__ = (
        Index("ix_supabase_users_supabase_id", "supabase_id", unique=True),
        Index("ix_supabase_users_user_id", "user_id"),
    )

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )
    supabase_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
        comment="Supabase Auth user id (sub claim of the Supabase JWT)",
    )
    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id"),
        nullable=False,
        comment="Application User id this Supabase account is linked to",
    )
    linked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        comment="Timestamp when the mapping was created",
    )

    user: Mapped["User"] = relationship("User", back_populates="supabase_accounts")

    def __repr__(self) -> str:
        return f"<SupabaseUser(supabase_id={self.supabase_id}, user_id={self.user_id})>"
