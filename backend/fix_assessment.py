import sys

path = "app/services/assessment_service.py"
with open(path, "r", encoding="utf-8") as f:
    lines = f.readlines()

# Find the start of the malformed AssessmentServiceHelpers body
out = []
i = 0
while i < len(lines):
    line = lines[i]
    if line.rstrip("\n") == 'AssessmentService.build_attempt_history_response = AssessmentServiceHelpers.build_attempt_history_response':
        # This line is fine
        out.append(line)
        i += 1
        # Skip the following indented helper block that was left at 4 spaces
        # because the class def was removed. We will replace it with a proper
        # class def + static method.
        # We will skip lines until we see a line that is less indented than 4
        # OR an empty line followed by a less indented line OR EOF.
        skip = []
        while i < len(lines):
            cur = lines[i]
            stripped = cur.rstrip("\n")
            if stripped == "":
                # empty line, maybe still inside block
                skip.append(cur)
                i += 1
                continue
            leading = len(cur) - len(cur.lstrip(" "))
            if leading <= 3:
                # probably end of the block
                break
            skip.append(cur)
            i += 1
        # Now write the proper class
        out.append("\n\nclass AssessmentServiceHelpers:\n")
        out.append('    """Helper methods used by API layer that need service instance."""\n\n')
        out.append("    @staticmethod\n")
        out.append("    def build_attempt_history_response(\n")
        out.append("        attempts: List[AssessmentAttempt],\n")
        out.append("        total: int,\n")
        out.append("        page: int,\n")
        out.append("        page_size: int,\n")
        out.append('    ) -> "AttemptHistoryListResponse":\n')
        out.append("        from app.schemas.question import AttemptHistoryResponse, AttemptHistoryListResponse\n\n")
        out.append("        items = []\n")
        out.append("        for att in attempts:\n")
        out.append("            assessment = att.assessment\n")
        out.append("            items.append(\n")
        out.append("                AttemptHistoryResponse(\n")
        out.append("                    id=att.id,\n")
        out.append("                    assessment_id=att.assessment_id,\n")
        out.append("                    assessment_title=assessment.title if assessment else \"\",\n")
        out.append("                    assessment_type=assessment.assessment_type.value if assessment and hasattr(assessment.assessment_type, 'value') else '',\n")
        out.append("                    status=att.status.value if hasattr(att.status, 'value') else str(att.status),\n")
        out.append("                    score=att.score,\n")
        out.append("                    points_earned=att.points_earned,\n")
        out.append("                    max_score=att.max_score,\n")
        out.append("                    percentage=(att.score if att.score is not None else ((att.points_earned or 0) / att.max_score * 100 if att.max_score else None)),\n")
        out.append("                    passed=att.passed,\n")
        out.append("                    time_spent_seconds=att.time_spent_seconds,\n")
        out.append("                    started_at=att.started_at,\n")
        out.append("                    submitted_at=att.submitted_at,\n")
        out.append("                    total_questions=len(assessment.questions) if assessment and assessment.questions else 0,\n")
        out.append("                    answered_questions=sum(1 for q in (assessment.questions or []) if str(q.question_id) in (att.responses or {})) if assessment and assessment.questions else 0,\n")
        out.append("                )\n")
        out.append("            )\n\n")
        out.append("        return AttemptHistoryListResponse(\n")
        out.append("            items=items,\n")
        out.append("            total=total,\n")
        out.append("            page=page,\n")
        out.append("            page_size=page_size,\n")
        out.append("        )\n")
        # continue with remaining lines
        continue
    out.append(line)
    i += 1

with open(path, "w", encoding="utf-8") as f:
    f.writelines(out)
print("wrote", path)
