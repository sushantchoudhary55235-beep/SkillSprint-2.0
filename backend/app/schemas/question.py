"""
Question Bank Schemas

Pydantic models for question bank request/response validation and serialization.
"""
from datetime import datetime
from typing import Optional, List
from uuid import UUID

from pydantic import BaseModel, Field, field_validator
import enum

from app.models.question import (
    QuestionType,
    QuestionStatus,
    QuestionVisibility,
    TestCaseType,
    AssessmentType,
    AssessmentStatus,
    AssessmentAttemptStatus,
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


# ==================== Import/Export Schemas ====================

class QuestionImportTemplate(BaseModel):
    """Template for CSV/Excel import."""
    columns: List[str]
    example_row: dict


class QuestionImportPreviewRow(BaseModel):
    """Single row result from an import preview."""
    row_number: int
    data: dict
    is_valid: bool
    errors: List[str]
    warnings: List[str]


class QuestionImportPreview(BaseModel):
    """Result of an import preview."""
    total_rows: int
    valid_rows: int
    invalid_rows: int
    rows: List[QuestionImportPreviewRow]
    columns_detected: List[str]
    missing_required_columns: List[str]


class QuestionImportResult(BaseModel):
    """Result of a bulk import."""
    accepted: int
    rejected: List[dict]
    questions: List[UUID]


class RejectionCategory(str, enum.Enum):
    """Structured categories for question rejection reasons."""
    CONTENT_QUALITY = "content_quality"
    FORMATTING = "formatting"
    PLAGIARISM = "plagiarism"
    OFF_TOPIC = "off_topic"
    OTHER = "other"


class QuestionApprovalHistoryResponse(BaseModel):
    """Approval history entry for a question."""
    id: UUID
    previous_status: Optional[QuestionStatus]
    new_status: QuestionStatus
    actor_id: UUID
    rejection_category: Optional[str]
    rejection_message: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


# ==================== Practice Schemas ====================

class PracticeSessionCreate(BaseModel):
    mode: str = Field(..., min_length=1, max_length=20)
    filters: Optional[dict] = Field(None)


class PracticeSessionResponse(BaseModel):
    id: UUID
    student_id: UUID
    mode: str
    filters: Optional[dict]
    status: str
    total_questions: int
    questions_answered: int
    correct_count: int
    score: Optional[float]
    time_spent_seconds: int
    started_at: datetime
    completed_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class PracticeSessionListResponse(BaseModel):
    id: UUID
    mode: str
    status: str
    total_questions: int
    questions_answered: int
    correct_count: int
    score: Optional[float]
    time_spent_seconds: int
    started_at: datetime
    completed_at: Optional[datetime]

    class Config:
        from_attributes = True


class PracticeAttemptResponse(BaseModel):
    id: UUID
    session_id: UUID
    question_id: UUID
    question_version: int
    attempt_number: int
    status: str
    points_earned: Optional[float]
    time_spent_seconds: int
    started_at: Optional[datetime]
    submitted_at: Optional[datetime]

    class Config:
        from_attributes = True


class PracticeAttemptDetailResponse(PracticeAttemptResponse):
    question_title: str
    question_type: str
    difficulty: str

    class Config:
        from_attributes = True


class PracticeAnswerCreate(BaseModel):
    attempt_id: UUID
    answer_data: dict
    time_spent_seconds: int


class PracticeAnswerResponse(BaseModel):
    id: UUID
    attempt_id: UUID
    question_id: UUID
    answer_data: dict
    is_correct: bool
    score: Optional[float]
    scoring_details: Optional[dict]
    created_at: datetime

    class Config:
        from_attributes = True


class PracticeNextQuestionResponse(BaseModel):
    attempt: PracticeAttemptResponse
    question: "QuestionStudentResponse"
    is_last: bool
    remaining: int

    class Config:
        from_attributes = True


class PracticeSubmitAnswerRequest(BaseModel):
    attempt_id: UUID
    answer_data: dict
    time_spent_seconds: int


class PracticeSubmitAnswerResponse(BaseModel):
    attempt: PracticeAttemptResponse
    answer: PracticeAnswerResponse
    is_correct: bool
    score: Optional[float]

    class Config:
        from_attributes = True


class PracticeCompleteSessionRequest(BaseModel):
    action: str = Field(..., pattern="^(complete|abandon)$")


class PracticeCompleteSessionResponse(BaseModel):
    session: PracticeSessionResponse

    class Config:
        from_attributes = True


class PracticeSessionResultResponse(BaseModel):
    session: PracticeSessionResponse
    accuracy: float
    correct_count: int
    total_questions: int
    time_spent_seconds: int

    class Config:
        from_attributes = True


# ==================== Code Submission Schemas ====================


class CodeSubmissionTestResult(BaseModel):
    """Single test case result."""
    test_case_index: int = 0
    passed: bool = False
    input_data: str = ""
    expected_output: str = ""
    actual_output: str = ""
    execution_time_ms: Optional[int] = None
    memory_used_mb: Optional[int] = None
    status: str = "completed"
    error_message: Optional[str] = None
    error_trace: Optional[str] = None

    class Config:
        from_attributes = True


class CodeSubmissionCreate(BaseModel):
    """Request to create a code submission."""
    question_id: UUID
    source_code: str = Field(..., description="Source code to submit")
    language: str = Field(..., description="Programming language")
    session_id: Optional[UUID] = None
    attempt_id: Optional[UUID] = None


class CodeExecutionResult(BaseModel):
    """Execution result for polling."""
    submission_id: UUID
    status: str
    test_results: List[CodeSubmissionTestResult] = []
    passed_count: int = 0
    total_count: int = 0
    score: Optional[float] = None
    execution_time_ms: Optional[int] = None
    memory_used_mb: Optional[int] = None
    error_message: Optional[str] = None
    error_trace: Optional[str] = None

    class Config:
        from_attributes = True


class CodeSubmissionResponse(BaseModel):
    """Full code submission response."""
    id: UUID
    question_id: UUID
    question_version: int
    student_id: UUID
    language: str
    source_code: str
    status: str
    test_results: List[CodeSubmissionTestResult] = []
    passed_count: int = 0
    total_count: int = 0
    score: Optional[float] = None
    points_earned: Optional[float] = None
    execution_time_ms: Optional[int] = None
    max_memory_mb: Optional[int] = None
    error_message: Optional[str] = None
    error_trace: Optional[str] = None
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class CodeSubmissionListResponse(BaseModel):
    """Lightweight code submission for lists."""
    id: UUID
    question_id: UUID
    language: str
    status: str
    score: Optional[float] = None
    passed_count: int = 0
    total_count: int = 0
    created_at: datetime

    class Config:
        from_attributes = True


class CodingQuestionDetailResponse(BaseModel):
    """Coding question detail with sample test cases only."""
    id: UUID
    title: str
    stem: str
    explanation: Optional[str] = None
    question_type: QuestionType
    difficulty: str
    category_id: Optional[UUID] = None
    category_name: Optional[str] = None
    estimated_time_seconds: int
    points: int
    sample_test_cases: List[dict] = []
    languages: List[str] = []

    class Config:
        from_attributes = True


class SupportedLanguageInfo(BaseModel):
    """Supported programming language info."""
    id: str

    class Config:
        from_attributes = True


class CodingProblemSummary(BaseModel):
    """Coding problem summary for dashboard lists."""
    id: UUID
    title: str
    difficulty: str
    category_id: Optional[UUID] = None
    category_name: Optional[str] = None
    estimated_time_seconds: int
    points: int
    languages: List[str] = []
    completed_count: int = 0

    class Config:
        from_attributes = True


# ==================== Assessment Response Schema ====================


class AssessmentResponse(BaseModel):
    """Assessment detail response."""
    id: UUID
    title: str
    description: Optional[str] = None
    assessment_type: AssessmentType
    status: AssessmentStatus
    time_limit_seconds: Optional[int] = None
    shuffle_questions: bool = True
    shuffle_options: bool = False
    allow_negative_marking: bool = False
    negative_marking_value: float = 0.25
    visibility: QuestionVisibility
    owner_type: str
    owner_id: Optional[UUID] = None
    passing_score: Optional[float] = None
    max_score: Optional[int] = None
    attempt_count: int = 0
    average_score: float = 0.0
    created_at: datetime
    updated_at: datetime
    activated_at: Optional[datetime] = None
    closed_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ==================== Assessment Schemas ====================


class AssessmentQuestionLinkBase(BaseModel):
    question_id: UUID = Field(..., description="Question ID to include")
    points: Optional[int] = Field(None, ge=1, le=100, description="Points for this question in the assessment")
    is_skippable: bool = Field(False, description="Whether the question can be skipped")


class AssessmentQuestionLinkCreate(AssessmentQuestionLinkBase):
    order_index: int = Field(..., ge=0, description="Display order within the assessment")


class AssessmentQuestionLinkResponse(BaseModel):
    id: UUID
    question_id: UUID
    order_index: int
    points: int
    is_skippable: bool
    question_title: Optional[str] = None
    question_type: Optional[QuestionType] = None
    difficulty: Optional[str] = None
    estimated_time_seconds: Optional[int] = None

    class Config:
        from_attributes = True


class AssessmentDetailResponse(AssessmentResponse):
    """Assessment detail including its ordered question assignments."""
    questions: List[AssessmentQuestionLinkResponse] = Field(default_factory=list)


class AssessmentCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=300)
    description: Optional[str] = Field(None)
    assessment_type: AssessmentType = Field(..., description="Type of assessment")
    time_limit_seconds: Optional[int] = Field(None, ge=1, le=7200, description="Total time limit in seconds (None = untimed)")
    shuffle_questions: bool = Field(True)
    shuffle_options: bool = Field(False)
    allow_negative_marking: bool = Field(False)
    negative_marking_value: float = Field(0.25, ge=0, le=1)
    visibility: QuestionVisibility = Field(QuestionVisibility.TEACHER_PRIVATE)
    passing_score: Optional[float] = Field(None, ge=0, le=100, description="Passing score percentage")
    question_ids: List[UUID] = Field(default_factory=list, description="Ordered list of question IDs to include")


class AssessmentUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=300)
    description: Optional[str] = Field(None)
    time_limit_seconds: Optional[int] = Field(None, ge=1, le=7200)
    shuffle_questions: Optional[bool] = Field(None)
    shuffle_options: Optional[bool] = Field(None)
    allow_negative_marking: Optional[bool] = Field(None)
    negative_marking_value: Optional[float] = Field(None, ge=0, le=1)
    passing_score: Optional[float] = Field(None, ge=0, le=100)
    question_ids: Optional[List[UUID]] = Field(
        None,
        description="Replace the ordered question assignments while the assessment is a draft",
    )


class QuestionAnswerSubmission(BaseModel):
    selected_option_ids: Optional[List[UUID]] = Field(None, description="Selected option IDs for MCQ / multiselect")
    code: Optional[str] = Field(None, description="Submitted source code for coding questions")
    language: Optional[str] = Field(None, description="Programming language for coding questions")
    text: Optional[str] = Field(None, description="Text answer for short-answer / subjective questions")
    skip: Optional[bool] = Field(False, description="Whether the student skipped the question")


class AssessmentListParams(BaseModel):
    page: int = Field(1, ge=1)
    page_size: int = Field(20, ge=1, le=100)
    status: Optional[List[str]] = Field(None)
    assessment_type: Optional[List[str]] = Field(None)
    visibility: Optional[List[str]] = Field(None)
    owner_type: Optional[List[str]] = Field(None)
    q: Optional[str] = Field(None)
    sort_by: str = Field("created_at", description="Field to sort by")
    sort_order: str = Field("desc", description="asc or desc")


class AssessmentListResponse(BaseModel):
    """Paginated list of assessments."""
    items: List["AssessmentListInfo"]
    total: int
    page: int
    page_size: int

    class Config:
        from_attributes = True


class AssessmentListInfo(BaseModel):
    """Individual assessment info for list views."""
    id: UUID
    title: str
    assessment_type: str
    status: str
    time_limit_seconds: Optional[int] = None
    attempt_count: int = 0
    average_score: float = 0.0
    created_at: datetime

    class Config:
        from_attributes = True


class AssessmentStudentResponse(BaseModel):
    id: UUID
    title: str
    description: Optional[str] = None
    assessment_type: str
    status: str
    time_limit_seconds: Optional[int] = None
    passing_score: Optional[float] = None
    max_score: Optional[int] = None
    attempt_count: int
    average_score: float

    class Config:
        from_attributes = True


class AssessmentAttemptStartResponse(BaseModel):
    id: UUID
    assessment_id: UUID
    assessment_title: str
    status: str
    time_limit_seconds: Optional[int] = None
    started_at: datetime

    class Config:
        from_attributes = True


class AssessmentAttemptQuestionResponse(BaseModel):
    question_index: int
    question: "QuestionStudentResponse"
    points: int
    is_skippable: bool
    time_limit_seconds: Optional[int] = None

    class Config:
        from_attributes = True


class AssessmentAnswerSubmitRequest(BaseModel):
    question_id: UUID
    answer_data: dict | None = None


class AssessmentAnswerSubmitResponse(BaseModel):
    question_id: UUID
    is_correct: bool
    score: float
    points_earned: float
    scoring_details: dict

    class Config:
        from_attributes = True


class AssessmentSubmitRequest(BaseModel):
    action: str = "submit"  # 'submit' or 'abandon'


class AssessmentAttemptResultResponse(BaseModel):
    id: UUID
    assessment_id: UUID
    assessment_title: str
    status: str
    score: Optional[float] = None
    points_earned: Optional[float] = None
    max_score: Optional[int] = None
    passed: Optional[bool] = None
    time_spent_seconds: int
    submitted_at: Optional[datetime] = None
    responses: Optional[dict] = None

    class Config:
        from_attributes = True


class AssessmentAttemptResponse(BaseModel):
    id: UUID
    assessment_id: UUID
    assessment_title: str
    status: str
    started_at: Optional[datetime] = None
    submitted_at: Optional[datetime] = None
    time_spent_seconds: int

    class Config:
        from_attributes = True


class AssessmentAttemptQuestionResponseDetail(BaseModel):
    question_index: int
    question_id: UUID
    question_title: str
    question_type: str
    points: int
    is_skippable: bool
    answer_data: Optional[dict] = None
    is_correct: Optional[bool] = None
    points_earned: Optional[float] = None
    time_spent_seconds: Optional[int] = None
    time_limit_seconds: Optional[int] = None

    class Config:
        from_attributes = True


class AssessmentAttemptStartRequest(BaseModel):
    """Request to start an assessment attempt."""
    assessment_id: UUID

    class Config:
        from_attributes = True


# ==================== Phase 4.7: Detailed Attempt Result Schemas ====================


class AttemptQuestionResult(BaseModel):
    """Result for a single question within an attempt."""
    question_id: UUID
    question_title: Optional[str] = None
    question_type: Optional[str] = None
    points: int = 0
    is_correct: Optional[bool] = None
    points_earned: Optional[float] = None
    answer_data: Optional[dict] = None
    time_spent_seconds: Optional[int] = None
    scoring_details: Optional[dict] = None

    class Config:
        from_attributes = True


class AttemptResultDetailResponse(BaseModel):
    """Detailed attempt result with question breakdown."""
    id: UUID
    assessment_id: UUID
    assessment_title: str
    student_id: UUID
    status: str
    started_at: Optional[datetime] = None
    submitted_at: Optional[datetime] = None
    time_spent_seconds: int
    total_questions: int = 0
    answered_questions: int = 0
    unanswered_questions: int = 0
    correct_answers: int = 0
    incorrect_answers: int = 0
    score: Optional[float] = None
    points_earned: Optional[float] = None
    max_score: Optional[int] = None
    percentage: Optional[float] = None
    accuracy: Optional[float] = None
    passed: Optional[bool] = None
    evaluation_status: str = "completed"
    question_results: List[AttemptQuestionResult] = []
    responses: Optional[dict] = None

    class Config:
        from_attributes = True


class AttemptHistoryResponse(BaseModel):
    """Individual attempt summary for history lists."""
    id: UUID
    assessment_id: UUID
    assessment_title: str
    assessment_type: str
    status: str
    score: Optional[float] = None
    points_earned: Optional[float] = None
    max_score: Optional[int] = None
    percentage: Optional[float] = None
    passed: Optional[bool] = None
    time_spent_seconds: int
    started_at: Optional[datetime] = None
    submitted_at: Optional[datetime] = None
    total_questions: int = 0
    answered_questions: int = 0

    class Config:
        from_attributes = True


class AttemptHistoryListResponse(BaseModel):
    """Paginated list of attempt history items."""
    items: List["AttemptHistoryResponse"]
    total: int
    page: int
    page_size: int

    class Config:
        from_attributes = True


class AttemptHistoryParams(BaseModel):
    """Query parameters for attempt history."""
    page: int = Field(1, ge=1)
    page_size: int = Field(20, ge=1, le=100)
    assessment_id: Optional[UUID] = None
    assessment_type: Optional[str] = None
    status: Optional[str] = None
    from_date: Optional[datetime] = None
    to_date: Optional[datetime] = None
    sort_by: str = Field("created_at", pattern="^(created_at|started_at|score)$")
    sort_order: str = Field("desc", pattern="^(asc|desc)$")


class StudentAttemptListParams(BaseModel):
    """Query parameters for listing student attempts (teacher/admin)."""
    page: int = Field(1, ge=1)
    page_size: int = Field(20, ge=1, le=100)
    assessment_id: Optional[UUID] = None
    status: Optional[str] = None
    sort_by: str = Field("created_at", pattern="^(created_at|started_at|score)$")
    sort_order: str = Field("desc", pattern="^(asc|desc)$")

