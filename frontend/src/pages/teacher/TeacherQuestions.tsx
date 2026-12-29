import { useCallback, useEffect, useMemo, useState, type FormEvent } from 'react';
import {
  api,
  type CodingTestCaseData,
  type QuestionCategoryData,
  type QuestionOptionData,
  type QuestionStatus,
  type QuestionType,
  type QuestionVisibility,
  type TeacherQuestionDetail,
  type TeacherQuestionListItem,
  type TeacherQuestionWrite,
} from '../../services/api';
import './TeacherPages.css';

type FormState = {
  title: string;
  stem: string;
  explanation: string;
  question_type: QuestionType;
  difficulty: 'easy' | 'medium' | 'hard';
  category_id: string;
  estimated_time_seconds: number;
  points: number;
  is_important: boolean;
  visibility: QuestionVisibility;
  options: QuestionOptionData[];
  test_cases: CodingTestCaseData[];
  original_option_ids: string[];
  original_test_case_ids: string[];
};

const PAGE_SIZE = 20;
const emptyForm = (): FormState => ({
  title: '', stem: '', explanation: '', question_type: 'mcq_single', difficulty: 'medium',
  category_id: '', estimated_time_seconds: 300, points: 1, is_important: false,
  visibility: 'teacher_private',
  options: [0, 1, 2, 3].map((sort_order) => ({ text: '', is_correct: sort_order === 0, sort_order })),
  test_cases: [],
  original_option_ids: [],
  original_test_case_ids: [],
});

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : 'Something went wrong. Please try again.';
}

export function TeacherQuestions() {
  const [questions, setQuestions] = useState<TeacherQuestionListItem[]>([]);
  const [categories, setCategories] = useState<QuestionCategoryData[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [searchInput, setSearchInput] = useState('');
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState<QuestionStatus | ''>('');
  const [type, setType] = useState<QuestionType | ''>('');
  const [difficulty, setDifficulty] = useState('');
  const [page, setPage] = useState(1);
  const [form, setForm] = useState<FormState | null>(null);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [actionId, setActionId] = useState<string | null>(null);
  const [notice, setNotice] = useState('');

  const load = useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    setError('');
    try {
      const [items, categoryItems] = await Promise.all([
        api.listTeacherQuestions({ page, pageSize: PAGE_SIZE, search, status: status || undefined, questionType: type || undefined, difficulty: difficulty || undefined }, signal),
        api.listQuestionCategories(),
      ]);
      if (!signal?.aborted) {
        setQuestions(items);
        setCategories(categoryItems);
      }
    } catch (err) {
      if (!signal?.aborted) setError(errorMessage(err));
    } finally {
      if (!signal?.aborted) setLoading(false);
    }
  }, [page, search, status, type, difficulty]);

  useEffect(() => {
    const controller = new AbortController();
    void load(controller.signal);
    return () => controller.abort();
  }, [load]);

  const categoryOptions = useMemo(() => categories.filter((category) => category.is_active), [categories]);
  const updateForm = <K extends keyof FormState>(key: K, value: FormState[K]) => {
    setForm((current) => current ? { ...current, [key]: value } : current);
  };

  const startCreate = () => {
    setEditingId(null);
    setForm(emptyForm());
    setNotice('');
  };

  const startEdit = async (id: string) => {
    setError('');
    setNotice('');
    try {
      const detail: TeacherQuestionDetail = await api.getTeacherQuestion(id);
      setEditingId(id);
      setForm({
        title: detail.title, stem: detail.stem, explanation: detail.explanation ?? '',
        question_type: detail.question_type, difficulty: detail.difficulty as FormState['difficulty'],
        category_id: detail.category_id ?? '', estimated_time_seconds: detail.estimated_time_seconds,
        points: detail.points, is_important: detail.is_important, visibility: detail.visibility,
        options: detail.options.map((option) => ({ ...option })),
        test_cases: detail.test_cases,
        original_option_ids: detail.options.flatMap((option) => option.id ? [option.id] : []),
        original_test_case_ids: detail.test_cases.flatMap((testCase) => testCase.id ? [testCase.id] : []),
      });
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  const closeForm = () => { setForm(null); setEditingId(null); };

  const saveQuestion = async (event: FormEvent) => {
    event.preventDefault();
    if (!form) return;
    setSaving(true);
    setError('');
    setNotice('');
    try {
      const data: TeacherQuestionWrite = {
        title: form.title.trim(), stem: form.stem.trim(), explanation: form.explanation.trim() || null,
        question_type: form.question_type, difficulty: form.difficulty,
        category_id: form.category_id || null, estimated_time_seconds: Number(form.estimated_time_seconds),
        points: Number(form.points), is_important: form.is_important, visibility: form.visibility,
        ...(form.question_type.startsWith('mcq') ? { options: form.options.filter((option) => option.text.trim()).map((option, index) => ({ ...option, text: option.text.trim(), sort_order: index })) } : {}),
        ...(form.question_type === 'coding' ? { test_cases: form.test_cases.map(({ id: _id, question_id: _questionId, ...testCase }, index) => ({ ...testCase, sort_order: index })) } : {}),
      };
      if (editingId) {
        const { original_option_ids, original_test_case_ids } = form;
        const core: Partial<TeacherQuestionWrite> = {
          title: data.title, stem: data.stem, explanation: data.explanation,
          difficulty: data.difficulty, category_id: data.category_id,
          estimated_time_seconds: data.estimated_time_seconds, points: data.points,
          is_important: data.is_important, visibility: data.visibility,
        };
        await api.updateTeacherQuestion(editingId, core);
        const formOptions = form.question_type.startsWith('mcq') ? form.options.filter((option) => option.text.trim()) : [];
        const formTestCases = form.question_type === 'coding' ? form.test_cases : [];
        await Promise.all([
          ...formOptions.filter((option) => option.id).map((option, index) => api.updateQuestionOption(option.id!, { text: option.text.trim(), is_correct: option.is_correct, sort_order: index })),
          ...formOptions.filter((option) => !option.id).map((option) => api.addQuestionOption(editingId, { text: option.text.trim(), is_correct: option.is_correct, sort_order: formOptions.indexOf(option) })),
          ...original_option_ids.filter((id) => !formOptions.some((option) => option.id === id)).map((id) => api.deleteQuestionOption(id)),
          ...formTestCases.filter((testCase) => testCase.id).map((testCase) => api.updateQuestionTestCase(testCase.id!, { input_data: testCase.input_data, expected_output: testCase.expected_output, test_case_type: testCase.test_case_type, sort_order: formTestCases.indexOf(testCase), weight: testCase.weight, time_limit_ms: testCase.time_limit_ms, memory_limit_mb: testCase.memory_limit_mb, description: testCase.description })),
          ...formTestCases.filter((testCase) => !testCase.id).map((testCase) => api.addQuestionTestCase(editingId, { input_data: testCase.input_data, expected_output: testCase.expected_output, test_case_type: testCase.test_case_type, sort_order: formTestCases.indexOf(testCase), weight: testCase.weight, time_limit_ms: testCase.time_limit_ms, memory_limit_mb: testCase.memory_limit_mb, description: testCase.description })),
          ...original_test_case_ids.filter((id) => !formTestCases.some((testCase) => testCase.id === id)).map((id) => api.deleteQuestionTestCase(id)),
        ]);
      } else await api.createTeacherQuestion(data);
      closeForm();
      setNotice(editingId ? 'Question updated.' : 'Question created as a draft.');
      await load();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const deleteQuestion = async (question: TeacherQuestionListItem) => {
    if (!window.confirm(`Delete “${question.title}”? This cannot be undone.`)) return;
    setActionId(question.id);
    setError('');
    setNotice('');
    try {
      await api.deleteTeacherQuestion(question.id);
      setNotice('Question deleted.');
      await load();
    } catch (err) { setError(errorMessage(err)); }
    finally { setActionId(null); }
  };

  const submitQuestion = async (question: TeacherQuestionListItem) => {
    setActionId(question.id);
    setError('');
    setNotice('');
    try {
      await api.submitTeacherQuestion(question.id);
      setNotice('Question submitted for review.');
      await load();
    } catch (err) { setError(errorMessage(err)); }
    finally { setActionId(null); }
  };

  const applySearch = (event: FormEvent) => {
    event.preventDefault();
    setPage(1);
    setSearch(searchInput);
  };

  const setOption = (index: number, patch: Partial<QuestionOptionData>) => {
    if (!form) return;
    updateForm('options', form.options.map((option, i) => ({ ...option, ...(i === index ? patch : {}), ...(patch.is_correct && form.question_type === 'mcq_single' && i !== index ? { is_correct: false } : {}) })));
  };

  const updateTestCase = (index: number, patch: Partial<CodingTestCaseData>) => {
    if (!form) return;
    updateForm('test_cases', form.test_cases.map((testCase, i) => i === index ? { ...testCase, ...patch } : testCase));
  };

  return (
    <main className="teacher-page">
      <header className="teacher-page-header">
        <div><p className="teacher-eyebrow">Question bank</p><h1>Questions</h1><p className="teacher-muted">Create and manage your questions. Submission and review permissions are enforced by the server.</p></div>
        <button className="teacher-button" type="button" onClick={startCreate}>Create question</button>
      </header>
      {error && <div className="teacher-alert" role="alert">{error}</div>}
      {notice && <div className="teacher-panel" role="status">{notice}</div>}
      {form && <section className="teacher-panel" aria-labelledby="question-form-title">
        <div className="teacher-section-heading"><div><h2 id="question-form-title">{editingId ? 'Edit question' : 'New question'}</h2><p className="teacher-muted">Changes are saved through the question API.</p></div></div>
        <form onSubmit={saveQuestion}>
          <div className="teacher-form-grid">
            <label className="teacher-field teacher-span-2"><span>Title</span><input required maxLength={300} value={form.title} onChange={(e) => updateForm('title', e.target.value)} /></label>
            <label className="teacher-field teacher-span-2"><span>Question / prompt</span><textarea required value={form.stem} onChange={(e) => updateForm('stem', e.target.value)} /></label>
            <label className="teacher-field"><span>Type</span><select disabled={!!editingId} value={form.question_type} onChange={(e) => updateForm('question_type', e.target.value as QuestionType)}><option value="mcq_single">Single-answer MCQ</option><option value="mcq_multi">Multiple-answer MCQ</option><option value="coding">Coding</option><option value="subjective">Subjective</option></select></label>
            <label className="teacher-field"><span>Difficulty</span><select value={form.difficulty} onChange={(e) => updateForm('difficulty', e.target.value as FormState['difficulty'])}><option value="easy">Easy</option><option value="medium">Medium</option><option value="hard">Hard</option></select></label>
            <label className="teacher-field"><span>Category</span><select value={form.category_id} onChange={(e) => updateForm('category_id', e.target.value)}><option value="">No category</option>{categoryOptions.map((category) => <option key={category.id} value={category.id}>{category.name}</option>)}</select></label>
            <label className="teacher-field"><span>Visibility</span><select value={form.visibility} onChange={(e) => updateForm('visibility', e.target.value as QuestionVisibility)}><option value="teacher_private">Teacher private</option><option value="institution">Institution</option></select></label>
            <label className="teacher-field"><span>Estimated time (seconds)</span><input type="number" min="10" max="3600" required value={form.estimated_time_seconds} onChange={(e) => updateForm('estimated_time_seconds', Number(e.target.value))} /></label>
            <label className="teacher-field"><span>Points</span><input type="number" min="1" max="100" step="1" required value={form.points} onChange={(e) => updateForm('points', Number(e.target.value))} /></label>
            <label className="teacher-check"><input type="checkbox" checked={form.is_important} onChange={(e) => updateForm('is_important', e.target.checked)} /> Mark as important</label>
            <label className="teacher-field teacher-span-2"><span>Explanation (optional)</span><textarea value={form.explanation} onChange={(e) => updateForm('explanation', e.target.value)} /></label>
          </div>
          {form.question_type.startsWith('mcq') && <section className="teacher-field" style={{ marginTop: '1rem' }}><span>Answer options</span><div className="teacher-question-options">{form.options.map((option, index) => <div className="teacher-option-row" key={index}><input aria-label={`Option ${index + 1}`} type="text" required value={option.text} onChange={(e) => setOption(index, { text: e.target.value })} /><label className="teacher-check"><input type={form.question_type === 'mcq_single' ? 'radio' : 'checkbox'} name="correct-option" checked={option.is_correct} onChange={(e) => setOption(index, { is_correct: e.target.checked })} /> Correct</label><button className="teacher-button teacher-button-secondary" type="button" disabled={form.options.length <= 2} onClick={() => updateForm('options', form.options.filter((_, i) => i !== index))}>Remove</button></div>)}</div><button className="teacher-button teacher-button-secondary" type="button" onClick={() => updateForm('options', [...form.options, { text: '', is_correct: false, sort_order: form.options.length }])}>Add option</button></section>}
          {form.question_type === 'coding' && <section className="teacher-field" style={{ marginTop: '1rem' }}><span>Test cases</span>{form.test_cases.map((testCase, index) => <div className="teacher-panel" key={testCase.id ?? index} style={{ marginTop: '.5rem' }}><div className="teacher-form-grid"><label className="teacher-field"><span>Input</span><textarea value={testCase.input_data} onChange={(e) => updateTestCase(index, { input_data: e.target.value })} /></label><label className="teacher-field"><span>Expected output</span><textarea value={testCase.expected_output} onChange={(e) => updateTestCase(index, { expected_output: e.target.value })} /></label><label className="teacher-field"><span>Kind</span><select value={testCase.test_case_type} onChange={(e) => updateTestCase(index, { test_case_type: e.target.value as CodingTestCaseData['test_case_type'] })}><option value="sample">Sample</option><option value="hidden">Hidden</option></select></label><label className="teacher-field"><span>Description</span><input value={testCase.description ?? ''} onChange={(e) => updateTestCase(index, { description: e.target.value })} /></label></div><button className="teacher-button teacher-button-secondary" type="button" onClick={() => updateForm('test_cases', form.test_cases.filter((_, i) => i !== index))}>Remove test case</button></div>)}<button className="teacher-button teacher-button-secondary" type="button" onClick={() => updateForm('test_cases', [...form.test_cases, { input_data: '', expected_output: '', test_case_type: 'sample', sort_order: form.test_cases.length, weight: 1, time_limit_ms: 1000, memory_limit_mb: 256 }])}>Add test case</button></section>}
          <div className="teacher-form-actions"><button className="teacher-button" type="submit" disabled={saving}>{saving ? 'Saving…' : editingId ? 'Save changes' : 'Create draft'}</button><button className="teacher-button teacher-button-secondary" type="button" onClick={closeForm} disabled={saving}>Cancel</button></div>
        </form>
      </section>}
      <section className="teacher-panel">
        <div className="teacher-section-heading"><div><h2>Your question list</h2><p className="teacher-muted">Search and filter the questions returned by your account.</p></div></div>
        <form className="teacher-toolbar" onSubmit={applySearch}><label className="teacher-search"><input aria-label="Search questions" placeholder="Search questions" value={searchInput} onChange={(e) => setSearchInput(e.target.value)} /><button className="teacher-button teacher-button-secondary" type="submit">Search</button></label>
          <label className="teacher-field"><span>Status</span><select value={status} onChange={(e) => { setStatus(e.target.value as QuestionStatus | ''); setPage(1); }}><option value="">All statuses</option>{(['draft', 'pending_approval', 'approved', 'rejected', 'archived'] as QuestionStatus[]).map((value) => <option key={value} value={value}>{value.replace('_', ' ')}</option>)}</select></label>
          <label className="teacher-field"><span>Type</span><select value={type} onChange={(e) => { setType(e.target.value as QuestionType | ''); setPage(1); }}><option value="">All types</option>{(['mcq_single', 'mcq_multi', 'coding', 'subjective'] as QuestionType[]).map((value) => <option key={value} value={value}>{value.replace('_', ' ')}</option>)}</select></label>
          <label className="teacher-field"><span>Difficulty</span><select value={difficulty} onChange={(e) => { setDifficulty(e.target.value); setPage(1); }}><option value="">All difficulties</option><option value="easy">Easy</option><option value="medium">Medium</option><option value="hard">Hard</option></select></label>
        </form>
        {loading ? <div className="teacher-loading" role="status">Loading questions…</div> : questions.length === 0 ? <div className="teacher-empty"><h3>{search || status || type || difficulty ? 'No matching questions' : 'No questions yet'}</h3><p>{search || status || type || difficulty ? 'Try changing or clearing your filters.' : 'Create a question to start building your question bank.'}</p>{!(search || status || type || difficulty) && <button className="teacher-button" type="button" onClick={startCreate}>Create question</button>}</div> : <><div className="teacher-table-wrap"><table className="teacher-table"><thead><tr><th>Question</th><th>Type</th><th>Difficulty</th><th>Category</th><th>Status</th><th>Actions</th></tr></thead><tbody>{questions.map((question) => <tr key={question.id}><td><strong>{question.title}</strong>{question.is_important && <span aria-label="Important"> ★</span>}<div className="teacher-muted">Updated {new Date(question.updated_at).toLocaleDateString()}</div></td><td>{question.question_type.replace('_', ' ')}</td><td>{question.difficulty}</td><td>{question.category_name ?? '—'}</td><td><span className={`teacher-badge ${question.status === 'draft' ? 'teacher-badge-draft' : question.status === 'rejected' ? 'teacher-badge-warning' : ''}`}>{question.status.replace('_', ' ')}</span></td><td><div className="teacher-inline-actions">{(question.status === 'draft' || question.status === 'rejected') && <button className="teacher-button teacher-button-secondary" type="button" disabled={actionId !== null} onClick={() => void startEdit(question.id)}>Edit</button>}{question.status === 'draft' && <button className="teacher-button" type="button" disabled={actionId !== null} onClick={() => void submitQuestion(question)}>{actionId === question.id ? 'Submitting…' : 'Submit'}</button>}{question.status === 'draft' && <button className="teacher-button teacher-button-danger" type="button" disabled={actionId !== null} onClick={() => void deleteQuestion(question)}>{actionId === question.id ? 'Working…' : 'Delete'}</button>}</div></td></tr>)}</tbody></table></div><div className="teacher-pagination"><span>Page {page} · Showing {questions.length} question{questions.length === 1 ? '' : 's'}</span><div><button className="teacher-button teacher-button-secondary" type="button" disabled={page <= 1 || loading} onClick={() => setPage((current) => Math.max(1, current - 1))}>Previous</button><button className="teacher-button teacher-button-secondary" type="button" disabled={questions.length < PAGE_SIZE || loading} onClick={() => setPage((current) => current + 1)}>Next</button></div></div></>}
      </section>
    </main>
  );
}
