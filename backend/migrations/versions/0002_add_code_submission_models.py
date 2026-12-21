"""add code submission models

Revision ID: 0002
Revises: 0001
Create Date: 2024-01-15 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID
import sqlalchemy.dialects.postgresql as postgresql

# revision identifiers, used by Alembic.
revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create code_submissions table
    op.create_table(
        'code_submissions',
        sa.Column('id', UUID(as_uuid=True), nullable=False),
        sa.Column('student_id', UUID(as_uuid=True), nullable=False),
        sa.Column('question_id', UUID(as_uuid=True), nullable=False),
        sa.Column('question_version', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('session_id', UUID(as_uuid=True), nullable=True),
        sa.Column('attempt_id', UUID(as_uuid=True), nullable=True),
        sa.Column('language', sa.String(50), nullable=False),
        sa.Column('source_code', sa.Text(), nullable=False),
        sa.Column('status', sa.String(30), nullable=False, server_default='pending'),
        sa.Column('test_results', sa.JSON(), nullable=True),
        sa.Column('passed_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('total_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('score', sa.Float(), nullable=True),
        sa.Column('points_earned', sa.Float(), nullable=True),
        sa.Column('execution_time_ms', sa.Integer(), nullable=True),
        sa.Column('max_memory_mb', sa.Integer(), nullable=True),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('error_trace', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['student_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['question_id'], ['questions.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['session_id'], ['practice_sessions.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['attempt_id'], ['practice_attempts.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_code_submissions_student_id', 'code_submissions', ['student_id'])
    op.create_index('ix_code_submissions_question_id', 'code_submissions', ['question_id'])
    op.create_index('ix_code_submissions_session_id', 'code_submissions', ['session_id'])
    op.create_index('ix_code_submissions_attempt_id', 'code_submissions', ['attempt_id'])
    op.create_index('ix_code_submissions_status', 'code_submissions', ['status'])
    op.create_index('ix_code_submissions_created_at', 'code_submissions', ['created_at'])


def downgrade() -> None:
    op.drop_index('ix_code_submissions_created_at', table_name='code_submissions')
    op.drop_index('ix_code_submissions_status', table_name='code_submissions')
    op.drop_index('ix_code_submissions_attempt_id', table_name='code_submissions')
    op.drop_index('ix_code_submissions_session_id', table_name='code_submissions')
    op.drop_index('ix_code_submissions_question_id', table_name='code_submissions')
    op.drop_index('ix_code_submissions_student_id', table_name='code_submissions')
    op.drop_table('code_submissions')