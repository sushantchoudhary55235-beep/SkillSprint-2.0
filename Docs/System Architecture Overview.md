# SkillSprint
## AI-Powered Gamified Placement Preparation and Readiness Platform

**Document 04: System Architecture and UML Diagrams**

| Document Information | Details |
|---|---|
| Project Name | SkillSprint |
| Document Type | System Architecture and UML Design |
| Version | 2.0 |
| Status | Proposed |
| Architecture Style | Modular Client-Server Architecture |
| Frontend | React.js, TypeScript and Vite |
| Backend | Python and FastAPI |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| AI Integration | Google Gemini API |
| Primary Users | Students |
| Other Users | Teachers and Administrators |

---

# 1. Introduction

## 1.1 Purpose

This document defines the proposed software architecture and system interaction models for SkillSprint.

It describes the structural organization of the application, responsibilities of individual modules, communication between system components and major user workflows.

The architecture will serve as a reference during implementation and integration.

## 1.2 Architectural Objectives

The architecture is designed to achieve the following objectives:

1. Maintain separation between frontend, backend and database responsibilities.
2. Support modular development and independent module testing.
3. Provide secure authentication and role-based authorization.
4. Support assessment processing and performance analysis.
5. Integrate gamification without tightly coupling it to assessment interfaces.
6. Enable external AI service integration.
7. Support future expansion of institutional functionality.
8. Maintain consistency and reliability of stored information.

# 2. Proposed System Architecture

SkillSprint will follow a modular client-server architecture.

The application will be divided into five major architectural layers.

### 2.1 Presentation Layer

**Technology:** React.js, TypeScript and Vite.

Responsibilities:

- Render the landing page.
- Provide registration and login interfaces.
- Display role-specific dashboards.
- Handle assessment and practice interactions.
- Display performance reports and charts.
- Present gamification information.
- Provide the AI assistant interface.

### 2.2 Application and API Layer

**Technology:** Python and FastAPI.

Responsibilities:

- Receive frontend API requests.
- Validate incoming data.
- Manage application routes.
- Authenticate users.
- Enforce authorization.
- Coordinate business logic.
- Return structured responses.

### 2.3 Business Logic Layer

This layer contains the primary SkillSprint functionality.

It consists of:

- Authentication and User Management Module.
- Assessment Management Module.
- Evaluation and Scoring Module.
- Performance Analytics Module.
- Recommendation Engine.
- Gamification Engine.
- AI Assistant Module.
- Teacher Management Module.
- Administrator Management Module.

### 2.4 Data Access Layer

**Technology:** SQLAlchemy ORM.

Responsibilities:

- Manage database operations.
- Retrieve and update application records.
- Maintain entity relationships.
- Apply transaction management.
- Support consistent data access.

### 2.5 Database and External Services Layer

**Database:** PostgreSQL.

External services:

- Google Gemini API for AI-powered assistance.
- Isolated code execution service for coding assessment evaluation.

Responsibilities:

- Store application data.
- Maintain assessment records.
- Store performance information.
- Maintain XP, streaks and achievements.
- Provide external AI processing.
- Support code evaluation through a controlled execution environment.

# 3. Architectural Components and Responsibilities

| Component | Main Responsibility |
|---|---|
| Authentication Module | Registration, login and token validation |
| Authorization Module | Role-based permissions |
| Student Module | Student profile and dashboard |
| Assessment Module | Assessment creation and attempts |
| Evaluation Module | Score calculation |
| Analytics Module | Performance reports and readiness indicators |
| Recommendation Module | Personalized practice suggestions |
| Gamification Module | XP, streaks, levels and badges |
| AI Module | AI-powered learning assistance |
| Teacher Module | Student and assessment monitoring |
| Admin Module | Platform and user management |

# 4. Module Interaction

The modules will communicate through defined application interfaces and service functions.

For example:

1. The student completes an assessment.
2. The Assessment Module records the submission.
3. The Evaluation Module calculates the score.
4. The Analytics Module processes the result.
5. The Recommendation Module identifies relevant practice activities.
6. The Gamification Module processes eligible learning activity rewards.
7. The Student Dashboard retrieves the updated information.

This modular approach separates responsibilities and makes individual components easier to maintain and test.

# 5. Authentication and Authorization Architecture

The proposed authentication mechanism will use JWT-based authentication with Role-Based Access Control.

### Authentication workflow

1. User selects the appropriate role.
2. User registers or enters login credentials.
3. Backend validates the submitted information.
4. Password verification is performed.
5. Backend generates an authentication token after successful login.
6. Frontend maintains the authentication state securely.
7. Subsequent protected requests include the required authentication credentials.
8. Backend validates the token and user permissions.
9. Authorized requests are processed.

### Role-based access

| Role | Authorized Area |
|---|---|
| Student | Student dashboard, assessments, practice, analytics and gamification |
| Teacher | Assigned students, assessment management and reports |
| Admin | Platform administration and user management |

Role validation will be enforced on the backend rather than relying exclusively on frontend navigation restrictions.

# 6. Assessment Processing Architecture

The assessment processing architecture will follow a sequential workflow.

### Processing stages

1. Assessment selection.
2. Assessment configuration retrieval.
3. Attempt initialization.
4. Question retrieval.
5. Response collection.
6. Submission validation.
7. Answer evaluation.
8. Score calculation.
9. Result persistence.
10. Performance analysis.

The evaluation process will use defined scoring rules and assessment configuration.

Completed attempts will be associated with the corresponding student and assessment.

# 7. Performance Analytics Architecture

The Analytics Module will process completed assessment results.

Its responsibilities include:

- Total score calculation.
- Percentage calculation.
- Topic-wise performance aggregation.
- Historical performance comparison.
- Weak-topic identification.
- Placement readiness calculation.
- Performance visualization data generation.

Weak-topic identification will use configurable performance thresholds.

The readiness indicator will be calculated using documented evaluation criteria rather than being treated as a guaranteed prediction of employment outcomes.

# 8. Gamification Architecture

The Gamification Engine will process qualifying student activities.

Its major components will include:

**XP Management:** Calculates and maintains experience points earned through eligible activities.

**Streak Management:** Tracks consecutive days of qualifying learning activity.

**Badge Management:** Evaluates achievement conditions and assigns eligible badges.

**Level Management:** Determines student levels using configured XP thresholds.

**Leaderboard Management:** Calculates rankings using configured scoring criteria.

The gamification service will validate eligible activities before awarding rewards to prevent duplicate or unauthorized reward allocation.

# 9. AI Assistant Architecture

The AI Assistant Module will communicate with the configured Gemini API.

The proposed processing workflow is:

1. Student submits a learning-related question.
2. Backend validates the request.
3. Relevant student context is retrieved, where authorized and available.
4. Context and query are prepared.
5. Request is sent to the AI service.
6. AI-generated response is received.
7. Response is processed and returned to the frontend.
8. Appropriate error handling is performed when the external service is unavailable.

AI functionality will remain modular so that failure of the external AI service does not unnecessarily affect assessments, authentication or other independent application features.

# 10. Proposed Deployment Architecture

The proposed production deployment will contain:

- Frontend hosting environment.
- Backend application server.
- PostgreSQL database service.
- Secure configuration and environment variables.
- External AI API connectivity.
- Isolated code execution infrastructure.
- Logging and monitoring facilities.

Development and production configurations will be maintained separately.

# 11. Architecture Design Principles

The following principles will guide implementation:

1. **Modularity:** Each major feature will have a defined responsibility.
2. **Separation of Concerns:** UI, business logic and data access will remain separated.
3. **Security by Design:** Authentication and authorization will be enforced at the backend.
4. **Reusability:** Common operations will be implemented through reusable services.
5. **Maintainability:** Components will be organized to simplify testing and future changes.
6. **Scalability:** The architecture will support additional modules and users.
7. **Fault Isolation:** External service failures should not unnecessarily interrupt unrelated modules.

# 12. Conclusion

This document establishes the proposed architecture and interaction design of SkillSprint.

The system will use a modular client-server architecture with React-based frontend interfaces, FastAPI backend services, PostgreSQL data storage and external AI integration.

The UML and architectural diagrams accompanying this document represent the intended system structure and major workflows.

These diagrams will be used as implementation references and will be updated when architectural decisions change during development.

**Document Status: Proposed – Pending Architecture Review.**

**End of Document 04.**


