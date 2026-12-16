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

    def __repr__(self) -> str:
        return f"<Question(id={self.id}, title={self.title}, type={self.question_type}, status={self.status})>"