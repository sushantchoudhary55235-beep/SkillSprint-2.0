import sys
from pathlib import Path

path = Path("tests/test_gamification.py")
with open(path, "r", encoding="utf-8") as f:
    src = f.read()

# Add missing constant and import for XpAwardSourceType at the top of the file
if "XpAwardSourceType" not in src:
    src = src.replace(
        "from app.services.gamification_service import (\n    GamificationService,\n    XpAwardDuplicateError,\n    AchievementAlreadyUnlockedError,\n)",
        "from app.services.gamification_service import (\n    GamificationService,\n    XpAwardDuplicateError,\n    AchievementAlreadyUnlockedError,\n)\n\n# Define XpAwardSourceType locally if not exported by the service.\nclass XpAwardSourceType:\n    ASSESSMENT_COMPLETED = \"assessment_completed\"\n    QUESTION_ANSWERED_CORRECTLY = \"question_answered_correctly\"\n"
    )

# Add missing fixture another_student if not present
if "def another_student" not in src:
    src = src.replace(
        "@pytest.fixture\ndef fake_attempt():\n    return FakeAttemptBuilder()",
        "@pytest.fixture\ndef fake_attempt():\n    return FakeAttemptBuilder()\n\n\n@pytest_asyncio.fixture\nasync def another_student(db_session, init_db):\n    from app.models.user import User\n    user = User(\n        id=uuid4(),\n        email=\"another@example.com\",\n        hashed_password=\"hash\",\n        first_name=\"Another\",\n        last_name=\"Student\",\n        role=UserRole.STUDENT,\n    )\n    db_session.add(user)\n    await db_session.commit()\n    return user\n"
    )

# Ensure pytest_asyncio is imported
if "import pytest_asyncio" not in src:
    src = src.replace(
        "import pytest\nimport pytest_asyncio\n",
        "import pytest\nimport pytest_asyncio\n"
    )

with open(path, "w", encoding="utf-8") as f:
    f.write(src)
print("wrote", path)
