# SkillSprint
## AI-Powered Gamified Placement Preparation and Readiness Platform

**Document 05: Database Schema and Entity Relationship Design**

| Document Information | Details |
|---|---|
| Project Name | SkillSprint |
| Document Type | Database Design Specification |
| Version | 1.0 |
| Status | Proposed |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Database Model | Relational Database |
| Primary Users | Students |
| Other Users | Teachers and Administrators |

---

# 1. Introduction

## 1.1 Purpose

This document defines the proposed database structure for SkillSprint.

It identifies the major entities, their attributes, relationships, primary keys, foreign keys and constraints required to support the platform's functionality.

The database design will provide a structured foundation for storing user information, assessment records, student performance, gamification activities and AI interactions.

## 1.2 Database Objectives

The primary objectives are:

1. Maintain structured user and role information.
2. Store student and teacher profile details.
3. Manage assessments, questions and answer options.
4. Record assessment attempts and student responses.
5. Store evaluation results and topic-wise performance.
6. Maintain student learning activity and XP information.
7. Track streaks, levels and achievement badges.
8. Store personalized recommendations.
9. Maintain AI assistant conversation records.
10. Ensure data consistency and referential integrity.

## 1.3 Database Technology

| Component | Proposed Technology |
|---|---|
| Database Management System | PostgreSQL |
| Database Interface | SQLAlchemy ORM |
| Query Language | SQL |
| Schema Migration | Alembic |
| Primary Key Strategy | UUID |
| Data Format | Relational Tables |
| Date and Time | Timestamp with Time Zone |

UUIDs are proposed for primary identifiers to provide globally unique record identifiers.

# 2. Database Architecture Overview

The database will be organized into logical functional groups.

| Database Group | Purpose |
|---|---|
| User Management | Users, roles and profiles |
| Institutional Management | Institutions and student groups |
| Assessment Management | Assessments, questions and topics |
| Assessment Processing | Attempts, responses and results |
| Performance Analytics | Topic-wise performance and readiness |
| Gamification | XP, streaks, levels and badges |
| Recommendation Management | Personalized learning suggestions |
| AI Management | Conversations and messages |
| Coding Practice | Coding problems and submissions |

These groups will share related identifiers through foreign-key relationships.

# 3. Proposed Database Tables

## 3.1 User Management Tables

### Table 1: users

Stores common authentication and identity information for all registered users.

| Column | Data Type | Constraint |
|---|---|---|
| id | UUID | Primary Key |
| full_name | VARCHAR(150) | NOT NULL |
| email | VARCHAR(255) | UNIQUE, NOT NULL |
| password_hash | VARCHAR(255) | NOT NULL |
| role_id | UUID | Foreign Key |
| is_active | BOOLEAN | DEFAULT TRUE |
| is_verified | BOOLEAN | DEFAULT FALSE |
| created_at | TIMESTAMPTZ | NOT NULL |
| updated_at | TIMESTAMPTZ | NOT NULL |

### Table 2: roles

Stores the available user roles.

| Column | Data Type | Constraint |
|---|---|---|
| id | UUID | Primary Key |
| role_name | VARCHAR(50) | UNIQUE, NOT NULL |
| description | TEXT | NULLABLE |

Proposed role values:

- STUDENT
- TEACHER
- ADMIN

### Table 3: student_profiles

Stores student-specific academic and profile information.

| Column | Data Type | Constraint |
|---|---|---|
| id | UUID | Primary Key |
| user_id | UUID | Foreign Key, UNIQUE |
| student_identifier | VARCHAR(30) | UNIQUE |
| institution_id | UUID | Foreign Key |
| department | VARCHAR(100) | NULLABLE |
| academic_year | VARCHAR(30) | NULLABLE |
| graduation_year | INTEGER | NULLABLE |
| bio | TEXT | NULLABLE |
| created_at | TIMESTAMPTZ | NOT NULL |

### Table 4: teacher_profiles

Stores teacher-specific information.

| Column | Data Type | Constraint |
|---|---|---|
| id | UUID | Primary Key |
| user_id | UUID | Foreign Key, UNIQUE |
| institution_id | UUID | Foreign Key |
| department | VARCHAR(100) | NULLABLE |
| designation | VARCHAR(100) | NULLABLE |
| created_at | TIMESTAMPTZ | NOT NULL |

### Table 5: institutions

Stores institution-level information.

| Column | Data Type | Constraint |
|---|---|---|
| id | UUID | Primary Key |
| institution_name | VARCHAR(200) | NOT NULL |
| institution_code | VARCHAR(50) | UNIQUE |
| address | TEXT | NULLABLE |
| contact_email | VARCHAR(255) | NULLABLE |
| created_at | TIMESTAMPTZ | NOT NULL |

## 3.2 Assessment Management Tables

### Table 6: topics

Stores topics used to categorize assessment questions.

| Column | Data Type | Constraint |
|---|---|---|
| id | UUID | Primary Key |
| topic_name | VARCHAR(150) | NOT NULL |
| category | VARCHAR(100) | NOT NULL |
| description | TEXT | NULLABLE |

Example categories include aptitude, logical reasoning, technical knowledge and programming.

### Table 7: assessments

Stores assessment configuration and metadata.

| Column | Data Type | Constraint |
|---|---|---|
| id | UUID | Primary Key |
| title | VARCHAR(200) | NOT NULL |
| description | TEXT | NULLABLE |
| assessment_type | VARCHAR(50) | NOT NULL |
| duration_minutes | INTEGER | NOT NULL |
| total_marks | DECIMAL(8,2) | NOT NULL |
| passing_marks | DECIMAL(8,2) | NULLABLE |
| created_by | UUID | Foreign Key to users |
| is_active | BOOLEAN | DEFAULT TRUE |
| created_at | TIMESTAMPTZ | NOT NULL |

### Table 8: questions

Stores individual assessment questions.

| Column | Data Type | Constraint |
|---|---|---|
| id | UUID | Primary Key |
| topic_id | UUID | Foreign Key |
| question_text | TEXT | NOT NULL |
| question_type | VARCHAR(50) | NOT NULL |
| difficulty_level | VARCHAR(30) | NOT NULL |
| marks | DECIMAL(6,2) | NOT NULL |
| explanation | TEXT | NULLABLE |
| created_at | TIMESTAMPTZ | NOT NULL |

### Table 9: assessment_questions

Connects assessments with their questions.

| Column | Data Type | Constraint |
|---|---|---|
| id | UUID | Primary Key |
| assessment_id | UUID | Foreign Key |
| question_id | UUID | Foreign Key |
| question_order | INTEGER | NOT NULL |
| marks_override | DECIMAL(6,2) | NULLABLE |

A unique constraint will be applied to the combination of assessment_id and question_id.

### Table 10: question_options

Stores answer options for objective questions.

| Column | Data Type | Constraint |
|---|---|---|
| id | UUID | Primary Key |
| question_id | UUID | Foreign Key |
| option_text | TEXT | NOT NULL |
| option_order | INTEGER | NOT NULL |
| is_correct | BOOLEAN | DEFAULT FALSE |

Correct-answer information must only be exposed through authorized evaluation logic, not ordinary student-facing question responses.

## 3.3 Assessment Processing Tables

### Table 11: assessment_attempts

Stores student assessment attempts.

| Column | Data Type | Constraint |
|---|---|---|
| id | UUID | Primary Key |
| student_id | UUID | Foreign Key to users |
| assessment_id | UUID | Foreign Key |
| attempt_number | INTEGER | NOT NULL |
| started_at | TIMESTAMPTZ | NOT NULL |
| submitted_at | TIMESTAMPTZ | NULLABLE |
| status | VARCHAR(30) | NOT NULL |
| time_taken_seconds | INTEGER | NULLABLE |

### Table 12: student_responses

Stores individual responses submitted by students.

| Column | Data Type | Constraint |
|---|---|---|
| id | UUID | Primary Key |
| attempt_id | UUID | Foreign Key |
| question_id | UUID | Foreign Key |
| selected_option_id | UUID | Foreign Key, NULLABLE |
| answer_text | TEXT | NULLABLE |
| is_correct | BOOLEAN | NULLABLE |
| marks_awarded | DECIMAL(6,2) | NULLABLE |
| submitted_at | TIMESTAMPTZ | NULLABLE |

### Table 13: assessment_results

Stores final assessment evaluation results.

| Column | Data Type | Constraint |
|---|---|---|
| id | UUID | Primary Key |
| attempt_id | UUID | Foreign Key, UNIQUE |
| total_marks | DECIMAL(8,2) | NOT NULL |
| obtained_marks | DECIMAL(8,2) | NOT NULL |
| percentage | DECIMAL(5,2) | NOT NULL |
| correct_answers | INTEGER | NOT NULL |
| incorrect_answers | INTEGER | NOT NULL |
| unanswered_questions | INTEGER | NOT NULL |
| evaluated_at | TIMESTAMPTZ | NOT NULL |

### Table 14: topic_performance

Stores topic-wise performance for individual assessment attempts.

| Column | Data Type | Constraint |
|---|---|---|
| id | UUID | Primary Key |
| attempt_id | UUID | Foreign Key |
| topic_id | UUID | Foreign Key |
| total_questions | INTEGER | NOT NULL |
| correct_answers | INTEGER | NOT NULL |
| obtained_marks | DECIMAL(8,2) | NOT NULL |
| total_marks | DECIMAL(8,2) | NOT NULL |
| performance_percentage | DECIMAL(5,2) | NOT NULL |
| evaluated_at | TIMESTAMPTZ | NOT NULL |

A unique constraint will be applied to the combination of attempt_id and topic_id.

## 3.4 Performance and Recommendation Tables

### Table 15: student_readiness

Stores calculated readiness indicators for students.

| Column | Data Type | Constraint |
|---|---|---|
| id | UUID | Primary Key |
| student_id | UUID | Foreign Key to users |
| readiness_score | DECIMAL(5,2) | NOT NULL |
| assessment_count | INTEGER | NOT NULL |
| calculation_method | VARCHAR(100) | NOT NULL |
| calculated_at | TIMESTAMPTZ | NOT NULL |

Readiness scores will be calculated using documented criteria and will not represent guaranteed employment outcomes.

### Table 16: recommendations

Stores personalized learning recommendations.

| Column | Data Type | Constraint |
|---|---|---|
| id | UUID | Primary Key |
| student_id | UUID | Foreign Key to users |
| topic_id | UUID | Foreign Key, NULLABLE |
| recommendation_type | VARCHAR(50) | NOT NULL |
| title | VARCHAR(200) | NOT NULL |
| description | TEXT | NULLABLE |
| priority | VARCHAR(30) | NOT NULL |
| status | VARCHAR(30) | NOT NULL |
| created_at | TIMESTAMPTZ | NOT NULL |
| completed_at | TIMESTAMPTZ | NULLABLE |

## 3.5 Gamification Tables

### Table 17: student_gamification

Stores the current gamification summary for each student.

| Column | Data Type | Constraint |
|---|---|---|
| id | UUID | Primary Key |
| student_id | UUID | Foreign Key, UNIQUE |
| total_xp | INTEGER | DEFAULT 0 |
| current_level | INTEGER | DEFAULT 1 |
| current_streak | INTEGER | DEFAULT 0 |
| longest_streak | INTEGER | DEFAULT 0 |
| last_activity_date | DATE | NULLABLE |
| updated_at | TIMESTAMPTZ | NOT NULL |

### Table 18: xp_transactions

Maintains the history of XP awards and adjustments.

| Column | Data Type | Constraint |
|---|---|---|
| id | UUID | Primary Key |
| student_id | UUID | Foreign Key |
| activity_type | VARCHAR(50) | NOT NULL |
| xp_amount | INTEGER | NOT NULL |
| reference_id | UUID | NULLABLE |
| idempotency_key | VARCHAR(150) | UNIQUE |
| awarded_at | TIMESTAMPTZ | NOT NULL |

### Table 19: badges

Stores available achievements.

| Column | Data Type | Constraint |
|---|---|---|
| id | UUID | Primary Key |
| badge_name | VARCHAR(100) | UNIQUE |
| description | TEXT | NULLABLE |
| icon_name | VARCHAR(100) | NULLABLE |
| requirement_type | VARCHAR(50) | NOT NULL |
| requirement_value | INTEGER | NOT NULL |

### Table 20: student_badges

Stores badges earned by individual students.

| Column | Data Type | Constraint |
|---|---|---|
| id | UUID | Primary Key |
| student_id | UUID | Foreign Key |
| badge_id | UUID | Foreign Key |
| earned_at | TIMESTAMPTZ | NOT NULL |

A unique constraint will be applied to student_id and badge_id.

### Table 21: daily_activities

Stores qualifying student learning activity by date.

| Column | Data Type | Constraint |
|---|---|---|
| id | UUID | Primary Key |
| student_id | UUID | Foreign Key |
| activity_date | DATE | NOT NULL |
| activity_type | VARCHAR(50) | NOT NULL |
| activity_count | INTEGER | DEFAULT 0 |
| completed_at | TIMESTAMPTZ | NOT NULL |

A unique constraint will be applied to student_id, activity_date and activity_type.

## 3.6 AI Assistant Tables

### Table 22: ai_conversations

Stores student AI conversation metadata.

| Column | Data Type | Constraint |
|---|---|---|
| id | UUID | Primary Key |
| student_id | UUID | Foreign Key |
| conversation_title | VARCHAR(200) | NULLABLE |
| created_at | TIMESTAMPTZ | NOT NULL |
| updated_at | TIMESTAMPTZ | NOT NULL |

### Table 23: ai_messages

Stores messages belonging to AI conversations.

| Column | Data Type | Constraint |
|---|---|---|
| id | UUID | Primary Key |
| conversation_id | UUID | Foreign Key |
| sender_type | VARCHAR(30) | NOT NULL |
| message_content | TEXT | NOT NULL |
| created_at | TIMESTAMPTZ | NOT NULL |

Access to AI conversation records will be restricted to authorized users.

## 3.7 Coding Practice Tables

### Table 24: coding_problems

Stores programming questions.

| Column | Data Type | Constraint |
|---|---|---|
| id | UUID | Primary Key |
| title | VARCHAR(200) | NOT NULL |
| description | TEXT | NOT NULL |
| difficulty | VARCHAR(30) | NOT NULL |
| topic_id | UUID | Foreign Key |
| constraints | TEXT | NULLABLE |
| created_at | TIMESTAMPTZ | NOT NULL |

### Table 25: coding_submissions

Stores student coding submissions and evaluation metadata.

| Column | Data Type | Constraint |
|---|---|---|
| id | UUID | Primary Key |
| student_id | UUID | Foreign Key |
| problem_id | UUID | Foreign Key |
| programming_language | VARCHAR(50) | NOT NULL |
| source_code | TEXT | NOT NULL |
| execution_status | VARCHAR(50) | NOT NULL |
| passed_test_cases | INTEGER | DEFAULT 0 |
| total_test_cases | INTEGER | DEFAULT 0 |
| execution_time_ms | INTEGER | NULLABLE |
| submitted_at | TIMESTAMPTZ | NOT NULL |

Code execution will be handled by an isolated execution environment. The database will store submission records and evaluation metadata rather than executing submitted code itself.

# 4. Entity Relationship Design

The database will maintain relationships between users, assessments, student performance and gamification records.

Major relationships include:

1. One role can be associated with multiple users.
2. One institution can have multiple student and teacher profiles.
3. One assessment can contain multiple questions.
4. One question can be included in multiple assessments.
5. One student can attempt multiple assessments.
6. One attempt can contain multiple student responses.
7. One completed attempt can generate one final result.
8. One attempt can contain multiple topic performance records.
9. One student can receive multiple recommendations.
10. One student can earn multiple badges.
11. One student can have multiple XP transactions.
12. One student can maintain multiple daily activity records.
13. One student can have multiple AI conversations.
14. One AI conversation can contain multiple messages.
15. One student can submit multiple coding solutions.

# 5. Primary Key and Foreign Key Strategy

## 5.1 Primary Keys

Every major entity will use a UUID primary key.

Advantages:

- Globally unique identifiers.
- Reduced dependence on sequential identifiers.
- Easier integration between independent services.
- Consistent identifier strategy across modules.

## 5.2 Foreign Keys

Foreign keys will maintain relationships between related entities.

Examples:

- users.role_id references roles.id.
- student_profiles.user_id references users.id.
- assessments.created_by references users.id.
- questions.topic_id references topics.id.
- assessment_attempts.student_id references users.id.
- student_responses.attempt_id references assessment_attempts.id.
- assessment_results.attempt_id references assessment_attempts.id.
- student_badges.badge_id references badges.id.

## 5.3 Constraints

The database will use:

- PRIMARY KEY constraints.
- FOREIGN KEY constraints.
- UNIQUE constraints.
- NOT NULL constraints.
- CHECK constraints.
- DEFAULT values.

These constraints will help preserve data integrity.

# 6. Database Normalization

The proposed relational schema will follow normalization principles.

## First Normal Form (1NF)

Each column will store atomic values, and repeating groups will be avoided.

Example: Assessment questions will be stored separately rather than as multiple question columns inside an assessment record.

## Second Normal Form (2NF)

Non-key attributes will depend on the complete candidate key.

For junction tables, attributes such as question order will depend on the relevant assessment-question relationship.

## Third Normal Form (3NF)

Non-key attributes will depend on the key, the whole key and nothing but the key.

For example, role descriptions will be maintained in the roles table instead of being repeatedly stored in user records.

The design will avoid unnecessary duplication while allowing carefully selected summary records for efficient dashboard retrieval.

# 7. Indexing Strategy

Indexes will be introduced for frequently queried columns.

| Table | Proposed Index |
|---|---|
| users | email, role_id |
| student_profiles | user_id, institution_id |
| assessments | assessment_type, is_active |
| assessment_questions | assessment_id |
| assessment_attempts | student_id, assessment_id, status |
| student_responses | attempt_id, question_id |
| assessment_results | attempt_id |
| topic_performance | attempt_id, topic_id |
| recommendations | student_id, status |
| xp_transactions | student_id, awarded_at |
| student_badges | student_id, badge_id |
| daily_activities | student_id, activity_date |
| ai_conversations | student_id, created_at |
| ai_messages | conversation_id, created_at |
| coding_submissions | student_id, problem_id |

Indexes will be reviewed against actual query patterns during implementation.

# 8. Data Integrity and Security

The database design will follow these practices:

1. Passwords will be stored only as secure password hashes.
2. Correct assessment answers will not be exposed through student-facing APIs.
3. Student records will be accessible only through authorized operations.
4. XP transactions will maintain an auditable reward history.
5. Unique constraints will prevent duplicate achievement records.
6. Assessment attempts and results will use database transactions where required.
7. Foreign-key constraints will maintain referential integrity.
8. AI conversation data will be protected through access controls.
9. Database credentials will be maintained through secure environment configuration.
10. Backups and recovery procedures will be established before production deployment.

# 9. Data Retention and Lifecycle

The system will establish data lifecycle policies for:

- User accounts.
- Assessment attempts.
- Assessment responses.
- Performance history.
- Gamification transactions.
- AI conversations.
- Coding submissions.

Records that are required for historical performance analysis will be retained according to institutional and platform policies.

Deletion and archival operations will preserve referential integrity and applicable privacy requirements.

# 10. Future Database Extensions

The schema may be extended to support:

- Company-specific assessment categories.
- Adaptive assessment difficulty.
- Resume analysis records.
- Interview simulation history.
- Advanced institutional analytics.
- Learning path management.
- Notification preferences.
- External learning integrations.

These extensions will be considered after the initial database structure is implemented and validated.

# 11. Conclusion

This database design establishes the proposed relational data model for SkillSprint.

The schema separates user management, assessment processing, analytics, gamification, AI interactions and coding practice into logically organized entities.

Primary keys, foreign keys, constraints, normalization and indexing will be used to maintain data integrity and support efficient information retrieval.

The design will serve as the reference for PostgreSQL schema creation, SQLAlchemy model development and database migration planning.

**Document Status: Proposed – Pending Database Design Review.**

**End of Document 05.**