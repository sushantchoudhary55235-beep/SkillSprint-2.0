"""
Question Bank Models

Models for question bank including categories, tags, questions, options,
test cases, and ownership/visibility management.
"""
import enum
import uuid
from datetime import datetime
from typing import Optional, List

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class QuestionType(str, enum.Enum):
    """Enumeration of question types."""
    MCQ_SINGLE = "mcq_single"      # Single correct answer
    MCQ_MULTI = "mcq_multi"        # Multiple correct answers
    CODING = "coding"              # Code execution required
    SUBJECTIVE = "subjective"      # Text answer, manual grading


class QuestionStatus(str, enum.Enum):
    """Enumeration of question status."""
    DRAFT = "draft"                  # Teacher working on it
    PENDING_APPROVAL = "pending_approval"  # Submitted for review
    APPROVED = "approved"            # Live in bank
    REJECTED = "rejected"            # Failed review
    ARCHIVED = "archived"            # Soft delete


class QuestionVisibility(str, enum.Enum):
    """Enumeration of question visibility."""
    PLATFORM = "platform"            # Visible to all (platform-curated)
    INSTITUTION = "institution"      # Visible to institution members
    TEACHER_PRIVATE = "teacher_private"  # Visible only to owner teacher


class QuestionCategory(Base):
    """
    Hierarchical category model for organizing questions.

    Uses materialized path for efficient subtree queries.
    """
    __tablename__ = "question_categories"
    __table_args__ = (
        UniqueConstraint("slug", name="uq_question_categories_slug"),
        Index("ix_question_categories_parent_id", "parent_id"),
        Index("ix_question_categories_path", "path"),
        Index("ix_question_categories_is_active", "is_active"),
    )

    # Primary Key
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        comment="Unique identifier for the category"
    )

    # Category Fields
    name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        comment="Category name (e.g., 'Number Systems')"
    )
    slug: Mapped[str] = mapped_column(
        String(120),
        nullable=False,
        unique=True,
        comment="URL-friendly identifier"
    )
    description: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Category description"
    )

    # Hierarchy (Materialized Path)
    parent_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("question_categories.id", ondelete="SET NULL"),
        nullable=True,
        comment="Parent category ID"
    )
    path: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
        comment="Materialized path from root (e.g., '/aptitude/quant/number-systems/')"
    )
    level: Mapped[int] = mapped_column(
        default=0,
        comment="Depth level: 0=root, 1=sub, 2=leaf"
    )
    sort_order: Mapped[int] = mapped_column(
        default=0,
        comment="Display order within parent"
    )
    is_active: Mapped[bool] = mapped_column(
        default=True,
        comment="Whether category is active"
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
    parent: Mapped[Optional["QuestionCategory"]] = relationship(
        "QuestionCategory",
        remote_side=[id],
        back_populates="children"
    )
    children: Mapped[List["QuestionCategory"]] = relationship(
        "QuestionCategory",
        back_populates="parent"
    )
    questions: Mapped[List["Question"]] = relationship(
        "Question",
        back_populates="category"
    )

    def __repr__(self) -> str:
        return f"<QuestionCategory(id={self.id}, name={self.name}, path={self.path})>"


class QuestionTag(Base):
    """
    Flexible tagging system for questions.

    Supports system tags (difficulty, bloom, source, skill) and custom tags.
    Custom tags have an owner (teacher) for access control.
    """
    __tablename__ = "question_tags"
    __table_args__ = (
        UniqueConstraint("name", name="uq_question_tags_name"),
        Index("ix_question_tags_tag_type", "tag_type"),
        Index("ix_question_tags_is_system", "is_system"),
        Index("ix_question_tags_created_by", "created_by"),
    )

    # Primary Key
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        comment="Unique identifier for the tag"
    )

    # Tag Fields
    name: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        unique=True,
        comment="Tag name"
    )
    tag_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        comment="Tag type: difficulty, bloom, source, topic, skill"
    )
    description: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Tag description"
    )
    is_system: Mapped[bool] = mapped_column(
        default=False,
        comment="System tag (built-in) vs user-created"
    )
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("teacher_profiles.id", ondelete="SET NULL"),
        nullable=True,
        comment="Teacher who created this custom tag (NULL for system tags)"
    )

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
        comment="Creation timestamp"
    )

    # Relationships
    question_tags: Mapped[List["QuestionTagLink"]] = relationship(
        "QuestionTagLink",
        back_populates="tag"
    )
    creator: Mapped[Optional["TeacherProfile"]] = relationship(
        "TeacherProfile",
        foreign_keys=[created_by]
    )

    def __repr__(self) -> str:
        return f"<QuestionTag(id={self.id}, name={self.name}, type={self.tag_type}, system={self.is_system})>"


class QuestionTagLink(Base):
    """Many-to-many link between questions and tags."""
    __tablename__ = "question_tag_links"

    question_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("questions.id", ondelete="CASCADE"),
        primary_key=True
    )
    tag_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("question_tags.id", ondelete="CASCADE"),
        primary_key=True
    )

    # Relationships
    question: Mapped["Question"] = relationship(
        "Question",
        back_populates="tags"
    )
    tag: Mapped["QuestionTag"] = relationship(
        "QuestionTag",
        back_populates="question_tags"
    )


class QuestionOption(Base):
    """Options for MCQ questions."""
    __tablename__ = "question_options"
    __table_args__ = (
        Index("ix_question_options_question_id", "question_id"),
    )

    # Primary Key
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        comment="Unique identifier for the option"
    )

    # Foreign Key
    question_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("questions.id", ondelete="CASCADE"),
        nullable=False,
        comment="Reference to the question"
    )

    # Option Fields
    text: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Option text (markdown supported)"
    )
    is_correct: Mapped[bool] = mapped_column(
        default=False,
        nullable=False,
        comment="Whether this option is correct"
    )
    sort_order: Mapped[int] = mapped_column(
        default=0,
        comment="Display order"
    )
    explanation: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Explanation for this option"
    )

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
        comment="Creation timestamp"
    )

    # Relationship
    question: Mapped["Question"] = relationship(
        "Question",
        back_populates="options"
    )

    def __repr__(self) -> str:
        return f"<QuestionOption(id={self.id}, question_id={self.question_id}, is_correct={self.is_correct})>"


class TestCaseType(str, enum.Enum):
    """Enumeration of test case types for coding questions."""
    SAMPLE = "sample"      # Visible to student (example)
    HIDDEN = "hidden"      # Graded, not visible
    EDGE = "edge"          # Edge case, hidden


class CodingTestCase(Base):
    """Test cases for coding questions."""
    __tablename__ = "coding_test_cases"
    __table_args__ = (
        Index("ix_coding_test_cases_question_id", "question_id"),
    )

    # Primary Key
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        comment="Unique identifier for the test case"
    )

    # Foreign Key
    question_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("questions.id", ondelete="CASCADE"),
        nullable=False,
        comment="Reference to the question"
    )

    # Test Case Fields
    input_data: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Input data (stdin or function args as JSON)"
    )
    expected_output: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Expected output (stdout or return value as JSON)"
    )
    test_case_type: Mapped[TestCaseType] = mapped_column(
        Enum(TestCaseType, native_enum=False),
        nullable=False,
        default=TestCaseType.HIDDEN,
        comment="Test case type: sample, hidden, edge"
    )
    sort_order: Mapped[int] = mapped_column(
        default=0,
        comment="Display order"
    )
    weight: Mapped[int] = mapped_column(
        default=1,
        comment="Points weight for partial scoring"
    )
    time_limit_ms: Mapped[int] = mapped_column(
        default=2000,
        comment="Per-test-case time limit in milliseconds"
    )
    memory_limit_mb: Mapped[int] = mapped_column(
        default=256,
        comment="Per-test-case memory limit in MB"
    )
    description: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Description for sample cases"
    )

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
        comment="Creation timestamp"
    )

    # Relationship
    question: Mapped["Question"] = relationship(
        "Question",
        back_populates="test_cases"
    )

    def __repr__(self) -> str:
        return f"<CodingTestCase(id={self.id}, question_id={self.question_id}, type={self.test_case_type})>"


class Question(Base):
    """
    Core question model supporting multiple types.

    Ownership and visibility control:
    - Platform: owner_type="platform", owner_id=NULL, visibility=PLATFORM
    - Institution: owner_type="institution", owner_id=Institution.id, visibility=INSTITUTION/PLATFORM
    - Teacher: owner_type="teacher", owner_id=TeacherProfile.id, visibility=TEACHER_PRIVATE/INSTITUTION
    """
    __tablename__ = "questions"
    __table_args__ = (
        Index("ix_questions_owner_visibility", "owner_type", "owner_id", "visibility"),
        Index("ix_questions_status_visibility", "status", "visibility"),
        Index("ix_questions_category_status", "category_id", "status"),
        Index("ix_questions_question_type", "question_type"),
        Index("ix_questions_difficulty", "difficulty"),
        Index("ix_questions_is_important", "is_important"),
        Index("ix_questions_created_at", "created_at"),
        Index("ix_questions_is_current_version", "is_current_version"),
        Index("ix_questions_parent_question_id", "parent_question_id"),
    )

    # Primary Key
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        comment="Unique identifier for the question"
    )

    # Content
    title: Mapped[str] = mapped_column(
        String(300),
        nullable=False,
        comment="Short question identifier"
    )
    stem: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Question body (markdown supported)"
    )
    explanation: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Answer explanation (markdown supported)"
    )

    # Type & Difficulty
    question_type: Mapped[QuestionType] = mapped_column(
        Enum(QuestionType, native_enum=False),
        nullable=False,
        comment="Question type: mcq_single, mcq_multi, coding, subjective"
    )
    difficulty: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="medium",
        comment="Difficulty: easy, medium, hard"
    )

    # Category & Tags
    category_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("question_categories.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="Reference to category"
    )

    # Ownership & Visibility
    visibility: Mapped[QuestionVisibility] = mapped_column(
        Enum(QuestionVisibility, native_enum=False),
        nullable=False,
        default=QuestionVisibility.TEACHER_PRIVATE,
        index=True,
        comment="Visibility: platform, institution, teacher_private"
    )
    owner_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        comment="Owner type: platform, institution, teacher"
    )
    owner_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        index=True,
        comment="Institution ID or TeacherProfile ID (NULL for platform)"
    )

    # Status & Workflow
    status: Mapped[QuestionStatus] = mapped_column(
        Enum(QuestionStatus, native_enum=False),
        nullable=False,
        default=QuestionStatus.DRAFT,
        index=True,
        comment="Status: draft, pending_approval, approved, rejected, archived"
    )
    submitted_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        comment="User who submitted for approval"
    )
    submitted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Submission timestamp"
    )
    reviewed_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        comment="User who reviewed (approved/rejected)"
    )
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Review timestamp"
    )
    rejection_reason: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Reason for rejection"
    )

    # Metadata
    is_important: Mapped[bool] = mapped_column(
        default=False,
        comment="Important placement question flag"
    )
    estimated_time_seconds: Mapped[int] = mapped_column(
        default=60,
        comment="Estimated time to solve in seconds"
    )
    points: Mapped[int] = mapped_column(
        default=1,
        comment="Points for this question"
    )

    # Versioning (for audit trail & attempt integrity)
    version: Mapped[int] = mapped_column(
        default=1,
        comment="Question version number"
    )
    parent_question_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("questions.id", ondelete="SET NULL"),
        nullable=True,
        comment="Original question if this is a new version"
    )
    is_current_version: Mapped[bool] = mapped_column(
        default=True,
        comment="Whether this is the latest version"
    )

    # Stats (denormalized for list performance)
    usage_count: Mapped[int] = mapped_column(
        default=0,
        comment="How many assessments use this"
    )
    attempt_count: Mapped[int] = mapped_column(
        default=0,
        comment="Total student attempts"
    )
    correct_rate: Mapped[float] = mapped_column(
        default=0.0,
        comment="Correct attempts / total attempts"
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
    category: Mapped[Optional["QuestionCategory"]] = relationship(
        "QuestionCategory",
        back_populates="questions"
    )
    options: Mapped[List["QuestionOption"]] = relationship(
        "QuestionOption",
        back_populates="question",
        cascade="all, delete-orphan",
        order_by="QuestionOption.sort_order"
    )
    tags: Mapped[List["QuestionTagLink"]] = relationship(
        "QuestionTagLink",
        back_populates="question",
        cascade="all, delete-orphan"
    )
    test_cases: Mapped[List["CodingTestCase"]] = relationship(
        "CodingTestCase",
        back_populates="question",
        cascade="all, delete-orphan",
        order_by="CodingTestCase.sort_order"
    )
    submitter: Mapped[Optional["User"]] = relationship(
        "User",
        foreign_keys=[submitted_by]
    )
    reviewer: Mapped[Optional["User"]] = relationship(
        "User",
        foreign_keys=[reviewed_by]
    )
    parent_question: Mapped[Optional["Question"]] = relationship(
        "Question",
        remote_side=[id],
        back_populates="versions"
    )
    versions: Mapped[List["Question"]] = relationship(
        "Question",
        back_populates="parent_question"
    )
    approval_history: Mapped[List["QuestionApprovalHistory"]] = relationship(
        "QuestionApprovalHistory",
        back_populates="question",
        cascade="all, delete-orphan",
        order_by="QuestionApprovalHistory.created_at.desc()"
    )

    def __repr__(self) -> str:
        return f"<Question(id={self.id}, title={self.title}, type={self.question_type}, status={self.status})>"


class PracticeSessionStatus(str, enum.Enum):
    """Enumeration of practice session status."""
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    ABANDONED = "abandoned"


class PracticeAttemptStatus(str, enum.Enum):
    """Enumeration of practice attempt status."""
    CORRECT = "correct"
    INCORRECT = "incorrect"
    PARTIAL = "partial"
    SKIPPED = "skipped"


class QuestionApprovalHistory(Base):
    """
    Audit trail for question approval status changes.

    Records each status transition with actor, timestamp, and context.
    """
    __tablename__ = "question_approval_history"
    __table_args__ = (
        Index("ix_question_approval_history_question_id", "question_id"),
        Index("ix_question_approval_history_actor_id", "actor_id"),
        Index("ix_question_approval_history_created_at", "created_at"),
    )

    # Primary Key
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        comment="Unique identifier for the approval history record"
    )

    # Question Reference
    question_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("questions.id", ondelete="CASCADE"),
        nullable=False,
        comment="Reference to the question"
    )

    # Status Transition
    previous_status: Mapped[Optional[QuestionStatus]] = mapped_column(
        Enum(QuestionStatus, native_enum=False),
        nullable=True,
        comment="Status before the change"
    )
    new_status: Mapped[QuestionStatus] = mapped_column(
        Enum(QuestionStatus, native_enum=False),
        nullable=False,
        comment="Status after the change"
    )

    # Actor
    actor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=False,
        comment="User who performed the action"
    )

    # Rejection Feedback (structured)
    rejection_category: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
        comment="Structured rejection category (e.g., content_quality, formatting, plagiarism, off_topic, other)"
    )
    rejection_message: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Detailed explanatory message for rejection"
    )

    # Timestamp
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
        comment="Timestamp of the status change"
    )

    # Relationships
    question: Mapped["Question"] = relationship(
        "Question",
        back_populates="approval_history"
    )
    actor: Mapped["User"] = relationship(
        "User",
        foreign_keys=[actor_id]
    )

    def __repr__(self) -> str:
        return f"<QuestionApprovalHistory(question_id={self.question_id}, {self.previous_status}->{self.new_status}, actor={self.actor_id})>"


class PracticeSession(Base):
    """
    Student practice session tracking.

    A session represents a single practice attempt by a student,
    containing a sequence of questions with configurable filters.
    """
    __tablename__ = "practice_sessions"
    __table_args__ = (
        Index("ix_practice_sessions_student_id", "student_id"),
        Index("ix_practice_sessions_status", "status"),
        Index("ix_practice_sessions_started_at", "started_at"),
        Index("ix_practice_sessions_student_status", "student_id", "status"),
    )

    # Primary Key
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        comment="Unique identifier for the practice session"
    )

    # Student Reference
    student_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        comment="Student who owns this session"
    )

    # Session Configuration
    mode: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="random",
        comment="Session mode: random, adaptive, topic_focused, timed"
    )
    filters: Mapped[Optional[dict]] = mapped_column(
        JSON,
        nullable=True,
        comment="JSON filters: category_id, difficulty, question_type, tag_ids, max_questions, time_limit_seconds"
    )

    # Session Progress
    status: Mapped[PracticeSessionStatus] = mapped_column(
        Enum(PracticeSessionStatus, native_enum=False),
        nullable=False,
        default=PracticeSessionStatus.IN_PROGRESS,
        comment="Session status: in_progress, completed, abandoned"
    )
    total_questions: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        comment="Total questions in this session"
    )
    questions_answered: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        comment="Number of questions answered"
    )
    correct_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        comment="Number of correct answers"
    )
    score: Mapped[Optional[float]] = mapped_column(
        nullable=True,
        comment="Final score percentage (0-100)"
    )
    time_spent_seconds: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        comment="Total time spent in seconds"
    )

    # Timestamps
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
        comment="Session start timestamp"
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Session completion timestamp"
    )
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
    student: Mapped["User"] = relationship(
        "User",
        foreign_keys=[student_id]
    )
    attempts: Mapped[List["PracticeAttempt"]] = relationship(
        "PracticeAttempt",
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="PracticeAttempt.attempt_number"
    )

    def __repr__(self) -> str:
        return f"<PracticeSession(id={self.id}, student_id={self.student_id}, status={self.status}, score={self.score})>"


class PracticeAttempt(Base):
    """
    Individual question attempt within a practice session.

    Each attempt records the student's interaction with a specific question,
    including the answer given, scoring result, and timing.
    """
    __tablename__ = "practice_attempts"
    __table_args__ = (
        Index("ix_practice_attempts_session_id", "session_id"),
        Index("ix_practice_attempts_question_id", "question_id"),
        Index("ix_practice_attempts_session_question", "session_id", "question_id", unique=True),
        Index("ix_practice_attempts_status", "status"),
    )

    # Primary Key
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        comment="Unique identifier for the attempt"
    )

    # Session & Question References
    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("practice_sessions.id", ondelete="CASCADE"),
        nullable=False,
        comment="Practice session this attempt belongs to"
    )
    question_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("questions.id", ondelete="CASCADE"),
        nullable=False,
        comment="Question being attempted"
    )
    question_version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        comment="Question version at time of attempt (for integrity)"
    )

    # Attempt Details
    attempt_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        comment="Sequential attempt number within session"
    )
    status: Mapped[PracticeAttemptStatus] = mapped_column(
        Enum(PracticeAttemptStatus, native_enum=False),
        nullable=False,
        default=PracticeAttemptStatus.SKIPPED,
        comment="Attempt result: correct, incorrect, partial, skipped"
    )
    points_earned: Mapped[Optional[float]] = mapped_column(
        nullable=True,
        comment="Points earned for this attempt"
    )
    time_spent_seconds: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        comment="Time spent on this question in seconds"
    )

    # Timestamps
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
        comment="Attempt start timestamp"
    )
    submitted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Attempt submission timestamp"
    )

    # Relationships
    session: Mapped["PracticeSession"] = relationship(
        "PracticeSession",
        back_populates="attempts"
    )
    question: Mapped["Question"] = relationship(
        "Question",
        foreign_keys=[question_id]
    )

    answers: Mapped[List["PracticeAnswer"]] = relationship(
        "PracticeAnswer",
        back_populates="attempt",
        cascade="all, delete-orphan",
        order_by="PracticeAnswer.created_at"
    )

    def __repr__(self) -> str:
        return f"<PracticeAttempt(id={self.id}, session_id={self.session_id}, question_id={self.question_id}, status={self.status})>"


class PracticeAnswer(Base):
    """
    Student's answer submission for a practice attempt.

    Stores the raw answer data (option selections, code, text)
    and the scoring result with detailed breakdown.
    """
    __tablename__ = "practice_answers"
    __table_args__ = (
        Index("ix_practice_answers_attempt_id", "attempt_id"),
        Index("ix_practice_answers_question_id", "question_id"),
    )

    # Primary Key
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        comment="Unique identifier for the answer"
    )

    # References
    attempt_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("practice_attempts.id", ondelete="CASCADE"),
        nullable=False,
        comment="Practice attempt this answer belongs to"
    )
    question_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("questions.id", ondelete="CASCADE"),
        nullable=False,
        comment="Question being answered"
    )

    # Answer Data (flexible JSON)
    answer_data: Mapped[dict] = mapped_column(
        JSON,
        nullable=False,
        default=dict,
        comment="Raw answer: {selected_option_ids: [], code: '...', text: '...', language: 'python'}"
    )

    # Scoring Result
    is_correct: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        comment="Whether the answer is fully correct"
    )
    score: Mapped[Optional[float]] = mapped_column(
        nullable=True,
        comment="Score for this answer (0-100 or points)"
    )
    scoring_details: Mapped[Optional[dict]] = mapped_column(
        JSON,
        nullable=True,
        comment="Detailed scoring breakdown: {option_scores: {...}, test_case_results: [...], manual_feedback: '...'}"
    )

    # Timestamp
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
        comment="Answer submission timestamp"
    )

    # Relationships
    attempt: Mapped["PracticeAttempt"] = relationship(
        "PracticeAttempt",
        back_populates="answers"
    )
    question: Mapped["Question"] = relationship(
        "Question",
        foreign_keys=[question_id]
    )

    def __repr__(self) -> str:
        return f"<PracticeAnswer(id={self.id}, attempt_id={self.attempt_id}, question_id={self.question_id}, is_correct={self.is_correct})>"


# ==================== Assessment Models ====================


class AssessmentType(str, enum.Enum):
    """Enumeration of assessment types."""
    PRACTICE_TEST = "practice_test"   # Low-stakes practice
    MOCK_TEST = "mock_test"           # Full-length mock placement test
    DIAGNOSTIC = "diagnostic"         # Diagnostic to gauge level
    TOPIC_TEST = "topic_test"         # Focused on a topic/category


class AssessmentStatus(str, enum.Enum):
    """Enumeration of assessment status."""
    DRAFT = "draft"                        # Being configured by teacher/admin
    ACTIVE = "active"                      # Available for students to attempt
    SCHEDULED = "scheduled"               # Scheduled to become active at a future time
    CLOSED = "closed"                     # No longer available for new attempts
    ARCHIVED = "archived"                 # Soft-deleted


class AssessmentAttemptStatus(str, enum.Enum):
    """Enumeration of assessment attempt status."""
    NOT_STARTED = "not_started"
    IN_PROGRESS = "in_progress"
    SUBMITTED = "submitted"
    COMPLETED = "completed"
    TIME_EXPIRED = "time_expired"
    ABANDONED = "abandoned"


class AssessmentQuestion(Base):
    """
    Link table between assessments and questions, with order and metadata.
    """
    __tablename__ = "assessment_questions"
    __table_args__ = (
        UniqueConstraint("assessment_id", "question_id", name="uq_assessment_question"),
        Index("ix_assessment_questions_assessment_id", "assessment_id"),
        Index("ix_assessment_questions_order", "assessment_id", "order_index"),
    )

    # Primary Key
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        comment="Unique identifier for the assessment-question link"
    )

    # References
    assessment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("assessments.id", ondelete="CASCADE"),
        nullable=False,
        comment="Reference to the assessment"
    )
    question_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("questions.id", ondelete="CASCADE"),
        nullable=False,
        comment="Reference to the question"
    )

    # Ordering & Metadata
    order_index: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Display order within the assessment"
    )
    points: Mapped[int] = mapped_column(
        default=1,
        comment="Points assigned to this question in this assessment (overrides question default)"
    )
    is_skippable: Mapped[bool] = mapped_column(
        default=False,
        comment="Whether student may skip this question"
    )

    # Timestamp
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
        comment="Creation timestamp"
    )

    # Relationships
    assessment: Mapped["Assessment"] = relationship(
        "Assessment",
        back_populates="questions"
    )
    question: Mapped["Question"] = relationship(
        "Question",
        foreign_keys=[question_id]
    )

    @property
    def question_title(self) -> Optional[str]:
        return self.question.title if self.question is not None else None

    @property
    def question_type(self) -> Optional[QuestionType]:
        return self.question.question_type if self.question is not None else None

    @property
    def difficulty(self) -> Optional[str]:
        return self.question.difficulty if self.question is not None else None

    @property
    def estimated_time_seconds(self) -> Optional[int]:
        return self.question.estimated_time_seconds if self.question is not None else None

    def __repr__(self) -> str:
        return f"<AssessmentQuestion(id={self.id}, assessment_id={self.assessment_id}, question_id={self.question_id}, order={self.order_index})>"


class Assessment(Base):
    """
    Assessment / mock test configuration.

    An assessment groups approved questions into a timed or untimed test
    that students can attempt. Supports multiple assessment types.
    """
    __tablename__ = "assessments"
    __table_args__ = (
        Index("ix_assessments_owner_type_owner_id", "owner_type", "owner_id"),
        Index("ix_assessments_status", "status"),
        Index("ix_assessments_assessment_type", "assessment_type"),
        Index("ix_assessments_created_at", "created_at"),
    )

    # Primary Key
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        comment="Unique identifier for the assessment"
    )

    # Basic Info
    title: Mapped[str] = mapped_column(
        String(300),
        nullable=False,
        comment="Assessment title"
    )
    description: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Assessment description/instructions"
    )

    # Type & Configuration
    assessment_type: Mapped[AssessmentType] = mapped_column(
        Enum(AssessmentType, native_enum=False),
        nullable=False,
        comment="Type of assessment"
    )
    status: Mapped[AssessmentStatus] = mapped_column(
        Enum(AssessmentStatus, native_enum=False),
        nullable=False,
        default=AssessmentStatus.DRAFT,
        comment="Assessment lifecycle status"
    )

    # Timing
    time_limit_seconds: Mapped[Optional[int]] = mapped_column(
        nullable=True,
        comment="Total time limit for the attempt in seconds (None = untimed)"
    )
    shuffle_questions: Mapped[bool] = mapped_column(
        default=True,
        comment="Whether to shuffle question order for each attempt"
    )
    shuffle_options: Mapped[bool] = mapped_column(
        default=False,
        comment="Whether to shuffle MCQ options for each attempt"
    )
    allow_negative_marking: Mapped[bool] = mapped_column(
        default=False,
        comment="Whether to apply negative marking for wrong answers"
    )
    negative_marking_value: Mapped[float] = mapped_column(
        default=0.25,
        comment="Points deducted per wrong answer when negative marking is enabled"
    )

    # Visibility & Ownership (mirrors question ownership model)
    visibility: Mapped[QuestionVisibility] = mapped_column(
        Enum(QuestionVisibility, native_enum=False),
        nullable=False,
        default=QuestionVisibility.TEACHER_PRIVATE,
        comment="Visibility: platform, institution, teacher_private"
    )
    owner_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        comment="Owner type: platform, institution, teacher"
    )
    owner_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        index=True,
        comment="Institution ID or TeacherProfile ID (NULL for platform)"
    )

    # Scoring
    passing_score: Mapped[Optional[float]] = mapped_column(
        nullable=True,
        comment="Passing score percentage (0-100)"
    )
    max_score: Mapped[Optional[int]] = mapped_column(
        nullable=True,
        comment="Maximum possible score (sum of question points)"
    )

    # Stats (denormalized)
    attempt_count: Mapped[int] = mapped_column(
        default=0,
        comment="Total number of attempts"
    )
    average_score: Mapped[float] = mapped_column(
        default=0.0,
        comment="Average score percentage across attempts"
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
    activated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="When assessment became ACTIVE"
    )
    closed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="When assessment was closed"
    )

    # Relationships
    questions: Mapped[List["AssessmentQuestion"]] = relationship(
        "AssessmentQuestion",
        back_populates="assessment",
        cascade="all, delete-orphan",
        order_by="AssessmentQuestion.order_index"
    )
    attempts: Mapped[List["AssessmentAttempt"]] = relationship(
        "AssessmentAttempt",
        back_populates="assessment",
        cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Assessment(id={self.id}, title={self.title}, type={self.assessment_type}, status={self.status})>"


class AssessmentAttempt(Base):
    """
    A student's attempt of an assessment.

    Tracks per-attempt state, timing, per-question responses, and final score.
    """
    __tablename__ = "assessment_attempts"
    __table_args__ = (
        Index("ix_assessment_attempts_assessment_id", "assessment_id"),
        Index("ix_assessment_attempts_student_id", "student_id"),
        Index("ix_assessment_attempts_assessment_student", "assessment_id", "student_id"),
        Index("ix_assessment_attempts_status", "status"),
    )

    # Primary Key
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        comment="Unique identifier for the attempt"
    )

    # References
    assessment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("assessments.id", ondelete="CASCADE"),
        nullable=False,
        comment="Reference to the assessment"
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        comment="Student who made this attempt"
    )

    # Attempt State
    status: Mapped[AssessmentAttemptStatus] = mapped_column(
        Enum(AssessmentAttemptStatus, native_enum=False),
        nullable=False,
        default=AssessmentAttemptStatus.NOT_STARTED,
        comment="Attempt lifecycle status"
    )
    started_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="When the attempt was started"
    )
    submitted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="When the attempt was submitted (or time expired)"
    )
    time_spent_seconds: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        comment="Actual time spent in seconds"
    )

    # Scoring
    score: Mapped[Optional[float]] = mapped_column(
        nullable=True,
        comment="Final score percentage (0-100)"
    )
    points_earned: Mapped[Optional[float]] = mapped_column(
        nullable=True,
        comment="Total points earned"
    )
    max_score: Mapped[Optional[int]] = mapped_column(
        nullable=True,
        comment="Maximum possible points for this attempt"
    )
    passed: Mapped[Optional[bool]] = mapped_column(
        nullable=True,
        comment="Whether the attempt passed the assessment's passing_score threshold"
    )

    # Per-question responses stored as JSON: { question_id: { answer_data, is_correct, points_earned, time_spent_seconds } }
    responses: Mapped[Optional[dict]] = mapped_column(
        JSON,
        nullable=True,
        comment="Per-question responses and scoring"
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
    assessment: Mapped["Assessment"] = relationship(
        "Assessment",
        back_populates="attempts"
    )
    student: Mapped["User"] = relationship(
        "User",
        foreign_keys=[student_id]
    )

    def __repr__(self) -> str:
        return f"<AssessmentAttempt(id={self.id}, assessment_id={self.assessment_id}, student_id={self.student_id}, status={self.status})>"


class CodeSubmissionStatus(str, enum.Enum):
    """Enumeration of code submission status."""
    PENDING = "pending"              # Queued for execution
    RUNNING = "running"              # Currently executing
    COMPLETED = "completed"          # Execution finished (may have passed or failed)
    COMPILATION_ERROR = "compilation_error"  # Code failed to compile
    RUNTIME_ERROR = "runtime_error"  # Code crashed during execution
    TIME_LIMIT_EXCEEDED = "time_limit_exceeded"
    MEMORY_LIMIT_EXCEEDED = "memory_limit_exceeded"
    INTERNAL_ERROR = "internal_error"  # Execution infrastructure error


class CodeSubmission(Base):
    """
    Student code submission for coding questions.

    Stores the submitted code, language, execution results, and scoring.
    Integrates with PracticeSession/PracticeAttempt for practice tracking.
    """
    __tablename__ = "code_submissions"
    __table_args__ = (
        Index("ix_code_submissions_student_id", "student_id"),
        Index("ix_code_submissions_question_id", "question_id"),
        Index("ix_code_submissions_session_id", "session_id"),
        Index("ix_code_submissions_attempt_id", "attempt_id"),
        Index("ix_code_submissions_status", "status"),
        Index("ix_code_submissions_created_at", "created_at"),
    )

    # Primary Key
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        comment="Unique identifier for the submission"
    )

    # References
    student_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        comment="Student who submitted the code"
    )
    question_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("questions.id", ondelete="CASCADE"),
        nullable=False,
        comment="Question being answered"
    )
    question_version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        comment="Question version at time of submission"
    )

    # Optional practice session/attempt linkage
    session_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("practice_sessions.id", ondelete="SET NULL"),
        nullable=True,
        comment="Practice session this submission belongs to"
    )
    attempt_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("practice_attempts.id", ondelete="SET NULL"),
        nullable=True,
        comment="Practice attempt this submission belongs to"
    )

    # Submission Content
    language: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="Programming language (e.g., python, java, cpp, javascript)"
    )
    source_code: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Submitted source code"
    )

    # Execution Results
    status: Mapped[CodeSubmissionStatus] = mapped_column(
        Enum(CodeSubmissionStatus, native_enum=False),
        nullable=False,
        default=CodeSubmissionStatus.PENDING,
        comment="Submission execution status"
    )

    # Test case results (JSON array of {test_case_id, passed, stdout, stderr, time_ms, memory_mb})
    test_results: Mapped[Optional[list]] = mapped_column(
        JSON,
        nullable=True,
        comment="Individual test case results"
    )

    # Aggregated scoring
    passed_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        comment="Number of test cases passed"
    )
    total_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        comment="Total number of test cases executed"
    )
    score: Mapped[Optional[float]] = mapped_column(
        nullable=True,
        comment="Final score percentage (0-100)"
    )
    points_earned: Mapped[Optional[float]] = mapped_column(
        nullable=True,
        comment="Points earned for this submission"
    )

    # Execution statistics
    execution_time_ms: Mapped[Optional[int]] = mapped_column(
        nullable=True,
        comment="Total execution time in milliseconds"
    )
    max_memory_mb: Mapped[Optional[int]] = mapped_column(
        nullable=True,
        comment="Peak memory usage in MB"
    )

    # Error details (for compilation/runtime errors)
    error_message: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Error message if compilation/execution failed"
    )
    error_trace: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Stack trace or detailed error"
    )

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
        comment="Submission timestamp"
    )
    started_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Execution start timestamp"
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Execution completion timestamp"
    )

    # Relationships
    student: Mapped["User"] = relationship(
        "User",
        foreign_keys=[student_id]
    )
    question: Mapped["Question"] = relationship(
        "Question",
        foreign_keys=[question_id]
    )
    session: Mapped[Optional["PracticeSession"]] = relationship(
        "PracticeSession",
        foreign_keys=[session_id]
    )
    attempt: Mapped[Optional["PracticeAttempt"]] = relationship(
        "PracticeAttempt",
        foreign_keys=[attempt_id]
    )

    def __repr__(self) -> str:
        return f"<CodeSubmission(id={self.id}, student_id={self.student_id}, question_id={self.question_id}, status={self.status}, score={self.score})>"
