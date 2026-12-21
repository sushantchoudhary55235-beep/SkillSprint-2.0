"""
SkillSprint Services

Business logic services.
"""
from app.services.auth_service import AuthService, get_auth_service
from app.services.supabase_auth_service import (
    SupabaseAuthService,
    get_supabase_auth_service,
    SupabaseAuthError,
    SupabaseAccountLinkingError,
)
from app.services.user_service import UserService, get_user_service
from app.services.institution_service import InstitutionService, get_institution_service
from app.services.question_service import QuestionService, get_question_service
from app.services.code_execution import (
    CodeExecutionProvider,
    LocalExecutionProvider,
    ContainerExecutionProvider,
    ExternalExecutionProvider,
    SupportedLanguage,
    ExecutionStatus,
    TestCaseInput,
    TestCaseResult,
    ExecutionResult,
    get_execution_provider,
)
from app.services.coding_practice_service import (
    CodingPracticeService,
    get_coding_practice_service,
    CodingPracticeError,
    CodingPermissionError,
    CodingValidationError,
)
from app.services.gamification_service import (
    GamificationService,
    get_gamification_service,
    GamificationError,
    XpAwardDuplicateError,
    AchievementAlreadyUnlockedError,
    XpAwardSourceType,
)
from app.services.analytics_service import (
    TeacherAnalyticsService,
    get_teacher_analytics_service,
    TeacherAnalyticsError,
    AnalyticsPermissionError,
)
from app.services.admin_service import (
    AdminService,
    get_admin_service,
    AdminPermissionError,
    ROLE_PERMISSIONS,
    ROLE_DESCRIPTIONS,
    PERMISSION_DESCRIPTIONS,
)
from app.services.ai_service import (
    AiService,
    get_ai_service,
    AiProviderError,
    AiProviderUnavailable,
    AiProviderRateLimited,
    AiProviderRetryable,
    AiContentError,
    AiResponse,
    GeminiProvider,
    FallbackProvider,
)

__all__ = [
    "AuthService",
    "get_auth_service",
    "SupabaseAuthService",
    "get_supabase_auth_service",
    "SupabaseAuthError",
    "SupabaseAccountLinkingError",
    "UserService",
    "get_user_service",
    "InstitutionService",
    "get_institution_service",
    "QuestionService",
    "get_question_service",
    "CodeExecutionProvider",
    "LocalExecutionProvider",
    "ContainerExecutionProvider",
    "ExternalExecutionProvider",
    "SupportedLanguage",
    "ExecutionStatus",
    "TestCaseInput",
    "TestCaseResult",
    "ExecutionResult",
    "get_execution_provider",
    "CodingPracticeService",
    "get_coding_practice_service",
    "CodingPracticeError",
    "CodingPermissionError",
    "CodingValidationError",
    "GamificationService",
    "get_gamification_service",
    "GamificationError",
    "XpAwardDuplicateError",
    "AchievementAlreadyUnlockedError",
    "TeacherAnalyticsService",
    "get_teacher_analytics_service",
    "TeacherAnalyticsError",
    "AnalyticsPermissionError",
    "AdminService",
    "get_admin_service",
    "AdminPermissionError",
    "ROLE_PERMISSIONS",
    "ROLE_DESCRIPTIONS",
    "PERMISSION_DESCRIPTIONS",
    "AiService",
    "get_ai_service",
    "AiProviderError",
    "AiProviderUnavailable",
    "AiProviderRateLimited",
    "AiProviderRetryable",
    "AiContentError",
    "AiResponse",
    "GeminiProvider",
    "FallbackProvider",
]