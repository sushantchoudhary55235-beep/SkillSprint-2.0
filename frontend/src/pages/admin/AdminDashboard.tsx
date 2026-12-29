import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { AdminInstitutionAnalytics, AdminPlatformOverview, AdminQuestion, TeacherAssessmentList, api } from '../../services/api';
import '../teacher/TeacherPages.css';

const errorMessage = (error: unknown) => error instanceof Error ? error.message : 'Unable to load admin data.';

export function AdminDashboard() {
  const [overview, setOverview] = useState<AdminPlatformOverview | null>(null);
  const [institutions, setInstitutions] = useState<AdminInstitutionAnalytics | null>(null);
  const [assessments, setAssessments] = useState<TeacherAssessmentList | null>(null);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [savingId, setSavingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [creatingAssessment, setCreatingAssessment] = useState(false);
  const [approvedQuestions, setApprovedQuestions] = useState<AdminQuestion[]>([]);
  const [questionsLoading, setQuestionsLoading] = useState(false);
  const [assessmentTitle, setAssessmentTitle] = useState('');
  const [assessmentType, setAssessmentType] = useState('practice_test');
  const [questionIds, setQuestionIds] = useState<string[]>([]);

  const load = useCallback(async () => {
    setLoading(true); setError(null);
    try {
      const [summary, institutionStats, assessmentList] = await Promise.all([
        api.getAdminOverview(), api.getAdminInstitutionAnalytics(page, 10), api.listTeacherAssessments({ page: 1, pageSize: 8 }),
      ]);
      setOverview(summary); setInstitutions(institutionStats); setAssessments(assessmentList);
    } catch (err) { setError(errorMessage(err)); }
    finally { setLoading(false); }
  }, [page]);

  useEffect(() => { void load(); }, [load]);

  const updateAssessment = async (id: string, action: 'publish' | 'close') => {
    setSavingId(id); setNotice(null); setError(null);
    try {
      if (action === 'publish') await api.publishTeacherAssessment(id);
      else await api.closeTeacherAssessment(id);
      setNotice(action === 'publish' ? 'Platform assessment published.' : 'Assessment closed.');
      await load();
    } catch (err) { setError(errorMessage(err)); }
    finally { setSavingId(null); }
  };

  const startAssessment = async () => {
    setCreatingAssessment(true); setQuestionsLoading(true); setError(null); setQuestionIds([]); setAssessmentTitle('');
    try { setApprovedQuestions(await api.listAdminQuestions({ page: 1, pageSize: 100, status: 'approved' })); }
    catch (err) { setError(errorMessage(err)); }
    finally { setQuestionsLoading(false); }
  };

  const createPlatformAssessment = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!assessmentTitle.trim() || questionIds.length === 0) return;
    setSavingId('new'); setError(null); setNotice(null);
    try {
      await api.createTeacherAssessment({ title: assessmentTitle.trim(), assessment_type: assessmentType,
        time_limit_seconds: null, shuffle_questions: true, shuffle_options: false,
        allow_negative_marking: false, negative_marking_value: 0, visibility: 'platform',
        passing_score: null, question_ids: questionIds });
      setCreatingAssessment(false); setNotice('Platform assessment created as a draft.'); await load();
    } catch (err) { setError(errorMessage(err)); }
    finally { setSavingId(null); }
  };

  const s = overview?.summary;
  const cards = s ? [
    ['Users', s.total_users, `${s.active_users} active · ${s.new_users_last_30_days} new in 30 days`],
    ['Students', s.total_students, `${s.active_students} active · ${s.active_students_last_30_days} recently active`],
    ['Teachers', s.total_teachers, `${s.pending_teacher_approvals} pending approval`],
    ['Institutions', s.total_institutions, `${s.active_institutions} active`],
    ['Questions', s.total_questions, 'Across the platform'],
    ['Assessments', s.total_assessments, `${s.active_assessments} active`],
    ['Attempts', s.total_attempts, `${s.submitted_attempts} submitted`],
    ['Average score', s.average_score_percent == null ? '—' : `${s.average_score_percent.toFixed(1)}%`, 'Submitted attempts'],
  ] : [];

  return <div className="teacher-page">
    <header className="teacher-page-header"><div><p className="teacher-eyebrow">Platform administration</p><h1>Admin dashboard</h1><p className="teacher-muted">Current platform statistics and management shortcuts.</p></div><button className="teacher-button teacher-button-secondary" onClick={() => void load()} disabled={loading}>{loading ? 'Refreshing…' : 'Refresh data'}</button></header>
    {error && <div className="teacher-alert" role="alert">{error}</div>}
    {notice && <div className="teacher-panel" role="status">{notice}</div>}
    {loading && !overview ? <div className="teacher-panel teacher-loading" role="status">Loading platform overview…</div> : s && <section className="teacher-stat-grid" aria-label="Platform statistics">{cards.map(([label, value, note]) => <article className="teacher-stat-card" key={String(label)}><span>{label}</span><strong>{typeof value === 'number' ? value.toLocaleString() : value}</strong><small>{note}</small></article>)}</section>}

    <section className="teacher-panel"><div className="teacher-section-heading"><div><h2>Admin tools</h2><p>Manage platform accounts, institutions and question moderation.</p></div></div><div className="teacher-inline-actions"><Link className="teacher-button" to="/admin/users">Manage users</Link><Link className="teacher-button teacher-button-secondary" to="/admin/institutions">Manage institutions</Link><Link className="teacher-button teacher-button-secondary" to="/admin/questions">Review questions{s?.total_questions != null ? ` · ${s.total_questions.toLocaleString()}` : ''}</Link></div></section>

    <section className="teacher-panel"><div className="teacher-section-heading"><div><h2>Institution activity</h2><p>Stored student, teacher, assessment and attempt statistics.</p></div><Link className="teacher-text-link" to="/admin/institutions">Institution management</Link></div>
      {loading && !institutions ? <div className="teacher-loading" role="status">Loading institution statistics…</div> : institutions?.items.length ? <><div className="teacher-table-wrap"><table className="teacher-table"><thead><tr><th>Institution</th><th>Status</th><th>Students</th><th>Teachers</th><th>Assessments</th><th>Submitted attempts</th><th>Average</th></tr></thead><tbody>{institutions.items.map(item => <tr key={item.institution_id}><td><strong>{item.name}</strong><br/><small className="teacher-muted">{item.code}</small></td><td><span className={`teacher-badge ${item.is_active ? 'teacher-badge-active' : 'teacher-badge-archived'}`}>{item.is_active ? 'Active' : 'Inactive'}</span></td><td>{item.total_students}<br/><small className="teacher-muted">{item.active_students_last_30_days} active recently</small></td><td>{item.total_teachers}</td><td>{item.total_assessments}</td><td>{item.submitted_attempts} / {item.total_attempts}</td><td>{item.average_score_percent == null ? '—' : `${item.average_score_percent.toFixed(1)}%`}</td></tr>)}</tbody></table></div><div className="teacher-pagination"><span>{institutions.total} institutions · Page {institutions.page}</span><div><button className="teacher-button teacher-button-secondary" onClick={() => setPage(p => Math.max(1, p - 1))} disabled={page <= 1 || loading}>Previous</button><button className="teacher-button teacher-button-secondary" onClick={() => setPage(p => p + 1)} disabled={page * institutions.page_size >= institutions.total || loading}>Next</button></div></div></> : !loading && <div className="teacher-empty"><h3>No institution data</h3><p>Institution statistics will appear here when records are available.</p></div>}
    </section>

    <section className="teacher-panel"><div className="teacher-section-heading"><div><h2>Platform assessments</h2><p>Manage existing assessments available to your admin scope.</p></div><button className="teacher-button" onClick={() => void startAssessment()} disabled={creatingAssessment}>Create platform assessment</button></div>
      {creatingAssessment && <form className="teacher-panel" onSubmit={createPlatformAssessment}><div className="teacher-form-grid"><label className="teacher-field"><span>Title</span><input required maxLength={300} value={assessmentTitle} onChange={event => setAssessmentTitle(event.target.value)} /></label><label className="teacher-field"><span>Type</span><select value={assessmentType} onChange={event => setAssessmentType(event.target.value)}><option value="practice_test">Practice test</option><option value="mock_test">Mock test</option><option value="diagnostic">Diagnostic</option><option value="topic_test">Topic test</option></select></label><div className="teacher-field teacher-span-2"><span>Approved questions to assign</span>{questionsLoading ? <p className="teacher-muted" role="status">Loading approved questions…</p> : approvedQuestions.length ? <div className="teacher-choice-list">{approvedQuestions.map(question => <label key={question.id}><input type="checkbox" checked={questionIds.includes(question.id)} onChange={event => setQuestionIds(current => event.target.checked ? [...current, question.id] : current.filter(id => id !== question.id))} /><span><strong>{question.title}</strong><br/><small className="teacher-muted">{question.question_type.replace(/_/g, ' ')} · {question.difficulty}</small></span></label>)}</div> : <p className="teacher-muted">No approved questions are available to assign.</p>}</div></div><p className="teacher-muted">New platform assessments are created as drafts. Select at least one approved question before saving.</p><div className="teacher-form-actions"><button className="teacher-button" type="submit" disabled={savingId === 'new' || questionsLoading || questionIds.length === 0}>{savingId === 'new' ? 'Creating…' : 'Create draft'}</button><button className="teacher-button teacher-button-secondary" type="button" onClick={() => setCreatingAssessment(false)} disabled={savingId === 'new'}>Cancel</button></div></form>}
      {loading && !assessments ? <div className="teacher-loading" role="status">Loading assessments…</div> : assessments?.items.length ? <div className="teacher-table-wrap"><table className="teacher-table"><thead><tr><th>Assessment</th><th>Type</th><th>Status</th><th>Attempts</th><th>Average</th><th>Actions</th></tr></thead><tbody>{assessments.items.map(item => <tr key={item.id}><td>{item.title}</td><td>{item.assessment_type.replace(/_/g, ' ')}</td><td><span className={`teacher-badge teacher-badge-${item.status}`}>{item.status}</span></td><td>{item.attempt_count}</td><td>{item.average_score.toFixed(1)}%</td><td><div className="teacher-inline-actions">{item.status === 'draft' && <button className="teacher-button" onClick={() => void updateAssessment(item.id, 'publish')} disabled={savingId === item.id}>{savingId === item.id ? 'Saving…' : 'Publish'}</button>}{item.status !== 'closed' && item.status !== 'archived' && item.status !== 'draft' && <button className="teacher-button teacher-button-danger" onClick={() => void updateAssessment(item.id, 'close')} disabled={savingId === item.id}>{savingId === item.id ? 'Saving…' : 'Close'}</button>}</div></td></tr>)}</tbody></table></div> : !loading && <div className="teacher-empty"><h3>No assessments found</h3><p>There are no assessments in the admin scope.</p></div>}
    </section>
  </div>;
}

export default AdminDashboard;
