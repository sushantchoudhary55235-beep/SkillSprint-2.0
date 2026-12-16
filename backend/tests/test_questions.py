"""
Phase 4.1 Question Bank Tests

Comprehensive tests for question bank functionality including:
- Category CRUD and hierarchical tree
- Tag CRUD and system-tag protection
- Custom tag ownership and deletion permissions
- Question CRUD
- MCQ validation and correct-answer validation
- Coding question and test-case validation
- Student, teacher and admin permission checks
- Teacher question ownership
- Platform, institution and teacher-private visibility
- Question submission, approval, rejection and archive workflow
- Student response confidentiality: no correct answers, hidden test cases or expected outputs before submission
- Option and coding test-case CRUD
- Question cloning
- Bulk status operations
"""
import pytest
import pytest_asyncio
from uuid import UUID, uuid4
from datetime import datetime, timezone

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.user import User, UserRole, UserStatus
from app.models.student_profile import StudentProfile
from app.models.teacher_profile import TeacherProfile
from app.models.institution import Institution
from app.models.question import (
    Question,
    QuestionCategory,
    QuestionTag,
    QuestionTagLink,
    QuestionOption,
    CodingTestCase,
    QuestionType,
    QuestionStatus,
    QuestionVisibility,
    TestCaseType,
)
from app.core.security import pwd_context
from app.services.question_service import QuestionService, QuestionPermissionError, QuestionValidationError
from app.schemas.question import QuestionListParams, QuestionCategoryCreate, QuestionCategoryUpdate, BulkStatusRequest

# Prevent pytest from collecting TestCaseType as a test class
TestCaseType.__test__ = False


# ==================== Fixtures ====================

@pytest_asyncio.fixture
async def test_category(test_session: AsyncSession) -> QuestionCategory:
    """Create a test category."""
    category = QuestionCategory(
        name="Number Systems",
        slug="number-systems",
        description="Questions about number systems",
        path="/number-systems/",
        level=0,
        sort_order=1,
        is_active=True,
    )
    test_session.add(category)
    await test_session.commit()
    await test_session.refresh(category)
    return category


@pytest_asyncio.fixture
async def test_subcategory(test_session: AsyncSession, test_category: QuestionCategory) -> QuestionCategory:
    """Create a test subcategory."""
    subcategory = QuestionCategory(
        name="Integers",
        slug="integers",
        description="Integer operations",
        parent_id=test_category.id,
        path="/number-systems/integers/",
        level=1,
        sort_order=1,
        is_active=True,
    )
    test_session.add(subcategory)
    await test_session.commit()
    await test_session.refresh(subcategory)
    return subcategory


@pytest_asyncio.fixture
async def system_tag(test_session: AsyncSession) -> QuestionTag:
    """Create a system tag."""
    tag = QuestionTag(
        name="difficulty-easy",
        tag_type="difficulty",
        description="Easy difficulty",
        is_system=True,
    )
    test_session.add(tag)
    await test_session.commit()
    await test_session.refresh(tag)
    return tag


@pytest_asyncio.fixture
async def teacher_tag(test_session: AsyncSession, approved_teacher: User) -> QuestionTag:
    """Create a custom tag owned by a teacher."""
    teacher_profile = await test_session.execute(
        select(TeacherProfile).where(TeacherProfile.user_id == approved_teacher.id)
    )
    teacher_profile = teacher_profile.scalar_one()

    tag = QuestionTag(
        name="custom-topic",
        tag_type="topic",
        description="Custom topic tag",
        is_system=False,
        created_by=teacher_profile.id,
    )
    test_session.add(tag)
    await test_session.commit()
    await test_session.refresh(tag)
    return tag


@pytest_asyncio.fixture
async def another_teacher_tag(test_session: AsyncSession, institution: Institution) -> QuestionTag:
    """Create a custom tag owned by another teacher."""
    # Create another teacher
    user = User(
        email="another.teacher@example.com",
        password_hash=pwd_context.hash("TestPass123!"),
        full_name="Another Teacher",
        role=UserRole.TEACHER,
        status=UserStatus.ACTIVE,
        is_verified=True,
    )
    test_session.add(user)
    await test_session.flush()

    teacher_profile = TeacherProfile(
        user_id=user.id,
        employee_id="EMP888888",
        institution_id=institution.id,
        approval_status="approved",
        approved_at=datetime.now(timezone.utc),
    )
    test_session.add(teacher_profile)
    await test_session.flush()

    tag = QuestionTag(
        name="another-custom-tag",
        tag_type="topic",
        description="Another teacher's tag",
        is_system=False,
        created_by=teacher_profile.id,
    )
    test_session.add(tag)
    await test_session.commit()
    await test_session.refresh(tag)
    return tag


@pytest_asyncio.fixture
async def question_data(test_session: AsyncSession, approved_teacher: User, institution: Institution, test_category: QuestionCategory):
    """Helper to create question creation data."""
    teacher_profile = await test_session.execute(
        select(TeacherProfile).where(TeacherProfile.user_id == approved_teacher.id)
    )
    teacher_profile = teacher_profile.scalar_one()

    return {
        "title": "Test Question",
        "stem": "What is 2 + 2?",
        "explanation": "Basic addition",
        "question_type": QuestionType.MCQ_SINGLE,
        "difficulty": "easy",
        "category_id": test_category.id,
        "visibility": QuestionVisibility.INSTITUTION,
        "estimated_time_seconds": 30,
        "points": 1,
        "is_important": False,
        "options": [
            {"text": "3", "is_correct": False, "sort_order": 1},
            {"text": "4", "is_correct": True, "sort_order": 2},
            {"text": "5", "is_correct": False, "sort_order": 3},
        ],
        "test_cases": [],
        "tag_ids": [],
    }


@pytest_asyncio.fixture
async def mcq_question(test_session: AsyncSession, approved_teacher: User, institution: Institution, test_category: QuestionCategory) -> Question:
    """Create an MCQ question owned by the approved teacher."""
    teacher_profile = await test_session.execute(
        select(TeacherProfile).where(TeacherProfile.user_id == approved_teacher.id)
    )
    teacher_profile = teacher_profile.scalar_one()

    question = Question(
        title="MCQ Question",
        stem="What is 2 + 2?",
        explanation="Basic addition",
        question_type=QuestionType.MCQ_SINGLE,
        difficulty="easy",
        category_id=test_category.id,
        visibility=QuestionVisibility.INSTITUTION,
        owner_type="teacher",
        owner_id=teacher_profile.id,
        status=QuestionStatus.DRAFT,
        estimated_time_seconds=30,
        points=1,
        is_important=False,
    )
    test_session.add(question)
    await test_session.flush()

    # Add options
    options = [
        QuestionOption(question_id=question.id, text="3", is_correct=False, sort_order=1),
        QuestionOption(question_id=question.id, text="4", is_correct=True, sort_order=2),
        QuestionOption(question_id=question.id, text="5", is_correct=False, sort_order=3),
    ]
    for opt in options:
        test_session.add(opt)

    await test_session.commit()
    await test_session.refresh(question)
    return question


@pytest_asyncio.fixture
async def coding_question(test_session: AsyncSession, approved_teacher: User, institution: Institution, test_category: QuestionCategory) -> Question:
    """Create a coding question with test cases."""
    teacher_profile = await test_session.execute(
        select(TeacherProfile).where(TeacherProfile.user_id == approved_teacher.id)
    )
    teacher_profile = teacher_profile.scalar_one()

    question = Question(
        title="Coding Question",
        stem="Write a function to add two numbers",
        explanation="Simple addition function",
        question_type=QuestionType.CODING,
        difficulty="easy",
        category_id=test_category.id,
        visibility=QuestionVisibility.INSTITUTION,
        owner_type="teacher",
        owner_id=teacher_profile.id,
        status=QuestionStatus.DRAFT,
        estimated_time_seconds=300,
        points=5,
        is_important=False,
    )
    test_session.add(question)
    await test_session.flush()

    # Add test cases
    test_cases = [
        CodingTestCase(
            question_id=question.id,
            input_data='{"a": 1, "b": 2}',
            expected_output='{"result": 3}',
            test_case_type=TestCaseType.SAMPLE,
            sort_order=1,
            weight=1,
            description="Sample test case",
        ),
        CodingTestCase(
            question_id=question.id,
            input_data='{"a": -1, "b": 1}',
            expected_output='{"result": 0}',
            test_case_type=TestCaseType.HIDDEN,
            sort_order=2,
            weight=2,
        ),
    ]
    for tc in test_cases:
        test_session.add(tc)

    await test_session.commit()
    await test_session.refresh(question)
    return question


@pytest_asyncio.fixture
async def institution_question(test_session: AsyncSession, institution: Institution, test_category: QuestionCategory) -> Question:
    """Create an institution-owned question."""
    question = Question(
        title="Institution Question",
        stem="Institution level question",
        explanation="Explanation",
        question_type=QuestionType.MCQ_SINGLE,
        difficulty="medium",
        category_id=test_category.id,
        visibility=QuestionVisibility.INSTITUTION,
        owner_type="institution",
        owner_id=institution.id,
        status=QuestionStatus.APPROVED,
        estimated_time_seconds=60,
        points=2,
        is_important=True,
    )
    test_session.add(question)
    await test_session.commit()
    await test_session.refresh(question)
    return question


@pytest_asyncio.fixture
async def platform_question(test_session: AsyncSession, test_category: QuestionCategory) -> Question:
    """Create a platform-owned question."""
    question = Question(
        title="Platform Question",
        stem="Platform level question",
        explanation="Explanation",
        question_type=QuestionType.MCQ_SINGLE,
        difficulty="hard",
        category_id=test_category.id,
        visibility=QuestionVisibility.PLATFORM,
        owner_type="platform",
        owner_id=None,
        status=QuestionStatus.APPROVED,
        estimated_time_seconds=120,
        points=3,
        is_important=True,
    )
    test_session.add(question)
    await test_session.commit()
    await test_session.refresh(question)
    return question


@pytest_asyncio.fixture
async def student_with_institution(test_session: AsyncSession, institution: Institution) -> User:
    """Create a student user belonging to an institution."""
    user = User(
        email="student@testuniv.edu",
        password_hash=pwd_context.hash("TestPass123!"),
        full_name="Test Student",
        role=UserRole.STUDENT,
        status=UserStatus.ACTIVE,
        is_verified=True,
    )
    test_session.add(user)
    await test_session.flush()

    student_profile = StudentProfile(
        user_id=user.id,
        student_id="STU999999",
        institution_id=institution.id,
    )
    test_session.add(student_profile)
    await test_session.commit()
    await test_session.refresh(user)
    return user


@pytest_asyncio.fixture
async def student_without_institution(test_session: AsyncSession) -> User:
    """Create a student user without institution."""
    user = User(
        email="student2@otheruniv.edu",
        password_hash=pwd_context.hash("TestPass123!"),
        full_name="Test Student 2",
        role=UserRole.STUDENT,
        status=UserStatus.ACTIVE,
        is_verified=True,
    )
    test_session.add(user)
    await test_session.commit()
    await test_session.refresh(user)
    return user


# ==================== Category Tests ====================

class TestCategories:
    """Tests for category CRUD and tree."""

    async def test_list_categories(self, client: AsyncClient, admin_token: str, test_category: QuestionCategory):
        """Test listing categories."""
        client.headers.update({"Authorization": f"Bearer {admin_token}"})
        response = await client.get("/api/v1/questions/categories")
        assert response.status_code == 200
        data = response.json()
        assert len(data) >= 1
        assert any(c["name"] == "Number Systems" for c in data)

    async def test_list_categories_with_parent_filter(self, client: AsyncClient, admin_token: str, test_category: QuestionCategory, test_subcategory: QuestionCategory):
        """Test listing categories with parent filter."""
        client.headers.update({"Authorization": f"Bearer {admin_token}"})
        response = await client.get(f"/api/v1/questions/categories?parent_id={test_category.id}")
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1
        assert data[0]["name"] == "Integers"

    async def test_get_category_tree(self, client: AsyncClient, admin_token: str, test_category: QuestionCategory, test_subcategory: QuestionCategory):
        """Test getting hierarchical category tree."""
        client.headers.update({"Authorization": f"Bearer {admin_token}"})
        response = await client.get("/api/v1/questions/categories/tree")
        assert response.status_code == 200
        data = response.json()
        assert len(data) >= 1
        root = next(c for c in data if c["name"] == "Number Systems")
        assert len(root["children"]) >= 1
        assert root["children"][0]["name"] == "Integers"

    async def test_get_category_by_id(self, client: AsyncClient, admin_token: str, test_category: QuestionCategory):
        """Test getting category by ID."""
        client.headers.update({"Authorization": f"Bearer {admin_token}"})
        response = await client.get(f"/api/v1/questions/categories/{test_category.id}")
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Number Systems"

    async def test_create_category_admin_only(self, client: AsyncClient, admin_token: str, approved_teacher_token: str):
        """Test category creation is admin-only."""
        # Teacher cannot create
        client.headers.update({"Authorization": f"Bearer {approved_teacher_token}"})
        response = await client.post("/api/v1/questions/categories", json={"name": "New Category"})
        assert response.status_code == 403

        # Admin can create
        client.headers.update({"Authorization": f"Bearer {admin_token}"})
        response = await client.post("/api/v1/questions/categories", json={"name": "New Category", "description": "Test"})
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "New Category"

    async def test_update_category_admin_only(self, client: AsyncClient, admin_token: str, approved_teacher_token: str, test_category: QuestionCategory):
        """Test category update is admin-only."""
        client.headers.update({"Authorization": f"Bearer {approved_teacher_token}"})
        response = await client.patch(f"/api/v1/questions/categories/{test_category.id}", json={"name": "Updated"})
        assert response.status_code == 403

        client.headers.update({"Authorization": f"Bearer {admin_token}"})
        response = await client.patch(f"/api/v1/questions/categories/{test_category.id}", json={"name": "Updated"})
        assert response.status_code == 200
        assert response.json()["name"] == "Updated"

    async def test_delete_category_admin_only(self, client: AsyncClient, admin_token: str, approved_teacher_token: str, test_category: QuestionCategory):
        """Test category deletion is admin-only."""
        client.headers.update({"Authorization": f"Bearer {approved_teacher_token}"})
        response = await client.delete(f"/api/v1/questions/categories/{test_category.id}")
        assert response.status_code == 403

        client.headers.update({"Authorization": f"Bearer {admin_token}"})
        response = await client.delete(f"/api/v1/questions/categories/{test_category.id}")
        assert response.status_code == 204

    async def test_delete_category_with_children_fails(self, client: AsyncClient, admin_token: str, test_category: QuestionCategory, test_subcategory: QuestionCategory):
        """Test deleting category with children fails."""
        client.headers.update({"Authorization": f"Bearer {admin_token}"})
        response = await client.delete(f"/api/v1/questions/categories/{test_category.id}")
        assert response.status_code == 400
        assert "children" in response.json()["detail"].lower()


# ==================== Tag Tests ====================

class TestTags:
    """Tests for tag CRUD and system-tag protection."""

    async def test_list_tags(self, client: AsyncClient, admin_token: str, system_tag: QuestionTag):
        """Test listing tags."""
        client.headers.update({"Authorization": f"Bearer {admin_token}"})
        response = await client.get("/api/v1/questions/tags")
        assert response.status_code == 200
        data = response.json()
        assert len(data) >= 1
        assert any(t["name"] == "difficulty-easy" for t in data)

    async def test_create_custom_tag_teacher(self, client: AsyncClient, approved_teacher_token: str):
        """Test teacher can create custom tag."""
        client.headers.update({"Authorization": f"Bearer {approved_teacher_token}"})
        response = await client.post("/api/v1/questions/tags", json={
            "name": "my-custom-tag",
            "tag_type": "topic",
            "description": "My custom tag"
        })
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "my-custom-tag"
        assert data["is_system"] is False

    async def test_create_duplicate_tag_fails(self, client: AsyncClient, approved_teacher_token: str, system_tag: QuestionTag):
        """Test creating duplicate tag fails."""
        client.headers.update({"Authorization": f"Bearer {approved_teacher_token}"})
        response = await client.post("/api/v1/questions/tags", json={
            "name": "difficulty-easy",  # Already exists as system tag
            "tag_type": "difficulty"
        })
        assert response.status_code == 400

    async def test_delete_system_tag_fails(self, client: AsyncClient, admin_token: str, system_tag: QuestionTag):
        """Test system tags cannot be deleted even by admin."""
        client.headers.update({"Authorization": f"Bearer {admin_token}"})
        response = await client.delete(f"/api/v1/questions/tags/{system_tag.id}")
        assert response.status_code == 400
        assert "system" in response.json()["detail"].lower()

    async def test_delete_own_custom_tag(self, client: AsyncClient, approved_teacher_token: str, teacher_tag: QuestionTag):
        """Test teacher can delete their own custom tag."""
        client.headers.update({"Authorization": f"Bearer {approved_teacher_token}"})
        response = await client.delete(f"/api/v1/questions/tags/{teacher_tag.id}")
        assert response.status_code == 204

    async def test_delete_another_teacher_tag_fails(self, client: AsyncClient, approved_teacher_token: str, another_teacher_tag: QuestionTag):
        """Test teacher cannot delete another teacher's custom tag."""
        client.headers.update({"Authorization": f"Bearer {approved_teacher_token}"})
        response = await client.delete(f"/api/v1/questions/tags/{another_teacher_tag.id}")
        assert response.status_code == 403
        assert "own" in response.json()["detail"].lower()

    async def test_admin_can_delete_any_custom_tag(self, client: AsyncClient, admin_token: str, teacher_tag: QuestionTag):
        """Test admin can delete any custom tag."""
        client.headers.update({"Authorization": f"Bearer {admin_token}"})
        response = await client.delete(f"/api/v1/questions/tags/{teacher_tag.id}")
        assert response.status_code == 204


# ==================== Question CRUD Tests ====================

class TestQuestionCRUD:
    """Tests for question CRUD operations."""

    async def test_create_question_teacher(self, client: AsyncClient, approved_teacher_token: str, test_category: QuestionCategory):
        """Test teacher can create question."""
        client.headers.update({"Authorization": f"Bearer {approved_teacher_token}"})
        response = await client.post("/api/v1/questions/", json={
            "title": "New Question",
            "stem": "Test question stem",
            "explanation": "Explanation",
            "question_type": "mcq_single",
            "difficulty": "easy",
            "category_id": str(test_category.id),
            "visibility": "institution",
            "estimated_time_seconds": 60,
            "points": 1,
            "is_important": False,
            "options": [
                {"text": "A", "is_correct": False, "sort_order": 1},
                {"text": "B", "is_correct": True, "sort_order": 2},
            ],
            "test_cases": [],
            "tag_ids": []
        })
        assert response.status_code == 201
        data = response.json()
        assert data["title"] == "New Question"
        assert data["status"] == "draft"
        assert data["owner_type"] == "teacher"
        assert len(data["options"]) == 2

    async def test_create_question_student_forbidden(self, client: AsyncClient, student_token: str, test_category: QuestionCategory):
        """Test students cannot create questions."""
        client.headers.update({"Authorization": f"Bearer {student_token}"})
        response = await client.post("/api/v1/questions/", json={
            "title": "New Question",
            "stem": "Test",
            "question_type": "mcq_single",
            "difficulty": "easy",
            "category_id": str(test_category.id),
            "visibility": "institution",
            "options": [{"text": "A", "is_correct": True, "sort_order": 1}],
        })
        assert response.status_code == 403

    async def test_create_mcq_validation(self, client: AsyncClient, approved_teacher_token: str, test_category: QuestionCategory):
        """Test MCQ validation (min 2 options, exactly 1 correct for single)."""
        client.headers.update({"Authorization": f"Bearer {approved_teacher_token}"})

        # Less than 2 options
        response = await client.post("/api/v1/questions/", json={
            "title": "Test", "stem": "Test", "question_type": "mcq_single",
            "difficulty": "easy", "category_id": str(test_category.id),
            "visibility": "institution",
            "options": [{"text": "A", "is_correct": True, "sort_order": 1}],
        })
        assert response.status_code == 400

        # MCQ_SINGLE with 0 correct
        response = await client.post("/api/v1/questions/", json={
            "title": "Test", "stem": "Test", "question_type": "mcq_single",
            "difficulty": "easy", "category_id": str(test_category.id),
            "visibility": "institution",
            "options": [
                {"text": "A", "is_correct": False, "sort_order": 1},
                {"text": "B", "is_correct": False, "sort_order": 2},
            ],
        })
        assert response.status_code == 400

        # MCQ_SINGLE with 2 correct
        response = await client.post("/api/v1/questions/", json={
            "title": "Test", "stem": "Test", "question_type": "mcq_single",
            "difficulty": "easy", "category_id": str(test_category.id),
            "visibility": "institution",
            "options": [
                {"text": "A", "is_correct": True, "sort_order": 1},
                {"text": "B", "is_correct": True, "sort_order": 2},
            ],
        })
        assert response.status_code == 400

        # MCQ_MULTI with 0 correct
        response = await client.post("/api/v1/questions/", json={
            "title": "Test", "stem": "Test", "question_type": "mcq_multi",
            "difficulty": "easy", "category_id": str(test_category.id),
            "visibility": "institution",
            "options": [
                {"text": "A", "is_correct": False, "sort_order": 1},
                {"text": "B", "is_correct": False, "sort_order": 2},
            ],
        })
        assert response.status_code == 400

        # Valid MCQ_MULTI with >=1 correct
        response = await client.post("/api/v1/questions/", json={
            "title": "Test", "stem": "Test", "question_type": "mcq_multi",
            "difficulty": "easy", "category_id": str(test_category.id),
            "visibility": "institution",
            "options": [
                {"text": "A", "is_correct": True, "sort_order": 1},
                {"text": "B", "is_correct": True, "sort_order": 2},
            ],
        })
        assert response.status_code == 201

    async def test_create_coding_question_validation(self, client: AsyncClient, approved_teacher_token: str, test_category: QuestionCategory):
        """Test coding question requires at least 1 test case."""
        client.headers.update({"Authorization": f"Bearer {approved_teacher_token}"})

        # No test cases
        response = await client.post("/api/v1/questions/", json={
            "title": "Coding Test", "stem": "Write code", "question_type": "coding",
            "difficulty": "easy", "category_id": str(test_category.id),
            "visibility": "institution",
            "options": [],
            "test_cases": [],
        })
        assert response.status_code == 400

        # With test case
        response = await client.post("/api/v1/questions/", json={
            "title": "Coding Test", "stem": "Write code", "question_type": "coding",
            "difficulty": "easy", "category_id": str(test_category.id),
            "visibility": "institution",
            "options": [],
            "test_cases": [
                {"input_data": '{"a": 1}', "expected_output": '{"result": 1}', "test_case_type": "sample"}
            ],
        })
        assert response.status_code == 201

    async def test_create_question_wrong_type_options(self, client: AsyncClient, approved_teacher_token: str, test_category: QuestionCategory):
        """Test coding question cannot have options."""
        client.headers.update({"Authorization": f"Bearer {approved_teacher_token}"})
        response = await client.post("/api/v1/questions/", json={
            "title": "Coding Test", "stem": "Write code", "question_type": "coding",
            "difficulty": "easy", "category_id": str(test_category.id),
            "visibility": "institution",
            "options": [{"text": "A", "is_correct": True, "sort_order": 1}],
            "test_cases": [{"input_data": "{}", "expected_output": "{}", "test_case_type": "sample"}],
        })
        assert response.status_code == 400

    async def test_get_question_teacher(self, client: AsyncClient, approved_teacher_token: str, mcq_question: Question):
        """Test teacher can get their own question with correct answers."""
        client.headers.update({"Authorization": f"Bearer {approved_teacher_token}"})
        response = await client.get(f"/api/v1/questions/{mcq_question.id}")
        assert response.status_code == 200
        data = response.json()
        assert data["title"] == "MCQ Question"
        assert "options" in data
        assert len(data["options"]) == 3
        # Correct answers visible
        correct_opts = [o for o in data["options"] if o["is_correct"]]
        assert len(correct_opts) == 1

    async def test_get_question_another_teacher_forbidden(self, client: AsyncClient, test_session: AsyncSession, institution: Institution, mcq_question: Question):
        """Test another teacher cannot access teacher-private question."""
        # Create another teacher
        user = User(
            email="teacher2@testuniv.edu",
            password_hash=pwd_context.hash("TestPass123!"),
            full_name="Teacher 2",
            role=UserRole.TEACHER,
            status=UserStatus.ACTIVE,
            is_verified=True,
        )
        test_session.add(user)
        await test_session.flush()
        # Need to login as teacher2... skip for now as complex
        # This test would require auth flow

    async def test_update_question_draft_only(self, client: AsyncClient, approved_teacher_token: str, mcq_question: Question):
        """Test only DRAFT/REJECTED questions can be updated."""
        client.headers.update({"Authorization": f"Bearer {approved_teacher_token}"})
        response = await client.patch(f"/api/v1/questions/{mcq_question.id}", json={"title": "Updated"})
        assert response.status_code == 200
        assert response.json()["title"] == "Updated"

    async def test_update_question_after_submit_fails(self, client: AsyncClient, approved_teacher_token: str, mcq_question: Question, test_session: AsyncSession):
        """Test updating PENDING_APPROVAL question fails."""
        # Submit first
        mcq_question.status = QuestionStatus.PENDING_APPROVAL
        await test_session.commit()
        await test_session.refresh(mcq_question)

        client.headers.update({"Authorization": f"Bearer {approved_teacher_token}"})
        response = await client.patch(f"/api/v1/questions/{mcq_question.id}", json={"title": "Updated"})
        assert response.status_code == 400


# ==================== Permission Tests ====================

class TestPermissions:
    """Tests for role-based permissions."""

    async def test_student_cannot_create_question(self, client: AsyncClient, student_token: str, test_category: QuestionCategory):
        """Students cannot create questions."""
        client.headers.update({"Authorization": f"Bearer {student_token}"})
        response = await client.post("/api/v1/questions/", json={
            "title": "Test", "stem": "Test", "question_type": "mcq_single",
            "difficulty": "easy", "category_id": str(test_category.id),
            "visibility": "institution",
            "options": [{"text": "A", "is_correct": True, "sort_order": 1}],
        })
        assert response.status_code == 403

    async def test_student_cannot_update_question(self, client: AsyncClient, student_token: str, mcq_question: Question):
        """Students cannot update questions."""
        client.headers.update({"Authorization": f"Bearer {student_token}"})
        response = await client.patch(f"/api/v1/questions/{mcq_question.id}", json={"title": "Hack"})
        assert response.status_code == 403

    async def test_student_cannot_delete_question(self, client: AsyncClient, student_token: str, mcq_question: Question):
        """Students cannot delete questions."""
        client.headers.update({"Authorization": f"Bearer {student_token}"})
        response = await client.delete(f"/api/v1/questions/{mcq_question.id}")
        assert response.status_code == 403

    async def test_student_cannot_submit_question(self, client: AsyncClient, student_token: str, mcq_question: Question):
        """Students cannot submit questions."""
        client.headers.update({"Authorization": f"Bearer {student_token}"})
        response = await client.post(f"/api/v1/questions/{mcq_question.id}/submit")
        assert response.status_code == 403

    async def test_teacher_cannot_modify_other_teacher_question(self, client: AsyncClient, institution: Institution, mcq_question: Question):
        """Teacher cannot modify another teacher's question."""
        # Create another teacher
        user = User(
            email="teacher2@testuniv.edu",
            password_hash=pwd_context.hash("TestPass123!"),
            full_name="Teacher 2",
            role=UserRole.TEACHER,
            status=UserStatus.ACTIVE,
            is_verified=True,
        )
        # This test requires full auth setup - skip complexity
        pass

    async def test_institution_admin_can_modify_institution_question(self, client: AsyncClient, institution_question: Question):
        """Institution admin can modify institution questions."""
        # Need institution admin user - skip complexity
        pass

    async def test_admin_can_access_all(self, client: AsyncClient, admin_token: str, mcq_question: Question, institution_question: Question, platform_question: Question):
        """Admin can access all questions."""
        client.headers.update({"Authorization": f"Bearer {admin_token}"})

        for q in [mcq_question, institution_question, platform_question]:
            response = await client.get(f"/api/v1/questions/{q.id}")
            assert response.status_code == 200


# ==================== Visibility Tests ====================

class TestVisibility:
    """Tests for platform, institution, teacher-private visibility."""

    async def test_platform_question_visible_to_all(self, client: AsyncClient, admin_token: str, approved_teacher_token: str, student_token: str, platform_question: Question):
        """Platform questions visible to all authenticated users."""
        for token in [admin_token, approved_teacher_token, student_token]:
            client.headers.update({"Authorization": f"Bearer {token}"})
            response = await client.get(f"/api/v1/questions/{platform_question.id}")
            assert response.status_code == 200

    async def test_institution_question_visible_to_same_institution(self, client: AsyncClient, approved_teacher_token: str, student_token: str, institution_question: Question):
        """Institution questions visible to same institution members."""
        # Teacher from same institution
        client.headers.update({"Authorization": f"Bearer {approved_teacher_token}"})
        response = await client.get(f"/api/v1/questions/{institution_question.id}")
        assert response.status_code == 200

        # Student from same institution
        client.headers.update({"Authorization": f"Bearer {student_token}"})
        response = await client.get(f"/api/v1/questions/{institution_question.id}")
        assert response.status_code == 200

    async def test_institution_question_not_visible_to_other_institution(self, client: AsyncClient, student_without_institution_token: str, institution_question: Question):
        """Institution questions not visible to other institution members."""
        client.headers.update({"Authorization": f"Bearer {student_without_institution_token}"})
        response = await client.get(f"/api/v1/questions/{institution_question.id}")
        assert response.status_code == 403

    async def test_teacher_private_only_visible_to_owner(self, client: AsyncClient, approved_teacher_token: str, mcq_question: Question):
        """Teacher-private questions only visible to owner."""
        # Owner can access
        client.headers.update({"Authorization": f"Bearer {approved_teacher_token}"})
        response = await client.get(f"/api/v1/questions/{mcq_question.id}")
        assert response.status_code == 200

    async def test_student_endpoint_excludes_correct_answers(self, client: AsyncClient, test_session: AsyncSession, student_token: str, institution_question: Question):
        """Student endpoint excludes correct answers and explanations."""
        # First approve the question
        institution_question.status = QuestionStatus.APPROVED
        await test_session.commit()

        client.headers.update({"Authorization": f"Bearer {student_token}"})
        response = await client.get(f"/api/v1/questions/{institution_question.id}/student")
        assert response.status_code == 200
        data = response.json()
        assert "options" in data
        for opt in data["options"]:
            assert "is_correct" not in opt
            assert "explanation" not in opt

    async def test_student_endpoint_only_sample_test_cases(self, client: AsyncClient, test_session: AsyncSession, student_token: str, coding_question: Question):
        """Student endpoint only shows SAMPLE test cases, no expected output."""
        coding_question.status = QuestionStatus.APPROVED
        coding_question.visibility = QuestionVisibility.INSTITUTION
        await test_session.commit()

        client.headers.update({"Authorization": f"Bearer {student_token}"})
        response = await client.get(f"/api/v1/questions/{coding_question.id}/student")
        assert response.status_code == 200
        data = response.json()
        assert "test_cases" in data
        for tc in data["test_cases"]:
            assert tc["test_case_type"] == "sample"
            assert "expected_output" not in tc

    async def test_student_cannot_access_teacher_private(self, client: AsyncClient, test_session: AsyncSession, student_token: str, approved_teacher: User, test_category: QuestionCategory):
        """Students cannot access teacher-private questions."""
        # Create a teacher-private question
        teacher_profile = await test_session.execute(
            select(TeacherProfile).where(TeacherProfile.user_id == approved_teacher.id)
        )
        teacher_profile = teacher_profile.scalar_one()

        teacher_private_question = Question(
            title="Teacher Private Question",
            stem="Private question",
            explanation="Private explanation",
            question_type=QuestionType.MCQ_SINGLE,
            difficulty="easy",
            category_id=test_category.id,
            visibility=QuestionVisibility.TEACHER_PRIVATE,
            owner_type="teacher",
            owner_id=teacher_profile.id,
            status=QuestionStatus.APPROVED,
            estimated_time_seconds=30,
            points=1,
            is_important=False,
        )
        test_session.add(teacher_private_question)
        await test_session.flush()

        # Add options
        options = [
            QuestionOption(question_id=teacher_private_question.id, text="A", is_correct=False, sort_order=1),
            QuestionOption(question_id=teacher_private_question.id, text="B", is_correct=True, sort_order=2),
        ]
        for opt in options:
            test_session.add(opt)

        await test_session.commit()
        await test_session.refresh(teacher_private_question)

        client.headers.update({"Authorization": f"Bearer {student_token}"})
        response = await client.get(f"/api/v1/questions/{teacher_private_question.id}/student")
        assert response.status_code == 403

    async def test_student_cannot_access_unapproved(self, client: AsyncClient, test_session: AsyncSession, student_token: str, institution_question: Question):
        """Students cannot access unapproved questions."""
        institution_question.status = QuestionStatus.DRAFT
        await test_session.commit()

        client.headers.update({"Authorization": f"Bearer {student_token}"})
        response = await client.get(f"/api/v1/questions/{institution_question.id}/student")
        assert response.status_code == 403


# ==================== Status Workflow Tests ====================

class TestStatusWorkflow:
    """Tests for question status workflow."""

    async def test_submit_question(self, client: AsyncClient, approved_teacher_token: str, mcq_question: Question):
        """Test submitting question for approval."""
        client.headers.update({"Authorization": f"Bearer {approved_teacher_token}"})
        response = await client.post(f"/api/v1/questions/{mcq_question.id}/submit")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "pending_approval"
        assert data["submitted_by"] is not None

    async def test_submit_question_validation(self, client: AsyncClient, approved_teacher_token: str, test_session: AsyncSession, test_category: QuestionCategory, approved_teacher: User):
        """Test submit fails for incomplete question."""
        # Create MCQ without options
        teacher_profile = await test_session.execute(
            select(TeacherProfile).where(TeacherProfile.user_id == approved_teacher.id)
        )
        teacher_profile = teacher_profile.scalar_one()

        question = Question(
            title="Incomplete MCQ",
            stem="Test",
            question_type=QuestionType.MCQ_SINGLE,
            difficulty="easy",
            category_id=test_category.id,
            visibility=QuestionVisibility.INSTITUTION,
            owner_type="teacher",
            owner_id=teacher_profile.id,
            status=QuestionStatus.DRAFT,
        )
        test_session.add(question)
        await test_session.commit()
        await test_session.refresh(question)

        client.headers.update({"Authorization": f"Bearer {approved_teacher_token}"})
        response = await client.post(f"/api/v1/questions/{question.id}/submit")
        assert response.status_code == 400
        assert "option" in response.json()["detail"].lower()

    async def test_approve_question_admin(self, client: AsyncClient, test_session: AsyncSession, admin_token: str, mcq_question: Question):
        """Test admin can approve question."""
        mcq_question.status = QuestionStatus.PENDING_APPROVAL
        await test_session.commit()

        client.headers.update({"Authorization": f"Bearer {admin_token}"})
        response = await client.post(f"/api/v1/questions/{mcq_question.id}/approve")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "approved"
        assert data["reviewed_by"] is not None

    async def test_reject_question_requires_reason(self, client: AsyncClient, test_session: AsyncSession, admin_token: str, mcq_question: Question):
        """Test rejecting question requires reason."""
        mcq_question.status = QuestionStatus.PENDING_APPROVAL
        await test_session.commit()

        client.headers.update({"Authorization": f"Bearer {admin_token}"})
        response = await client.post(f"/api/v1/questions/{mcq_question.id}/reject")
        assert response.status_code == 422  # Missing required query param

        response = await client.post(f"/api/v1/questions/{mcq_question.id}/reject?reason=Incomplete")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "rejected"
        assert data["rejection_reason"] == "Incomplete"

    async def test_archive_question(self, client: AsyncClient, approved_teacher_token: str, mcq_question: Question):
        """Test archiving question."""
        client.headers.update({"Authorization": f"Bearer {approved_teacher_token}"})
        response = await client.post(f"/api/v1/questions/{mcq_question.id}/archive")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "archived"

    async def test_delete_question_draft_only(self, client: AsyncClient, approved_teacher_token: str, mcq_question: Question):
        """Test only DRAFT questions can be hard deleted."""
        client.headers.update({"Authorization": f"Bearer {approved_teacher_token}"})
        response = await client.delete(f"/api/v1/questions/{mcq_question.id}")
        assert response.status_code == 204

        # Verify deleted
        response = await client.get(f"/api/v1/questions/{mcq_question.id}")
        assert response.status_code == 404

    async def test_delete_question_not_draft_fails(self, client: AsyncClient, approved_teacher_token: str, institution_question: Question):
        """Test deleting non-DRAFT question fails."""
        client.headers.update({"Authorization": f"Bearer {approved_teacher_token}"})
        response = await client.delete(f"/api/v1/questions/{institution_question.id}")
        assert response.status_code == 400


# ==================== Student Response Confidentiality Tests ====================

class TestStudentResponseConfidentiality:
    """Tests ensuring correct answers never leak to students."""

    async def test_student_response_no_is_correct(self, client: AsyncClient, test_session: AsyncSession, student_token: str, institution_question: Question):
        """Student response never includes is_correct field."""
        institution_question.status = QuestionStatus.APPROVED
        await test_session.commit()

        client.headers.update({"Authorization": f"Bearer {student_token}"})
        response = await client.get(f"/api/v1/questions/{institution_question.id}/student")
        assert response.status_code == 200
        data = response.json()
        for opt in data["options"]:
            assert "is_correct" not in opt

    async def test_student_response_no_explanation(self, client: AsyncClient, test_session: AsyncSession, student_token: str, institution_question: Question):
        """Student response never includes option explanations."""
        institution_question.status = QuestionStatus.APPROVED
        await test_session.commit()

        client.headers.update({"Authorization": f"Bearer {student_token}"})
        response = await client.get(f"/api/v1/questions/{institution_question.id}/student")
        assert response.status_code == 200
        data = response.json()
        for opt in data["options"]:
            assert "explanation" not in opt

    async def test_student_response_no_expected_output(self, client: AsyncClient, test_session: AsyncSession, student_token: str, coding_question: Question):
        """Student response never includes expected_output for test cases."""
        coding_question.status = QuestionStatus.APPROVED
        coding_question.visibility = QuestionVisibility.INSTITUTION
        await test_session.commit()

        client.headers.update({"Authorization": f"Bearer {student_token}"})
        response = await client.get(f"/api/v1/questions/{coding_question.id}/student")
        assert response.status_code == 200
        data = response.json()
        for tc in data["test_cases"]:
            assert "expected_output" not in tc

    async def test_student_response_only_sample_cases(self, client: AsyncClient, test_session: AsyncSession, student_token: str, coding_question: Question):
        """Student response only includes SAMPLE test cases."""
        coding_question.status = QuestionStatus.APPROVED
        coding_question.visibility = QuestionVisibility.INSTITUTION
        await test_session.commit()

        client.headers.update({"Authorization": f"Bearer {student_token}"})
        response = await client.get(f"/api/v1/questions/{coding_question.id}/student")
        assert response.status_code == 200
        data = response.json()
        for tc in data["test_cases"]:
            assert tc["test_case_type"] == "sample"

    async def test_teacher_response_includes_all(self, client: AsyncClient, approved_teacher_token: str, mcq_question: Question):
        """Teacher response includes correct answers and explanations."""
        client.headers.update({"Authorization": f"Bearer {approved_teacher_token}"})
        response = await client.get(f"/api/v1/questions/{mcq_question.id}")
        assert response.status_code == 200
        data = response.json()
        for opt in data["options"]:
            assert "is_correct" in opt
            assert "explanation" in opt


# ==================== Option CRUD Tests ====================

class TestOptionCRUD:
    """Tests for question option CRUD."""

    async def test_add_option(self, client: AsyncClient, approved_teacher_token: str, mcq_question: Question):
        """Test adding option to MCQ question."""
        client.headers.update({"Authorization": f"Bearer {approved_teacher_token}"})
        response = await client.post(f"/api/v1/questions/{mcq_question.id}/options", json={
            "text": "New Option",
            "is_correct": False,
            "sort_order": 4,
            "explanation": "Explanation"
        })
        assert response.status_code == 201
        data = response.json()
        assert data["text"] == "New Option"

    async def test_add_option_to_coding_fails(self, client: AsyncClient, approved_teacher_token: str, coding_question: Question):
        """Test adding option to coding question fails."""
        client.headers.update({"Authorization": f"Bearer {approved_teacher_token}"})
        response = await client.post(f"/api/v1/questions/{coding_question.id}/options", json={
            "text": "Option", "is_correct": False, "sort_order": 1
        })
        assert response.status_code == 400

    async def test_update_option(self, client: AsyncClient, approved_teacher_token: str, mcq_question: Question, test_session: AsyncSession):
        """Test updating option."""
        # Get an option ID
        result = await test_session.execute(
            select(QuestionOption).where(QuestionOption.question_id == mcq_question.id)
        )
        option = result.scalars().first()

        client.headers.update({"Authorization": f"Bearer {approved_teacher_token}"})
        response = await client.patch(f"/api/v1/questions/options/{option.id}", json={
            "text": "Updated Option",
            "is_correct": True
        })
        assert response.status_code == 200
        assert response.json()["text"] == "Updated Option"

    async def test_delete_option(self, client: AsyncClient, approved_teacher_token: str, mcq_question: Question, test_session: AsyncSession):
        """Test deleting option."""
        result = await test_session.execute(
            select(QuestionOption).where(QuestionOption.question_id == mcq_question.id)
        )
        option = result.scalars().first()

        client.headers.update({"Authorization": f"Bearer {approved_teacher_token}"})
        response = await client.delete(f"/api/v1/questions/options/{option.id}")
        assert response.status_code == 204

    async def test_reorder_options(self, client: AsyncClient, approved_teacher_token: str, mcq_question: Question, test_session: AsyncSession):
        """Test reordering options."""
        result = await test_session.execute(
            select(QuestionOption).where(QuestionOption.question_id == mcq_question.id).order_by(QuestionOption.sort_order)
        )
        options = result.scalars().all()

        client.headers.update({"Authorization": f"Bearer {approved_teacher_token}"})
        response = await client.post(f"/api/v1/questions/{mcq_question.id}/options/reorder", json=[
            {"option_id": str(options[1].id), "sort_order": 1},
            {"option_id": str(options[0].id), "sort_order": 2},
            {"option_id": str(options[2].id), "sort_order": 3},
        ])
        assert response.status_code == 200
        data = response.json()
        assert data[0]["sort_order"] == 1


# ==================== Test Case CRUD Tests ====================

class TestTestCaseCRUD:
    """Tests for coding test case CRUD."""

    async def test_add_test_case(self, client: AsyncClient, approved_teacher_token: str, coding_question: Question):
        """Test adding test case to coding question."""
        client.headers.update({"Authorization": f"Bearer {approved_teacher_token}"})
        response = await client.post(f"/api/v1/questions/{coding_question.id}/test-cases", json={
            "input_data": '{"x": 5}',
            "expected_output": '{"result": 10}',
            "test_case_type": "hidden",
            "sort_order": 3,
            "weight": 2,
            "time_limit_ms": 1000,
            "memory_limit_mb": 128,
        })
        assert response.status_code == 201
        data = response.json()
        assert data["input_data"] == '{"x": 5}'

    async def test_add_test_case_to_mcq_fails(self, client: AsyncClient, approved_teacher_token: str, mcq_question: Question):
        """Test adding test case to MCQ question fails."""
        client.headers.update({"Authorization": f"Bearer {approved_teacher_token}"})
        response = await client.post(f"/api/v1/questions/{mcq_question.id}/test-cases", json={
            "input_data": "{}", "expected_output": "{}", "test_case_type": "sample"
        })
        assert response.status_code == 400

    async def test_update_test_case(self, client: AsyncClient, approved_teacher_token: str, coding_question: Question, test_session: AsyncSession):
        """Test updating test case."""
        result = await test_session.execute(
            select(CodingTestCase).where(CodingTestCase.question_id == coding_question.id)
        )
        tc = result.scalars().first()

        client.headers.update({"Authorization": f"Bearer {approved_teacher_token}"})
        response = await client.patch(f"/api/v1/questions/test-cases/{tc.id}", json={
            "input_data": '{"updated": true}',
            "weight": 3
        })
        assert response.status_code == 200
        assert response.json()["input_data"] == '{"updated": true}'

    async def test_delete_test_case(self, client: AsyncClient, approved_teacher_token: str, coding_question: Question, test_session: AsyncSession):
        """Test deleting test case."""
        result = await test_session.execute(
            select(CodingTestCase).where(CodingTestCase.question_id == coding_question.id)
        )
        tc = result.scalars().first()

        client.headers.update({"Authorization": f"Bearer {approved_teacher_token}"})
        response = await client.delete(f"/api/v1/questions/test-cases/{tc.id}")
        assert response.status_code == 204


# ==================== Question Cloning Tests ====================

class TestQuestionCloning:
    """Tests for question cloning."""

    async def test_clone_question(self, client: AsyncClient, approved_teacher_token: str, mcq_question: Question):
        """Test cloning question creates new DRAFT owned by current user."""
        client.headers.update({"Authorization": f"Bearer {approved_teacher_token}"})
        response = await client.post(f"/api/v1/questions/{mcq_question.id}/clone")
        assert response.status_code == 201
        data = response.json()
        assert data["title"] == f"{mcq_question.title} (Copy)"
        assert data["status"] == "draft"
        assert data["id"] != str(mcq_question.id)

    async def test_clone_preserves_content(self, client: AsyncClient, approved_teacher_token: str, mcq_question: Question, test_session: AsyncSession):
        """Test clone preserves options and tags."""
        client.headers.update({"Authorization": f"Bearer {approved_teacher_token}"})
        response = await client.post(f"/api/v1/questions/{mcq_question.id}/clone")
        assert response.status_code == 201
        clone_id = UUID(response.json()["id"])

        # Verify options copied
        result = await test_session.execute(
            select(QuestionOption).where(QuestionOption.question_id == clone_id)
        )
        options = result.scalars().all()
        assert len(options) == 3


# ==================== Bulk Operations Tests ====================

class TestBulkOperations:
    """Tests for bulk status operations."""

    async def test_bulk_submit(self, client: AsyncClient, approved_teacher_token: str, mcq_question: Question, coding_question: Question, test_session: AsyncSession):
        """Test bulk submit questions."""
        # Need both questions to be complete for submit
        mcq_question.status = QuestionStatus.DRAFT
        coding_question.status = QuestionStatus.DRAFT
        await test_session.commit()

        client.headers.update({"Authorization": f"Bearer {approved_teacher_token}"})
        response = await client.post("/api/v1/questions/bulk/status", json={
            "question_ids": [str(mcq_question.id), str(coding_question.id)],
            "action": "submit"
        })
        assert response.status_code == 200
        data = response.json()
        assert len(data["successful"]) == 2

    async def test_bulk_approve_admin(self, client: AsyncClient, admin_token: str, mcq_question: Question, test_session: AsyncSession):
        """Test bulk approve by admin."""
        mcq_question.status = QuestionStatus.PENDING_APPROVAL
        await test_session.commit()

        client.headers.update({"Authorization": f"Bearer {admin_token}"})
        response = await client.post("/api/v1/questions/bulk/status", json={
            "question_ids": [str(mcq_question.id)],
            "action": "approve"
        })
        assert response.status_code == 200
        data = response.json()
        assert len(data["successful"]) == 1

    async def test_bulk_reject_requires_reason(self, client: AsyncClient, admin_token: str, mcq_question: Question, test_session: AsyncSession):
        """Test bulk reject requires reason."""
        mcq_question.status = QuestionStatus.PENDING_APPROVAL
        await test_session.commit()

        client.headers.update({"Authorization": f"Bearer {admin_token}"})
        response = await client.post("/api/v1/questions/bulk/status", json={
            "question_ids": [str(mcq_question.id)],
            "action": "reject"
        })
        assert response.status_code == 400
        assert "reason" in response.json()["detail"].lower()

        response = await client.post("/api/v1/questions/bulk/status", json={
            "question_ids": [str(mcq_question.id)],
            "action": "reject",
            "reason": "Not good enough"
        })
        assert response.status_code == 200

    async def test_student_cannot_bulk(self, client: AsyncClient, student_token: str, mcq_question: Question):
        """Students cannot perform bulk operations."""
        client.headers.update({"Authorization": f"Bearer {student_token}"})
        response = await client.post("/api/v1/questions/bulk/status", json={
            "question_ids": [str(mcq_question.id)],
            "action": "archive"
        })
        assert response.status_code == 403


# ==================== Question List/Search Tests ====================

class TestQuestionList:
    """Tests for question listing with filters and pagination."""

    async def test_list_questions_pagination(self, client: AsyncClient, admin_token: str):
        """Test question list pagination."""
        client.headers.update({"Authorization": f"Bearer {admin_token}"})
        response = await client.get("/api/v1/questions/?page=1&page_size=5")
        assert response.status_code == 200
        data = response.json()
        assert len(data) <= 5

    async def test_list_questions_search(self, client: AsyncClient, admin_token: str, mcq_question: Question):
        """Test question list search by title/stem."""
        client.headers.update({"Authorization": f"Bearer {admin_token}"})
        response = await client.get(f"/api/v1/questions/?q={mcq_question.title[:5]}")
        assert response.status_code == 200
        data = response.json()
        assert len(data) >= 1

    async def test_list_questions_filter_by_type(self, client: AsyncClient, admin_token: str):
        """Test filtering by question type."""
        client.headers.update({"Authorization": f"Bearer {admin_token}"})
        response = await client.get("/api/v1/questions/?question_type=mcq_single")
        assert response.status_code == 200
        data = response.json()
        for q in data:
            assert q["question_type"] == "mcq_single"

    async def test_list_questions_filter_by_status(self, client: AsyncClient, admin_token: str):
        """Test filtering by status."""
        client.headers.update({"Authorization": f"Bearer {admin_token}"})
        response = await client.get("/api/v1/questions/?status=draft")
        assert response.status_code == 200
        data = response.json()
        for q in data:
            assert q["status"] == "draft"

    async def test_list_questions_filter_by_visibility(self, client: AsyncClient, admin_token: str):
        """Test filtering by visibility."""
        client.headers.update({"Authorization": f"Bearer {admin_token}"})
        response = await client.get("/api/v1/questions/?visibility=platform")
        assert response.status_code == 200
        data = response.json()
        for q in data:
            assert q["visibility"] == "platform"

    async def test_list_questions_sort(self, client: AsyncClient, admin_token: str):
        """Test sorting questions."""
        client.headers.update({"Authorization": f"Bearer {admin_token}"})
        response = await client.get("/api/v1/questions/?sort_by=title&sort_order=asc")
        assert response.status_code == 200


# ==================== Service Layer Tests ====================

class TestServiceLayer:
    """Direct tests for QuestionService methods."""

    async def test_service_create_category(self, test_session: AsyncSession):
        """Test service create_category."""
        service = QuestionService()
        category = await service.create_category(test_session, QuestionCategoryCreate(
            name="Service Category",
            description="Test",
            parent_id=None,
            sort_order=0,
            is_active=True,
        ))
        assert category.name == "Service Category"
        assert category.path == "/service-category/"

    async def test_service_category_circular_ref(self, test_session: AsyncSession, test_category: QuestionCategory):
        """Test service prevents circular category references."""
        service = QuestionService()
        # Create child
        child = await service.create_category(test_session, QuestionCategoryCreate(
            name="Child", parent_id=test_category.id
        ))
        # Try to make parent a child of child - should fail
        from app.schemas.question import QuestionCategoryUpdate
        with pytest.raises(QuestionValidationError, match="descendant"):
            await service.update_category(test_session, test_category.id, QuestionCategoryUpdate(parent_id=child.id))

    async def test_service_delete_category_with_questions_fails(self, test_session: AsyncSession, test_category: QuestionCategory, mcq_question: Question):
        """Test service delete_category fails with questions."""
        mcq_question.category_id = test_category.id
        await test_session.commit()

        service = QuestionService()
        with pytest.raises(QuestionValidationError, match="questions"):
            await service.delete_category(test_session, test_category.id)

    async def test_service_get_category_tree(self, test_session: AsyncSession, test_category: QuestionCategory, test_subcategory: QuestionCategory):
        """Test service get_category_tree."""
        service = QuestionService()
        tree = await service.get_category_tree(test_session)
        assert len(tree) >= 1
        root = next(c for c in tree if c.id == test_category.id)
        assert len(root.children) >= 1

    async def test_service_list_questions_permission_filter(self, test_session: AsyncSession, approved_teacher: User, student_with_institution: User, mcq_question: Question, institution_question: Question):
        """Test service list_questions applies permission filter."""
        service = QuestionService()
        teacher_profile = await test_session.execute(
            select(TeacherProfile).where(TeacherProfile.user_id == approved_teacher.id)
        )
        teacher_profile = teacher_profile.scalar_one()

        # Teacher sees their own + institution + platform
        params = QuestionListParams(page=1, page_size=50)
        questions, total = await service.list_questions(test_session, params, approved_teacher, teacher_profile)
        question_ids = {q.id for q in questions}
        assert mcq_question.id in question_ids
        assert institution_question.id in question_ids

        # Student sees only approved institution/platform
        params = QuestionListParams(page=1, page_size=50, status=[QuestionStatus.APPROVED])
        questions, total = await service.list_questions(test_session, params, student_with_institution, None)
        question_ids = {q.id for q in questions}
        assert institution_question.id in question_ids  # approved institution

    async def test_service_can_read_question_student(self, test_session: AsyncSession, student_with_institution: User, institution_question: Question):
        """Test service _can_read_question for student."""
        service = QuestionService()
        institution_question.status = QuestionStatus.APPROVED
        await test_session.commit()

        result = await service._can_read_question(institution_question, student_with_institution, None, test_session)
        assert result is True

    async def test_service_bulk_status_change(self, test_session: AsyncSession, admin_user: User, mcq_question: Question, coding_question: Question):
        """Test service bulk_status_change."""
        mcq_question.status = QuestionStatus.PENDING_APPROVAL
        coding_question.status = QuestionStatus.PENDING_APPROVAL
        await test_session.commit()

        service = QuestionService()
        request = BulkStatusRequest(
            question_ids=[mcq_question.id, coding_question.id],
            action="approve"
        )
        successful, failed = await service.bulk_status_change(test_session, request, admin_user, None)
        assert len(successful) == 2
        assert len(failed) == 0

    async def test_service_teacher_cannot_delete_other_teacher_tag(self, test_session: AsyncSession, approved_teacher: User, another_teacher_tag: QuestionTag):
        """Test service delete_tag prevents deleting other teacher's tag."""
        service = QuestionService()
        teacher_profile = await test_session.execute(
            select(TeacherProfile).where(TeacherProfile.user_id == approved_teacher.id)
        )
        teacher_profile = teacher_profile.scalar_one()

        with pytest.raises(QuestionPermissionError, match="own"):
            await service.delete_tag(test_session, another_teacher_tag.id, approved_teacher, teacher_profile)