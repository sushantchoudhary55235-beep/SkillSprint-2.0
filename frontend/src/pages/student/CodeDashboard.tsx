import { useEffect, useState } from 'react';
import { useAuth } from '../../context/AuthContext';
import { fetchCodingQuestions, CodingProblemSummary } from '../../services/api';
import './CodeDashboard.css';

const DIFFICULTIES = ['easy', 'medium', 'hard'] as const;
const TOPICS = [
  { value: 'all', label: 'All Topics' },
  { value: 'coding-arrays', label: 'Arrays & Strings' },
  { value: 'coding-trees', label: 'Trees & Graphs' },
  { value: 'coding-dp', label: 'Dynamic Programming' },
] as const;

// Map topic slug to category name pattern for backend filtering
const TOPIC_TO_CATEGORY_NAME: Record<string, string> = {
  'coding-arrays': 'Arrays & Strings',
  'coding-trees': 'Trees & Graphs',
  'coding-dp': 'Dynamic Programming',
};

export function CodeDashboard() {
  const { isAuthenticated } = useAuth();
  const [problems, setProblems] = useState<CodingProblemSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [difficultyFilter, setDifficultyFilter] = useState<string>('all');
  const [topicFilter, setTopicFilter] = useState<string>('all');

  useEffect(() => {
    if (!isAuthenticated) return;
    const controller = new AbortController();

    const load = async () => {
      try {
        setLoading(true);
        setError(null);
        const data = await fetchCodingQuestions({
          difficulty: difficultyFilter === 'all' ? null : difficultyFilter,
          topic: topicFilter === 'all' ? null : TOPIC_TO_CATEGORY_NAME[topicFilter] || null,
        }, controller.signal);
        setProblems(data);
      } catch (err) {
        if (!controller.signal.aborted) {
          setError(err instanceof Error ? err.message : 'Failed to load coding problems');
          setProblems([]);
        }
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    };

    load();
    return () => controller.abort();
  }, [isAuthenticated, difficultyFilter, topicFilter]);

  // Client-side filter as fallback (backend does difficulty filter, topic via category_name)
  const filteredProblems = problems.filter(p => {
    if (difficultyFilter !== 'all' && p.difficulty?.toLowerCase() !== difficultyFilter.toLowerCase()) {
      return false;
    }
    return true;
  });

  return (
    <div className="coding-dashboard">
      <header className="dashboard-header">
        <div className="header-content">
          <h1 className="page-title">Coding Practice</h1>
          <p className="header-description">
            Solve coding challenges, practice algorithms, and improve your programming skills.
          </p>
        </div>
        <div className="header-stats">
          <span className="stat-badge">
            {problems.length} problem{problems.length !== 1 ? 's' : ''}
          </span>
        </div>
      </header>

      <div className="filter-bar">
        <div className="filter-group">
          <label htmlFor="difficulty-filter" className="filter-label">
            Difficulty
          </label>
          <select
            id="difficulty-filter"
            className="filter-select"
            value={difficultyFilter}
            onChange={e => setDifficultyFilter(e.target.value)}
            aria-label="Filter by difficulty"
          >
            <option value="all">All Difficulties</option>
            {DIFFICULTIES.map(d => (
              <option key={d} value={d}>
                {d.charAt(0).toUpperCase() + d.slice(1)}
              </option>
            ))}
          </select>
        </div>
        <div className="filter-group">
          <label htmlFor="topic-filter" className="filter-label">
            Topic
          </label>
          <select
            id="topic-filter"
            className="filter-select"
            value={topicFilter}
            onChange={e => setTopicFilter(e.target.value)}
            aria-label="Filter by topic"
          >
            {TOPICS.map(t => (
              <option key={t.value} value={t.value}>
                {t.label}
              </option>
            ))}
          </select>
        </div>
      </div>

      {loading ? (
        <div className="loading-state" role="status" aria-live="polite">
          <div className="loading-spinner" aria-hidden="true"></div>
          <p>Loading coding problems...</p>
        </div>
      ) : error ? (
        <div className="error-state">
          <p>{error}</p>
          <button className="btn btn-secondary" onClick={() => window.location.reload()}>
            Retry
          </button>
        </div>
      ) : filteredProblems.length === 0 ? (
        <div className="empty-state">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
            <polyline points="14 2 14 8 20 8" />
          </svg>
          <h3>No coding problems found</h3>
          <p>Try adjusting your filters. Coding problems will appear here once available.</p>
        </div>
      ) : (
        <div className="problems-grid">
          {filteredProblems.map((problem) => (
            <article
              key={problem.id}
              className="problem-card"
            >
              <div className="problem-meta">
                {problem.difficulty && (
                  <span className={`difficulty-badge difficulty-${problem.difficulty.toLowerCase()}`}>
                    {problem.difficulty}
                  </span>
                )}
                {problem.category_name && (
                  <span className="topic-badge">{problem.category_name}</span>
                )}
                {problem.languages && problem.languages.length > 0 && (
                  <span className="languages-badge">
                    {problem.languages.length} lang{problem.languages.length !== 1 ? 's' : ''}
                  </span>
                )}
              </div>
              <h3 className="problem-title">{problem.title}</h3>
              {problem.category_name && (
                <p className="problem-topic">{problem.category_name}</p>
              )}
              <p className="problem-description">
                {problem.estimated_time_seconds != null
                  ? `~${Math.ceil(problem.estimated_time_seconds / 60)} min`
                  : 'Variable time'}
                {' · '}
                {problem.points != null ? `${problem.points} pts` : 'Score varies'}
              </p>
              <div className="problem-footer">
                {problem.completed_count != null && problem.completed_count > 0 ? (
                  <span className="solved-badge">
                    {problem.completed_count} solved
                  </span>
                ) : null}
                <a
                  href={`/coding/${problem.id}`}
                  className="btn btn-primary btn-sm"
                >
                  View Problem
                </a>
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
