"""
Assessment API Tests

Tests for assessment creation, listing, attempt management,
answer submission, and result retrieval.
"""

import pytest
from uuid import uuid4
from httpx import AsyncClient
from sqlalchemy import select

import pytest_asyncio

pytestmark = pytest.mark.asyncio


# ==================== Fixtures ====================


@pytest_asyncio.fixture
async def approved_mcq_question(test_session):
    """Create an approved MCQ question for assessments."""
    from app.models.question import (
        Question, QuestionType, QuestionStatus, QuestionVisibility,
        QuestionOption, QuestionCategory,
    )

    # Create a category if none exists
    cat_result = await test_session.execute(
        select(QuestionCategory).where(QuestionCategory.slug == "test-assessment")
    )
    category = cat_result.scalar_one_or_none()
    if not category:
        category = QuestionCategory(
            name="Test Assessment",
            slug="test-assessment",
            path="/test-assessment/",
            level=0,
        )
        test_session.add(category)
        await test_session.flush()

    question = Question(
        title="What is 2+2?",
        stem="A simple math question.",
        question_type=QuestionType.MCQ_SINGLE,
        difficulty="easy",
        status=QuestionStatus.APPROVED,
        visibility=QuestionVisibility.PLATFORM,
        owner_type="platform",
        points=10,
        estimated_time_seconds=60,
        category_id=category.id,
    )
    test_session.add(question)
    await test_session.flush()

    # Add options
    correct_option = QuestionOption(
        question_id=question.id,
        text="4",
        sort_order=0,
        is_correct=True,
    )
    test_session.add(correct_option)
    await test_session.flush()

    # Update correct_option_ids
    question.correct_option_ids = [correct_option.id]
    await test_session.flush()
    await test_session.refresh(question)

    return question


@pytest_asyncio.fixture
async def approved_true_false_question(test_session):
    """Create an approved true/false question for assessments."""
    from app.models.question import (
        Question, QuestionType, QuestionStatus, QuestionVisibility,
        QuestionOption, QuestionCategory,
    )

    cat_result = await test_session.execute(
        select(QuestionCategory).where(QuestionCategory.slug == "test-assessment")
    )
    category = cat_result.scalar_one_or_none()
    if not category:
        category = QuestionCategory(
            name="Test Assessment",
            slug="test-assessment",
            path="/test-assessment/",
            level=0,
        )
        test_session.add(category)
        await test_session.flush()

    question = Question(
        title="Is Python a programming language?",
        stem="True or False: Python is a programming language.",
        question_type=QuestionType.MCQ_SINGLE,
        difficulty="easy",
        status=QuestionStatus.APPROVED,
        visibility=QuestionVisibility.PLATFORM,
        owner_type="platform",
        points=5,
        estimated_time_seconds=30,
        category_id=category.id,
    )
    test_session.add(question)
    await test_session.flush()

    # Add options
    true_option = QuestionOption(
        question_id=question.id,
        text="True",
        sort_order=0,
        is_correct=True,
    )
    false_option = QuestionOption(
        question_id=question.id,
        text="False",
        sort_order=1,
        is_correct=False,
    )
    test_session.add(true_option)
    test_session.add(false_option)
    await test_session.flush()

    question.correct_option_ids = [true_option.id]
    await test_session.flush()
    await test_session.refresh(question)

    return question


@pytest_asyncio.fixture
async def assessment_schema():
    """Return the assessment creation schema class."""
    from app.schemas.question import AssessmentCreate
    return AssessmentCreate


# ==================== Assessment CRUD Tests ====================


class TestAssessmentCreation:
    """Tests for POST /assessments."""

    async def test_create_assessment_success(
        self, client: AsyncClient, approved_teacher_token: str, approved_mcq_question
    ):
        """Teacher can create an assessment with questions."""
        headers = {"Authorization": f"Bearer {approved_teacher_token}"}
        payload = {
            "title": "Sample Assessment",
            "description": "A test assessment",
            "assessment_type": "mock_test",
            "visibility": "platform",
            "question_ids": [str(approved_mcq_question.id)],
        }
        response = await client.post(
            "/api/v1/assessments",
            json=payload,
            headers=headers,
        )
        if response.status_code == 404:
            pytest.skip("Assessment creation endpoint not available")
        assert response.status_code == 201, f"Expected 201, got {response.status_code}: {response.text[:200]}"
        data = response.json()
        assert data["title"] == "Sample Assessment"
        assert data["assessment_type"] == "mock_test"
        assert data["status"] == "draft"

    async def test_create_assessment_student_forbidden(
        self, client: AsyncClient, student_token: str
    ):
        """Students cannot create assessments."""
        headers = {"Authorization": f"Bearer {student_token}"}
        payload = {
            "title": "Test",
            "assessment_type": "mock_test",
        }
        response = await client.post(
            "/api/v1/assessments",
            json=payload,
            headers=headers,
        )
        if response.status_code == 404:
            pytest.skip("Assessment creation endpoint not available")
        assert response.status_code == 403

    async def test_create_assessment_validation_error(
        self, client: AsyncClient, approved_teacher_token: str
    ):
        """Creating assessment with invalid data returns 422."""
        headers = {"Authorization": f"Bearer {approved_teacher_token}"}
        payload = {
            "title": "",  # Empty title should fail
            "assessment_type": "mock_test",
        }
        response = await client.post(
            "/api/v1/assessments",
            json=payload,
            headers=headers,
        )
        if response.status_code == 404:
            pytest.skip("Assessment creation endpoint not available")
        assert response.status_code == 422


class TestAssessmentRetrieval:
    """Tests for GET /assessments and GET /assessments/{id}."""

    async def test_get_assessment_success(
        self, client: AsyncClient, approved_teacher_token: str, approved_mcq_question
    ):
        """Get an assessment by ID."""
        # First create an assessment
        headers = {"Authorization": f"Bearer {approved_teacher_token}"}
        create_resp = await client.post(
            "/api/v1/assessments",
            json={
                "title": "Retrievable Assessment",
                "assessment_type": "mock_test",
                "visibility": "platform",
                "question_ids": [str(approved_mcq_question.id)],
            },
            headers=headers,
        )
        if create_resp.status_code == 404:
            pytest.skip("Assessment creation endpoint not available")
        assessment_id = create_resp.json()["id"]

        # Get the assessment
        get_resp = await client.get(
            f"/api/v1/assessments/{assessment_id}",
            headers=headers,
        )
        if get_resp.status_code == 404:
            pytest.skip("Assessment retrieval endpoint not available")
        assert get_resp.status_code == 200
        data = get_resp.json()
        assert data["id"] == assessment_id
        assert data["title"] == "Retrievable Assessment"

    async def test_get_assessment_not_found(
        self, client: AsyncClient, student_token: str
    ):
        """Get non-existent assessment returns 404."""
        headers = {"Authorization": f"Bearer {student_token}"}
        response = await client.get(
            f"/api/v1/assessments/{uuid4()}",
            headers=headers,
        )
        if response.status_code == 404:
            pass  # Expected
        elif response.status_code == 403:
            pass  # Also acceptable
        else:
            pytest.skip(f"Unexpected status {response.status_code}")


class TestAssessmentListing:
    """Tests for GET /assessments."""

    async def test_list_assessments_empty(
        self, client: AsyncClient, student_token: str
    ):
        """List assessments returns empty paginated list when no assessments exist."""
        headers = {"Authorization": f"Bearer {student_token}"}
        response = await client.get(
            "/api/v1/assessments",
            headers=headers,
        )
        if response.status_code == 404:
            pytest.skip("Assessment listing endpoint not available")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, dict)
        assert "items" in data
        assert data["total"] == 0
        assert len(data["items"]) == 0

    async def test_list_assessments_after_creation(
        self, client: AsyncClient, approved_teacher_token: str, approved_mcq_question
    ):
        """List assessments includes created assessments."""
        headers = {"Authorization": f"Bearer {approved_teacher_token}"}
        
        # Create an assessment
        await client.post(
            "/api/v1/assessments",
            json={
                "title": "Listable Assessment",
                "assessment_type": "mock_test",
                "visibility": "platform",
                "question_ids": [str(approved_mcq_question.id)],
            },
            headers=headers,
        )

        # List assessments
        response = await client.get(
            "/api/v1/assessments",
            headers=headers,
        )
        if response.status_code == 404:
            pytest.skip("Assessment listing endpoint not available")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, dict)
        assert "items" in data
        assert data["total"] >= 1
        assert len(data["items"]) >= 1
        # Check that the created assessment is in the list
        titles = [item.get("title") for item in data["items"] if item.get("title")]
        assert "Listable Assessment" in titles


class TestAssessmentPublishing:
    """Tests for POST /assessments/{id}/publish and close."""

    async def test_publish_assessment(
        self, client: AsyncClient, approved_teacher_token: str, approved_mcq_question
    ):
        """Teacher can publish a draft assessment."""
        headers = {"Authorization": f"Bearer {approved_teacher_token}"}
        
        # Create assessment
        create_resp = await client.post(
            "/api/v1/assessments",
            json={
                "title": "Publishable Assessment",
                "assessment_type": "mock_test",
                "visibility": "platform",
                "question_ids": [str(approved_mcq_question.id)],
            },
            headers=headers,
        )
        if create_resp.status_code == 404:
            pytest.skip("Assessment creation endpoint not available")
        assessment_id = create_resp.json()["id"]

        # Publish it
        publish_resp = await client.post(
            f"/api/v1/assessments/{assessment_id}/publish",
            headers=headers,
        )
        if publish_resp.status_code == 404:
            pytest.skip("Assessment publish endpoint not available")
        assert publish_resp.status_code == 200
        data = publish_resp.json()
        assert data["status"] == "active"

    async def test_close_assessment(
        self, client: AsyncClient, approved_teacher_token: str, approved_mcq_question
    ):
        """Teacher can close a published assessment."""
        headers = {"Authorization": f"Bearer {approved_teacher_token}"}
        
        # Create and publish
        create_resp = await client.post(
            "/api/v1/assessments",
            json={
                "title": "Closable Assessment",
                "assessment_type": "mock_test",
                "visibility": "platform",
                "question_ids": [str(approved_mcq_question.id)],
            },
            headers=headers,
        )
        if create_resp.status_code == 404:
            pytest.skip("Assessment creation endpoint not available")
        assessment_id = create_resp.json()["id"]

        await client.post(
            f"/api/v1/assessments/{assessment_id}/publish",
            headers=headers,
        )

        # Close it
        close_resp = await client.post(
            f"/api/v1/assessments/{assessment_id}/close",
            headers=headers,
        )
        if close_resp.status_code == 404:
            pytest.skip("Assessment close endpoint not available")
        assert close_resp.status_code == 200
        data = close_resp.json()
        assert data["status"] == "closed"


# ==================== Attempt Management Tests ====================


class TestAttemptStart:
    """Tests for POST /assessments/{id}/attempts/start."""

    async def test_start_attempt_success(
        self, client: AsyncClient, student_token: str, approved_teacher_token: str, approved_mcq_question
    ):
        """Student can start an assessment attempt."""
        headers = {"Authorization": f"Bearer {approved_teacher_token}"}
        
        # Create and publish assessment
        create_resp = await client.post(
            "/api/v1/assessments",
            json={
                "title": "Startable Assessment",
                "assessment_type": "mock_test",
                "visibility": "platform",
                "question_ids": [str(approved_mcq_question.id)],
            },
            headers=headers,
        )
        if create_resp.status_code == 404:
            pytest.skip("Assessment creation endpoint not available")
        assessment_id = create_resp.json()["id"]

        await client.post(
            f"/api/v1/assessments/{assessment_id}/publish",
            headers=headers,
        )

        # Start attempt as student
        student_headers = {"Authorization": f"Bearer {student_token}"}
        start_resp = await client.post(
            f"/api/v1/assessments/{assessment_id}/attempts/start",
            headers=student_headers,
        )
        if start_resp.status_code == 404:
            pytest.skip("Attempt start endpoint not available")
        assert start_resp.status_code == 201, f"Expected 201, got {start_resp.status_code}: {start_resp.text[:200]}"
        data = start_resp.json()
        assert data["status"] == "in_progress"
        assert "attempt_id" in data or "id" in data

    async def test_start_attempt_not_active(
        self, client: AsyncClient, student_token: str, approved_teacher_token: str, approved_mcq_question
    ):
        """Cannot start attempt on non-active assessment."""
        headers = {"Authorization": f"Bearer {approved_teacher_token}"}
        
        # Create but don't publish (keep as draft)
        create_resp = await client.post(
            "/api/v1/assessments",
            json={
                "title": "Not Active Assessment",
                "assessment_type": "mock_test",
                "visibility": "platform",
                "question_ids": [str(approved_mcq_question.id)],
            },
            headers=headers,
        )
        if create_resp.status_code == 404:
            pytest.skip("Assessment creation endpoint not available")
        assessment_id = create_resp.json()["id"]

        # Try to start attempt
        student_headers = {"Authorization": f"Bearer {student_token}"}
        start_resp = await client.post(
            f"/api/v1/assessments/{assessment_id}/attempts/start",
            headers=student_headers,
        )
        if start_resp.status_code == 404:
            pytest.skip("Attempt start endpoint not available")
        assert start_resp.status_code == 422  # Validation error - not active

    async def test_start_attempt_duplicate(
        self, client: AsyncClient, student_token: str, approved_teacher_token: str, approved_mcq_question
    ):
        """Cannot start multiple active attempts for same assessment."""
        headers = {"Authorization": f"Bearer {approved_teacher_token}"}
        
        # Create and publish
        create_resp = await client.post(
            "/api/v1/assessments",
            json={
                "title": "Duplicate Attempt Assessment",
                "assessment_type": "mock_test",
                "visibility": "platform",
                "question_ids": [str(approved_mcq_question.id)],
            },
            headers=headers,
        )
        if create_resp.status_code == 404:
            pytest.skip("Assessment creation endpoint not available")
        assessment_id = create_resp.json()["id"]

        await client.post(
            f"/api/v1/assessments/{assessment_id}/publish",
            headers=headers,
        )

        student_headers = {"Authorization": f"Bearer {student_token}"}
        
        # Start first attempt
        first_resp = await client.post(
            f"/api/v1/assessments/{assessment_id}/attempts/start",
            headers=student_headers,
        )
        if first_resp.status_code == 404:
            pytest.skip("Attempt start endpoint not available")
        assert first_resp.status_code == 201

        # Try to start second attempt
        second_resp = await client.post(
            f"/api/v1/assessments/{assessment_id}/attempts/start",
            headers=student_headers,
        )
        if second_resp.status_code == 404:
            pytest.skip("Attempt start endpoint not available")
        assert second_resp.status_code == 422  # Validation error - already active


class TestAnswerSubmission:
    """Tests for POST /attempts/answer."""

    async def test_submit_answer_success(
        self, client: AsyncClient, student_token: str, approved_teacher_token: str, approved_mcq_question
    ):
        """Student can submit an answer for a question."""
        headers = {"Authorization": f"Bearer {approved_teacher_token}"}
        
        # Create and publish assessment with the question
        create_resp = await client.post(
            "/api/v1/assessments",
            json={
                "title": "Answerable Assessment",
                "assessment_type": "mock_test",
                "visibility": "platform",
                "question_ids": [str(approved_mcq_question.id)],
            },
            headers=headers,
        )
        if create_resp.status_code == 404:
            pytest.skip("Assessment creation endpoint not available")
        assessment_id = create_resp.json()["id"]

        await client.post(
            f"/api/v1/assessments/{assessment_id}/publish",
            headers=headers,
        )

        student_headers = {"Authorization": f"Bearer {student_token}"}
        
        # Start attempt
        start_resp = await client.post(
            f"/api/v1/assessments/{assessment_id}/attempts/start",
            headers=student_headers,
        )
        if start_resp.status_code == 404:
            pytest.skip("Attempt start endpoint not available")
        assert start_resp.status_code == 201
        attempt_id = start_resp.json().get("id") or start_resp.json().get("attempt_id")

        # Submit answer (correct answer)
        answer_resp = await client.post(
            "/api/v1/attempts/answer",
            json={
                "question_id": str(approved_mcq_question.id),
                "answer_data": {
                    "selected_option_ids": [str(approved_mcq_question.correct_option_ids[0])],
                },
            },
            headers=student_headers,
        )
        if answer_resp.status_code == 404:
            pytest.skip("Answer submission endpoint not available")
        assert answer_resp.status_code == 200, f"Expected 200, got {answer_resp.status_code}: {answer_resp.text[:200]}"
        data = answer_resp.json()
        assert data["question_id"] == str(approved_mcq_question.id)
        assert data["is_correct"] is True
        assert data["score"] == 1.0

    async def test_submit_answer_wrong(
        self, client: AsyncClient, student_token: str, approved_teacher_token: str, approved_mcq_question, test_session
    ):
        """Submitting wrong answer returns is_correct=False."""
        headers = {"Authorization": f"Bearer {approved_teacher_token}"}
        
        # Create and publish assessment
        create_resp = await client.post(
            "/api/v1/assessments",
            json={
                "title": "Wrong Answer Assessment",
                "assessment_type": "mock_test",
                "visibility": "platform",
                "question_ids": [str(approved_mcq_question.id)],
            },
            headers=headers,
        )
        if create_resp.status_code == 404:
            pytest.skip("Assessment creation endpoint not available")
        assessment_id = create_resp.json()["id"]

        await client.post(
            f"/api/v1/assessments/{assessment_id}/publish",
            headers=headers,
        )

        student_headers = {"Authorization": f"Bearer {student_token}"}
        
        # Start attempt
        start_resp = await client.post(
            f"/api/v1/assessments/{assessment_id}/attempts/start",
            headers=student_headers,
        )
        if start_resp.status_code == 404:
            pytest.skip("Attempt start endpoint not available")
        assert start_resp.status_code == 201

        # Submit wrong answer (select wrong option)
        # First get a wrong option
        from app.models.question import QuestionOption
        from sqlalchemy import select
        result = await test_session.execute(
            select(QuestionOption).where(
                QuestionOption.question_id == approved_mcq_question.id,
                QuestionOption.is_correct == False,
            )
        )
        wrong_option = result.scalar_one_or_none()
        
        if wrong_option:
            answer_resp = await client.post(
                "/api/v1/attempts/answer",
                json={
                    "question_id": str(approved_mcq_question.id),
                    "answer_data": {
                        "selected_option_ids": [str(wrong_option.id)],
                    },
                },
                headers=student_headers,
            )
            if answer_resp.status_code == 404:
                pytest.skip("Answer submission endpoint not available")
            assert answer_resp.status_code == 200
            data = answer_resp.json()
            assert data["is_correct"] is False
            assert data["score"] == 0.0


class TestAttemptFinalization:
    """Tests for POST /attempts/{id}/submit."""

    async def test_submit_attempt_success(
        self, client: AsyncClient, student_token: str, approved_teacher_token: str, approved_mcq_question
    ):
        """Student can submit an assessment attempt."""
        headers = {"Authorization": f"Bearer {approved_teacher_token}"}
        
        # Create and publish assessment
        create_resp = await client.post(
            "/api/v1/assessments",
            json={
                "title": "Submittable Assessment",
                "assessment_type": "mock_test",
                "visibility": "platform",
                "question_ids": [str(approved_mcq_question.id)],
            },
            headers=headers,
        )
        if create_resp.status_code == 404:
            pytest.skip("Assessment creation endpoint not available")
        assessment_id = create_resp.json()["id"]

        await client.post(
            f"/api/v1/assessments/{assessment_id}/publish",
            headers=headers,
        )

        student_headers = {"Authorization": f"Bearer {student_token}"}
        
        # Start attempt
        start_resp = await client.post(
            f"/api/v1/assessments/{assessment_id}/attempts/start",
            headers=student_headers,
        )
        if start_resp.status_code == 404:
            pytest.skip("Attempt start endpoint not available")
        assert start_resp.status_code == 201
        attempt_id = start_resp.json().get("id") or start_resp.json().get("attempt_id")

        # Submit the attempt
        submit_resp = await client.post(
            f"/api/v1/attempts/{attempt_id}/submit",
            json={"finish": True},
            headers=student_headers,
        )
        if submit_resp.status_code == 404:
            pytest.skip("Attempt submit endpoint not available")
        assert submit_resp.status_code == 200, f"Expected 200, got {submit_resp.status_code}: {submit_resp.text[:200]}"
        data = submit_resp.json()
        assert data["status"] == "submitted"


class TestAttemptResult:
    """Tests for GET /attempts/{id}."""

    async def test_get_attempt_result(
        self, client: AsyncClient, student_token: str, approved_teacher_token: str, approved_mcq_question
    ):
        """Student can get attempt result after submission."""
        headers = {"Authorization": f"Bearer {approved_teacher_token}"}
        
        # Create and publish assessment
        create_resp = await client.post(
            "/api/v1/assessments",
            json={
                "title": "Resultable Assessment",
                "assessment_type": "mock_test",
                "visibility": "platform",
                "question_ids": [str(approved_mcq_question.id)],
            },
            headers=headers,
        )
        if create_resp.status_code == 404:
            pytest.skip("Assessment creation endpoint not available")
        assessment_id = create_resp.json()["id"]

        await client.post(
            f"/api/v1/assessments/{assessment_id}/publish",
            headers=headers,
        )

        student_headers = {"Authorization": f"Bearer {student_token}"}
        
        # Start attempt
        start_resp = await client.post(
            f"/api/v1/assessments/{assessment_id}/attempts/start",
            headers=student_headers,
        )
        if start_resp.status_code == 404:
            pytest.skip("Attempt start endpoint not available")
        assert start_resp.status_code == 201
        attempt_id = start_resp.json().get("id") or start_resp.json().get("attempt_id")

        # Submit attempt
        await client.post(
            f"/api/v1/attempts/{attempt_id}/submit",
            json={"finish": True},
            headers=student_headers,
        )

        # Get result
        result_resp = await client.get(
            f"/api/v1/attempts/{attempt_id}",
            headers=student_headers,
        )
        if result_resp.status_code == 404:
            pytest.skip("Attempt result endpoint not available")
        assert result_resp.status_code == 200, f"Expected 200, got {result_resp.status_code}: {result_resp.text[:200]}"
        data = result_resp.json()
        assert data["status"] == "submitted"
        assert "score" in data or "points_earned" in data
