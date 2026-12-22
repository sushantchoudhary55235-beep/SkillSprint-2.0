import { useEffect, useState } from 'react';
import { useAuth } from '../../context/AuthContext';
import { api, User } from '../../services/api';
import './StudentProfile.css';

interface ProfileState {
  profile: {
    user: User | null;
    student_profile: {
      id: string;
      user_id: string;
      student_id: string;
      institution_id: string | null;
      institution_name: string | null;
    } | null;
  } | null;
  loading: boolean;
  error: string | null;
}

export function StudentProfile() {
  const { isAuthenticated } = useAuth();
  const [profileState, setProfileState] = useState<ProfileState>({
    profile: null,
    loading: true,
    error: null,
  });

  useEffect(() => {
    if (!isAuthenticated) return;

    const fetchProfile = async () => {
      try {
        setProfileState(prev => ({ ...prev, loading: true, error: null }));
        const data = await api.request<{
          user: User;
          student_profile: {
            id: string;
            user_id: string;
            student_id: string;
            institution_id: string | null;
            institution_name: string | null;
          } | null;
        }>('/profiles/student/me', { method: 'GET' });
        setProfileState({ profile: data, loading: false, error: null });
      } catch (error) {
        setProfileState({
          profile: null,
          loading: false,
          error: error instanceof Error ? error.message : 'Failed to load profile',
        });
      }
    };

    fetchProfile();
  }, [isAuthenticated]);

  const { profile, loading, error } = profileState;

  if (loading) {
    return (
      <div className="student-profile">
        <div className="profile-loading" role="status" aria-live="polite">
          <div className="loading-spinner" aria-hidden="true"></div>
          <p>Loading your profile...</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="student-profile">
        <div className="profile-error">
          <p>{error}</p>
          <button onClick={() => window.location.reload()} className="btn btn-secondary">
            Retry
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="student-profile">
      <section className="profile-header">
        <div className="profile-avatar" aria-hidden="true">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/>
            <circle cx="12" cy="7" r="4"/>
          </svg>
        </div>
        <h1>Profile</h1>
        {profile?.student_profile && (
          <p className="profile-subtitle">
            Student ID: {profile.student_profile.student_id}
          </p>
        )}
      </section>

      <section className="profile-section">
        <h2>Personal Information</h2>
        <div className="profile-grid">
          <div className="profile-field">
            <span className="profile-label">Full Name</span>
            <span className="profile-value">{profile?.user?.full_name || '—'}</span>
          </div>
          <div className="profile-field">
            <span className="profile-label">Email</span>
            <span className="profile-value">{profile?.user?.email || '—'}</span>
          </div>
          <div className="profile-field">
            <span className="profile-label">Student ID</span>
            <span className="profile-value">{profile?.student_profile?.student_id || '—'}</span>
          </div>
          <div className="profile-field">
            <span className="profile-label">Institution</span>
            <span className="profile-value">{profile?.student_profile?.institution_name || 'Not set'}</span>
          </div>
          <div className="profile-field">
            <span className="profile-label">Role</span>
            <span className="profile-value">Student</span>
          </div>
          <div className="profile-field">
            <span className="profile-label">Status</span>
            <span className="profile-value">{profile?.user?.status || '—'}</span>
          </div>
          <div className="profile-field">
            <span className="profile-label">Verified</span>
            <span className="profile-value">{profile?.user?.is_verified ? 'Yes' : 'No'}</span>
          </div>
          <div className="profile-field">
            <span className="profile-label">Member Since</span>
            <span className="profile-value">{profile?.user?.created_at ? new Date(profile.user.created_at).toLocaleDateString() : '—'}</span>
          </div>
        </div>
      </section>

      {profile?.student_profile?.institution_name && (
        <section className="profile-section">
          <h2>Institution</h2>
          <div className="profile-info-card">
            <p>{profile?.student_profile?.institution_name}</p>
          </div>
        </section>
      )}
    </div>
  );
}
