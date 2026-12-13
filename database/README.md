# SkillSprint Database

This directory contains database-related files for the SkillSprint platform.

## Directory Structure

```
database/
├── schema/     # Database schema definitions and references
├── seeds/      # Seed data for development and testing
└── README.md   # This file
```

## Purpose

### schema/
Contains SQL schema files, ER diagrams, and schema documentation.
- Table definitions
- Indexes and constraints
- Relationship diagrams
- Migration reference schemas

### seeds/
Contains seed data scripts for populating the database with initial data.
- Reference data (roles, categories, difficulty levels)
- Development test data
- Demo/sample data for local development

## Usage

Database migrations are managed through Alembic in the `backend/` directory:
- `backend/alembic.ini` - Alembic configuration
- `backend/migrations/` - Migration scripts

To run migrations:
```bash
cd backend
alembic upgrade head
```

To create a new migration:
```bash
cd backend
alembic revision --autogenerate -m "description"
```

## Seed Data

Seed data can be loaded using custom scripts or through Alembic migration files with data operations.

## Notes

- This directory does not contain live database connections
- No actual database is created here - it's for reference and seed data only
- Production database setup should be handled through deployment scripts