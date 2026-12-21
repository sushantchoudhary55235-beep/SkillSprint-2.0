# SkillSprint 2.0 – Development Rules

## 1. Operating System and Terminal
- The development environment is Windows 11.
- Use Windows PowerShell 5.1 compatible commands only.
- Never use Bash or Linux shell syntax.
- Never use `&&` to chain commands.
- Do not use absolute-path `cd` commands.
- Assume the VS Code workspace is already open in the project root.
- Prefer workspace-relative paths.
- Use the existing Python virtual environment:
  `backend\.venv\Scripts\python.exe`
- If a command cannot safely run in PowerShell, provide the exact PowerShell command for the user to execute manually.

## 2. Development Workflow
- Inspect existing implementation before creating or modifying functionality.
- Reuse existing models, schemas, services, APIs, and utilities wherever possible.
- Avoid duplicate implementations.
- Implement logically related features in controlled batches.
- Make actual code changes, not just plans or recommendations.
- Do not stop at an audit or planning document.

## 3. Testing and Quality
- Never skip tests to make development appear faster.
- Never weaken validation or security to make tests pass.
- Investigate the actual root cause of failures.
- Fix related failures together where appropriate.
- Run targeted tests after fixing failures.
- Run the relevant complete test suite before declaring a feature complete.
- Run the full backend suite at phase completion.
- Report exact passed, failed, and skipped counts.
- Never claim completion when tests are failing.

## 4. Scope Control
- Work only on the explicitly requested phase and features.
- Do not make unrelated refactoring or improvements.
- Do not modify frontend while implementing backend-only phases.
- Do not add database migrations unless genuinely required.
- Do not integrate Supabase unless explicitly requested.
- Do not create documentation, audit, planning, roadmap, or progress files unless explicitly requested.

## 5. Security and Permissions
- Preserve authentication, role-based access control, ownership, and institution-level restrictions.
- Never expose confidential answers, hidden test cases, passwords, tokens, or private information.
- Add and maintain tests for permission boundaries.
- Do not remove existing security checks to resolve test failures.

## 6. Git Rules
- Do not commit or push automatically.
- First complete implementation and verification.
- Show changed files and test results before asking for permission to commit.
- Do not include unrelated files in commits.

## 7. Phase Completion
A phase is complete only when:
1. All requested functionality is implemented.
2. Relevant tests pass.
3. Existing functionality remains intact.
4. No known security or permission regressions remain.
5. Exact verification results are reported.

After completion, proceed to the next planned phase only when instructed.