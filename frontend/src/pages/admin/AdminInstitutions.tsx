import { FormEvent, useCallback, useEffect, useState } from 'react';
import { api, Institution } from '../../services/api';
import '../teacher/TeacherPages.css';

type InstitutionForm = {
  name: string;
  code: string;
  email_domain: string;
  address: string;
  city: string;
  state: string;
  country: string;
  is_active: boolean;
};

const emptyForm = (): InstitutionForm => ({
  name: '', code: '', email_domain: '', address: '', city: '', state: '', country: '', is_active: true,
});
const errorText = (error: unknown) => error instanceof Error ? error.message : 'Something went wrong. Please try again.';

export function AdminInstitutions() {
  const [institutions, setInstitutions] = useState<Institution[]>([]);
  const [activeFilter, setActiveFilter] = useState<'all' | 'active' | 'inactive'>('all');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<Institution | null>(null);
  const [form, setForm] = useState<InstitutionForm>(emptyForm);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const result = await api.listAdminInstitutions({
        is_active: activeFilter === 'all' ? undefined : activeFilter === 'active',
        skip: 0,
        limit: 500,
      });
      setInstitutions(result);
    } catch (err) {
      setError(errorText(err));
    } finally {
      setLoading(false);
    }
  }, [activeFilter]);

  useEffect(() => { void load(); }, [load]);

  const startCreate = () => {
    setEditing(null);
    setForm(emptyForm());
    setFormOpen(true);
    setError(null);
    setNotice(null);
  };

  const startEdit = (institution: Institution) => {
    setEditing(institution);
    setForm({
      name: institution.name,
      code: institution.code,
      email_domain: institution.email_domain || '',
      address: institution.address || '',
      city: institution.city || '',
      state: institution.state || '',
      country: institution.country || '',
      is_active: institution.is_active,
    });
    setFormOpen(true);
    setError(null);
    setNotice(null);
  };

  const setField = <K extends keyof InstitutionForm>(key: K, value: InstitutionForm[K]) => {
    setForm(current => ({ ...current, [key]: value }));
  };

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setSaving(true);
    setError(null);
    setNotice(null);
    const data = {
      name: form.name.trim(),
      code: form.code.trim(),
      email_domain: form.email_domain.trim() || null,
      address: form.address.trim() || null,
      city: form.city.trim() || null,
      state: form.state.trim() || null,
      country: form.country.trim() || null,
      ...(editing ? { is_active: form.is_active } : {}),
    };
    try {
      if (editing) {
        await api.updateAdminInstitution(editing.id, data);
        setNotice('Institution updated.');
      } else {
        await api.createAdminInstitution(data);
        setNotice('Institution created.');
      }
      setFormOpen(false);
      setEditing(null);
      await load();
    } catch (err) {
      setError(errorText(err));
    } finally {
      setSaving(false);
    }
  };

  const closeForm = () => {
    setFormOpen(false);
    setEditing(null);
    setError(null);
  };

  return <div className="teacher-page">
    <header className="teacher-page-header">
      <div><p className="teacher-eyebrow">Administration</p><h1>Institutions</h1><p className="teacher-muted">Manage institution details and active status.</p></div>
      <div className="teacher-inline-actions">
        <button className="teacher-button teacher-button-secondary" onClick={() => void load()} disabled={loading}>{loading ? 'Refreshing…' : 'Refresh'}</button>
        <button className="teacher-button" onClick={startCreate}>Add institution</button>
      </div>
    </header>
    {error && <div className="teacher-alert" role="alert">{error}</div>}
    {notice && <div className="teacher-panel" role="status">{notice}</div>}

    {formOpen && <section className="teacher-panel">
      <div className="teacher-section-heading"><div><h2>{editing ? 'Edit institution' : 'Add institution'}</h2><p className="teacher-muted">Enter the institution details below.</p></div><button type="button" className="teacher-button teacher-button-secondary" onClick={closeForm} disabled={saving}>Cancel</button></div>
      <form onSubmit={handleSubmit}>
        <div className="teacher-form-grid">
          <label className="teacher-field"><span>Name</span><input required maxLength={255} value={form.name} onChange={e => setField('name', e.target.value)} /></label>
          <label className="teacher-field"><span>Code</span><input required maxLength={50} value={form.code} onChange={e => setField('code', e.target.value)} /></label>
          <label className="teacher-field"><span>Email domain (optional)</span><input maxLength={255} value={form.email_domain} onChange={e => setField('email_domain', e.target.value)} /></label>
          <label className="teacher-field"><span>Address (optional)</span><input maxLength={500} value={form.address} onChange={e => setField('address', e.target.value)} /></label>
          <label className="teacher-field"><span>City (optional)</span><input maxLength={100} value={form.city} onChange={e => setField('city', e.target.value)} /></label>
          <label className="teacher-field"><span>State / Province (optional)</span><input maxLength={100} value={form.state} onChange={e => setField('state', e.target.value)} /></label>
          <label className="teacher-field"><span>Country (optional)</span><input maxLength={100} value={form.country} onChange={e => setField('country', e.target.value)} /></label>
          {editing && <label className="teacher-check"><input type="checkbox" checked={form.is_active} onChange={e => setField('is_active', e.target.checked)} /> Active</label>}
        </div>
        <div className="teacher-form-actions"><button className="teacher-button" type="submit" disabled={saving}>{saving ? 'Saving…' : editing ? 'Save changes' : 'Create institution'}</button></div>
      </form>
    </section>}

    <section className="teacher-panel">
      <div className="teacher-toolbar">
        <label className="teacher-field"><span className="teacher-muted">Active state</span><select value={activeFilter} onChange={e => setActiveFilter(e.target.value as typeof activeFilter)} aria-label="Filter institutions by active state"><option value="all">All institutions</option><option value="active">Active</option><option value="inactive">Inactive</option></select></label>
      </div>
      {loading && institutions.length === 0 ? <div className="teacher-loading" role="status">Loading institutions…</div> : institutions.length ? <div className="teacher-table-wrap"><table className="teacher-table"><thead><tr><th>Name</th><th>Code</th><th>Email domain</th><th>Location</th><th>Status</th><th>Action</th></tr></thead><tbody>{institutions.map(institution => <tr key={institution.id}><td>{institution.name}</td><td>{institution.code}</td><td>{institution.email_domain || '—'}</td><td>{[institution.city, institution.state, institution.country].filter(Boolean).join(', ') || '—'}</td><td><span className={`teacher-badge teacher-badge-${institution.is_active ? 'active' : 'inactive'}`}>{institution.is_active ? 'Active' : 'Inactive'}</span></td><td><button className="teacher-button teacher-button-secondary" onClick={() => startEdit(institution)}>Edit</button></td></tr>)}</tbody></table></div> : loading ? <div className="teacher-loading" role="status">Loading institutions…</div> : <div className="teacher-empty"><h3>No institutions found</h3><p>{activeFilter === 'all' ? 'Add an institution to get started.' : `There are no ${activeFilter} institutions.`}</p>{activeFilter === 'all' && <button className="teacher-button" onClick={startCreate}>Add institution</button>}</div>}
    </section>
  </div>;
}

export default AdminInstitutions;
