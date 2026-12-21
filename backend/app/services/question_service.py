"""
Question Bank Service

Handles question bank CRUD operations, permissions, visibility, and search.
"""
import csv
import hashlib
import io
import enum
from datetime import datetime, timezone
from typing import Optional, List, Tuple, Dict, Any
from uuid import UUID

from sqlalchemy import select, func, or_, and_, desc, asc
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload, joinedload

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
    QuestionApprovalHistory,
    PracticeSession,
    PracticeAttempt,
    PracticeAnswer,
    PracticeSessionStatus,
    PracticeAttemptStatus,
)
from app.models.user import User, UserRole
from app.models.teacher_profile import TeacherProfile
from app.schemas.question import (
    QuestionCategoryCreate,
    QuestionCategoryUpdate,
    QuestionCategoryTree,
    QuestionCreate,
    QuestionUpdate,
    QuestionStatusChange,
    QuestionListParams,
    BulkStatusRequest,
    QuestionOptionCreate,
    QuestionOptionUpdate,
    CodingTestCaseCreate,
    CodingTestCaseUpdate,
    QuestionImportPreview,
    QuestionImportPreviewRow,
    QuestionImportResult,
    QuestionImportTemplate,
    RejectionCategory,
    QuestionApprovalHistoryResponse,
)



class QuestionPermissionError(Exception):
    """Raised when user lacks permission for question operation."""
    pass


class QuestionValidationError(Exception):
    """Raised when question data validation fails."""
    pass


class QuestionService:
    """Service for question bank management operations."""

    # ==================== Category Methods ====================

    async def get_category_by_id(
        self,
        db: AsyncSession,
        category_id: UUID,
    ) -> Optional[QuestionCategory]:
        """Get category by ID."""
        result = await db.execute(
            select(QuestionCategory).where(QuestionCategory.id == category_id)
        )
        return result.scalar_one_or_none()

    async def get_category_by_slug(
        self,
        db: AsyncSession,
        slug: str,
    ) -> Optional[QuestionCategory]:
        """Get category by slug."""
        result = await db.execute(
            select(QuestionCategory).where(QuestionCategory.slug == slug)
        )
        return result.scalar_one_or_none()

    def _build_category_path(self, parent: Optional[QuestionCategory], slug: str) -> str:
        """Build materialized path for category."""
        if parent:
            return f"{parent.path}{slug}/"
        return f"/{slug}/"

    def _calculate_level(self, parent: Optional[QuestionCategory]) -> int:
        """Calculate level based on parent."""
        if parent:
            return parent.level + 1
        return 0

    async def create_category(
        self,
        db: AsyncSession,
        category_data: QuestionCategoryCreate,
    ) -> QuestionCategory:
        """Create a new category."""
        # Validate parent exists
        parent = None
        if category_data.parent_id:
            parent = await self.get_category_by_id(db, category_data.parent_id)
            if not parent:
                raise QuestionValidationError("Parent category not found")
            if not parent.is_active:
                raise QuestionValidationError("Parent category is not active")

        # Generate slug from name if not provided
        slug = category_data.name.lower().replace(" ", "-").replace("_", "-")
        # Remove special chars
        import re
        slug = re.sub(r"[^a-z0-9-]", "", slug)

        # Ensure unique slug
        base_slug = slug
        counter = 1
        while await self.get_category_by_slug(db, slug):
            slug = f"{base_slug}-{counter}"
            counter += 1

        path = self._build_category_path(parent, slug)
        level = self._calculate_level(parent)

        category = QuestionCategory(
            name=category_data.name,
            slug=slug,
            description=category_data.description,
            parent_id=category_data.parent_id,
            path=path,
            level=level,
            sort_order=category_data.sort_order,
            is_active=category_data.is_active,
        )
        db.add(category)
        await db.commit()
        await db.refresh(category)
        return category

    async def update_category(
        self,
        db: AsyncSession,
        category_id: UUID,
        category_data: QuestionCategoryUpdate,
    ) -> Optional[QuestionCategory]:
        """Update category."""
        category = await self.get_category_by_id(db, category_id)
        if not category:
            return None

        update_data = category_data.model_dump(exclude_unset=True)

        # Handle parent change
        if "parent_id" in update_data and update_data["parent_id"] != category.parent_id:
            new_parent_id = update_data["parent_id"]
            if new_parent_id:
                new_parent = await self.get_category_by_id(db, new_parent_id)
                if not new_parent:
                    raise QuestionValidationError("Parent category not found")
                # Prevent circular reference
                if new_parent_id == category.id:
                    raise QuestionValidationError("Category cannot be its own parent")
                # Check if new_parent is a descendant
                current = new_parent
                while current:
                    if current.id == category.id:
                        raise QuestionValidationError("Cannot move category under its own descendant")
                    current = current.parent
                update_data["path"] = self._build_category_path(new_parent, category.slug)
                update_data["level"] = self._calculate_level(new_parent)
            else:
                update_data["path"] = self._build_category_path(None, category.slug)
                update_data["level"] = 0

        for field, value in update_data.items():
            setattr(category, field, value)

        category.updated_at = datetime.now(timezone.utc)
        await db.commit()
        await db.refresh(category)

        # Update children paths if path changed
        if "path" in update_data:
            await self._update_children_paths(db, category)

        return category

    async def _update_children_paths(self, db: AsyncSession, parent: QuestionCategory):
        """Recursively update children paths when parent path changes."""
        result = await db.execute(
            select(QuestionCategory).where(QuestionCategory.parent_id == parent.id)
        )
        children = result.scalars().all()
        for child in children:
            child.path = self._build_category_path(parent, child.slug)
            child.level = self._calculate_level(parent)
            child.updated_at = datetime.now(timezone.utc)
            await self._update_children_paths(db, child)
        await db.commit()

    async def delete_category(
        self,
        db: AsyncSession,
        category_id: UUID,
    ) -> bool:
        """Delete category (only if no children and no questions)."""
        category = await self.get_category_by_id(db, category_id)
        if not category:
            return False

        # Check for children
        result = await db.execute(
            select(func.count()).select_from(QuestionCategory).where(QuestionCategory.parent_id == category_id)
        )
        if result.scalar() > 0:
            raise QuestionValidationError("Cannot delete category with children")

        # Check for questions
        result = await db.execute(
            select(func.count()).select_from(Question).where(Question.category_id == category_id)
        )
        if result.scalar() > 0:
            raise QuestionValidationError("Cannot delete category with questions")

        await db.delete(category)
        await db.commit()
        return True

    async def list_categories(
        self,
        db: AsyncSession,
        parent_id: Optional[UUID] = None,
        is_active: Optional[bool] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[QuestionCategory]:
        """List categories with optional filters."""
        query = select(QuestionCategory)

        if parent_id is not None:
            query = query.where(QuestionCategory.parent_id == parent_id)
        if is_active is not None:
            query = query.where(QuestionCategory.is_active == is_active)

        query = query.order_by(QuestionCategory.sort_order, QuestionCategory.name)
        query = query.offset(skip).limit(limit)

        result = await db.execute(query)
        return list(result.scalars().all())

    async def get_category_tree(
        self,
        db: AsyncSession,
        parent_id: Optional[UUID] = None,
    ) -> List[QuestionCategoryTree]:
        """Get all categories as hierarchical tree.

        Fetches all categories in a single query, then builds the tree
        in-memory using Pydantic models to avoid ORM relationship
        lazy loading issues.
        """
        query = select(QuestionCategory).order_by(QuestionCategory.sort_order, QuestionCategory.name)
        result = await db.execute(query)
        all_categories = list(result.scalars().all())

        # Build parent_id -> children mapping
        children_map = {}
        for cat in all_categories:
            parent_key = cat.parent_id
            if parent_key not in children_map:
                children_map[parent_key] = []
            children_map[parent_key].append(cat)

        # Recursively build tree using Pydantic models
        def build_tree(pid: Optional[UUID]) -> List[QuestionCategoryTree]:
            result = []
            for cat in children_map.get(pid, []):
                result.append(QuestionCategoryTree(
                    id=cat.id,
                    name=cat.name,
                    slug=cat.slug,
                    description=cat.description,
                    parent_id=cat.parent_id,
                    path=cat.path,
                    level=cat.level,
                    sort_order=cat.sort_order,
                    is_active=cat.is_active,
                    created_at=cat.created_at,
                    updated_at=cat.updated_at,
                    children=build_tree(cat.id),
                ))
            return result

        return build_tree(parent_id)

    # ==================== Tag Methods ====================

    async def get_tag_by_id(
        self,
        db: AsyncSession,
        tag_id: UUID,
    ) -> Optional[QuestionTag]:
        """Get tag by ID."""
        result = await db.execute(select(QuestionTag).where(QuestionTag.id == tag_id))
        return result.scalar_one_or_none()

    async def get_tag_by_name(
        self,
        db: AsyncSession,
        name: str,
    ) -> Optional[QuestionTag]:
        """Get tag by name."""
        result = await db.execute(select(QuestionTag).where(QuestionTag.name == name))
        return result.scalar_one_or_none()

    async def create_tag(
        self,
        db: AsyncSession,
        name: str,
        tag_type: str,
        description: Optional[str] = None,
        is_system: bool = False,
        created_by: Optional[UUID] = None,
    ) -> QuestionTag:
        """Create a new tag."""
        existing = await self.get_tag_by_name(db, name)
        if existing:
            raise QuestionValidationError("Tag already exists")

        tag = QuestionTag(
            name=name,
            tag_type=tag_type,
            description=description,
            is_system=is_system,
            created_by=created_by,
        )
        db.add(tag)
        await db.commit()
        await db.refresh(tag)
        return tag

    async def list_tags(
        self,
        db: AsyncSession,
        tag_type: Optional[str] = None,
        is_system: Optional[bool] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[QuestionTag]:
        """List tags with optional filters."""
        query = select(QuestionTag)

        if tag_type:
            query = query.where(QuestionTag.tag_type == tag_type)
        if is_system is not None:
            query = query.where(QuestionTag.is_system == is_system)

        query = query.order_by(QuestionTag.tag_type, QuestionTag.name)
        query = query.offset(skip).limit(limit)

        result = await db.execute(query)
        return list(result.scalars().all())

    async def delete_tag(
        self,
        db: AsyncSession,
        tag_id: UUID,
        current_user: User,
        teacher_profile: Optional[TeacherProfile],
    ) -> bool:
        """Delete a custom tag (only by creator or admin)."""
        tag = await self.get_tag_by_id(db, tag_id)
        if not tag:
            return False

        if tag.is_system:
            raise QuestionValidationError("Cannot delete system tags")

        # Admin can delete any tag
        if current_user.role == UserRole.ADMIN:
            await db.delete(tag)
            await db.commit()
            return True

        # Only creator can delete their custom tag
        if teacher_profile and tag.created_by == teacher_profile.id:
            await db.delete(tag)
            await db.commit()
            return True

        raise QuestionPermissionError("You can only delete your own custom tags")

    async def seed_system_tags(self, db: AsyncSession) -> List[QuestionTag]:
        """Seed system tags (idempotent)."""
        system_tags = [
            # Difficulty
            ("easy", "difficulty", "Easy difficulty (~30-60 sec)", True),
            ("medium", "difficulty", "Medium difficulty (~1-2 min)", True),
            ("hard", "difficulty", "Hard difficulty (~3-5 min)", True),
            # Bloom's Taxonomy
            ("remember", "bloom", "Recall facts and basic concepts", True),
            ("understand", "bloom", "Explain ideas or concepts", True),
            ("apply", "bloom", "Use information in new situations", True),
            ("analyze", "bloom", "Draw connections among ideas", True),
            ("evaluate", "bloom", "Justify a stand or decision", True),
            ("create", "bloom", "Produce new or original work", True),
            # Source
            ("platform", "source", "Official platform content", True),
            ("institution", "source", "Institution-curated content", True),
            ("teacher", "source", "Teacher-created content", True),
            # Skills
            ("aptitude-quant", "skill", "Quantitative Aptitude", True),
            ("aptitude-logical", "skill", "Logical Reasoning", True),
            ("aptitude-verbal", "skill", "Verbal Ability", True),
            ("coding-arrays", "skill", "Arrays & Strings", True),
            ("coding-trees", "skill", "Trees & Graphs", True),
            ("coding-dp", "skill", "Dynamic Programming", True),
        ]

        created = []
        for name, tag_type, description, is_system in system_tags:
            existing = await self.get_tag_by_name(db, name)
            if not existing:
                tag = await self.create_tag(db, name, tag_type, description, is_system)
                created.append(tag)
        return created

    # ==================== Question Permission Helpers ====================

    async def _get_teacher_profile(
        self,
        db: AsyncSession,
        user_id: UUID,
    ) -> Optional[TeacherProfile]:
        """Get teacher profile for user."""
        result = await db.execute(
            select(TeacherProfile).where(TeacherProfile.user_id == user_id)
        )
        return result.scalar_one_or_none()

    async def _can_read_question(
        self,
        question: Question,
        current_user: User,
        teacher_profile: Optional[TeacherProfile],
        db: Optional[AsyncSession] = None,
    ) -> bool:
        """Check if user can read this question."""
        # Admin sees all
        if current_user.role == UserRole.ADMIN:
            return True

        # Platform questions visible to all authenticated users
        if question.visibility == QuestionVisibility.PLATFORM:
            return True

        # Institution questions visible to same institution members
        if question.visibility == QuestionVisibility.INSTITUTION:
            # Institution-owned questions
            if teacher_profile and question.owner_type == "institution" and teacher_profile.institution_id == question.owner_id:
                return True
            # Teacher-owned questions with INSTITUTION visibility - check if owner teacher is in same institution
            if teacher_profile and question.owner_type == "teacher" and db:
                from app.models.teacher_profile import TeacherProfile as TP
                from sqlalchemy import select
                result = await db.execute(
                    select(TP).where(TP.id == question.owner_id)
                )
                owner_teacher = result.scalar_one_or_none()
                if owner_teacher and owner_teacher.institution_id == teacher_profile.institution_id:
                    return True
            # Check if student from same institution (via student profile)
            if current_user.role == UserRole.STUDENT and db:
                from app.models.student_profile import StudentProfile
                from sqlalchemy import select
                result = await db.execute(
                    select(StudentProfile).where(StudentProfile.user_id == current_user.id)
                )
                student_profile = result.scalar_one_or_none()
                if student_profile:
                    # Check institution-owned
                    if question.owner_type == "institution" and student_profile.institution_id == question.owner_id:
                        return True
                    # Check teacher-owned - need to verify owner teacher's institution
                    if question.owner_type == "teacher":
                        from app.models.teacher_profile import TeacherProfile as TP
                        result = await db.execute(
                            select(TP).where(TP.id == question.owner_id)
                        )
                        owner_teacher = result.scalar_one_or_none()
                        if owner_teacher and owner_teacher.institution_id == student_profile.institution_id:
                            return True
            return False

        # Teacher private only visible to owner
        if question.visibility == QuestionVisibility.TEACHER_PRIVATE:
            if teacher_profile and teacher_profile.id == question.owner_id:
                return True
            # Institution admin can see teacher-private in their institution
            if teacher_profile and teacher_profile.institution_id and question.owner_type == "teacher" and db:
                from app.models.teacher_profile import TeacherProfile as TP
                from sqlalchemy import select
                result = await db.execute(
                    select(TP).where(TP.id == question.owner_id)
                )
                owner_teacher = result.scalar_one_or_none()
                if owner_teacher and owner_teacher.institution_id == teacher_profile.institution_id:
                    return True
            return False

        return False

    def _can_modify_question(
        self,
        question: Question,
        current_user: User,
        teacher_profile: Optional[TeacherProfile],
    ) -> bool:
        """Check if user can modify this question."""
        # Admin can modify all
        if current_user.role == UserRole.ADMIN:
            return True

        # Owner can modify own drafts/rejected
        if teacher_profile and teacher_profile.id == question.owner_id:
            return question.status in (QuestionStatus.DRAFT, QuestionStatus.REJECTED)

        # Institution admin can modify institution questions
        if teacher_profile and teacher_profile.institution_id:
            if question.owner_type == "institution" and question.owner_id == teacher_profile.institution_id:
                return True

        return False

    def _can_submit_question(
        self,
        question: Question,
        current_user: User,
        teacher_profile: Optional[TeacherProfile],
    ) -> bool:
        """Check if user can submit question for approval."""
        # Admin auto-approves
        if current_user.role == UserRole.ADMIN:
            return True

        # Owner can submit
        if teacher_profile and teacher_profile.id == question.owner_id:
            return question.status == QuestionStatus.DRAFT

        # Institution admin can submit institution questions
        if teacher_profile and teacher_profile.institution_id:
            if question.owner_type == "institution" and question.owner_id == teacher_profile.institution_id:
                return question.status == QuestionStatus.DRAFT

        return False

    def _can_approve_question(
        self,
        question: Question,
        current_user: User,
        teacher_profile: Optional[TeacherProfile],
    ) -> bool:
        """Check if user can approve/reject question."""
        # Admin can approve all
        if current_user.role == UserRole.ADMIN:
            return True

        # Institution admin can approve institution questions
        if teacher_profile and teacher_profile.institution_id:
            if question.owner_type == "institution" and question.owner_id == teacher_profile.institution_id:
                return True

        return False

    # ==================== Question CRUD Methods ====================

    async def get_question_by_id(
        self,
        db: AsyncSession,
        question_id: UUID,
        include_relations: bool = True,
    ) -> Optional[Question]:
        """Get question by ID with optional relations."""
        query = select(Question).where(Question.id == question_id)

        if include_relations:
            query = query.options(
                selectinload(Question.category),
                selectinload(Question.options),
                selectinload(Question.test_cases),
                selectinload(Question.tags).selectinload(QuestionTagLink.tag),
            )

        result = await db.execute(query)
        return result.scalar_one_or_none()

    async def create_question(
        self,
        db: AsyncSession,
        question_data: QuestionCreate,
        current_user: User,
        teacher_profile: Optional[TeacherProfile] = None,
    ) -> Question:
        """Create a new question (DRAFT status)."""
        # Get teacher profile if not provided
        if not teacher_profile and current_user.role == UserRole.TEACHER:
            teacher_profile = await self._get_teacher_profile(db, current_user.id)

        # Determine ownership and validate visibility
        owner_type, owner_id = self._resolve_ownership(current_user, teacher_profile)
        self._validate_visibility(question_data.visibility, owner_type, owner_id)

        # Validate category
        if question_data.category_id:
            category = await self.get_category_by_id(db, question_data.category_id)
            if not category or not category.is_active:
                raise QuestionValidationError("Invalid or inactive category")

        # Validate tags
        for tag_id in question_data.tag_ids:
            tag = await self.get_tag_by_id(db, tag_id)
            if not tag:
                raise QuestionValidationError(f"Tag {tag_id} not found")

        # Validate question content (options, test cases) based on type
        self._validate_question_content(question_data)

        # Create question
        question = Question(
            title=question_data.title,
            stem=question_data.stem,
            explanation=question_data.explanation,
            question_type=question_data.question_type,
            difficulty=question_data.difficulty,
            category_id=question_data.category_id,
            visibility=question_data.visibility,
            owner_type=owner_type,
            owner_id=owner_id,
            status=QuestionStatus.DRAFT,
            estimated_time_seconds=question_data.estimated_time_seconds,
            points=question_data.points,
            is_important=question_data.is_important,
        )
        db.add(question)
        await db.flush()  # Get ID

        # Add options
        for opt_data in question_data.options:
            option = QuestionOption(
                question_id=question.id,
                text=opt_data.text,
                is_correct=opt_data.is_correct,
                sort_order=opt_data.sort_order,
                explanation=opt_data.explanation,
            )
            db.add(option)

        # Add test cases
        for tc_data in question_data.test_cases:
            test_case = CodingTestCase(
                question_id=question.id,
                input_data=tc_data.input_data,
                expected_output=tc_data.expected_output,
                test_case_type=tc_data.test_case_type,
                sort_order=tc_data.sort_order,
                weight=tc_data.weight,
                time_limit_ms=tc_data.time_limit_ms,
                memory_limit_mb=tc_data.memory_limit_mb,
                description=tc_data.description,
            )
            db.add(test_case)

        # Add tags
        for tag_id in question_data.tag_ids:
            tag_link = QuestionTagLink(
                question_id=question.id,
                tag_id=tag_id,
            )
            db.add(tag_link)

        await db.commit()
        await db.refresh(question)
        return question

    def _resolve_ownership(
        self,
        current_user: User,
        teacher_profile: Optional[TeacherProfile],
    ) -> Tuple[str, Optional[UUID]]:
        """Resolve owner_type and owner_id based on user."""
        if current_user.role == UserRole.ADMIN:
            return "platform", None
        elif teacher_profile:
            return "teacher", teacher_profile.id
        else:
            # Should not happen for valid teacher users
            return "teacher", None

    def _validate_visibility(
        self,
        visibility: QuestionVisibility,
        owner_type: str,
        owner_id: Optional[UUID],
    ):
        """Validate visibility matches owner type."""
        if owner_type == "platform":
            if visibility != QuestionVisibility.PLATFORM:
                raise QuestionValidationError("Platform questions must have PLATFORM visibility")
        elif owner_type == "institution":
            if visibility not in (QuestionVisibility.PLATFORM, QuestionVisibility.INSTITUTION):
                raise QuestionValidationError("Institution questions must have PLATFORM or INSTITUTION visibility")
        elif owner_type == "teacher":
            if visibility not in (QuestionVisibility.TEACHER_PRIVATE, QuestionVisibility.INSTITUTION):
                raise QuestionValidationError("Teacher questions must have TEACHER_PRIVATE or INSTITUTION visibility")

    async def update_question(
        self,
        db: AsyncSession,
        question_id: UUID,
        question_data: QuestionUpdate,
        current_user: User,
        teacher_profile: Optional[TeacherProfile] = None,
    ) -> Optional[Question]:
        """Update question (only DRAFT or REJECTED)."""
        if not teacher_profile and current_user.role == UserRole.TEACHER:
            teacher_profile = await self._get_teacher_profile(db, current_user.id)

        question = await self.get_question_by_id(db, question_id, include_relations=False)
        if not question:
            return None

        # Validate status first (400 for invalid status, even for authorized users)
        if question.status not in (QuestionStatus.DRAFT, QuestionStatus.REJECTED):
            raise QuestionValidationError("Only DRAFT or REJECTED questions can be updated")

        # Check permissions
        if not self._can_modify_question(question, current_user, teacher_profile):
            raise QuestionPermissionError("You don't have permission to modify this question")

        # Validate visibility change
        if question_data.visibility is not None:
            self._validate_visibility(question_data.visibility, question.owner_type, question.owner_id)

        # Validate category
        if question_data.category_id is not None:
            if question_data.category_id:
                category = await self.get_category_by_id(db, question_data.category_id)
                if not category or not category.is_active:
                    raise QuestionValidationError("Invalid or inactive category")

        # Apply updates
        update_data = question_data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(question, field, value)

        question.updated_at = datetime.now(timezone.utc)
        await db.commit()
        await db.refresh(question)
        return question

    async def submit_question(
        self,
        db: AsyncSession,
        question_id: UUID,
        current_user: User,
        teacher_profile: Optional[TeacherProfile] = None,
    ) -> Optional[Question]:
        """Submit question for approval (DRAFT -> PENDING_APPROVAL)."""
        if not teacher_profile and current_user.role == UserRole.TEACHER:
            teacher_profile = await self._get_teacher_profile(db, current_user.id)

        # Load with relations to avoid MissingGreenlet when validating completeness
        question = await self.get_question_by_id(db, question_id, include_relations=True)
        if not question:
            return None

        if not self._can_submit_question(question, current_user, teacher_profile):
            raise QuestionPermissionError("You don't have permission to submit this question")

        if question.status != QuestionStatus.DRAFT:
            raise QuestionValidationError("Only DRAFT questions can be submitted")

        # Validate question has required content based on type
        self._validate_question_completeness(question)

        question.status = QuestionStatus.PENDING_APPROVAL
        question.submitted_by = current_user.id
        question.submitted_at = datetime.now(timezone.utc)
        question.updated_at = datetime.now(timezone.utc)

        await db.commit()
        await db.refresh(question)
        return question

    def _validate_question_content(self, question_data: QuestionCreate):
        """Validate question content (options, test cases) based on question type.

        Called during question creation to return 400 errors instead of 422.
        """
        qtype = question_data.question_type
        options = question_data.options
        test_cases = question_data.test_cases

        if qtype in (QuestionType.MCQ_SINGLE, QuestionType.MCQ_MULTI):
            if len(options) < 2:
                raise QuestionValidationError("MCQ questions require at least 2 options")
            if qtype == QuestionType.MCQ_SINGLE:
                correct_count = sum(1 for opt in options if opt.is_correct)
                if correct_count != 1:
                    raise QuestionValidationError("MCQ_SINGLE requires exactly 1 correct option")
            else:  # MCQ_MULTI
                if not any(opt.is_correct for opt in options):
                    raise QuestionValidationError("MCQ_MULTI requires at least 1 correct option")
        elif qtype == QuestionType.CODING:
            if len(test_cases) == 0:
                raise QuestionValidationError("CODING questions require at least 1 test case")
            # Validate that coding questions don't have options
            if options:
                raise QuestionValidationError("CODING questions cannot have options")
        elif qtype == QuestionType.SUBJECTIVE:
            # Subjective questions shouldn't have options or test cases
            if options:
                raise QuestionValidationError("SUBJECTIVE questions cannot have options")
            if test_cases:
                raise QuestionValidationError("SUBJECTIVE questions cannot have test cases")
        else:
            # For any other type, no options or test cases allowed
            if options:
                raise QuestionValidationError(f"{qtype} questions cannot have options")
            if test_cases:
                raise QuestionValidationError(f"{qtype} questions cannot have test cases")

    def _validate_question_completeness(self, question: Question):
        """Validate question has required content before submission."""
        if question.question_type in (QuestionType.MCQ_SINGLE, QuestionType.MCQ_MULTI):
            if len(question.options) < 2:
                raise QuestionValidationError("MCQ questions require at least 2 options")
            if question.question_type == QuestionType.MCQ_SINGLE:
                correct_count = sum(1 for opt in question.options if opt.is_correct)
                if correct_count != 1:
                    raise QuestionValidationError("MCQ_SINGLE requires exactly 1 correct option")
            else:
                if not any(opt.is_correct for opt in question.options):
                    raise QuestionValidationError("MCQ_MULTI requires at least 1 correct option")
        elif question.question_type == QuestionType.CODING:
            if len(question.test_cases) == 0:
                raise QuestionValidationError("CODING questions require at least 1 test case")

    async def approve_question(
        self,
        db: AsyncSession,
        question_id: UUID,
        current_user: User,
        teacher_profile: Optional[TeacherProfile] = None,
    ) -> Optional[Question]:
        """Approve question (PENDING_APPROVAL -> APPROVED)."""
        if not teacher_profile and current_user.role == UserRole.TEACHER:
            teacher_profile = await self._get_teacher_profile(db, current_user.id)

        question = await self.get_question_by_id(db, question_id, include_relations=False)
        if not question:
            return None

        if not self._can_approve_question(question, current_user, teacher_profile):
            raise QuestionPermissionError("You don't have permission to approve this question")

        if question.status != QuestionStatus.PENDING_APPROVAL:
            raise QuestionValidationError("Only PENDING_APPROVAL questions can be approved")

        previous_status = question.status
        question.status = QuestionStatus.APPROVED
        question.reviewed_by = current_user.id
        question.reviewed_at = datetime.now(timezone.utc)
        question.updated_at = datetime.now(timezone.utc)

        # Record approval history
        history = QuestionApprovalHistory(
            question_id=question.id,
            previous_status=previous_status,
            new_status=QuestionStatus.APPROVED,
            actor_id=current_user.id,
        )
        db.add(history)

        await db.commit()
        await db.refresh(question)
        return question

    async def reject_question(
        self,
        db: AsyncSession,
        question_id: UUID,
        reason: str,
        current_user: User,
        teacher_profile: Optional[TeacherProfile] = None,
        rejection_category: Optional[RejectionCategory] = None,
        rejection_message: Optional[str] = None,
    ) -> Optional[Question]:
        """Reject question (PENDING_APPROVAL -> REJECTED)."""
        if not teacher_profile and current_user.role == UserRole.TEACHER:
            teacher_profile = await self._get_teacher_profile(db, current_user.id)

        question = await self.get_question_by_id(db, question_id, include_relations=False)
        if not question:
            return None

        if not self._can_approve_question(question, current_user, teacher_profile):
            raise QuestionPermissionError("You don't have permission to reject this question")

        if question.status != QuestionStatus.PENDING_APPROVAL:
            raise QuestionValidationError("Only PENDING_APPROVAL questions can be rejected")

        if not reason:
            raise QuestionValidationError("Rejection reason is required")

        previous_status = question.status
        question.status = QuestionStatus.REJECTED
        # Combine legacy reason with structured feedback for backward compatibility
        if rejection_category or rejection_message:
            structured_reason = f"[{rejection_category.value if rejection_category else 'other'}] {reason}"
            if rejection_message:
                structured_reason += f"\n\nDetails: {rejection_message}"
            question.rejection_reason = structured_reason
        else:
            question.rejection_reason = reason
        question.reviewed_by = current_user.id
        question.reviewed_at = datetime.now(timezone.utc)
        question.updated_at = datetime.now(timezone.utc)

        # Record approval history with structured feedback
        history = QuestionApprovalHistory(
            question_id=question.id,
            previous_status=previous_status,
            new_status=QuestionStatus.REJECTED,
            actor_id=current_user.id,
            rejection_category=rejection_category.value if rejection_category else None,
            rejection_message=rejection_message,
        )
        db.add(history)

        await db.commit()
        await db.refresh(question)
        return question

    async def archive_question(
        self,
        db: AsyncSession,
        question_id: UUID,
        current_user: User,
        teacher_profile: Optional[TeacherProfile] = None,
    ) -> Optional[Question]:
        """Archive question (any status -> ARCHIVED)."""
        if not teacher_profile and current_user.role == UserRole.TEACHER:
            teacher_profile = await self._get_teacher_profile(db, current_user.id)

        question = await self.get_question_by_id(db, question_id, include_relations=False)
        if not question:
            return None

        # Check permissions (owner or admin/inst admin)
        if not self._can_modify_question(question, current_user, teacher_profile):
            # Also allow institution admin to archive institution questions
            if not (current_user.role == UserRole.ADMIN or
                    (teacher_profile and teacher_profile.institution_id and
                     question.owner_type == "institution" and question.owner_id == teacher_profile.institution_id)):
                raise QuestionPermissionError("You don't have permission to archive this question")

        question.status = QuestionStatus.ARCHIVED
        question.updated_at = datetime.now(timezone.utc)

        await db.commit()
        await db.refresh(question)
        return question

    async def delete_question(
        self,
        db: AsyncSession,
        question_id: UUID,
        current_user: User,
        teacher_profile: Optional[TeacherProfile] = None,
    ) -> bool:
        """Hard delete question (only DRAFT with no versions)."""
        if not teacher_profile and current_user.role == UserRole.TEACHER:
            teacher_profile = await self._get_teacher_profile(db, current_user.id)

        question = await self.get_question_by_id(db, question_id, include_relations=False)
        if not question:
            return False

        # Validate status first (400 for invalid status)
        if question.status != QuestionStatus.DRAFT:
            raise QuestionValidationError("Only DRAFT questions can be deleted")

        # Only owner can delete own drafts
        if not (teacher_profile and teacher_profile.id == question.owner_id and question.owner_type == "teacher"):
            if current_user.role != UserRole.ADMIN:
                raise QuestionPermissionError("Only owner can delete own draft questions")

        # Check for versions
        result = await db.execute(
            select(func.count()).select_from(Question).where(Question.parent_question_id == question_id)
        )
        if result.scalar() > 0:
            raise QuestionValidationError("Cannot delete question with versions")

        await db.delete(question)
        await db.commit()
        return True

    async def clone_question(
        self,
        db: AsyncSession,
        question_id: UUID,
        current_user: User,
        teacher_profile: Optional[TeacherProfile] = None,
    ) -> Question:
        """Clone question to new DRAFT (different owner)."""
        if not teacher_profile and current_user.role == UserRole.TEACHER:
            teacher_profile = await self._get_teacher_profile(db, current_user.id)

        original = await self.get_question_by_id(db, question_id)
        if not original:
            raise QuestionValidationError("Question not found")

        # Check read permission
        if not await self._can_read_question(original, current_user, teacher_profile, db):
            raise QuestionPermissionError("You don't have permission to read this question")

        # Create new question as draft
        new_owner_type, new_owner_id = self._resolve_ownership(current_user, teacher_profile)

        question = Question(
            title=f"{original.title} (Copy)",
            stem=original.stem,
            explanation=original.explanation,
            question_type=original.question_type,
            difficulty=original.difficulty,
            category_id=original.category_id,
            visibility=QuestionVisibility.TEACHER_PRIVATE,  # Default to private
            owner_type=new_owner_type,
            owner_id=new_owner_id,
            status=QuestionStatus.DRAFT,
            estimated_time_seconds=original.estimated_time_seconds,
            points=original.points,
            is_important=original.is_important,
        )
        db.add(question)
        await db.flush()

        # Copy options
        for opt in original.options:
            new_opt = QuestionOption(
                question_id=question.id,
                text=opt.text,
                is_correct=opt.is_correct,
                sort_order=opt.sort_order,
                explanation=opt.explanation,
            )
            db.add(new_opt)

        # Copy test cases
        for tc in original.test_cases:
            new_tc = CodingTestCase(
                question_id=question.id,
                input_data=tc.input_data,
                expected_output=tc.expected_output,
                test_case_type=tc.test_case_type,
                sort_order=tc.sort_order,
                weight=tc.weight,
                time_limit_ms=tc.time_limit_ms,
                memory_limit_mb=tc.memory_limit_mb,
                description=tc.description,
            )
            db.add(new_tc)

        # Copy tags
        for tag_link in original.tags:
            new_tag_link = QuestionTagLink(
                question_id=question.id,
                tag_id=tag_link.tag_id,
            )
            db.add(new_tag_link)

        await db.commit()
        await db.refresh(question)
        return question

    # ==================== Question List/Search ====================

    async def list_questions(
        self,
        db: AsyncSession,
        params: QuestionListParams,
        current_user: User,
        teacher_profile: Optional[TeacherProfile] = None,
    ) -> Tuple[List[Question], int]:
        """List questions with filters, pagination, and permission filtering."""
        if not teacher_profile and current_user.role == UserRole.TEACHER:
            teacher_profile = await self._get_teacher_profile(db, current_user.id)

        # Get student profile for student users
        student_profile = None
        if current_user.role == UserRole.STUDENT:
            from app.models.student_profile import StudentProfile
            result = await db.execute(
                select(StudentProfile).where(StudentProfile.user_id == current_user.id)
            )
            student_profile = result.scalar_one_or_none()

        # Build base query
        query = select(Question).options(
            selectinload(Question.category),
        )

        # Apply permission filter
        query = self._apply_permission_filter(query, current_user, teacher_profile, student_profile)

        # Apply filters
        if params.q:
            query = query.where(
                or_(
                    Question.title.ilike(f"%{params.q}%"),
                    Question.stem.ilike(f"%{params.q}%"),
                )
            )

        if params.question_type:
            query = query.where(Question.question_type.in_(params.question_type))

        if params.difficulty:
            query = query.where(Question.difficulty.in_(params.difficulty))

        if params.category_id:
            query = query.where(Question.category_id == params.category_id)

        if params.category_path:
            query = query.where(Question.category.has(QuestionCategory.path.like(f"{params.category_path}%")))

        if params.status:
            query = query.where(Question.status.in_(params.status))

        if params.visibility:
            query = query.where(Question.visibility.in_(params.visibility))

        if params.owner_type:
            query = query.where(Question.owner_type == params.owner_type)

        if params.owner_id:
            query = query.where(Question.owner_id == params.owner_id)

        if params.tag_ids:
            for tag_id in params.tag_ids:
                query = query.where(Question.tags.any(QuestionTagLink.tag_id == tag_id))

        if params.is_important is not None:
            query = query.where(Question.is_important == params.is_important)

        if params.has_test_cases is not None:
            if params.has_test_cases:
                query = query.where(Question.question_type == QuestionType.CODING)
                query = query.where(Question.test_cases.any())
            else:
                query = query.where(
                    or_(
                        Question.question_type != QuestionType.CODING,
                        ~Question.test_cases.any(),
                    )
                )

        # Get total count
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await db.execute(count_query)
        total = total_result.scalar()

        # Apply sorting
        sort_column = getattr(Question, params.sort_by, Question.created_at)
        if params.sort_order == "desc":
            query = query.order_by(desc(sort_column))
        else:
            query = query.order_by(asc(sort_column))

        # Apply pagination
        query = query.offset((params.page - 1) * params.page_size).limit(params.page_size)

        result = await db.execute(query)
        questions = list(result.scalars().all())

        return questions, total

    async def get_approval_queue(
        self,
        db: AsyncSession,
        params: QuestionListParams,
        current_user: User,
        teacher_profile: Optional[TeacherProfile] = None,
    ) -> Tuple[List[Question], int]:
        """
        Get approval queue: questions with PENDING_APPROVAL status.

        Applies institution filtering based on user role.
        Only admins and institution admins can access.
        """
        if not teacher_profile and current_user.role == UserRole.TEACHER:
            teacher_profile = await self._get_teacher_profile(db, current_user.id)

        # Check permission: only admins and institution admins can view approval queue
        if current_user.role != UserRole.ADMIN:
            if not teacher_profile or not teacher_profile.institution_id:
                raise QuestionPermissionError("Only admins and institution admins can view approval queue")

        # Force status to PENDING_APPROVAL
        params = params.model_copy(update={"status": [QuestionStatus.PENDING_APPROVAL]})

        # For institution admins, filter to their institution's questions
        if current_user.role != UserRole.ADMIN and teacher_profile and teacher_profile.institution_id:
            # Add institution filter to params
            # We need to filter by owner_id for institution-owned questions
            # and by teacher's institution for teacher-owned questions with INSTITUTION visibility
            pass  # The _apply_permission_filter will handle this

        questions, total = await self.list_questions(db, params, current_user, teacher_profile)
        return questions, total

    async def get_approval_history(
        self,
        db: AsyncSession,
        question_id: UUID,
        current_user: User,
        teacher_profile: Optional[TeacherProfile] = None,
    ) -> List[QuestionApprovalHistory]:
        """
        Get approval history for a question.

        Access controlled: only question owner, admins, and institution admins can view.
        """
        if not teacher_profile and current_user.role == UserRole.TEACHER:
            teacher_profile = await self._get_teacher_profile(db, current_user.id)

        question = await self.get_question_by_id(db, question_id, include_relations=False)
        if not question:
            raise QuestionValidationError("Question not found")

        # Check read permission
        if not await self._can_read_question(question, current_user, teacher_profile, db):
            raise QuestionPermissionError("You don't have permission to view this question's history")

        # For institution admins, ensure they can only view history for their institution's questions
        if current_user.role != UserRole.ADMIN and teacher_profile and teacher_profile.institution_id:
            if question.owner_type == "institution" and question.owner_id != teacher_profile.institution_id:
                raise QuestionPermissionError("You can only view history for your institution's questions")
            elif question.owner_type == "teacher":
                # Check if the teacher owner is in the same institution
                from app.models.teacher_profile import TeacherProfile as TP
                result = await db.execute(
                    select(TP).where(TP.id == question.owner_id)
                )
                owner_teacher = result.scalar_one_or_none()
                if not owner_teacher or owner_teacher.institution_id != teacher_profile.institution_id:
                    raise QuestionPermissionError("You can only view history for your institution's questions")

        # Get approval history
        result = await db.execute(
            select(QuestionApprovalHistory)
            .where(QuestionApprovalHistory.question_id == question_id)
            .order_by(QuestionApprovalHistory.created_at.desc())
        )
        return list(result.scalars().all())

    def _apply_permission_filter(
        self,
        query,
        current_user: User,
        teacher_profile: Optional[TeacherProfile] = None,
        student_profile: Optional["StudentProfile"] = None,
    ):
        """Apply visibility filter based on user permissions."""
        if current_user.role == UserRole.ADMIN:
            return query  # Admin sees all

        conditions = []

        # Platform questions always visible
        conditions.append(Question.visibility == QuestionVisibility.PLATFORM)

        # Institution questions for same institution (teacher)
        if teacher_profile and teacher_profile.institution_id:
            # Institution-owned questions
            conditions.append(
                and_(
                    Question.visibility == QuestionVisibility.INSTITUTION,
                    Question.owner_type == "institution",
                    Question.owner_id == teacher_profile.institution_id,
                )
            )
            # Teacher-owned questions with INSTITUTION visibility where owner teacher is in same institution
            from sqlalchemy import exists
            from app.models.teacher_profile import TeacherProfile as TP
            conditions.append(
                and_(
                    Question.visibility == QuestionVisibility.INSTITUTION,
                    Question.owner_type == "teacher",
                    exists().where(
                        and_(
                            TP.id == Question.owner_id,
                            TP.institution_id == teacher_profile.institution_id,
                        )
                    ),
                )
            )

        # Institution questions for same institution (student)
        if student_profile and student_profile.institution_id:
            # Institution-owned questions
            conditions.append(
                and_(
                    Question.visibility == QuestionVisibility.INSTITUTION,
                    Question.owner_type == "institution",
                    Question.owner_id == student_profile.institution_id,
                )
            )
            # Teacher-owned questions with INSTITUTION visibility where owner teacher is in same institution
            from sqlalchemy import exists
            from app.models.teacher_profile import TeacherProfile as TP
            conditions.append(
                and_(
                    Question.visibility == QuestionVisibility.INSTITUTION,
                    Question.owner_type == "teacher",
                    exists().where(
                        and_(
                            TP.id == Question.owner_id,
                            TP.institution_id == student_profile.institution_id,
                        )
                    ),
                )
            )

        # Teacher private questions for owner
        if teacher_profile:
            conditions.append(
                and_(
                    Question.visibility == QuestionVisibility.TEACHER_PRIVATE,
                    Question.owner_id == teacher_profile.id,
                )
            )

        if conditions:
            query = query.where(or_(*conditions))

        return query

    async def get_question_for_student(
        self,
        db: AsyncSession,
        question_id: UUID,
    ) -> Optional[Question]:
        """Get question for student (excludes correct answers).

        Loads only SAMPLE test cases using filtered relationship loading.
        """
        query = select(Question).where(Question.id == question_id).options(
            selectinload(Question.category),
            selectinload(Question.options),  # Will filter in response
            selectinload(Question.test_cases.and_(
                CodingTestCase.test_case_type == TestCaseType.SAMPLE
            )),
            selectinload(Question.tags).selectinload(QuestionTagLink.tag),
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()

    # ==================== Option Methods ====================

    async def add_option(
        self,
        db: AsyncSession,
        question_id: UUID,
        option_data: "QuestionOptionCreate",
        current_user: User,
        teacher_profile: Optional[TeacherProfile] = None,
    ) -> QuestionOption:
        """Add option to question."""
        if not teacher_profile and current_user.role == UserRole.TEACHER:
            teacher_profile = await self._get_teacher_profile(db, current_user.id)

        question = await self.get_question_by_id(db, question_id, include_relations=False)
        if not question:
            raise QuestionValidationError("Question not found")

        if not self._can_modify_question(question, current_user, teacher_profile):
            raise QuestionPermissionError("You don't have permission to modify this question")

        if question.question_type not in (QuestionType.MCQ_SINGLE, QuestionType.MCQ_MULTI):
            raise QuestionValidationError("Options only allowed for MCQ questions")

        option = QuestionOption(
            question_id=question_id,
            text=option_data.text,
            is_correct=option_data.is_correct,
            sort_order=option_data.sort_order,
            explanation=option_data.explanation,
        )
        db.add(option)
        await db.commit()
        await db.refresh(option)
        return option

    async def update_option(
        self,
        db: AsyncSession,
        option_id: UUID,
        option_data: "QuestionOptionUpdate",
        current_user: User,
        teacher_profile: Optional[TeacherProfile] = None,
    ) -> Optional[QuestionOption]:
        """Update option."""
        if not teacher_profile and current_user.role == UserRole.TEACHER:
            teacher_profile = await self._get_teacher_profile(db, current_user.id)

        result = await db.execute(
            select(QuestionOption).where(QuestionOption.id == option_id)
        )
        option = result.scalar_one_or_none()
        if not option:
            return None

        question = await self.get_question_by_id(db, option.question_id, include_relations=False)
        if not self._can_modify_question(question, current_user, teacher_profile):
            raise QuestionPermissionError("You don't have permission to modify this question")

        update_data = option_data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(option, field, value)

        await db.commit()
        await db.refresh(option)
        return option

    async def delete_option(
        self,
        db: AsyncSession,
        option_id: UUID,
        current_user: User,
        teacher_profile: Optional[TeacherProfile] = None,
    ) -> bool:
        """Delete option."""
        if not teacher_profile and current_user.role == UserRole.TEACHER:
            teacher_profile = await self._get_teacher_profile(db, current_user.id)

        result = await db.execute(
            select(QuestionOption).where(QuestionOption.id == option_id)
        )
        option = result.scalar_one_or_none()
        if not option:
            return False

        question = await self.get_question_by_id(db, option.question_id, include_relations=False)
        if not self._can_modify_question(question, current_user, teacher_profile):
            raise QuestionPermissionError("You don't have permission to modify this question")

        await db.delete(option)
        await db.commit()
        return True

    async def reorder_options(
        self,
        db: AsyncSession,
        question_id: UUID,
        option_orders: List[Tuple[UUID, int]],
        current_user: User,
        teacher_profile: Optional[TeacherProfile] = None,
    ) -> List[QuestionOption]:
        """Reorder options."""
        if not teacher_profile and current_user.role == UserRole.TEACHER:
            teacher_profile = await self._get_teacher_profile(db, current_user.id)

        question = await self.get_question_by_id(db, question_id, include_relations=False)
        if not self._can_modify_question(question, current_user, teacher_profile):
            raise QuestionPermissionError("You don't have permission to modify this question")

        for option_id, sort_order in option_orders:
            result = await db.execute(
                select(QuestionOption).where(
                    and_(QuestionOption.id == option_id, QuestionOption.question_id == question_id)
                )
            )
            option = result.scalar_one_or_none()
            if option:
                option.sort_order = sort_order

        await db.commit()

        # Return updated options
        result = await db.execute(
            select(QuestionOption).where(QuestionOption.question_id == question_id).order_by(QuestionOption.sort_order)
        )
        return list(result.scalars().all())

    # ==================== Test Case Methods ====================

    async def add_test_case(
        self,
        db: AsyncSession,
        question_id: UUID,
        test_case_data: CodingTestCaseCreate,
        current_user: User,
        teacher_profile: Optional[TeacherProfile] = None,
    ) -> CodingTestCase:
        """Add test case to coding question."""
        if not teacher_profile and current_user.role == UserRole.TEACHER:
            teacher_profile = await self._get_teacher_profile(db, current_user.id)

        question = await self.get_question_by_id(db, question_id, include_relations=False)
        if not question:
            raise QuestionValidationError("Question not found")

        if not self._can_modify_question(question, current_user, teacher_profile):
            raise QuestionPermissionError("You don't have permission to modify this question")

        if question.question_type != QuestionType.CODING:
            raise QuestionValidationError("Test cases only allowed for CODING questions")

        test_case = CodingTestCase(
            question_id=question_id,
            input_data=test_case_data.input_data,
            expected_output=test_case_data.expected_output,
            test_case_type=test_case_data.test_case_type,
            sort_order=test_case_data.sort_order,
            weight=test_case_data.weight,
            time_limit_ms=test_case_data.time_limit_ms,
            memory_limit_mb=test_case_data.memory_limit_mb,
            description=test_case_data.description,
        )
        db.add(test_case)
        await db.commit()
        await db.refresh(test_case)
        return test_case

    async def update_test_case(
        self,
        db: AsyncSession,
        test_case_id: UUID,
        test_case_data: CodingTestCaseUpdate,
        current_user: User,
        teacher_profile: Optional[TeacherProfile] = None,
    ) -> Optional[CodingTestCase]:
        """Update test case."""
        if not teacher_profile and current_user.role == UserRole.TEACHER:
            teacher_profile = await self._get_teacher_profile(db, current_user.id)

        result = await db.execute(
            select(CodingTestCase).where(CodingTestCase.id == test_case_id)
        )
        test_case = result.scalar_one_or_none()
        if not test_case:
            return None

        question = await self.get_question_by_id(db, test_case.question_id, include_relations=False)
        if not self._can_modify_question(question, current_user, teacher_profile):
            raise QuestionPermissionError("You don't have permission to modify this question")

        update_data = test_case_data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(test_case, field, value)

        await db.commit()
        await db.refresh(test_case)
        return test_case

    async def delete_test_case(
        self,
        db: AsyncSession,
        test_case_id: UUID,
        current_user: User,
        teacher_profile: Optional[TeacherProfile] = None,
    ) -> bool:
        """Delete test case."""
        if not teacher_profile and current_user.role == UserRole.TEACHER:
            teacher_profile = await self._get_teacher_profile(db, current_user.id)

        result = await db.execute(
            select(CodingTestCase).where(CodingTestCase.id == test_case_id)
        )
        test_case = result.scalar_one_or_none()
        if not test_case:
            return False

        question = await self.get_question_by_id(db, test_case.question_id, include_relations=False)
        if not self._can_modify_question(question, current_user, teacher_profile):
            raise QuestionPermissionError("You don't have permission to modify this question")

        await db.delete(test_case)
        await db.commit()
        return True

    # ==================== Bulk Operations ====================

    async def bulk_status_change(
        self,
        db: AsyncSession,
        request: BulkStatusRequest,
        current_user: User,
        teacher_profile: Optional[TeacherProfile] = None,
    ) -> Tuple[List[UUID], List[dict]]:
        """Bulk change question status."""
        if not teacher_profile and current_user.role == UserRole.TEACHER:
            teacher_profile = await self._get_teacher_profile(db, current_user.id)

        successful = []
        failed = []

        for question_id in request.question_ids:
            try:
                # Load relations for validation (options, test_cases needed for submit validation)
                question = await self.get_question_by_id(db, question_id, include_relations=True)
                if not question:
                    failed.append({"question_id": str(question_id), "error": "Not found"})
                    continue

                # Check permissions based on action
                if request.action == "submit":
                    if not self._can_submit_question(question, current_user, teacher_profile):
                        raise QuestionPermissionError("Permission denied")
                    await self.submit_question(db, question_id, current_user, teacher_profile)
                elif request.action == "approve":
                    if not self._can_approve_question(question, current_user, teacher_profile):
                        raise QuestionPermissionError("Permission denied")
                    await self.approve_question(db, question_id, current_user, teacher_profile)
                elif request.action == "reject":
                    if not self._can_approve_question(question, current_user, teacher_profile):
                        raise QuestionPermissionError("Permission denied")
                    if not request.reason:
                        raise QuestionValidationError("Rejection reason required")
                    await self.reject_question(db, question_id, request.reason, current_user, teacher_profile)
                elif request.action == "archive":
                    if not self._can_modify_question(question, current_user, teacher_profile):
                        raise QuestionPermissionError("Permission denied")
                    await self.archive_question(db, question_id, current_user, teacher_profile)

                successful.append(question_id)
            except Exception as e:
                failed.append({"question_id": str(question_id), "error": str(e)})

        return successful, failed

    # ==================== Bulk Import Methods ====================

    def get_import_template(self) -> QuestionImportTemplate:
        """Get the import template with column definitions."""
        columns = [
            # Common required columns
            "title",
            "stem",
            "question_type",
            "difficulty",
            "explanation",
            "category_id",
            "estimated_time_seconds",
            "points",
            "is_important",
            "visibility",
            "tags",
            # MCQ columns (up to 5 options)
            "option_1_text",
            "option_1_correct",
            "option_1_explanation",
            "option_2_text",
            "option_2_correct",
            "option_2_explanation",
            "option_3_text",
            "option_3_correct",
            "option_3_explanation",
            "option_4_text",
            "option_4_correct",
            "option_4_explanation",
            "option_5_text",
            "option_5_correct",
            "option_5_explanation",
            # Coding columns (up to 3 test cases)
            "test_case_1_input",
            "test_case_1_expected",
            "test_case_1_type",
            "test_case_1_weight",
            "test_case_1_time_limit_ms",
            "test_case_1_memory_limit_mb",
            "test_case_1_description",
            "test_case_2_input",
            "test_case_2_expected",
            "test_case_2_type",
            "test_case_2_weight",
            "test_case_2_time_limit_ms",
            "test_case_2_memory_limit_mb",
            "test_case_2_description",
            "test_case_3_input",
            "test_case_3_expected",
            "test_case_3_type",
            "test_case_3_weight",
            "test_case_3_time_limit_ms",
            "test_case_3_memory_limit_mb",
            "test_case_3_description",
        ]

        column_descriptions = {
            "title": "Short question identifier (required, max 300 chars)",
            "stem": "Question body/statement (required, markdown supported)",
            "question_type": "Question type: mcq_single, mcq_multi, coding, subjective (required)",
            "difficulty": "Difficulty level: easy, medium, hard (default: medium)",
            "explanation": "Answer explanation (markdown supported)",
            "category_id": "Category UUID (optional)",
            "estimated_time_seconds": "Estimated time to solve in seconds (default: 60)",
            "points": "Points for this question (default: 1)",
            "is_important": "Important placement question flag (default: false)",
            "visibility": "Visibility: platform, institution, teacher_private (default: teacher_private)",
            "tags": "Comma-separated tag names (e.g., 'easy,arrays,platform')",
            "option_1_text": "MCQ option 1 text",
            "option_1_correct": "MCQ option 1 correctness (true/false)",
            "option_1_explanation": "MCQ option 1 explanation",
            "option_2_text": "MCQ option 2 text",
            "option_2_correct": "MCQ option 2 correctness (true/false)",
            "option_2_explanation": "MCQ option 2 explanation",
            "option_3_text": "MCQ option 3 text",
            "option_3_correct": "MCQ option 3 correctness (true/false)",
            "option_3_explanation": "MCQ option 3 explanation",
            "option_4_text": "MCQ option 4 text",
            "option_4_correct": "MCQ option 4 correctness (true/false)",
            "option_4_explanation": "MCQ option 4 explanation",
            "option_5_text": "MCQ option 5 text",
            "option_5_correct": "MCQ option 5 correctness (true/false)",
            "option_5_explanation": "MCQ option 5 explanation",
            "test_case_1_input": "Coding test case 1 input (JSON string)",
            "test_case_1_expected": "Coding test case 1 expected output (JSON string)",
            "test_case_1_type": "Test case type: sample, hidden, edge (default: hidden)",
            "test_case_1_weight": "Test case weight for scoring (default: 1)",
            "test_case_1_time_limit_ms": "Time limit in milliseconds (default: 2000)",
            "test_case_1_memory_limit_mb": "Memory limit in MB (default: 256)",
            "test_case_1_description": "Description for sample test cases",
            "test_case_2_input": "Coding test case 2 input (JSON string)",
            "test_case_2_expected": "Coding test case 2 expected output (JSON string)",
            "test_case_2_type": "Test case type: sample, hidden, edge (default: hidden)",
            "test_case_2_weight": "Test case weight for scoring (default: 1)",
            "test_case_2_time_limit_ms": "Time limit in milliseconds (default: 2000)",
            "test_case_2_memory_limit_mb": "Memory limit in MB (default: 256)",
            "test_case_2_description": "Description for sample test cases",
            "test_case_3_input": "Coding test case 3 input (JSON string)",
            "test_case_3_expected": "Coding test case 3 expected output (JSON string)",
            "test_case_3_type": "Test case type: sample, hidden, edge (default: hidden)",
            "test_case_3_weight": "Test case weight for scoring (default: 1)",
            "test_case_3_time_limit_ms": "Time limit in milliseconds (default: 2000)",
            "test_case_3_memory_limit_mb": "Memory limit in MB (default: 256)",
            "test_case_3_description": "Description for sample test cases",
        }

        example_row = {
            "title": "Two Sum Problem",
            "stem": "Given an array of integers, return indices of the two numbers such that they add up to a specific target.",
            "question_type": "coding",
            "difficulty": "easy",
            "explanation": "Use a hash map to store complements.",
            "category_id": "",
            "estimated_time_seconds": "300",
            "points": "5",
            "is_important": "false",
            "visibility": "institution",
            "tags": "easy,arrays,platform",
            "test_case_1_input": '{"nums": [2,7,11,15], "target": 9}',
            "test_case_1_expected": '[0,1]',
            "test_case_1_type": "sample",
            "test_case_1_weight": "1",
            "test_case_1_time_limit_ms": "2000",
            "test_case_1_memory_limit_mb": "256",
            "test_case_1_description": "Example case",
            "test_case_2_input": '{"nums": [3,2,4], "target": 6}',
            "test_case_2_expected": '[1,2]',
            "test_case_2_type": "hidden",
            "test_case_2_weight": "2",
            "test_case_2_time_limit_ms": "2000",
            "test_case_2_memory_limit_mb": "256",
        }

        required_columns = ["title", "stem", "question_type"]
        mcq_columns = [c for c in columns if c.startswith("option_")]
        coding_columns = [c for c in columns if c.startswith("test_case_")]
        subjective_columns = []  # No special columns for subjective

        return QuestionImportTemplate(
            columns=columns,
            example_row=example_row,
            column_descriptions=column_descriptions,
            required_columns=required_columns,
            mcq_columns=mcq_columns,
            coding_columns=coding_columns,
            subjective_columns=subjective_columns,
        )

    def _compute_stem_hash(self, stem: str, question_type: str, owner_id: Optional[UUID]) -> str:
        """Compute a hash for duplicate detection based on stem, type, and owner."""
        content = f"{stem.strip().lower()}|{question_type}|{owner_id or ''}"
        return hashlib.sha256(content.encode()).hexdigest()[:16]

    async def _parse_import_file(
        self,
        file_content: bytes,
        filename: str,
    ) -> List[Dict[str, Any]]:
        """Parse CSV or Excel file and return list of row dictionaries.

        Ensures all values are strings (empty string for missing/None values)
        to prevent AttributeError when calling .strip() in validation.
        """
        rows = []

        if filename.lower().endswith('.csv'):
            # Parse CSV
            content = file_content.decode('utf-8-sig')  # Handle BOM
            reader = csv.DictReader(io.StringIO(content))
            for row in reader:
                # Clean up keys and values - ensure all values are strings
                cleaned_row = {}
                for k, v in row.items():
                    key = k.strip() if k else ""
                    # Convert None to empty string, strip strings, convert other types to string
                    if v is None:
                        value = ""
                    elif isinstance(v, str):
                        value = v.strip()
                    else:
                        value = str(v).strip()
                    cleaned_row[key] = value
                rows.append(cleaned_row)
        elif filename.lower().endswith(('.xlsx', '.xls')):
            # Parse Excel using openpyxl
            try:
                import openpyxl
            except ImportError:
                raise QuestionValidationError("openpyxl is required for Excel import. Install with: pip install openpyxl")

            workbook = openpyxl.load_workbook(io.BytesIO(file_content), read_only=True)
            sheet = workbook.active

            headers = []
            for i, row in enumerate(sheet.iter_rows(values_only=True)):
                if i == 0:
                    headers = [str(cell).strip() if cell else "" for cell in row]
                else:
                    row_dict = {}
                    for j, cell in enumerate(row):
                        if j < len(headers) and headers[j]:
                            # Ensure value is always a string
                            if cell is None:
                                value = ""
                            else:
                                value = str(cell).strip()
                            row_dict[headers[j]] = value
                    if any(row_dict.values()):  # Skip empty rows
                        rows.append(row_dict)

            workbook.close()
        else:
            raise QuestionValidationError("Unsupported file format. Use CSV or Excel (.xlsx, .xls)")

        return rows

    async def _validate_import_row(
        self,
        db: AsyncSession,
        row: Dict[str, Any],
        row_number: int,
        current_user: User,
        teacher_profile: Optional[TeacherProfile],
    ) -> Tuple[bool, List[str], List[str], Dict[str, Any]]:
        """Validate a single import row. Returns (is_valid, errors, warnings, parsed_data)."""
        errors = []
        warnings = []
        parsed = {}

        # Required fields
        title = row.get("title", "").strip()
        stem = row.get("stem", "").strip()
        question_type_str = row.get("question_type", "").strip().lower()

        if not title:
            errors.append("title is required")
        if not stem:
            errors.append("stem is required")
        if not question_type_str:
            errors.append("question_type is required")
        elif question_type_str not in ("mcq_single", "mcq_multi", "coding", "subjective"):
            errors.append(f"Invalid question_type: {question_type_str}. Must be one of: mcq_single, mcq_multi, coding, subjective")

        if errors:
            return False, errors, warnings, parsed

        # Parse question type
        question_type = QuestionType(question_type_str)

        # Parse difficulty
        difficulty = row.get("difficulty", "medium").strip().lower()
        if difficulty not in ("easy", "medium", "hard"):
            warnings.append(f"Invalid difficulty '{difficulty}', using 'medium'")
            difficulty = "medium"

        # Parse visibility
        visibility_str = row.get("visibility", "teacher_private").strip().lower()
        try:
            visibility = QuestionVisibility(visibility_str)
        except ValueError:
            warnings.append(f"Invalid visibility '{visibility_str}', using 'teacher_private'")
            visibility = QuestionVisibility.TEACHER_PRIVATE

        # Validate visibility matches owner type
        owner_type, owner_id = self._resolve_ownership(current_user, teacher_profile)
        try:
            self._validate_visibility(visibility, owner_type, owner_id)
        except QuestionValidationError as e:
            errors.append(str(e))

        # Parse optional fields
        explanation = row.get("explanation", "").strip() or None

        category_id_str = row.get("category_id", "").strip()
        category_id = UUID(category_id_str) if category_id_str else None

        # Validate category exists and is active (if provided)
        if category_id:
            category = await self.get_category_by_id(db, category_id)
            if not category or not category.is_active:
                errors.append("Invalid or inactive category")

        try:
            estimated_time_seconds = int(row.get("estimated_time_seconds", 60))
            if estimated_time_seconds < 10 or estimated_time_seconds > 3600:
                warnings.append(f"estimated_time_seconds {estimated_time_seconds} out of range [10, 3600], using 60")
                estimated_time_seconds = 60
        except (ValueError, TypeError):
            warnings.append("Invalid estimated_time_seconds, using 60")
            estimated_time_seconds = 60

        try:
            points = int(row.get("points", 1))
            if points < 1 or points > 100:
                warnings.append(f"points {points} out of range [1, 100], using 1")
                points = 1
        except (ValueError, TypeError):
            warnings.append("Invalid points, using 1")
            points = 1

        is_important = row.get("is_important", "false").strip().lower() in ("true", "1", "yes")

        # Parse tags
        tags_str = row.get("tags", "").strip()
        tag_names = [t.strip() for t in tags_str.split(",") if t.strip()] if tags_str else []

        # Type-specific validation
        options = []
        test_cases = []

        if question_type in (QuestionType.MCQ_SINGLE, QuestionType.MCQ_MULTI):
            # Parse options (up to 5)
            for i in range(1, 6):
                text = row.get(f"option_{i}_text", "").strip()
                if text:
                    correct_str = row.get(f"option_{i}_correct", "").strip().lower()
                    is_correct = correct_str in ("true", "1", "yes") if correct_str else False
                    explanation_opt = row.get(f"option_{i}_explanation", "").strip() or None
                    options.append({
                        "text": text,
                        "is_correct": is_correct,
                        "explanation": explanation_opt,
                        "sort_order": i,
                    })

            # Validate MCQ options
            if len(options) < 2:
                errors.append(f"MCQ questions require at least 2 options, found {len(options)}")
            if question_type == QuestionType.MCQ_SINGLE:
                correct_count = sum(1 for opt in options if opt["is_correct"])
                if correct_count != 1:
                    errors.append(f"MCQ_SINGLE requires exactly 1 correct option, found {correct_count}")
            else:  # MCQ_MULTI
                if not any(opt["is_correct"] for opt in options):
                    errors.append("MCQ_MULTI requires at least 1 correct option")

        elif question_type == QuestionType.CODING:
            # Parse test cases (up to 3)
            for i in range(1, 4):
                input_data = row.get(f"test_case_{i}_input", "").strip()
                expected_output = row.get(f"test_case_{i}_expected", "").strip()
                if input_data or expected_output:
                    if not input_data:
                        errors.append(f"test_case_{i}_input is required when test_case_{i}_expected is provided")
                    if not expected_output:
                        errors.append(f"test_case_{i}_expected is required when test_case_{i}_input is provided")

                    test_type_str = row.get(f"test_case_{i}_type", "hidden").strip().lower()
                    try:
                        test_type = TestCaseType(test_type_str)
                    except ValueError:
                        warnings.append(f"Invalid test_case_{i}_type '{test_type_str}', using 'hidden'")
                        test_type = TestCaseType.HIDDEN

                    try:
                        weight = int(row.get(f"test_case_{i}_weight", 1))
                        if weight < 1 or weight > 10:
                            warnings.append(f"test_case_{i}_weight {weight} out of range [1, 10], using 1")
                            weight = 1
                    except (ValueError, TypeError):
                        weight = 1

                    try:
                        time_limit_ms = int(row.get(f"test_case_{i}_time_limit_ms", 2000))
                        if time_limit_ms < 100 or time_limit_ms > 30000:
                            warnings.append(f"test_case_{i}_time_limit_ms {time_limit_ms} out of range [100, 30000], using 2000")
                            time_limit_ms = 2000
                    except (ValueError, TypeError):
                        time_limit_ms = 2000

                    try:
                        memory_limit_mb = int(row.get(f"test_case_{i}_memory_limit_mb", 256))
                        if memory_limit_mb < 64 or memory_limit_mb > 1024:
                            warnings.append(f"test_case_{i}_memory_limit_mb {memory_limit_mb} out of range [64, 1024], using 256")
                            memory_limit_mb = 256
                    except (ValueError, TypeError):
                        memory_limit_mb = 256

                    description = row.get(f"test_case_{i}_description", "").strip() or None

                    test_cases.append({
                        "input_data": input_data,
                        "expected_output": expected_output,
                        "test_case_type": test_type,
                        "weight": weight,
                        "time_limit_ms": time_limit_ms,
                        "memory_limit_mb": memory_limit_mb,
                        "description": description,
                        "sort_order": i,
                    })

            if len(test_cases) == 0:
                errors.append("CODING questions require at least 1 test case")

        elif question_type == QuestionType.SUBJECTIVE:
            # Subjective questions should not have options or test cases
            for i in range(1, 6):
                if row.get(f"option_{i}_text", "").strip():
                    warnings.append(f"SUBJECTIVE questions ignore option_{i}_text")
            for i in range(1, 4):
                if row.get(f"test_case_{i}_input", "").strip() or row.get(f"test_case_{i}_expected", "").strip():
                    warnings.append(f"SUBJECTIVE questions ignore test_case_{i}")

        is_valid = len(errors) == 0

        parsed = {
            "title": title,
            "stem": stem,
            "question_type": question_type,
            "difficulty": difficulty,
            "explanation": explanation,
            "category_id": category_id,
            "visibility": visibility,
            "estimated_time_seconds": estimated_time_seconds,
            "points": points,
            "is_important": is_important,
            "tag_names": tag_names,
            "options": options,
            "test_cases": test_cases,
        }

        return is_valid, errors, warnings, parsed

    async def preview_import(
        self,
        db: AsyncSession,
        file_content: bytes,
        filename: str,
        current_user: User,
        teacher_profile: Optional[TeacherProfile] = None,
    ) -> QuestionImportPreview:
        """Preview import: parse and validate file without creating questions."""
        rows = await self._parse_import_file(file_content, filename)

        preview_rows = []
        valid_count = 0
        invalid_count = 0

        # Get columns from first row
        columns_detected = list(rows[0].keys()) if rows else []
        template = self.get_import_template()
        missing_required = [c for c in template.required_columns if c not in columns_detected]

        for i, row in enumerate(rows, 1):
            is_valid, errors, warnings, parsed = await self._validate_import_row(db, row, i, current_user, teacher_profile)

            if is_valid:
                valid_count += 1
            else:
                invalid_count += 1

            preview_rows.append(QuestionImportPreviewRow(
                row_number=i,
                data=row,
                is_valid=is_valid,
                errors=errors,
                warnings=warnings,
            ))

        return QuestionImportPreview(
            total_rows=len(rows),
            valid_rows=valid_count,
            invalid_rows=invalid_count,
            rows=preview_rows,
            columns_detected=columns_detected,
            missing_required_columns=missing_required,
        )

    async def bulk_import_questions(
        self,
        db: AsyncSession,
        file_content: bytes,
        filename: str,
        current_user: User,
        teacher_profile: Optional[TeacherProfile] = None,
    ) -> QuestionImportResult:
        """Bulk import questions from CSV/Excel with transaction rollback on failure."""
        # Check student permission - only teachers, admins can import
        if current_user.role == UserRole.STUDENT:
            raise QuestionPermissionError("Students cannot import questions")

        # Parse and validate all rows first
        preview = await self.preview_import(db, file_content, filename, current_user, teacher_profile)

        if preview.valid_rows == 0:
            return QuestionImportResult(
                accepted=0,
                rejected=[{"row": r.row_number, "errors": r.errors, "data": r.data} for r in preview.rows if not r.is_valid],
                questions=[],
            )

        # Get owner info
        owner_type, owner_id = self._resolve_ownership(current_user, teacher_profile)

        # Check for duplicates within the import and against existing questions
        stem_hashes_in_import = set()
        existing_hashes = set()

        # Get existing stem hashes for this owner
        existing_questions = await db.execute(
            select(Question.stem, Question.question_type).where(
                and_(
                    Question.owner_type == owner_type,
                    Question.owner_id == owner_id,
                )
            )
        )
        for stem, qtype in existing_questions:
            existing_hashes.add(self._compute_stem_hash(stem, qtype.value, owner_id))

        rejected = []
        created_question_ids = []

        # Process valid rows in a transaction
        try:
            for row_preview in preview.rows:
                if not row_preview.is_valid:
                    rejected.append({
                        "row": row_preview.row_number,
                        "errors": row_preview.errors,
                        "data": row_preview.data,
                    })
                    continue

                # Re-validate and parse (could cache from preview but re-doing for safety)
                is_valid, errors, warnings, parsed = await self._validate_import_row(
                    db, row_preview.data, row_preview.row_number, current_user, teacher_profile
                )

                if not is_valid:
                    rejected.append({
                        "row": row_preview.row_number,
                        "errors": errors,
                        "data": row_preview.data,
                    })
                    continue

                # Check duplicate within import
                stem_hash = self._compute_stem_hash(
                    parsed["stem"],
                    parsed["question_type"].value,
                    owner_id
                )
                if stem_hash in stem_hashes_in_import:
                    rejected.append({
                        "row": row_preview.row_number,
                        "errors": ["Duplicate stem within import (same question type and owner)"],
                        "data": row_preview.data,
                    })
                    continue
                stem_hashes_in_import.add(stem_hash)

                # Check duplicate against existing questions
                if stem_hash in existing_hashes:
                    rejected.append({
                        "row": row_preview.row_number,
                        "errors": ["Question with same stem, type, and owner already exists"],
                        "data": row_preview.data,
                    })
                    continue

                # Create question using existing create_question logic
                # Build QuestionCreate object
                from app.schemas.question import (
                    QuestionCreate,
                    QuestionOptionCreate,
                    CodingTestCaseCreate,
                )

                # Resolve tag IDs from names
                tag_ids = []
                for tag_name in parsed["tag_names"]:
                    tag = await self.get_tag_by_name(db, tag_name)
                    if tag:
                        tag_ids.append(tag.id)
                    else:
                        # Create custom tag if it doesn't exist and user is teacher
                        if teacher_profile:
                            try:
                                tag = await self.create_tag(
                                    db, tag_name, "topic", f"Imported tag: {tag_name}",
                                    is_system=False, created_by=teacher_profile.id
                                )
                                tag_ids.append(tag.id)
                            except QuestionValidationError:
                                pass  # Tag might have been created concurrently

                question_create = QuestionCreate(
                    title=parsed["title"],
                    stem=parsed["stem"],
                    explanation=parsed["explanation"],
                    question_type=parsed["question_type"],
                    difficulty=parsed["difficulty"],
                    category_id=parsed["category_id"],
                    visibility=parsed["visibility"],
                    estimated_time_seconds=parsed["estimated_time_seconds"],
                    points=parsed["points"],
                    is_important=parsed["is_important"],
                    options=[
                        QuestionOptionCreate(**opt) for opt in parsed["options"]
                    ],
                    test_cases=[
                        CodingTestCaseCreate(**tc) for tc in parsed["test_cases"]
                    ],
                    tag_ids=tag_ids,
                )

                question = await self.create_question(db, question_create, current_user, teacher_profile)
                created_question_ids.append(question.id)
                existing_hashes.add(stem_hash)

            await db.commit()

        except Exception as e:
            await db.rollback()
            # If we get here, something went wrong - reject all
            return QuestionImportResult(
                accepted=0,
                rejected=[{"row": r.row_number, "errors": [f"Transaction failed: {str(e)}"], "data": r.data} for r in preview.rows if r.is_valid],
                questions=[],
            )

        return QuestionImportResult(
            accepted=len(created_question_ids),
            rejected=rejected,
            questions=created_question_ids,
        )

    # ==================== Practice Session Methods ====================

    def _validate_student(self, current_user: User):
        """Ensure current user is a student."""
        if current_user.role != UserRole.STUDENT:
            raise QuestionPermissionError("Only students can access practice sessions")

    async def _get_student_profile(
        self,
        db: AsyncSession,
        student_id: UUID,
    ) -> Optional["StudentProfile"]:
        """Get student profile for user."""
        from app.models.student_profile import StudentProfile
        result = await db.execute(
            select(StudentProfile).where(StudentProfile.user_id == student_id)
        )
        return result.scalar_one_or_none()

    async def _get_eligible_questions(
        self,
        db: AsyncSession,
        student_id: UUID,
        filters: Optional[dict],
        exclude_question_ids: List[UUID],
    ) -> List[Question]:
        """Get questions eligible for practice based on filters and visibility."""
        from app.models.student_profile import StudentProfile

        # Get student profile for institution filtering
        student_profile = await self._get_student_profile(db, student_id)

        # Build base query for approved questions only
        query = select(Question).where(Question.status == QuestionStatus.APPROVED).options(
            selectinload(Question.category),
            selectinload(Question.options),
            selectinload(Question.test_cases.and_(CodingTestCase.test_case_type == TestCaseType.SAMPLE)),
            selectinload(Question.tags).selectinload(QuestionTagLink.tag),
        )

        # Apply visibility filter for student
        query = self._apply_student_visibility_filter(query, student_id, student_profile)

        # Apply filters
        if filters:
            # Difficulty filter
            if filters.get("difficulty"):
                difficulties = filters["difficulty"]
                if isinstance(difficulties, str):
                    difficulties = [difficulties]
                query = query.where(Question.difficulty.in_(difficulties))

            # Question type filter
            if filters.get("question_types"):
                qtypes = filters["question_types"]
                if isinstance(qtypes, str):
                    qtypes = [qtypes]
                query = query.where(Question.question_type.in_([QuestionType(qt) for qt in qtypes]))

            # Category filter (match path prefix)
            if filters.get("category_ids"):
                category_ids = filters["category_ids"]
                if isinstance(category_ids, str):
                    category_ids = [category_ids]
                # For simplicity, use exact match; could expand to subtree
                query = query.where(Question.category_id.in_([UUID(cid) for cid in category_ids]))

            # Category path filter
            if filters.get("category_path"):
                query = query.where(Question.category.has(QuestionCategory.path.like(f"{filters['category_path']}%")))

            # Tag filter
            if filters.get("tag_ids"):
                for tag_id in filters["tag_ids"]:
                    query = query.where(Question.tags.any(QuestionTagLink.tag_id == UUID(tag_id)))

            # Max questions - we'll limit in Python after randomization
            # Time limit - handled at session level

        # Exclude already attempted questions
        if exclude_question_ids:
            query = query.where(~Question.id.in_(exclude_question_ids))

        # Randomize and limit
        # Use RANDOM() for SQLite/PostgreSQL compatibility
        from sqlalchemy import text
        query = query.order_by(text("RANDOM()"))

        max_questions = filters.get("max_questions", 10) if filters else 10
        query = query.limit(max_questions)

        result = await db.execute(query)
        return list(result.scalars().all())

    def _apply_student_visibility_filter(
        self,
        query,
        student_id: UUID,
        student_profile: Optional["StudentProfile"],
    ):
        """Apply visibility filter for student access to questions."""
        from sqlalchemy import or_, and_, exists
        from app.models.teacher_profile import TeacherProfile as TP

        conditions = []

        # Platform questions always visible
        conditions.append(Question.visibility == QuestionVisibility.PLATFORM)

        # Institution questions for student's institution
        if student_profile and student_profile.institution_id:
            # Institution-owned questions
            conditions.append(
                and_(
                    Question.visibility == QuestionVisibility.INSTITUTION,
                    Question.owner_type == "institution",
                    Question.owner_id == student_profile.institution_id,
                )
            )
            # Teacher-owned questions with INSTITUTION visibility where owner teacher is in same institution
            conditions.append(
                and_(
                    Question.visibility == QuestionVisibility.INSTITUTION,
                    Question.owner_type == "teacher",
                    exists().where(
                        and_(
                            TP.id == Question.owner_id,
                            TP.institution_id == student_profile.institution_id,
                        )
                    ),
                )
            )

        if conditions:
            query = query.where(or_(*conditions))

        return query

    def _score_answer(
        self,
        question: Question,
        answer_data: dict,
    ) -> Tuple[bool, Optional[float], Optional[dict]]:
        """Score an answer based on question type. Returns (is_correct, score, scoring_details)."""
        qtype = question.question_type

        if qtype == QuestionType.MCQ_SINGLE:
            return self._score_mcq_single(question, answer_data)
        elif qtype == QuestionType.MCQ_MULTI:
            return self._score_mcq_multi(question, answer_data)
        elif qtype == QuestionType.CODING:
            return self._score_coding(question, answer_data)
        elif qtype == QuestionType.SUBJECTIVE:
            return self._score_subjective(question, answer_data)
        else:
            return False, 0.0, {"error": "Unknown question type"}

    def _score_mcq_single(
        self,
        question: Question,
        answer_data: dict,
    ) -> Tuple[bool, Optional[float], Optional[dict]]:
        """Score MCQ single answer."""
        selected = answer_data.get("selected_option")
        if not selected:
            return False, 0.0, {"error": "No option selected"}

        # Find the correct option
        correct_option = next((opt for opt in question.options if opt.is_correct), None)
        if not correct_option:
            return False, 0.0, {"error": "No correct option defined"}

        is_correct = str(selected) == str(correct_option.id)
        score = 1.0 if is_correct else 0.0

        return is_correct, score, {
            "selected_option_id": str(selected),
            "correct_option_id": str(correct_option.id),
            "explanation": correct_option.explanation,
        }

    def _score_mcq_multi(
        self,
        question: Question,
        answer_data: dict,
    ) -> Tuple[bool, Optional[float], Optional[dict]]:
        """Score MCQ multiple answer."""
        selected = answer_data.get("selected_options", [])
        if not isinstance(selected, list):
            selected = [selected] if selected else []

        # Get all correct option IDs
        correct_ids = {str(opt.id) for opt in question.options if opt.is_correct}
        selected_ids = {str(s) for s in selected}

        # Full credit only if exactly matches
        is_correct = selected_ids == correct_ids

        # Partial credit: proportion of correct selections
        if correct_ids:
            correct_selected = len(selected_ids & correct_ids)
            incorrect_selected = len(selected_ids - correct_ids)
            max_possible = len(correct_ids)
            # Score = (correct - incorrect/2) / max_possible, floored at 0
            partial = max(0, (correct_selected - incorrect_selected * 0.5) / max_possible)
            score = 1.0 if is_correct else partial
        else:
            score = 0.0

        return is_correct, score, {
            "selected_option_ids": list(selected_ids),
            "correct_option_ids": list(correct_ids),
            "partial_score": score if not is_correct else None,
        }

    def _score_coding(
        self,
        question: Question,
        answer_data: dict,
    ) -> Tuple[bool, Optional[float], Optional[dict]]:
        """Score coding question.

        Note: Actual code execution is handled asynchronously by a separate service.
        This method provides the framework for when results are available.
        """
        # For now, return pending status - actual scoring happens async
        code = answer_data.get("code", "")
        language = answer_data.get("language", "python")

        # If this is a submission with pre-computed results (from async judge)
        if "test_results" in answer_data:
            test_results = answer_data["test_results"]
            passed = sum(1 for r in test_results if r.get("passed"))
            total = len(test_results)
            score = passed / total if total > 0 else 0.0
            is_correct = score == 1.0
            return is_correct, score, {
                "test_results": test_results,
                "test_cases_passed": passed,
                "test_cases_total": total,
                "code": code,
                "language": language,
            }

        # No test results yet - return pending
        return False, None, {
            "status": "pending",
            "message": "Code execution queued",
            "code": code,
            "language": language,
        }

    def _score_subjective(
        self,
        question: Question,
        answer_data: dict,
    ) -> Tuple[bool, Optional[float], Optional[dict]]:
        """Score subjective question - requires manual grading."""
        text = answer_data.get("text", "")

        return False, None, {
            "status": "pending_manual",
            "message": "Awaiting teacher review",
            "submitted_text": text[:500] if text else "",
        }

    async def start_practice_session(
        self,
        db: AsyncSession,
        student_id: UUID,
        mode: str,
        filters: Optional[dict] = None,
    ) -> PracticeSession:
        """Start a new practice session for a student."""
        # Get eligible questions to determine total
        questions = await self._get_eligible_questions(db, student_id, filters, [])

        session = PracticeSession(
            student_id=student_id,
            mode=mode,
            filters=filters,
            status=PracticeSessionStatus.IN_PROGRESS,
            total_questions=len(questions),
            questions_answered=0,
            correct_count=0,
            score=None,
            time_spent_seconds=0,
        )
        db.add(session)
        await db.flush()

        # Create initial attempts (SKIPPED status) for each question
        for i, question in enumerate(questions):
            attempt = PracticeAttempt(
                session_id=session.id,
                question_id=question.id,
                question_version=question.version,
                attempt_number=1,
                status=PracticeAttemptStatus.SKIPPED,
                points_earned=None,
                time_spent_seconds=0,
            )
            db.add(attempt)

        await db.commit()
        await db.refresh(session)
        return session

    async def get_practice_session(
        self,
        db: AsyncSession,
        session_id: UUID,
        student_id: UUID,
    ) -> Optional[PracticeSession]:
        """Get practice session by ID (must belong to student)."""
        result = await db.execute(
            select(PracticeSession).where(
                and_(
                    PracticeSession.id == session_id,
                    PracticeSession.student_id == student_id,
                )
            ).options(
                selectinload(PracticeSession.attempts).selectinload(PracticeAttempt.answers),
                selectinload(PracticeSession.attempts).selectinload(PracticeAttempt.question),
            )
        )
        return result.scalar_one_or_none()

    async def get_practice_sessions(
        self,
        db: AsyncSession,
        student_id: UUID,
        status: Optional[PracticeSessionStatus] = None,
        skip: int = 0,
        limit: int = 20,
    ) -> Tuple[List[PracticeSession], int]:
        """Get student's practice session history."""
        query = select(PracticeSession).where(PracticeSession.student_id == student_id)

        if status:
            query = query.where(PracticeSession.status == status)

        # Count total
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await db.execute(count_query)
        total = total_result.scalar()

        query = query.order_by(desc(PracticeSession.started_at))
        query = query.offset(skip).limit(limit)

        result = await db.execute(query)
        return list(result.scalars().all()), total

    async def get_next_question(
        self,
        db: AsyncSession,
        session_id: UUID,
        student_id: UUID,
    ) -> Optional[Tuple[PracticeAttempt, Question]]:
        """Get the next unanswered question in the session."""
        session = await self.get_practice_session(db, session_id, student_id)
        if not session:
            return None

        if session.status != PracticeSessionStatus.IN_PROGRESS:
            raise QuestionValidationError("Session is not in progress")

        # Find first SKIPPED attempt
        for attempt in session.attempts:
            if attempt.status == PracticeAttemptStatus.SKIPPED:
                # Load question with student-safe relations
                question = await self.get_question_by_id(db, attempt.question_id, include_relations=True)
                if question:
                    return attempt, question
        return None

    async def submit_answer(
        self,
        db: AsyncSession,
        session_id: UUID,
        student_id: UUID,
        attempt_id: UUID,
        answer_data: dict,
        time_spent_seconds: int,
    ) -> Tuple[PracticeAttempt, PracticeAnswer]:
        """Submit an answer for an attempt."""
        session = await self.get_practice_session(db, session_id, student_id)
        if not session:
            raise QuestionValidationError("Session not found")

        if session.status != PracticeSessionStatus.IN_PROGRESS:
            raise QuestionValidationError("Session is not in progress")

        # Find the attempt
        attempt = None
        for a in session.attempts:
            if a.id == attempt_id:
                attempt = a
                break

        if not attempt:
            raise QuestionValidationError("Attempt not found in session")

        if attempt.status != PracticeAttemptStatus.SKIPPED:
            raise QuestionValidationError("Answer already submitted for this question")

        # Load question for scoring
        question = await self.get_question_by_id(db, attempt.question_id, include_relations=True)
        if not question:
            raise QuestionValidationError("Question not found")

        # Score the answer
        is_correct, score, scoring_details = self._score_answer(question, answer_data)

        # Determine attempt status
        if question.question_type == QuestionType.CODING:
            if scoring_details and scoring_details.get("status") == "pending":
                attempt_status = PracticeAttemptStatus.SKIPPED  # Keep as skipped until async result
            elif score is not None:
                attempt_status = PracticeAttemptStatus.CORRECT if score == 1.0 else (
                    PracticeAttemptStatus.PARTIAL if score > 0 else PracticeAttemptStatus.INCORRECT
                )
            else:
                attempt_status = PracticeAttemptStatus.SKIPPED
        elif question.question_type == QuestionType.SUBJECTIVE:
            attempt_status = PracticeAttemptStatus.SKIPPED  # Awaiting manual grade
        else:
            # MCQ - immediate result
            if is_correct:
                attempt_status = PracticeAttemptStatus.CORRECT
            else:
                attempt_status = PracticeAttemptStatus.INCORRECT

        # Update attempt
        attempt.status = attempt_status
        attempt.points_earned = score if score is not None else None
        attempt.time_spent_seconds = time_spent_seconds
        attempt.submitted_at = datetime.now(timezone.utc)

        # Create answer record
        answer = PracticeAnswer(
            attempt_id=attempt.id,
            question_id=question.id,
            answer_data=answer_data,
            is_correct=is_correct,
            score=score if score is not None else None,
            scoring_details=scoring_details,
        )
        db.add(answer)

        # Update session progress if this was an MCQ (immediate) or completed coding
        if attempt_status != PracticeAttemptStatus.SKIPPED:
            session.questions_answered += 1
            if is_correct:
                session.correct_count += 1
            session.time_spent_seconds += time_spent_seconds

            # Check if session is complete
            if session.questions_answered >= session.total_questions:
                session.status = PracticeSessionStatus.COMPLETED
                session.completed_at = datetime.now(timezone.utc)
                # Calculate final score
                if session.total_questions > 0:
                    session.score = (session.correct_count / session.total_questions) * 100.0

        await db.commit()
        await db.refresh(attempt)
        await db.refresh(answer)
        return attempt, answer

    async def complete_session(
        self,
        db: AsyncSession,
        session_id: UUID,
        student_id: UUID,
        action: str,
    ) -> PracticeSession:
        """Complete or abandon a practice session."""
        session = await self.get_practice_session(db, session_id, student_id)
        if not session:
            raise QuestionValidationError("Session not found")

        if session.status != PracticeSessionStatus.IN_PROGRESS:
            raise QuestionValidationError("Session is not in progress")

        if action == "complete":
            # Mark remaining skipped as skipped (no penalty)
            for attempt in session.attempts:
                if attempt.status == PracticeAttemptStatus.SKIPPED:
                    attempt.status = PracticeAttemptStatus.SKIPPED
                    attempt.submitted_at = datetime.now(timezone.utc)

            session.status = PracticeSessionStatus.COMPLETED
        elif action == "abandon":
            session.status = PracticeSessionStatus.ABANDONED
        else:
            raise QuestionValidationError("Invalid action")

        session.completed_at = datetime.now(timezone.utc)

        # Calculate final score
        if session.total_questions > 0:
            session.score = (session.correct_count / session.total_questions) * 100.0

        await db.commit()
        await db.refresh(session)
        return session

    async def get_session_result(
        self,
        db: AsyncSession,
        session_id: UUID,
        student_id: UUID,
    ) -> Optional[PracticeSession]:
        """Get full session result with all attempts and answers."""
        session = await self.get_practice_session(db, session_id, student_id)
        if not session:
            return None

        # Load full question details for each attempt
        for attempt in session.attempts:
            if attempt.question_id:
                question = await self.get_question_by_id(db, attempt.question_id, include_relations=True)
                # We'll build the response with question data in the endpoint
                pass

        return session


def get_question_service() -> QuestionService:
    """Dependency injection for QuestionService."""
    return QuestionService()