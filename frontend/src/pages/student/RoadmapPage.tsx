import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api, LearningRoadmapData } from '../../services/api';
import './RoadmapPage.css';

export function RoadmapPage() {
  const [roadmap, setRoadmap] = useState<LearningRoadmapData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    api.getLearningRoadmap()
      .then((data) => { if (active) setRoadmap(data); })
      .catch((err: unknown) => { if (active) setError(err instanceof Error ? err.message : 'Unable to load roadmap.'); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

  return (
    <main className="roadmap-page">
      <header className="roadmap-hero">
        <div className="roadmap-hero-icon" aria-hidden="true">✦</div>
        <div>
          <p className="roadmap-eyebrow">YOUR NEXT BEST STEPS</p>
          <h1>Personalized learning roadmap</h1>
          <p>Topics are prioritized from your assessment answers, so you can focus where practice will help most.</p>
        </div>
      </header>
      {loading && <p className="roadmap-message" role="status">Building your roadmap…</p>}
      {error && <p className="roadmap-message roadmap-error" role="alert">{error}</p>}
      {!loading && !error && roadmap && (
        <>
          <div className="roadmap-summary">
            <strong>{roadmap.total}</strong><span>active topics</span>
            <span className="roadmap-summary-divider" />
            <strong>{roadmap.based_on_attempts}</strong><span>assessment attempts considered</span>
          </div>
          {roadmap.items.length === 0 ? (
            <section className="roadmap-empty">
              <h2>Your roadmap is ready to grow</h2>
              <p>Once topics are available and you complete an assessment, we’ll prioritize what to learn next.</p>
              <Link className="roadmap-primary-link" to="/dashboard/testing">Take an assessment</Link>
            </section>
          ) : (
            <section className="roadmap-list" aria-label="Recommended learning topics">
              {roadmap.items.map((item, index) => (
                <article className="roadmap-card" key={item.category_id}>
                  <div className="roadmap-card-rank">{String(index + 1).padStart(2, '0')}</div>
                  <div className="roadmap-card-main">
                    <div className="roadmap-card-heading">
                      <div><p className="roadmap-path">{item.category_path}</p><h2>{item.category_name}</h2></div>
                      <span className={`roadmap-priority priority-${item.priority}`}>{item.priority === 'maintain' ? 'Keep sharp' : `${item.priority} priority`}</span>
                    </div>
                    <p className="roadmap-recommendation">{item.recommendation}</p>
                    <div className="roadmap-progress-meta">
                      <span>{item.questions_answered} answered</span>
                      <span>{item.accuracy === null ? 'Baseline not set' : `${Math.round(item.accuracy)}% accuracy`}</span>
                      <span>{item.suggested_questions} questions · ~{item.estimated_minutes} min</span>
                    </div>
                    <div className="roadmap-progress-track" aria-label={item.accuracy === null ? 'No accuracy data yet' : `${Math.round(item.accuracy)} percent accuracy`}>
                      <div style={{ width: `${Math.max(0, Math.min(item.accuracy ?? 0, 100))}%` }} />
                    </div>
                  </div>
                  <Link className="roadmap-practice-link" to="/dashboard/ai-quiz">Practice <span aria-hidden="true">→</span></Link>
                </article>
              ))}
            </section>
          )}
        </>
      )}
    </main>
  );
}
