"""
Profile Service

Handles student and teacher profile CRUD operations.
"""
from datetime import datetime, timezone
from typing import Optional, List
from uuid import UUID

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.student_profile import StudentProfile
from app.models.teacher_profile import TeacherProfile
from app.models.institution import Institution
from app.models.user import User, UserRole
from app.schemas.profile import StudentProfileCreate, StudentProfileUpdate, TeacherProfileCreate, TeacherProfileUpdate


class ProfileService:
    """Service for profile management operations."""

    # Student Profile Methods

    async def get_student_profile(self, db: AsyncSession, user_id: UUID) -> Optional[StudentProfile]:
        """Get student profile by user ID."""
        result = await db.execute(
            select(StudentProfile)
            .options(selectinload(StudentProfile.institution))
            .where(StudentProfile.user_id == user_id)
        )
        return result.scalar_one_or_none()

    async def get_student_profile_by_id(self, db: AsyncSession, profile_id: UUID) -> Optional[StudentProfile]:
        """Get student profile by profile ID."""
        result = await db.execute(
            select(StudentProfile)
            .options(selectinload(StudentProfile.institution))
            .where(StudentProfile.id == profile_id)
        )
        return result.scalar_one_or_none()

    async def student_id_exists(self, db: AsyncSession, student_id: str, exclude_user_id: Optional[UUID] = None) -> bool:
        """Check if student ID already exists."""
        query = select(func.count()).select_from(StudentProfile).where(StudentProfile.student_id == student_id)
        if exclude_user_id:
            query = query.where(StudentProfile.user_id != exclude_user_id)
        result = await db.execute(query)
        return result.scalar() > 0

    async def create_student_profile(
        self,
        db: AsyncSession,
        user_id: UUID,
        profile_data: StudentProfileCreate,
    ) -> StudentProfile:
        """Create a student profile for an existing user."""
        # Verify user exists and is a student
        user_result = await db.execute(select(User).where(User.id == user_id))
        user = user_result.scalar_one_or_none()
        if not user:
            raise ValueError("User not found")
        if user.role != UserRole.STUDENT:
            raise ValueError("User is not a student")

        # Check for duplicate student_id
        if await self.student_id_exists(db, profile_data.student_id):
            raise ValueError("Student ID already exists")

        # Verify institution exists if provided
        if profile_data.institution_id:
            inst_result = await db.execute(select(Institution).where(Institution.id == profile_data.institution_id))
            if not inst_result.scalar_one_or_none():
                raise ValueError("Institution not found")

        profile = StudentProfile(
            user_id=user_id,
            student_id=profile_data.student_id,
            institution_id=profile_data.institution_id,
        )
        db.add(profile)
        await db.commit()
        await db.refresh(profile)
        return profile

    async def update_student_profile(
        self,
        db: AsyncSession,
        user_id: UUID,
        profile_data: StudentProfileUpdate,
    ) -> Optional[StudentProfile]:
        """Update student profile."""
        profile = await self.get_student_profile(db, user_id)
        if not profile:
            return None

        update_data = profile_data.model_dump(exclude_unset=True)

        # Check for duplicate student_id if being updated
        if "student_id" in update_data and update_data["student_id"] != profile.student_id:
            if await self.student_id_exists(db, update_data["student_id"], exclude_user_id=user_id):
                raise ValueError("Student ID already exists")

        # Verify institution exists if being updated
        if "institution_id" in update_data and update_data["institution_id"] is not None:
            inst_result = await db.execute(select(Institution).where(Institution.id == update_data["institution_id"]))
            if not inst_result.scalar_one_or_none():
                raise ValueError("Institution not found")

        for field, value in update_data.items():
            setattr(profile, field, value)

        profile.updated_at = datetime.now(timezone.utc)
        await db.commit()
        await db.refresh(profile)
        return profile

    async def delete_student_profile(self, db: AsyncSession, user_id: UUID) -> bool:
        """Delete student profile."""
        profile = await self.get_student_profile(db, user_id)
        if not profile:
            return False
        await db.delete(profile)
        await db.commit()
        return True

    # Teacher Profile Methods

    async def get_teacher_profile(self, db: AsyncSession, user_id: UUID) -> Optional[TeacherProfile]:
        """Get teacher profile by user ID."""
        result = await db.execute(
            select(TeacherProfile)
            .options(selectinload(TeacherProfile.institution))
            .where(TeacherProfile.user_id == user_id)
        )
        return result.scalar_one_or_none()

    async def get_teacher_profile_by_id(self, db: AsyncSession, profile_id: UUID) -> Optional[TeacherProfile]:
        """Get teacher profile by profile ID."""
        result = await db.execute(
            select(TeacherProfile)
            .options(selectinload(TeacherProfile.institution))
            .where(TeacherProfile.id == profile_id)
        )
        return result.scalar_one_or_none()

    async def employee_id_exists(self, db: AsyncSession, employee_id: str, exclude_user_id: Optional[UUID] = None) -> bool:
        """Check if employee ID already exists."""
        query = select(func.count()).select_from(TeacherProfile).where(TeacherProfile.employee_id == employee_id)
        if exclude_user_id:
            query = query.where(TeacherProfile.user_id != exclude_user_id)
        result = await db.execute(query)
        return result.scalar() > 0

    async def create_teacher_profile(
        self,
        db: AsyncSession,
        user_id: UUID,
        profile_data: TeacherProfileCreate,
    ) -> TeacherProfile:
        """Create a teacher profile for an existing user."""
        # Verify user exists and is a teacher
        user_result = await db.execute(select(User).where(User.id == user_id))
        user = user_result.scalar_one_or_none()
        if not user:
            raise ValueError("User not found")
        if user.role != UserRole.TEACHER:
            raise ValueError("User is not a teacher")

        # Check for duplicate employee_id
        if await self.employee_id_exists(db, profile_data.employee_id):
            raise ValueError("Employee ID already exists")

        # Verify institution exists if provided
        if profile_data.institution_id:
            inst_result = await db.execute(select(Institution).where(Institution.id == profile_data.institution_id))
            if not inst_result.scalar_one_or_none():
                raise ValueError("Institution not found")

        profile = TeacherProfile(
            user_id=user_id,
            employee_id=profile_data.employee_id,
            institution_id=profile_data.institution_id,
            department=profile_data.department,
            designation=profile_data.designation,
            approval_status="pending",
        )
        db.add(profile)
        await db.commit()
        await db.refresh(profile)
        return profile

    async def update_teacher_profile(
        self,
        db: AsyncSession,
        user_id: UUID,
        profile_data: TeacherProfileUpdate,
    ) -> Optional[TeacherProfile]:
        """Update teacher profile (only allowed for approved teachers or admins)."""
        profile = await self.get_teacher_profile(db, user_id)
        if not profile:
            return None

        update_data = profile_data.model_dump(exclude_unset=True)

        # Check for duplicate employee_id if being updated
        if "employee_id" in update_data and update_data["employee_id"] != profile.employee_id:
            if await self.employee_id_exists(db, update_data["employee_id"], exclude_user_id=user_id):
                raise ValueError("Employee ID already exists")

        # Verify institution exists if being updated
        if "institution_id" in update_data and update_data["institution_id"] is not None:
            inst_result = await db.execute(select(Institution).where(Institution.id == update_data["institution_id"]))
            if not inst_result.scalar_one_or_none():
                raise ValueError("Institution not found")

        for field, value in update_data.items():
            setattr(profile, field, value)

        profile.updated_at = datetime.now(timezone.utc)
        await db.commit()
        await db.refresh(profile)
        return profile

    async def delete_teacher_profile(self, db: AsyncSession, user_id: UUID) -> bool:
        """Delete teacher profile."""
        profile = await self.get_teacher_profile(db, user_id)
        if not profile:
            return False
        await db.delete(profile)
        await db.commit()
        return True

    # List methods

    async def list_student_profiles(
        self,
        db: AsyncSession,
        institution_id: Optional[UUID] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[StudentProfile]:
        """List student profiles with optional filter."""
        query = select(StudentProfile).options(selectinload(StudentProfile.institution))
        if institution_id:
            query = query.where(StudentProfile.institution_id == institution_id)
        query = query.offset(skip).limit(limit).order_by(StudentProfile.created_at.desc())
        result = await db.execute(query)
        return list(result.scalars().all())

    async def list_teacher_profiles(
        self,
        db: AsyncSession,
        institution_id: Optional[UUID] = None,
        approval_status: Optional[str] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[TeacherProfile]:
        """List teacher profiles with optional filters."""
        query = select(TeacherProfile).options(selectinload(TeacherProfile.institution))
        if institution_id:
            query = query.where(TeacherProfile.institution_id == institution_id)
        if approval_status:
            query = query.where(TeacherProfile.approval_status == approval_status)
        query = query.offset(skip).limit(limit).order_by(TeacherProfile.created_at.desc())
        result = await db.execute(query)
        return list(result.scalars().all())


def get_profile_service() -> ProfileService:
    """Dependency injection for ProfileService."""
    return ProfileService()