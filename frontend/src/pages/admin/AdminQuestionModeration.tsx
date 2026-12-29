import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { api, AdminQuestion, QuestionStatus } from '../../services/api';
import '../teacher/TeacherPages.css';

const filters: Array<QuestionStatus | ''> = ['', 'pending_approval', 'approved', 'rejected', 'draft', 'archived'];
const errorText = (error: unknown) => error instanceof Error ? error.message : 'Unable to load question moderation data.';

export function AdminQuestionModeration() {
  const [questions, setQuestions] = useState<AdminQuestion[]>([]);
  const [filter, setFilter] = useState<QuestionStatus | ''>('pending_approval');
  const [searchInput, setSearchInput] = useState('');
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [actionId, setActionId] = useState<string | null>(null);
  const [rejecting, setRejecting] = useState<AdminQuestion | null>(null);
  const [reason, setReason] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true); setError(null);
    try {
      const result = await api.listAdminQuestions({ page, pageSize: 50, status: filter || undefined, search });
      setQuestions(result);
    } catch (err) { setError(errorText(err)); }
    finally { setLoading(false); }
  }, [filter, page, search]);

  useEffect(() => { void load(); }, [load]);

  const applySearch = (event: FormEvent) => { event.preventDefault(); setPage(1); setSearch(searchInput.trim()); };
  const approve = async (question: AdminQuestion) => {
    setActionId(question.id); setError(null); setNotice(null);
    try { await api.approveAdminQuestion(question.id); setNotice(`Approved “${question.title}”.`); await load(); }
    catch (err) { setError(errorText(err)); }
    finally { setActionId(null); }
  };
  const reject = async (event: FormEvent) => {
    event.preventDefault();
    if (!rejecting || reason.trim().length < 3) return;
    setActionId(rejecting.id); setError(null); setNotice(null);
    try { await api.rejectAdminQuestion(rejecting.id, reason.trim()); setNotice(`Rejected “${rejecting.title}”.`); setRejecting(null); setReason(''); await load(); }
    catch (err) { setError(errorText(err)); }
    finally { setActionId(null); }
  };

  return <div className="teacher-page">
    <header className="teacher-page-header"><div><p className="teacher-eyebrow">Administration</p><h1>Question moderation</h1><p className="teacher-muted">Review submitted questions and apply the existing approval workflow.</p></div><button className="teacher-button teacher-button-secondary" onClick={() => void load()} disabled={loading}>{loading ? 'Refreshing…' : 'Refresh'}</button></header>
    {error && <div className="teacher-alert" role="alert">{error}</div>}
    {notice && <div className="teacher-panel" role="status">{notice}</div>}
    <section className="teacher-panel"><form className="teacher-toolbar" onSubmit={applySearch}><label className="teacher-field teacher-search"><span>Search</span><input type="search" value={searchInput} onChange={event => setSearchInput(event.target.value)} placeholder="Question title or stem" /></label><label className="teacher-field"><span>Status</span><select value={filter} onChange={event => { setFilter(event.target.value as QuestionStatus | ''); setPage(1); }}>{filters.map(value => <option key={value || 'all'} value={value}>{value ? value.replace(/_/g, ' ') : 'All statuses'}</option>)}</select></label><button className="teacher-button" type="submit">Search</button><button className="teacher-button teacher-button-secondary" type="button" onClick={() => { setSearchInput(''); setSearch(''); setFilter(''); setPage(1); }}>Clear</button></form>
      {loading ? <div className="teacher-loading" role="status">Loading questions…</div> : questions.length ? <div className="teacher-table-wrap"><table className="teacher-table"><thead><tr><th>Question</th><th>Type</th><th>Difficulty</th><th>Category</th><th>Visibility</th><th>Status</th><th>Activity</th><th>Actions</th></tr></thead><tbody>{questions.map(question => <tr key={question.id}><td><strong>{question.title}</strong><br/><small className="teacher-muted">Owner: {question.owner_type}{question.owner_id ? ` · ${question.owner_id}` : ''}</small></td><td>{question.question_type.replace(/_/g, ' ')}</td><td>{question.difficulty}</td><td>{question.category_name || '—'}</td><td>{question.visibility.replace(/_/g, ' ')}</td><td><span className={`teacher-badge ${question.status === 'pending_approval' ? 'teacher-badge-warning' : `teacher-badge-${question.status}`}`}>{question.status.replace(/_/g, ' ')}</span></td><td>{question.attempt_count} attempts<br/><small className="teacher-muted">{question.correct_rate.toFixed(1)}% correct</small></td><td>{question.status === 'pending_approval' ? <div className="teacher-inline-actions"><button className="teacher-button" onClick={() => void approve(question)} disabled={actionId === question.id}>{actionId === question.id ? 'Working…' : 'Approve'}</button><button className="teacher-button teacher-button-danger" onClick={() => { setRejecting(question); setReason(''); }} disabled={actionId === question.id}>Reject</button></div> : <span className="teacher-muted">No review action</span>}</td></tr>)}</tbody></table></div> : <div className="teacher-empty"><h2>{filter === 'pending_approval' ? 'No questions awaiting review' : 'No questions found'}</h2><p>{search ? 'Try a different search or status filter.' : 'Questions matching this status will appear here.'}</p></div>}
      <div className="teacher-pagination"><span>Page {page} · showing up to 50 results</span><div><button className="teacher-button teacher-button-secondary" onClick={() => setPage(current => Math.max(1, current - 1))} disabled={page <= 1 || loading}>Previous</button><button className="teacher-button teacher-button-secondary" onClick={() => setPage(current => current + 1)} disabled={loading || questions.length < 50}>Next</button></div></div>
    </section>
    {rejecting && <div role="presentation" onMouseDown={event => { if (event.target === event.currentTarget && actionId !== rejecting.id) setRejecting(null); }} style={{ position: 'fixed', inset: 0, zIndex: 1000, display: 'grid', placeItems: 'center', padding: '1rem', background: 'rgba(0,0,0,.45)' }}><form className="teacher-panel" role="dialog" aria-modal="true" aria-labelledby="reject-question-title" onSubmit={reject} style={{ width: 'min(100%, 34rem)', boxSizing: 'border-box' }}><h2 id="reject-question-title">Reject question</h2><p className="teacher-muted">Provide a reason for “{rejecting.title}”.</p><label className="teacher-field"><span>Reason (required)</span><textarea required minLength={3} maxLength={500} value={reason} onChange={event => setReason(event.target.value)} autoFocus /></label><div className="teacher-form-actions"><button className="teacher-button teacher-button-danger" type="submit" disabled={actionId === rejecting.id || reason.trim().length < 3}>{actionId === rejecting.id ? 'Rejecting…' : 'Confirm rejection'}</button><button className="teacher-button teacher-button-secondary" type="button" onClick={() => setRejecting(null)} disabled={actionId === rejecting.id}>Cancel</button></div></form></div>}
  </div>;
}

export default AdminQuestionModeration;
