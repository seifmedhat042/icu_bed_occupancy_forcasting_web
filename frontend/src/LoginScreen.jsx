import React, { useState } from 'react';
import { Activity, ArrowRight, Eye, EyeOff, LockKeyhole, ShieldCheck, UserRound, CalendarDays, Hospital, Phone } from 'lucide-react';

const DEMO_USERS = [
  { role: 'System Administrator', description: 'Account access, data governance and audit trail.', email: 'admin@icuinsight.com', password: 'Admin@ICU2026!', accent: 'violet' },
  { role: 'ICU Operations Manager', description: 'Forecasts, dataset imports and operational reports.', email: 'staff@icuinsight.com', password: 'Staff@ICU2026!', accent: 'cyan' },
  { role: 'Clinical Viewer', description: 'Read analytics and run personal planning simulations.', email: 'user@icuinsight.com', password: 'User@ICU2026!', accent: 'blue' },
  { role: 'Patient Demo Account', description: 'Book visits, view appointments and update a patient profile.', email: 'patient@icuinsight.com', password: 'Patient@ICU2026!', accent: 'pink' },
  { role: 'Reception Demo Account', description: 'Register patients, book in-person visits and manage the clinic schedule.', email: 'reception@icuinsight.com', password: 'Reception@ICU2026!', accent: 'green' },
];

export default function LoginScreen({ apiFetch, onSuccess, theme, onToggleTheme }) {
  const [mode, setMode] = useState('login');
  const [fullName, setFullName] = useState('');
  const [phone, setPhone] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const submit = async (event) => {
    event.preventDefault();
    setBusy(true); setError('');
    try {
      const endpoint = mode === 'register' ? '/api/v1/auth/register' : '/api/v1/auth/login';
      const payload = mode === 'register' ? { full_name: fullName, email, password, phone } : { email, password };
      const response = await apiFetch(endpoint, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail || 'Login failed.');
      onSuccess(body.user);
    } catch (err) { setError(err.message || 'Unable to sign in.'); }
    finally { setBusy(false); }
  };

  return <main className="auth-screen">
    <div className="pink-background-decorations" aria-hidden="true">
      <span className="pink-decor pink-decor-1">🎀</span>
      <span className="pink-decor pink-decor-2">🦆</span>
      <span className="pink-decor pink-decor-3">🎀</span>
      <span className="pink-decor pink-decor-4">🦆</span>
      <span className="pink-decor pink-decor-5">♡</span>
    </div>
    <button type="button" className="theme-toggle auth-theme-toggle" onClick={onToggleTheme} aria-pressed={theme === 'pink'} title={theme === 'pink' ? 'Switch to classic theme' : 'Switch to pink theme'}>{theme === 'pink' ? '🌙 Classic' : '🎀 Pink theme'}</button>
    <div className="auth-backdrop-grid" />
    <div className="auth-orb auth-orb-one" /><div className="auth-orb auth-orb-two" />
    <section className="auth-card">
      <div className="auth-brand"><span className="auth-brand-icon"><Activity size={24} /></span><div><strong>ICU<span>/</span>INSIGHT</strong><small>CAPACITY INTELLIGENCE</small></div></div>
      <div className="auth-kicker"><ShieldCheck size={14} /> SECURE PROJECT WORKSPACE</div>
      <h1>{mode === 'login' ? <>Welcome <span>back.</span></> : <>Create your <span>account.</span></>}</h1>
      <p className="auth-intro">{mode === 'login' ? 'Sign in to your hospital capacity workspace. Available actions depend on your assigned role.' : 'Create a secure patient account to book hospital visits and manage your appointments.'}</p>
      <form onSubmit={submit} className="auth-form">
        {mode === 'register' && <><label htmlFor="register-name">Full name</label><div className="auth-input"><UserRound size={17} /><input id="register-name" type="text" autoComplete="name" minLength={2} maxLength={160} required value={fullName} onChange={e => setFullName(e.target.value)} placeholder="Your name" /></div><label htmlFor="register-phone">Phone number</label><div className="auth-input"><Phone size={17} /><input id="register-phone" type="tel" autoComplete="tel" maxLength={40} value={phone} onChange={e => setPhone(e.target.value)} placeholder="+20 1X XXX XXXX" /></div></>}
        <label htmlFor="login-email">Email address</label>
        <div className="auth-input"><UserRound size={17} /><input id="login-email" type="email" autoComplete="username" required value={email} onChange={e => setEmail(e.target.value)} placeholder="you@example.com" /></div>
        <label htmlFor="login-password">Password</label>
        <div className="auth-input"><LockKeyhole size={17} /><input id="login-password" type={showPassword ? 'text' : 'password'} autoComplete={mode === 'register' ? 'new-password' : 'current-password'} minLength={mode === 'register' ? 10 : 8} maxLength={128} required value={password} onChange={e => setPassword(e.target.value)} placeholder={mode === 'register' ? 'At least 10 characters' : 'Enter your password'} /><button type="button" aria-label={showPassword ? 'Hide password' : 'Show password'} onClick={() => setShowPassword(!showPassword)}>{showPassword ? <EyeOff size={16} /> : <Eye size={16} />}</button></div>
        {error && <div className="auth-error" role="alert">{error}</div>}
        <button className="auth-submit" type="submit" disabled={busy}>{busy ? (mode === 'register' ? 'Creating account…' : 'Signing in…') : (mode === 'register' ? 'Create patient account' : 'Sign in')} <ArrowRight size={17} /></button>
      </form>
      <button type="button" className="auth-mode-toggle" onClick={() => { setMode(mode === 'login' ? 'register' : 'login'); setError(''); setPassword(''); }}>{mode === 'login' ? 'New to CarePoint? Create a patient account' : 'Already have an account? Sign in'}</button>
      {mode === 'login' && <><div className="demo-login-title">DEMO ACCESS <span>Select a role to fill its demo credentials</span></div>
      <div className="demo-login-list">{DEMO_USERS.map(item => <button key={item.role} type="button" className={`demo-login demo-${item.accent}`} onClick={() => { setEmail(item.email); setPassword(item.password); setError(''); }}><span>{item.role}</span><small>{item.email}</small><em>{item.description}</em><b>Fill demo login</b></button>)}</div></>}
      {mode === 'login' && <section className="patient-entry-card">
        <div className="patient-entry-icon"><Hospital size={23} /></div>
        <div className="patient-entry-copy"><b>Looking to book a hospital visit?</b><span>Create a patient account to reserve a real appointment slot and track your bookings.</span></div>
        <button type="button" onClick={() => { setMode('register'); setError(''); }}>Create account <ArrowRight size={16} /></button>
        <small>Patient accounts are separate from staff workspaces.</small>
      </section>}
      <div className="auth-footnote">Historical research application · Texas state-level data · 7-day horizon</div>
    </section>
  </main>;
}
