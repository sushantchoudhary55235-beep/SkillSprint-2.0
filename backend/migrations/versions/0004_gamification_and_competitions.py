"""gamification, personalized learning activation and competitions

Revision ID: 0004
Revises: 0003
"""
import uuid

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def _id(key: str) -> uuid.UUID:
    return uuid.uuid5(uuid.NAMESPACE_DNS, f"skillsprint.{key}")


def upgrade() -> None:
    # ---------- Gamification tables ----------
    op.create_table(
        "xp_levels",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("level", sa.Integer(), nullable=False),
        sa.Column("xp_required", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("level"),
    )
    op.create_index("ix_xp_levels_level", "xp_levels", ["level"])

    op.create_table(
        "badges",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("slug", sa.String(100), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("description", sa.String(500), nullable=True),
        sa.Column("icon", sa.String(100), nullable=True),
        sa.Column("is_system", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug", name="uq_badges_slug"),
    )
    op.create_index("ix_badges_slug", "badges", ["slug"])

    op.create_table(
        "achievements",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("code", sa.String(100), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("description", sa.String(500), nullable=True),
        sa.Column("badge_id", UUID(as_uuid=True), nullable=False),
        sa.Column("category", sa.String(50), nullable=False),
        sa.Column("is_system", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["badge_id"], ["badges.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code", name="uq_achievements_code"),
    )
    op.create_index("ix_achievements_code", "achievements", ["code"])
    op.create_index("ix_achievements_badge_id", "achievements", ["badge_id"])

    op.create_table(
        "achievement_badges",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("achievement_id", UUID(as_uuid=True), nullable=False),
        sa.Column("badge_id", UUID(as_uuid=True), nullable=False),
        sa.ForeignKeyConstraint(["achievement_id"], ["achievements.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["badge_id"], ["badges.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("achievement_id", "badge_id", name="uq_achievement_badges"),
    )

    op.create_table(
        "student_achievements",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("student_id", UUID(as_uuid=True), nullable=False),
        sa.Column("achievement_id", UUID(as_uuid=True), nullable=False),
        sa.Column("unlocked_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["student_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["achievement_id"], ["achievements.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("student_id", "achievement_id", name="uq_student_achievement"),
    )

    op.create_table(
        "xp_awards",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("student_id", UUID(as_uuid=True), nullable=False),
        sa.Column("xp_earned", sa.Integer(), nullable=False),
        sa.Column("event_type", sa.String(50), nullable=False),
        sa.Column("event_key", sa.String(255), nullable=False),
        sa.Column("description", sa.String(500), nullable=True),
        sa.Column("source_type", sa.String(50), nullable=True),
        sa.Column("source_id", UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["student_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("student_id", "event_type", "event_key", name="uq_xp_award_event"),
    )
    op.create_index("ix_xp_awards_student_id", "xp_awards", ["student_id"])

    op.create_table(
        "student_xp_levels",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("student_id", UUID(as_uuid=True), nullable=False),
        sa.Column("level", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("total_xp", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["student_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("student_id", name="uq_student_xp_level"),
    )

    op.create_table(
        "streaks",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("student_id", UUID(as_uuid=True), nullable=False),
        sa.Column("current_streak", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("longest_streak", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_active_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["student_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("student_id", name="uq_streak_student"),
    )

    op.create_table(
        "reward_history",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("student_id", UUID(as_uuid=True), nullable=False),
        sa.Column("reward_type", sa.String(50), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("description", sa.String(500), nullable=True),
        sa.Column("amount", sa.Integer(), nullable=True),
        sa.Column("source_type", sa.String(50), nullable=True),
        sa.Column("source_id", UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["student_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_reward_history_student_id", "reward_history", ["student_id"])

    # ---------- Learning journey activation columns ----------
    op.add_column("learning_profiles", sa.Column("current_difficulty", sa.String(20), nullable=False, server_default="easy"))
    op.add_column("learning_profiles", sa.Column("activated_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("learning_profiles", sa.Column("paused_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("learning_profiles", sa.Column("last_session_date", sa.Date(), nullable=True))

    op.add_column("daily_learning_sessions", sa.Column("mode", sa.String(20), nullable=False, server_default="daily"))
    op.add_column("daily_learning_sessions", sa.Column("difficulty", sa.String(20), nullable=False, server_default="easy"))
    op.add_column("daily_learning_sessions", sa.Column("total_questions", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("daily_learning_sessions", sa.Column("correct_count", sa.Integer(), nullable=False, server_default="0"))
    op.drop_constraint("uq_daily_learning_student_date", "daily_learning_sessions", type_="unique")
    op.create_index(
        "ix_daily_learning_student_mode",
        "daily_learning_sessions",
        ["student_id", "mode"],
    )

    # ---------- Competition tables ----------
    op.create_table(
        "competitions",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("description", sa.String(1000), nullable=True),
        sa.Column("kind", sa.String(40), nullable=False),
        sa.Column("scope", sa.String(20), nullable=False, server_default="global"),
        sa.Column("institution_id", UUID(as_uuid=True), nullable=True),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
        sa.Column("difficulty", sa.String(20), nullable=True),
        sa.Column("question_ids", sa.JSON(), nullable=False),
        sa.Column("question_count", sa.Integer(), nullable=False, server_default="5"),
        sa.Column("xp_reward", sa.Integer(), nullable=False, server_default="20"),
        sa.Column("bonus_xp", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["institution_id"], ["institutions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "competition_participants",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("competition_id", UUID(as_uuid=True), nullable=False),
        sa.Column("student_id", UUID(as_uuid=True), nullable=False),
        sa.Column("score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("correct_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("answered_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(20), nullable=False, server_default="joined"),
        sa.Column("joined_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["competition_id"], ["competitions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["student_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("competition_id", "student_id", name="uq_competition_participant"),
    )
    op.create_table(
        "competition_answers",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("participant_id", UUID(as_uuid=True), nullable=False),
        sa.Column("question_id", UUID(as_uuid=True), nullable=False),
        sa.Column("selected_option_ids", sa.JSON(), nullable=False),
        sa.Column("is_correct", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("points_earned", sa.Float(), nullable=False, server_default="0"),
        sa.Column("answered_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["participant_id"], ["competition_participants.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["question_id"], ["questions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("participant_id", "question_id", name="uq_competition_answer"),
    )
    op.create_table(
        "ranking_history",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("student_id", UUID(as_uuid=True), nullable=False),
        sa.Column("competition_id", UUID(as_uuid=True), nullable=True),
        sa.Column("scope", sa.String(20), nullable=False, server_default="global"),
        sa.Column("period_type", sa.String(20), nullable=False),
        sa.Column("period_key", sa.String(60), nullable=False),
        sa.Column("rank", sa.Integer(), nullable=False),
        sa.Column("score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("xp_awarded", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["student_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["competition_id"], ["competitions.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )

    # ---------- Seed data ----------
    xp_table = sa.table(
        "xp_levels",
        sa.column("id", UUID(as_uuid=True)),
        sa.column("level", sa.Integer()),
        sa.column("xp_required", sa.Integer()),
    )
    op.bulk_insert(
        xp_table,
        [{"id": _id(f"xp-level-{lvl}"), "level": lvl, "xp_required": lvl * 100} for lvl in range(1, 51)],
    )

    badge_table = sa.table(
        "badges",
        sa.column("id", UUID(as_uuid=True)),
        sa.column("slug", sa.String()),
        sa.column("title", sa.String()),
        sa.column("description", sa.String()),
        sa.column("icon", sa.String()),
        sa.column("is_system", sa.Boolean()),
    )
    badge_rows = [
        ("first-steps", "First Steps", "Complete your first graded activity.", "\U0001F331"),
        ("diagnostic", "Self Explorer", "Finish your diagnostic assessment.", "\U0001F9ED"),
        ("streak-7", "Week Warrior", "Keep a 7-day learning streak.", "\U0001F525"),
        ("streak-30", "Month Master", "Keep a 30-day learning streak.", "\U0001F3C6"),
        ("xp-100", "Rising Star", "Earn 100 XP.", "\u2B50"),
        ("xp-500", "XP Champion", "Earn 500 XP.", "\U0001F48E"),
        ("daily-learner", "Daily Learner", "Finish your first daily learning session.", "\U0001F4D8"),
        ("daily-5", "Five Day Focus", "Finish five daily learning sessions.", "\U0001F4DA"),
        ("challenge-winner", "Challenge Winner", "Score 100% in a timed challenge.", "\U0001F3AF"),
        ("competition-podium", "Podium Finisher", "Reach the top three in a competition.", "\U0001F947"),
    ]
    op.bulk_insert(
        badge_table,
        [
            {
                "id": _id(f"badge-{slug}"),
                "slug": slug,
                "title": title,
                "description": description,
                "icon": icon,
                "is_system": True,
            }
            for slug, title, description, icon in badge_rows
        ],
    )

    achievement_table = sa.table(
        "achievements",
        sa.column("id", UUID(as_uuid=True)),
        sa.column("code", sa.String()),
        sa.column("title", sa.String()),
        sa.column("description", sa.String()),
        sa.column("badge_id", UUID(as_uuid=True)),
        sa.column("category", sa.String()),
        sa.column("is_system", sa.Boolean()),
    )
    achievement_rows = [
        ("first_steps", "First Steps", "Complete your first graded activity.", "first-steps", "activity"),
        ("diagnostic_done", "Self Explorer", "Finish your diagnostic assessment.", "diagnostic", "assessment"),
        ("streak_7", "Week Warrior", "Keep a 7-day learning streak.", "streak-7", "streak"),
        ("streak_30", "Month Master", "Keep a 30-day learning streak.", "streak-30", "streak"),
        ("xp_100", "Rising Star", "Earn 100 XP.", "xp-100", "xp"),
        ("xp_500", "XP Champion", "Earn 500 XP.", "xp-500", "xp"),
        ("daily_learner", "Daily Learner", "Finish your first daily learning session.", "daily-learner", "practice"),
        ("daily_5", "Five Day Focus", "Finish five daily learning sessions.", "daily-5", "practice"),
        ("challenge_winner", "Challenge Winner", "Score 100% in a timed challenge.", "challenge-winner", "practice"),
        ("competition_podium", "Podium Finisher", "Reach the top three in a competition.", "competition-podium", "competition"),
    ]
    op.bulk_insert(
        achievement_table,
        [
            {
                "id": _id(f"achievement-{code}"),
                "code": code,
                "title": title,
                "description": description,
                "badge_id": _id(f"badge-{badge_slug}"),
                "category": category,
                "is_system": True,
            }
            for code, title, description, badge_slug, category in achievement_rows
        ],
    )


def downgrade() -> None:
    op.drop_column("daily_learning_sessions", "correct_count")
    op.drop_column("daily_learning_sessions", "total_questions")
    op.drop_column("daily_learning_sessions", "difficulty")
    op.drop_column("daily_learning_sessions", "mode")
    op.drop_index("ix_daily_learning_student_mode", table_name="daily_learning_sessions")
    op.create_unique_constraint(
        "uq_daily_learning_student_date",
        "daily_learning_sessions",
        ["student_id", "session_date"],
    )
    op.drop_column("learning_profiles", "last_session_date")
    op.drop_column("learning_profiles", "paused_at")
    op.drop_column("learning_profiles", "activated_at")
    op.drop_column("learning_profiles", "current_difficulty")

    op.drop_table("ranking_history")
    op.drop_table("competition_answers")
    op.drop_table("competition_participants")
    op.drop_table("competitions")
    op.drop_table("reward_history")
    op.drop_table("streaks")
    op.drop_table("student_xp_levels")
    op.drop_table("xp_awards")
    op.drop_table("student_achievements")
    op.drop_table("achievement_badges")
    op.drop_table("achievements")
    op.drop_table("badges")
    op.drop_index("ix_xp_levels_level", table_name="xp_levels")
    op.drop_table("xp_levels")
