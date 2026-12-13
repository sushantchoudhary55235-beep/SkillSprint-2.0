"""
SkillSprint Core Module

Core application configuration and utilities.
"""

from app.core.config import settings
from app.core.database import Base, database, get_db, init_db, close_db
from app.core.dependencies import (
    get_current_user,
    get_current_active_user,
    get_current_student,
    get_current_teacher,
    get_current_admin,
    get_current_admin_user,
    get_optional_user,
    require_role,
)

__all__ = [
    "settings",
    "Base",
    "database",
    "get_db",
    "init_db",
    "close_db",
    "get_current_user",
    "get_current_active_user",
    "get_current_student",
    "get_current_teacher",
    "get_current_admin",
    "get_current_admin_user",
    "get_optional_user",
    "require_role",
]