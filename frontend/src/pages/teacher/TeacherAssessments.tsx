import { FormEvent, useCallback, useEffect, useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { api, AssessmentStatus, TeacherAssessment, TeacherAssessmentList, TeacherProfileData, TeacherQuestionListItem } from '../../services/api';
import './TeacherPages.css';

type AssessmentForm = {
  title: string;
  description: string;
  assessment_type: 'practice_test' | 'mock_test' | 'diagnostic' | 'topic_test';
  time_limit_minutes: string;
  shuffle_questions: boolean;
  shuffle_options: boolean;
  allow_negative_marking: boolean;
  negative_marking_value: string;
  visibility: 'platform' | 'institution' | 'teacher_private';
  passing_score: string;
  question_ids: string[];
};

const emptyForm = (): AssessmentForm => ({
  title: '', description: '', assessment_type: 'practice_test', time_limit_minutes: '',
  shuffle_questions: false, shuffle_options: false, allow_negative_marking: false,
  negative_marking_value: '0', visibility: 'teacher_private', passing_score: '', question_ids: [],
});
const assessmentTypes: AssessmentForm['assessment_type'][] = ['practice_test', 'mock_test', 'diagnostic', 'topic_test'];
const statuses: Array<AssessmentStatus | ''> = ['', 'draft', 'active', 'scheduled', 'closed', 'archived'];
const errorText = (error: unknown) => error instanceof Error ? error.message : 'Something went wrong. Please try again.';

export function TeacherAssessments() {
  const [searchParams, setSearchParams] = useSearchParams();
  const requestedAssessmentId = searchParams.get('assessment_id');
  const [profile, setProfile] = useState<TeacherProfileData | null>(null);
  const [data, setData] = useState<TeacherAssessmentList | null>(null);
  const [selected, setSelected] = useState<TeacherAssessment | null>(null);
  const [questions, setQuestions] = useState<TeacherQuestionListItem[]>([]);
  const [questionError, setQuestionError] = useState<string | null>(null);
  const [searchInput, setSearchInput] = useState('');
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState<AssessmentStatus | ''>('');
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);
  const [questionsLoading, setQuestionsLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const [editing, setEditing] = useState(false);
  const [form, setForm] = useState<AssessmentForm>(emptyForm);

  const load = useCallback(async () => {
    setLoading(true); setError(null);
    try {
      const [result, teacher] = await Promise.all([
        api.listTeacherAssessments({ page, pageSize: 20, search, status: status || undefined }),
        profile ? Promise.resolve(profile) : api.getTeacherProfile(),
      ]);
      setData(result); setProfile(teacher);
    } catch (err) { setError(errorText(err)); }
    finally { setLoading(false); }
  }, [page, profile, search, status]);

  useEffect(() => { void load(); }, [load]);
  useEffect(() => {
    if (!requestedAssessmentId) {
      setSelected(null);
      return;
    }
    let active = true;
    setSelected(null); setCreating(false); setEditing(false); setDetailLoading(true); setError(null); setNotice(null);
    api.getTeacherAssessment(requestedAssessmentId)
      .then(assessment => { if (active) setSelected(assessment); })
      .catch(err => { if (active) setError(errorText(err)); })
      .finally(() => { if (active) setDetailLoading(false); });
    return () => { active = false; };
  }, [requestedAssessmentId]);
  useEffect(() => {
    if (!creating) return;
    let live = true;
    setQuestionsLoading(true); setQuestionError(null);
    api.listTeacherQuestions({ page: 1, pageSize: 100, status: 'approved' })
      .then(items => { if (live) setQuestions(items.filter(q => q.status === 'approved')); })
      .catch(err => { if (live) setQuestionError(errorText(err)); })
      .finally(() => { if (live) setQuestionsLoading(false); });
    return () => { live = false; };
  }, [creating]);

  const canCreate = Boolean(profile?.user.role === 'teacher' && profile.teacher_profile?.approval_status === 'approved');
  const canModify = (assessment: TeacherAssessment) => {
    const teacher = profile?.teacher_profile;
    if (!teacher || profile?.user.role !== 'teacher') return false;
    return (assessment.owner_type === 'teacher' && assessment.owner_id === teacher.id)
      || (assessment.owner_type === 'institution' && !!teacher.institution_id && assessment.owner_id === teacher.institution_id);
  };
  const pageCount = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1;

  const openDetail = (id: string) => setSearchParams({ assessment_id: id });

  const startCreate = () => { setSelected(null); setEditing(false); setForm(emptyForm()); setCreating(true); setError(null); setNotice(null); };
  const startEdit = () => {
    if (!selected) return;
    setForm({ title: selected.title, description: selected.description || '', assessment_type: selected.assessment_type as AssessmentForm['assessment_type'],
      time_limit_minutes: selected.time_limit_seconds == null ? '' : String(selected.time_limit_seconds / 60),
      shuffle_questions: selected.shuffle_questions, shuffle_options: selected.shuffle_options,
      allow_negative_marking: selected.allow_negative_marking, negative_marking_value: String(selected.negative_marking_value),
      visibility: selected.visibility, passing_score: selected.passing_score == null ? '' : String(selected.passing_score), question_ids: [...(selected.questions || []).sort((a, b) => a.order_index - b.order_index).map(question => question.question_id)] });
    setEditing(true); setCreating(true);
  };

  const handleCreate = async (event: FormEvent) => {
    event.preventDefault(); setSaving(true); setError(null); setNotice(null);
    try {
      const created = await api.createTeacherAssessment({ title: form.title.trim(), description: form.description.trim() || null,
        assessment_type: form.assessment_type, time_limit_seconds: form.time_limit_minutes ? Math.min(7200, Math.round(Number(form.time_limit_minutes) * 60)) : null,
        shuffle_questions: form.shuffle_questions, shuffle_options: form.shuffle_options, allow_negative_marking: form.allow_negative_marking,
        negative_marking_value: Math.min(1, Math.max(0, Number(form.negative_marking_value) || 0)), visibility: form.visibility,
        passing_score: form.passing_score ? Math.min(100, Number(form.passing_score)) : null, question_ids: form.question_ids });
      setSelected(created); setCreating(false); setNotice('Assessment created as a draft.'); await load();
    } catch (err) { setError(errorText(err)); }
    finally { setSaving(false); }
  };

  const handleUpdate = async (event: FormEvent) => {
    event.preventDefault(); if (!selected) return;
    setSaving(true); setError(null); setNotice(null);
    try {
      const updated = await api.updateTeacherAssessment(selected.id, { title: form.title.trim(), description: form.description.trim() || null,
        time_limit_seconds: form.time_limit_minutes ? Math.min(7200, Math.round(Number(form.time_limit_minutes) * 60)) : null,
        shuffle_questions: form.shuffle_questions, shuffle_options: form.shuffle_options, allow_negative_marking: form.allow_negative_marking,
        negative_marking_value: Math.min(1, Math.max(0, Number(form.negative_marking_value) || 0)),
        passing_score: form.passing_score ? Math.min(100, Number(form.passing_score)) : null, question_ids: form.question_ids });
      setSelected(updated); setCreating(false); setEditing(false); setNotice('Assessment settings saved.'); await load();
    } catch (err) { setError(errorText(err)); }
    finally { setSaving(false); }
  };

  const runAction = async (action: 'publish' | 'close') => {
    if (!selected || !canModify(selected)) return;
    setSaving(true); setError(null); setNotice(null);
    try {
      const updated = action === 'publish' ? await api.publishTeacherAssessment(selected.id) : await api.closeTeacherAssessment(selected.id);
      setSelected(await api.getTeacherAssessment(updated.id)); setNotice(action === 'publish' ? 'Assessment published.' : 'Assessment closed.'); await load();
    } catch (err) { setError(errorText(err)); }
    finally { setSaving(false); }
  };

  const filteredQuestionCount = useMemo(() => questions.filter(q => q.status === 'approved').length, [questions]);
  const setField = <K extends keyof AssessmentForm>(key: K, value: AssessmentForm[K]) => setForm(current => ({ ...current, [key]: value }));
  const closeForm = () => { setCreating(false); setEditing(false); setError(null); };

  return <div className="teacher-page">
    <header className="teacher-page-header"><div><p className="teacher-eyebrow">Teacher workspace</p><h1>Assessments</h1><p className="teacher-muted">Browse assessments available to your account and manage the ones you own.</p></div>
      <div className="teacher-inline-actions"><button className="teacher-button teacher-button-secondary" onClick={() => void load()} disabled={loading}>{loading ? 'Refreshing…' : 'Refresh'}</button>
        {canCreate && <button className="teacher-button" onClick={startCreate}>Create assessment</button>}</div>
    </header>
    {error && <div className="teacher-alert" role="alert">{error}</div>}
    {notice && <div className="teacher-panel" role="status">{notice}</div>}
    {detailLoading && <div className="teacher-panel teacher-loading" role="status">Loading assessment details…</div>}

    {creating && <section className="teacher-panel"><div className="teacher-section-heading"><div><h2>{editing ? 'Edit assessment settings' : 'Create assessment'}</h2><p>{editing ? 'Only settings supported by the existing API are editable here.' : 'Choose approved questions to assign to this draft.'}</p></div><button className="teacher-button teacher-button-secondary" onClick={closeForm}>Cancel</button></div>
      <form onSubmit={editing ? handleUpdate : handleCreate}>
        <div className="teacher-form-grid">
          <label className="teacher-field"><span>Title</span><input required maxLength={300} value={form.title} onChange={e => setField('title', e.target.value)} /></label>
          <label className="teacher-field"><span>Assessment type</span><select disabled={editing} required value={form.assessment_type} onChange={e => setField('assessment_type', e.target.value as AssessmentForm['assessment_type'])}>{assessmentTypes.map(type => <option key={type} value={type}>{type.replace(/_/g, ' ')}</option>)}</select></label>
          <label className="teacher-field teacher-span-2"><span>Description</span><textarea value={form.description} onChange={e => setField('description', e.target.value)} /></label>
          <label className="teacher-field"><span>Time limit (minutes, optional)</span><input type="number" min="1" max="120" step="1" value={form.time_limit_minutes} onChange={e => setField('time_limit_minutes', e.target.value)} /></label>
          <label className="teacher-field"><span>Passing score (0–100, optional)</span><input type="number" min="0" max="100" step="any" value={form.passing_score} onChange={e => setField('passing_score', e.target.value)} /></label>
          <label className="teacher-field"><span>Visibility</span><select disabled={editing} value={form.visibility} onChange={e => setField('visibility', e.target.value as AssessmentForm['visibility'])}><option value="teacher_private">Teacher private</option><option value="institution">Institution</option><option value="platform">Platform</option></select></label>
          <label className="teacher-field"><span>Negative marking value (0–1)</span><input type="number" min="0" max="1" step="any" value={form.negative_marking_value} onChange={e => setField('negative_marking_value', e.target.value)} /></label>
          <label className="teacher-check"><input type="checkbox" checked={form.shuffle_questions} onChange={e => setField('shuffle_questions', e.target.checked)} /> Shuffle questions</label>
          <label className="teacher-check"><input type="checkbox" checked={form.shuffle_options} onChange={e => setField('shuffle_options', e.target.checked)} /> Shuffle options</label>
          <label className="teacher-check"><input type="checkbox" checked={form.allow_negative_marking} onChange={e => setField('allow_negative_marking', e.target.checked)} /> Allow negative marking</label>
          {editing && <div className="teacher-field teacher-span-2"><span>Approved questions</span>
            {questionsLoading ? <p className="teacher-muted" role="status">Loading approved questions…</p> : questionError ? <div className="teacher-alert" role="alert">Could not load approved questions: {questionError}</div> : filteredQuestionCount === 0 ? <p className="teacher-muted">No approved questions are currently available to assign.</p> : <div className="teacher-choice-list" aria-label="Approved questions">{questions.filter(q => q.status === 'approved').map(question => <label key={question.id}><input type="checkbox" checked={form.question_ids.includes(question.id)} onChange={e => setField('question_ids', e.target.checked ? [...form.question_ids, question.id] : form.question_ids.filter(id => id !== question.id))} /><span><strong>{question.title}</strong><br /><small className="teacher-muted">{question.question_type.replace(/_/g, ' ')} · {question.difficulty} · {question.visibility.replace(/_/g, ' ')}</small></span></label>)}</div>}
            <small className="teacher-muted">{form.question_ids.length} selected. The backend validates approval when saving.</small>
          </div>}
          {!editing && <div className="teacher-field teacher-span-2"><span>Approved questions</span>
            {questionsLoading ? <p className="teacher-muted" role="status">Loading approved questions…</p> : questionError ? <div className="teacher-alert" role="alert">Could not load approved questions: {questionError}</div> : filteredQuestionCount === 0 ? <p className="teacher-muted">No approved questions are currently available to assign.</p> : <div className="teacher-choice-list" aria-label="Approved questions">{questions.filter(q => q.status === 'approved').map(question => <label key={question.id}><input type="checkbox" checked={form.question_ids.includes(question.id)} onChange={e => setField('question_ids', e.target.checked ? [...form.question_ids, question.id] : form.question_ids.filter(id => id !== question.id))} /><span><strong>{question.title}</strong><br /><small className="teacher-muted">{question.question_type.replace(/_/g, ' ')} · {question.difficulty} · {question.visibility.replace(/_/g, ' ')}</small></span></label>)}</div>}
            <small className="teacher-muted">{form.question_ids.length} selected. The backend validates approval when saving.</small>
          </div>}
        </div>
        {editing && <p className="teacher-muted">Select approved questions in the order they should appear. Unchecking and rechecking a question moves it to the end.</p>}
        <div className="teacher-form-actions"><button className="teacher-button" type="submit" disabled={saving || questionsLoading || (editing && (Boolean(questionError) || filteredQuestionCount === 0)) || (!editing && (Boolean(questionError) || filteredQuestionCount === 0))}>{saving ? 'Saving…' : editing ? 'Save settings' : 'Create draft'}</button></div>
      </form>
    </section>}

    {selected && !creating && <section className="teacher-panel"><div className="teacher-section-heading"><div><p className="teacher-eyebrow">Assessment detail</p><h2>{selected.title}</h2><p className="teacher-muted">{selected.description || 'No description provided.'}</p></div><div className="teacher-inline-actions"><span className={`teacher-badge teacher-badge-${selected.status}`}>{selected.status}</span><button className="teacher-button teacher-button-secondary" onClick={() => setSearchParams({})}>Back to list</button></div></div>
      <dl className="teacher-detail-grid"><div><dt>Type</dt><dd>{selected.assessment_type.replace(/_/g, ' ')}</dd></div><div><dt>Owner</dt><dd>{selected.owner_type}{selected.owner_id ? ` · ${selected.owner_id}` : ''}</dd></div><div><dt>Visibility</dt><dd>{selected.visibility.replace(/_/g, ' ')}</dd></div><div><dt>Time limit</dt><dd>{selected.time_limit_seconds == null ? 'No limit' : `${Math.ceil(selected.time_limit_seconds / 60)} min`}</dd></div><div><dt>Passing score</dt><dd>{selected.passing_score ?? 'Not set'}</dd></div><div><dt>Maximum score</dt><dd>{selected.max_score ?? 'Not available'}</dd></div><div><dt>Attempts</dt><dd>{selected.attempt_count}</dd></div><div><dt>Average score</dt><dd>{Number.isFinite(selected.average_score) ? `${selected.average_score.toFixed(1)}%` : '—'}</dd></div></dl>
      {selected.questions?.length ? <div className="teacher-field teacher-span-2"><h3>Assigned questions</h3><ol className="teacher-choice-list">{[...selected.questions].sort((a, b) => a.order_index - b.order_index).map(question => <li key={question.id}><strong>{question.order_index + 1}. {question.question_title}</strong><br /><small className="teacher-muted">{question.question_type?.replace(/_/g, ' ') ?? 'Question'} · {question.difficulty ?? 'Difficulty unavailable'} · {question.points} point{question.points === 1 ? '' : 's'} · {question.is_skippable ? 'Skippable' : 'Required'}{question.estimated_time_seconds != null ? ` · ${question.estimated_time_seconds}s` : ''}</small></li>)}</ol></div> : <p className="teacher-muted">No questions are assigned to this assessment.</p>}
      {canModify(selected) ? <div className="teacher-form-actions">{selected.status === 'draft' && <><button className="teacher-button teacher-button-secondary" onClick={startEdit} disabled={saving}>Edit settings</button><button className="teacher-button" onClick={() => void runAction('publish')} disabled={saving}>{saving ? 'Working…' : 'Publish'}</button></>}{selected.status !== 'draft' && selected.status !== 'closed' && selected.status !== 'archived' && <button className="teacher-button teacher-button-danger" onClick={() => void runAction('close')} disabled={saving}>{saving ? 'Working…' : 'Close assessment'}</button>}</div> : <p className="teacher-muted">Read-only: only the owning teacher or a teacher whose profile matches the institution owner can change this assessment.</p>}
    </section>}

    {!selected && !creating && <section className="teacher-panel"><div className="teacher-toolbar"><label className="teacher-field teacher-search"><span className="teacher-muted">Search</span><input type="search" placeholder="Search title…" value={searchInput} onChange={e => setSearchInput(e.target.value)} onKeyDown={e => { if (e.key === 'Enter') { setPage(1); setSearch(searchInput.trim()); } }} /></label><label className="teacher-field"><span className="teacher-muted">Status</span><select value={status} onChange={e => { setPage(1); setStatus(e.target.value as AssessmentStatus | ''); }} aria-label="Filter by status">{statuses.map(value => <option key={value || 'all'} value={value}>{value ? value.replace(/_/g, ' ') : 'All statuses'}</option>)}</select></label><button className="teacher-button" onClick={() => { setPage(1); setSearch(searchInput.trim()); }}>Search</button><button className="teacher-button teacher-button-secondary" onClick={() => { setSearchInput(''); setSearch(''); setStatus(''); setPage(1); }}>Clear filters</button></div>
      {loading && !data ? <div className="teacher-loading" role="status">Loading assessments…</div> : data?.items.length ? <><div className="teacher-table-wrap"><table className="teacher-table"><thead><tr><th>Assessment</th><th>Type</th><th>Status</th><th>Time limit</th><th>Attempts</th><th>Average</th><th>Created</th><th>Action</th></tr></thead><tbody>{data.items.map(item => <tr key={item.id}><td><button className="teacher-text-link" onClick={() => void openDetail(item.id)}>{item.title}</button></td><td>{item.assessment_type.replace(/_/g, ' ')}</td><td><span className={`teacher-badge teacher-badge-${item.status}`}>{item.status}</span></td><td>{item.time_limit_seconds == null ? '—' : `${Math.ceil(item.time_limit_seconds / 60)} min`}</td><td>{item.attempt_count}</td><td>{Number.isFinite(item.average_score) ? `${item.average_score.toFixed(1)}%` : '—'}</td><td>{new Date(item.created_at).toLocaleDateString()}</td><td><button className="teacher-button teacher-button-secondary" onClick={() => void openDetail(item.id)}>View</button></td></tr>)}</tbody></table></div><div className="teacher-pagination"><span>{data.total} assessment{data.total === 1 ? '' : 's'} · Page {data.page} of {pageCount}</span><div><button className="teacher-button teacher-button-secondary" onClick={() => setPage(p => Math.max(1, p - 1))} disabled={page <= 1 || loading}>Previous</button><button className="teacher-button teacher-button-secondary" onClick={() => setPage(p => p + 1)} disabled={page >= pageCount || loading}>Next</button></div></div></> : loading ? <div className="teacher-loading" role="status">Refreshing assessments…</div> : <div className="teacher-empty"><h3>No assessments found</h3><p>{search || status ? 'Try clearing or changing your filters.' : 'Assessments visible to your account will appear here.'}</p>{canCreate && !search && !status && <button className="teacher-button" onClick={startCreate}>Create assessment</button>}</div>}
    </section>}
  </div>;
}

export default TeacherAssessments;
