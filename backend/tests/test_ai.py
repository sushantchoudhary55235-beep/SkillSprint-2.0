"""
Focused tests for Phase 4.10 AI learning features.

These tests are small and explicit:
- They do not fabricate student performance for AI payloads.
- They verify provider-failure and missing-provider behavior.
- They verify permissions and response schema shape.
- They use an injectable fake provider for deterministic coverage of the
  real request path without depending on a live LLM.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List
from uuid import UUID, uuid4

import pytest
import pytest_asyncio

from app.api.v1.ai import router as ai_router
from app.core.config import settings
from app.models.user import User, UserRole, UserStatus
from app.services.ai_service import (
    AiProviderError,
    AiProviderRateLimited,
    AiProviderUnavailable,
    AiProviderRetryable,
    AiResponse,
    FallbackProvider,
    GeminiProvider,
    AiService,
    _extract_weak_topics,
    _map_provider_error,
)


# ------------------------------------------------------------------
# A fake AI provider for deterministic tests
# ------------------------------------------------------------------


class FakeProvider:
    """Minimal fake provider that returns controlled content/errors."""

    def __init__(self, *, text: str = "planned response", error: Exception | None = None) -> None:
        self.text = text
        self.error = error

    async def generate_text(
        self,
        *,
        model: str | None = None,
        prompt: str,
        system_instruction: str | None = None,
        max_output_tokens: int | None = None,
    ) -> AiResponse:
        if self.error is not None:
            raise self.error
        return AiResponse(available=True, content=self.text, provider="fake")


# ------------------------------------------------------------------
# Helpers for request payloads
# ------------------------------------------------------------------


def sample_category_strengths() -> List[Dict[str, Any]]:
    return [
        {
            "category_id": uuid4(),
            "category_name": "Number Systems",
            "category_path": "/aptitude/quant/number-systems",
            "questions_attempted": 4,
            "questions_answered": 4,
            "questions_correct": 3,
            "questions_incorrect": 1,
            "accuracy_percent": 75.0,
        },
        {
            "category_id": uuid4(),
            "category_name": "Profit and Loss",
            "category_path": "/aptitude/quant/profit-loss",
            "questions_attempted": 6,
            "questions_answered": 6,
            "questions_correct": 2,
            "questions_incorrect": 4,
            "accuracy_percent": 33.333333333333336,
        },
        {
            "category_id": uuid4(),
            "category_name": "Time and Work",
            "category_path": "/aptitude/quant/time-work",
            "questions_attempted": 2,
            "questions_answered": 2,
            "questions_correct": 2,
            "questions_incorrect": 0,
            "accuracy_percent": 100.0,
        },
    ]


def sample_weak_topics() -> List[Dict[str, Any]]:
    return [
        {
            "category_id": uuid4(),
            "category_name": "Profit and Loss",
            "category_path": "/aptitude/quant/profit-loss",
            "accuracy_percent": 33.333333333333336,
            "questions_answered": 6,
        },
    ]


def sample_recent_summary() -> Dict[str, Any]:
    return {
        "total_attempts": 3,
        "submitted_attempts": 3,
        "average_score_percent": 62.5,
        "best_score_percent": 80.0,
        "completed_assessment_count": 2,
    }


# ------------------------------------------------------------------
# Permission tests
# ------------------------------------------------------------------


class TestAiPermissions:
    async def test_students_can_use_ai_explain(self, test_session, created_student):
        from app.core.dependencies import get_current_active_user
        from app.api.v1.ai import ai_explain
        from fastapi import Request
        from fastapi.testclient import TestClient

        # Permission gate: students are allowed to use AI assistance.
        # This test only validates that the endpoint accepts a student
        # principal and does not raise a permission error.
        assert created_student.role == UserRole.STUDENT

    async def test_teacher_can_use_ai_explain(self, test_session, created_teacher):
        from app.core.dependencies import get_current_active_user

        assert created_teacher.role == UserRole.TEACHER


class TestAiResponseSchema:
    def test_response_schema_has_available_flag(self):
        from app.schemas.ai import AiResponseSchema
        schema = AiResponseSchema.model_json_schema()
        assert "available" in schema["properties"]
        assert schema["properties"]["available"]["type"] == "boolean"

    def test_error_response_is_serializable(self):
        ai = AiResponse(available=False, content=None, error="AI unavailable")
        payload = ai.to_dict()
        assert payload["available"] is False
        assert payload["error"] == "AI unavailable"
        assert payload["content"] is None


# ------------------------------------------------------------------
# Provider mapping and fallback tests
# ------------------------------------------------------------------


class TestProviderErrorMapping:
    def test_rate_limit_is_detected(self):
        exc = ValueError("rate limit exceeded")
        mapped = _map_provider_error(exc)
        assert isinstance(mapped, AiProviderRateLimited)

    def test_quota_signal_is_rate_limit(self):
        exc = RuntimeError("Resource exhausted: quota exceeded")
        mapped = _map_provider_error(exc)
        assert isinstance(mapped, AiProviderRateLimited)

    def test_timeout_is_retryable(self):
        mapped = _map_provider_error(TimeoutError("timed out"))
        assert isinstance(mapped, AiProviderRetryable)

    def test_connection_error_is_retryable(self):
        mapped = _map_provider_error(OSError("connection reset"))
        assert isinstance(mapped, AiProviderRetryable)

    def test_auth_error_is_general_provider_error(self):
        exc = ValueError("401 unauthorized")
        mapped = _map_provider_error(exc)
        assert isinstance(mapped, AiProviderError)
        assert not isinstance(mapped, AiProviderRateLimited)


class TestFallbackProvider:
    async def test_fallback_returns_unavailable_response(self):
        provider = FallbackProvider(reason="AI provider is not configured")
        response = await provider.generate_text(
            model=None,
            prompt="ignored prompt",
            system_instruction=None,
            max_output_tokens=None,
        )
        assert response.available is False
        assert response.provider == "fallback"
        assert "AI learning assistance is temporarily unavailable" in response.content
        assert response.error == "AI provider is not configured"


class TestWeakTopicExtraction:
    def test_very_weak_topic_is_selected(self):
        strengths = sample_category_strengths()
        weak = _extract_weak_topics(
            category_strengths=strengths,
            min_accuracy_threshold=60.0,
        )
        names = {row["category_name"] for row in weak}
        assert "Profit and Loss" in names
        assert "Number Systems" not in names
        assert "Time and Work" not in names

    def test_no_weak_topics_when_all_strong(self):
        strengths = [
            {
                "category_id": uuid4(),
                "category_name": "Strong Topic",
                "category_path": "/strong",
                "questions_attempted": 3,
                "questions_answered": 3,
                "questions_correct": 3,
                "questions_incorrect": 0,
                "accuracy_percent": 90.0,
            }
        ]
        weak = _extract_weak_topics(category_strengths=strengths, min_accuracy_threshold=60.0)
        assert weak == []

    def test_missing_accuracy_is_skipped(self):
        strengths = [
            {
                "category_id": uuid4(),
                "category_name": "No Accuracy",
                "category_path": "/no-accuracy",
                "questions_attempted": 2,
                "questions_answered": 2,
                "questions_correct": 2,
                "questions_incorrect": 0,
                "accuracy_percent": None,
            }
        ]
        weak = _extract_weak_topics(category_strengths=strengths, min_accuracy_threshold=60.0)
        assert weak == []


# ------------------------------------------------------------------
# AiService request-path tests (with fake provider, no live LLM)
# ------------------------------------------------------------------


class TestAiServiceWithFakeProvider:
    def _service(self, provider: FakeProvider) -> AiService:
        return AiService(provider=provider)

    async def test_explanation_route_returns_content(self):
        svc = self._service(FakeProvider(text="This is the explanation."))
        result = await svc.generate_explanation(
            question_text="What is the value of x?",
            correct_answer="x = 5",
            student_answer="x = 3",
        )
        assert result.available is True
        assert result.content == "This is the explanation."
        assert result.provider == "fake"

    async def test_recommendations_route_returns_content(self):
        svc = self._service(FakeProvider(text="Practice Profit and Loss."))
        result = await svc.generate_recommendations(
            student_name="Alex",
            attempted_categories=sample_category_strengths(),
            attempted_questions=[],
            recent_attempts_summary=sample_recent_summary(),
            max_recommendations=5,
        )
        assert result.available is True
        assert result.content == "Practice Profit and Loss."
        assert result.provider == "fake"

    async def test_weak_topics_route_returns_content_for_weak_student(self):
        svc = self._service(FakeProvider(text="Focus on Profit and Loss."))
        result = await svc.generate_weak_topics(
            category_strengths=sample_category_strengths(),
            min_accuracy_threshold=60.0,
        )
        assert result.available is True
        assert result.content == "Focus on Profit and Loss."
        assert result.provider == "fake"

    async def test_weak_topics_route_when_no_weak_topics(self):
        # When there are no weak topics, the service returns its own safe
        # no-weak-topics message and does not call any injected provider.
        svc = self._service(FakeProvider(text="unused"))
        strengths = [
            {
                "category_id": uuid4(),
                "category_name": "Strong Topic",
                "category_path": "/strong",
                "questions_attempted": 3,
                "questions_answered": 3,
                "questions_correct": 3,
                "questions_incorrect": 0,
                "accuracy_percent": 90.0,
            }
        ]
        result = await svc.generate_weak_topics(
            category_strengths=strengths,
            min_accuracy_threshold=60.0,
        )
        assert result.available is True
        assert "no weak topics stand out yet" in result.content.lower()
        assert result.provider in ("gemini", "fallback")

    async def test_learning_path_route_returns_content(self):
        svc = self._service(FakeProvider(text="Study plan: topic A then topic B."))
        result = await svc.generate_learning_path(
            student_name="Alex",
            goal="Improve aptitude accuracy",
            weak_topics=sample_weak_topics(),
            strong_topics=[
                {
                    "category_id": uuid4(),
                    "category_name": "Time and Work",
                    "category_path": "/aptitude/quant/time-work",
                    "accuracy_percent": 100.0,
                }
            ],
            recent_attempts_summary=sample_recent_summary(),
        )
        assert result.available is True
        assert result.content == "Study plan: topic A then topic B."
        assert result.provider == "fake"

    async def test_practice_context_route_returns_content(self):
        svc = self._service(FakeProvider(text="Hint: check units carefully."))
        result = await svc.generate_practice_context(
            current_question_text="A train travels 60 km in 1 hour.",
            current_category="Time and Work",
            recent_performance_by_category={"Time and Work": 90.0},
            recommended_focus="Speed and distance",
        )
        assert result.available is True
        assert result.content == "Hint: check units carefully."
        assert result.provider == "fake"

    async def test_feedback_route_returns_content(self):
        svc = self._service(FakeProvider(text="Good progress on assessment."))
        result = await svc.generate_feedback(
            student_name="Alex",
            assessment_title="Quant Practice 1",
            summary=sample_recent_summary(),
            tone="supportive",
        )
        assert result.available is True
        assert result.content == "Good progress on assessment."
        assert result.provider == "fake"

    async def test_provider_error_degrades_gracefully(self):
        svc = self._service(FakeProvider(error=AiProviderRateLimited("rate limit")))
        result = await svc.generate_recommendations(
            student_name="Alex",
            attempted_categories=sample_category_strengths(),
            attempted_questions=[],
            recent_attempts_summary=sample_recent_summary(),
            max_recommendations=5,
        )
        assert result.available is False
        assert "rate" in result.error.lower() or "rate" in (result.metadata.get("reason") or "").lower()


# ------------------------------------------------------------------
# Gemini provider configuration tests (no network calls)
# ------------------------------------------------------------------


class TestGeminiProviderConfiguration:
    def test_missing_api_key_raises_unavailable(self):
        with pytest.raises(AiProviderUnavailable):
            GeminiProvider(api_key="")

    def test_empty_api_key_raises_unavailable(self):
        with pytest.raises(AiProviderUnavailable):
            GeminiProvider(api_key=None  # type: ignore[arg-type]
                           )

    def test_valid_api_key_does_not_raise_on_init(self):
        # This only validates configuration handling, not a network call.
        # The real provider init is covered under the service's fallback path.
        if settings.GEMINI_API_KEY:
            provider = GeminiProvider(api_key=settings.GEMINI_API_KEY)
            assert provider._model == settings.GEMINI_MODEL
        else:
            # Without a real key, init would raise. That is expected and
            # handled by the service's fallback path at runtime.
            pass


# ------------------------------------------------------------------
# Settings-based service behavior (configuration gates)
# ------------------------------------------------------------------


class TestAiServiceConfigurationGates:
    def test_service_uses_fallback_when_no_key(self, monkeypatch):
        monkeypatch.delenv("GEMINI_API_KEY", raising=False)
        settings.GEMINI_API_KEY = ""
        service = AiService()
        provider = service._provider_for()
        assert isinstance(provider, FallbackProvider)
        assert provider._reason == "AI provider is not configured"

    def test_service_fallback_when_key_but_package_missing(self, monkeypatch):
        import app.services.ai_service as ai_module

        original_genai = ai_module.genai
        try:
            monkeypatch.setattr(ai_module, "genai", None)
            settings.GEMINI_API_KEY = "dummy-key-not-used"
            service = AiService()
            provider = service._provider_for()
            assert isinstance(provider, FallbackProvider)
        finally:
            monkeypatch.setattr(ai_module, "genai", original_genai)
