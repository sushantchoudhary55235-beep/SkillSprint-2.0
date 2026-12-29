"""
SkillSprint Database Models

SQLAlchemy models for the authentication and user management system.
"""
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
    PracticeSessionStatus,
    PracticeAttemptStatus,
    PracticeSession,
    PracticeAttempt,
    PracticeAnswer,
    QuestionApprovalHistory,
    CodeSubmissionStatus,
    CodeSubmission,
)
from app.models.gamification import (
    XpLevel,
    Badge,
    Achievement,
    AchievementBadge,
    StudentAchievement,
    XpAward,
    StudentXpLevel,
    Streak,
    RewardHistory,
)
from app.models.learning_journey import LearningProfile, DailyLearningSession
from app.models.competition import (
    Competition,
    CompetitionParticipant,
    CompetitionAnswer,
    RankingHistory,
)

__all__ = [
    "User",
    "UserRole",
    "UserStatus",
    "StudentProfile",
    "TeacherProfile",
    "Institution",
    "Question",
    "QuestionCategory",
    "QuestionTag",
    "QuestionTagLink",
    "QuestionOption",
    "CodingTestCase",
    "QuestionType",
    "QuestionStatus",
    "QuestionVisibility",
    "TestCaseType",
    "PracticeSessionStatus",
    "PracticeAttemptStatus",
    "PracticeSession",
    "PracticeAttempt",
    "PracticeAnswer",
    "QuestionApprovalHistory",
    "CodeSubmissionStatus",
    "CodeSubmission",
    "XpLevel",
    "Badge",
    "Achievement",
    "AchievementBadge",
    "StudentAchievement",
    "XpAward",
    "StudentXpLevel",
    "Streak",
    "RewardHistory",
    "LearningProfile",
    "DailyLearningSession",
    "Competition",
    "CompetitionParticipant",
    "CompetitionAnswer",
    "RankingHistory",
]
