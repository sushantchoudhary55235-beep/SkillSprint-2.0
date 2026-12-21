import sys

path = "app/services/assessment_service.py"
with open(path, "r", encoding="utf-8") as f:
    src = f.read()

target = "AssessmentService.build_attempt_history_response = AssessmentServiceHelpers.build_attempt_history_response"
idx = src.find(target)
if idx == -1:
    print("target not found")
    sys.exit(1)

before = src[:idx]
after = src[idx + len(target):]

class_block = """class AssessmentServiceHelpers:
    \"\"\"Helper methods used by API layer that need service instance.\"\"\"

    @staticmethod
    def build_attempt_history_response(
        attempts: List[AssessmentAttempt],
        total: int,
        page: int,
        page_size: int,
    ) -> \"AttemptHistoryListResponse\":
        from app.schemas.question import AttemptHistoryResponse, AttemptHistoryListResponse

        items = []
        for att in attempts:
            assessment = att.assessment
            items.append(
                AttemptHistoryResponse(
                    id=att.id,
                    assessment_id=att.assessment_id,
                    assessment_title=assessment.title if assessment else \"\",
                    assessment_type=assessment.assessment_type.value if assessment and hasattr(assessment.assessment_type, 'value') else '',
                    status=att.status.value if hasattr(att.status, 'value') else str(att.status),
                    score=att.score,
                    points_earned=att.points_earned,
                    max_score=att.max_score,
                    percentage=(att.score if att.score is not None else ((att.points_earned or 0) / att.max_score * 100 if att.max_score else None)),
                    passed=att.passed,
                    time_spent_seconds=att.time_spent_seconds,
                    started_at=att.started_at,
                    submitted_at=att.submitted_at,
                    total_questions=len(assessment.questions) if assessment and assessment.questions else 0,
                    answered_questions=sum(1 for q in (assessment.questions or []) if str(q.question_id) in (att.responses or {})) if assessment and assessment.questions else 0,
                )
            )

        return AttemptHistoryListResponse(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
        )


"""

new_src = before + class_block + target + "\n" + after
if not new_src.endswith("\n"):
    new_src += "\n"

with open(path, "w", encoding="utf-8") as f:
    f.write(new_src)
print("wrote", path)
