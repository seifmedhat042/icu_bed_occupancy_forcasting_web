import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Activity, Bell, Check, ChevronLeft, ChevronRight, CloudUpload, Database, Download, FileBarChart, FileClock, KeyRound, RefreshCw, Shield, Trash2, Users, Wifi } from 'lucide-react';

const dateLabel = (v) => v ? new Date(`${v}T00:00:00`).toLocaleDateString('en-US', {month:'short',day:'numeric',year:'numeric'}) : '—';
const fmt = (v, d=2) => v == null ? '—' : Number(v).toFixed(d);
const roleTitles = { super_admin: 'System Administrator', staff: 'ICU Operations Manager', reception: 'Reception Staff', user: 'Clinical Viewer', patient: 'Patient' };

function Section({ title, subtitle, action, children }) {
  return <section className="workspace-panel"><div className="workspace-panel-head"><div><h3>{title}</h3><p>{subtitle}</p></div>{action}</div>{children}</section>;
}

export default function WorkspacePage({ apiFetch, apiBase, user }) {
  const [datasets, setDatasets] = useState([]);
  const [observations, setObservations] = useState({items:[],page:1,pages:1,total:0});
  const [runs, setRuns] = useState({items:[],page:1,pages:1,total:0});
  const [notifications, setNotifications] = useState({items:[],unread:0,total:0});
  const [reports, setReports] = useState([]);
  const [users, setUsers] = useState([]);
  const [audit, setAudit] = useState([]);
  const [page, setPage] = useState(1);
  const [runPage, setRunPage] = useState(1);
  const [minUtil, setMinUtil] = useState('');
  const [fromDate, setFromDate] = useState('');
  const [toDate, setToDate] = useState('');
  const [uploadFile, setUploadFile] = useState(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const [newUser, setNewUser] = useState({email:'',full_name:'',password:'',role:'staff'});
  const [editingRole, setEditingRole] = useState({userId:null, role:''});
  const [resettingPassword, setResettingPassword] = useState({userId:null,password:'',confirmPassword:''});

  const load = useCallback(async () => {
    setError('');
    try {
      const params = new URLSearchParams({page:String(page),page_size:'12'});
      if (minUtil !== '') params.set('min_utilization', String(Number(minUtil)/100));
      if (fromDate) params.set('from_date', fromDate);
      if (toDate) params.set('to_date', toDate);
      const [ds, obs, fr, ns, rs] = await Promise.all([
        apiFetch('/api/v1/datasets'), apiFetch(`/api/v1/observations?${params}`),
        apiFetch(`/api/v1/forecast/runs?page=${runPage}&page_size=8`),
        apiFetch('/api/v1/notifications?page=1&page_size=12'), apiFetch('/api/v1/reports?page=1&page_size=10')
      ]);
      for (const response of [ds,obs,fr,ns,rs]) if (!response.ok) { const b=await response.json().catch(()=>({})); throw new Error(b.detail || `Request failed (${response.status})`); }
      const [d,o,f,n,r] = await Promise.all([ds.json(),obs.json(),fr.json(),ns.json(),rs.json()]);
      setDatasets(d.items); setObservations(o); setRuns(f); setNotifications(n); setReports(r.items);
      if (user.role === 'super_admin') {
        const [u,a] = await Promise.all([apiFetch('/api/v1/admin/users'), apiFetch('/api/v1/admin/audit-logs')]);
        if (u.ok) setUsers((await u.json()).items);
        if (a.ok) setAudit((await a.json()).items);
      }
    } catch (e) { setError(e.message || 'Unable to load workspace data.'); }
  }, [apiFetch,page,runPage,minUtil,fromDate,toDate,user.role]);

  useEffect(() => { load(); }, [load]);

  useEffect(() => {
    const wsRoot = apiBase.replace(/^http/, 'ws');
    const socket = new WebSocket(`${wsRoot}/api/v1/ws/notifications`);
    socket.onmessage = (event) => {
      try { const packet = JSON.parse(event.data); if (packet.type === 'notification') { setNotifications(prev => ({...prev, items:[packet.data,...prev.items].slice(0,12), unread:prev.unread+1, total:prev.total+1})); } }
      catch { /* Ignore malformed notification payloads. */ }
    };
    return () => socket.close();
  }, [apiBase]);

  const runReport = async () => {
    setBusy(true); setError(''); setMessage('');
    try { const r=await apiFetch('/api/v1/reports',{method:'POST'}); const b=await r.json(); if(!r.ok) throw new Error(b.detail || 'Report request failed'); setMessage(`Report #${b.id} queued. It will appear below when ready.`); await load(); }
    catch(e){setError(e.message);} finally{setBusy(false);}
  };

  const upload = async (e) => {
    e.preventDefault(); if (!uploadFile) return;
    setBusy(true); setError(''); setMessage('');
    try { const form = new FormData(); form.append('file',uploadFile); const r=await apiFetch('/api/v1/datasets/upload',{method:'POST',body:form}); const b=await r.json(); if(!r.ok) throw new Error(b.detail || 'Upload failed'); setMessage(`Imported ${b.valid_rows.toLocaleString()} valid rows from ${b.filename}.`); setUploadFile(null); e.target.reset(); await load(); }
    catch(err){setError(err.message);} finally{setBusy(false);}
  };

  const markRead = async (id) => { await apiFetch(`/api/v1/notifications/${id}/read`,{method:'POST'}); await load(); };
  const createUser = async (e) => { e.preventDefault(); setBusy(true); setError(''); setMessage(''); try { const r=await apiFetch('/api/v1/admin/users',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(newUser)}); const b=await r.json(); if(!r.ok) throw new Error(b.detail || 'Could not create user'); setMessage(`Created ${roleTitles[b.role] || b.role} account: ${b.email}`); setNewUser({email:'',full_name:'',password:'',role:'staff'}); await load(); } catch(err){setError(err.message);} finally{setBusy(false);} };

  const updateUserRole = async (userId) => {
    if (editingRole.userId !== userId) return;
    setBusy(true); setError(''); setMessage('');
    try {
      const r = await apiFetch(`/api/v1/admin/users/${userId}/role`, {
        method: 'PATCH',
        headers: {'Content-Type':'application/json'},
        body: JSON.stringify({role: editingRole.role}),
      });
      const b = await r.json();
      if (!r.ok) throw new Error(b.detail || 'Could not update user role');
      setMessage(`Updated ${b.full_name || b.email} to ${roleTitles[b.role] || b.role}.`);
      setEditingRole({userId:null,role:''});
      await load();
    } catch (err) {
      setError(err.message || 'Could not update user role.');
    } finally {
      setBusy(false);
    }
  };

  const deleteUser = async (target) => {
    const confirmed = window.confirm(
      `Delete the account for ${target.full_name} (${target.email})? This removes their login, sessions, and notifications. Existing forecasts and reports are retained as historical records.`
    );
    if (!confirmed) return;

    setBusy(true); setError(''); setMessage('');
    try {
      const r = await apiFetch(`/api/v1/admin/users/${target.id}`, {method:'DELETE'});
      const b = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(b.detail || 'Could not delete account');
      setMessage(`Deleted ${target.full_name}'s account. Historical forecasts and reports were retained.`);
      if (editingRole.userId === target.id) setEditingRole({userId:null,role:''});
      if (resettingPassword.userId === target.id) setResettingPassword({userId:null,password:'',confirmPassword:''});
      await load();
    } catch (err) {
      setError(err.message || 'Could not delete account.');
    } finally {
      setBusy(false);
    }
  };

  const resetUserPassword = async (e, userId) => {
    e.preventDefault();
    if (resettingPassword.password !== resettingPassword.confirmPassword) {
      setError('The new password and confirmation do not match.');
      return;
    }
    setBusy(true); setError(''); setMessage('');
    try {
      const r = await apiFetch(`/api/v1/admin/users/${userId}/reset-password`, {
        method: 'POST',
        headers: {'Content-Type':'application/json'},
        body: JSON.stringify({new_password: resettingPassword.password}),
      });
      const b = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(b.detail || 'Could not reset password');
      setMessage(`Password reset for ${b.user?.full_name || 'the selected account'}. Share the new temporary password with that user through a secure channel.`);
      setResettingPassword({userId:null,password:'',confirmPassword:''});
      await load();
    } catch (err) {
      setError(err.message || 'Could not reset password.');
    } finally {
      setBusy(false);
    }
  };

  const isAdmin = user.role === 'super_admin';
  const roleLabel = isAdmin ? 'SYSTEM ADMINISTRATION' : 'ICU OPERATIONS MANAGEMENT';
  const pageDescription = isAdmin
    ? 'Govern user access, review audit history, and oversee approved source-data and reporting workflows.'
    : 'Maintain approved aggregate source data, review team forecast activity, and prepare operational reports.';

  return <div className="workspace-page">
    <div className="page-heading"><div><div className="eyebrow"><span className="eyebrow-line"/> {roleLabel}</div><h1>Data & <span>Operations</span></h1><p>{pageDescription}</p></div><button className="secondary-button" onClick={load}><RefreshCw size={15}/> Refresh workspace</button></div>
    <div className="workspace-stat-grid"><div><Database/><strong>{datasets.length}</strong><span>Registered datasets</span></div><div><Activity/><strong>{observations.total.toLocaleString()}</strong><span>Observations matching filters</span></div><div><FileClock/><strong>{runs.total}</strong><span>Saved forecast runs</span></div><div><Bell/><strong>{notifications.unread}</strong><span>Unread notifications</span></div></div>
    {message && <div className="workspace-message success" role="status"><Check size={16}/>{message}</div>}{error && <div className="workspace-message danger" role="alert">{error}</div>}
    <div className="workspace-two-col">
      <Section title="Source datasets" subtitle="Dataset records and observations are persisted in the relational database." action={<span className="workspace-pill">{datasets.length} SOURCES</span>}>
        <div className="workspace-table-wrap"><table className="workspace-table"><thead><tr><th>DATASET</th><th>STATE</th><th>ROWS</th><th>DATE RANGE</th></tr></thead><tbody>{datasets.map(d=><tr key={d.id}><td><b>{d.name}</b><small>{d.source}</small></td><td>{d.state}</td><td>{d.observation_count.toLocaleString()}</td><td>{dateLabel(d.start_date)} - {dateLabel(d.end_date)}</td></tr>)}</tbody></table></div>
        {(user.role === 'staff' || user.role === 'super_admin') && <form className="upload-row" onSubmit={upload}><label className="file-pick"><CloudUpload size={18}/><span>{uploadFile ? uploadFile.name : 'Choose a CSV file to import'}</span><input type="file" accept=".csv,text/csv" onChange={e=>setUploadFile(e.target.files?.[0] || null)}/></label><button className="workspace-action" disabled={!uploadFile || busy}>{busy?'Importing…':'Validate & import'}</button></form>}
        <p className="workspace-hint">Required columns: <code>state</code>, <code>date</code>, <code>adult_icu_bed_utilization</code>. Optional HHS feature columns are imported when present.</p>
      </Section>
      <Section title="Background report jobs" subtitle="Generate downloadable forecast-history exports asynchronously." action={<span className="workspace-pill">BACKGROUND TASK</span>}>
        <div className="report-action-row"><div><FileBarChart size={20}/><span>Forecast run history report<small>CSV · Generated on the server</small></span></div><button className="workspace-action" onClick={runReport} disabled={busy || user.role==='user'}>{busy?'Working…':'Generate report'}</button></div>
        <div className="job-list">{reports.map(r=><div className="job-item" key={r.id}><span className={`job-status ${r.status}`}>{r.status}</span><div><b>Report #{r.id}</b><small>{new Date(r.created_at).toLocaleString()}</small></div>{r.download_url && <a href={`${apiBase}${r.download_url}`} target="_blank" rel="noreferrer"><Download size={15}/> Download</a>}</div>)}{!reports.length && <p className="workspace-hint">No reports generated yet.</p>}</div>
        {user.role==='user' && <p className="workspace-hint">Report generation is reserved for ICU Operations Managers and System Administrators.</p>}
      </Section>
    </div>
    <div className="workspace-two-col">
      <Section title="Observation explorer" subtitle="Server-side date and utilization filtering with paginated results." action={<span className="workspace-pill">{observations.total.toLocaleString()} MATCHES</span>}>
        <div className="filter-row"><label>From<input type="date" value={fromDate} onChange={e=>{setPage(1);setFromDate(e.target.value)}}/></label><label>To<input type="date" value={toDate} onChange={e=>{setPage(1);setToDate(e.target.value)}}/></label><label>Min utilization %<input type="number" min="0" max="100" step="1" placeholder="Any" value={minUtil} onChange={e=>{setPage(1);setMinUtil(e.target.value)}}/></label><button className="filter-clear" onClick={()=>{setPage(1);setFromDate('');setToDate('');setMinUtil('')}}>Clear</button></div>
        <div className="workspace-table-wrap"><table className="workspace-table"><thead><tr><th>DATE</th><th>STATE</th><th>UTILIZATION</th><th>COVERAGE</th><th>STAFFED BEDS</th></tr></thead><tbody>{observations.items.map(o=><tr key={o.date}><td>{dateLabel(o.date)}</td><td>{o.state}</td><td><b>{fmt(o.utilization_pct,2)}%</b></td><td>{fmt(o.coverage,0)}</td><td>{o.staffed_beds?.toLocaleString() || '—'}</td></tr>)}</tbody></table></div>
        <div className="pagination-row"><span>Page {observations.page} of {observations.pages || 1}</span><div><button disabled={page<=1} onClick={()=>setPage(p=>p-1)}><ChevronLeft size={15}/></button><button disabled={page>=observations.pages} onClick={()=>setPage(p=>p+1)}><ChevronRight size={15}/></button></div></div>
      </Section>
      <Section title="Forecast history" subtitle="Records written by authenticated project users." action={<span className="workspace-pill">PAGINATED</span>}>
        <div className="workspace-table-wrap"><table className="workspace-table"><thead><tr><th>ORIGIN</th><th>TARGET</th><th>RIDGE</th><th>NAÏVE</th><th>CREATED BY</th></tr></thead><tbody>{runs.items.map(r=><tr key={r.id}><td>{dateLabel(r.origin_date)}</td><td>{dateLabel(r.target_date)}</td><td><b>{fmt(r.ridge_prediction_pct)}%</b></td><td>{fmt(r.naive_prediction_pct)}%</td><td>{r.created_by}</td></tr>)}</tbody></table></div>
        <div className="pagination-row"><span>{runs.total} saved runs · page {runs.page}/{runs.pages || 1}</span><div><button disabled={runPage<=1} onClick={()=>setRunPage(p=>p-1)}><ChevronLeft size={15}/></button><button disabled={runPage>=runs.pages} onClick={()=>setRunPage(p=>p+1)}><ChevronRight size={15}/></button></div></div>
      </Section>
    </div>
    <Section title="Notifications" subtitle="Live updates are delivered over WebSocket and persisted in the database." action={<span className="workspace-live"><Wifi size={13}/> LIVE CHANNEL</span>}>
      <div className="notification-list">{notifications.items.map(n=><article key={n.id} className={`notification-item ${n.is_read?'read':''}`}><span className={`notification-mark ${n.kind}`}><Bell size={16}/></span><div><b>{n.title}</b><p>{n.message}</p><small>{new Date(n.created_at).toLocaleString()}</small></div>{!n.is_read && <button onClick={()=>markRead(n.id)} aria-label="Mark notification as read"><Check size={16}/></button>}</article>)}{!notifications.items.length && <p className="workspace-hint">No notifications yet.</p>}</div>
    </Section>
    {user.role === 'super_admin' && <div className="workspace-two-col">
      <Section title="User & role administration" subtitle="Create accounts, manage roles, reset passwords, and remove access when needed." action={<span className="workspace-pill"><Shield size={13}/> SUPER ADMIN</span>}>
        <form className="admin-user-form" onSubmit={createUser}><input type="text" required placeholder="Full name" value={newUser.full_name} onChange={e=>setNewUser({...newUser,full_name:e.target.value})}/><input type="email" required placeholder="Email" value={newUser.email} onChange={e=>setNewUser({...newUser,email:e.target.value})}/><input type="password" minLength="10" required placeholder="Password (10+ characters)" value={newUser.password} onChange={e=>setNewUser({...newUser,password:e.target.value})}/><select value={newUser.role} onChange={e=>setNewUser({...newUser,role:e.target.value})}><option value="staff">ICU Operations Manager</option><option value="reception">Reception Staff</option><option value="user">Clinical Viewer</option><option value="super_admin">System Administrator</option></select><button className="workspace-action" disabled={busy}>Create account</button></form>
        <div className="workspace-table-wrap"><table className="workspace-table admin-users-table"><thead><tr><th>USER</th><th>EMAIL</th><th>ROLE</th><th>STATUS</th><th>ACTIONS</th></tr></thead><tbody>{users.map(u=><tr key={u.id}><td><b>{u.full_name}</b></td><td>{u.email}</td><td>
          {editingRole.userId === u.id ? <div className="admin-user-role-editor">
            <select className="admin-role-select" aria-label={`Role for ${u.full_name}`} value={editingRole.role} onChange={e=>setEditingRole({...editingRole,role:e.target.value})}>
              <option value="user">Clinical Viewer</option>
              <option value="staff">ICU Operations Manager</option>
              <option value="reception">Reception Staff</option>
              <option value="super_admin">System Administrator</option>
            </select>
            <button type="button" className="admin-role-save" disabled={busy || editingRole.role === u.role} onClick={()=>updateUserRole(u.id)}>Save</button>
            <button type="button" className="admin-role-cancel" disabled={busy} onClick={()=>setEditingRole({userId:null,role:''})}>Cancel</button>
          </div> : <span className="role-chip">{roleTitles[u.role] || u.role}</span>}
        </td><td>{u.is_active?'Active':'Disabled'}</td><td>
          {u.id === user.id ? <span className="workspace-hint">Current account</span> : <>
            <div className="admin-user-actions">
              <button type="button" className="admin-role-edit-button" disabled={busy} onClick={()=>setEditingRole({userId:u.id,role:u.role})}>Edit role</button>
              <button type="button" className="admin-user-reset-button" disabled={busy} onClick={()=>setResettingPassword({userId:u.id,password:'',confirmPassword:''})}><KeyRound size={12}/> Reset password</button>
              <button type="button" className="admin-user-delete-button" disabled={busy} onClick={()=>deleteUser(u)}><Trash2 size={12}/> Delete</button>
            </div>
            {resettingPassword.userId === u.id && <form className="admin-password-reset" onSubmit={e=>resetUserPassword(e,u.id)}>
              <input type="password" required minLength={10} maxLength={128} autoComplete="new-password" placeholder="New temporary password (10+)" value={resettingPassword.password} onChange={e=>setResettingPassword({...resettingPassword,password:e.target.value})}/>
              <input type="password" required minLength={10} maxLength={128} autoComplete="new-password" placeholder="Confirm temporary password" value={resettingPassword.confirmPassword} onChange={e=>setResettingPassword({...resettingPassword,confirmPassword:e.target.value})}/>
              <div className="admin-password-reset-actions">
                <button type="submit" className="admin-role-save" disabled={busy}>Set password</button>
                <button type="button" className="admin-role-cancel" disabled={busy} onClick={()=>setResettingPassword({userId:null,password:'',confirmPassword:''})}>Cancel</button>
              </div>
            </form>}
          </>}</td></tr>)}</tbody></table></div>
      </Section>
      <Section title="Audit trail" subtitle="Sensitive actions and administration events recorded by the API." action={<span className="workspace-pill">AUDIT LOG</span>}>
        <div className="audit-list">{audit.slice(0,12).map(a=><div key={a.id}><b>{a.action.replaceAll('_',' ')}</b><span>{a.entity_type} #{a.entity_id || '—'}</span><small>{new Date(a.created_at).toLocaleString()}</small></div>)}</div>
      </Section>
    </div>}
    <div className="workspace-disclaimer">Database records are historical research and demonstration records. They do not represent current hospital census or clinical operating decisions.</div>
  </div>;
}
