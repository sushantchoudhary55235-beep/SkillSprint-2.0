"""
User Service

Handles user CRUD operations and user-related business logic.
"""
from datetime import datetime, timezone
from typing import Optional, List
from uuid import UUID

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.security import pwd_context
from app.models.user import User, UserRole, UserStatus
from app.models.student_profile import StudentProfile
from app.models.teacher_profile import TeacherProfile
from app.models.institution import Institution
from app.schemas.auth import StudentRegistrationRequest, TeacherRegistrationRequest, RegistrationResponse
from app.schemas.user import UserCreate, UserUpdate


class UserService:
    """Service for user management operations."""

    async def get_by_id(self, db: AsyncSession, user_id: UUID) -> Optional[User]:
        """Get user by ID with profiles loaded."""
        result = await db.execute(
            select(User)
            .options(
                selectinload(User.student_profile).selectinload(StudentProfile.institution),
                selectinload(User.teacher_profile).selectinload(TeacherProfile.institution),
            )
            .where(User.id == user_id)
        )
        return result.scalar_one_or_none()

    async def get_by_email(self, db: AsyncSession, email: str) -> Optional[User]:
        """Get user by email with profiles loaded."""
        result = await db.execute(
            select(User)
            .options(
                selectinload(User.student_profile).selectinload(StudentProfile.institution),
                selectinload(User.teacher_profile).selectinload(TeacherProfile.institution),
            )
            .where(User.email == email)
        )
        return result.scalar_one_or_none()

    async def get_by_student_id(self, db: AsyncSession, student_id: str) -> Optional[StudentProfile]:
        """Get student profile by student ID."""
        result = await db.execute(
            select(StudentProfile).where(StudentProfile.student_id == student_id)
        )
        return result.scalar_one_or_none()

    async def get_by_employee_id(self, db: AsyncSession, employee_id: str) -> Optional[TeacherProfile]:
        """Get teacher profile by employee ID."""
        result = await db.execute(
            select(TeacherProfile).where(TeacherProfile.employee_id == employee_id)
        )
        return result.scalar_one_or_none()

    async def email_exists(self, db: AsyncSession, email: str) -> bool:
        """Check if email already exists."""
        result = await db.execute(
            select(func.count()).select_from(User).where(User.email == email)
        )
        return result.scalar() > 0

    async def student_id_exists(self, db: AsyncSession, student_id: str) -> bool:
        """Check if student ID already exists."""
        result = await db.execute(
            select(func.count()).select_from(StudentProfile).where(StudentProfile.student_id == student_id)
        )
        return result.scalar() > 0

    async def employee_id_exists(self, db: AsyncSession, employee_id: str) -> bool:
        """Check if employee ID already exists."""
        result = await db.execute(
            select(func.count()).select_from(TeacherProfile).where(TeacherProfile.employee_id == employee_id)
        )
        return result.scalar() > 0

    async def create_student(
        self,
        db: AsyncSession,
        registration: StudentRegistrationRequest,
    ) -> RegistrationResponse:
        """Create a new student account with profile."""
        # Check for duplicate email
        if await self.email_exists(db, registration.email):
            raise ValueError("Email already registered")

        # Check for duplicate student ID
        if await self.student_id_exists(db, registration.student_id):
            raise ValueError("Student ID already exists")

        # Handle institution
        institution_id = registration.institution_id
        if institution_id:
            # Validate provided institution exists
            inst_result = await db.execute(select(Institution).where(Institution.id == institution_id))
            if not inst_result.scalar_one_or_none():
                raise ValueError("Institution not found")
        elif registration.institution_name:
            # Create new institution
            institution = Institution(
                name=registration.institution_name,
                code=registration.institution_name[:10].upper().replace(" ", ""),
            )
            db.add(institution)
            await db.flush()
            institution_id = institution.id

        # Create user
        user = User(
            email=registration.email,
            password_hash=pwd_context.hash(registration.password),
            full_name=f"{registration.first_name} {registration.last_name}",
            role=UserRole.STUDENT,
            status=UserStatus.ACTIVE,  # Students are active immediately
            is_verified=False,  # Email verification would be separate
        )
        db.add(user)
        await db.flush()

        # Create student profile
        student_profile = StudentProfile(
            user_id=user.id,
            student_id=registration.student_id,
            institution_id=institution_id,
        )
        db.add(student_profile)
        await db.flush()

        await db.commit()
        await db.refresh(user)
        await db.refresh(student_profile)

        return RegistrationResponse(
            message="Student account created successfully",
            user_id=user.id,
            email=user.email,
            role=user.role.value,
            status=user.status.value,
            requires_approval=False,
        )

    async def create_teacher(
        self,
        db: AsyncSession,
        registration: TeacherRegistrationRequest,
    ) -> RegistrationResponse:
        """Create a new teacher account with profile (pending approval)."""
        # Check for duplicate email
        if await self.email_exists(db, registration.email):
            raise ValueError("Email already registered")

        # Check for duplicate employee ID
        if await self.employee_id_exists(db, registration.employee_id):
            raise ValueError("Employee ID already exists")

        # Handle institution
        institution_id = registration.institution_id
        if institution_id:
            # Validate provided institution exists
            inst_result = await db.execute(select(Institution).where(Institution.id == institution_id))
            if not inst_result.scalar_one_or_none():
                raise ValueError("Institution not found")
        elif registration.institution_name:
            institution = Institution(
                name=registration.institution_name,
                code=registration.institution_name[:10].upper().replace(" ", ""),
            )
            db.add(institution)
            await db.flush()
            institution_id = institution.id

        # Create user with PENDING status (requires approval)
        user = User(
            email=registration.email,
            password_hash=pwd_context.hash(registration.password),
            full_name=f"{registration.first_name} {registration.last_name}",
            role=UserRole.TEACHER,
            status=UserStatus.PENDING,  # Teachers require approval
            is_verified=False,
        )
        db.add(user)
        await db.flush()

        # Create teacher profile with pending approval
        teacher_profile = TeacherProfile(
            user_id=user.id,
            employee_id=registration.employee_id,
            institution_id=institution_id,
            department=registration.department,
            designation=registration.designation,
            approval_status="pending",
        )
        db.add(teacher_profile)
        await db.flush()

        await db.commit()
        await db.refresh(user)
        await db.refresh(teacher_profile)

        return RegistrationResponse(
            message="Teacher registration submitted for approval",
            user_id=user.id,
            email=user.email,
            role=user.role.value,
            status=user.status.value,
            requires_approval=True,
        )

    async def create_admin(
        self,
        db: AsyncSession,
        user_data: UserCreate,
    ) -> User:
        """Create an admin account (controlled provisioning)."""
        # Check for duplicate email
        if await self.email_exists(db, user_data.email):
            raise ValueError("Email already registered")

        user = User(
            email=user_data.email,
            password_hash=pwd_context.hash(user_data.password),
            full_name=user_data.full_name,
            role=UserRole.ADMIN,
            status=UserStatus.ACTIVE,
            is_verified=True,
            is_superuser=user_data.is_superuser,
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)

        return user

    async def update_user(
        self,
        db: AsyncSession,
        user_id: UUID,
        user_update: UserUpdate,
    ) -> Optional[User]:
        """Update user information."""
        user = await self.get_by_id(db, user_id)
        if not user:
            return None

        update_data = user_update.model_dump(exclude_unset=True)

        # Check for duplicate email if email is being updated
        if "email" in update_data and update_data["email"] != user.email:
            if await self.email_exists(db, update_data["email"]):
                raise ValueError("Email already registered")

        for field, value in update_data.items():
            setattr(user, field, value)

        user.updated_at = datetime.now(timezone.utc)
        await db.commit()
        await db.refresh(user)

        return user

    async def change_role(
        self,
        db: AsyncSession,
        user_id: UUID,
        new_role: UserRole,
        actor: User,
    ) -> Optional[User]:
        """Change a user's role with permission and profile safeguards."""
        user = await self.get_by_id(db, user_id)
        if not user:
            return None

        if user.id == actor.id:
            raise ValueError("Cannot change your own role")

        if user.role == new_role:
            return user

        if user.role == UserRole.ADMIN:
            if not actor.is_superuser:
                raise ValueError("Only a superuser can change an admin role")
            active_admins = await db.execute(
                select(func.count()).select_from(User).where(
                    User.role == UserRole.ADMIN,
                    User.status == UserStatus.ACTIVE,
                )
            )
            if user.status == UserStatus.ACTIVE and (active_admins.scalar() or 0) <= 1:
                raise ValueError("Cannot change the last active admin")

        if new_role == UserRole.TEACHER and user.teacher_profile is None:
            raise ValueError("User has no teacher profile")
        if new_role == UserRole.STUDENT and user.student_profile is None:
            raise ValueError("User has no student profile")

        user.role = new_role
        now = datetime.now(timezone.utc)

        if new_role == UserRole.TEACHER:
            assert user.teacher_profile is not None
            user.teacher_profile.approval_status = "approved"
            user.teacher_profile.approved_by = actor.id
            user.teacher_profile.approved_at = now
            user.teacher_profile.rejection_reason = None
            user.status = UserStatus.ACTIVE
        elif new_role == UserRole.STUDENT:
            user.status = UserStatus.ACTIVE
        elif new_role == UserRole.ADMIN:
            user.status = UserStatus.ACTIVE
            user.is_verified = True

        user.updated_at = now
        await db.commit()
        await db.refresh(user)

        return user

    async def change_password(
        self,
        db: AsyncSession,
        user_id: UUID,
        current_password: str,
        new_password: str,
    ) -> bool:
        """Change user password."""
        user = await self.get_by_id(db, user_id)
        if not user:
            return False

        if not pwd_context.verify(current_password, user.password_hash):
            return False

        user.password_hash = pwd_context.hash(new_password)
        user.updated_at = datetime.now(timezone.utc)
        await db.commit()

        return True

    async def list_users(
        self,
        db: AsyncSession,
        role: Optional[UserRole] = None,
        status: Optional[UserStatus] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[User]:
        """List users with optional filters."""
        query = select(User).options(
            selectinload(User.student_profile).selectinload(StudentProfile.institution),
            selectinload(User.teacher_profile).selectinload(TeacherProfile.institution),
        )

        if role:
            query = query.where(User.role == role)
        if status:
            query = query.where(User.status == status)

        query = query.offset(skip).limit(limit).order_by(User.created_at.desc())

        result = await db.execute(query)
        return list(result.scalars().all())

    async def approve_teacher(
        self,
        db: AsyncSession,
        teacher_user_id: UUID,
        admin_user_id: UUID,
    ) -> Optional[TeacherProfile]:
        """Approve a pending teacher account."""
        teacher_profile = await db.execute(
            select(TeacherProfile)
            .join(User, TeacherProfile.user_id == User.id)
            .where(User.id == teacher_user_id, User.role == UserRole.TEACHER)
        )
        teacher_profile = teacher_profile.scalar_one_or_none()

        if not teacher_profile:
            return None

        if teacher_profile.approval_status != "pending":
            return None

        # Update teacher profile
        teacher_profile.approval_status = "approved"
        teacher_profile.approved_by = admin_user_id
        teacher_profile.approved_at = datetime.now(timezone.utc)

        # Update user status to active
        user = await self.get_by_id(db, teacher_user_id)
        if user:
            user.status = UserStatus.ACTIVE
            user.updated_at = datetime.now(timezone.utc)

        await db.commit()
        await db.refresh(teacher_profile)

        return teacher_profile

    async def reject_teacher(
        self,
        db: AsyncSession,
        teacher_user_id: UUID,
        admin_user_id: UUID,
        reason: str,
    ) -> Optional[TeacherProfile]:
        """Reject a pending teacher account."""
        teacher_profile = await db.execute(
            select(TeacherProfile)
            .join(User, TeacherProfile.user_id == User.id)
            .where(User.id == teacher_user_id, User.role == UserRole.TEACHER)
        )
        teacher_profile = teacher_profile.scalar_one_or_none()

        if not teacher_profile:
            return None

        if teacher_profile.approval_status != "pending":
            return None

        # Update teacher profile
        teacher_profile.approval_status = "rejected"
        teacher_profile.approved_by = admin_user_id
        teacher_profile.approved_at = datetime.now(timezone.utc)
        teacher_profile.rejection_reason = reason

        # Update user status to rejected
        user = await self.get_by_id(db, teacher_user_id)
        if user:
            user.status = UserStatus.REJECTED
            user.updated_at = datetime.now(timezone.utc)

        await db.commit()
        await db.refresh(teacher_profile)

        return teacher_profile


def get_user_service() -> UserService:
    """Dependency injection for UserService."""
    return UserService()