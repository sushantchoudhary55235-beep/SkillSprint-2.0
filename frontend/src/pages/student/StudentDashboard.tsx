import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import { api, StudentDashboardData } from '../../services/api';
import './StudentDashboard.css';

interface DashboardState {
  data: StudentDashboardData | null;
  loading: boolean;
  error: string | null;
}

export function StudentDashboard() {
  const { user, isAuthenticated } = useAuth();
  const [dashboardState, setDashboardState] = useState<DashboardState>({
    data: null,
    loading: true,
    error: null,
  });

  useEffect(() => {
    if (!isAuthenticated) return;

    const fetchDashboard = async () => {
      try {
        setDashboardState(prev => ({ ...prev, loading: true, error: null }));
        const data = await api.getStudentDashboard();
        setDashboardState({ data, loading: false, error: null });
      } catch (error) {
        setDashboardState({
          data: null,
          loading: false,
          error: error instanceof Error ? error.message : 'Failed to load dashboard',
        });
      }
    };

    fetchDashboard();
  }, [isAuthenticated]);

  const { data, loading, error } = dashboardState;

  // Extract first name from full name
  const firstName = user?.full_name?.split(' ')[0] || 'Student';

  if (loading) {
    return (
      <div className="student-dashboard">
        <div className="dashboard-loading" role="status" aria-live="polite">
          <div className="loading-spinner" aria-hidden="true"></div>
          <p>Loading your dashboard...</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="student-dashboard">
        <section className="welcome-section" aria-labelledby="welcome-title">
          <div className="welcome-content">
            <h1 id="welcome-title" className="welcome-title">
              Welcome back, <span className="highlight">{firstName}</span>!
            </h1>
            <p className="welcome-subtitle">
              Unable to load your dashboard data. Please try again later.
            </p>
          </div>
        </section>
        <div className="alert alert-error" role="alert">
          <p>{error}</p>
          <button onClick={() => window.location.reload()} className="btn btn-secondary">
            Retry
          </button>
        </div>
      </div>
    );
  }

  // Default empty data if API fails
  const dashboard = data || {
    readiness_score: 0,
    xp: 0,
    streak_days: 0,
    learning_progress: {
      aptitude: { completed: 0, total: 0, next_topic: 'Start with Quantitative Aptitude' },
      coding: { completed: 0, total: 0, next_topic: 'Start with Arrays & Strings' },
      technical: { completed: 0, total: 0, next_topic: 'Start with System Design Basics' },
    },
    recent_assessments: [],
    recent_activity: [],
    streak: {
      current: 0,
      longest: 0,
      days: Array.from({ length: 14 }, (_, i) => ({ day: i + 1, active: false, today: i === 13 })),
    },
    xp_breakdown: [],
    badges: [],
  };

  const hasAnyProgress = dashboard.learning_progress.aptitude.completed > 0 ||
    dashboard.learning_progress.coding.completed > 0 ||
    dashboard.learning_progress.technical.completed > 0 ||
    dashboard.recent_assessments.length > 0 ||
    dashboard.recent_activity.length > 0 ||
    dashboard.streak.current > 0 ||
    dashboard.xp > 0;

  return (
    <div className="student-dashboard">
      <section className="welcome-section" aria-labelledby="welcome-title">
        <div className="welcome-content">
          <h1 id="welcome-title" className="welcome-title">
            Welcome back, <span className="highlight">{firstName}</span>!
          </h1>
          <p className="welcome-subtitle">
            {hasAnyProgress
              ? 'Here\'s your placement preparation overview. Keep up the great work!'
              : 'Ready to start your placement preparation journey? Begin with an assessment or dive into learning.'}
          </p>
        </div>
        <div className="welcome-stats">
          <div className="stat-card">
            <span className="stat-value">{dashboard.readiness_score}%</span>
            <span className="stat-label">Readiness Score</span>
            <div className="stat-trend">
              {dashboard.readiness_score > 0 ? 'Assessed' : 'Not yet assessed'}
            </div>
          </div>
          <div className="stat-card">
            <span className="stat-value">{dashboard.streak_days}</span>
            <span className="stat-label">Days Streak</span>
            <div className="stat-trend">
              {dashboard.streak_days > 0 ? `Longest: ${dashboard.streak.longest} days` : 'Start your streak today'}
            </div>
          </div>
          <div className="stat-card">
            <span className="stat-value">{dashboard.xp.toLocaleString()}</span>
            <span className="stat-label">Total XP</span>
            <div className="stat-trend">
              {dashboard.xp > 0 ? 'Earned from practice' : 'Earn XP by practicing'}
            </div>
          </div>
        </div>
      </section>

      <section className="progress-section" aria-labelledby="progress-title">
        <header className="section-header">
          <h2 id="progress-title" className="section-title">Learning Progress</h2>
          <Link to="/dashboard/learning" className="section-link">Browse all topics</Link>
        </header>
        <div className="progress-grid">
          <article className="progress-card">
            <div className="progress-header">
              <div className="progress-icon aptitude" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M12 20h9"/>
                  <path d="M16.5 3.5a2.121 2.121 0 0 1 3 3L7 19l-4 1 1-4L16.5 3.5z"/>
                </svg>
              </div>
              <div className="progress-info">
                <h3>Aptitude</h3>
                <span className="progress-percent">
                  {dashboard.learning_progress.aptitude.total > 0
                    ? `${Math.round((dashboard.learning_progress.aptitude.completed / dashboard.learning_progress.aptitude.total) * 100)}%`
                    : 'Not started'}
                </span>
              </div>
            </div>
            <div className="progress-bar">
              <div
                className="progress-fill"
                style={{
                  width: dashboard.learning_progress.aptitude.total > 0
                    ? `${(dashboard.learning_progress.aptitude.completed / dashboard.learning_progress.aptitude.total) * 100}%`
                    : '0%',
                }}
              ></div>
            </div>
            <div className="progress-meta">
              <span>
                {dashboard.learning_progress.aptitude.completed} of {dashboard.learning_progress.aptitude.total} topics completed
              </span>
              <span className="next-session">Next: {dashboard.learning_progress.aptitude.next_topic}</span>
            </div>
          </article>

          <article className="progress-card">
            <div className="progress-header">
              <div className="progress-icon coding" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <polyline points="16 18 22 12 16 6"/>
                  <polyline points="8 6 2 12 8 18"/>
                </svg>
              </div>
              <div className="progress-info">
                <h3>Coding</h3>
                <span className="progress-percent">
                  {dashboard.learning_progress.coding.total > 0
                    ? `${Math.round((dashboard.learning_progress.coding.completed / dashboard.learning_progress.coding.total) * 100)}%`
                    : 'Not started'}
                </span>
              </div>
            </div>
            <div className="progress-bar">
              <div
                className="progress-fill"
                style={{
                  width: dashboard.learning_progress.coding.total > 0
                    ? `${(dashboard.learning_progress.coding.completed / dashboard.learning_progress.coding.total) * 100}%`
                    : '0%',
                }}
              ></div>
            </div>
            <div className="progress-meta">
              <span>
                {dashboard.learning_progress.coding.completed} of {dashboard.learning_progress.coding.total} problems solved
              </span>
              <span className="next-session">Next: {dashboard.learning_progress.coding.next_topic}</span>
            </div>
          </article>

          <article className="progress-card">
            <div className="progress-header">
              <div className="progress-icon technical" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <rect x="2" y="3" width="20" height="14" rx="2"/>
                  <path d="M8 21h8"/>
                  <path d="M12 17v4"/>
                </svg>
              </div>
              <div className="progress-info">
                <h3>Technical</h3>
                <span className="progress-percent">
                  {dashboard.learning_progress.technical.total > 0
                    ? `${Math.round((dashboard.learning_progress.technical.completed / dashboard.learning_progress.technical.total) * 100)}%`
                    : 'Not started'}
                </span>
              </div>
            </div>
            <div className="progress-bar">
              <div
                className="progress-fill"
                style={{
                  width: dashboard.learning_progress.technical.total > 0
                    ? `${(dashboard.learning_progress.technical.completed / dashboard.learning_progress.technical.total) * 100}%`
                    : '0%',
                }}
              ></div>
            </div>
            <div className="progress-meta">
              <span>
                {dashboard.learning_progress.technical.completed} of {dashboard.learning_progress.technical.total} modules completed
              </span>
              <span className="next-session">Next: {dashboard.learning_progress.technical.next_topic}</span>
            </div>
          </article>
        </div>
      </section>

      <div className="two-column-grid">
        <section className="assessment-section" aria-labelledby="assessment-title">
          <header className="section-header">
            <h2 id="assessment-title" className="section-title">Recent Assessments</h2>
            <Link to="/dashboard/testing" className="section-link">View all</Link>
          </header>
          {dashboard.recent_assessments.length > 0 ? (
            <div className="assessment-list">
              {dashboard.recent_assessments.map((assessment) => (
                <article key={assessment.id} className="assessment-item">
                  <div className="assessment-icon">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                      <path d="M9 11l3 3L22 4"/>
                      <path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/>
                    </svg>
                  </div>
                  <div className="assessment-info">
                    <h3>{assessment.title}</h3>
                    <p>
                      {assessment.completed_at
                        ? `Completed · ${assessment.score}% score`
                        : 'Not started'}
                    </p>
                  </div>
                  <span className={`badge badge-${assessment.status === 'passed' ? 'success' : assessment.status === 'needs_review' ? 'warning' : 'info'}`}>
                    {assessment.status === 'passed' ? 'Passed' : assessment.status === 'needs_review' ? 'Needs Review' : assessment.status === 'upcoming' ? 'Upcoming' : 'In Progress'}
                  </span>
                </article>
              ))}
            </div>
          ) : (
            <div className="empty-state">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <path d="M9 11l3 3L22 4"/>
                <path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/>
              </svg>
              <h3>No assessments yet</h3>
              <p>Take a diagnostic test to measure your current skills and get personalized recommendations.</p>
              <Link to="/dashboard/testing" className="btn btn-primary">
                Take Your First Assessment
              </Link>
            </div>
          )}
        </section>

        <section className="activity-section" aria-labelledby="activity-title">
          <header className="section-header">
            <h2 id="activity-title" className="section-title">Recent Activity</h2>
            <Link to="/dashboard/reports" className="section-link">View all</Link>
          </header>
          {dashboard.recent_activity.length > 0 ? (
            <div className="activity-list">
              {dashboard.recent_activity.map((activity) => (
                <article key={activity.id} className="activity-item">
                  <div className={`activity-icon ${activity.type}`} aria-hidden="true">
                    {activity.type === 'completed' && (
                      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                        <polyline points="20 6 9 17 4 12"/>
                      </svg>
                    )}
                    {activity.type === 'streak' && (
                      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                        <polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/>
                      </svg>
                    )}
                    {activity.type === 'badge' && (
                      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                        <path d="M12 2l3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l6.91-1.01L12 2z"/>
                      </svg>
                    )}
                    {activity.type === 'assessment' && (
                      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                        <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
                        <polyline points="14 2 14 8 20 8"/>
                      </svg>
                    )}
                  </div>
                  <div className="activity-info">
                    <p><strong>{activity.title}</strong> {activity.description}</p>
                    <span className="activity-time">{activity.time_ago}</span>
                  </div>
                  {activity.xp_earned !== null && (
                    <span className="activity-xp">+{activity.xp_earned} XP</span>
                  )}
                </article>
              ))}
            </div>
          ) : (
            <div className="empty-state">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <path d="M17 18a5 5 0 0 0-10 0"/>
                <path d="M12 2v7"/>
                <path d="M12 16v3"/>
              </svg>
              <h3>No activity yet</h3>
              <p>Your learning activity will appear here once you start practicing.</p>
              <Link to="/dashboard/learning" className="btn btn-primary">
                Start Learning
              </Link>
            </div>
          )}
        </section>
      </div>

      <section className="streak-xp-section" aria-labelledby="streak-xp-title">
        <header className="section-header">
          <h2 id="streak-xp-title" className="section-title">Streak & XP</h2>
        </header>
        <div className="streak-xp-grid">
          <article className="streak-card">
            <div className="streak-header">
              <div className="streak-icon" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M17 18a5 5 0 0 0-10 0"/>
                  <path d="M12 2v7"/>
                  <path d="M12 16v3"/>
                  <path d="M4.93 12.93l1.41 1.41"/>
                  <path d="M17.66 12.93l1.41 1.41"/>
                  <path d="M6.34 17.66l1.41-1.41"/>
                  <path d="M16.23 7.34l1.41-1.41"/>
                </svg>
              </div>
              <div>
                <p className="streak-label">Current Streak</p>
                <p className="streak-value">{dashboard.streak.current} day{dashboard.streak.current !== 1 ? 's' : ''}</p>
              </div>
            </div>
            <div className="streak-visual">
              <div className="streak-days">
                {dashboard.streak.days.map((day, i) => (
                  <div
                    key={i}
                    className={`streak-day ${day.active ? 'active' : ''} ${day.today ? 'today' : ''}`}
                    title={day.today ? 'Today' : `Day ${day.day}`}
                  >
                    {day.today && day.active && <span className="flame">🔥</span>}
                  </div>
                ))}
              </div>
              <p className="streak-caption">
                {dashboard.streak.current > 0
                  ? `Keep it up! ${14 - dashboard.streak.current} more days for a 2-week streak.`
                  : 'Complete a practice session or assessment to start your streak.'}
              </p>
            </div>
          </article>

          <article className="xp-card">
            <div className="xp-header">
              <div className="xp-icon" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/>
                </svg>
              </div>
              <div>
                <p className="xp-label">Total XP</p>
                <p className="xp-value">{dashboard.xp.toLocaleString()}</p>
              </div>
            </div>
            <div className="xp-level">
              <div className="xp-level-info">
                <span>Level 1</span>
                <span>{dashboard.xp.toLocaleString()} / 1,000 XP</span>
              </div>
              <div className="xp-bar">
                <div
                  className="xp-fill"
                  style={{ width: `${Math.min((dashboard.xp / 1000) * 100, 100)}%` }}
                ></div>
              </div>
              <p className="xp-caption">
                {dashboard.xp < 1000
                  ? `${(1000 - dashboard.xp).toLocaleString()} XP to reach Level 2`
                  : 'Level 2 reached!'}
              </p>
            </div>
            {dashboard.xp_breakdown.length > 0 ? (
              <div className="xp-breakdown">
                {dashboard.xp_breakdown.map((source, i) => (
                  <div key={i} className="xp-source">
                    <span>{source.source}</span>
                    <span>{source.xp.toLocaleString()} XP</span>
                  </div>
                ))}
              </div>
            ) : (
              <div className="xp-breakdown empty-xp">
                <p>Earn XP by completing assessments, practice sessions, and maintaining streaks.</p>
              </div>
            )}
          </article>
        </div>
      </section>

      {!hasAnyProgress && (
        <section className="getting-started-section" aria-labelledby="getting-started-title">
          <header className="section-header">
            <h2 id="getting-started-title" className="section-title">Get Started</h2>
          </header>
          <div className="getting-started-grid">
            <Link to="/dashboard/testing" className="getting-started-card">
              <div className="getting-started-icon" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M9 11l3 3L22 4"/>
                  <path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/>
                </svg>
              </div>
              <h3>Take an Assessment</h3>
              <p>Measure your current skills with a diagnostic test and get personalized learning recommendations.</p>
              <span className="cta-label">Start Assessment →</span>
            </Link>
            <Link to="/dashboard/learning" className="getting-started-card">
              <div className="getting-started-icon" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z"/>
                  <path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z"/>
                </svg>
              </div>
              <h3>Start Learning</h3>
              <p>Explore learning modules for Aptitude, Coding, and Technical subjects at your own pace.</p>
              <span className="cta-label">Browse Topics →</span>
            </Link>
          </div>
        </section>
      )}
    </div>
  );
}