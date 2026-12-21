"""
API v1 Routes

Version 1 API endpoints.
"""
from app.api.v1 import auth, users, institutions, profiles, questions, coding, assessments, gamification, analytics, ai, admin, supabase_auth

__all__ = ["auth", "users", "institutions", "profiles", "questions", "coding", "assessments", "gamification", "analytics", "ai", "admin", "supabase_auth"]