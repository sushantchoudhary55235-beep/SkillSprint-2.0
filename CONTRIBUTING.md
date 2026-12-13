# Contributing to SkillSprint

Thank you for your interest in contributing to SkillSprint! This document outlines the guidelines and expectations for contributors.

---

## 🌿 Branch Naming Conventions

Use descriptive branch names with the following prefixes:

| Prefix | Purpose | Example |
|--------|---------|---------|
| `feat/` | New features | `feat/student-dashboard` |
| `fix/` | Bug fixes | `fix/login-validation-error` |
| `refactor/` | Code refactoring | `refactor/api-response-structure` |
| `docs/` | Documentation updates | `docs/update-api-docs` |
| `test/` | Test additions/updates | `test/add-auth-unit-tests` |
| `chore/` | Maintenance tasks | `chore/update-dependencies` |
| `perf/` | Performance improvements | `perf/optimize-db-queries` |

**Format**: `<prefix>/<short-description-in-kebab-case>`

---

## 💬 Commit Message Conventions

Follow [Conventional Commits](https://www.conventionalcommits.org/) specification:

```
<type>[optional scope]: <description>

[optional body]

[optional footer(s)]
```

### Types
- `feat` - New feature
- `fix` - Bug fix
- `docs` - Documentation only
- `style` - Formatting, missing semicolons, etc. (no code change)
- `refactor` - Code restructuring without behavior change
- `perf` - Performance improvement
- `test` - Adding or updating tests
- `chore` - Maintenance, build process, dependencies
- `revert` - Reverts a previous commit

### Examples
```bash
feat(auth): add JWT token refresh endpoint
fix(assessment): handle null score in calculation
docs(readme): update backend setup instructions
refactor(api): simplify error handling middleware
test(student): add unit tests for progress calculation
```

---

## 📁 Code Organization

### Frontend (`frontend/src/`)
- **Components** (`components/`) - Reusable UI components (buttons, cards, forms)
- **Features** (`features/`) - Feature-based modules with their own components, hooks, services
- **Pages** (`pages/`) - Top-level page components
- **Hooks** (`hooks/`) - Shared custom React hooks
- **Services** (`services/`) - API clients and external service integrations
- **Context** (`context/`) - React context providers for global state
- **Types** (`types/`) - Shared TypeScript interfaces and types
- **Utils** (`utils/`) - Pure utility functions

### Backend (`backend/app/`)
- **API** (`api/v1/`) - Route definitions and endpoint handlers
- **Core** (`core/`) - Configuration, security, database setup
- **Models** (`models/`) - SQLAlchemy ORM models
- **Schemas** (`schemas/`) - Pydantic request/response models
- **Services** (`services/`) - Business logic layer
- **Repositories** (`repositories/`) - Data access layer
- **Middleware** (`middleware/`) - Custom middleware
- **Utils** (`utils/`) - Shared utility functions

---

## 🔄 Pull Request Expectations

### Before Submitting
- [ ] Branch is up to date with `main`
- [ ] Code follows project style guides (TypeScript/Python)
- [ ] All tests pass locally
- [ ] New code has appropriate test coverage
- [ ] Documentation is updated if needed
- [ ] No console.log/print statements in production code
- [ ] No hardcoded secrets or credentials

### PR Description Template
```markdown
## Summary
Brief description of changes

## Type of Change
- [ ] Bug fix
- [ ] New feature
- [ ] Breaking change
- [ ] Documentation update
- [ ] Refactor

## Testing
- [ ] Unit tests added/updated
- [ ] Integration tests added/updated
- [ ] Manual testing performed

## Checklist
- [ ] Code follows style guidelines
- [ ] Self-review completed
- [ ] Comments added for complex logic
- [ ] Documentation updated
- [ ] No new warnings/errors
```

### Review Process
1. Automated checks must pass (lint, type-check, tests)
2. At least one approval from a maintainer
3. All conversations resolved
4. Branch is up to date with `main` before merge

---

## 🧪 Testing Expectations

### Frontend
- **Unit Tests**: Vitest for components, hooks, utilities
- **Integration Tests**: Component interaction tests
- **Target**: ≥ 80% coverage for critical paths

### Backend
- **Unit Tests**: Pytest for services, repositories, utilities
- **Integration Tests**: API endpoint tests with test database
- **Target**: ≥ 80% coverage for business logic

### Running Tests
```bash
# Frontend
cd frontend
npm run test          # Run all tests
npm run test:coverage # With coverage report

# Backend
cd backend
pytest                # Run all tests
pytest --cov=app      # With coverage report
```

---

## 🎨 Code Style

### TypeScript/Frontend
- Use TypeScript strict mode
- Prefer interfaces over types for object shapes
- Use functional components with hooks
- Follow React best practices (hooks rules, key props, etc.)
- ESLint + Prettier for formatting

### Python/Backend
- Follow PEP 8 (enforced by Ruff/Black)
- Type hints required for all public functions
- Use Pydantic models for validation
- Async/await for I/O operations
- Docstrings for public modules, classes, functions

---

## 🚫 What Not to Commit

- `node_modules/`
- `venv/`, `.venv/`, `env/`
- `.env` files (use `.env.example`)
- Build outputs (`dist/`, `build/`, `__pycache__/`)
- IDE-specific files (`.vscode/`, `.idea/` - except shared config)
- Generated files (migrations should be committed, but not database files)
- Secrets, API keys, passwords

---

## 📝 Issue Reporting

When reporting issues, please include:
1. Clear, descriptive title
2. Steps to reproduce
3. Expected vs actual behavior
4. Environment details (OS, Node/Python versions)
5. Screenshots/logs if applicable

---

## 🤝 Code of Conduct

- Be respectful and inclusive
- Welcome newcomers and help them contribute
- Focus on constructive feedback
- Respect differing viewpoints and experiences

---

## 📞 Getting Help

- Check existing documentation in `Docs/`
- Search existing issues and PRs
- Ask questions in discussions or reach out to maintainers

---

**Thank you for contributing to SkillSprint!** 🚀