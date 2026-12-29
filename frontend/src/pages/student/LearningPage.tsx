import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  api,
  LearningCompleteResult,
  LearningSessionData,
  LearningStatusData,
} from '../../services/api';
import './LearningPage.css';

type Mode = 'daily' | 'practice' | 'challenge' | 'revision';

interface DiagnosticItem {
  id: string;
  title: string;
  assessment_type: string;
  status: string;
}

interface GamificationSnapshot {
  xp: { total_xp: number; level: number };
  streak: { current_streak: number; longest_streak: number };
}

const MODE_LABELS: Record<Mode, string> = {
  daily: 'Daily plan',
  practice: 'Practice',
  challenge: 'Timed challenge',
  revision: 'Revision',
};

export function LearningPage() {
  const [status, setStatus] = useState<LearningStatusData | null>(null);
  const [stats, setStats] = useState<GamificationSnapshot | null>(null);
  const [history, setHistory] = useState<LearningSessionData[]>([]);
  const [diagnostics, setDiagnostics] = useState<DiagnosticItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [session, setSession] = useState<LearningSessionData | null>(null);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [feedback, setFeedback] = useState<{ isCorrect: boolean; points: number } | null>(null);
  const [result, setResult] = useState<LearningCompleteResult | null>(null);

  const loadStatus = useCallback(async () => {
    try {
      const next = await api.getLearningStatus();
      setStatus(next);
      if (next.status === 'pending_diagnostic') {
        const response = await api.request<{ items: DiagnosticItem[] }>('/assessments?assessment_type=diagnostic', { method: 'GET' });
        setDiagnostics(response.items.filter((item) => item.status === 'active'));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load your learning profile.');
    }
  }, []);

  const loadStats = useCallback(async () => {
    try {
      const [xp, streak, hist] = await Promise.all([
        api.request<{ total_xp: number; level: number }>('/gamification/xp', { method: 'GET' }),
        api.request<{ current_streak: number; longest_streak: number }>('/gamification/streak', { method: 'GET' }),
        api.getLearningHistory(10),
      ]);
      setStats({ xp, streak });
      setHistory(hist.items);
    } catch {
      // Non-blocking: progress panels stay empty when unavailable.
    }
  }, []);

  useEffect(() => {
    let active = true;
    (async () => {
      await loadStatus();
      await loadStats();
      if (active) setLoading(false);
    })();
    return () => { active = false; };
  }, [loadStatus, loadStats]);

  const runAction = async (action: () => Promise<void>, successMessage?: string) => {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await action();
      if (successMessage) setNotice(successMessage);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Something went wrong.');
    } finally {
      setBusy(false);
    }
  };

  const handleActivate = () => runAction(async () => {
    const next = await api.activateLearning();
    setStatus(next);
    if (next.status === 'pending_diagnostic') {
      const response = await api.request<{ items: DiagnosticItem[] }>('/assessments?assessment_type=diagnostic', { method: 'GET' });
      setDiagnostics(response.items.filter((item) => item.status === 'active'));
    }
  }, 'Personalized learning is on. Take your diagnostic to build your plan.');

  const handleCompleteDiagnostic = () => runAction(async () => {
    const next = await api.completeDiagnostic();
    setStatus(next);
    await loadStats();
  }, 'Your skill profile is ready.');

  const handlePauseToggle = () => runAction(async () => {
    const next = status?.status === 'paused' ? await api.resumeLearning() : await api.pauseLearning();
    setStatus(next);
  });

  const openSession = useCallback(async (mode: Mode) => {
    setBusy(true);
    setError(null);
    setResult(null);
    setFeedback(null);
    setSelectedIds([]);
    try {
      const next = mode === 'daily'
        ? await api.getTodayLearningSession('daily')
        : await api.createLearningSession(mode);
      setSession(next);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to start this session.');
    } finally {
      setBusy(false);
    }
  }, []);

  const currentQuestion = session ? session.questions.find((q) => !q.answered) ?? session.questions[session.questions.length - 1] : null;
  const isCurrentAnswered = Boolean(currentQuestion?.answered);
  const allAnswered = Boolean(session && session.questions.every((q) => q.answered));

  const toggleOption = (optionId: string, multi: boolean) => {
    if (isCurrentAnswered) return;
    setSelectedIds((prev) => {
      if (multi) {
        return prev.includes(optionId) ? prev.filter((id) => id !== optionId) : [...prev, optionId];
      }
      return [optionId];
    });
  };

  const submitAnswer = async () => {
    if (!session || !currentQuestion || selectedIds.length === 0) return;
    setBusy(true);
    setError(null);
    try {
      const answer = await api.submitLearningAnswer(session.id, currentQuestion.id, selectedIds);
      setSession((prev) => {
        if (!prev) return prev;
        return {
          ...prev,
          answered_questions: answer.answered_questions,
          correct_count: prev.correct_count + (answer.is_correct ? 1 : 0),
          questions: prev.questions.map((q) => q.id === currentQuestion.id
            ? { ...q, answered: true, is_correct: answer.is_correct, selected_option_ids: selectedIds }
            : q),
        };
      });
      setFeedback({ isCorrect: answer.is_correct, points: answer.score });
      setSelectedIds([]);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to submit answer.');
    } finally {
      setBusy(false);
    }
  };

  const finishSession = async () => {
    if (!session) return;
    setBusy(true);
    setError(null);
    try {
      const completed = await api.completeLearningSession(session.id);
      setResult(completed);
      setSession((prev) => prev ? { ...prev, completed: true, xp_awarded: completed.xp_awarded } : prev);
      await loadStatus();
      await loadStats();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to complete session.');
    } finally {
      setBusy(false);
    }
  };

  if (loading) {
    return <div className="learning-page"><p role="status">Loading personalized learning…</p></div>;
  }

  // ---------- Initialization screen ----------
  if (!status || !status.activated) {
    return (
      <div className="learning-page">
        <header className="learning-hero">
          <p className="learning-eyebrow">PERSONALIZED LEARNING</p>
          <h1>Turn your diagnostic into a daily plan</h1>
          <p>Opt in to get a plan built from your own diagnostic results. It is always your choice: you can pause or resume at any time.</p>
        </header>
        <section className="learning-card learning-init">
          <h2>What you get</h2>
          <ul className="learning-list">
            <li>One daily session built from your weakest topics.</li>
            <li>Practice, timed challenges and revision of wrong answers.</li>
            <li>XP, streaks and achievements for real completed work.</li>
          </ul>
          {error && <p className="learning-error" role="alert">{error}</p>}
          <button type="button" className="learning-btn learning-btn-primary" disabled={busy} onClick={handleActivate}>
            {busy ? 'Enabling…' : 'Enable personalized learning'}
          </button>
        </section>
      </div>
    );
  }

  const statusHeading = status.status === 'paused'
    ? 'Personalized learning is paused'
    : status.status === 'pending_diagnostic'
      ? 'Take your diagnostic assessment'
      : 'Your personalized learning plan';

  return (
    <div className="learning-page">
      <header className="learning-hero">
        <div>
          <p className="learning-eyebrow">PERSONALIZED LEARNING</p>
          <h1>{statusHeading}</h1>
          <p>Difficulty is set to <strong>{status.current_difficulty}</strong> and adapts from your real results.</p>
        </div>
        {status.status !== 'pending_diagnostic' && (
          <button type="button" className="learning-btn learning-btn-ghost" disabled={busy} onClick={handlePauseToggle}>
            {status.status === 'paused' ? 'Resume learning' : 'Pause learning'}
          </button>
        )}
      </header>

      {error && <p className="learning-error" role="alert">{error}</p>}
      {notice && <p className="learning-notice" role="status">{notice}</p>}

      {stats && (
        <section className="learning-stats" aria-label="Your progress">
          <article><strong>{stats.xp.total_xp}</strong><span>Total XP</span></article>
          <article><strong>{stats.xp.level}</strong><span>Level</span></article>
          <article><strong>{stats.streak.current_streak}</strong><span>Day streak</span></article>
          <article><strong>{status.current_difficulty}</strong><span>Difficulty</span></article>
        </section>
      )}

      {status.status === 'pending_diagnostic' && (
        <section className="learning-card">
          <h2>Step 1: Diagnostic assessment</h2>
          <p>Your first diagnostic result builds your skill profile. Personalization starts after it is submitted.</p>
          {diagnostics.length > 0 ? (
            <ul className="learning-list">
              {diagnostics.map((item) => (
                <li key={item.id}>
                  <strong>{item.title}</strong>
                  <Link to="/dashboard/testing" className="learning-link">Open in assessments</Link>
                </li>
              ))}
            </ul>
          ) : (
            <p>No diagnostic assessment is active right now. Ask your teacher or admin, or check back later.</p>
          )}
          <div className="learning-actions">
            <Link to="/dashboard/testing" className="learning-btn learning-btn-secondary">Go to assessments</Link>
            <button type="button" className="learning-btn learning-btn-primary" disabled={busy} onClick={handleCompleteDiagnostic}>
              Build my plan from my diagnostic
            </button>
          </div>
        </section>
      )}

      {status.status === 'paused' && (
        <section className="learning-card">
          <h2>Learning is paused</h2>
          <p>Your progress is saved. Resume to continue your daily plan and practice.</p>
          <button type="button" className="learning-btn learning-btn-primary" disabled={busy} onClick={handlePauseToggle}>
            Resume learning
          </button>
        </section>
      )}

      {status.status === 'active' && (
        <>
          <section className="learning-card learning-profile">
            <div>
              <h2>Your skill profile</h2>
              {status.skill_profile.overall_accuracy !== undefined && status.skill_profile.overall_accuracy !== null && (
                <p>Diagnostic accuracy: <strong>{Math.round(status.skill_profile.overall_accuracy)}%</strong></p>
              )}
            </div>
            <div className="learning-topics">
              <div>
                <h3>Focus topics</h3>
                {(status.skill_profile.weak_topics || []).length ? (
                  <ul className="learning-topic-list">
                    {(status.skill_profile.weak_topics || []).map((topic) => (
                      <li key={topic.category_id} className="weak">
                        {topic.category_name} · {topic.accuracy === null ? '—' : `${Math.round(topic.accuracy)}%`}
                      </li>
                    ))}
                  </ul>
                ) : <p className="learning-muted">No weak topics recorded yet.</p>}
              </div>
              <div>
                <h3>Strong topics</h3>
                {(status.skill_profile.strong_topics || []).length ? (
                  <ul className="learning-topic-list">
                    {(status.skill_profile.strong_topics || []).map((topic) => (
                      <li key={topic.category_id} className="strong">
                        {topic.category_name} · {topic.accuracy === null ? '—' : `${Math.round(topic.accuracy)}%`}
                      </li>
                    ))}
                  </ul>
                ) : <p className="learning-muted">Keep practicing to set your strengths.</p>}
              </div>
            </div>
          </section>

          <section className="learning-card">
            <h2>Choose your activity</h2>
            <div className="learning-modes">
              {(Object.keys(MODE_LABELS) as Mode[]).map((mode) => (
                <button
                  key={mode}
                  type="button"
                  className="learning-mode-card"
                  disabled={busy}
                  onClick={() => openSession(mode)}
                >
                  <strong>{MODE_LABELS[mode]}</strong>
                  <span>
                    {mode === 'daily' && `${status.daily_goal_questions} questions from your focus topic`}
                    {mode === 'practice' && '5 questions at your current difficulty'}
                    {mode === 'challenge' && '10 questions, 15 minute limit'}
                    {mode === 'revision' && 'Retry questions you got wrong before'}
                  </span>
                </button>
              ))}
            </div>
          </section>
        </>
      )}

      {session && (
        <section className="learning-card learning-session">
          <header className="learning-session-head">
            <div>
              <p className="learning-eyebrow">{session.mode.toUpperCase()}</p>
              <h2>{session.topic_name}</h2>
              <p className="learning-muted">
                Difficulty {session.difficulty} · {session.answered_questions}/{session.questions.length} answered
                {session.time_limit_seconds ? ` · ${Math.round(session.time_limit_seconds / 60)} min limit` : ''}
              </p>
            </div>
            <button type="button" className="learning-btn learning-btn-ghost" onClick={() => { setSession(null); setResult(null); setFeedback(null); }}>
              Close
            </button>
          </header>

          {result && (
            <div className="learning-result" role="status">
              <h3>Session complete</h3>
              <p>Score <strong>{Math.round(result.score)}%</strong> ({result.correct_count}/{result.total_questions}) · +{result.xp_awarded} XP</p>
              {result.difficulty_updated && <p>Difficulty is now <strong>{result.difficulty_updated}</strong>.</p>}
              {result.newly_unlocked_achievements.length > 0 && (
                <p>Achievements unlocked: {result.newly_unlocked_achievements.join(', ')}</p>
              )}
            </div>
          )}

          {!result && currentQuestion && (
            <div className="learning-question">
              <p className="learning-question-meta">
                {currentQuestion.category_name || session.topic_name} · {currentQuestion.difficulty} · {currentQuestion.points} pts
              </p>
              <h3>{currentQuestion.title}</h3>
              <p className="learning-stem">{currentQuestion.stem}</p>
              <div className="learning-options" role="group" aria-label="Answer options">
                {currentQuestion.options.map((option) => {
                  const checked = isCurrentAnswered
                    ? currentQuestion.selected_option_ids.includes(option.id)
                    : selectedIds.includes(option.id);
                  const isMulti = currentQuestion.question_type === 'mcq_multi';
                  return (
                    <button
                      key={option.id}
                      type="button"
                      className={`learning-option ${checked ? 'selected' : ''} ${isCurrentAnswered && checked ? (currentQuestion.is_correct ? 'correct' : 'wrong') : ''}`}
                      onClick={() => toggleOption(option.id, isMulti)}
                      disabled={isCurrentAnswered}
                      aria-pressed={checked}
                    >
                      {option.text}
                    </button>
                  );
                })}
              </div>
              {currentQuestion.question_type === 'mcq_multi' && !isCurrentAnswered && (
                <p className="learning-muted">Select all correct options.</p>
              )}
              {feedback && (
                <p className={`learning-feedback ${feedback.isCorrect ? 'ok' : 'bad'}`} role="status">
                  {feedback.isCorrect ? 'Correct!' : 'Not correct. This question will appear in revision.'}
                </p>
              )}
              {isCurrentAnswered && currentQuestion.is_correct !== null && !feedback && (
                <p className={`learning-feedback ${currentQuestion.is_correct ? 'ok' : 'bad'}`}>
                  {currentQuestion.is_correct ? 'Correct!' : 'Not correct.'}
                </p>
              )}
              <div className="learning-actions">
                {!isCurrentAnswered ? (
                  <button type="button" className="learning-btn learning-btn-primary" disabled={busy || selectedIds.length === 0} onClick={submitAnswer}>
                    {busy ? 'Checking…' : 'Submit answer'}
                  </button>
                ) : allAnswered ? (
                  <button type="button" className="learning-btn learning-btn-primary" disabled={busy} onClick={finishSession}>
                    {busy ? 'Saving…' : 'Finish session'}
                  </button>
                ) : (
                  <p className="learning-muted">Answer the next open question to continue.</p>
                )}
              </div>
            </div>
          )}

          {!result && !currentQuestion && (
            <button type="button" className="learning-btn learning-btn-primary" disabled={busy} onClick={finishSession}>
              Finish session
            </button>
          )}
        </section>
      )}

      {history.length > 0 && (
        <section className="learning-card">
          <h2>Recent sessions</h2>
          <ul className="learning-history">
            {history.map((item) => (
              <li key={item.id}>
                <span className="learning-history-mode">{item.mode}</span>
                <span>{item.topic_name}</span>
                <span>{item.completed ? `${item.correct_count}/${item.total_questions} correct` : 'In progress'}</span>
                <span>{item.xp_awarded > 0 ? `+${item.xp_awarded} XP` : '—'}</span>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
