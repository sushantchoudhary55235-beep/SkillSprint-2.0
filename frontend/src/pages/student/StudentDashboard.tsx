import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import { api, StudentDashboardData, LearningRoadmapData } from '../../services/api';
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
  const [roadmap, setRoadmap] = useState<LearningRoadmapData | null>(null);
  const [roadmapError, setRoadmapError] = useState<string | null>(null);

  useEffect(() => {
    if (!isAuthenticated) return;
    let active = true;
    api.getLearningRoadmap()
      .then(result => { if (active) setRoadmap(result); })
      .catch(() => { if (active) setRoadmapError('Your personalized plan is temporarily unavailable.'); });
    return () => { active = false; };
  }, [isAuthenticated]);

  const displayName = data?.student?.full_name?.split(' ')[0] || user?.full_name?.split(' ')[0] || 'Student';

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
              Welcome back, <span className="highlight">{displayName}</span>!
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

  const hasAnyProgress = (data?.categories || []).some(c => c.questions_attempted > 0) ||
    (data?.recent_assessments || []).length > 0 ||
    (data?.recent_activity || []).length > 0 ||
    (data?.streak?.current_streak || 0) > 0 ||
    (data?.xp?.total_xp || 0) > 0;

  return (
    <div className="student-dashboard">
      <section className="welcome-section" aria-labelledby="welcome-title">
        <div className="welcome-content">
          <h1 id="welcome-title" className="welcome-title">
            Welcome back, <span className="highlight">{displayName}</span>!
          </h1>
          {data?.student?.student_id && (
            <p className="welcome-subtitle">
              Student ID: {data.student.student_id}</p>
          )}
          {data?.student?.institution_name && (
            <p className="welcome-subtitle">
              Institution: {data.student.institution_name}</p>
          )}
          <p className="welcome-subtitle">
            {hasAnyProgress
              ? 'Here is your placement preparation overview. Keep up the great work!'
              : 'Ready to start your placement preparation journey? Begin with an assessment or dive into learning.'}
          </p>
        </div>
        <div className="welcome-stats">
          {data?.xp && (
            <div className="stat-card">
              <span className="stat-value">{data.xp.total_xp.toLocaleString()}</span>
              <span className="stat-label">Total XP</span>
              <div className="stat-trend">
                {data.xp.total_xp > 0 ? 'Earned from practice' : 'Earn XP by practicing'}
              </div>
            </div>
          )}
          {data?.streak && (
            <div className="stat-card">
              <span className="stat-value">{data.streak.current_streak}</span>
              <span className="stat-label">Current Streak</span>
              <div className="stat-trend">
                {data.streak.current_streak > 0 ? `Longest: ${data.streak.longest_streak} days` : 'Start your streak today'}
              </div>
            </div>
          )}
          {data?.progress && (
            <div className="stat-card">
              <span className="stat-value">{data.progress.completed_assessments}</span>
              <span className="stat-label">Completed Assessments</span>
              <div className="stat-trend">
                {data.progress.completed_assessments > 0 ? `${data.progress.avg_assessment_score?.toFixed(1) || '—'}% avg` : 'No assessments yet'}
              </div>
            </div>
          )}
        </div>
      </section>

      <section className="daily-plan-section" aria-labelledby="daily-plan-title">
        <header className="section-header">
          <div><p className="daily-plan-eyebrow">A little progress, every day</p><h2 id="daily-plan-title" className="section-title">Your daily learning plan</h2></div>
          <Link to="/dashboard/roadmap" className="section-link">Full roadmap</Link>
        </header>
        <div className="daily-plan-summary"><div className="daily-plan-streak"><span aria-hidden="true">🔥</span><strong>{data?.streak?.current_streak ?? 0}</strong><span>day streak</span></div><p>{roadmap?.based_on_attempts ? `Picked from your progress across ${roadmap.based_on_attempts} assessment${roadmap.based_on_attempts === 1 ? '' : 's'}.` : 'Your plan adapts as you practice. Start with a quick skill check.'}</p></div>
        {roadmapError && <p className="daily-plan-note" role="status">{roadmapError} You can still start a practice session below.</p>}
        {roadmap?.items.length ? <div className="daily-plan-list">{roadmap.items.slice(0, 3).map((item, index) => (
          <article className="daily-plan-item" key={item.category_id}>
            <span className={`daily-plan-number${index === 0 ? ' featured' : ''}`}>{index === 0 ? '✦' : String(index + 1).padStart(2, '0')}</span>
            <div className="daily-plan-item-copy"><span className={`daily-plan-priority priority-${item.priority}`}>{item.priority === 'maintain' ? 'Keep sharp' : `${item.priority} priority`}</span><h3>{item.category_name}</h3><p>{item.recommendation}</p><span className="daily-plan-meta">{item.suggested_questions} questions · about {item.estimated_minutes} min · {item.accuracy === null ? 'baseline not set' : `${Math.round(item.accuracy)}% accuracy`}</span></div>
            <Link className="daily-plan-action" to="/dashboard/ai-quiz" aria-label={`Practice ${item.category_name}`}>Practice <span aria-hidden="true">→</span></Link>
          </article>
        ))}</div> : !roadmapError ? <div className="daily-plan-empty"><div><h3>Your first learning session starts here</h3><p>Take a short diagnostic assessment to help tailor the topics in your plan.</p></div><Link to="/dashboard/testing" className="btn btn-primary">Take assessment</Link></div> : <div className="daily-plan-empty"><div><h3>Ready for a quick win?</h3><p>Try a practice quiz or take an assessment to move your skills forward today.</p></div><Link to="/dashboard/ai-quiz" className="btn btn-primary">Start practicing</Link></div>}
      </section>

      <section className="progress-section" aria-labelledby="progress-title">
        <header className="section-header">
          <h2 id="progress-title" className="section-title">Learning Progress</h2>
          <Link to="/dashboard/learning" className="section-link">Browse all topics</Link>
        </header>
        <div className="progress-grid">
          {(data?.categories || []).map((cat) => (
            <article key={cat.category_id || cat.category_name || 'unknown'} className="progress-card">
              <div className="progress-header">
                <div className="progress-icon" aria-hidden="true">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <path d="M12 20h9"/>
                    <path d="M16.5 3.5a2.121 2.121 0 0 1 3 3L7 19l-4 1 1-4L16.5 3.5z"/>
                  </svg>
                </div>
                <div className="progress-info">
                  <h3>{cat.category_name || 'Topic'}</h3>
                  <span className="progress-percent">
                    {cat.questions_attempted > 0
                      ? `${Math.round((cat.questions_correct / cat.questions_attempted) * 100)}%`
                      : 'Not started'}
                  </span>
                </div>
              </div>
              <div className="progress-bar">
                <div
                  className="progress-fill"
                  style={{
                    width: cat.questions_attempted > 0
                      ? `${(cat.questions_correct / cat.questions_attempted) * 100}%`
                      : '0%',
                  }}
                ></div>
              </div>
              <div className="progress-meta">
                <span>
                  {cat.questions_correct} of {cat.questions_attempted} correct
                </span>
                {cat.category_path && (
                  <span className="next-session">{cat.category_path}</span>
                )}
              </div>
            </article>
          ))}
          {(!data?.categories || data.categories.length === 0) && (
            <div className="empty-state">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <path d="M12 20h9"/>
                <path d="M16.5 3.5a2.121 2.121 0 0 1 3 3L7 19l-4 1 1-4L16.5 3.5z"/>
              </svg>
              <h3>No learning activity yet</h3>
              <p>Complete some questions to see your progress by topic.</p>
              <Link to="/dashboard/testing" className="btn btn-primary">
                Start Practicing
              </Link>
            </div>
          )}
        </div>
      </section>

      <div className="two-column-grid">
        <section className="assessment-section" aria-labelledby="assessment-title">
          <header className="section-header">
            <h2 id="assessment-title" className="section-title">Recent Assessments</h2>
            <Link to="/dashboard/testing" className="section-link">View all</Link>
          </header>
          {data?.recent_assessments && data.recent_assessments.length > 0 ? (
            <div className="assessment-list">
              {data.recent_assessments.map((assessment) => (
                <article key={assessment.id} className="assessment-item">
                  <div className="assessment-icon">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                      <path d="M9 11l3 3L22 4"/>
                      <path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/>
                    </svg>
                  </div>
                  <div className="assessment-info">
                    <h3>{assessment.assessment_title}</h3>
                    <p>
                      {assessment.submitted_at
                        ? `Submitted · ${assessment.percentage?.toFixed(0) || assessment.score?.toFixed(0) || '—'}%`
                        : assessment.started_at
                        ? 'In progress'
                        : 'Not started'}
                    </p>
                  </div>
                  <span className={`badge badge-${assessment.status === 'SUBMITTED' ? 'success' : assessment.status === 'IN_PROGRESS' ? 'info' : 'warning'}`}>
                    {assessment.status === 'SUBMITTED' ? 'Completed' : assessment.status === 'IN_PROGRESS' ? 'In Progress' : 'Not submitted'}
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
          {data?.recent_activity && data.recent_activity.length > 0 ? (
            <div className="activity-list">
              {data.recent_activity.map((activity) => (
                <article key={activity.id} className="activity-item">
                  <div className={`activity-icon activity-icon-${activity.reward_type === 'streak' ? 'streak' : activity.reward_type === 'badge' ? 'badge' : 'completed'}`} aria-hidden="true">
                    {activity.reward_type === 'streak' && (
                      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                        <polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/>
                      </svg>
                    )}
                    {activity.reward_type === 'badge' && (
                      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                        <path d="M12 2l3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l6.91-1.01L12 2z"/>
                      </svg>
                    )}
                    {(activity.reward_type === 'assessment' || activity.reward_type === 'question') && (
                      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                        <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
                        <polyline points="14 2 14 8 20 8"/>
                      </svg>
                    )}
                    {activity.reward_type === 'xp' && (
                      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                        <polyline points="20 6 9 17 4 12"/>
                      </svg>
                    )}
                  </div>
                  <div className="activity-info">
                    <p><strong>{activity.title}</strong> {activity.description || ''}</p>
                    <span className="activity-time">{new Date(activity.created_at).toLocaleString()}</span>
                  </div>
                  {activity.amount !== null && (
                    <span className="activity-xp">+{activity.amount} XP</span>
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
                <p className="streak-value">{data?.streak?.current_streak ?? 0} day{(data?.streak?.current_streak ?? 0) !== 1 ? 's' : ''}</p>
              </div>
            </div>
            <div className="streak-visual">
              <div className="streak-days">
                {Array.from({ length: 14 }, (_, i: number) => (
                  <div
                    key={i}
                    className={`streak-day ${i >= 14 - Math.min(data?.streak?.current_streak || 0, 14) ? 'active' : ''} ${i === 13 ? 'today' : ''}`}
                    title={i === 13 ? 'Today' : `Day ${i + 1}`}
                    aria-label={`Day ${i + 1}: ${i >= 14 - Math.min(data?.streak?.current_streak || 0, 14) ? 'Active' : 'Inactive'}`}
                  >
                    {i === 13 && (data?.streak?.current_streak || 0) > 0 && <span className="flame">🔥</span>}
                  </div>
                ))}
              </div>
              <p className="streak-caption">
                {data?.streak && (data.streak.current_streak ?? 0) > 0
                  ? `Keep your streak going! Current: ${data.streak.current_streak} days, longest: ${data.streak.longest_streak} days.`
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
                <p className="xp-value">{data?.xp?.total_xp?.toLocaleString() ?? '0'}</p>
              </div>
            </div>
            {data?.xp && (
              <div className="xp-level">
                <div className="xp-level-info">
                  <span>Level {data.xp.level}</span>
                  <span>{data.xp.total_xp.toLocaleString()} / {data.xp.level_up_threshold.toLocaleString()} XP</span>
                </div>
                <div className="xp-bar">
                  <div
                    className="xp-fill"
                    style={{ width: `${Math.min((data.xp.total_xp / data.xp.level_up_threshold) * 100, 100)}%` }}
                  ></div>
                </div>
                <p className="xp-caption">
                  {data.xp.total_xp < data.xp.level_up_threshold
                    ? `${(data.xp.level_up_threshold - data.xp.total_xp).toLocaleString()} XP to reach Level ${data.xp.level + 1}`
                    : 'Level up!'}
                </p>
              </div>
            )}
            {data?.badges && data.badges.length > 0 ? (
              <div className="xp-breakdown">
                {data.badges.slice(0, 5).map((badge) => (
                  <div key={badge.id} className="xp-source">
                    <span className="badge-name">{badge.title}</span>
                    <span className="badge-date">{badge.unlocked_at ? new Date(badge.unlocked_at).toLocaleDateString() : 'Earned'}</span>
                  </div>
                ))}
                {data.badges.length > 5 && (
                  <div className="xp-source more-badges">+{data.badges.length - 5} more</div>
                )}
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
