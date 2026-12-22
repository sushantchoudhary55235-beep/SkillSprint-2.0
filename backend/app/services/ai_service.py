"""
AI Service for SkillSprint

Thin AI layer for learning workflows.

Current provider: Google Gemini, used only when Settings.GEMINI_API_KEY is
configured and the google-genai package is available.

If the provider is unavailable, misconfigured, rate-limited, or returns an
error, the service degrades gracefully and returns a structured unavailable
result instead of fabricated AI content.

This service does not invent student performance. It only summarizes and
recommends based on data already returned by existing services/models.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID

from app.core.config import settings

logger = logging.getLogger(__name__)

try:  # noqa: E402
    from google import genai
    from google.genai import types
except Exception:  # noqa: E402
    genai = None  # type: ignore[assignment]
    types = None  # type: ignore[assignment]


class AiProviderError(Exception):
    """Base exception for AI provider issues."""


class AiProviderUnavailable(AiProviderError):
    """The AI provider is not configured or not usable."""


class AiProviderRateLimited(AiProviderError):
    """The AI provider rejected the request due to rate limits."""


class AiProviderRetryable(AiProviderError):
    """The AI provider returned a transient failure."""


class AiContentError(AiProviderError):
    """The AI provider returned unusable content."""


class AiResponse:
    """Structured response wrapper for AI results.

    Every public AI endpoint returns an AiResponse so callers can tell
    whether the response is real AI content or a graceful fallback.
    """

    def __init__(
        self,
        *,
        available: bool,
        content: Optional[str] = None,
        error: Optional[str] = None,
        provider: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.available = available
        self.content = content
        self.error = error
        self.provider = provider or "gemini"
        self.metadata = metadata or {}

    def to_dict(self) -> Dict[str, Any]:
        return {
            "available": self.available,
            "content": self.content,
            "error": self.error,
            "provider": self.provider,
            "metadata": self.metadata,
        }


class AiProvider:
    """Provider interface for the AI service.

    Only one concrete provider is expected in this phase: Gemini. This
    interface exists so the service can fail over and so tests can inject
    a fake provider without inventing real student data.
    """

    async def generate_text(
        self,
        *,
        model: Optional[str] = None,
        prompt: str,
        system_instruction: Optional[str] = None,
        max_output_tokens: Optional[int] = None,
    ) -> AiResponse:
        raise NotImplementedError


class GeminiProvider(AiProvider):
    """Google Gemini provider backed by the google-genai package."""

    def __init__(self, api_key: str, model: Optional[str] = None) -> None:
        if not api_key:
            raise AiProviderUnavailable("Gemini API key is not configured")
        self._client = genai.Client(api_key=api_key)
        self._model = model or settings.GEMINI_MODEL

    async def generate_text(
        self,
        *,
        model: Optional[str] = None,
        prompt: str,
        system_instruction: Optional[str] = None,
        max_output_tokens: Optional[int] = None,
    ) -> AiResponse:
        model_name = model or self._model
        try:
            config = types.GenerateContentConfig(
                system_instruction=system_instruction,
                max_output_tokens=max_output_tokens,
            )
            response = await self._client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=config,
            )
        except Exception as exc:
            mapped = _map_provider_error(exc)
            raise mapped from exc

        if not response.text:
            raise AiContentError("Provider returned empty content")

        return AiResponse(
            available=True,
            content=response.text,
            provider="gemini",
            metadata={"model": model_name},
        )


async def _gemini_ping(api_key: str, model: Optional[str] = None) -> dict:
    """Minimal live check that the Gemini client can reach the API.

    Returns a small dict with provider metadata. Raises on any failure.
    """
    client = genai.Client(api_key=api_key)
    model_name = model or settings.GEMINI_MODEL
    response = await client.models.generate_content(
        model=model_name,
        contents="Reply with exactly the word OK.",
    )
    provider = getattr(client, "_api_endpoint", None) or getattr(client, "_base_url", None) or "<unknown>"
    return {
        "ok": bool(response.text),
        "text": (response.text or "").strip()[:100],
        "provider_endpoint": provider,
        "model": model_name,
    }




def _map_provider_error(exc: Exception) -> AiProviderError:
    """Map provider exceptions to SkillSprint AI error types."""

    message = getattr(exc, "message", "") or str(exc).lower()

    # Rate-limit and quota signals
    if any(token in message for token in ("429", "rate limit", "quota", "resource exhausted")):
        return AiProviderRateLimited(str(exc))

    # Client/auth signals that are likely not transient
    if any(token in message for token in ("400", "401", "403", "invalid", "unauthorized", "permission")):
        return AiProviderError(str(exc))

    # Timeout / connection signals
    if isinstance(exc, (TimeoutError, OSError)):
        return AiProviderRetryable(str(exc))

    return AiProviderRetryable(str(exc))


class FallbackProvider(AiProvider):
    """Deterministic fallback provider for when Gemini is unavailable.

    It does not fabricate student performance. It returns a clear,
    safe, generic learning-message template suitable for UI display.
    """

    def __init__(self, reason: str) -> None:
        self._reason = reason

    async def generate_text(
        self,
        *,
        model: Optional[str] = None,
        prompt: str,
        system_instruction: Optional[str] = None,
        max_output_tokens: Optional[int] = None,
    ) -> AiResponse:
        del model, prompt, system_instruction, max_output_tokens
        return AiResponse(
            available=False,
            content=_fallback_content(self._reason),
            error=self._reason,
            provider="fallback",
            metadata={"reason": self._reason},
        )


def _fallback_content(reason: str) -> str:
    """Safe generic fallback content for unavailable AI."""

    return (
        "AI learning assistance is temporarily unavailable. "
        "Please review your attempt results, question explanations, and "
        "category performance on the student dashboard for learning guidance."
    )


class AiService:
    """Service layer for AI-assisted learning workflows.

    Public methods return AiResponse objects. Each method summarizes or
    recommends using real data passed in by callers; it never invents
    student performance.
    """

    def __init__(self, provider: Optional[AiProvider] = None) -> None:
        self._provider = provider

    def _provider_for(self) -> AiProvider:
        """Return the active provider, falling back to a safe fallback."""

        if self._provider is not None:
            return self._provider

        if genai is None or not settings.GEMINI_API_KEY:
            return FallbackProvider(
                "AI provider is not configured"
            )

        try:
            return GeminiProvider(settings.GEMINI_API_KEY)
        except AiProviderUnavailable as exc:
            return FallbackProvider(str(exc))
        except Exception as exc:  # noqa: BLE001
            logger.exception("AI provider initialization failed")
            return FallbackProvider(f"AI provider initialization failed: {exc}")

    # ------------------------------------------------------------------
    # Learning assistance
    # ------------------------------------------------------------------

    async def generate_explanation(
        self,
        *,
        question_text: str,
        correct_answer: str,
        student_answer: Optional[str] = None,
        context: Optional[str] = None,
    ) -> AiResponse:
        """Generate a question explanation for a student."""

        provider = self._provider_for()
        system = _system_explanation()
        user_prompt = _build_explanation_prompt(
            question_text=question_text,
            correct_answer=correct_answer,
            student_answer=student_answer,
            context=context,
        )
        try:
            return await provider.generate_text(
                model=None,
                prompt=user_prompt,
                system_instruction=system,
                max_output_tokens=1024,
            )
        except AiProviderError as exc:
            return _error_response(
                AiResponse(available=False, error=str(exc)), exc
            )

    async def generate_feedback(
        self,
        *,
        student_name: str,
        assessment_title: str,
        summary: Dict[str, Any],
        tone: str = "supportive",
    ) -> AiResponse:
        """Generate personalized post-assessment feedback for a student."""

        provider = self._provider_for()
        system = _system_feedback()
        user_prompt = _build_feedback_prompt(
            student_name=student_name,
            assessment_title=assessment_title,
            summary=summary,
            tone=tone,
        )
        try:
            return await provider.generate_text(
                model=None,
                prompt=user_prompt,
                system_instruction=system,
                max_output_tokens=1024,
            )
        except AiProviderError as exc:
            return _error_response(
                AiResponse(available=False, error=str(exc)), exc
            )

    async def generate_recommendations(
        self,
        *,
        student_name: str,
        attempted_categories: List[Dict[str, Any]],
        attempted_questions: List[Dict[str, Any]],
        recent_attempts_summary: Dict[str, Any],
        max_recommendations: int = 5,
    ) -> AiResponse:
        """Personalized learning recommendations from real performance data."""

        provider = self._provider_for()
        system = _system_recommendations()
        user_prompt = _build_recommendations_prompt(
            student_name=student_name,
            attempted_categories=attempted_categories,
            attempted_questions=attempted_questions,
            recent_attempts_summary=recent_attempts_summary,
            max_recommendations=max_recommendations,
        )
        try:
            return await provider.generate_text(
                model=None,
                prompt=user_prompt,
                system_instruction=system,
                max_output_tokens=2048,
            )
        except AiProviderError as exc:
            return _error_response(
                AiResponse(available=False, error=str(exc)), exc
            )

    async def generate_weak_topics(
        self,
        *,
        category_strengths: List[Dict[str, Any]],
        min_accuracy_threshold: float = 60.0,
    ) -> AiResponse:
        """Identify weak topics from actual category performance."""

        provider = self._provider_for()

        weak = _extract_weak_topics(
            category_strengths=category_strengths,
            min_accuracy_threshold=min_accuracy_threshold,
        )

        if not weak:
            return AiResponse(
                available=True,
                content="Based on your recent performance, no weak topics stand out yet. Keep practicing consistently across categories.",
                provider="gemini" if genai else "fallback",
                metadata={"weak_topics": []},
            )

        system = _system_weak_topics()
        user_prompt = _build_weak_topics_prompt(
            weak_topics=weak,
            category_strengths=category_strengths,
        )
        try:
            return await provider.generate_text(
                model=None,
                prompt=user_prompt,
                system_instruction=system,
                max_output_tokens=1024,
            )
        except AiProviderError as exc:
            return _error_response(
                AiResponse(available=False, error=str(exc)), exc
            )

    async def generate_learning_path(
        self,
        *,
        student_name: str,
        goal: str,
        weak_topics: List[Dict[str, Any]],
        strong_topics: List[Dict[str, Any]],
        recent_attempts_summary: Dict[str, Any],
    ) -> AiResponse:
        """Personalized learning path from real strengths and gaps."""

        provider = self._provider_for()
        system = _system_learning_path()
        user_prompt = _build_learning_path_prompt(
            student_name=student_name,
            goal=goal,
            weak_topics=weak_topics,
            strong_topics=strong_topics,
            recent_attempts_summary=recent_attempts_summary,
        )
        try:
            return await provider.generate_text(
                model=None,
                prompt=user_prompt,
                system_instruction=system,
                max_output_tokens=2048,
            )
        except AiProviderError as exc:
            return _error_response(
                AiResponse(available=False, error=str(exc)), exc
            )

    async def generate_practice_context(
        self,
        *,
        current_question_text: str,
        current_category: Optional[str],
        recent_performance_by_category: Dict[str, Any],
        recommended_focus: Optional[str],
    ) -> AiResponse:
        """Context-aware practice recommendation for the current question."""

        provider = self._provider_for()
        system = _system_practice_context()
        user_prompt = _build_practice_context_prompt(
            current_question_text=current_question_text,
            current_category=current_category,
            recent_performance_by_category=recent_performance_by_category,
            recommended_focus=recommended_focus,
        )
        try:
            return await provider.generate_text(
                model=None,
                prompt=user_prompt,
                system_instruction=system,
                max_output_tokens=1024,
            )
        except AiProviderError as exc:
            return _error_response(
                AiResponse(available=False, error=str(exc)), exc
            )

    async def generate_quiz_questions(
        self,
        *,
        topic: Optional[str] = None,
        difficulty: Optional[str] = None,
        question_count: int = 5,
        category_strengths: Optional[List[Dict[str, Any]]] = None,
        student_name: Optional[str] = None,
    ) -> AiResponse:
        """Generate AI quiz questions for a student.

        Returns a structured quiz payload as AI content string. The payload
        is a JSON text that the frontend parses into question objects.
        """

        provider = self._provider_for()
        system = _system_quiz()
        user_prompt = _build_quiz_prompt(
            topic=topic,
            difficulty=difficulty,
            question_count=question_count,
            category_strengths=category_strengths,
            student_name=student_name,
        )
        try:
            return await provider.generate_text(
                model=None,
                prompt=user_prompt,
                system_instruction=system,
                max_output_tokens=4096,
            )
        except AiProviderError as exc:
            return _error_response(
                AiResponse(available=False, error=str(exc)), exc
            )


# --------------------------------------------------------------------------
# Prompt builders
# --------------------------------------------------------------------------


def _system_explanation() -> str:
    return (
        "You are a helpful tutor for placement exam preparation. "
        "Explain the correct answer clearly and concisely for a student. "
        "If the student answered incorrectly, explain why the correct answer is correct "
        "and why the common wrong choices are wrong. Do not make up facts, numbers, or "
        "student performance details. Keep the explanation limited to the question provided."
    )


def _build_explanation_prompt(
    *,
    question_text: str,
    correct_answer: str,
    student_answer: Optional[str],
    context: Optional[str],
) -> str:
    lines = [
        "Question:",
        question_text,
        "",
        "Correct answer:",
        correct_answer,
    ]
    if student_answer:
        lines.extend(["", "Student's answer:", student_answer])
    if context:
        lines.extend(["", "Context:", context])
    return "\n".join(lines)


def _system_feedback() -> str:
    return (
        "You are a supportive learning coach for placement exam preparation. "
        "Write brief personalized feedback for a student based only on the summary "
        "provided. Do not invent numbers or results. If the summary is sparse, give "
        "general constructive advice. Keep the tone encouraging and specific."
    )


def _build_feedback_prompt(
    *,
    student_name: str,
    assessment_title: str,
    summary: Dict[str, Any],
    tone: str,
) -> str:
    lines = [
        f"Student: {student_name}",
        f"Assessment: {assessment_title}",
        f"Tone: {tone}",
        "",
        "Performance summary:",
        str(summary),
    ]
    return "\n".join(lines)


def _system_recommendations() -> str:
    return (
        "You are a study-planner tutor for placement exam preparation. "
        "Given the student's real category and question performance below, suggest a short "
        "list of concrete next steps. Base recommendations only on the data provided. "
        "Do not invent scores, ranks, or performance statistics. Keep recommendations "
        "specific and actionable. Return a short bullet list."
    )


def _build_recommendations_prompt(
    *,
    student_name: str,
    attempted_categories: List[Dict[str, Any]],
    attempted_questions: List[Dict[str, Any]],
    recent_attempts_summary: Dict[str, Any],
    max_recommendations: int,
) -> str:
    lines = [
        f"Student: {student_name}",
        f"Max recommendations: {max_recommendations}",
        "",
        "Category performance:",
    ]
    if attempted_categories:
        lines.append(str(attempted_categories))
    else:
        lines.append("No category data available yet.")
    lines.extend(["", "Question-level performance:"])
    if attempted_questions:
        lines.append(str(attempted_questions))
    else:
        lines.append("No question-level data available yet.")
    lines.extend(["", "Recent activity summary:", str(recent_attempts_summary)])
    return "\n".join(lines)


def _system_weak_topics() -> str:
    return (
        "You are a diagnostic tutor for placement exam preparation. "
        "Given the weak topics and overall category performance below, write a short, "
        "encouraging explanation of where the student should focus. Do not invent scores "
        "or performance details beyond what is provided."
    )


def _build_weak_topics_prompt(
    *,
    weak_topics: List[Dict[str, Any]],
    category_strengths: List[Dict[str, Any]],
) -> str:
    lines = [
        "Weak topics:",
        str(weak_topics),
        "",
        "All category performance:",
        str(category_strengths),
    ]
    return "\n".join(lines)


def _system_learning_path() -> str:
    return (
        "You are a personalized learning-path tutor for placement exam preparation. "
        "Based only on the goal, weak topics, strong topics, and recent activity below, "
        "propose a concise study path. Do not invent performance numbers. Keep the path "
        "practical and ordered by priority."
    )


def _build_learning_path_prompt(
    *,
    student_name: str,
    goal: str,
    weak_topics: List[Dict[str, Any]],
    strong_topics: List[Dict[str, Any]],
    recent_attempts_summary: Dict[str, Any],
) -> str:
    lines = [
        f"Student: {student_name}",
        f"Goal: {goal}",
        "",
        "Weak topics:",
        str(weak_topics),
        "",
        "Strong topics:",
        str(strong_topics),
        "",
        "Recent activity summary:",
        str(recent_attempts_summary),
    ]
    return "\n".join(lines)


def _system_practice_context() -> str:
    return (
        "You are a context-aware practice tutor for placement exam preparation. "
        "Given the current question and the student's recent category performance, "
        "give a very short hint or study focus for this question without giving away the "
        "full answer. Do not invent facts, scores, or performance data."
    )


def _build_practice_context_prompt(
    *,
    current_question_text: str,
    current_category: Optional[str],
    recent_performance_by_category: Dict[str, Any],
    recommended_focus: Optional[str],
) -> str:
    lines = [
        "Current question:",
        current_question_text,
    ]
    if current_category:
        lines.extend(["", "Current category:", current_category])
    lines.extend(["", "Recent performance by category:", str(recent_performance_by_category)])
    if recommended_focus:
        lines.extend(["", "Recommended focus:", recommended_focus])
    return "\n".join(lines)


def _system_quiz() -> str:
    return (
        "You are a quiz-generation tutor for placement exam preparation. "
        "Generate a set of practice quiz questions based on the requested topic, difficulty, "
        "and question count. Each question must be self-contained and factual. Do not invent "
        "student performance data. Return ONLY a valid JSON array of question objects. "
        "Each question object must have: id (string UUID-like), type (one of 'mcq_single', "
        "'mcq_multiple', 'short_answer', 'text'), title (short), stem (the question text), "
        "difficulty (one of 'easy', 'medium', 'hard'), points (number), options (array of "
        "{id, text} for MCQ types, empty array otherwise), correct_option_ids (array of option "
        "ids for MCQ, empty otherwise), short_answer_text (string for short answer, empty "
        "otherwise), explanation (string explaining the correct answer). Use realistic "
        "placement-exam content. Do not use placeholder text."
    )


def _build_quiz_prompt(
    *,
    topic: Optional[str],
    difficulty: Optional[str],
    question_count: int,
    category_strengths: Optional[List[Dict[str, Any]]],
    student_name: Optional[str],
) -> str:
    lines = ["Generate a quiz with the following parameters:"]
    if topic:
        lines.append(f"Topic: {topic}")
    if difficulty:
        lines.append(f"Difficulty: {difficulty}")
    lines.append(f"Number of questions: {question_count}")
    if category_strengths:
        lines.append("")
        lines.append("Recent category performance (for context only):")
        lines.append(str(category_strengths))
    if student_name:
        lines.append("")
        lines.append(f"Student: {student_name}")
    lines.append("")
    lines.append("Return ONLY a JSON array. No other text.")
    return "\n".join(lines)


# --------------------------------------------------------------------------
# Data helpers
# --------------------------------------------------------------------------


def _extract_weak_topics(
    *,
    category_strengths: List[Dict[str, Any]],
    min_accuracy_threshold: float,
) -> List[Dict[str, Any]]:
    """Identify weak topics from actual category accuracy data.

    This does not fabricate anything. It only ranks categories with low
    accuracy that already exist in the input.
    """
    if not category_strengths:
        return []

    weak: List[Dict[str, Any]] = []
    for item in category_strengths:
        accuracy = item.get("accuracy_percent")
        if accuracy is None:
            continue
        if accuracy < min_accuracy_threshold:
            weak.append(
                {
                    "category_id": item.get("category_id"),
                    "category_name": item.get("category_name"),
                    "category_path": item.get("category_path"),
                    "accuracy_percent": accuracy,
                    "questions_answered": item.get("questions_answered", 0),
                }
            )

    weak.sort(key=lambda row: (row["accuracy_percent"], row["questions_answered"]))
    return weak


def get_ai_service() -> AiService:
    """FastAPI dependency that returns an AiService for the current request.

    This keeps provider selection on the request path so tests and runtime
    can inject providers per request. When this function is called during
    module import (for example by a test that imports the service package),
    and no Gemini configuration is available, it returns a safe fallback
    service instead of raising.
    """
    try:
        return AiService()
    except Exception:
        return AiService(provider=FallbackProvider("AI provider dependency init failed"))


def _error_response(response: AiResponse, exc: AiProviderError) -> AiResponse:
    """Convert provider errors into structured unavailable responses."""

    if isinstance(exc, AiProviderRateLimited):
        return AiResponse(
            available=False,
            content=_fallback_content("AI is rate-limited right now"),
            error="AI is rate-limited right now. Please try again shortly.",
            provider=response.provider,
            metadata={"reason": str(exc)},
        )

    return AiResponse(
        available=False,
        content=_fallback_content("AI is temporarily unavailable"),
        error="AI is temporarily unavailable. Please try again shortly.",
        provider=response.provider,
        metadata={"reason": str(exc)},
    )
