"""
Admin Module Schemas

Platform-level monitoring and role/permission management.
All values are computed from stored data. No fake statistics.
"""

from typing import Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


# ==================== Platform overview ====================


class AdminPlatformOverviewSummary(BaseModel):
    total_users: int = 0
    active_users: int = 0
    new_users_last_30_days: int = 0

    total_students: int = 0
    active_students: int = 0
    active_students_last_30_days: int = 0

    total_teachers: int = 0
    active_teachers: int = 0
    pending_teacher_approvals: int = 0

    total_admins: int = 0
    active_admins: int = 0

    total_institutions: int = 0
    active_institutions: int = 0

    total_questions: int = 0
    total_assessments: int = 0
    active_assessments: int = 0

    total_attempts: int = 0
    submitted_attempts: int = 0
    average_score_percent: Optional[float] = None


class AdminPlatformOverviewResponse(BaseModel):
    summary: AdminPlatformOverviewSummary


# ==================== Institution rollup ====================


class AdminInstitutionStat(BaseModel):
    institution_id: UUID
    name: str
    code: str
    is_active: bool
    total_students: int = 0
    active_students_last_30_days: int = 0
    total_teachers: int = 0
    total_assessments: int = 0
    total_attempts: int = 0
    submitted_attempts: int = 0
    average_score_percent: Optional[float] = None


class AdminInstitutionAnalyticsResponse(BaseModel):
    items: List[AdminInstitutionStat] = []
    total: int = 0
    page: int = 1
    page_size: int = 20


# ==================== Roles and permissions ====================


class RoleInfo(BaseModel):
    role: str
    description: str
    permissions: List[str] = Field(default_factory=list)


class RoleListResponse(BaseModel):
    roles: List[RoleInfo] = []
    permission_descriptions: Dict[str, str] = Field(default_factory=dict)
