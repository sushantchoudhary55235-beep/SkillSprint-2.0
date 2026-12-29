import { useCallback, useEffect, useState } from 'react';
import {
  api,
  CompetitionCompleteResult,
  CompetitionDetailData,
  CompetitionSummaryData,
  LeaderboardData,
  RankingHistoryData,
} from '../../services/api';
import './CompetitionPage.css';

type GamificationData = {
  xp: { total_xp: number; level: number; xp_to_next_level: number; level_up_threshold: number };
  streak: { current_streak: number; longest_streak: number; last_active_date: string | null };
  achievements: Array<{ id: string; unlocked_at: string; achievement: { title: string; description: string | null; badge?: { icon: string | null } | null } | null }>;
  rewards: Array<{ id: string; reward_type: string; title: string; description: string | null; amount: number | null; created_at: string }>;
};

type Period = 'all' | 'weekly' | 'monthly';

const PERIOD_LABELS: Record<Period, string> = {
  all: 'All time',
  weekly: 'This week',
  monthly: 'This month',
};

const KIND_LABELS: Record<string, string> = {
  daily_challenge: 'Daily challenge',
  weekly_mission: 'Weekly mission',
  weekly_competition: 'Weekly competition',
  monthly_competition: 'Monthly championship',
  tournament: 'Tournament',
};

export function CompetitionPage() {
  const [scope, setScope] = useState<'global' | 'institution'>('global');
  const [period, setPeriod] = useState<Period>('all');
  const [leaderboard, setLeaderboard] = useState<LeaderboardData | null>(null);
  const [data, setData] = useState<GamificationData | null>(null);
  const [competitions, setCompetitions] = useState<CompetitionSummaryData[]>([]);
  const [history, setHistory] = useState<RankingHistoryData[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [playDetail, setPlayDetail] = useState<CompetitionDetailData | null>(null);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [answerFeedback, setAnswerFeedback] = useState<{ isCorrect: boolean; points: number } | null>(null);
  const [playResult, setPlayResult] = useState<CompetitionCompleteResult | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    api.getLeaderboard(scope, 1, 20, period)
      .then((rankings) => { if (active) setLeaderboard(rankings); })
      .catch((err: unknown) => {
        if (active) setError(err instanceof Error ? err.message : 'Unable to load leaderboard.');
      })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [scope, period]);

  const loadSideData = useCallback(async () => {
    try {
      const [xp, streak, achievements, rewards, comps, hist] = await Promise.all([
        api.request<GamificationData['xp']>('/gamification/xp', { method: 'GET' }),
        api.request<GamificationData['streak']>('/gamification/streak', { method: 'GET' }),
        api.request<GamificationData['achievements']>('/gamification/achievements/earned', { method: 'GET' }),
        api.request<{ items: GamificationData['rewards'] }>('/gamification/rewards/history?page=1&page_size=5', { method: 'GET' }),
        api.getCompetitions(),
        api.getCompetitionHistory(),
      ]);
      setData({ xp, streak, achievements, rewards: rewards.items });
      setCompetitions(comps.items);
      setHistory(hist.ranking_history);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Unable to load missions and competitions.');
    }
  }, []);

  useEffect(() => {
    loadSideData();
  }, [loadSideData]);

  const openCompetition = async (competition: CompetitionSummaryData) => {
    setBusy(true);
    setError(null);
    setNotice(null);
    setPlayResult(null);
    setAnswerFeedback(null);
    setSelectedIds([]);
    try {
      if (!competition.joined) {
        await api.joinCompetition(competition.id);
      }
      const detail = await api.getCompetition(competition.id);
      setPlayDetail(detail);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to open this competition.');
    } finally {
      setBusy(false);
    }
  };

  const currentQuestion = playDetail ? playDetail.questions.find((q) => !q.answered) ?? null : null;

  const toggleOption = (optionId: string, multi: boolean) => {
    setSelectedIds((prev) => {
      if (multi) return prev.includes(optionId) ? prev.filter((id) => id !== optionId) : [...prev, optionId];
      return [optionId];
    });
  };

  const submitCompetitionAnswer = async () => {
    if (!playDetail || !currentQuestion || selectedIds.length === 0) return;
    setBusy(true);
    setError(null);
    try {
      const result = await api.submitCompetitionAnswer(playDetail.id, currentQuestion.id, selectedIds);
      setAnswerFeedback({ isCorrect: result.is_correct, points: result.points_earned });
      setPlayDetail((prev) => {
        if (!prev) return prev;
        return {
          ...prev,
          score: result.score,
          correct_count: result.correct_count,
          answered_count: result.answered_count,
          questions: prev.questions.map((q) => q.id === currentQuestion.id
            ? { ...q, answered: true, is_correct: result.is_correct, selected_option_ids: selectedIds }
            : q),
        };
      });
      setSelectedIds([]);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to submit answer.');
    } finally {
      setBusy(false);
    }
  };

  const finishCompetition = async () => {
    if (!playDetail) return;
    setBusy(true);
    setError(null);
    try {
      const result = await api.completeCompetition(playDetail.id);
      setPlayResult(result);
      setPlayDetail((prev) => prev ? { ...prev, joined: true, participant_status: 'completed', rank: result.rank, score: result.score } : prev);
      await loadSideData();
      const rankings = await api.getLeaderboard(scope, 1, 20, period);
      setLeaderboard(rankings);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to complete competition.');
    } finally {
      setBusy(false);
    }
  };

  const missions = competitions.filter((c) => c.kind === 'daily_challenge' || c.kind === 'weekly_mission');
  const events = competitions.filter((c) => c.kind !== 'daily_challenge' && c.kind !== 'weekly_mission');

  return (
    <main className="competition-page">
      <header className="competition-hero">
        <div>
          <p className="competition-eyebrow">LEARN · EARN · CLIMB</p>
          <h1>Competitive gamification</h1>
          <p>Build a steady practice habit, earn XP, and see how you rank among fellow learners.</p>
        </div>
        <div className="competition-level" aria-label={`Level ${data?.xp.level ?? 1}`}>
          <span>LEVEL</span><strong>{data?.xp.level ?? '—'}</strong>
        </div>
      </header>

      {loading && <p className="competition-message" role="status">Loading your standings…</p>}
      {error && <p className="competition-message competition-error" role="alert">{error}</p>}
      {notice && <p className="competition-message" role="status">{notice}</p>}

      {data && (
        <section className="competition-stats" aria-label="Your gamification stats">
          <article><span className="competition-stat-icon">✦</span><div><strong>{data.xp.total_xp.toLocaleString()}</strong><span>Total XP</span></div></article>
          <article><span className="competition-stat-icon">🔥</span><div><strong>{data.streak.current_streak}</strong><span>Day streak · best {data.streak.longest_streak}</span></div></article>
          <article><span className="competition-stat-icon">🏅</span><div><strong>{data.achievements.length}</strong><span>Achievements unlocked</span></div></article>
          <article><span className="competition-stat-icon">#</span><div><strong>{leaderboard?.current_student_rank ? `#${leaderboard.current_student_rank}` : '—'}</strong><span>Your {scope} rank</span></div></article>
        </section>
      )}

      {playDetail && (
        <section className="competition-panel competition-play" aria-label="Competition play area">
          <div className="competition-section-heading">
            <div>
              <p className="competition-eyebrow">{KIND_LABELS[playDetail.kind] || playDetail.kind}</p>
              <h2>{playDetail.title}</h2>
              <p className="competition-muted">
                Score {playDetail.score ?? 0} · {playDetail.answered_count}/{playDetail.question_count} answered
                {playDetail.rank ? ` · Rank #${playDetail.rank}` : ''}
              </p>
            </div>
            <button type="button" className="competition-close-btn" onClick={() => { setPlayDetail(null); setPlayResult(null); setAnswerFeedback(null); }}>
              Close
            </button>
          </div>

          {playResult && (
            <div className="competition-result" role="status">
              <h3>Finished at rank #{playResult.rank}</h3>
              <p>Score {playResult.score} · {playResult.correct_count} correct · +{playResult.xp_awarded} XP{playResult.bonus_xp > 0 ? ` (includes ${playResult.bonus_xp} bonus XP)` : ''}</p>
              {playResult.newly_unlocked_achievements.length > 0 && (
                <p>Achievements unlocked: {playResult.newly_unlocked_achievements.join(', ')}</p>
              )}
            </div>
          )}

          {!playResult && currentQuestion && (
            <div className="competition-question">
              <h3>{currentQuestion.title}</h3>
              <p>{currentQuestion.stem}</p>
              <div className="competition-options">
                {currentQuestion.options.map((option) => {
                  const checked = selectedIds.includes(option.id);
                  return (
                    <button
                      key={option.id}
                      type="button"
                      className={`competition-option ${checked ? 'selected' : ''}`}
                      aria-pressed={checked}
                      disabled={busy}
                      onClick={() => toggleOption(option.id, currentQuestion.question_type === 'mcq_multi')}
                    >
                      {option.text}
                    </button>
                  );
                })}
              </div>
              {answerFeedback && (
                <p className={`competition-feedback ${answerFeedback.isCorrect ? 'ok' : 'bad'}`} role="status">
                  {answerFeedback.isCorrect ? `Correct! +${answerFeedback.points} points` : 'Not correct.'}
                </p>
              )}
              <div className="competition-play-actions">
                <button type="button" className="competition-primary-btn" disabled={busy || selectedIds.length === 0} onClick={submitCompetitionAnswer}>
                  {busy ? 'Checking…' : 'Submit answer'}
                </button>
              </div>
            </div>
          )}

          {!playResult && !currentQuestion && playDetail.questions.length > 0 && (
            <div className="competition-play-actions">
              <button type="button" className="competition-primary-btn" disabled={busy} onClick={finishCompetition}>
                {busy ? 'Saving…' : 'Complete and see rank'}
              </button>
            </div>
          )}

          {!playResult && playDetail.questions.length === 0 && (
            <p className="competition-empty">No questions are available for this competition yet.</p>
          )}
        </section>
      )}

      {!playDetail && (missions.length > 0 || events.length > 0) && (
        <div className="competition-event-grid">
          <section className="competition-panel">
            <div className="competition-section-heading">
              <div><p className="competition-eyebrow">EVERY DAY & EVERY WEEK</p><h2>Challenges & missions</h2></div>
            </div>
            {missions.length === 0 ? <p className="competition-empty">No active daily challenge or weekly mission yet.</p> : (
              <ul className="competition-event-list">
                {missions.map((item) => (
                  <li key={item.id}>
                    <div>
                      <span className="competition-event-kind">{KIND_LABELS[item.kind] || item.kind}</span>
                      <strong>{item.title}</strong>
                      <span className="competition-muted">{item.question_count} questions · +{item.xp_reward} XP{item.bonus_xp > 0 ? ` · +${item.bonus_xp} bonus` : ''}{item.joined ? ` · score ${item.score ?? 0}` : ''}</span>
                    </div>
                    <button type="button" className="competition-primary-btn" disabled={busy || item.status !== 'active'} onClick={() => openCompetition(item)}>
                      {item.joined ? (item.participant_status === 'completed' ? 'View' : 'Continue') : 'Join'}
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section className="competition-panel">
            <div className="competition-section-heading">
              <div><p className="competition-eyebrow">RANKED EVENTS</p><h2>Competitions & tournaments</h2></div>
            </div>
            {events.length === 0 ? <p className="competition-empty">No competitions are available right now.</p> : (
              <ul className="competition-event-list">
                {events.map((item) => (
                  <li key={item.id}>
                    <div>
                      <span className="competition-event-kind">{KIND_LABELS[item.kind] || item.kind}</span>
                      <strong>{item.title}</strong>
                      <span className="competition-muted">{item.question_count} questions · +{item.xp_reward} XP{item.bonus_xp > 0 ? ` · +${item.bonus_xp} top bonus` : ''}{item.rank ? ` · rank #${item.rank}` : ''}</span>
                    </div>
                    <button type="button" className="competition-primary-btn" disabled={busy || item.status !== 'active'} onClick={() => openCompetition(item)}>
                      {item.joined ? (item.participant_status === 'completed' ? 'View' : 'Continue') : 'Join'}
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>
      )}

      <section className="leaderboard-panel">
        <div className="competition-section-heading">
          <div><p className="competition-eyebrow">XP RANKINGS</p><h2>Leaderboard</h2></div>
          <div className="competition-filter-row">
            <div className="leaderboard-tabs" role="group" aria-label="Leaderboard period">
              {(Object.keys(PERIOD_LABELS) as Period[]).map((key) => (
                <button key={key} type="button" aria-pressed={period === key} className={period === key ? 'selected' : ''} onClick={() => setPeriod(key)}>
                  {PERIOD_LABELS[key]}
                </button>
              ))}
            </div>
            <div className="leaderboard-tabs" role="group" aria-label="Leaderboard scope">
              <button type="button" aria-pressed={scope === 'global'} className={scope === 'global' ? 'selected' : ''} onClick={() => setScope('global')}>Global</button>
              <button type="button" aria-pressed={scope === 'institution'} className={scope === 'institution' ? 'selected' : ''} onClick={() => setScope('institution')}>My institution</button>
            </div>
          </div>
        </div>
        {!leaderboard ? <p className="competition-empty">Loading rankings…</p> : leaderboard.total_students === 0 ? <p className="competition-empty">No student rankings are available for this scope yet.</p> : (
          <>
            <div className="leaderboard-table-wrap"><table className="leaderboard-table">
              <thead><tr><th scope="col">Rank</th><th scope="col">Learner</th><th scope="col">Level</th><th scope="col">XP</th></tr></thead>
              <tbody>{leaderboard.items.map((entry) => (
                <tr key={entry.student_id} className={entry.is_current_student ? 'leaderboard-current' : ''}>
                  <td><span className={`leaderboard-rank ${entry.rank <= 3 ? 'top-rank' : ''}`}>{entry.rank <= 3 ? ['🥇', '🥈', '🥉'][entry.rank - 1] : `#${entry.rank}`}</span></td>
                  <td><strong>{entry.display_name}</strong>{entry.is_current_student && <span className="you-tag">You</span>}</td>
                  <td>Level {entry.level}</td><td><strong>{entry.total_xp.toLocaleString()} XP</strong></td>
                </tr>
              ))}</tbody>
            </table></div>
            {leaderboard.current_student_rank && !leaderboard.items.some((entry) => entry.is_current_student) && (
              <p className="your-rank-note">Your current position: <strong>#{leaderboard.current_student_rank}</strong> of {leaderboard.total_students}</p>
            )}
          </>
        )}
      </section>

      {data && (
        <div className="competition-lower-grid">
          <section className="competition-panel"><div className="competition-section-heading"><div><p className="competition-eyebrow">MILESTONES</p><h2>Achievements</h2></div></div>
            {data.achievements.length ? <ul className="achievement-list">{data.achievements.slice(0, 5).map((earned) => <li key={earned.id}><span className="achievement-icon">{earned.achievement?.badge?.icon || '🏅'}</span><div><strong>{earned.achievement?.title || 'Achievement unlocked'}</strong><p>{earned.achievement?.description || 'A new milestone in your learning journey.'}</p></div></li>)}</ul> : <p className="competition-empty">Complete practice and assessments to unlock your first achievement.</p>}
          </section>
          <section className="competition-panel"><div className="competition-section-heading"><div><p className="competition-eyebrow">YOUR ACTIVITY</p><h2>Recent rewards</h2></div></div>
            {data.rewards.length ? <ul className="reward-list">{data.rewards.map((reward) => <li key={reward.id}><div><strong>{reward.title}</strong><span>{reward.description || reward.reward_type}</span></div><b>{reward.amount ? `+${reward.amount} XP` : 'Unlocked'}</b></li>)}</ul> : <p className="competition-empty">Your XP and achievement rewards will appear here.</p>}
          </section>
        </div>
      )}

      {history.length > 0 && (
        <section className="competition-panel competition-history">
          <div className="competition-section-heading"><div><p className="competition-eyebrow">RANKING HISTORY</p><h2>Your past results</h2></div></div>
          <ul className="competition-event-list">
            {history.map((item) => (
              <li key={item.id}>
                <div>
                  <strong>{item.competition_title || item.period_key}</strong>
                  <span className="competition-muted">
                    Rank #{item.rank} · score {item.score} · {new Date(item.recorded_at).toLocaleDateString()}
                  </span>
                </div>
                <span className="competition-history-xp">+{item.xp_awarded} XP</span>
              </li>
            ))}
          </ul>
        </section>
      )}
    </main>
  );
}
