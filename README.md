# SkillSprint

**AI-Powered Gamified Placement Preparation and Readiness Platform**

---

## 📋 Project Overview

SkillSprint is a comprehensive, AI-driven platform designed to help students prepare for campus placements through personalized learning paths, adaptive assessments, gamified practice sessions, and intelligent analytics. The platform bridges the gap between academic knowledge and industry requirements by providing targeted preparation for aptitude tests, coding interviews, and technical assessments.

---

## ❗ Problem Statement

- **Lack of Personalized Preparation**: Students follow generic study plans that don't address their individual weaknesses
- **No Real-Time Feedback**: Traditional preparation lacks immediate, actionable insights on performance
- **Disconnected Resources**: Study materials, practice tests, and interview prep are scattered across multiple platforms
- **Insufficient Gamification**: Low engagement due to absence of game mechanics that drive consistent practice
- **Limited AI Integration**: Existing platforms don't leverage AI for adaptive learning and intelligent recommendations

---

## 💡 Proposed Solution

SkillSprint provides an **integrated, AI-powered platform** that:

1. **Assesses** current skill levels through adaptive diagnostic tests
2. **Diagnoses** specific knowledge gaps and weak areas
3. **Personalizes** learning paths based on individual performance
4. **Gamifies** practice with streaks, badges, leaderboards, and challenges
5. **Analyzes** progress with detailed analytics and predictive insights
6. **Recommends** targeted content using AI-powered content matching

---

## ✨ Main Features

### For Students
- 🎯 **Adaptive Assessments** - AI-driven diagnostic tests that adjust difficulty in real-time
- 📚 **Personalized Learning Paths** - Custom study plans based on strengths and weaknesses
- 🏆 **Gamified Practice** - Streaks, XP, badges, leaderboards, and daily challenges
- 💻 **Coding Playground** - Integrated IDE with instant feedback and AI hints
- 📊 **Progress Analytics** - Detailed performance tracking with predictive placement readiness scores
- 🤖 **AI Assistant** - Context-aware help, explanations, and interview simulation

### For Teachers/Placement Officers
- 👥 **Student Management** - Cohort oversight and individual progress tracking
- 📈 **Class Analytics** - Aggregate performance metrics and cohort comparisons
- 🎯 **Custom Assessments** - Create and schedule tailored tests
- 📋 **Placement Reports** - Generate readiness reports for companies

### For Administrators
- ⚙️ **Platform Configuration** - Global settings, user management, content moderation
- 📊 **System Analytics** - Platform usage, engagement metrics, and health monitoring
- 🔐 **Access Control** - Role-based permissions and audit logs

---

## 👥 User Roles

| Role | Description | Key Capabilities |
|------|-------------|------------------|
| **Student** | Primary learner preparing for placements | Assessments, practice, analytics, AI assistant, gamification |
| **Teacher** | Placement officer or faculty mentor | Student oversight, custom tests, cohort analytics, reports |
| **Admin** | Platform administrator | User management, system config, content moderation, analytics |

---

## 🛠 Technology Stack

### Frontend
- **React 18** - Modern UI library with hooks and concurrent features
- **TypeScript** - Type-safe development
- **Vite** - Fast build tool and dev server
- **React Router v6** - Client-side routing
- **Tailwind CSS** (planned) - Utility-first styling
- **Vitest** - Unit testing framework

### Backend
- **Python 3.11+** - Core language
- **FastAPI** - High-performance async web framework
- **Pydantic v2** - Data validation and settings management
- **SQLAlchemy 2.0** - Async ORM with modern patterns
- **Alembic** - Database migrations
- **PostgreSQL** - Primary database
- **psycopg** - PostgreSQL driver
- **Pytest** - Testing framework

### Infrastructure & DevOps
- **Docker** - Containerization
- **GitHub Actions** - CI/CD pipelines
- **Git** - Version control

### AI Integration (Planned)
- **Google Gemini API** - AI-powered content generation, analysis, and recommendations

---

## 📁 High-Level Folder Structure

```
SkillSprint/
│
├── frontend/                 # React + TypeScript + Vite application
│   ├── public/              # Static assets
│   ├── src/
│   │   ├── assets/          # Images, fonts, styles
│   │   ├── components/      # Reusable UI components
│   │   ├── layouts/         # Page layouts
│   │   ├── pages/           # Page components
│   │   ├── features/        # Feature-based modules
│   │   │   ├── authentication/
│   │   │   ├── student/
│   │   │   ├── assessments/
│   │   │   ├── aptitude/
│   │   │   ├── coding/
│   │   │   ├── analytics/
│   │   │   ├── recommendations/
│   │   │   ├── gamification/
│   │   │   ├── ai-assistant/
│   │   │   ├── teacher/
│   │   │   └── admin/
│   │   ├── hooks/           # Custom React hooks
│   │   ├── services/        # API services and utilities
│   │   ├── context/         # React context providers
│   │   ├── routes/          # Routing configuration
│   │   ├── types/           # TypeScript type definitions
│   │   └── utils/           # Utility functions
│   ├── tests/               # Frontend tests
│   ├── package.json
│   ├── tsconfig.json
│   └── vite.config.ts
│
├── backend/                  # FastAPI + Python application
│   ├── app/
│   │   ├── api/v1/          # API version 1 endpoints
│   │   ├── core/            # Core configuration
│   │   ├── models/          # SQLAlchemy models
│   │   ├── schemas/         # Pydantic schemas
│   │   ├── services/        # Business logic
│   │   ├── repositories/    # Data access layer
│   │   ├── middleware/      # Custom middleware
│   │   ├── utils/           # Utility functions
│   │   └── main.py          # Application entry point
│   ├── migrations/          # Alembic migrations
│   ├── tests/               # Backend tests
│   ├── requirements.txt
│   ├── .env.example
│   └── alembic.ini
│
├── database/                 # Database schema and seeds
│   ├── schema/              # Schema references
│   ├── seeds/               # Seed data
│   └── README.md
│
├── tests/                    # Cross-cutting tests
│   ├── integration/         # Integration tests
│   ├── end_to_end/          # E2E tests
│   └── test_reports/        # Test reports
│
├── deployment/               # Deployment configuration
│   ├── docker/              # Dockerfiles and compose
│   ├── scripts/             # Deployment scripts
│   └── config/              # Environment configs
│
├── .github/
│   └── workflows/           # GitHub Actions CI/CD
│
├── Docs/                     # Project documentation (existing)
├── .gitignore
├── .env.example
├── README.md
├── LICENSE
└── CONTRIBUTING.md
```

---

## 🔄 Planned System Workflow

```
┌─────────┐     ┌──────────┐     ┌──────────┐     ┌─────────┐     ┌──────────┐
│ ASSESS  │ ──► │ DIAGNOSE │ ──► │ PRACTICE │ ──► │ ANALYSE │ ──► │ IMPROVE  │
└─────────┘     └──────────┘     └──────────┘     └─────────┘     └──────────┘
     │             │              │              │             │
     ▼             ▼              ▼              ▼             ▼
  Adaptive     Gap Analysis   Gamified      Progress      Personalized
  Diagnostic    & Profiling    Practice      Tracking      Recommendations
  Tests         (AI-Powered)   Sessions      & Insights    & Learning Paths
```

**ASSESS** → Students take adaptive diagnostic tests across aptitude, coding, and technical domains

**DIAGNOSE** → AI analyzes responses to identify specific knowledge gaps, misconceptions, and weak areas

**PRACTICE** → Personalized, gamified practice sessions targeting diagnosed weaknesses with spaced repetition

**ANALYSE** → Real-time analytics track progress, predict placement readiness, and highlight trends

**IMPROVE** → AI generates targeted recommendations, adjusts learning paths, and suggests next steps

---

## 📦 Installation Prerequisites

### Required Software
- **Node.js** ≥ 18.0.0 (for frontend)
- **Python** ≥ 3.11 (for backend)
- **PostgreSQL** ≥ 15 (for database)
- **Git** ≥ 2.40 (for version control)
- **Docker** ≥ 24.0 (optional, for containerized deployment)

### Recommended Tools
- **VS Code** with extensions: Python, TypeScript, Tailwind CSS, Docker
- **Postman** or **Insomnia** for API testing
- **pgAdmin** or **DBeaver** for database management

---

## 🚀 Frontend Setup (Future)

```bash
# Navigate to frontend directory
cd frontend

# Install dependencies
npm install

# Start development server
npm run dev

# Run tests
npm run test

# Build for production
npm run build
```

**Note**: Frontend is not yet initialized. Run `npm create vite@latest frontend -- --template react-ts` when ready to initialize.

---

## 🚀 Backend Setup (Future)

```bash
# Navigate to backend directory
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Copy environment template
cp .env.example .env
# Edit .env with your configuration

# Run database migrations
alembic upgrade head

# Start development server
uvicorn app.main:app --reload
```

**Note**: Backend structure is created but dependencies are not yet installed.

---

## ⚙️ Environment Variable Configuration

### Root `.env` (copy from `.env.example`)
```env
APP_NAME=SkillSprint
APP_ENV=development
DATABASE_URL=postgresql+psycopg://user:pass@localhost:5432/skillsprint
JWT_SECRET_KEY=your-secret-key
GEMINI_API_KEY=your-gemini-api-key
VITE_API_URL=http://localhost:8000/api/v1
```

### Backend `.env` (copy from `backend/.env.example`)
```env
APP_NAME=SkillSprint
APP_VERSION=1.0.0
APP_ENV=development
DEBUG=true
API_PREFIX=/api/v1
CORS_ORIGINS=http://localhost:3000,http://localhost:5173
DATABASE_URL=postgresql+psycopg://postgres:password@localhost:5432/skillsprint
JWT_SECRET_KEY=your-super-secret-jwt-key
JWT_ALGORITHM=HS256
JWT_EXPIRATION_MINUTES=10080
GEMINI_API_KEY=
```

### Generate Secure JWT Secret
```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

---

## 📊 Development Status

> ⚠️ **PROJECT UNDER ACTIVE DEVELOPMENT**
>
> This repository contains the **foundational project structure and configuration only**.
> No application features have been implemented yet.

### ✅ Completed
- [x] Project directory structure
- [x] Configuration files (package.json, tsconfig, vite.config, requirements.txt)
- [x] Backend entry point (FastAPI app with health check)
- [x] Environment templates (.env.example)
- [x] Git ignore configuration
- [x] Documentation structure (Docs/ folder with 7 planning documents)

### 🚧 In Progress
- [ ] Frontend initialization (Vite + React + TypeScript)
- [ ] Backend dependency installation
- [ ] Database schema design
- [ ] Authentication system
- [ ] Core API endpoints

### 📋 Planned
- [ ] Student dashboard and assessment modules
- [ ] Teacher/admin panels
- [ ] AI integration with Gemini API
- [ ] Gamification engine
- [ ] Real-time analytics
- [ ] Docker deployment configuration
- [ ] CI/CD pipelines

---

## 📄 License

This project is licensed under the **MIT License** - see the [LICENSE](LICENSE) file for details.

---

## 🤝 Contributing

Please read [CONTRIBUTING.md](CONTRIBUTING.md) for details on our code of conduct and the process for submitting pull requests.

---

## 📚 Documentation

Detailed project documentation is available in the [`Docs/`](Docs/) folder:

- [PRD.md](Docs/PRD.md) - Product Requirements Document
- [SRS.md](Docs/SRS.md) - Software Requirements Specification
- [System Architecture Overview.md](Docs/System%20Architecture%20Overview.md)
- [Database and Schema.md](Docs/Database%20and%20Schema.md)
- [Development Roadmap.md](Docs/Development%20Roadmap.md)
- [UI-UX flow.md](Docs/UI-UX%20flow.md)
- [Project Summary.md](Docs/Project%20Summary.md)

---

**SkillSprint** - Empowering students to sprint toward their dream placements 🚀