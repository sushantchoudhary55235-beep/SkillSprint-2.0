"""
Question Bank Schemas

Pydantic models for question bank request/response validation and serialization.
"""
from datetime import datetime
from typing import Optional, List
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.models.question import (
    QuestionType,
    QuestionStatus,
    QuestionVisibility,
    TestCaseType,
)


# ==================== Category Schemas ====================

class QuestionCategoryBase(BaseModel):
    """Base category fields."""
    name: str = Field(..., min_length=1, max_length=100, description="Category name")
    description: Optional[str] = Field(None, description="Category description")
    parent_id: Optional[UUID] = Field(None, description="Parent category ID")
    sort_order: int = Field(0, description="Display order within parent")
    is_active: bool = Field(True, description="Whether category is active")


class QuestionCategoryCreate(QuestionCategoryBase):
    """Category creation request."""
    pass


class QuestionCategoryUpdate(BaseModel):
    """Category update request."""
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = None
    parent_id: Optional[UUID] = None
    sort_order: Optional[int] = None
    is_active: Optional[bool] = None


class QuestionCategoryResponse(QuestionCategoryBase):
    """Category response."""
    id: UUID
    slug: str
    path: str
    level: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class QuestionCategoryTree(QuestionCategoryResponse):
    """Category with nested children for tree display."""
    children: List["QuestionCategoryTree"] = []


QuestionCategoryTree.model_rebuild()


# ==================== Tag Schemas ====================

class QuestionTagBase(BaseModel):
    """Base tag fields."""
    name: str = Field(..., min_length=1, max_length=50, description="Tag name")
    tag_type: str = Field(..., pattern="^(difficulty|bloom|source|topic|skill)$", description="Tag type")
    description: Optional[str] = Field(None, description="Tag description")


class QuestionTagCreate(QuestionTagBase):
    """Tag creation request."""
    pass


class QuestionTagResponse(QuestionTagBase):
    """Tag response."""
    id: UUID
    tag_type: str
    is_system: bool
    created_at: datetime

    class Config:
        from_attributes = True


# ==================== Question Option Schemas ====================

class QuestionOptionBase(BaseModel):
    """Base option fields."""
    text: str = Field(..., min_length=1, description="Option text (markdown supported)")
    is_correct: bool = Field(False, description="Whether this option is correct")
    sort_order: int = Field(0, description="Display order")
    explanation: Optional[str] = Field(None, description="Option explanation")


class QuestionOptionCreate(QuestionOptionBase):
    """Option creation request."""
    pass


class QuestionOptionUpdate(BaseModel):
    """Option update request."""
    text: Optional[str] = Field(None, min_length=1)
    is_correct: Optional[bool] = None
    sort_order: Optional[int] = None
    explanation: Optional[str] = None


class QuestionOptionResponse(QuestionOptionBase):
    """Option response (includes correct answer - teacher/admin only)."""
    id: UUID
    question_id: UUID
    created_at: datetime

    class Config:
        from_attributes = True


class QuestionOptionStudentResponse(BaseModel):
    """Option response for students (excludes correctness)."""
    id: UUID
    text: str
    sort_order: int

    class Config:
        from_attributes = True


# ==================== Coding Test Case Schemas ====================

class CodingTestCaseBase(BaseModel):
    """Base test case fields."""
    input_data: str = Field(..., description="Input data as JSON string")
    expected_output: str = Field(..., description="Expected output as JSON string")
    test_case_type: TestCaseType = Field(TestCaseType.HIDDEN, description="Test case type")
    sort_order: int = Field(0, description="Display order")
    weight: int = Field(1, ge=1, le=10, description="Points weight")
    time_limit_ms: int = Field(2000, ge=100, le=30000, description="Time limit in ms")
    memory_limit_mb: int = Field(256, ge=64, le=1024, description="Memory limit in MB")
    description: Optional[str] = Field(None, description="Description for sample cases")


class CodingTestCaseCreate(CodingTestCaseBase):
    """Test case creation request."""
    pass


class CodingTestCaseUpdate(BaseModel):
    """Test case update request."""
    input_data: Optional[str] = None
    expected_output: Optional[str] = None
    test_case_type: Optional[TestCaseType] = None
    sort_order: Optional[int] = None
    weight: Optional[int] = Field(None, ge=1, le=10)
    time_limit_ms: Optional[int] = Field(None, ge=100, le=30000)
    memory_limit_mb: Optional[int] = Field(None, ge=64, le=1024)
    description: Optional[str] = None


class CodingTestCaseResponse(CodingTestCaseBase):
    """Test case response (includes expected output - teacher/admin only)."""
    id: UUID
    question_id: UUID
    created_at: datetime

    class Config:
        from_attributes = True


class CodingTestCaseStudentResponse(BaseModel):
    """Test case response for students (only sample cases, no expected output)."""
    id: UUID
    input_data: str
    test_case_type: TestCaseType
    description: Optional[str] = None

    class Config:
        from_attributes = True


# ==================== Question Schemas ====================

class QuestionBase(BaseModel):
    """Base question fields."""
    title: str = Field(..., min_length=1, max_length=300, description="Question title")
    stem: str = Field(..., min_length=1, description="Question body (markdown supported)")
    explanation: Optional[str] = Field(None, description="Answer explanation (markdown supported)")
    question_type: QuestionType = Field(..., description="Question type")
    difficulty: str = Field("medium", pattern="^(easy|medium|hard)$", description="Difficulty level")
    category_id: Optional[UUID] = Field(None, description="Category ID")
    estimated_time_seconds: int = Field(60, ge=10, le=3600, description="Estimated time in seconds")
    points: int = Field(1, ge=1, le=100, description="Points for this question")
    is_important: bool = Field(False, description="Important placement question flag")


class QuestionCreate(QuestionBase):
    """Question creation request."""
    visibility: QuestionVisibility = Field(QuestionVisibility.TEACHER_PRIVATE, description="Visibility")
    options: List[QuestionOptionCreate] = Field(default_factory=list, description="MCQ options")
    test_cases: List[CodingTestCaseCreate] = Field(default_factory=list, description="Coding test cases")
    tag_ids: List[UUID] = Field(default_factory=list, description="Tag IDs")

    # Note: MCQ and coding validation is done in the service layer to return 400 errors
    # instead of 422 from Pydantic validation


class QuestionUpdate(BaseModel):
    """Question update request."""
    title: Optional[str] = Field(None, min_length=1, max_length=300)
    stem: Optional[str] = None
    explanation: Optional[str] = None
    difficulty: Optional[str] = Field(None, pattern="^(easy|medium|hard)$")
    category_id: Optional[UUID] = None
    estimated_time_seconds: Optional[int] = Field(None, ge=10, le=3600)
    points: Optional[int] = Field(None, ge=1, le=100)
    is_important: Optional[bool] = None
    visibility: Optional[QuestionVisibility] = None
    # Options, test_cases, tags updated via dedicated endpoints


class QuestionStatusChange(BaseModel):
    """Status change request."""
    action: str = Field(..., pattern="^(submit|approve|reject|archive)$", description="Action to perform")
    reason: Optional[str] = Field(None, max_length=500, description="Reason (required for reject)")


class QuestionResponse(QuestionBase):
    """Question response (full details with correct answers - teacher/admin only)."""
    id: UUID
    visibility: QuestionVisibility
    owner_type: str
    owner_id: Optional[UUID]
    status: QuestionStatus
    version: int
    is_current_version: bool
    usage_count: int
    attempt_count: int
    correct_rate: float
    submitted_by: Optional[UUID]
    submitted_at: Optional[datetime]
    reviewed_by: Optional[UUID]
    reviewed_at: Optional[datetime]
    rejection_reason: Optional[str]
    created_at: datetime
    updated_at: datetime

    # Nested (loaded on detail)
    options: List[QuestionOptionResponse] = []
    test_cases: List[CodingTestCaseResponse] = []
    tags: List[QuestionTagResponse] = []
    category: Optional[QuestionCategoryResponse] = None

    class Config:
        from_attributes = True


class QuestionStudentResponse(QuestionBase):
    """Question response for students (no correct answers, no hidden test cases)."""
    id: UUID
    question_type: QuestionType
    difficulty: str
    category: Optional[QuestionCategoryResponse] = None
    options: List[QuestionOptionStudentResponse] = []
    test_cases: List[CodingTestCaseStudentResponse] = []
    estimated_time_seconds: int
    points: int

    class Config:
        from_attributes = True


class QuestionListResponse(BaseModel):
    """Lightweight question response for lists."""
    id: UUID
    title: str
    question_type: QuestionType
    difficulty: str
    category_id: Optional[UUID]
    category_name: Optional[str] = None
    visibility: QuestionVisibility
    status: QuestionStatus
    is_important: bool
    owner_type: str
    owner_id: Optional[UUID]
    attempt_count: int
    correct_rate: float
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class QuestionListParams(BaseModel):
    """Query parameters for listing questions."""
    page: int = Field(1, ge=1)
    page_size: int = Field(20, ge=1, le=100)
    q: Optional[str] = Field(None, description="Search query (title, stem)")
    question_type: Optional[List[QuestionType]] = Field(None)
    difficulty: Optional[List[str]] = Field(None)
    category_id: Optional[UUID] = None
    category_path: Optional[str] = Field(None, description="Match category.path prefix")
    status: Optional[List[QuestionStatus]] = Field(None)
    visibility: Optional[List[QuestionVisibility]] = Field(None)
    owner_type: Optional[str] = None
    owner_id: Optional[UUID] = None
    tag_ids: Optional[List[UUID]] = None
    is_important: Optional[bool] = None
    has_test_cases: Optional[bool] = None
    sort_by: str = Field("created_at", pattern="^(created_at|updated_at|title|difficulty|attempt_count|correct_rate)$")
    sort_order: str = Field("desc", pattern="^(asc|desc)$")


# ==================== Bulk Operations Schemas ====================

class BulkStatusRequest(BaseModel):
    """Bulk status change request."""
    question_ids: List[UUID] = Field(..., min_length=1, max_length=100)
    action: str = Field(..., pattern="^(submit|approve|reject|archive)$")
    reason: Optional[str] = Field(None, max_length=500)


class BulkStatusResult(BaseModel):
    """Bulk status change result."""
    successful: List[UUID]
    failed: List[dict]


# ==================== Import/Export Schemas (Placeholder) ====================

class QuestionImportTemplate(BaseModel):
    """Template for CSV/Excel import."""
    columns: List[str]
    example_row: dict