"""add practice session models

Revision ID: 0001
Revises:
Create Date: 2024-01-15 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID
import sqlalchemy.dialects.postgresql as postgresql

# revision identifiers, used by Alembic.
revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create practice_sessions table
    op.create_table(
        'practice_sessions',
        sa.Column('id', UUID(as_uuid=True), nullable=False),
        sa.Column('student_id', UUID(as_uuid=True), nullable=False),
        sa.Column('mode', sa.String(20), nullable=False, server_default='random'),
        sa.Column('filters', sa.JSON(), nullable=True),
        sa.Column('status', sa.String(20), nullable=False, server_default='in_progress'),
        sa.Column('total_questions', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('questions_answered', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('correct_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('score', sa.Float(), nullable=True),
        sa.Column('time_spent_seconds', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(['student_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_practice_sessions_student_id', 'practice_sessions', ['student_id'])
    op.create_index('ix_practice_sessions_status', 'practice_sessions', ['status'])
    op.create_index('ix_practice_sessions_started_at', 'practice_sessions', ['started_at'])
    op.create_index('ix_practice_sessions_student_status', 'practice_sessions', ['student_id', 'status'])

    # Create practice_attempts table
    op.create_table(
        'practice_attempts',
        sa.Column('id', UUID(as_uuid=True), nullable=False),
        sa.Column('session_id', UUID(as_uuid=True), nullable=False),
        sa.Column('question_id', UUID(as_uuid=True), nullable=False),
        sa.Column('question_version', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('attempt_number', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('status', sa.String(20), nullable=False, server_default='skipped'),
        sa.Column('points_earned', sa.Float(), nullable=True),
        sa.Column('time_spent_seconds', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('submitted_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['session_id'], ['practice_sessions.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['question_id'], ['questions.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('session_id', 'question_id', name='uq_practice_attempts_session_question')
    )
    op.create_index('ix_practice_attempts_session_id', 'practice_attempts', ['session_id'])
    op.create_index('ix_practice_attempts_question_id', 'practice_attempts', ['question_id'])
    op.create_index('ix_practice_attempts_status', 'practice_attempts', ['status'])

    # Create practice_answers table
    op.create_table(
        'practice_answers',
        sa.Column('id', UUID(as_uuid=True), nullable=False),
        sa.Column('attempt_id', UUID(as_uuid=True), nullable=False),
        sa.Column('question_id', UUID(as_uuid=True), nullable=False),
        sa.Column('answer_data', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('is_correct', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('score', sa.Float(), nullable=True),
        sa.Column('scoring_details', sa.JSON(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(['attempt_id'], ['practice_attempts.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['question_id'], ['questions.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_practice_answers_attempt_id', 'practice_answers', ['attempt_id'])
    op.create_index('ix_practice_answers_question_id', 'practice_answers', ['question_id'])


def downgrade() -> None:
    op.drop_index('ix_practice_answers_question_id', table_name='practice_answers')
    op.drop_index('ix_practice_answers_attempt_id', table_name='practice_answers')
    op.drop_table('practice_answers')

    op.drop_index('ix_practice_attempts_status', table_name='practice_attempts')
    op.drop_index('ix_practice_attempts_question_id', table_name='practice_attempts')
    op.drop_index('ix_practice_attempts_session_id', table_name='practice_attempts')
    op.drop_table('practice_attempts')

    op.drop_index('ix_practice_sessions_student_status', table_name='practice_sessions')
    op.drop_index('ix_practice_sessions_started_at', table_name='practice_sessions')
    op.drop_index('ix_practice_sessions_status', table_name='practice_sessions')
    op.drop_index('ix_practice_sessions_student_id', table_name='practice_sessions')
    op.drop_table('practice_sessions')