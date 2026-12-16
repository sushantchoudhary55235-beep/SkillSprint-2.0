"""
Question Bank Service

Handles question bank CRUD operations, permissions, visibility, and search.
"""
import enum
from datetime import datetime, timezone
from typing import Optional, List, Tuple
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
)
from app.core.dependencies import get_current_active_user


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

        question.status = QuestionStatus.APPROVED
        question.reviewed_by = current_user.id
        question.reviewed_at = datetime.now(timezone.utc)
        question.updated_at = datetime.now(timezone.utc)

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

        question.status = QuestionStatus.REJECTED
        question.rejection_reason = reason
        question.reviewed_by = current_user.id
        question.reviewed_at = datetime.now(timezone.utc)
        question.updated_at = datetime.now(timezone.utc)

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


def get_question_service() -> QuestionService:
    """Dependency injection for QuestionService."""
    return QuestionService()