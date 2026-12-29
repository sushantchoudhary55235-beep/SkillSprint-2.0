import { useCallback, useEffect, useMemo, useState, type FormEvent } from 'react';
import { api, type User } from '../../services/api';
import '../teacher/TeacherPages.css';

type AdminUser = Pick<User, 'id' | 'email' | 'full_name' | 'role' | 'status' | 'is_verified' | 'created_at' | 'last_login_at'>;
type UserRole = AdminUser['role'];
type UserStatus = AdminUser['status'];

const PAGE_SIZE = 20;
const ROLES: UserRole[] = ['student', 'teacher', 'admin'];
const STATUSES = ['pending', 'active', 'suspended', 'rejected', 'deactivated'];

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : 'Something went wrong. Please try again.';
}

function formatDate(value: string | null): string {
  if (!value) return 'Never';
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? 'Unknown' : date.toLocaleString();
}

export function AdminUsers() {
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [searchInput, setSearchInput] = useState('');
  const [search, setSearch] = useState('');
  const [roleFilter, setRoleFilter] = useState<UserRole | ''>('');
  const [statusFilter, setStatusFilter] = useState<UserStatus | ''>('');
  const [page, setPage] = useState(0);
  const [draftRoles, setDraftRoles] = useState<Record<string, UserRole>>({});
  const [actionId, setActionId] = useState<string | null>(null);
  const [rejecting, setRejecting] = useState<AdminUser | null>(null);
  const [rejectionReason, setRejectionReason] = useState('');

  const load = useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    setError('');
    try {
      const result = await api.listAdminUsers({ role: roleFilter || undefined, status: statusFilter || undefined, skip: page * PAGE_SIZE, limit: PAGE_SIZE });
      if (!signal?.aborted) setUsers(result);
    } catch (err) {
      if (!signal?.aborted) setError(errorMessage(err));
    } finally {
      if (!signal?.aborted) setLoading(false);
    }
  }, [roleFilter, statusFilter, page]);

  useEffect(() => {
    const controller = new AbortController();
    void load(controller.signal);
    return () => controller.abort();
  }, [load]);

  useEffect(() => {
    const timer = window.setTimeout(() => setSearch(searchInput.trim().toLowerCase()), 250);
    return () => window.clearTimeout(timer);
  }, [searchInput]);

  const visibleUsers = useMemo(() => users.filter((user) => !search || `${user.full_name} ${user.email} ${user.id}`.toLowerCase().includes(search)), [users, search]);

  const changeStatus = async (user: AdminUser, status: string) => {
    setActionId(user.id); setError(''); setNotice('');
    try {
      await api.updateAdminUser(user.id, { status });
      setNotice(`Status updated for ${user.full_name}.`);
      await load();
    } catch (err) { setError(errorMessage(err)); }
    finally { setActionId(null); }
  };

  const saveRole = async (user: AdminUser) => {
    const role = draftRoles[user.id];
    if (!role || role === user.role) return;
    setActionId(user.id); setError(''); setNotice('');
    try {
      await api.changeAdminUserRole(user.id, role);
      setNotice(`Role updated for ${user.full_name}.`);
      setDraftRoles((current) => { const next = { ...current }; delete next[user.id]; return next; });
      await load();
    } catch (err) { setError(errorMessage(err)); }
    finally { setActionId(null); }
  };

  const approve = async (user: AdminUser) => {
    setActionId(user.id); setError(''); setNotice('');
    try { await api.approveAdminTeacher(user.id); setNotice(`${user.full_name} approved as a teacher.`); await load(); }
    catch (err) { setError(errorMessage(err)); }
    finally { setActionId(null); }
  };

  const reject = async (event: FormEvent) => {
    event.preventDefault();
    if (!rejecting || !rejectionReason.trim()) return;
    const user = rejecting;
    setActionId(user.id); setError(''); setNotice('');
    try {
      await api.rejectAdminTeacher(user.id, rejectionReason.trim());
      setRejecting(null); setRejectionReason('');
      setNotice(`Teacher application for ${user.full_name} rejected.`);
      await load();
    } catch (err) { setError(errorMessage(err)); }
    finally { setActionId(null); }
  };

  const movePage = (delta: number) => setPage((current) => Math.max(0, current + delta));

  return <main className="teacher-page">
    <header className="teacher-page-header">
      <div><p className="teacher-eyebrow">Administration</p><h1>User management</h1><p className="teacher-muted">Review accounts, manage access, and process teacher applications.</p></div>
      <button className="teacher-button teacher-button-secondary" type="button" onClick={() => void load()} disabled={loading}>Refresh</button>
    </header>

    {error && <div className="teacher-alert" role="alert">{error}</div>}
    {notice && <div className="teacher-alert" role="status" style={{ borderColor: 'var(--success-color)', color: 'var(--success-color)', background: 'var(--surface-color)' }}>{notice}</div>}

    <section className="teacher-panel" aria-label="User accounts">
      <div className="teacher-section-heading"><div><h2>Accounts</h2><p className="teacher-muted">Search this page of results and filter by account role or status.</p></div></div>
      <div className="teacher-toolbar">
        <label className="teacher-field teacher-search"><span className="sr-only">Search users</span><input type="search" value={searchInput} onChange={(event) => setSearchInput(event.target.value)} placeholder="Search name, email, or ID" /></label>
        <label className="teacher-field"><span>Role</span><select value={roleFilter} onChange={(event) => { setRoleFilter(event.target.value as UserRole | ''); setPage(0); }}><option value="">All roles</option>{ROLES.map((role) => <option key={role} value={role}>{role}</option>)}</select></label>
        <label className="teacher-field"><span>Status</span><select value={statusFilter} onChange={(event) => { setStatusFilter(event.target.value as UserStatus | ''); setPage(0); }}><option value="">All statuses</option>{STATUSES.map((status) => <option key={status} value={status}>{status}</option>)}</select></label>
      </div>
      {loading ? <div className="teacher-loading" role="status">Loading users…</div> : visibleUsers.length === 0 ? <div className="teacher-empty"><h3>{users.length ? 'No matching users' : 'No users found'}</h3><p>{users.length ? 'Try a different search term.' : 'There are no accounts for the selected filters.'}</p></div> : <div className="teacher-table-wrap"><table className="teacher-table"><thead><tr><th>User</th><th>Role</th><th>Status</th><th>Verified</th><th>Created</th><th>Last login</th><th>Actions</th></tr></thead><tbody>
        {visibleUsers.map((user) => {
          const busy = actionId === user.id;
          const selectedRole = draftRoles[user.id] ?? user.role;
          const pendingTeacher = user.role === 'teacher' && user.status.toLowerCase() === 'pending';
          return <tr key={user.id}>
            <td><strong>{user.full_name || 'Unnamed user'}</strong><br /><span className="teacher-muted">{user.email}</span></td>
            <td><label className="teacher-field"><span className="sr-only">Role for {user.full_name}</span><select aria-label={`Role for ${user.full_name}`} value={selectedRole} onChange={(event) => setDraftRoles((current) => ({ ...current, [user.id]: event.target.value as UserRole }))} disabled={busy || pendingTeacher}>{ROLES.map((role) => <option key={role} value={role}>{role}</option>)}</select></label>{selectedRole !== user.role && !pendingTeacher && <button type="button" className="teacher-button teacher-button-secondary" onClick={() => void saveRole(user)} disabled={busy}>Save role</button>}</td>
            <td><label className="teacher-field"><span className="sr-only">Status for {user.full_name}</span><select aria-label={`Status for ${user.full_name}`} value={user.status} onChange={(event) => void changeStatus(user, event.target.value)} disabled={busy || pendingTeacher}>{[...new Set([...STATUSES, user.status])].map((status) => <option key={status} value={status}>{status}</option>)}</select></label></td>
            <td>{user.is_verified ? <span className="teacher-badge">Verified</span> : <span className="teacher-badge teacher-badge-warning">Not verified</span>}</td>
            <td>{formatDate(user.created_at)}</td><td>{formatDate(user.last_login_at)}</td>
            <td>{pendingTeacher ? <div className="teacher-inline-actions"><button className="teacher-button" type="button" onClick={() => void approve(user)} disabled={busy}>{busy ? 'Working…' : 'Approve'}</button><button className="teacher-button teacher-button-danger" type="button" onClick={() => { setRejecting(user); setRejectionReason(''); setError(''); }} disabled={busy}>Reject</button></div> : <span className="teacher-muted">—</span>}</td>
          </tr>;
        })}
      </tbody></table></div>}
      <nav className="teacher-pagination" aria-label="User pages"><span>Page {page + 1}</span><div><button className="teacher-button teacher-button-secondary" type="button" onClick={() => movePage(-1)} disabled={page === 0 || loading}>Previous</button><button className="teacher-button teacher-button-secondary" type="button" onClick={() => movePage(1)} disabled={loading || users.length < PAGE_SIZE}>Next</button></div></nav>
    </section>

    {rejecting && <div role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget && actionId !== rejecting.id) setRejecting(null); }} style={{ position: 'fixed', inset: 0, zIndex: 1000, display: 'grid', placeItems: 'center', padding: '1rem', background: 'rgba(0,0,0,.45)' }}>
      <form className="teacher-panel" role="dialog" aria-modal="true" aria-labelledby="reject-title" onSubmit={reject} style={{ width: 'min(100%, 34rem)', boxSizing: 'border-box' }}>
        <h2 id="reject-title">Reject teacher application</h2><p className="teacher-muted">Provide a reason for rejecting {rejecting.full_name}'s application.</p>
        <label className="teacher-field"><span>Reason (required)</span><textarea autoFocus required minLength={3} maxLength={2000} value={rejectionReason} onChange={(event) => setRejectionReason(event.target.value)} placeholder="Explain why this application is being rejected" /></label>
        <div className="teacher-form-actions"><button className="teacher-button teacher-button-danger" type="submit" disabled={actionId === rejecting.id || rejectionReason.trim().length < 3}>{actionId === rejecting.id ? 'Rejecting…' : 'Confirm rejection'}</button><button className="teacher-button teacher-button-secondary" type="button" onClick={() => setRejecting(null)} disabled={actionId === rejecting.id}>Cancel</button></div>
      </form>
    </div>}
  </main>;
}
