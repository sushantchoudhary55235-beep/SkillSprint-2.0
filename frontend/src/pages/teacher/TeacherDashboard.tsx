import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api, TeacherDashboardData, TeacherProfileData, TeacherAssessmentList } from '../../services/api';
import './TeacherPages.css';

export function TeacherDashboard() {
  const [dashboard, setDashboard] = useState<TeacherDashboardData | null>(null);
  const [profile, setProfile] = useState<TeacherProfileData | null>(null);
  const [assessments, setAssessments] = useState<TeacherAssessmentList | null>(null);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [dashboardData, profileData, assessmentData] = await Promise.all([
        api.getTeacherDashboard(page, 20),
        api.getTeacherProfile(),
        api.listTeacherAssessments({ page: 1, pageSize: 5 }),
      ]);
      setDashboard(dashboardData);
      setProfile(profileData);
      setAssessments(assessmentData);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load teacher dashboard.');
    } finally {
      setLoading(false);
    }
  }, [page]);

  useEffect(() => { void load(); }, [load]);

  if (loading && !dashboard) return <div className="teacher-loading" role="status">Loading teacher dashboard…</div>;
  if (error && !dashboard) return <section className="teacher-panel"><div className="teacher-alert" role="alert">{error}</div><button className="teacher-button" onClick={() => void load()}>Try again</button></section>;
  if (!dashboard) return null;

  const summary = dashboard.summary;
  const stats = [
    ['Students', summary.total_students.toLocaleString(), `${summary.active_students.toLocaleString()} active in the last 30 days`],
    ['Assessments', summary.total_assessments_created.toLocaleString(), `${summary.assessment_participation_count.toLocaleString()} attempts recorded`],
    ['Completion rate', summary.completion_rate_percent == null ? '—' : `${summary.completion_rate_percent.toFixed(1)}%`, `${summary.completed_assessment_count.toLocaleString()} completed attempts`],
    ['Average score', summary.average_score_percent == null ? '—' : `${summary.average_score_percent.toFixed(1)}%`, `${summary.submitted_attempts.toLocaleString()} submitted`],
  ];

  return (
    <div className="teacher-page">
      <header className="teacher-page-header">
        <div>
          <p className="teacher-eyebrow">Teacher workspace</p>
          <h1>Welcome, {profile?.user.full_name || 'Teacher'}</h1>
          <p className="teacher-muted">{profile?.teacher_profile?.institution_name || 'Your teaching overview'}</p>
        </div>
        <button className="teacher-button teacher-button-secondary" onClick={() => void load()} disabled={loading}>
          {loading ? 'Refreshing…' : 'Refresh data'}
        </button>
      </header>
      {error && <div className="teacher-alert" role="alert">{error}</div>}
      {!profile?.teacher_profile && <div className="teacher-alert" role="status">No teacher profile is connected to this account. Some institution-scoped features may be unavailable.</div>}
      <section className="teacher-stat-grid" aria-label="Dashboard summary">
        {stats.map(([label, value, note]) => <article className="teacher-stat-card" key={label}><span>{label}</span><strong>{value}</strong><small>{note}</small></article>)}
      </section>
      <section className="teacher-panel">
        <div className="teacher-section-heading"><div><h2>Student performance</h2><p>Students in your authorized institution scope</p></div><Link to="/teacher/analytics" className="teacher-text-link">Open analytics</Link></div>
        {dashboard.student_summaries.length === 0 ? <div className="teacher-empty"><h3>No student activity yet</h3><p>Student summaries will appear here when scoped assessment activity is available.</p></div> : (
          <div className="teacher-table-wrap"><table className="teacher-table"><thead><tr><th>Student</th><th>Attempts</th><th>Average / best</th><th>Completed</th><th>Last activity</th><th>Attention</th></tr></thead><tbody>
            {dashboard.student_summaries.map(student => <tr key={student.student_id}>
              <td><Link to={`/teacher/analytics?student_id=${encodeURIComponent(student.student_id)}`} className="teacher-text-link">{student.full_name || student.email || student.student_id}</Link></td>
              <td>{student.submitted_attempts} submitted</td>
              <td>{student.average_score_percent == null ? '—' : `${student.average_score_percent.toFixed(1)}%`} {student.best_score_percent != null && <small className="teacher-muted">(best {student.best_score_percent.toFixed(1)}%)</small>}</td>
              <td>{student.completed_assessment_count}</td>
              <td>{student.last_activity_at ? new Date(student.last_activity_at).toLocaleDateString() : 'No activity'}</td>
              <td>{student.needs_attention ? <span className="teacher-badge teacher-badge-warning">Review</span> : <span className="teacher-badge">On track</span>}</td>
            </tr>)}
          </tbody></table></div>
        )}
        <div className="teacher-pagination"><span>Page {dashboard.page} · {dashboard.total_students_returned} students in scope</span><div><button className="teacher-button teacher-button-secondary" onClick={() => setPage(p => Math.max(1, p - 1))} disabled={page <= 1 || loading}>Previous</button><button className="teacher-button teacher-button-secondary" onClick={() => setPage(p => p + 1)} disabled={dashboard.student_summaries.length < dashboard.page_size || loading}>Next</button></div></div>
      </section>
      <section className="teacher-panel">
        <div className="teacher-section-heading"><div><h2>Recent assessments</h2><p>Assessment records available to your account</p></div><Link to="/teacher/assessments" className="teacher-text-link">Manage assessments</Link></div>
        {!assessments?.items.length ? <div className="teacher-empty"><h3>No assessments yet</h3><p>Create an assessment from approved questions to begin tracking performance.</p><Link className="teacher-button" to="/teacher/assessments">Create assessment</Link></div> : <div className="teacher-table-wrap"><table className="teacher-table"><thead><tr><th>Assessment</th><th>Type</th><th>Status</th><th>Attempts</th><th>Average score</th></tr></thead><tbody>{assessments.items.map(item => <tr key={item.id}><td><Link className="teacher-text-link" to={`/teacher/assessments?assessment_id=${encodeURIComponent(item.id)}`}>{item.title}</Link></td><td>{item.assessment_type.replace(/_/g, ' ')}</td><td><span className={`teacher-badge teacher-badge-${item.status}`}>{item.status.replace(/_/g, ' ')}</span></td><td>{item.attempt_count}</td><td>{item.average_score.toFixed(1)}%</td></tr>)}</tbody></table></div>}
      </section>
    </div>
  );
}
