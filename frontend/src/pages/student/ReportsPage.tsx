import { useEffect, useState } from 'react';
import { useAuth } from '../../context/AuthContext';
import { api } from '../../services/api';
import './ReportsPage.css';

interface StudentAnalytics {
  student_id: string;
  summary: {
    questions_attempted: number;
    questions_answered: number;
    questions_correct: number;
    questions_incorrect: number;
    questions_unanswered: number;
    accuracy: number | null;
    total_practice_time_seconds: number;
    completed_assessments: number;
    avg_assessment_score: number | null;
    total_assessment_points_earned: number | null;
    total_assessment_max_score: number | null;
  };
  category_strengths: Array<{
    category_id: string | null;
    category_name: string | null;
    category_path: string | null;
    questions_attempted: number;
    questions_answered: number;
    questions_correct: number;
    questions_incorrect: number;
    accuracy_percent: number | null;
  }>;
  trend: Array<{
    occurred_at: string;
    assessment_id: string;
    assessment_title: string;
    score_percent: number | null;
    max_score: number | null;
    points_earned: number | null;
    status: string;
  }>;
  total_trend_points: number;
  page: number;
  page_size: number;
}

export function ReportsPage() {
  const { isAuthenticated } = useAuth();
  const [analytics, setAnalytics] = useState<StudentAnalytics | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!isAuthenticated) {
      setLoading(false);
      return;
    }

    let mounted = true;

    const fetchAnalytics = async () => {
      try {
        setLoading(true);
        setError(null);
        const data = await api.getStudentAnalytics();
        if (mounted) {
          setAnalytics(data as StudentAnalytics);
          setLoading(false);
        }
      } catch (err) {
        if (mounted) {
          setError(err instanceof Error ? err.message : 'Failed to load analytics');
          setLoading(false);
        }
      }
    };

    fetchAnalytics();

    return () => { mounted = false; };
  }, [isAuthenticated]);

  if (!isAuthenticated) {
    return (
      <section className="reports-page">
        <div className="reports-empty">
          <p>Please sign in to view your performance reports.</p>
        </div>
      </section>
    );
  }

  if (loading) {
    return (
      <section className="reports-page">
        <div className="reports-loading" role="status" aria-live="polite">
          <div className="loading-spinner" aria-hidden="true" />
          <p>Loading your reports...</p>
        </div>
      </section>
    );
  }

  if (error) {
    return (
      <section className="reports-page">
        <div className="reports-error" role="alert">
          <p>Unable to load your reports. Please try again later.</p>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => window.location.reload()}
          >
            Retry
          </button>
        </div>
      </section>
    );
  }

  const totalAttempted = analytics?.summary.questions_attempted ?? 0;
  const totalCorrect = analytics?.summary.questions_correct ?? 0;
  const accuracy = analytics?.summary.accuracy;
  const completedAssessments = analytics?.summary.completed_assessments ?? 0;
  const avgAssessmentScore = analytics?.summary.avg_assessment_score;

  const strongTopics = (analytics?.category_strengths ?? [])
    .filter(t => t.questions_answered > 0 && (t.accuracy_percent ?? 0) >= 70)
    .slice()
    .sort((a, b) => (b.accuracy_percent ?? 0) - (a.accuracy_percent ?? 0));
  const weakTopics = (analytics?.category_strengths ?? [])
    .filter(t => t.questions_answered > 0 && (t.accuracy_percent ?? 0) < 50)
    .slice()
    .sort((a, b) => (a.accuracy_percent ?? 0) - (b.accuracy_percent ?? 0));

  const sortedTrend = [...(analytics?.trend ?? [])]
    .sort((a, b) => new Date(a.occurred_at).getTime() - new Date(b.occurred_at).getTime());

  let hasTrendImprovement = false;
  if (sortedTrend.length >= 2) {
    const first = sortedTrend[0];
    const last = sortedTrend[sortedTrend.length - 1];
    if (first != null && last != null) {
      if (first.score_percent != null && last.score_percent != null) {
        hasTrendImprovement = last.score_percent > first.score_percent;
      }
    }
  }


  return (
    <section className="reports-page">
      <header className="reports-header">
        <h1 className="reports-title">Performance Reports</h1>
        <p className="reports-subtitle">
          Your learning activity across assessments, practice, and coding.
        </p>
      </header>

      <div className="reports-overview">
        <article className="report-card report-card--metric">
          <span className="report-metric-value">{totalAttempted}</span>
          <span className="report-metric-label">Questions attempted</span>
          {totalAttempted > 0 && (
            <span className="report-metric-note">
              {totalCorrect} correct
            </span>
          )}
        </article>
        <article className="report-card report-card--metric">
          <span className="report-metric-value">
            {accuracy != null ? `${accuracy.toFixed(1)}%` : '—'}
          </span>
          <span className="report-metric-label">Accuracy</span>
          {accuracy != null && accuracy >= 70 && (
            <span className="report-metric-note report-metric-note--good">Strong</span>
          )}
          {accuracy != null && accuracy < 50 && (
            <span className="report-metric-note report-metric-note--weak">Needs focus</span>
          )}
        </article>
        <article className="report-card report-card--metric">
          <span className="report-metric-value">{completedAssessments}</span>
          <span className="report-metric-label">Completed assessments</span>
          {avgAssessmentScore != null && (
            <span className="report-metric-note">
              {avgAssessmentScore.toFixed(1)}% average
            </span>
          )}
        </article>
        <article className="report-card report-card--metric">
          <span className="report-metric-value">
            {(analytics?.trend?.length) ?? 0}
          </span>
          <span className="report-metric-label">Assessment attempts</span>
          {hasTrendImprovement && (
            <span className="report-metric-note report-metric-note--good">
              Improving
            </span>
          )}
        </article>
      </div>

      <section className="reports-section">
        <h2 className="reports-section-title">Topic-wise performance</h2>
        {analytics?.category_strengths && analytics.category_strengths.length > 0 ? (
          <ul className="topic-list">
            {analytics.category_strengths
              .filter(t => t.questions_attempted > 0)
              .sort((a, b) => (b.questions_attempted - a.questions_attempted))
              .map(topic => (
                <li key={topic.category_id ?? topic.category_name ?? 'unknown'} className="topic-card">
                  <span className="topic-name">
                    {topic.category_name ?? 'Topic'}
                    {topic.category_path && (
                      <span className="topic-path">{topic.category_path}</span>
                    )}
                  </span>
                  <div className="topic-bar">
                    <div
                      className={`topic-bar-fill ${topic.accuracy_percent != null && topic.accuracy_percent >= 70 ? 'topic-bar-fill--good' : topic.accuracy_percent != null && topic.accuracy_percent < 50 ? 'topic-bar-fill--weak' : ''}`}
                      style={{
                        width: topic.questions_attempted > 0
                          ? `${topic.accuracy_percent != null ? topic.accuracy_percent : 0}%`
                          : '0%',
                      }}
                    />
                  </div>
                  <span className="topic-stats">
                    {topic.questions_correct} / {topic.questions_attempted} correct
                    {topic.accuracy_percent != null && ` · ${topic.accuracy_percent.toFixed(0)}%`}
                  </span>
                </li>
              ))}
          </ul>
        ) : (
          <div className="reports-empty">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <path d="M12 20h9"/>
              <path d="M16.5 3.5a2.121 2.121 0 0 1 3 3L7 19l-4 1 1-4L16.5 3.5z"/>
            </svg>
            <h3>No topic activity yet</h3>
            <p>Complete questions in assessments or practice to see topic-wise performance.</p>
          </div>
        )}

        {strongTopics && strongTopics.length > 0 && (
          <div className="reports-callout reports-callout--good">
            <h3 className="reports-callout-title">Strong topics</h3>
            <ul className="topic-mini-list">
              {strongTopics.slice(0, 5).map(topic => (
                <li key={topic.category_id ?? topic.category_name ?? 'unknown'} className="topic-mini">
                  {topic.category_name ?? 'Topic'}
                  {topic.accuracy_percent != null && ` · ${topic.accuracy_percent.toFixed(0)}%`}
                </li>
              ))}
            </ul>
          </div>
        )}

        {weakTopics && weakTopics.length > 0 && (
          <div className="reports-callout reports-callout--weak">
            <h3 className="reports-callout-title">Topics to improve</h3>
            <ul className="topic-mini-list">
              {weakTopics.slice(0, 5).map(topic => (
                <li key={topic.category_id ?? topic.category_name ?? 'unknown'} className="topic-mini">
                  {topic.category_name ?? 'Topic'}
                  {topic.accuracy_percent != null && ` · ${topic.accuracy_percent.toFixed(0)}%`}
                </li>
              ))}
            </ul>
          </div>
        )}
      </section>

      <section className="reports-section">
        <h2 className="reports-section-title">Assessment history</h2>
        {analytics?.trend && analytics.trend.length > 0 ? (
          <ul className="trend-list">
            {sortedTrend.map(item => (
              <li key={item.assessment_id} className="trend-card">
                <span className="trend-title">{item.assessment_title}</span>
                <span className="trend-date">
                  {new Date(item.occurred_at).toLocaleDateString()}
                </span>
                <span className={`trend-score trend-score--${item.status === 'SUBMITTED' || item.status === 'COMPLETED' ? 'done' : 'inprogress'}`}>
                  {item.status === 'SUBMITTED' || item.status === 'COMPLETED'
                    ? (item.score_percent != null ? `${item.score_percent.toFixed(0)}%` : '—')
                    : 'In progress'}
                </span>
              </li>
            ))}
          </ul>
        ) : (
          <div className="reports-empty">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <path d="M9 11l3 3L22 4"/>
              <path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/>
            </svg>
            <h3>No assessment attempts yet</h3>
            <p>Take an assessment to start tracking your score trends.</p>
          </div>
        )}
      </section>

      <section className="reports-section">
        <h2 className="reports-section-title">Learning progress</h2>
        <div className="progress-summary">
          <article className="report-card report-card--progress">
            <span className="report-metric-value">{totalCorrect}</span>
            <span className="report-metric-label">Correct answers</span>
          </article>
          <article className="report-card report-card--progress">
            <span className="report-metric-value">{totalAttempted - totalCorrect}</span>
            <span className="report-metric-label">Incorrect / skipped</span>
          </article>
          <article className="report-card report-card--progress">
            <span className="report-metric-value">{completedAssessments}</span>
            <span className="report-metric-label">Completed assessments</span>
          </article>
          <article className="report-card report-card--progress">
            <span className="report-metric-value">
              {avgAssessmentScore != null ? `${avgAssessmentScore.toFixed(1)}%` : '—'}
            </span>
            <span className="report-metric-label">Average assessment score</span>
          </article>
        </div>
      </section>
    </section>
  );
}