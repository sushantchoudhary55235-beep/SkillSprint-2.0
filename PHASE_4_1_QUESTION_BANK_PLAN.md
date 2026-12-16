# Phase 4.1: Question Bank Foundation – Technical Implementation Plan

**SkillSprint 2.0** | Based on Phase 4 Architecture Audit | Planning Only – No Implementation

---

## 1. Proposed Database Models and Fields

### 1.1 `QuestionCategory` – Hierarchical Topics
```python
class QuestionCategory(Base):
    __tablename__ = "question_categories"

    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100), nullable=False)           # e.g., "Number Systems"
    slug: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)  # URL-friendly
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    parent_id: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("question_categories.id"), nullable=True, index=True)
    path: Mapped[str] = mapped_column(String(500), nullable=False, index=True)    # Materialized path: "/aptitude/quant/number-systems/"
    level: Mapped[int] = mapped_column(default=0)                                 # 0=root, 1=sub, 2=leaf
    sort_order: Mapped[int] = mapped_column(default=0)
    is_active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    parent: Mapped[Optional["QuestionCategory"]] = relationship("QuestionCategory", remote_side=[id], back_populates="children")
    children: Mapped[List["QuestionCategory"]] = relationship("QuestionCategory", back_populates="parent")
    questions: Mapped[List["Question"]] = relationship("Question", back_populates="category")
```

**Why materialized path (`path`):** Efficient subtree queries in both SQLite and PostgreSQL without recursive CTEs. `level` enables quick depth filtering.

---

### 1.2 `QuestionTag` – Flexible Metadata
```python
class QuestionTag(Base):
    __tablename__ = "question_tags"

    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    tag_type: Mapped[str] = mapped_column(String(20), nullable=False)  # difficulty, bloom, source, topic, skill
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_system: Mapped[bool] = mapped_column(default=False)  # System tags (difficulty) vs user-created

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)

    # Relationships
    question_tags: Mapped[List["QuestionTagLink"]] = relationship("QuestionTagLink", back_populates="tag")
```

**Pre-seeded system tags (idempotent migration):**
| tag_type | name | Description |
|----------|------|-------------|
| difficulty | easy | ~30-60 sec |
| difficulty | medium | ~1-2 min |
| difficulty | hard | ~3-5 min |
| bloom | remember | Recall facts |
| bloom | understand | Explain concepts |
| bloom | apply | Use in new situations |
| bloom | analyze | Break down components |
| bloom | evaluate | Judge/argue |
| bloom | create | Produce new work |
| source | platform | Official platform content |
| source | institution | Institution-curated |
| source | teacher | Teacher-created |
| skill | aptitude-quant | Quantitative aptitude |
| skill | aptitude-logical | Logical reasoning |
| skill | aptitude-verbal | Verbal ability |
| skill | coding-arrays | Arrays & Strings |
| skill | coding-trees | Trees & Graphs |
| skill | coding-dp | Dynamic Programming |

---

### 1.3 `Question` – Core Question Model
```python
class QuestionType(str, enum.Enum):
    MCQ_SINGLE = "mcq_single"           # Single correct answer
    MCQ_MULTI = "mcq_multi"             # Multiple correct answers
    CODING = "coding"                   # Code execution required
    SUBJECTIVE = "subjective"           # Text answer, manual grading

class QuestionStatus(str, enum.Enum):
    DRAFT = "draft"                     # Teacher working on it
    PENDING_APPROVAL = "pending_approval"  # Submitted for review
    APPROVED = "approved"               # Live in bank
    REJECTED = "rejected"               # Failed review
    ARCHIVED = "archived"               # Soft delete

class QuestionVisibility(str, enum.Enum):
    PLATFORM = "platform"               # Visible to all (platform-curated)
    INSTITUTION = "institution"         # Visible to institution members
    TEACHER_PRIVATE = "teacher_private" # Visible only to owner teacher

class Question(Base):
    __tablename__ = "questions"

    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Content
    title: Mapped[str] = mapped_column(String(300), nullable=False)       # Short identifier
    stem: Mapped[str] = mapped_column(Text, nullable=False)               # Question body (markdown)
    explanation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # Answer explanation (markdown)

    # Type & Difficulty
    question_type: Mapped[QuestionType] = mapped_column(Enum(QuestionType, native_enum=False), nullable=False, index=True)
    difficulty: Mapped[str] = mapped_column(String(20), nullable=False, default="medium", index=True)  # easy/medium/hard

    # Category & Tags
    category_id: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("question_categories.id"), nullable=True, index=True)

    # Ownership & Visibility
    visibility: Mapped[QuestionVisibility] = mapped_column(Enum(QuestionVisibility, native_enum=False), nullable=False, default=QuestionVisibility.TEACHER_PRIVATE, index=True)
    owner_type: Mapped[str] = mapped_column(String(20), nullable=False)   # "platform", "institution", "teacher"
    owner_id: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)    # Institution ID or TeacherProfile ID (NULL for platform)

    # Status & Workflow
    status: Mapped[QuestionStatus] = mapped_column(Enum(QuestionStatus, native_enum=False), nullable=False, default=QuestionStatus.DRAFT, index=True)
    submitted_by: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    submitted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    reviewed_by: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    rejection_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Metadata
    is_important: Mapped[bool] = mapped_column(default=False, index=True)      # "Important placement question" flag
    estimated_time_seconds: Mapped[int] = mapped_column(default=60)
    points: Mapped[int] = mapped_column(default=1)

    # Versioning (for audit trail & attempt integrity)
    version: Mapped[int] = mapped_column(default=1)
    parent_question_id: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("questions.id"), nullable=True)
    is_current_version: Mapped[bool] = mapped_column(default=True, index=True)

    # Stats (denormalized for list performance)
    usage_count: Mapped[int] = mapped_column(default=0)        # How many assessments use this
    attempt_count: Mapped[int] = mapped_column(default=0)      # Total student attempts
    correct_rate: Mapped[float] = mapped_column(default=0.0)   # Correct / attempt_count

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    category: Mapped[Optional["QuestionCategory"]] = relationship("QuestionCategory", back_populates="questions")
    options: Mapped[List["QuestionOption"]] = relationship("QuestionOption", back_populates="question", cascade="all, delete-orphan", order_by="QuestionOption.sort_order")
    tags: Mapped[List["QuestionTagLink"]] = relationship("QuestionTagLink", back_populates="question", cascade="all, delete-orphan")
    test_cases: Mapped[List["CodingTestCase"]] = relationship("CodingTestCase", back_populates="question", cascade="all, delete-orphan", order_by="CodingTestCase.sort_order")
    submitter: Mapped[Optional["User"]] = relationship("User", foreign_keys=[submitted_by])
    reviewer: Mapped[Optional["User"]] = relationship("User", foreign_keys=[reviewed_by])
    parent_question: Mapped[Optional["Question"]] = relationship("Question", remote_side=[id], back_populates="versions")
    versions: Mapped[List["Question"]] = relationship("Question", back_populates="parent_question")

    # Composite indexes
    __table_args__ = (
        Index("ix_questions_owner_visibility", "owner_type", "owner_id", "visibility"),
        Index("ix_questions_status_visibility", "status", "visibility"),
        Index("ix_questions_category_status", "category_id", "status"),
        Index("ix_questions_search", "title", "stem"),  # For full-text search (PostgreSQL) / LIKE (SQLite)
    )
```

---

### 1.4 `QuestionOption` – MCQ Options
```python
class QuestionOption(Base):
    __tablename__ = "question_options"

    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    question_id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("questions.id", ondelete="CASCADE"), nullable=False, index=True)
    text: Mapped[str] = mapped_column(Text, nullable=False)              # Option text (markdown)
    is_correct: Mapped[bool] = mapped_column(default=False, nullable=False)
    sort_order: Mapped[int] = mapped_column(default=0)
    explanation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # Per-option explanation

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)

    # Relationship
    question: Mapped["Question"] = relationship("Question", back_populates="options")
```

**Validation rules enforced at application layer:**
- MCQ_SINGLE: Exactly 1 `is_correct=true`, minimum 2 options, maximum 6
- MCQ_MULTI: At least 1 `is_correct=true`, minimum 2 options, maximum 8
- CODING/SUBJECTIVE: 0 options (enforced by API, not DB constraint)

---

### 1.5 `QuestionTagLink` – Many-to-Many Question ↔ Tag
```python
class QuestionTagLink(Base):
    __tablename__ = "question_tag_links"

    question_id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("questions.id", ondelete="CASCADE"), primary_key=True)
    tag_id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("question_tags.id", ondelete="CASCADE"), primary_key=True)

    # Relationships
    question: Mapped["Question"] = relationship("Question", back_populates="tags")
    tag: Mapped["QuestionTag"] = relationship("QuestionTag", back_populates="question_tags")
```

---

### 1.6 `CodingTestCase` – For Coding Questions
```python
class TestCaseType(str, enum.Enum):
    SAMPLE = "sample"       # Visible to student (example)
    HIDDEN = "hidden"       # Graded, not visible
    EDGE = "edge"           # Edge case, hidden

class CodingTestCase(Base):
    __tablename__ = "coding_test_cases"

    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    question_id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("questions.id", ondelete="CASCADE"), nullable=False, index=True)

    input_data: Mapped[str] = mapped_column(Text, nullable=False)       # stdin or function args (JSON)
    expected_output: Mapped[str] = mapped_column(Text, nullable=False)  # Expected stdout/return (JSON)
    test_case_type: Mapped[TestCaseType] = mapped_column(Enum(TestCaseType, native_enum=False), nullable=False, default=TestCaseType.HIDDEN)
    sort_order: Mapped[int] = mapped_column(default=0)
    weight: Mapped[int] = mapped_column(default=1)                      # Points weight for partial scoring
    time_limit_ms: Mapped[int] = mapped_column(default=2000)            # Per-test-case time limit
    memory_limit_mb: Mapped[int] = mapped_column(default=256)

    # Optional: description for sample cases
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)

    # Relationship
    question: Mapped["Question"] = relationship("Question", back_populates="test_cases")
```

**Design note:** `input_data` and `expected_output` stored as JSON strings to support both stdin-based and function-signature-based evaluation. Future sandbox integration (Judge0, custom) will parse these.

---

### 1.7 `QuestionBank` – Bank Containers
```python
class BankType(str, enum.Enum):
    PLATFORM = "platform"       # Official platform bank (single, admin-managed)
    INSTITUTION = "institution" # Per-institution curated bank
    TEACHER = "teacher"         # Per-teacher personal bank

class QuestionBank(Base):
    __tablename__ = "question_banks"

    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    bank_type: Mapped[BankType] = mapped_column(Enum(BankType, native_enum=False), nullable=False, index=True)

    # Ownership
    owner_type: Mapped[str] = mapped_column(String(20), nullable=False)  # "platform", "institution", "teacher"
    owner_id: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)  # Institution ID or TeacherProfile ID

    # Settings
    is_public: Mapped[bool] = mapped_column(default=False)      # Institution/teacher banks can be public within scope
    auto_approve: Mapped[bool] = mapped_column(default=False)   # Teacher bank: auto-approve own questions
    requires_approval: Mapped[bool] = mapped_column(default=True) # Institution/platform: approval required

    # Stats
    question_count: Mapped[int] = mapped_column(default=0)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    memberships: Mapped[List["BankMembership"]] = relationship("BankMembership", back_populates="bank", cascade="all, delete-orphan")

    __table_args__ = (
        UniqueConstraint("bank_type", "owner_id", name="uq_bank_owner"),  # One bank per owner
        Index("ix_banks_owner", "owner_type", "owner_id"),
    )
```

---

### 1.8 `BankMembership` – Question ↔ Bank Links (with version pinning)
```python
class BankMembership(Base):
    __tablename__ = "bank_memberships"

    bank_id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("question_banks.id", ondelete="CASCADE"), primary_key=True)
    question_id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("questions.id", ondelete="CASCADE"), primary_key=True)
    question_version: Mapped[int] = mapped_column(default=1)  # Pin to specific version

    added_by: Mapped[UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)

    # Optional: custom ordering within bank
    sort_order: Mapped[int] = mapped_column(default=0)

    # Relationships
    bank: Mapped["QuestionBank"] = relationship("QuestionBank", back_populates="memberships")
    question: Mapped["Question"] = relationship("Question")
    adder: Mapped["User"] = relationship("User")
```

**Why pin `question_version`:** When a question is updated (new version), existing assessments/banks continue using the version they were built with. Teachers can explicitly upgrade.

---

## 2. Relationships and Ownership Rules

### 2.1 Ownership Matrix

| Owner Type | `owner_type` | `owner_id` | Visibility Options | Who Can Create | Who Can Manage |
|------------|--------------|------------|-------------------|----------------|----------------|
| Platform | `"platform"` | `NULL` | `PLATFORM` only | Admin | Admin |
| Institution | `"institution"` | `Institution.id` | `INSTITUTION`, `PLATFORM` | Institution Admin* | Institution Admin, Platform Admin |
| Teacher | `"teacher"` | `TeacherProfile.id` | `TEACHER_PRIVATE`, `INSTITUTION` | Approved Teacher | Owner Teacher, Institution Admin |

*Institution Admin = Teacher with `approval_status="approved"` AND designated as admin (future: add `is_institution_admin` flag to TeacherProfile). For Phase 4.1, platform admin manages institution banks.

### 2.2 Visibility Rules (Who Can READ)

| Question Visibility | Platform Admin | Institution Admin | Teacher (Same Inst) | Teacher (Other Inst) | Student (Same Inst) | Student (Other Inst) |
|---------------------|----------------|-------------------|---------------------|----------------------|---------------------|----------------------|
| `PLATFORM` | ✅ | ✅ | ✅ | ✅ | ✅ (via practice/assessment) | ✅ (via practice/assessment) |
| `INSTITUTION` | ✅ | ✅ (own inst only) | ✅ (own inst) | ❌ | ✅ (own inst, via practice) | ❌ |
| `TEACHER_PRIVATE` | ✅ | ✅ (own inst only) | ✅ (owner only) | ❌ | ❌ | ❌ |

**Critical:** Students NEVER receive correct answers (`is_correct`, `expected_output`) in any API response. Only question stem, options (without correctness), and for coding: sample test cases.

### 2.3 Write Permissions (Who Can CREATE/UPDATE/DELETE)

| Action | Platform Admin | Institution Admin | Teacher (Owner) | Teacher (Non-Owner) |
|--------|----------------|-------------------|-----------------|---------------------|
| Create question | ✅ | ✅ (own inst bank) | ✅ (own bank) | ❌ |
| Update own question | ✅ | ✅ | ✅ | ❌ |
| Update other's question | ✅ | ✅ (own inst) | ❌ | ❌ |
| Submit for approval | ✅ (auto-approve) | ✅ | ✅ | ❌ |
| Approve/Reject | ✅ | ✅ (own inst) | ❌ | ❌ |
| Delete (archive) | ✅ | ✅ (own inst) | ✅ (own drafts only) | ❌ |
| Add to bank | ✅ | ✅ (own inst bank) | ✅ (own bank) | ❌ |
| Remove from bank | ✅ | ✅ (own inst bank) | ✅ (own bank) | ❌ |

### 2.4 Status Transitions

```
DRAFT → PENDING_APPROVAL → APPROVED
                ↓
            REJECTED → DRAFT (editable)
APPROVED → ARCHIVED (soft delete)
DRAFT → ARCHIVED
```

- Only `DRAFT` questions are editable by owner
- `PENDING_APPROVAL` locked until reviewed
- `APPROVED` creates new version on edit (old version preserved for attempts)
- `REJECTED` returns to `DRAFT` with `rejection_reason`
- `ARCHIVED` excluded from lists (unless `include_archived=true`)

---

## 3. API Endpoint Specifications

### 3.1 Categories (`/api/v1/questions/categories`)

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| GET | `/` | List categories (tree or flat, filter: parent_id, level, is_active) | Public* |
| GET | `/{id}` | Get category with children | Public* |
| POST | `/` | Create category | Admin |
| PATCH | `/{id}` | Update category | Admin |
| DELETE | `/{id}` | Delete category (only if no children/questions) | Admin |
| GET | `/{id}/questions` | Questions in category (paginated, filtered) | Authenticated |

*Public read for category tree; question listing requires auth.

### 3.2 Tags (`/api/v1/questions/tags`)

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| GET | `/` | List tags (filter: tag_type) | Authenticated |
| POST | `/` | Create custom tag (non-system) | Teacher+ |
| GET | `/{id}` | Get tag | Authenticated |
| DELETE | `/{id}` | Delete custom tag | Teacher+ (owner) |

### 3.3 Questions (`/api/v1/questions`)

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| GET | `/` | List questions (paginated, filtered, search) | Authenticated |
| POST | `/` | Create question (DRAFT) | Teacher+ |
| GET | `/{id}` | Get question detail (no correct answers for students) | Authenticated |
| GET | `/{id}/full` | Get question WITH correct answers (teacher/admin only) | Teacher+ |
| PATCH | `/{id}` | Update question (only DRAFT/REJECTED) | Owner+ |
| POST | `/{id}/submit` | Submit for approval (DRAFT → PENDING) | Owner |
| POST | `/{id}/approve` | Approve question | Admin/Inst Admin |
| POST | `/{id}/reject` | Reject question (with reason) | Admin/Inst Admin |
| POST | `/{id}/archive` | Archive question | Owner+ |
| DELETE | `/{id}` | Hard delete (only DRAFT, no versions) | Owner+ |
| POST | `/{id}/clone` | Clone to new DRAFT (different owner/bank) | Teacher+ |

### 3.4 Question Options (`/api/v1/questions/{id}/options`)

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| GET | `/` | List options (no `is_correct` for students) | Authenticated |
| POST | `/` | Add option | Owner |
| PATCH | `/{option_id}` | Update option | Owner |
| DELETE | `/{option_id}` | Delete option | Owner |
| POST | `/reorder` | Bulk reorder options | Owner |

### 3.5 Coding Test Cases (`/api/v1/questions/{id}/test-cases`)

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| GET | `/` | List test cases (only `SAMPLE` for students) | Authenticated |
| POST | `/` | Add test case | Owner |
| PATCH | `/{tc_id}` | Update test case | Owner |
| DELETE | `/{tc_id}` | Delete test case | Owner |

### 3.6 Question Banks (`/api/v1/questions/banks`)

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| GET | `/` | List accessible banks | Authenticated |
| POST | `/` | Create bank (teacher: own; admin: platform/institution) | Teacher+/Admin |
| GET | `/{id}` | Get bank with stats | Authenticated |
| PATCH | `/{id}` | Update bank settings | Owner/Admin |
| DELETE | `/{id}` | Delete bank (only if empty) | Owner/Admin |
| GET | `/{id}/questions` | List questions in bank (paginated, with version pin) | Authenticated |
| POST | `/{id}/questions` | Add question to bank (with version) | Owner/Admin |
| DELETE | `/{id}/questions/{question_id}` | Remove question from bank | Owner/Admin |
| POST | `/{id}/questions/reorder` | Bulk reorder in bank | Owner/Admin |

### 3.7 Bulk Operations (`/api/v1/questions/bulk`)

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| POST | `/import` | Import questions from CSV/Excel (multipart) | Teacher+ |
| GET | `/import/template` | Download import template (CSV) | Teacher+ |
| POST | `/import/validate` | Validate import file without committing | Teacher+ |
| POST | `/status` | Bulk status change (submit/approve/reject/archive) | Owner+ |

---

## 4. Pydantic Schema Design

### 4.1 Category Schemas
```python
# schemas/question.py
class QuestionCategoryBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = None
    parent_id: Optional[UUID] = None
    sort_order: int = 0
    is_active: bool = True

class QuestionCategoryCreate(QuestionCategoryBase):
    pass

class QuestionCategoryUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = None
    parent_id: Optional[UUID] = None
    sort_order: Optional[int] = None
    is_active: Optional[bool] = None

class QuestionCategoryResponse(QuestionCategoryBase):
    id: UUID
    slug: str
    path: str
    level: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

class QuestionCategoryTree(QuestionCategoryResponse):
    children: List["QuestionCategoryTree"] = []

QuestionCategoryTree.model_rebuild()
```

### 4.2 Tag Schemas
```python
class QuestionTagBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=50)
    tag_type: str = Field(..., pattern="^(difficulty|bloom|source|topic|skill)$")
    description: Optional[str] = None

class QuestionTagCreate(QuestionTagBase):
    pass

class QuestionTagResponse(QuestionTagBase):
    id: UUID
    tag_type: str
    is_system: bool
    created_at: datetime

    class Config:
        from_attributes = True
```

### 4.3 Question Option Schemas
```python
class QuestionOptionBase(BaseModel):
    text: str = Field(..., min_length=1)
    is_correct: bool = False
    sort_order: int = 0
    explanation: Optional[str] = None

class QuestionOptionCreate(QuestionOptionBase):
    pass

class QuestionOptionUpdate(BaseModel):
    text: Optional[str] = Field(None, min_length=1)
    is_correct: Optional[bool] = None
    sort_order: Optional[int] = None
    explanation: Optional[str] = None

class QuestionOptionResponse(QuestionOptionBase):
    id: UUID
    question_id: UUID
    created_at: datetime

    class Config:
        from_attributes = True

# Student-safe version (excludes is_correct, explanation)
class QuestionOptionStudentResponse(BaseModel):
    id: UUID
    text: str
    sort_order: int

    class Config:
        from_attributes = True
```

### 4.4 Coding Test Case Schemas
```python
class CodingTestCaseBase(BaseModel):
    input_data: str = Field(..., description="JSON string of input")
    expected_output: str = Field(..., description="JSON string of expected output")
    test_case_type: TestCaseType = TestCaseType.HIDDEN
    sort_order: int = 0
    weight: int = Field(1, ge=1, le=10)
    time_limit_ms: int = Field(2000, ge=100, le=30000)
    memory_limit_mb: int = Field(256, ge=64, le=1024)
    description: Optional[str] = None

class CodingTestCaseCreate(CodingTestCaseBase):
    pass

class CodingTestCaseUpdate(BaseModel):
    input_data: Optional[str] = None
    expected_output: Optional[str] = None
    test_case_type: Optional[TestCaseType] = None
    sort_order: Optional[int] = None
    weight: Optional[int] = Field(None, ge=1, le=10)
    time_limit_ms: Optional[int] = Field(None, ge=100, le=30000)
    memory_limit_mb: Optional[int] = Field(None, ge=64, le=1024)
    description: Optional[str] = None

class CodingTestCaseResponse(CodingTestCaseBase):
    id: UUID
    question_id: UUID
    created_at: datetime

    class Config:
        from_attributes = True

# Student-safe version (only SAMPLE type, no expected_output)
class CodingTestCaseStudentResponse(BaseModel):
    id: UUID
    input_data: str
    test_case_type: TestCaseType
    description: Optional[str] = None

    class Config:
        from_attributes = True
```

### 4.5 Question Schemas (Core)

```python
class QuestionBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=300)
    stem: str = Field(..., min_length=1, description="Markdown supported")
    explanation: Optional[str] = Field(None, description="Markdown supported")
    question_type: QuestionType
    difficulty: str = Field("medium", pattern="^(easy|medium|hard)$")
    category_id: Optional[UUID] = None
    estimated_time_seconds: int = Field(60, ge=10, le=3600)
    points: int = Field(1, ge=1, le=100)
    is_important: bool = False

class QuestionCreate(QuestionBase):
    visibility: QuestionVisibility = QuestionVisibility.TEACHER_PRIVATE
    options: List[QuestionOptionCreate] = Field(default_factory=list)
    test_cases: List[CodingTestCaseCreate] = Field(default_factory=list)
    tag_ids: List[UUID] = Field(default_factory=list)

    @field_validator("options")
    @classmethod
    def validate_options(cls, v, info):
        qtype = info.data.get("question_type")
        if qtype in (QuestionType.MCQ_SINGLE, QuestionType.MCQ_MULTI):
            if len(v) < 2:
                raise ValueError("MCQ requires at least 2 options")
            if qtype == QuestionType.MCQ_SINGLE:
                correct_count = sum(1 for opt in v if opt.is_correct)
                if correct_count != 1:
                    raise ValueError("MCQ_SINGLE requires exactly 1 correct option")
            else:  # MCQ_MULTI
                if not any(opt.is_correct for opt in v):
                    raise ValueError("MCQ_MULTI requires at least 1 correct option")
        elif v:
            raise ValueError(f"{qtype} questions cannot have options")
        return v

    @field_validator("test_cases")
    @classmethod
    def validate_test_cases(cls, v, info):
        qtype = info.data.get("question_type")
        if qtype != QuestionType.CODING and v:
            raise ValueError("Only CODING questions can have test cases")
        return v

class QuestionUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=300)
    stem: Optional[str] = None
    explanation: Optional[str] = None
    difficulty: Optional[str] = Field(None, pattern="^(easy|medium|hard)$")
    category_id: Optional[UUID] = None
    estimated_time_seconds: Optional[int] = Field(None, ge=10, le=3600)
    points: Optional[int] = Field(None, ge=1, le=100)
    is_important: Optional[bool] = None
    visibility: Optional[QuestionVisibility] = None
    # Options/test_cases/tags updated via dedicated endpoints

class QuestionResponse(QuestionBase):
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

# Student-safe response (no correct answers, no hidden test cases)
class QuestionStudentResponse(QuestionBase):
    id: UUID
    question_type: QuestionType
    difficulty: str
    category: Optional[QuestionCategoryResponse] = None
    options: List[QuestionOptionStudentResponse] = []  # No is_correct
    test_cases: List[CodingTestCaseStudentResponse] = []  # Only SAMPLE type
    estimated_time_seconds: int
    points: int

    class Config:
        from_attributes = True

# List response (lightweight)
class QuestionListResponse(BaseModel):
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
```

### 4.6 Question Bank Schemas
```python
class QuestionBankBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    description: Optional[str] = None
    is_public: bool = False
    auto_approve: bool = False
    requires_approval: bool = True

class QuestionBankCreate(QuestionBankBase):
    bank_type: BankType

class QuestionBankUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = None
    is_public: Optional[bool] = None
    auto_approve: Optional[bool] = None
    requires_approval: Optional[bool] = None

class QuestionBankResponse(QuestionBankBase):
    id: UUID
    bank_type: BankType
    owner_type: str
    owner_id: Optional[UUID]
    question_count: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

class BankMembershipCreate(BaseModel):
    question_id: UUID
    question_version: int = 1
    sort_order: int = 0

class BankMembershipResponse(BaseModel):
    bank_id: UUID
    question_id: UUID
    question_version: int
    sort_order: int
    added_by: UUID
    added_at: datetime
    # Nested for convenience
    question: Optional[QuestionListResponse] = None

    class Config:
        from_attributes = True
```

### 4.7 Bulk Import Schemas
```python
class BulkImportRequest(BaseModel):
    bank_id: UUID
    file_format: str = Field("csv", pattern="^(csv|xlsx)$")
    # File uploaded as multipart/form-data

class BulkImportValidationResult(BaseModel):
    valid_rows: int
    invalid_rows: int
    errors: List[Dict[str, Any]]  # row_index, field, message
    preview: List[Dict[str, Any]]  # First 5 valid parsed questions

class BulkImportResult(BaseModel):
    created: int
    failed: int
    errors: List[Dict[str, Any]]
    question_ids: List[UUID]

class BulkStatusRequest(BaseModel):
    question_ids: List[UUID]
    action: str = Field(..., pattern="^(submit|approve|reject|archive)$")
    reason: Optional[str] = None  # Required for reject
```

### 4.8 List/Filter Parameters
```python
class QuestionFilterParams(BaseModel):
    # Pagination
    page: int = Field(1, ge=1)
    page_size: int = Field(20, ge=1, le=100)

    # Search
    q: Optional[str] = None  # Searches title, stem

    # Filters
    question_type: Optional[List[QuestionType]] = None
    difficulty: Optional[List[str]] = None
    category_id: Optional[UUID] = None
    category_path: Optional[str] = None  # Match category.path prefix
    status: Optional[List[QuestionStatus]] = None
    visibility: Optional[List[QuestionVisibility]] = None
    owner_type: Optional[str] = None
    owner_id: Optional[UUID] = None
    tag_ids: Optional[List[UUID]] = None
    is_important: Optional[bool] = None
    has_test_cases: Optional[bool] = None

    # Sorting
    sort_by: str = Field("created_at", pattern="^(created_at|updated_at|title|difficulty|attempt_count|correct_rate)$")
    sort_order: str = Field("desc", pattern="^(asc|desc)$")

    # Access control (auto-applied by service)
    user_id: UUID
    user_role: UserRole
    user_institution_id: Optional[UUID]
    user_teacher_profile_id: Optional[UUID]
```

---

## 5. Access Control Rules (Service Layer)

### 5.1 Question Visibility Resolution
```python
def resolve_question_visibility(
    question: Question,
    current_user: User,
    teacher_profile: Optional[TeacherProfile],
    is_student: bool
) -> bool:
    """
    Determine if user can READ this question.
    """
    # Platform admin sees all
    if current_user.role == UserRole.ADMIN:
        return True

    # Question visibility
    if question.visibility == QuestionVisibility.PLATFORM:
        return True

    if question.visibility == QuestionVisibility.INSTITUTION:
        # Must belong to same institution
        if teacher_profile and teacher_profile.institution_id == question.owner_id:
            return True
        if is_student and current_user.student_profile and current_user.student_profile.institution_id == question.owner_id:
            return True
        return False

    if question.visibility == QuestionVisibility.TEACHER_PRIVATE:
        # Only owner teacher
        if teacher_profile and teacher_profile.id == question.owner_id:
            return True
        # Institution admin can see teacher-private in their institution
        if teacher_profile and teacher_profile.institution_id:
            # Check if question owner is in same institution
            owner_teacher = await get_teacher_profile_by_id(question.owner_id)
            if owner_teacher and owner_teacher.institution_id == teacher_profile.institution_id:
                return True
        return False

    return False
```

### 5.2 Write Permission Checks
```python
def can_modify_question(
    question: Question,
    current_user: User,
    teacher_profile: Optional[TeacherProfile]
) -> bool:
    """
    Determine if user can CREATE/UPDATE/DELETE this question.
    """
    if current_user.role == UserRole.ADMIN:
        return True

    # Owner can modify own drafts/rejected
    if teacher_profile and teacher_profile.id == question.owner_id:
        return question.status in (QuestionStatus.DRAFT, QuestionStatus.REJECTED)

    # Institution admin can modify institution questions
    if teacher_profile and teacher_profile.institution_id:
        if question.owner_type == "institution" and question.owner_id == teacher_profile.institution_id:
            return True
        # Can they modify teacher-private questions in their institution?
        if question.owner_type == "teacher" and question.visibility == QuestionVisibility.INSTITUTION:
            # Only if question is in institution bank and they're institution admin
            pass  # Future: check is_institution_admin flag

    return False
```

### 5.3 Status Transition Permissions
| Transition | Allowed By |
|------------|------------|
| DRAFT → PENDING_APPROVAL | Owner teacher, Institution admin (for institution questions) |
| PENDING_APPROVAL → APPROVED | Platform admin, Institution admin (for institution questions) |
| PENDING_APPROVAL → REJECTED | Platform admin, Institution admin (for institution questions) |
| REJECTED → DRAFT | Owner teacher (auto on edit) |
| Any → ARCHIVED | Owner teacher (own), Institution admin (institution), Platform admin |
| DRAFT → (edit) | Owner teacher |

---

## 6. Validation Rules

### 6.1 Question Creation/Update
1. **Title**: 1-300 chars, required
2. **Stem**: Required, non-empty (markdown allowed)
3. **Question Type**: Must be valid enum
4. **Difficulty**: Must be `easy`/`medium`/`hard`
5. **Category**: If provided, must exist and be active
6. **Options** (MCQ only):
   - 2-6 options for MCQ_SINGLE, 2-8 for MCQ_MULTI
   - MCQ_SINGLE: exactly 1 correct
   - MCQ_MULTI: at least 1 correct
   - Option text: non-empty
7. **Test Cases** (CODING only):
   - At least 1 test case (hidden or sample)
   - Input/Output: valid JSON strings
   - Time limit: 100-30000ms
   - Memory limit: 64-1024MB
8. **Tags**: All tag IDs must exist
9. **Visibility**: Must match owner type:
   - Platform owner → only PLATFORM
   - Institution owner → PLATFORM or INSTITUTION
   - Teacher owner → TEACHER_PRIVATE or INSTITUTION
10. **Estimated Time**: 10-3600 seconds
11. **Points**: 1-100

### 6.2 Question Bank
1. **Name**: 1-200 chars, unique per owner
2. **Bank Type**: Must match owner (platform/institution/teacher)
3. **Auto-approve**: Only for teacher banks
4. **Requires Approval**: False only for teacher banks with auto_approve=true

### 6.3 Bulk Import
1. **File Size**: Max 10MB
2. **Row Limit**: Max 5000 questions per import
3. **Required Columns by Type**:
   - MCQ: title, stem, question_type, difficulty, option_1..N, correct_option(s)
   - CODING: title, stem, question_type, difficulty, test_cases (JSON)
   - SUBJECTIVE: title, stem, question_type, difficulty
4. **Validation**: All rows validated before any commit; atomic transaction

---

## 7. Test Plan

### 7.1 Unit Tests (Services)
| Test File | Coverage |
|-----------|----------|
| `test_question_service.py` | CRUD, validation, versioning, status transitions, visibility resolution |
| `test_category_service.py` | Tree operations, path generation, move/rename |
| `test_bank_service.py` | Bank creation, membership, version pinning, reordering |
| `test_import_service.py` | CSV/XLSX parsing, validation, error reporting, atomic commit |

### 7.2 Integration Tests (API)
| Test File | Coverage |
|-----------|----------|
| `test_question_categories_api.py` | List, tree, CRUD, auth |
| `test_question_tags_api.py` | List, create custom, delete |
| `test_questions_api.py` | List (filters, pagination, search), create, read (student vs teacher), update, submit, approve, reject, archive, clone |
| `test_question_options_api.py` | CRUD, reorder, validation |
| `test_question_test_cases_api.py` | CRUD, student-safe response |
| `test_question_banks_api.py` | CRUD, membership, reorder, permissions |
| `test_questions_bulk_api.py` | Template download, validate, import, bulk status |

### 7.3 Test Scenarios (Key)
1. **Visibility**: Student from Inst A cannot see Inst B teacher-private questions
2. **Answer Confidentiality**: Student GET `/questions/{id}` never returns `is_correct` or hidden test case `expected_output`
3. **Versioning**: Editing approved question creates v2; attempts on v1 still grade against v1
4. **Bank Pinning**: Adding v1 question to bank; question updated to v2; bank still shows v1 until explicitly upgraded
5. **Status Workflow**: Draft → submit → approve → edit (creates v2) → submit → approve
6. **Bulk Import**: Invalid rows don't block valid ones; error report downloadable
7. **Permissions**: Teacher cannot approve own question; institution admin can approve institution questions

### 7.4 Test Fixtures (Extend `conftest.py`)
```python
# Add to conftest.py
@pytest_asyncio.fixture
async def question_category(test_session):
    cat = QuestionCategory(name="Quantitative Aptitude", slug="quant", path="/quant/", level=0)
    test_session.add(cat)
    await test_session.commit()
    return cat

@pytest_asyncio.fixture
async def sample_question(test_session, question_category, approved_teacher):
    q = Question(
        title="Test MCQ",
        stem="What is 2+2?",
        question_type=QuestionType.MCQ_SINGLE,
        difficulty="easy",
        category_id=question_category.id,
        visibility=QuestionVisibility.INSTITUTION,
        owner_type="teacher",
        owner_id=approved_teacher.teacher_profile.id,
        status=QuestionStatus.APPROVED,
    )
    test_session.add(q)
    await test_session.flush()
    # Add options
    opt1 = QuestionOption(question_id=q.id, text="3", is_correct=False, sort_order=1)
    opt2 = QuestionOption(question_id=q.id, text="4", is_correct=True, sort_order=2)
    test_session.add_all([opt1, opt2])
    await test_session.commit()
    return q
```

---

## 8. Exact Files Expected to Be Created or Modified

### New Files
```
backend/app/models/
├── question.py              # Question, QuestionOption, QuestionTag, QuestionTagLink, QuestionCategory, CodingTestCase
├── question_bank.py         # QuestionBank, BankMembership

backend/app/schemas/
├── question.py              # All Pydantic schemas above

backend/app/api/v1/
├── questions.py             # Questions, options, test-cases, categories, tags, bulk
├── question_banks.py        # Banks, memberships

backend/app/services/
├── question_service.py      # Core question logic, validation, versioning, visibility
├── category_service.py      # Category tree, path management
├── bank_service.py          # Bank CRUD, membership, permissions
├── import_service.py        # CSV/XLSX parsing, validation, templates

backend/tests/
├── test_question_service.py
├── test_category_service.py
├── test_bank_service.py
├── test_import_service.py
├── test_question_categories_api.py
├── test_question_tags_api.py
├── test_questions_api.py
├── test_question_options_api.py
├── test_question_test_cases_api.py
├── test_question_banks_api.py
└── test_questions_bulk_api.py

backend/migrations/versions/
├── <timestamp>_add_question_models.py
├── <timestamp>_add_question_bank_models.py
├── <timestamp>_seed_question_tags.py
└── <timestamp>_seed_question_categories.py
```

### Modified Files
```
backend/app/models/__init__.py          # Export new models
backend/app/schemas/__init__.py         # Export new schemas
backend/app/api/v1/__init__.py          # Include new routers
backend/app/main.py                     # Register new routers
backend/app/core/dependencies.py        # Add question-specific dependencies (optional)
backend/tests/conftest.py               # Add question/category/test fixtures
```

---

## 9. Risks and Unresolved Decisions

### 9.1 Technical Risks
| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| **SQLite vs PostgreSQL full-text search** | High | Medium | Use `LIKE`/`ILIKE` for SQLite; document PostgreSQL `tsvector` for production |
| **Coding question execution sandbox** | High | High | Phase 4.1: store test cases only; execution in Phase 4.2+ |
| **Large category trees** | Low | Low | Materialized path handles 10k+ nodes; monitor depth |
| **Versioning storage growth** | Medium | Low | Archive old versions; cleanup job for versions not referenced by attempts |
| **Concurrent bulk imports** | Low | Medium | Row-level locking; queue imports if needed |

### 9.2 Unresolved Decisions (Require Approval)

1. **Institution Admin Role**
   - Current: No `is_institution_admin` flag on TeacherProfile
   - Option A: Add boolean flag to TeacherProfile (simple)
   - Option B: Separate InstitutionAdmin model (flexible)
   - *Recommendation*: Option A for Phase 4.1; revisit if multi-admin per institution needed

2. **Question Sharing Between Banks**
   - Current: BankMembership pins version
   - Should teachers be able to "share" question to another teacher's bank (copy vs reference)?
   - *Recommendation*: Copy (new version owned by recipient) for Phase 4.1; sharing protocol later

3. **Default Category Tree**
   - Should we seed a standard taxonomy (Aptitude/Logical/Verbal, Coding topics)?
   - *Recommendation*: Yes, seed via migration; allow custom categories

4. **Difficulty Calibration**
   - Current: Static `easy/medium/hard`
   - Future: Dynamic difficulty from `correct_rate` (IRT)
   - *Recommendation*: Keep static for 4.1; add `calculated_difficulty` field nullable for future

5. **Tag System vs Category**
   - Overlap: tags have `topic` type, categories are hierarchical
   - *Recommendation*: Categories = curriculum structure; Tags = cross-cutting metadata (difficulty, Bloom's, skills)

6. **Student Access to Question Detail**
   - Current: Student GET returns stem + options (no correctness) + sample test cases
   - Should students see `explanation` before attempt? After?
   - *Recommendation*: Never before attempt; after attempt via attempt review endpoint (Phase 4.2)

7. **Bulk Import File Format**
   - CSV vs XLSX: Support both?
   - *Recommendation*: CSV required, XLSX optional (openpyxl dependency)

8. **Coding Question Input/Output Format**
   - stdin/stdout vs function signature (LeetCode style)
   - *Recommendation*: Support both via `test_case_type` metadata; default to stdin/stdout JSON

---

## 10. Implementation Sequence (Suggested)

### Sprint 1 (Week 1): Models & Migrations
1. Create `QuestionCategory`, `QuestionTag`, `Question`, `QuestionOption`, `CodingTestCase` models
2. Create `QuestionBank`, `BankMembership` models
3. Write and run Alembic migrations
4. Seed system tags and default category tree
5. Export models in `__init__.py`

### Sprint 2 (Week 2): Schemas & Services (Core)
1. Write all Pydantic schemas with validators
2. Implement `CategoryService` (tree ops, path management)
3. Implement `QuestionService` (CRUD, validation, versioning, visibility)
4. Implement `BankService` (CRUD, membership, version pinning)

### Sprint 3 (Week 3): API Endpoints
1. Category/Tag APIs
2. Question CRUD + list with filters/pagination/search
3. Question options/test-cases sub-endpoints
4. Question status transitions (submit/approve/reject/archive)
5. Bank APIs + membership management

### Sprint 4 (Week 4): Bulk Import & Tests
1. Import service (CSV parser, validator, template generator)
2. Bulk status change endpoint
3. Comprehensive test suite (unit + integration)
4. Update `conftest.py` with fixtures
5. Run full test suite, fix issues

### Sprint 5 (Week 5): Polish & Documentation
1. Access control audit (verify all endpoints)
2. Answer confidentiality verification (student responses)
3. Performance testing (large lists, deep categories)
4. API documentation (docstrings, examples)
5. Migration rollback testing

---

## Appendix: Enum Definitions (for reference)

```python
# In models/question.py
class QuestionType(str, enum.Enum):
    MCQ_SINGLE = "mcq_single"
    MCQ_MULTI = "mcq_multi"
    CODING = "coding"
    SUBJECTIVE = "subjective"

class QuestionStatus(str, enum.Enum):
    DRAFT = "draft"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    REJECTED = "rejected"
    ARCHIVED = "archived"

class QuestionVisibility(str, enum.Enum):
    PLATFORM = "platform"
    INSTITUTION = "institution"
    TEACHER_PRIVATE = "teacher_private"

class BankType(str, enum.Enum):
    PLATFORM = "platform"
    INSTITUTION = "institution"
    TEACHER = "teacher"

class TestCaseType(str, enum.Enum):
    SAMPLE = "sample"
    HIDDEN = "hidden"
    EDGE = "edge"
```

---

**End of Phase 4.1 Implementation Plan**  
*Awaiting approval before implementation begins.*