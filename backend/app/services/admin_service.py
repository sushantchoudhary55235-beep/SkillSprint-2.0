"""
Admin Service

Platform-level monitoring for administrators.

All figures are computed from the database and reflect only stored records.
No fake statistics are produced.
"""

from __future__ import annotations

from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional, Set, Tuple
from uuid import UUID

from sqlalchemy import select, func, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User, UserRole, UserStatus
from app.models.student_profile import StudentProfile
from app.models.teacher_profile import TeacherProfile
from app.models.institution import Institution
from app.models.question import (
    Question,
    Assessment,
    AssessmentAttempt,
    AssessmentStatus,
    AssessmentAttemptStatus,
)
from app.schemas.admin import (
    AdminPlatformOverviewSummary,
    AdminPlatformOverviewResponse,
    AdminInstitutionStat,
    AdminInstitutionAnalyticsResponse,
    RoleInfo,
    RoleListResponse,
)


class AdminPermissionError(Exception):
    """Raised when the caller is not allowed to use admin functionality."""


# Documented role capability map. This mirrors the permissions enforced by
# the existing API dependencies (get_current_admin_user, require_role, etc.).
ROLE_DESCRIPTIONS: Dict[str, str] = {
    UserRole.STUDENT.value: "Primary learner preparing for placements.",
    UserRole.TEACHER.value: "Placement officer or faculty mentor.",
    UserRole.ADMIN.value: "Platform administrator.",
}

ROLE_PERMISSIONS: Dict[str, List[str]] = {
    UserRole.STUDENT.value: [
        "take_assessments",
        "practice_questions",
        "use_coding_practice",
        "view_own_activity",
        "use_ai_assistance",
    ],
    UserRole.TEACHER.value: [
        "manage_own_questions",
        "manage_own_assessments",
        "view_institution_student_analytics",
        "view_class_analytics",
        "view_own_teacher_analytics",
    ],
    UserRole.ADMIN.value: [
        "manage_users",
        "manage_institutions",
        "manage_roles",
        "approve_teachers",
        "manage_question_categories",
        "approve_questions",
        "view_platform_analytics",
    ],
}

PERMISSION_DESCRIPTIONS: Dict[str, str] = {
    "take_assessments": "Attempt active assessments assigned to the student.",
    "practice_questions": "Use practice sessions and question practice.",
    "use_coding_practice": "Submit and execute coding practice solutions.",
    "view_own_activity": "View own attempts, analytics, and gamification progress.",
    "use_ai_assistance": "Request AI explanations, feedback, and recommendations.",
    "manage_own_questions": "Create and edit questions owned by the teacher.",
    "manage_own_assessments": "Create, update, publish, and close own assessments.",
    "view_institution_student_analytics": "View student analytics within the teacher's institution.",
    "view_class_analytics": "View class-level analytics within permitted scope.",
    "view_own_teacher_analytics": "View the teacher's own dashboard analytics.",
    "manage_users": "List, update, approve, and reject user accounts.",
    "manage_institutions": "Create and update institutions.",
    "manage_roles": "List roles and change user roles with safeguards.",
    "approve_teachers": "Approve or reject pending teacher registrations.",
    "manage_question_categories": "Create, update, and delete question categories and tags.",
    "approve_questions": "Approve or reject questions in the approval workflow.",
    "view_platform_analytics": "View platform-wide monitoring analytics.",
}


class AdminService:
    """Platform-level analytics and role information for admins."""

    def _require_admin(self, current_user: User) -> None:
        if current_user.role != UserRole.ADMIN:
            raise AdminPermissionError("Admin access required")

    async def _scalar(self, db: AsyncSession, query) -> int:
        result = await db.execute(query)
        return int(result.scalar() or 0)

    # ------------------------------------------------------------------
    # Platform overview
    # ------------------------------------------------------------------

    async def get_platform_overview(
        self, db: AsyncSession, current_user: User
    ) -> AdminPlatformOverviewResponse:
        self._require_admin(current_user)

        cutoff = datetime.now(timezone.utc) - timedelta(days=30)

        total_users = await self._scalar(
            db, select(func.count()).select_from(User)
        )
        active_users = await self._scalar(
            db, select(func.count()).select_from(User).where(User.status == UserStatus.ACTIVE)
        )
        new_users_last_30_days = await self._scalar(
            db, select(func.count()).select_from(User).where(User.created_at >= cutoff)
        )

        total_students = await self._scalar(
            db, select(func.count()).select_from(User).where(User.role == UserRole.STUDENT)
        )
        active_students = await self._scalar(
            db,
            select(func.count())
            .select_from(User)
            .where(and_(User.role == UserRole.STUDENT, User.status == UserStatus.ACTIVE)),
        )
        recent_student_ids_result = await db.execute(
            select(AssessmentAttempt.student_id)
            .where(AssessmentAttempt.created_at >= cutoff)
            .distinct()
        )
        active_students_last_30_days = len(
            [r[0] for r in recent_student_ids_result.fetchall()]
        )

        total_teachers = await self._scalar(
            db, select(func.count()).select_from(User).where(User.role == UserRole.TEACHER)
        )
        active_teachers = await self._scalar(
            db,
            select(func.count())
            .select_from(User)
            .where(and_(User.role == UserRole.TEACHER, User.status == UserStatus.ACTIVE)),
        )
        pending_teacher_approvals = await self._scalar(
            db,
            select(func.count())
            .select_from(TeacherProfile)
            .where(TeacherProfile.approval_status == "pending"),
        )

        total_admins = await self._scalar(
            db, select(func.count()).select_from(User).where(User.role == UserRole.ADMIN)
        )
        active_admins = await self._scalar(
            db,
            select(func.count())
            .select_from(User)
            .where(and_(User.role == UserRole.ADMIN, User.status == UserStatus.ACTIVE)),
        )

        total_institutions = await self._scalar(
            db, select(func.count()).select_from(Institution)
        )
        active_institutions = await self._scalar(
            db,
            select(func.count()).select_from(Institution).where(Institution.is_active == True),  # noqa: E712
        )

        total_questions = await self._scalar(
            db, select(func.count()).select_from(Question)
        )
        total_assessments = await self._scalar(
            db, select(func.count()).select_from(Assessment)
        )
        active_assessments = await self._scalar(
            db,
            select(func.count())
            .select_from(Assessment)
            .where(Assessment.status == AssessmentStatus.ACTIVE),
        )

        total_attempts = await self._scalar(
            db, select(func.count()).select_from(AssessmentAttempt)
        )
        submitted_attempts = await self._scalar(
            db,
            select(func.count())
            .select_from(AssessmentAttempt)
            .where(
                AssessmentAttempt.status.in_(
                    [AssessmentAttemptStatus.SUBMITTED, AssessmentAttemptStatus.COMPLETED]
                )
            ),
        )

        avg_result = await db.execute(
            select(func.avg(AssessmentAttempt.score)).where(
                AssessmentAttempt.status.in_(
                    [AssessmentAttemptStatus.SUBMITTED, AssessmentAttemptStatus.COMPLETED]
                ),
                AssessmentAttempt.score.isnot(None),
            )
        )
        avg_score = avg_result.scalar()
        average_score_percent = float(avg_score) if avg_score is not None else None

        summary = AdminPlatformOverviewSummary(
            total_users=total_users,
            active_users=active_users,
            new_users_last_30_days=new_users_last_30_days,
            total_students=total_students,
            active_students=active_students,
            active_students_last_30_days=active_students_last_30_days,
            total_teachers=total_teachers,
            active_teachers=active_teachers,
            pending_teacher_approvals=pending_teacher_approvals,
            total_admins=total_admins,
            active_admins=active_admins,
            total_institutions=total_institutions,
            active_institutions=active_institutions,
            total_questions=total_questions,
            total_assessments=total_assessments,
            active_assessments=active_assessments,
            total_attempts=total_attempts,
            submitted_attempts=submitted_attempts,
            average_score_percent=average_score_percent,
        )
        return AdminPlatformOverviewResponse(summary=summary)

    # ------------------------------------------------------------------
    # Institution rollup
    # ------------------------------------------------------------------

    async def get_institution_analytics(
        self,
        db: AsyncSession,
        current_user: User,
        *,
        page: int = 1,
        page_size: int = 20,
    ) -> AdminInstitutionAnalyticsResponse:
        self._require_admin(current_user)

        total = await self._scalar(
            db, select(func.count()).select_from(Institution)
        )

        offset = (page - 1) * page_size
        result = await db.execute(
            select(Institution)
            .order_by(Institution.name)
            .offset(offset)
            .limit(page_size)
        )
        institutions = list(result.scalars().all())
        if not institutions:
            return AdminInstitutionAnalyticsResponse(
                items=[], total=total, page=page, page_size=page_size
            )

        inst_ids = [inst.id for inst in institutions]

        # Students per institution
        student_rows = await db.execute(
            select(StudentProfile.institution_id, StudentProfile.user_id).where(
                StudentProfile.institution_id.in_(inst_ids)
            )
        )
        students_by_inst: Dict[UUID, Set[UUID]] = {i: set() for i in inst_ids}
        for inst_id, user_id in student_rows.fetchall():
            if inst_id in students_by_inst:
                students_by_inst[inst_id].add(user_id)

        # Teachers per institution
        teacher_rows = await db.execute(
            select(TeacherProfile.institution_id, TeacherProfile.id).where(
                TeacherProfile.institution_id.in_(inst_ids)
            )
        )
        teachers_by_inst: Dict[UUID, Set[UUID]] = {i: set() for i in inst_ids}
        teacher_inst_map: Dict[UUID, UUID] = {}
        for inst_id, teacher_profile_id in teacher_rows.fetchall():
            if inst_id in teachers_by_inst:
                teachers_by_inst[inst_id].add(teacher_profile_id)
                teacher_inst_map[teacher_profile_id] = inst_id

        teacher_profile_ids = list(teacher_inst_map.keys())

        # Assessments owned by institutions or their teachers
        assessment_conditions = [
            and_(
                Assessment.owner_type == "institution",
                Assessment.owner_id.in_(inst_ids),
            )
        ]
        if teacher_profile_ids:
            assessment_conditions.append(
                and_(
                    Assessment.owner_type == "teacher",
                    Assessment.owner_id.in_(teacher_profile_ids),
                )
            )
        assessment_rows = await db.execute(
            select(Assessment.id, Assessment.owner_type, Assessment.owner_id).where(
                or_(*assessment_conditions)
            )
        )
        assessments_by_inst: Dict[UUID, Set[UUID]] = {i: set() for i in inst_ids}
        assessment_inst_map: Dict[UUID, UUID] = {}
        for assessment_id, owner_type, owner_id in assessment_rows.fetchall():
            if owner_type == "institution":
                inst_id = owner_id
            else:
                inst_id = teacher_inst_map.get(owner_id) if owner_id else None
            if inst_id in assessments_by_inst:
                assessments_by_inst[inst_id].add(assessment_id)
                assessment_inst_map[assessment_id] = inst_id

        all_assessment_ids = list(assessment_inst_map.keys())
        cutoff = datetime.now(timezone.utc) - timedelta(days=30)

        attempts_by_inst: Dict[UUID, List[Tuple[UUID, Optional[str], Optional[float], datetime]]] = {
            i: [] for i in inst_ids
        }
        if all_assessment_ids:
            attempt_rows = await db.execute(
                select(
                    AssessmentAttempt.assessment_id,
                    AssessmentAttempt.student_id,
                    AssessmentAttempt.status,
                    AssessmentAttempt.score,
                    AssessmentAttempt.created_at,
                ).where(AssessmentAttempt.assessment_id.in_(all_assessment_ids))
            )
            for assessment_id, student_id, status_value, score, created_at in attempt_rows.fetchall():
                inst_id = assessment_inst_map.get(assessment_id)
                if inst_id is not None:
                    attempts_by_inst[inst_id].append(
                        (student_id, status_value, score, created_at)
                    )

        items: List[AdminInstitutionStat] = []
        for inst in institutions:
            inst_students = students_by_inst.get(inst.id, set())
            inst_attempts = attempts_by_inst.get(inst.id, [])
            total_attempts = len(inst_attempts)
            submitted = 0
            score_values: List[float] = []
            recent_student_ids: Set[UUID] = set()
            for student_id, status_value, score, created_at in inst_attempts:
                is_done = status_value in (
                    AssessmentAttemptStatus.SUBMITTED.value,
                    AssessmentAttemptStatus.COMPLETED.value,
                    AssessmentAttemptStatus.SUBMITTED,
                    AssessmentAttemptStatus.COMPLETED,
                )
                if is_done:
                    submitted += 1
                    if score is not None:
                        score_values.append(float(score))
                created = created_at
                if created is not None and created.tzinfo is None:
                    created = created.replace(tzinfo=timezone.utc)
                if created is not None and created >= cutoff:
                    recent_student_ids.add(student_id)

            average_score = (
                sum(score_values) / len(score_values) if score_values else None
            )

            items.append(
                AdminInstitutionStat(
                    institution_id=inst.id,
                    name=inst.name,
                    code=inst.code,
                    is_active=inst.is_active,
                    total_students=len(inst_students),
                    active_students_last_30_days=len(recent_student_ids),
                    total_teachers=len(teachers_by_inst.get(inst.id, set())),
                    total_assessments=len(assessments_by_inst.get(inst.id, set())),
                    total_attempts=total_attempts,
                    submitted_attempts=submitted,
                    average_score_percent=average_score,
                )
            )

        return AdminInstitutionAnalyticsResponse(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
        )

    # ------------------------------------------------------------------
    # Roles and permissions
    # ------------------------------------------------------------------

    async def list_roles(self, current_user: User) -> RoleListResponse:
        self._require_admin(current_user)
        roles = [
            RoleInfo(
                role=role.value,
                description=ROLE_DESCRIPTIONS[role.value],
                permissions=list(ROLE_PERMISSIONS[role.value]),
            )
            for role in UserRole
        ]
        return RoleListResponse(
            roles=roles,
            permission_descriptions=dict(PERMISSION_DESCRIPTIONS),
        )


def get_admin_service() -> AdminService:
    """Dependency injection for AdminService."""
    return AdminService()
