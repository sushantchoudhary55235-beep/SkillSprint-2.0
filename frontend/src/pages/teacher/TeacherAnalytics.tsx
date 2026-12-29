import { FormEvent, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { api, AssessmentAnalyticsList, QuestionPerformanceData, StudentAnalyticsData, TeacherStudentSnapshot } from '../../services/api';
import './TeacherPages.css';

type View = 'student' | 'class' | 'assessment';
type ClassAnalytics = Awaited<ReturnType<typeof api.getTeacherClassAnalytics>>;

function percent(value: number | null | undefined): string {
  return value == null ? '—' : `${value.toFixed(1)}%`;
}

function StudentSnapshot({ student }: { student: TeacherStudentSnapshot }) {
  return <div className="teacher-detail-grid" aria-label="Student summary">
    <div><dt>Student</dt><dd>{student.full_name || student.email || student.student_id}</dd></div>
    <div><dt>Submitted attempts</dt><dd>{student.submitted_attempts}</dd></div>
    <div><dt>Average score</dt><dd>{percent(student.average_score_percent)}</dd></div>
    <div><dt>Best score</dt><dd>{percent(student.best_score_percent)}</dd></div>
    <div><dt>Completed assessments</dt><dd>{student.completed_assessment_count}</dd></div>
    <div><dt>Last activity</dt><dd>{student.last_activity_at ? new Date(student.last_activity_at).toLocaleString() : 'No activity recorded'}</dd></div>
  </div>;
}

export function TeacherAnalytics() {
  const [searchParams, setSearchParams] = useSearchParams();
  const queryStudentId = searchParams.get('student_id') || '';
  const [view, setView] = useState<View>('student');
  const [studentId, setStudentId] = useState(queryStudentId);
  const [classId, setClassId] = useState('');
  const [studentData, setStudentData] = useState<StudentAnalyticsData | null>(null);
  const [classData, setClassData] = useState<ClassAnalytics | null>(null);
  const [assessments, setAssessments] = useState<AssessmentAnalyticsList | null>(null);
  const [questionData, setQuestionData] = useState<QuestionPerformanceData | null>(null);
  const [selectedAssessment, setSelectedAssessment] = useState('');
  const [loading, setLoading] = useState(false);
  const [assessmentLoading, setAssessmentLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [assessmentError, setAssessmentError] = useState<string | null>(null);

  useEffect(() => {
    setStudentId(queryStudentId);
    if (queryStudentId) setView('student');
  }, [queryStudentId]);

  useEffect(() => {
    let active = true;
    setAssessmentLoading(true);
    setAssessmentError(null);
    api.getTeacherAssessmentAnalytics(1, 50).then(data => {
      if (!active) return;
      setAssessments(data);
      if (data.items.length === 0) setSelectedAssessment('');
    }).catch(err => {
      if (active) setAssessmentError(err instanceof Error ? err.message : 'Could not load assessment analytics.');
    }).finally(() => { if (active) setAssessmentLoading(false); });
    return () => { active = false; };
  }, []);

  useEffect(() => {
    if (!selectedAssessment) { setQuestionData(null); return; }
    let active = true;
    setLoading(true);
    setError(null);
    setQuestionData(null);
    api.getTeacherQuestionPerformance(selectedAssessment).then(data => { if (active) setQuestionData(data); })
      .catch(err => { if (active) setError(err instanceof Error ? err.message : 'Could not load question performance.'); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [selectedAssessment]);

  const loadStudent = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const id = studentId.trim();
    if (!id) { setError('Enter a student ID to view analytics.'); return; }
    setSearchParams(params => { params.set('student_id', id); return params; });
    setLoading(true); setError(null); setStudentData(null);
    try { setStudentData(await api.getTeacherStudentAnalytics(id)); }
    catch (err) { setError(err instanceof Error ? err.message : 'Could not load student analytics.'); }
    finally { setLoading(false); }
  };

  const loadClass = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const id = classId.trim();
    if (!id) { setError('Enter a class identifier to view analytics.'); return; }
    setLoading(true); setError(null); setClassData(null);
    try { setClassData(await api.getTeacherClassAnalytics(id)); }
    catch (err) { setError(err instanceof Error ? err.message : 'Could not load class analytics.'); }
    finally { setLoading(false); }
  };

  return <div className="teacher-page">
    <header className="teacher-page-header"><div><p className="teacher-eyebrow">Teacher workspace</p><h1>Analytics</h1><p className="teacher-muted">Review student, class, and assessment performance available in your scope.</p></div></header>
    <nav className="teacher-tabs" aria-label="Analytics views">
      {(['student', 'class', 'assessment'] as const).map(item => <button key={item} type="button" className="teacher-button teacher-button-secondary" aria-pressed={view === item} onClick={() => { setView(item); setError(null); }}>{item === 'student' ? 'Individual student' : item === 'class' ? 'Class' : 'Assessment performance'}</button>)}
    </nav>
    {error && view !== 'assessment' && <div className="teacher-alert" role="alert">{error}</div>}
    {loading && <div className="teacher-loading" role="status">Loading analytics…</div>}

    {view === 'student' && <section className="teacher-panel">
      <div className="teacher-section-heading"><div><h2>Individual student</h2><p>Enter the student identifier to request analytics.</p></div></div>
      <form className="teacher-toolbar" onSubmit={event => void loadStudent(event)}><label className="teacher-field" htmlFor="student-id"><span>Student ID</span><input id="student-id" value={studentId} onChange={event => setStudentId(event.target.value)} placeholder="Student identifier" /></label><button className="teacher-button" disabled={loading}>View student</button></form>
      {!studentData && !loading && <div className="teacher-empty"><h3>{studentId.trim() ? 'No student analytics loaded' : 'Choose a student'}</h3><p>Submit a student ID to see only data returned for that student.</p></div>}
      {studentData && <><StudentSnapshot student={studentData.summary} />
        <div className="teacher-section-heading"><div><h2>Assessment trend</h2><p>{studentData.total_trend_points} trend points returned</p></div></div>
        {!studentData.trend.length ? <div className="teacher-empty"><h3>No assessment trend yet</h3><p>No trend records were returned for this student.</p></div> : <div className="teacher-table-wrap"><table className="teacher-table"><thead><tr><th>Assessment</th><th>Date</th><th>Status</th><th>Score</th></tr></thead><tbody>{studentData.trend.map((item, index) => <tr key={`${item.assessment_id}-${item.occurred_at}-${index}`}><td>{item.assessment_title}</td><td>{new Date(item.occurred_at).toLocaleDateString()}</td><td>{item.status.replace(/_/g, ' ')}</td><td>{percent(item.score_percent)}</td></tr>)}</tbody></table></div>}
        <div className="teacher-section-heading"><div><h2>Category strengths</h2></div></div>
        {!studentData.category_strengths.length ? <p className="teacher-muted">No category performance was returned.</p> : <div className="teacher-table-wrap"><table className="teacher-table"><thead><tr><th>Category</th><th>Attempted</th><th>Answered</th><th>Correct</th><th>Accuracy</th></tr></thead><tbody>{studentData.category_strengths.map((item, index) => <tr key={item.category_id || `${item.category_name}-${index}`}><td>{item.category_name || item.category_path || 'Uncategorized'}</td><td>{item.questions_attempted}</td><td>{item.questions_answered}</td><td>{item.questions_correct}</td><td>{percent(item.accuracy_percent)}</td></tr>)}</tbody></table></div>}</>}
    </section>}

    {view === 'class' && <section className="teacher-panel">
      <div className="teacher-section-heading"><div><h2>Class analytics</h2><p>Enter a class identifier your account is authorized to query.</p></div></div>
      <form className="teacher-toolbar" onSubmit={event => void loadClass(event)}><label className="teacher-field" htmlFor="class-id"><span>Class identifier</span><input id="class-id" value={classId} onChange={event => setClassId(event.target.value)} placeholder="Class identifier" /></label><button className="teacher-button" disabled={loading}>View class</button></form>
      {!classData && !loading && <div className="teacher-empty"><h3>{classId.trim() ? 'No class analytics loaded' : 'Choose a class'}</h3><p>Submit a class identifier to request scoped class analytics.</p></div>}
      {classData && <><div className="teacher-section-heading"><div><h2>Class summary</h2><p>Values returned by the analytics service</p></div></div><div className="teacher-detail-grid">{Object.entries(classData.summary).map(([key, value]) => <div key={key}><dt>{key.replace(/_/g, ' ')}</dt><dd>{value == null ? '—' : typeof value === 'number' && key.includes('percent') ? percent(value) : String(value)}</dd></div>)}</div>
        <div className="teacher-section-heading"><div><h2>Student comparison</h2><p>{classData.total_students_returned} students returned on page {classData.page}</p></div></div>
        {!classData.student_comparison.length ? <div className="teacher-empty"><h3>No students returned</h3><p>The requested class has no student comparison data in scope.</p></div> : <div className="teacher-table-wrap"><table className="teacher-table"><thead><tr><th>Student</th><th>Submitted</th><th>Average</th><th>Best</th><th>Completed</th><th>Last activity</th></tr></thead><tbody>{classData.student_comparison.map(student => <tr key={student.student_id}><td>{student.full_name || student.email || student.student_id}</td><td>{student.submitted_attempts}</td><td>{percent(student.average_score_percent)}</td><td>{percent(student.best_score_percent)}</td><td>{student.completed_assessment_count}</td><td>{student.last_activity_at ? new Date(student.last_activity_at).toLocaleDateString() : '—'}</td></tr>)}</tbody></table></div>}
        <div className="teacher-section-heading"><div><h2>Category performance</h2></div></div>{!classData.category_performances.length ? <p className="teacher-muted">No category performance was returned.</p> : <div className="teacher-table-wrap"><table className="teacher-table"><thead><tr><th>Category</th><th>Attempted</th><th>Correct</th><th>Accuracy</th></tr></thead><tbody>{classData.category_performances.map((item, index) => <tr key={item.category_id || `${item.category_name}-${index}`}><td>{item.category_name || item.category_path || 'Uncategorized'}</td><td>{item.questions_attempted}</td><td>{item.questions_correct}</td><td>{percent(item.accuracy_percent)}</td></tr>)}</tbody></table></div>}</>}
    </section>}

    {view === 'assessment' && <section className="teacher-panel">
      <div className="teacher-section-heading"><div><h2>Assessment performance</h2><p>Choose an assessment in the returned analytics list to inspect question-level results.</p></div></div>
      {assessmentLoading ? <div className="teacher-loading" role="status">Loading assessments…</div> : assessmentError ? <div className="teacher-alert" role="alert">{assessmentError}</div> : !assessments?.items.length ? <div className="teacher-empty"><h3>No assessment analytics available</h3><p>No assessments were returned within your current scope.</p></div> : <>
        <label className="teacher-field" htmlFor="assessment-select"><span>Assessment</span><select id="assessment-select" value={selectedAssessment} onChange={event => setSelectedAssessment(event.target.value)}><option value="">Select an assessment</option>{assessments.items.map(item => <option key={item.assessment_id} value={item.assessment_id}>{item.title}</option>)}</select></label>
        {error && <div className="teacher-alert" role="alert">{error}</div>}
        {!selectedAssessment && <div className="teacher-empty"><h3>Select an assessment</h3><p>Question performance will load for the selected assessment.</p></div>}
        {questionData && <><div className="teacher-stat-grid"><article className="teacher-stat-card"><span>Questions</span><strong>{questionData.total_questions}</strong></article><article className="teacher-stat-card"><span>Answers</span><strong>{questionData.total_answers}</strong></article><article className="teacher-stat-card"><span>Overall correct</span><strong>{percent(questionData.overall_correct_rate_percent)}</strong></article><article className="teacher-stat-card"><span>Overall incorrect</span><strong>{percent(questionData.overall_incorrect_rate_percent)}</strong></article></div>
          {!questionData.items.length ? <div className="teacher-empty"><h3>No question performance returned</h3><p>This assessment has no question-level responses available in scope.</p></div> : <div className="teacher-table-wrap"><table className="teacher-table"><thead><tr><th>Question</th><th>Type</th><th>Difficulty</th><th>Category</th><th>Answers</th><th>Correct</th><th>Correct rate</th></tr></thead><tbody>{questionData.items.map(item => <tr key={item.question_id}><td>{item.question_title}</td><td>{item.question_type.replace(/_/g, ' ')}</td><td>{item.difficulty}</td><td>{item.category_name || '—'}</td><td>{item.total_answers}</td><td>{item.correct_answers}</td><td>{percent(item.correct_rate_percent)}</td></tr>)}</tbody></table></div>}</>}
      </>}
    </section>}
  </div>;
}
