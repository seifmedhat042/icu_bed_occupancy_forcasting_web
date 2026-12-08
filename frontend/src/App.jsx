import React, { useEffect, useMemo, useState } from 'react';
import {
  Activity, ArrowDownRight, ArrowRight, ArrowUpRight, BarChart3, BedDouble,
  CalendarDays, CheckCircle2, ChevronDown, CircleHelp, Clock3, Database, Download,
  FileText, Gauge, HeartPulse, Info, LayoutDashboard, LineChart as LineIcon,
  Menu, Microscope, Play, RefreshCw, ShieldAlert, Sparkles, Target, TrendingUp,
  X, Zap, Bell, LogOut, SlidersHorizontal, Lightbulb, Check, AlertTriangle
} from 'lucide-react';
import LoginScreen from './LoginScreen.jsx';
import WorkspacePage from './WorkspacePage.jsx';
import { AppointmentsWorkspace, PatientPortal } from './HospitalPortal.jsx';
import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, ComposedChart, Legend,
  Line, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis
} from 'recharts';

const API = import.meta.env.VITE_API_URL || window.location.origin;
let refreshInFlight = null;
const apiFetch = async (path, options = {}) => {
  const request = () => fetch(`${API}${path}`, { ...options, credentials: 'include' });
  let response = await request();
  const isAuthRoute = path.startsWith('/api/v1/auth/login') || path.startsWith('/api/v1/auth/refresh');
  if (response.status === 401 && !isAuthRoute) {
    if (!refreshInFlight) {
      refreshInFlight = fetch(`${API}/api/v1/auth/refresh`, { method: 'POST', credentials: 'include' })
        .finally(() => { refreshInFlight = null; });
    }
    const renewed = await refreshInFlight;
    if (renewed.ok) response = await request();
  }
  return response;
};
const fmt = (value, digits = 1) => value == null || Number.isNaN(Number(value)) ? '—' : Number(value).toFixed(digits);
const comma = (value) => value == null ? '—' : Number(value).toLocaleString('en-US');
const prettyDate = (value) => value ? new Date(`${value}T00:00:00`).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' }) : '—';
const shortDate = (value) => value ? new Date(`${value}T00:00:00`).toLocaleDateString('en-US', { month: 'short', year: '2-digit' }) : '';

const navItems = [
  { id: 'dashboard', label: 'Overview', icon: LayoutDashboard },
  { id: 'forecast', label: 'Forecast lab', icon: Sparkles },
  { id: 'alerts', label: 'Early warning & alerts', icon: ShieldAlert },
  { id: 'scenarios', label: 'What-if simulator', icon: SlidersHorizontal },
  { id: 'insights', label: 'Smart recommendations', icon: Lightbulb },
  { id: 'evaluation', label: 'Model evaluation', icon: BarChart3 },
  { id: 'project', label: 'Model & methodology', icon: FileText },
  { id: 'appointments', label: 'Patient appointments', icon: CalendarDays, roles: ['super_admin', 'staff'] },
  { id: 'workspace', label: 'Data & operations', icon: Database, roles: ['super_admin', 'staff'] },
];

const ROLE_PRESENTATION = {
  super_admin: {
    label: 'System Administrator',
    shortLabel: 'SYSTEM ADMIN',
    summary: 'Manages accounts, access roles, approved data imports and audit history.',
  },
  staff: {
    label: 'ICU Operations Manager',
    shortLabel: 'ICU OPERATIONS',
    summary: 'Reviews capacity trends, runs forecasts, imports approved datasets and prepares reports.',
  },
  user: {
    label: 'Clinical Viewer',
    shortLabel: 'CLINICAL VIEWER',
    summary: 'Views aggregate trends and model evidence, and runs personal planning simulations.',
  },
};

function MetricCard({ label, value, suffix, detail, icon: Icon, tone = 'cyan', trend }) {
  return (
    <section className={`metric-card tone-${tone}`}>
      <div className="metric-top">
        <span className="metric-label">{label}</span>
        <span className="metric-icon"><Icon size={17} strokeWidth={1.8} /></span>
      </div>
      <div className="metric-value">{value}<small>{suffix}</small></div>
      <div className="metric-bottom">
        <span>{detail}</span>
        {trend && <span className="metric-trend">{trend}</span>}
      </div>
    </section>
  );
}

function Panel({ title, subtitle, action, children, className = '' }) {
  return (
    <section className={`panel ${className}`}>
      <div className="panel-head">
        <div><h3>{title}</h3>{subtitle && <p>{subtitle}</p>}</div>
        {action}
      </div>
      {children}
    </section>
  );
}

function ChartTooltip({ active, payload, label, suffix = '%' }) {
  if (!active || !payload?.length) return null;
  return (
    <div className="chart-tooltip">
      <strong>{label ? prettyDate(label) : ''}</strong>
      {payload.map((item) => (
        <div key={item.dataKey} className="tooltip-row">
          <span className="tooltip-dot" style={{ background: item.color }} />
          <span>{item.name}</span>
          <b>{fmt(item.value, 2)}{suffix}</b>
        </div>
      ))}
    </div>
  );
}

function EmptyPanel({ message }) {
  return <div className="empty-panel"><Activity size={22} /><span>{message}</span></div>;
}

function addDaysISO(days) {
  const date = new Date();
  date.setDate(date.getDate() + days);
  return date.getFullYear() + '-' + String(date.getMonth() + 1).padStart(2, '0') + '-' + String(date.getDate()).padStart(2, '0');
}

function loadPreviewAppointments() {
  try {
    const saved = window.localStorage.getItem('carepoint-preview-appointments');
    if (saved !== null) return JSON.parse(saved);
  } catch { /* Fall back to the demo schedule. */ }
  return [
    { id: 'APT-CP-1042', patient_id: 'patient-demo-001', patient_name: 'Mariam Adel', patient_email: 'mariam.adel@example.com', patient_phone: '+20 100 555 0148', department: 'Cardiology', doctor: 'Dr. Nour Hassan', appointment_type: 'In-person consultation', appointment_date: addDaysISO(2), appointment_time: '10:00 AM', reason: 'Routine heart check-up', status: 'Confirmed', created_at: new Date().toISOString() },
    { id: 'APT-CP-1043', patient_id: 'patient-demo-001', patient_name: 'Mariam Adel', patient_email: 'mariam.adel@example.com', patient_phone: '+20 100 555 0148', department: 'Dermatology', doctor: 'Dr. Jana Mostafa', appointment_type: 'Follow-up visit', appointment_date: addDaysISO(7), appointment_time: '12:30 PM', reason: 'Skin consultation', status: 'Pending', created_at: new Date().toISOString() },
    { id: 'APT-CP-1044', patient_id: 'patient-demo-002', patient_name: 'Omar Khaled', patient_email: 'omar.khaled@example.com', patient_phone: '+20 101 555 0172', department: 'Orthopedics', doctor: 'Dr. Youssef Kamal', appointment_type: 'Diagnostic consultation', appointment_date: addDaysISO(1), appointment_time: '11:00 AM', reason: 'Knee pain', status: 'Pending', created_at: new Date().toISOString() },
    { id: 'APT-CP-1045', patient_id: 'patient-demo-003', patient_name: 'Salma Nader', patient_email: 'salma.nader@example.com', patient_phone: '+20 102 555 0126', department: 'Internal Medicine', doctor: 'Dr. Salma Youssef', appointment_type: 'In-person consultation', appointment_date: addDaysISO(-4), appointment_time: '09:30 AM', reason: 'General check-up', status: 'Completed', created_at: new Date().toISOString() },
  ];
}

function loadPatientProfile() {
  try {
    const saved = window.localStorage.getItem('carepoint-patient-profile');
    return saved ? JSON.parse(saved) : null;
  } catch { return null; }
}

function App() {
  const [data, setData] = useState(null);
  const [authUser, setAuthUser] = useState(null);
  const [patientProfile, setPatientProfile] = useState(loadPatientProfile);
  const [appointments, setAppointments] = useState(loadPreviewAppointments);
  const [authChecking, setAuthChecking] = useState(true);
  const [history, setHistory] = useState([]);
  const [page, setPage] = useState('dashboard');
  const [loading, setLoading] = useState(true);
  const [apiError, setApiError] = useState('');
  const [forecastDate, setForecastDate] = useState('');
  const [forecast, setForecast] = useState(null);
  const [forecastBusy, setForecastBusy] = useState(false);
  const [forecastError, setForecastError] = useState('');
  const [range, setRange] = useState('all');
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const saveAppointments = (nextAppointments) => {
    setAppointments(nextAppointments);
    try { window.localStorage.setItem('carepoint-preview-appointments', JSON.stringify(nextAppointments)); } catch { /* Session-only preview fallback. */ }
  };

  const startPatientPreview = () => {
    const profile = patientProfile || {
      id: 'patient-demo-001',
      full_name: 'Mariam Adel',
      email: 'mariam.adel@example.com',
      phone: '+20 100 555 0148',
      date_of_birth: '1998-04-12',
      emergency_contact: '',
    };
    setPatientProfile(profile);
    try {
      window.localStorage.setItem('carepoint-patient-profile', JSON.stringify(profile));
      window.localStorage.setItem('icu-insight-patient-session', JSON.stringify({ id: profile.id, role: 'patient' }));
    } catch { /* The patient portal still works for this session. */ }
    setAuthUser({ ...profile, role: 'patient' });
    setData(null);
    setLoading(false);
  };

  const savePatientProfile = (profile) => {
    setPatientProfile(profile);
    setAuthUser({ ...profile, role: 'patient' });
    try { window.localStorage.setItem('carepoint-patient-profile', JSON.stringify(profile)); } catch { /* Session-only preview fallback. */ }
    saveAppointments(appointments.map(item => item.patient_id === profile.id ? { ...item, patient_name: profile.full_name, patient_email: profile.email, patient_phone: profile.phone } : item));
  };

  const [theme, setTheme] = useState(() => {
    try {
      return window.localStorage.getItem('icu-insight-theme') === 'pink' ? 'pink' : 'classic';
    } catch {
      return 'classic';
    }
  });

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    try {
      window.localStorage.setItem('icu-insight-theme', theme);
    } catch {
      // The theme still works for this session when storage is unavailable.
    }
  }, [theme]);

  const toggleTheme = () => {
    setTheme(current => current === 'pink' ? 'classic' : 'pink');
  };

  const loadData = async () => {
    setLoading(true);
    setApiError('');
    try {
      const [dashboardResponse, historyResponse, latestResponse] = await Promise.all([
        apiFetch('/api/v1/dashboard'),
        apiFetch('/api/v1/forecast/runs?page=1&page_size=8'),
        apiFetch('/api/v1/forecast/latest'),
      ]);
      if (!dashboardResponse.ok) throw new Error(`Dashboard API returned ${dashboardResponse.status}`);
      const dashboard = await dashboardResponse.json();
      setData(dashboard);
      const historyBody = historyResponse.ok ? await historyResponse.json() : { items: [] };
      setHistory(historyBody.items || []);
      const latest = latestResponse.ok ? await latestResponse.json() : null;
      if (latest) {
        setForecast(latest);
        setForecastDate(latest.origin_date);
      } else {
        setForecastDate(dashboard.overview.last_observation_date);
      }
    } catch (error) {
      setApiError(error.message || 'Unable to connect to the backend.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    try {
      const patientSession = window.localStorage.getItem('icu-insight-patient-session');
      if (patientSession) {
        const profile = loadPatientProfile();
        if (profile) {
          setPatientProfile(profile);
          setAuthUser({ ...profile, role: 'patient' });
          setLoading(false);
          setAuthChecking(false);
          return () => {};
        }
        window.localStorage.removeItem('icu-insight-patient-session');
      }
    } catch { /* Continue to the regular server-authenticated session. */ }
    let active = true;
    apiFetch('/api/v1/auth/me').then(async response => {
      if (!response.ok) return null;
      const body = await response.json();
      return body.user;
    }).then(async user => {
      if (!active) return;
      if (user) { setAuthUser(user); await loadData(); }
      else setLoading(false);
    }).catch(() => setLoading(false)).finally(() => { if (active) setAuthChecking(false); });
    return () => { active = false; };
  }, []);

  const filteredHistory = useMemo(() => {
    if (!data?.history?.length) return [];
    const days = range === '90d' ? 90 : range === '180d' ? 180 : null;
    if (!days) return data.history;
    const last = new Date(`${data.overview.last_observation_date}T00:00:00`);
    const cutoff = new Date(last.getTime() - days * 86400000);
    return data.history.filter((item) => new Date(`${item.date}T00:00:00`) >= cutoff);
  }, [data, range]);

  const runForecast = async (event) => {
    event?.preventDefault();
    if (!forecastDate) return;
    setForecastBusy(true);
    setForecastError('');
    try {
      const response = await apiFetch('/api/v1/forecast', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ origin_date: forecastDate }),
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail || `Forecast API returned ${response.status}`);
      setForecast(body);
      const historyResponse = await apiFetch('/api/v1/forecast/runs?page=1&page_size=8');
      if (historyResponse.ok) setHistory((await historyResponse.json()).items || []);
    } catch (error) {
      setForecastError(error.message || 'Forecast could not be generated.');
    } finally {
      setForecastBusy(false);
    }
  };

  const visibleNavItems = navItems.filter((item) => !item.roles || item.roles.includes(authUser?.role));
  const roleInfo = ROLE_PRESENTATION[authUser?.role] || ROLE_PRESENTATION.user;
  const goTo = (id) => { if (!visibleNavItems.some((item) => item.id === id)) return; setPage(id); setSidebarOpen(false); };
  const signOut = async () => {
    if (authUser?.role === 'patient') {
      try { window.localStorage.removeItem('icu-insight-patient-session'); } catch { /* Ignore storage errors. */ }
      setAuthUser(null); setLoading(false); setPage('dashboard');
      return;
    }
    try { await apiFetch('/api/v1/auth/logout', { method: 'POST' }); }
    finally { setAuthUser(null); setData(null); setHistory([]); setLoading(false); setPage('dashboard'); }
  };

  if (authChecking) { return <div className="loading-screen"><div className="loader-mark"><Activity size={28} /></div><div className="loading-title">Checking secure session…</div></div>; }
  if (!authUser) { return <LoginScreen apiFetch={apiFetch} onSuccess={user => { setAuthUser(user); loadData(); }} onPatientAccess={startPatientPreview} theme={theme} onToggleTheme={toggleTheme} />; }
  if (authUser.role === 'patient') {
    return <PatientPortal patient={patientProfile || authUser} appointments={appointments} onAppointmentsChange={saveAppointments} onProfileChange={savePatientProfile} onSignOut={signOut} theme={theme} onToggleTheme={toggleTheme} />;
  }
  if (loading) {
    return <div className="loading-screen"><div className="loader-mark"><Activity size={28} /></div><div className="loading-title">ICU Capacity Intelligence</div><div className="loading-sub">Loading the Texas historical series and trained model…</div><div className="loading-track"><span /></div></div>;
  }

  if (apiError || !data) {
    return <div className="error-screen"><div className="error-card"><div className="error-icon"><Database size={25} /></div><h1>Backend connection unavailable</h1><p>{apiError || 'The dashboard data could not be loaded.'}</p><p className="muted">Start the FastAPI service, then refresh this page.</p><button className="primary-button" onClick={loadData}><RefreshCw size={16} /> Try again</button><code>uvicorn backend.main:app --reload</code></div></div>;
  }

  const overview = data.overview;
  const metrics = data.metrics;
  const latestDataPoint = data.history[data.history.length - 1];
  const menuIcon = page === 'dashboard' ? LayoutDashboard : page === 'forecast' ? Sparkles : page === 'alerts' ? ShieldAlert : page === 'scenarios' ? SlidersHorizontal : page === 'insights' ? Lightbulb : page === 'evaluation' ? BarChart3 : page === 'appointments' ? CalendarDays : page === 'workspace' ? Database : FileText;
  const PageIcon = menuIcon;

  return (
    <div className="app-shell">
      <div className="pink-background-decorations" aria-hidden="true">
        <span className="pink-decor pink-decor-1">🎀</span>
        <span className="pink-decor pink-decor-2">🦆</span>
        <span className="pink-decor pink-decor-3">🎀</span>
        <span className="pink-decor pink-decor-4">🦆</span>
        <span className="pink-decor pink-decor-5">🎀</span>
        <span className="pink-decor pink-decor-6">🦆</span>
        <span className="pink-decor pink-decor-7">♡</span>
      </div>
      {sidebarOpen && <button className="mobile-scrim" aria-label="Close navigation" onClick={() => setSidebarOpen(false)} />}
      <aside className={`sidebar ${sidebarOpen ? 'sidebar-open' : ''}`}>
        <div className="brand-lockup">
          <div className="brand-symbol"><Activity size={22} strokeWidth={2.4} /></div>
          <div><div className="brand-title">ICU<span>/</span>INSIGHT</div><div className="brand-subtitle">CAPACITY INTELLIGENCE</div></div>
          <button className="sidebar-close" onClick={() => setSidebarOpen(false)}><X size={18} /></button>
        </div>
        <div className="workspace-label">WORKSPACE</div>
        <div className="nav-stack">
          {visibleNavItems.map((item) => {
            const Icon = item.icon;
            return <button key={item.id} className={`nav-item ${page === item.id ? 'active' : ''}`} onClick={() => goTo(item.id)}><Icon size={18} /><span>{item.label}</span>{page === item.id && <span className="nav-active-dot" />}</button>;
          })}
        </div>
        <div className="sidebar-spacer" />
        <div className="sidebar-data-card">
          <div className="data-card-icon"><Database size={17} /></div>
          <div className="data-card-title">Historical dataset</div>
          <div className="data-card-text">Texas · {comma(overview.texas_observations)} daily observations</div>
          <div className="data-card-date">Through {prettyDate(overview.last_observation_date)}</div>
        </div>
        <div className="sidebar-account-panel">
          <div className="sidebar-account-avatar">{authUser.full_name?.slice(0, 1) || 'U'}</div>
          <div className="sidebar-account-meta"><strong>{authUser.full_name || 'Signed-in user'}</strong><small title={roleInfo.summary}>{roleInfo.label}</small></div>
          <button className="sidebar-signout" onClick={signOut} title="Sign out of ICU Insight"><LogOut size={15} /><span>Sign out</span></button>
        </div>
        <div className="sidebar-footer"><span className="status-dot" /> LOCAL RESEARCH BUILD <span className="version-tag">v1.0</span></div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <button className="mobile-menu" onClick={() => setSidebarOpen(true)}><Menu size={20} /></button>
          <div className="breadcrumb"><span>Workspace</span><i>/</i><b>{visibleNavItems.find((item) => item.id === page)?.label || 'Overview'}</b></div>
          <div className="topbar-right"><div className="state-pill"><span className="state-dot" /> TEXAS <span className="pill-divider" /> US</div><div className="data-status"><span className="status-dot" /> ARCHIVED DATA</div><button type="button" className="theme-toggle" onClick={toggleTheme} aria-pressed={theme === 'pink'} title={theme === 'pink' ? 'Switch to classic theme' : 'Switch to pink theme'}>{theme === 'pink' ? '🌙 Classic' : '🎀 Pink theme'}</button><div className="account-chip"><span>{authUser.full_name?.slice(0,1) || 'U'}</span><div><b>{authUser.full_name}</b><small>{roleInfo.shortLabel}</small></div></div><button className="logout-button" title="Sign out" aria-label="Sign out" onClick={signOut}><LogOut size={15}/><span>Sign out</span></button></div>
        </header>

        <div className="page-content">
          {page === 'dashboard' && <DashboardPage data={data} metrics={metrics} history={filteredHistory} range={range} setRange={setRange} onOpenForecast={() => goTo('forecast')} />}
          {page === 'forecast' && <ForecastPage data={data} forecastDate={forecastDate} setForecastDate={setForecastDate} forecast={forecast} forecastBusy={forecastBusy} forecastError={forecastError} runForecast={runForecast} history={history} />}
          {page === 'alerts' && <AlertsPage apiFetch={apiFetch} user={authUser} />}
          {page === 'scenarios' && <ScenarioPage apiFetch={apiFetch} originDate={forecastDate || overview.last_observation_date} />}
          {page === 'insights' && <InsightsPage apiFetch={apiFetch} />}
          {page === 'evaluation' && <EvaluationPage data={data} metrics={metrics} />}
          {page === 'project' && <ProjectPage data={data} />}
          {page === 'appointments' && visibleNavItems.some((item) => item.id === 'appointments') && <AppointmentsWorkspace appointments={appointments} onAppointmentsChange={saveAppointments} />}
          {page === 'workspace' && visibleNavItems.some((item) => item.id === 'workspace') && <WorkspacePage apiFetch={apiFetch} apiBase={API} user={authUser} />}
          <footer className="page-footer"><span>ICU CAPACITY INTELLIGENCE <b>•</b> ACADEMIC ML PROJECT</span><span>Historical HHS state-level series · Texas (TX)</span></footer>
        </div>
      </main>
    </div>
  );
}

function DashboardPage({ data, metrics, history, range, setRange, onOpenForecast }) {
  const { overview, cv, test_predictions, validation_benchmark } = data;
  const ridgeGap = metrics.ml_minus_naive_mae_pp;
  const modelChart = validation_benchmark.map((item) => ({ ...item, label: item.is_reference ? 'Naïve reference' : item.model.replace('HistGradientBoosting', 'Hist. Gradient Boosting').replace('Random Forest', 'Random Forest') }));
  const targetChart = test_predictions.filter((_, index) => index % 2 === 0);
  return <>
    <div className="page-heading">
      <div><div className="eyebrow"><span className="eyebrow-line" /> HISTORICAL FORECASTING WORKSPACE</div><h1>ICU Capacity <span>Intelligence</span></h1><p>Understand utilization trends. Explore a seven-day forecast. Make the model's performance transparent.</p></div>
      <button className="primary-button heading-action" onClick={onOpenForecast}><Sparkles size={16} /> Open forecast lab <ArrowRight size={15} /></button>
    </div>

    <div className="archive-banner"><div className="archive-icon"><Info size={18} /></div><div><strong>Historical dataset — not live hospital status</strong><span>The Texas source series ends on {prettyDate(overview.last_observation_date)}. The interface replays out-of-sample forecasts and can project from the last archived observation.</span></div><span className="archive-chip">ARCHIVE</span></div>

    <div className="metric-grid">
      <MetricCard label="Texas observations" value={comma(overview.texas_observations)} detail={`${prettyDate(overview.start_date)} — ${prettyDate(overview.last_observation_date)}`} icon={Database} tone="cyan" />
      <MetricCard label="Forecast horizon" value={overview.forecast_horizon_days} suffix=" days" detail="Forecast origin t → target t + 7" icon={CalendarDays} tone="violet" />
      <MetricCard label="Ridge test MAE" value={fmt(metrics.mae_pp, 2)} suffix=" pp" detail="Mean absolute error on held-out test" icon={Target} tone="blue" />
      <MetricCard label="Naïve test MAE" value={fmt(metrics.naive_reference_mae_pp, 2)} suffix=" pp" detail="Last observed utilization at origin" icon={Gauge} tone="amber" />
    </div>

    <div className="content-grid two-one">
      <Panel title="Adult ICU utilization" subtitle="Texas daily series · measured utilization (%)" action={<div className="panel-actions"><div className="segmented-control"><button className={range === '90d' ? 'selected' : ''} onClick={() => setRange('90d')}>90D</button><button className={range === '180d' ? 'selected' : ''} onClick={() => setRange('180d')}>180D</button><button className={range === 'all' ? 'selected' : ''} onClick={() => setRange('all')}>All</button></div><a className="export-mini" href={`${API}/api/v1/exports/texas-history.csv`} title="Download Texas source series"><Download size={13} /></a></div>}>
        <div className="chart-legend"><span><i className="legend-line cyan" /> Utilization</span><span><i className="legend-line dashed" /> Example 85% threshold</span></div>
        <div className="chart-wrap large-chart"><ResponsiveContainer width="100%" height="100%"><AreaChart data={history} margin={{ top: 12, right: 12, left: -12, bottom: 0 }}><defs><linearGradient id="utilFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="var(--chart-primary)" stopOpacity={0.28} /><stop offset="95%" stopColor="var(--chart-primary)" stopOpacity={0.015} /></linearGradient></defs><CartesianGrid stroke="var(--chart-grid)" strokeOpacity={0.055} vertical={false} /><XAxis dataKey="date" tickFormatter={shortDate} minTickGap={45} axisLine={false} tickLine={false} tick={{ fill: 'var(--chart-axis-text)', fontSize: 11 }} /><YAxis domain={['auto', 'auto']} tickFormatter={(v) => `${v}%`} axisLine={false} tickLine={false} tick={{ fill: 'var(--chart-axis-text)', fontSize: 11 }} /><Tooltip content={<ChartTooltip />} /><ReferenceLine y={85} stroke="var(--chart-threshold)" strokeDasharray="5 5" strokeOpacity={0.9} /><Area type="monotone" dataKey="utilization_pct" name="Utilization" stroke="var(--chart-primary)" strokeWidth={2.3} fill="url(#utilFill)" activeDot={{ r: 4, stroke: 'var(--chart-dot-stroke)', strokeWidth: 2 }} /></AreaChart></ResponsiveContainer></div>
        <div className="chart-footnote"><span><span className="mini-dot cyan-dot" /> {comma(history.length)} daily points in view</span><span>Source: HHS corrected state timeseries</span></div>
      </Panel>
      <Panel title="Reporting coverage" subtitle="Hospitals contributing to the utilization measure">
        <div className="coverage-summary"><div><strong>{fmt(latestCoverage(history), 0)}</strong><span>reporting hospitals at latest point</span></div><div className="coverage-tag">DATA QUALITY</div></div>
        <div className="chart-wrap coverage-chart"><ResponsiveContainer width="100%" height="100%"><AreaChart data={history} margin={{ top: 8, right: 2, left: -18, bottom: 0 }}><defs><linearGradient id="coverageFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="var(--chart-secondary)" stopOpacity={0.28} /><stop offset="100%" stopColor="var(--chart-secondary)" stopOpacity={0.01} /></linearGradient></defs><CartesianGrid stroke="var(--chart-grid)" strokeOpacity={0.055} vertical={false} /><XAxis dataKey="date" tickFormatter={shortDate} minTickGap={35} axisLine={false} tickLine={false} tick={{ fill: 'var(--chart-axis-text)', fontSize: 10 }} /><YAxis axisLine={false} tickLine={false} tick={{ fill: 'var(--chart-axis-text)', fontSize: 10 }} /><Tooltip content={<ChartTooltip suffix=" hospitals" />} /><Area type="monotone" dataKey="coverage" name="Reporting hospitals" stroke="var(--chart-secondary)" strokeWidth={2} fill="url(#coverageFill)" connectNulls /></AreaChart></ResponsiveContainer></div>
        <div className="insight-note"><Info size={14} /><span>Coverage shifts can change the aggregate series even when underlying demand is similar.</span></div>
      </Panel>
    </div>

    <div className="content-grid two-one">
      <Panel title="Held-out test: actual vs forecast" subtitle="Out-of-sample target dates · Jul 2023 to Apr 2024" action={<span className="panel-chip">274 TEST SAMPLES</span>}>
        <div className="chart-legend"><span><i className="legend-line cyan" /> Actual</span><span><i className="legend-line violet" /> Ridge</span><span><i className="legend-line amber" /> Naïve</span></div>
        <div className="chart-wrap test-chart"><ResponsiveContainer width="100%" height="100%"><ComposedChart data={targetChart} margin={{ top: 8, right: 10, left: -12, bottom: 0 }}><CartesianGrid stroke="var(--chart-grid)" strokeOpacity={0.055} vertical={false} /><XAxis dataKey="target_date" tickFormatter={shortDate} minTickGap={40} axisLine={false} tickLine={false} tick={{ fill: 'var(--chart-axis-text)', fontSize: 10 }} /><YAxis domain={['auto', 'auto']} tickFormatter={(v) => `${v}%`} axisLine={false} tickLine={false} tick={{ fill: 'var(--chart-axis-text)', fontSize: 10 }} /><Tooltip content={<ChartTooltip />} /><Line type="monotone" dataKey="actual_pct" name="Actual" stroke="var(--chart-primary)" strokeWidth={2.1} dot={false} /><Line type="monotone" dataKey="ridge_pct" name="Ridge" stroke="var(--chart-secondary)" strokeWidth={1.8} strokeDasharray="5 4" dot={false} /><Line type="monotone" dataKey="naive_pct" name="Naïve" stroke="var(--chart-tertiary)" strokeWidth={1.6} strokeDasharray="3 5" dot={false} /></ComposedChart></ResponsiveContainer></div>
        <div className="chart-footnote"><span>Dates shown are target dates (origin + 7 days).</span><span>Lower error is better.</span></div>
      </Panel>
      <Panel title="Validation benchmark" subtitle="Five-fold expanding time-series CV · MAE (pp)">
        <div className="benchmark-chart"><ResponsiveContainer width="100%" height="100%"><BarChart data={modelChart} layout="vertical" margin={{ top: 4, right: 18, left: 6, bottom: 4 }}><CartesianGrid stroke="var(--chart-grid)" strokeOpacity={0.055} horizontal={false} /><XAxis type="number" tick={{ fill: 'var(--chart-axis-text)', fontSize: 10 }} axisLine={false} tickLine={false} /><YAxis dataKey="label" type="category" width={118} tick={{ fill: 'var(--chart-axis-text-strong)', fontSize: 10 }} axisLine={false} tickLine={false} /><Tooltip formatter={(value) => [`${fmt(value, 3)} pp`, 'CV MAE']} contentStyle={{ background: 'var(--chart-tooltip-bg)', border: '1px solid var(--chart-tooltip-border)', borderRadius: 10, color: 'var(--chart-tooltip-text)' }} /><Bar dataKey="cv_mae_pp" name="CV MAE" radius={[0, 6, 6, 0]} barSize={17} fill="var(--chart-primary)" /></BarChart></ResponsiveContainer></div>
        <div className="result-callout"><div className="result-callout-icon"><ArrowDownRight size={16} /></div><div><strong>Naïve reference leads</strong><span>It has a lower CV MAE than the selected ML candidate by {fmt(cv.ridge_mae_pp - cv.naive_mae_pp, 3)} percentage points.</span></div></div>
      </Panel>
    </div>

    <div className="bottom-cta"><div className="cta-orb"><Sparkles size={21} /></div><div><strong>Explore a forecast from the archived series</strong><span>Choose an out-of-sample date and compare Ridge with the last-value baseline.</span></div><button className="secondary-button" onClick={onOpenForecast}>Launch forecast lab <ArrowRight size={15} /></button></div>
  </>;
}

function latestCoverage(history) {
  for (let i = history.length - 1; i >= 0; i--) if (history[i].coverage != null) return history[i].coverage;
  return null;
}

function ForecastPage({ data, forecastDate, setForecastDate, forecast, forecastBusy, forecastError, runForecast, history }) {
  const { overview } = data;
  return <>
    <div className="page-heading">
      <div><div className="eyebrow"><span className="eyebrow-line" /> INTERACTIVE MODEL EXPERIENCE</div><h1>Forecast <span>lab</span></h1><p>Replay the trained Ridge model at a selected Texas forecast origin and compare it with a simple last-value reference.</p></div>
      <div className="lab-model-badge"><span className="status-dot" /> RIDGE PIPELINE LOADED</div>
    </div>

    <div className="archive-banner"><div className="archive-icon"><ShieldAlert size={18} /></div><div><strong>Historical replay only</strong><span>Origins are restricted to the held-out test period and final archived date. The final projection has no observed +7-day target in this dataset.</span></div><span className="archive-chip">NO LIVE FEED</span></div>

    <div className="forecast-layout">
      <div className="forecast-main">
        <Panel title="Build a 7-day forecast" subtitle="Select a date with available Texas source observations" className="forecast-form-panel">
          <form onSubmit={runForecast} className="forecast-form">
            <div className="form-field"><label htmlFor="origin-date">FORECAST ORIGIN DATE</label><div className="date-input-wrap"><CalendarDays size={17} /><input id="origin-date" type="date" min={overview.test_start_date} max={overview.last_observation_date} value={forecastDate} onChange={(e) => setForecastDate(e.target.value)} required /></div><small>Allowed: {prettyDate(overview.test_start_date)} – {prettyDate(overview.last_observation_date)}</small></div>
            <div className="forecast-arrow"><ArrowRight size={20} /><span>+7 days</span></div>
            <div className="target-date-card"><span>TARGET DATE</span><strong>{forecastDate ? prettyDate(addDays(forecastDate, 7)) : 'Choose a date'}</strong><small>Adult ICU utilization</small></div>
            <button className="primary-button run-button" disabled={forecastBusy || !forecastDate} type="submit">{forecastBusy ? <><RefreshCw size={16} className="spin" /> Running model…</> : <><Play size={16} fill="currentColor" /> Generate forecast</>}</button>
          </form>
          {forecastError && <div className="form-error"><Info size={15} /> {forecastError}</div>}
        </Panel>

        {forecast && <>
          <div className="forecast-result-head"><div><div className="eyebrow"><span className="eyebrow-line" /> FORECAST RESULT</div><h2>{forecast.is_historical_replay ? 'Backtest replay' : 'Latest archive projection'}</h2><p>Origin {prettyDate(forecast.origin_date)} · Target {prettyDate(forecast.target_date)}</p></div><span className={`pressure-badge ${pressureClass(forecast.prediction)}`}>{forecast.planning_band}</span></div>
          <div className="forecast-value-grid">
            <div className="forecast-value-card primary-forecast"><div className="forecast-card-label"><span className="forecast-mark ridge-mark" /> RIDGE PREDICTION</div><div className="forecast-big-value">{fmt(forecast.prediction_pct, 2)}<small>%</small></div><div className="forecast-card-foot">Selected ML model · +{forecast.horizon_days} days</div><div className="forecast-glow" /></div>
            <div className="forecast-value-card"><div className="forecast-card-label"><span className="forecast-mark naive-mark" /> NAÏVE REFERENCE</div><div className="forecast-big-value">{fmt(forecast.naive_prediction_pct, 2)}<small>%</small></div><div className="forecast-card-foot">Latest observed utilization at origin</div></div>
            <div className="forecast-value-card"><div className="forecast-card-label"><span className="forecast-mark actual-mark" /> ACTUAL TARGET</div><div className="forecast-big-value">{forecast.actual_pct == null ? '—' : fmt(forecast.actual_pct, 2)}<small>{forecast.actual_pct == null ? '' : '%'}</small></div><div className="forecast-card-foot">{forecast.actual_pct == null ? 'Not present in archived source' : `Ridge absolute error: ${fmt(forecast.absolute_error_pp, 2)} pp`}</div></div>
          </div>

          <Panel title="Forecast snapshot" subtitle="Model output alongside origin-time context" className="snapshot-panel">
            <div className="snapshot-grid">
              <div className="snapshot-item"><span>Origin utilization</span><strong>{fmt(forecast.origin_utilization_pct, 2)}%</strong></div>
              <div className="snapshot-item"><span>Staffed ICU beds at origin</span><strong>{comma(forecast.staffed_beds_at_origin)}</strong></div>
              <div className="snapshot-item"><span>Illustrative occupied beds</span><strong>{fmt(forecast.illustrative_occupied_beds, 0)}</strong><small>Assumes staffed capacity stays unchanged</small></div>
              <div className="snapshot-item"><span>Reporting hospital coverage</span><strong>{comma(forecast.coverage_hospitals)}</strong></div>
            </div>
            <div className={`forecast-note ${forecast.is_historical_replay ? 'note-history' : 'note-projection'}`}><Info size={16} /><span>{forecast.note} {forecast.clinical_warning}</span></div>
          </Panel>
        </>}
      </div>

      <aside className="forecast-side">
        <Panel title="How to read this" subtitle="Forecast interpretation">
          <div className="read-step"><div className="step-number">01</div><div><strong>Forecast origin</strong><span>Every input is drawn from the selected date or earlier. The target is exactly seven days ahead.</span></div></div>
          <div className="read-step"><div className="step-number">02</div><div><strong>Ridge regression</strong><span>The saved preprocessing pipeline and trained Ridge model produce the ML estimate.</span></div></div>
          <div className="read-step"><div className="step-number">03</div><div><strong>Naïve benchmark</strong><span>Uses the latest known utilization at origin t. It is a meaningful baseline for the +7-day horizon.</span></div></div>
          <div className="read-step"><div className="step-number">04</div><div><strong>Planning band</strong><span>85%, 90% and 95% are illustrative thresholds from the research guide, not validated clinical alerts.</span></div></div>
        </Panel>
        <Panel title="Recent runs" subtitle="Saved to the application database">
          {history.length ? <div className="run-history">{history.slice(0, 6).map((run) => <div className="run-history-row" key={run.id}><div className="run-history-date"><strong>{prettyDate(run.origin_date)}</strong><span>→ {prettyDate(run.target_date)}</span></div><div className="run-history-value">{fmt(run.ridge_prediction * 100, 2)}%</div></div>)}</div> : <EmptyPanel message="Your forecast runs will appear here." />}
        </Panel>
      </aside>
    </div>
  </>;
}

function addDays(dateValue, days) {
  if (!dateValue) return '';
  const date = new Date(`${dateValue}T00:00:00`);
  date.setDate(date.getDate() + days);
  return date.toISOString().slice(0, 10);
}

function pressureClass(value) {
  if (value >= 0.95) return 'pressure-high';
  if (value >= 0.85) return 'pressure-mid';
  return 'pressure-low';
}


function AlertsPage({ apiFetch, user }) {
  const canManage = ['super_admin', 'staff'].includes(user?.role);
  const [items, setItems] = useState([]);
  const [counts, setCounts] = useState({ open: 0, acknowledged: 0, resolved: 0 });
  const [settings, setSettings] = useState({ warning_pct: 70, critical_pct: 85, high_risk_pct: 95 });
  const [filter, setFilter] = useState('all');
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const [evaluating, setEvaluating] = useState(false);

  const evaluateLatest = async () => {
    setEvaluating(true); setError(''); setMessage('');
    try {
      const response = await apiFetch('/api/v1/alerts/evaluate', { method: 'POST' });
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail || 'Could not evaluate the latest forecast.');
      setMessage(body.message || 'Latest forecast evaluated.');
      await load();
    } catch (e) { setError(e.message); }
    finally { setEvaluating(false); }
  };

  const load = async () => {
    setError('');
    try {
      const query = filter === 'all' ? '' : `?status=${encodeURIComponent(filter)}`;
      const [a, s] = await Promise.all([
        apiFetch(`/api/v1/alerts/history?page=1&page_size=100${query}`),
        apiFetch('/api/v1/alerts/settings'),
      ]);
      const ab = await a.json(); const sb = await s.json();
      if (!a.ok) throw new Error(ab.detail || 'Could not load alert history.');
      if (!s.ok) throw new Error(sb.detail || 'Could not load alert thresholds.');
      setItems(ab.items || []); setCounts(ab.counts || { open: 0, acknowledged: 0, resolved: 0 });
      setSettings({ warning_pct: sb.warning_pct, critical_pct: sb.critical_pct, high_risk_pct: sb.high_risk_pct });
    } catch (e) { setError(e.message); }
  };
  useEffect(() => { load(); }, [filter]);

  const saveSettings = async (event) => {
    event.preventDefault(); setBusy(true); setMessage(''); setError('');
    try {
      const response = await apiFetch('/api/v1/alerts/settings', {
        method: 'PUT', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          warning_pct: Number(settings.warning_pct),
          critical_pct: Number(settings.critical_pct),
          high_risk_pct: Number(settings.high_risk_pct),
        }),
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail || 'Could not save thresholds.');
      setSettings({ warning_pct: body.warning_pct, critical_pct: body.critical_pct, high_risk_pct: body.high_risk_pct });
      setMessage('Hospital alert thresholds saved.');
    } catch (e) { setError(e.message); }
    finally { setBusy(false); }
  };

  const changeStatus = async (id, action) => {
    setBusy(true); setError(''); setMessage('');
    try {
      const response = await apiFetch(`/api/v1/alerts/${id}/${action}`, { method: 'POST' });
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail || 'Could not update alert status.');
      setMessage(action === 'acknowledge' ? 'Alert acknowledged.' : 'Alert marked as resolved.');
      await load();
    } catch (e) { setError(e.message); }
    finally { setBusy(false); }
  };

  return <>
    <div className="page-heading">
      <div><div className="eyebrow"><span className="eyebrow-line" /> EARLY WARNING SYSTEM</div><h1>Early warning <span>& alerts</span></h1><p>Track modeled occupancy pressure, review previous alerts, and manage the operational response status.</p></div>
      <div className="page-heading-actions"><button className="secondary-button" onClick={load}><RefreshCw size={15}/> Refresh alerts</button><button className="primary-button" onClick={evaluateLatest} disabled={evaluating}>{evaluating ? <RefreshCw size={15} className="spin"/> : <AlertTriangle size={15}/>} Evaluate latest forecast</button></div>
    </div>
    <div className="archive-banner"><div className="archive-icon"><Info size={18}/></div><div><strong>Forecast-horizon limitation</strong><span>Alerts are generated from the available +7-day forecast target. This model does not provide a daily +3-day forecast. Thresholds are configurable planning examples, not medical standards.</span></div><span className="archive-chip">+7 DAYS</span></div>
    <div className="metric-grid three-cards">
      <MetricCard label="Open alerts" value={counts.open} detail="Awaiting operational review" icon={AlertTriangle} tone="amber"/>
      <MetricCard label="Acknowledged" value={counts.acknowledged} detail="Reviewed by an operations user" icon={CheckCircle2} tone="blue"/>
      <MetricCard label="Resolved" value={counts.resolved} detail="Marked as handled" icon={CheckCircle2} tone="cyan"/>
    </div>
    {message && <div className="workspace-message success" role="status"><Check size={15}/>{message}</div>}
    {error && <div className="workspace-message danger" role="alert">{error}</div>}
    {canManage && <Panel title="Hospital threshold policy" subtitle="Shared by all users. Severity bands are evaluated against forecast occupancy.">
      <form className="alert-settings-form" onSubmit={saveSettings}>
        <div className="form-field"><label>WARNING START (%)</label><input type="number" min="0" max="100" step="0.1" value={settings.warning_pct} onChange={e=>setSettings(v=>({...v,warning_pct:e.target.value}))}/></div>
        <div className="form-field"><label>CRITICAL START (%)</label><input type="number" min="0" max="100" step="0.1" value={settings.critical_pct} onChange={e=>setSettings(v=>({...v,critical_pct:e.target.value}))}/></div>
        <div className="form-field"><label>HIGH RISK ABOVE (%)</label><input type="number" min="0" max="100" step="0.1" value={settings.high_risk_pct} onChange={e=>setSettings(v=>({...v,high_risk_pct:e.target.value}))}/></div>
        <button className="primary-button" type="submit" disabled={busy}><Check size={15}/> Save thresholds</button>
      </form>
      <div className="alert-band-preview"><span>Normal: below {fmt(settings.warning_pct,1)}%</span><span>Warning: {fmt(settings.warning_pct,1)}% – {fmt(settings.critical_pct,1)}%</span><span>Critical: {fmt(settings.critical_pct,1)}% – {fmt(settings.high_risk_pct,1)}%</span><span>High Risk: above {fmt(settings.high_risk_pct,1)}%</span></div>
    </Panel>}
    {!canManage && <div className="insight-note"><Info size={15}/> Thresholds are managed by the System Administrator or ICU Operations Manager.</div>}
    <Panel title="Alert history" subtitle="Every alert keeps its forecast date, severity, configured threshold, and handling status." action={<select value={filter} onChange={e=>setFilter(e.target.value)}><option value="all">All statuses</option><option value="open">Open</option><option value="acknowledged">Acknowledged</option><option value="resolved">Resolved</option></select>}>
      <div className="alert-history-list">
        {items.map(alert=><article className="alert-history-item" key={alert.id}>
          <div className={`alert-severity-dot ${alert.severity.toLowerCase().replace(' ','-')}`}/>
          <div className="alert-history-main"><div className="alert-title-row"><strong>{alert.severity} · {fmt(alert.predicted_utilization_pct,1)}%</strong><span className={`alert-status-tag status-${alert.status}`}>{alert.status}</span></div>
            <p>{alert.message}</p><small>Origin {prettyDate(alert.forecast_origin)} · Target {prettyDate(alert.target_date)} · Trigger {fmt(alert.threshold_pct,1)}%</small>
          </div>
          {canManage && alert.status !== 'resolved' && <div className="alert-actions">
            {alert.status === 'open' && <button className="admin-user-reset-button" disabled={busy} onClick={()=>changeStatus(alert.id,'acknowledge')}>Acknowledge</button>}
            <button className="admin-user-delete-button" disabled={busy} onClick={()=>changeStatus(alert.id,'resolve')}>Resolve</button>
          </div>}
        </article>)}
        {!items.length && <EmptyPanel message="No alerts match this filter. Generate a forecast to evaluate the configured thresholds."/>}
      </div>
    </Panel>
  </>;
}

function ScenarioPage({ apiFetch, originDate }) {
  const [dateValue, setDateValue] = useState(originDate || '');
  const [admissions, setAdmissions] = useState('0');
  const [baseCapacity, setBaseCapacity] = useState('');
  const [capacity, setCapacity] = useState('');
  const [los, setLos] = useState('0');
  const [discharges, setDischarges] = useState('0');
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  useEffect(() => { if (originDate) setDateValue(originDate); }, [originDate]);

  const simulate = async (event) => {
    event.preventDefault(); setBusy(true); setError(''); setResult(null);
    try {
      const response = await apiFetch('/api/v1/scenarios/simulate', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          origin_date: dateValue,
          admissions_change_pct: Number(admissions),
          staffed_beds_baseline: baseCapacity === '' ? null : Number(baseCapacity),
          staffed_beds_scenario: capacity === '' ? null : Number(capacity),
          average_los_change_pct: Number(los),
          discharges_change_pct: Number(discharges),
        }),
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail || 'Scenario could not be calculated.');
      setResult(body);
    } catch (e) { setError(e.message); }
    finally { setBusy(false); }
  };

  const chartData = result ? [
    { name: 'Original forecast', occupancy: result.baseline.utilization_pct, beds: result.baseline.staffed_beds },
    { name: 'What-if scenario', occupancy: result.scenario.utilization_pct, beds: result.scenario.staffed_beds },
  ] : [];
  return <>
    <div className="page-heading"><div><div className="eyebrow"><span className="eyebrow-line"/> WHAT-IF PLANNING</div><h1>Scenario <span>simulator</span></h1><p>Change demand and staffed capacity assumptions to explore how the projected occupancy pressure could change.</p></div><div className="lab-model-badge"><SlidersHorizontal size={15}/> TRANSPARENT SCENARIO MODEL</div></div>
    <div className="archive-banner"><div className="archive-icon"><Info size={18}/></div><div><strong>Planning approximation, not a re-trained ML prediction</strong><span>The simulator adjusts the saved +7-day forecast proportionally. Positive discharge change means more discharges and lower modeled demand. No patient-level records are created.</span></div><span className="archive-chip">WHAT-IF</span></div>
    <div className="content-grid two-one">
      <Panel title="Scenario assumptions" subtitle="Start from an observed historical date and change one or more operating assumptions.">
        <form className="scenario-form" onSubmit={simulate}>
          <div className="form-field"><label>FORECAST ORIGIN DATE</label><input type="date" value={dateValue} onChange={e=>setDateValue(e.target.value)} required/></div>
          <div className="form-field"><label>ADMISSIONS CHANGE (%)</label><input type="number" min="-100" max="500" step="1" value={admissions} onChange={e=>setAdmissions(e.target.value)}/><small>Example: 20 means a 20% rise in admissions.</small></div>
          <div className="form-field"><label>CURRENT STAFFED ICU BEDS</label><input type="number" min="1" max="100000" step="1" placeholder="Use historical dataset capacity" value={baseCapacity} onChange={e=>setBaseCapacity(e.target.value)}/><small>For a local unit, enter its current capacity (for example, 30 beds).</small></div>
          <div className="form-field"><label>SCENARIO STAFFED ICU BEDS</label><input type="number" min="1" max="100000" step="1" placeholder="Keep current capacity" value={capacity} onChange={e=>setCapacity(e.target.value)}/><small>Enter the planned capacity (for example, 40 beds).</small></div>
          <div className="form-field"><label>AVERAGE LENGTH OF STAY CHANGE (%)</label><input type="number" min="-90" max="500" step="1" value={los} onChange={e=>setLos(e.target.value)}/></div>
          <div className="form-field"><label>DISCHARGES CHANGE (%)</label><input type="number" min="-90" max="500" step="1" value={discharges} onChange={e=>setDischarges(e.target.value)}/><small>Example: -10 means 10% fewer discharges.</small></div>
          <button className="primary-button" type="submit" disabled={busy || !dateValue}>{busy ? <><RefreshCw size={15} className="spin"/> Simulating…</> : <><Play size={15}/> Run scenario</>}</button>
        </form>
        {error && <div className="form-error"><Info size={15}/>{error}</div>}
      </Panel>
      <Panel title="How the assumptions affect pressure" subtitle="Each input has a transparent direction of effect.">
        <div className="read-step"><div className="step-number">01</div><div><strong>More admissions</strong><span>Increases estimated demand in proportion to the percentage entered.</span></div></div>
        <div className="read-step"><div className="step-number">02</div><div><strong>Longer stay</strong><span>Increases the demand estimate because beds remain occupied longer.</span></div></div>
        <div className="read-step"><div className="step-number">03</div><div><strong>Fewer discharges</strong><span>Reduces the discharge factor and therefore increases estimated occupancy pressure.</span></div></div>
        <div className="read-step"><div className="step-number">04</div><div><strong>More staffed beds</strong><span>Increases the capacity denominator and can lower the resulting occupancy percentage.</span></div></div>
      </Panel>
    </div>
    {result && <>
      <div className="metric-grid three-cards">
        <MetricCard label="Original forecast" value={fmt(result.baseline.utilization_pct,2)} suffix="%" detail={`${comma(result.baseline.staffed_beds)} staffed beds at origin`} icon={Activity} tone="cyan"/>
        <MetricCard label="Scenario forecast" value={fmt(result.scenario.utilization_pct,2)} suffix="%" detail={`${comma(result.scenario.staffed_beds)} scenario staffed beds`} icon={Gauge} tone="violet"/>
        <MetricCard label="Change in occupancy" value={`${result.change_pp>=0?'+':''}${fmt(result.change_pp,2)}`} suffix=" pp" detail="Scenario minus original" icon={TrendingUp} tone={result.change_pp>0?'amber':'blue'}/>
      </div>
      <Panel title="Original forecast vs scenario forecast" subtitle={`Target ${prettyDate(result.target_date)} · +${result.horizon_days} days`}>
        <div className="chart-wrap scenario-chart"><ResponsiveContainer width="100%" height="100%"><BarChart data={chartData} margin={{top:12,right:18,left:0,bottom:4}}><CartesianGrid stroke="var(--chart-grid)" strokeOpacity={0.06} vertical={false}/><XAxis dataKey="name" tick={{fill:'var(--chart-axis-text)',fontSize:10}} axisLine={false} tickLine={false}/><YAxis tickFormatter={v=>`${v}%`} tick={{fill:'var(--chart-axis-text)',fontSize:9}} axisLine={false} tickLine={false}/><Tooltip formatter={(v)=>[`${fmt(v,2)}%`,'Forecast occupancy']}/><Bar dataKey="occupancy" name="Occupancy" radius={[7,7,0,0]} fill="var(--chart-primary)"/></BarChart></ResponsiveContainer></div>
        <div className="insight-note"><Info size={15}/>{result.method} {result.warning}</div>
      </Panel>
    </>}
  </>;
}

function InsightsPage({ apiFetch }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const load = async () => {
    setBusy(true); setError('');
    try {
      const response = await apiFetch('/api/v1/insights');
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail || 'Could not load operational insights.');
      setData(body);
    } catch (e) { setError(e.message); }
    finally { setBusy(false); }
  };
  useEffect(() => { load(); }, []);
  return <>
    <div className="page-heading"><div><div className="eyebrow"><span className="eyebrow-line"/> OPERATIONAL DECISION SUPPORT</div><h1>Smart <span>recommendations</span></h1><p>Rule-based, explainable guidance based on the available forecast and the configured threshold policy.</p></div><button className="secondary-button" onClick={load} disabled={busy}><RefreshCw size={15}/> Refresh insights</button></div>
    <div className="archive-banner"><div className="archive-icon"><Info size={18}/></div><div><strong>Operational support only</strong><span>Suggestions are generated from an archived Texas state-level forecast. They do not issue clinical instructions or replace hospital policy.</span></div><span className="archive-chip">ADVISORY</span></div>
    {error && <div className="form-error">{error}</div>}
    {busy && !data && <div className="loading-sub">Preparing operational insights…</div>}
    {data && <>
      <div className="metric-grid three-cards">
        <MetricCard label="Forecast occupancy" value={fmt(data.forecast.utilization_pct,2)} suffix="%" detail={`Target ${prettyDate(data.forecast.target_date)} · +${data.forecast.horizon_days} days`} icon={Gauge} tone="cyan"/>
        <MetricCard label="Expected occupied beds" value={data.capacity.estimated_occupied_beds == null?'—':fmt(data.capacity.estimated_occupied_beds,0)} detail="Illustrative count at origin capacity" icon={BedDouble} tone="violet"/>
        <MetricCard label="Additional beds to review" value={data.capacity.estimated_additional_beds_to_review ?? '—'} detail={`Based on ${fmt(data.capacity.configured_warning_pct,1)}% planning threshold`} icon={Activity} tone="amber"/>
      </div>
      <Panel title="Operational recommendations" subtitle={`Configured status: ${data.forecast.severity} · Forecast from ${prettyDate(data.forecast.origin_date)}`}>
        <div className="recommendation-list">{data.recommendations.map((item,index)=><article className="recommendation-item" key={index}><span className={`recommendation-priority priority-${item.priority}`}>{item.priority}</span><div><strong>{item.title}</strong><p>{item.message}</p></div></article>)}</div>
      </Panel>
      <div className="insight-note"><Info size={15}/>{data.limitations}</div>
    </>}
  </>;
}


function EvaluationPage({ data, metrics }) {
  const { model_comparison, validation_benchmark, cv, feature_weights, threshold_audit } = data;
  const sorted = [...validation_benchmark].sort((a, b) => a.cv_mae_pp - b.cv_mae_pp);
  const topWeights = [...feature_weights].slice(0, 8).reverse();
  return <>
    <div className="page-heading"><div><div className="eyebrow"><span className="eyebrow-line" /> MODEL TRANSPARENCY</div><h1>Model <span>evaluation</span></h1><p>See how the candidate algorithms performed in chronological validation and on the untouched test period.</p></div><div className="lab-model-badge"><CheckCircle2 size={15} /> TEST SET LOCKED</div></div>
    <div className="archive-banner"><div className="archive-icon"><Info size={18} /></div><div><strong>Model selection and final evaluation are kept separate</strong><span>The candidate was selected using training-only time-series cross-validation. The held-out test set was evaluated once after selection.</span></div></div>

    <div className="metric-grid three-cards">
      <MetricCard label="Ridge CV MAE" value={fmt(cv.ridge_mae_pp, 3)} suffix=" pp" detail={`± ${fmt(cv.ridge_std_pp, 3)} pp across folds`} icon={Target} tone="cyan" />
      <MetricCard label="Ridge test RMSE" value={fmt(metrics.rmse_pp, 3)} suffix=" pp" detail="Penalizes larger forecast misses" icon={Activity} tone="violet" />
      <MetricCard label="Test R²" value={fmt(metrics.r2, 3)} detail="Explained variance on held-out data" icon={TrendingUp} tone="blue" />
    </div>

    <div className="content-grid two-one">
      <Panel title="Cross-validation benchmark" subtitle="Selected CV MAE · lower is better">
        <div className="chart-legend"><span><i className="legend-line cyan" /> ML candidates</span><span><i className="legend-line amber" /> Naïve reference</span></div>
        <div className="evaluation-chart"><ResponsiveContainer width="100%" height="100%"><BarChart data={sorted} layout="vertical" margin={{ top: 4, right: 32, left: 8, bottom: 4 }}><CartesianGrid stroke="var(--chart-grid)" strokeOpacity={0.06} horizontal={false} /><XAxis type="number" tick={{ fill: 'var(--chart-axis-text)', fontSize: 11 }} axisLine={false} tickLine={false} unit=" pp" /><YAxis type="category" dataKey="model" width={185} tick={{ fill: 'var(--chart-axis-text-strong)', fontSize: 11 }} axisLine={false} tickLine={false} /><Tooltip formatter={(value) => [`${fmt(value, 3)} pp`, 'CV MAE']} contentStyle={{ background: 'var(--chart-tooltip-bg)', border: '1px solid var(--chart-tooltip-border)', borderRadius: 10, color: 'var(--chart-tooltip-text)' }} /><Bar dataKey="cv_mae_pp" radius={[0, 6, 6, 0]} barSize={24}>{sorted.map((entry, index) => <Cell key={entry.model} fill={entry.is_reference ? 'var(--chart-tertiary)' : index === 1 ? 'var(--chart-secondary)' : 'var(--chart-primary)'} />)}</Bar></BarChart></ResponsiveContainer></div>
        <div className="result-callout"><div className="result-callout-icon"><Info size={16} /></div><div><strong>The reference baseline is stronger</strong><span>Naïve CV MAE: {fmt(cv.naive_mae_pp, 3)} pp. Ridge CV MAE: {fmt(cv.ridge_mae_pp, 3)} pp.</span></div></div>
      </Panel>
      <Panel title="Test set comparison" subtitle="274 unseen forecast origins">
        <div className="comparison-stat"><span>Ridge MAE</span><strong>{fmt(metrics.mae_pp, 3)} <small>pp</small></strong><div className="comparison-track"><span style={{ width: `${Math.min(100, metrics.mae_pp / 1.8 * 100)}%` }} /></div></div>
        <div className="comparison-stat amber-stat"><span>Naïve MAE</span><strong>{fmt(metrics.naive_reference_mae_pp, 3)} <small>pp</small></strong><div className="comparison-track"><span style={{ width: `${Math.min(100, metrics.naive_reference_mae_pp / 1.8 * 100)}%` }} /></div></div>
        <div className="test-delta"><span>Ridge minus naïve MAE</span><strong>+{fmt(metrics.ml_minus_naive_mae_pp, 3)} pp</strong><small>Positive means the naïve reference made fewer absolute errors.</small></div>
      </Panel>
    </div>

    <Panel title="Candidate model comparison" subtitle="Three required ML families evaluated with the same chronological folds" action={<a className="secondary-button export-link" href={`${API}/api/v1/exports/test-predictions.csv`}><Download size={14} /> Export test predictions</a>}>
      <div className="table-wrap"><table className="data-table"><thead><tr><th>MODEL</th><th>FAMILY</th><th>SELECTED VERSION</th><th>CV MAE</th><th>STD. DEV.</th><th>CV R²</th></tr></thead><tbody>{model_comparison.map((item) => <tr key={item.model}><td><strong>{item.model}</strong></td><td>{item.family}</td><td><span className="version-pill">{item.version}</span></td><td className="number-cell">{fmt(item.cv_mae_pp, 3)} pp</td><td className="number-cell">{fmt(item.cv_std_pp, 3)} pp</td><td className="number-cell">{fmt(item.cv_r2, 3)}</td></tr>)}</tbody></table></div>
      <div className="table-note"><Info size={14} /> The Ridge pipeline is the best among the three required ML candidates. It does not outperform the fixed naïve reference on this dataset/run.</div>
    </Panel>

    <div className="content-grid two-one">
      <Panel title="Ridge model weights" subtitle="Largest standardized coefficients · direction of association, not causation">
        <div className="weights-chart"><ResponsiveContainer width="100%" height="100%"><BarChart data={topWeights} layout="vertical" margin={{ top: 4, right: 18, left: 8, bottom: 4 }}><CartesianGrid stroke="var(--chart-grid)" strokeOpacity={0.055} horizontal={false} /><XAxis type="number" tick={{ fill: 'var(--chart-axis-text)', fontSize: 10 }} axisLine={false} tickLine={false} unit=" pp / SD" /><YAxis type="category" dataKey="feature" width={170} tick={{ fill: 'var(--chart-axis-text-strong)', fontSize: 9 }} axisLine={false} tickLine={false} /><Tooltip formatter={(value) => [`${fmt(value, 3)} pp per SD`, 'Coefficient']} contentStyle={{ background: 'var(--chart-tooltip-bg)', border: '1px solid var(--chart-tooltip-border)', borderRadius: 10, color: 'var(--chart-tooltip-text)' }} /><ReferenceLine x={0} stroke="var(--chart-axis-muted)" /><Bar dataKey="coefficient_pp_per_sd" radius={[0, 5, 5, 0]} barSize={15}>{topWeights.map((item) => <Cell key={item.feature} fill={item.coefficient_pp_per_sd >= 0 ? 'var(--chart-primary)' : 'var(--chart-secondary)'} />)}</Bar></BarChart></ResponsiveContainer></div>
        <div className="table-note"><Info size={14} /> Coefficients are in percentage points per one standard deviation of each scaled feature. They are not causal effects.</div>
      </Panel>
      <Panel title="Example 85% threshold audit" subtitle="Research-only high-pressure classification check">
        <div className="threshold-score"><div><span>Threshold recall</span><strong>{fmt(threshold_audit.recall * 100, 2)}%</strong><small>Share of actual ≥{fmt(threshold_audit.threshold_pct, 0)}% cases detected</small></div><div className="score-ring"><div><strong>{fmt(threshold_audit.recall * 100, 0)}</strong><span>RECALL</span></div></div></div>
        <div className="false-alert-box"><div><span>False alert rate</span><strong>{fmt(threshold_audit.false_alert_rate * 100, 2)}%</strong></div><Info size={17} /></div>
        <div className="threshold-warning">High threshold recall comes with many false alerts. This is an exploratory metric, not a validated clinical alarm.</div>
      </Panel>
    </div>

    <Panel title="Held-out test metrics" subtitle="Final Ridge evaluation · values are from the executed notebook artifacts">
      <div className="metrics-detail-grid">
        <div><span>MAE</span><strong>{fmt(metrics.mae_pp, 3)} pp</strong><small>Mean absolute error</small></div>
        <div><span>RMSE</span><strong>{fmt(metrics.rmse_pp, 3)} pp</strong><small>Root mean squared error</small></div>
        <div><span>R²</span><strong>{fmt(metrics.r2, 3)}</strong><small>Explained variance</small></div>
        <div><span>MAPE</span><strong>{fmt(metrics.mape_percent, 3)}%</strong><small>Mean absolute percentage error</small></div>
        <div><span>sMAPE</span><strong>{fmt(metrics.smape_percent, 3)}%</strong><small>Symmetric percentage error</small></div>
        <div><span>Bias</span><strong>{metrics.bias_pp > 0 ? '+' : ''}{fmt(metrics.bias_pp, 3)} pp</strong><small>Mean prediction − actual</small></div>
        <div><span>90th percentile error</span><strong>{fmt(metrics.p90_abs_error_pp, 3)} pp</strong><small>Absolute error percentile</small></div>
        <div><span>Maximum error</span><strong>{fmt(metrics.max_abs_error_pp, 3)} pp</strong><small>Largest absolute miss</small></div>
      </div>
    </Panel>
  </>;
}

function ProjectPage({ data }) {
  const { overview, cv, disclaimer } = data;
  const tasks = [
    { num: '01', title: 'Data understanding & EDA', desc: 'Inspect the corrected HHS state-level dataset, assess missingness and duplicates, and explore Texas adult ICU utilization and reporting coverage.', tag: 'DATA QUALITY' },
    { num: '02', title: 'Feature engineering', desc: 'Construct calendar fields, operational ratios, exact 1 / 7 / 14-day lags, and the seven-day-ahead target. Split chronologically with a seven-observation gap.', tag: 'LEAKAGE CONTROL' },
    { num: '03', title: 'Model research & validation', desc: 'Compare Ridge, Random Forest and HistGradientBoosting with five expanding time-series folds. Tune only on the training period and evaluate once on held-out data.', tag: 'MODEL EVALUATION' },
  ];
  return <>
    <div className="page-heading"><div><div className="eyebrow"><span className="eyebrow-line" /> PROJECT DOCUMENTATION</div><h1>Inside the <span>project</span></h1><p>Scope, data design, modeling workflow, and the limitations behind every chart on this dashboard.</p></div></div>
    <div className="project-hero"><div className="hero-grid-pattern" /><div className="project-hero-content"><div className="project-kicker"><HeartPulse size={16} /> PREDICTIVE ICU CAPACITY PLANNING</div><h2>Short-term adult ICU<br /><span>occupancy forecasting</span></h2><p>A retrospective, state-level machine learning prototype focused on Texas, using daily observations to estimate adult ICU utilization seven days ahead.</p><div className="hero-tags"><span>SUPERVISED TIME SERIES</span><span>REGRESSION</span><span>TEXAS · TX</span></div></div><div className="hero-visual"><div className="hero-ring ring-one" /><div className="hero-ring ring-two" /><div className="hero-center"><Activity size={37} /></div><div className="hero-floating-card"><span>FORECAST HORIZON</span><strong>+7 <small>DAYS</small></strong></div></div></div>
    <div className="project-facts-grid"><div><Database size={18} /><span>Original dataset</span><strong>{comma(overview.raw_rows)} rows</strong><small>135 source columns</small></div><div><Gauge size={18} /><span>Selected region</span><strong>Texas (TX)</strong><small>{comma(overview.texas_observations)} usable observations</small></div><div><CalendarDays size={18} /><span>Observation window</span><strong>{prettyDate(overview.start_date)}</strong><small>Through {prettyDate(overview.last_observation_date)}</small></div><div><Microscope size={18} /><span>Selected ML candidate</span><strong>Ridge Regression</strong><small>Default configuration</small></div></div>
    <Panel title="Project workflow" subtitle="Three tasks, one reproducible forecasting pipeline">
      <div className="task-timeline">{tasks.map((task, index) => <div className="task-row" key={task.num}><div className="task-index">{task.num}</div><div className="task-body"><h3>{task.title}</h3><p>{task.desc}</p><span className="task-tag">{task.tag}</span></div>{index < tasks.length - 1 && <div className="task-connector" />}</div>)}</div>
    </Panel>
    <div className="content-grid two-one">
      <Panel title="Modeling design" subtitle="How the forecasting experiment is structured">
        <div className="design-list"><div><span>Problem type</span><strong>Supervised time-series regression</strong></div><div><span>Target</span><strong>Adult ICU utilization at origin date + 7 days</strong></div><div><span>Forecast input rule</span><strong>Values observed on or before origin date t</strong></div><div><span>Train / test split</span><strong>Chronological 80 / 20 with a 7-day gap</strong></div><div><span>Validation</span><strong>{cv.method}</strong></div><div><span>Primary metric</span><strong>MAE · percentage points</strong></div></div>
      </Panel>
      <Panel title="Tech stack" subtitle="Core implementation">
        <div className="tech-stack"><span>Python</span><span>Pandas</span><span>NumPy</span><span>scikit-learn</span><span>Ridge</span><span>Random Forest</span><span>HistGradientBoosting</span><span>FastAPI</span><span>React</span><span>Recharts</span><span>SQLite</span></div>
      </Panel>
    </div>
    <div className="boundary-card"><div className="boundary-icon"><ShieldAlert size={20} /></div><div><strong>Scientific and clinical boundary</strong><p>{disclaimer} It is not a live hospital census, hospital-specific forecast, individual patient prediction, validated clinical threshold, or automated bed-allocation system. The source file's Texas observations end on {prettyDate(overview.last_observation_date)}; a newer file name or metadata timestamp does not mean new observations exist.</p></div></div>
  </>;
}

export default App;
