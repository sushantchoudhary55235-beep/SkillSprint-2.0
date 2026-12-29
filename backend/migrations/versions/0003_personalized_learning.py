"""persist opt-in personalized learning journey

Revision ID: 0003
Revises: 0002
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "learning_profiles",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("student_id", UUID(as_uuid=True), nullable=False),
        sa.Column("status", sa.String(30), nullable=False, server_default="pending_diagnostic"),
        sa.Column("diagnostic_attempt_id", UUID(as_uuid=True), nullable=True),
        sa.Column("skill_profile", sa.JSON(), nullable=False),
        sa.Column("daily_goal_questions", sa.Integer(), nullable=False, server_default="5"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["student_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["diagnostic_attempt_id"], ["assessment_attempts.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("student_id", name="uq_learning_profiles_student"),
    )
    op.create_table(
        "daily_learning_sessions",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("student_id", UUID(as_uuid=True), nullable=False),
        sa.Column("session_date", sa.Date(), nullable=False),
        sa.Column("topic_id", UUID(as_uuid=True), nullable=False),
        sa.Column("question_ids", sa.JSON(), nullable=False),
        sa.Column("responses", sa.JSON(), nullable=False),
        sa.Column("completed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("xp_awarded", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["student_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["topic_id"], ["question_categories.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("student_id", "session_date", name="uq_daily_learning_student_date"),
    )
    op.create_index("ix_daily_learning_student_date", "daily_learning_sessions", ["student_id", "session_date"])


def downgrade() -> None:
    op.drop_index("ix_daily_learning_student_date", table_name="daily_learning_sessions")
    op.drop_table("daily_learning_sessions")
    op.drop_table("learning_profiles")
