import React, { useEffect, useMemo, useState } from 'react';
import {
  Activity, ArrowRight, CalendarCheck, CalendarDays, Check, CheckCircle2,
  ChevronDown, Clock3, ClipboardList, HeartPulse, Hospital, LogOut, Mail,
  MapPin, Pencil, Phone, Plus, Search, ShieldCheck, Stethoscope, UserRound,
  X, XCircle
} from 'lucide-react';

const DEPARTMENTS = [
  { name: 'Cardiology', doctors: ['Dr. Nour Hassan', 'Dr. Karim Adel'] },
  { name: 'Internal Medicine', doctors: ['Dr. Salma Youssef', 'Dr. Omar Tarek'] },
  { name: 'Orthopedics', doctors: ['Dr. Youssef Kamal', 'Dr. Farah Ahmed'] },
  { name: 'Dermatology', doctors: ['Dr. Jana Mostafa', 'Dr. Ahmed Sherif'] },
  { name: 'Neurology', doctors: ['Dr. Mariam Nabil', 'Dr. Ziad Hassan'] },
  { name: 'Pediatrics', doctors: ['Dr. Hala Samir', 'Dr. Adam Nader'] },
  { name: 'General Surgery', doctors: ['Dr. Mahmoud Emad', 'Dr. Laila Fathy'] },
  { name: 'Emergency', doctors: ['On-call physician'] },
];

const TIME_SLOTS = ['09:00 AM', '09:30 AM', '10:00 AM', '10:30 AM', '11:00 AM', '11:30 AM', '12:00 PM', '12:30 PM', '01:00 PM', '01:30 PM', '02:00 PM', '02:30 PM', '03:00 PM', '03:30 PM', '04:00 PM'];
const todayISO = () => {
  const date = new Date();
  return date.getFullYear() + '-' + String(date.getMonth() + 1).padStart(2, '0') + '-' + String(date.getDate()).padStart(2, '0');
};
const futureDate = (days = 2) => {
  const date = new Date();
  date.setDate(date.getDate() + days);
  return date.getFullYear() + '-' + String(date.getMonth() + 1).padStart(2, '0') + '-' + String(date.getDate()).padStart(2, '0');
};
const formatDate = (value, options = { weekday: 'short', month: 'short', day: 'numeric', year: 'numeric' }) => {
  if (!value) return 'Not set';
  const date = new Date(value + 'T00:00:00');
  return Number.isNaN(date.getTime()) ? value : date.toLocaleDateString('en-US', options);
};
const initials = (name = '') => name.split(' ').filter(Boolean).slice(0, 2).map(part => part[0]).join('').toUpperCase() || 'P';
const statusClass = (status = 'Pending') => 'hospital-status hospital-status-' + status.toLowerCase();

function HospitalThemeDecorations() {
  return (
    <div className="pink-background-decorations" aria-hidden="true">
      <span className="pink-decor pink-decor-1">🎀</span>
      <span className="pink-decor pink-decor-2">🦆</span>
      <span className="pink-decor pink-decor-3">🎀</span>
      <span className="pink-decor pink-decor-4">🦆</span>
      <span className="pink-decor pink-decor-5">🎀</span>
      <span className="pink-decor pink-decor-6">🦆</span>
      <span className="pink-decor pink-decor-7">♡</span>
    </div>
  );
}

function HospitalBrand({ compact = false }) {
  return <div className={'hospital-brand' + (compact ? ' hospital-brand-compact' : '')}>
    <span className="hospital-brand-mark"><Hospital size={21} /></span>
    <span><strong>CarePoint<span>+</span></strong><small>HOSPITAL & SPECIALTY CENTER</small></span>
  </div>;
}

function PatientNav({ active, onChange, onSignOut, patient }) {
  const items = [
    { id: 'overview', label: 'Overview', icon: Activity },
    { id: 'book', label: 'Book an appointment', icon: CalendarDays },
    { id: 'appointments', label: 'My appointments', icon: ClipboardList },
    { id: 'profile', label: 'My profile', icon: UserRound },
  ];
  return <aside className="hospital-patient-sidebar">
    <HospitalBrand />
    <div className="hospital-nav-caption">PATIENT SPACE</div>
    <nav className="hospital-patient-nav">{items.map(item => {
      const Icon = item.icon;
      return <button key={item.id} className={active === item.id ? 'active' : ''} onClick={() => onChange(item.id)}><Icon size={18} /><span>{item.label}</span>{active === item.id && <i />}</button>;
    })}</nav>
    <div className="hospital-sidebar-help">
      <span><HeartPulse size={18} /></span>
      <b>We're here for you</b>
      <p>Need help with a booking? Our care team is ready to assist.</p>
      <a href="tel:+2025550148">+20 2 5550 148</a>
    </div>
    <div className="hospital-sidebar-patient">
      <span className="hospital-avatar">{initials(patient.full_name)}</span>
      <span className="hospital-sidebar-patient-meta"><b>{patient.full_name || 'Patient'}</b><small>Patient account</small></span>
      <button title="Sign out" onClick={onSignOut}><LogOut size={16} /></button>
    </div>
  </aside>;
}

function PatientHeader({ title, subtitle, patient, onSignOut, onProfile, theme, onSetTheme }) {
  return <header className="hospital-patient-header">
    <div><div className="hospital-eyebrow">CAREPOINT PATIENT PORTAL</div><h1>{title}</h1><p>{subtitle}</p></div>
    <div className="hospital-header-actions"><span className="hospital-header-date"><CalendarDays size={15} /> {formatDate(todayISO(), { weekday: 'short', month: 'short', day: 'numeric' })}</span>
      <div className="hospital-theme-options" role="group" aria-label="Choose appearance theme">
        <button type="button" className={theme === 'classic' ? 'hospital-theme-option active' : 'hospital-theme-option'} aria-pressed={theme === 'classic'} onClick={() => onSetTheme('classic')}>🌙 Classic</button>
        <button type="button" className={theme === 'pink' ? 'hospital-theme-option active' : 'hospital-theme-option'} aria-pressed={theme === 'pink'} onClick={() => onSetTheme('pink')}>🎀 Pink Bow</button>
      </div>
      <button className="hospital-profile-chip" onClick={onProfile}><span className="hospital-avatar">{initials(patient.full_name)}</span><span><b>{patient.full_name || 'Patient'}</b><small>My profile</small></span><ChevronDown size={15} /></button>
      <button className="hospital-mobile-signout" onClick={onSignOut} title="Sign out"><LogOut size={17} /></button>
    </div>
  </header>;
}

function AppointmentCard({ appointment, onCancel, onReschedule }) {
  return <article className="hospital-appointment-card">
    <div className="hospital-appointment-date"><b>{new Date(appointment.appointment_date + 'T00:00:00').getDate()}</b><span>{new Date(appointment.appointment_date + 'T00:00:00').toLocaleDateString('en-US', { month: 'short' }).toUpperCase()}</span><small>{new Date(appointment.appointment_date + 'T00:00:00').toLocaleDateString('en-US', { weekday: 'short' })}</small></div>
    <div className="hospital-appointment-info"><div className="hospital-appointment-top"><span className="hospital-department-tag">{appointment.department}</span><span className={statusClass(appointment.status)}>{appointment.status}</span></div>
      <h3>{appointment.doctor}</h3><p>{appointment.appointment_type} · {appointment.reason || 'General consultation'}</p>
      <div className="hospital-appointment-meta"><span><Clock3 size={14} /> {appointment.appointment_time}</span><span><MapPin size={14} /> CarePoint Main Center</span></div>
    </div>
    {appointment.status !== 'Cancelled' && appointment.status !== 'Completed' && <div className="hospital-appointment-actions"><button className="hospital-text-button" onClick={() => onReschedule(appointment)}><Pencil size={14} /> Reschedule</button><button className="hospital-text-button danger" onClick={() => onCancel(appointment.id)}><X size={14} /> Cancel</button></div>}
  </article>;
}

function PatientOverview({ patient, appointments, onNavigate, onCancel, onReschedule }) {
  const upcoming = appointments.filter(item => item.status !== 'Cancelled' && item.status !== 'Completed').sort((a, b) => (a.appointment_date + a.appointment_time).localeCompare(b.appointment_date + b.appointment_time));
  const next = upcoming[0];
  return <div className="hospital-patient-content">
    <section className="hospital-welcome-banner"><div className="hospital-welcome-copy"><span className="hospital-welcome-kicker"><HeartPulse size={15} /> YOUR HEALTH, OUR PRIORITY</span><h2>Hello, {patient.full_name?.split(' ')[0] || 'there'} 👋</h2><p>Manage your appointments and stay connected with your care team — all in one place.</p><button className="hospital-primary-button" onClick={() => onNavigate('book')}><Plus size={17} /> Book an appointment <ArrowRight size={16} /></button></div><div className="hospital-welcome-art"><div className="hospital-art-ring ring-one"/><div className="hospital-art-ring ring-two"/><span><Hospital size={50} /></span><i>✚</i><b>Care<br/>that connects.</b></div></section>
    <div className="hospital-patient-stat-grid">
      <div className="hospital-patient-stat"><span className="stat-icon mint"><CalendarCheck size={18} /></span><div><b>{upcoming.length}</b><small>Upcoming appointments</small></div></div>
      <div className="hospital-patient-stat"><span className="stat-icon lavender"><CheckCircle2 size={18} /></span><div><b>{appointments.filter(item => item.status === 'Completed').length}</b><small>Completed visits</small></div></div>
      <div className="hospital-patient-stat"><span className="stat-icon peach"><ClipboardList size={18} /></span><div><b>{appointments.length}</b><small>Total bookings</small></div></div>
    </div>
    <section className="hospital-section-block"><div className="hospital-section-heading"><div><span className="hospital-eyebrow">YOUR SCHEDULE</span><h2>Next appointment</h2></div><button className="hospital-link-button" onClick={() => onNavigate('appointments')}>View all <ArrowRight size={15} /></button></div>
      {next ? <AppointmentCard appointment={next} onCancel={onCancel} onReschedule={onReschedule} /> : <div className="hospital-empty-state"><span><CalendarDays size={25} /></span><h3>No appointments yet</h3><p>Book your first visit and we'll keep all the details here.</p><button className="hospital-primary-button" onClick={() => onNavigate('book')}><Plus size={16} /> Book your first appointment</button></div>}
    </section>
    <div className="hospital-care-note"><ShieldCheck size={18} /><div><b>Your information stays in your patient space</b><p>Use your profile to keep your contact details up to date before your next visit.</p></div><button onClick={() => onNavigate('profile')}>Edit profile</button></div>
  </div>;
}

function BookingForm({ patient, catalog, apiFetch, onSubmit }) {
  const departments = catalog?.departments || [];
  const [department, setDepartment] = useState(departments[0]?.name || '');
  const [doctorId, setDoctorId] = useState(departments[0]?.doctors?.[0]?.id || '');
  const [appointmentType, setAppointmentType] = useState('In-person consultation');
  const [appointmentDate, setAppointmentDate] = useState(futureDate(2));
  const [appointmentTime, setAppointmentTime] = useState('');
  const [reason, setReason] = useState('');
  const [availableSlots, setAvailableSlots] = useState([]);
  const [availabilityBusy, setAvailabilityBusy] = useState(false);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const selectedDepartment = departments.find(item => item.name === department) || departments[0];
  const doctors = selectedDepartment?.doctors || [];

  useEffect(() => {
    if (!doctors.some(item => String(item.id) === String(doctorId))) {
      setDoctorId(doctors[0]?.id || '');
    }
  }, [department, catalog]);

  useEffect(() => {
    let active = true;
    if (!doctorId || !appointmentDate) {
      setAvailableSlots([]);
      return () => { active = false; };
    }
    setAvailabilityBusy(true);
    apiFetch(`/api/v1/hospital/availability?doctor_id=${doctorId}&appointment_date=${appointmentDate}`)
      .then(async response => {
        const body = await response.json();
        if (!response.ok) throw new Error(body.detail || 'Could not load appointment availability.');
        if (!active) return;
        const nextSlots = body.available_slots || [];
        setAvailableSlots(nextSlots);
        setAppointmentTime(current => nextSlots.includes(current) ? current : (nextSlots[0] || ''));
      })
      .catch(err => {
        if (active) {
          setAvailableSlots([]);
          setError(err.message || 'Could not load available times.');
        }
      })
      .finally(() => { if (active) setAvailabilityBusy(false); });
    return () => { active = false; };
  }, [doctorId, appointmentDate, apiFetch]);

  const submit = async event => {
    event.preventDefault();
    setError('');
    if (!patient.phone) {
      setError('Please add your phone number in My profile before booking.');
      return;
    }
    if (!doctorId || !appointmentTime) {
      setError('There are no available times for this doctor on the selected date.');
      return;
    }
    setBusy(true);
    try {
      await onSubmit({
        doctor_id: Number(doctorId),
        appointment_type: appointmentType,
        appointment_date: appointmentDate,
        appointment_time: appointmentTime,
        reason: reason.trim(),
      });
    } catch (err) {
      setError(err.message || 'The appointment could not be booked.');
    } finally {
      setBusy(false);
    }
  };

  return <div className="hospital-patient-content">
    <div className="hospital-booking-intro"><span className="hospital-eyebrow">PLAN YOUR VISIT</span><h2>Book an appointment</h2><p>Choose a department, specialist and a live available time slot.</p></div>
    <div className="hospital-booking-layout">
      <form className="hospital-booking-form" onSubmit={submit}>
        <div className="hospital-form-section-title"><span>01</span><div><b>Choose your care</b><small>Tell us what kind of appointment you need</small></div></div>
        <label>Department <select required value={department} onChange={event => setDepartment(event.target.value)}>{departments.map(item => <option key={item.name} value={item.name}>{item.name}</option>)}</select></label>
        <label>Preferred doctor <select required value={doctorId} onChange={event => setDoctorId(event.target.value)}>{doctors.map(item => <option key={item.id} value={item.id}>{item.name} · {item.specialty}</option>)}</select></label>
        <label>Appointment type <select value={appointmentType} onChange={event => setAppointmentType(event.target.value)}><option>In-person consultation</option><option>Follow-up visit</option><option>Diagnostic consultation</option></select></label>
        <div className="hospital-form-section-title second"><span>02</span><div><b>Select date & time</b><small>Availability updates when you change the doctor or date</small></div></div>
        <div className="hospital-form-two-col">
          <label>Appointment date <input type="date" min={todayISO()} max={futureDate(90)} value={appointmentDate} onChange={event => setAppointmentDate(event.target.value)} required /></label>
          <label>Available time
            <select value={appointmentTime} onChange={event => setAppointmentTime(event.target.value)} disabled={availabilityBusy || !availableSlots.length} required>
              {availabilityBusy && <option value="">Loading slots…</option>}
              {!availabilityBusy && !availableSlots.length && <option value="">No slots available</option>}
              {availableSlots.map(item => <option key={item}>{item}</option>)}
            </select>
          </label>
        </div>
        <label>Reason for visit <textarea rows="3" maxLength="500" value={reason} onChange={event => setReason(event.target.value)} placeholder="Briefly describe what you'd like the doctor to help with (optional)" /></label>
        {error && <div className="hospital-form-error" role="alert">{error}</div>}
        <button className="hospital-primary-button hospital-submit-booking" type="submit" disabled={busy || availabilityBusy || !availableSlots.length}>{busy ? 'Submitting request…' : 'Review & confirm booking'} <ArrowRight size={17} /></button>
        <p className="hospital-privacy-hint"><ShieldCheck size={14} /> Your request is saved securely and remains pending until reception confirms it.</p>
      </form>
      <aside className="hospital-booking-aside"><div className="hospital-aside-icon"><Stethoscope size={24} /></div><span className="hospital-eyebrow">YOUR VISIT SUMMARY</span><h3>Care starts here.</h3><p>Choose from the hospital's registered specialists. Only unbooked slots are shown.</p><div className="hospital-aside-line"><Clock3 size={16} /><span>Arrive 15 minutes before your visit</span></div><div className="hospital-aside-line"><MapPin size={16} /><span>CarePoint Main Center, New Cairo</span></div><div className="hospital-aside-contact"><b>Need assistance?</b><span>Call our booking desk</span><a href="tel:+2025550148">+20 2 5550 148</a></div></aside>
    </div>
  </div>;
}

function PatientAppointments({ appointments, onCancel, onReschedule }) {
  const [filter, setFilter] = useState('All');
  const filters = ['All', 'Pending', 'Confirmed', 'Completed', 'Cancelled'];
  const filtered = appointments.filter(item => filter === 'All' || item.status === filter)
    .sort((a, b) => (b.appointment_date + b.appointment_time).localeCompare(a.appointment_date + a.appointment_time));
  return <div className="hospital-patient-content">
    <div className="hospital-booking-intro"><span className="hospital-eyebrow">YOUR VISIT HISTORY</span><h2>My appointments</h2><p>Review upcoming visits, past appointments and booking status.</p></div>
    <div className="hospital-filter-tabs">{filters.map(item => <button key={item} className={filter === item ? 'active' : ''} onClick={() => setFilter(item)}>{item}<span>{item === 'All' ? appointments.length : appointments.filter(appt => appt.status === item).length}</span></button>)}</div>
    <div className="hospital-appointment-list">{filtered.length ? filtered.map(item => <AppointmentCard key={item.id} appointment={item} onCancel={onCancel} onReschedule={onReschedule} />) : <div className="hospital-empty-state"><span><CalendarDays size={24} /></span><h3>No {filter.toLowerCase()} appointments</h3><p>There's nothing to show in this category right now.</p></div>}</div>
  </div>;
}

function PatientProfile({ patient, apiFetch, onSaved }) {
  const [draft, setDraft] = useState({ full_name: patient.full_name || '', email: patient.email || '', phone: patient.phone || '', date_of_birth: patient.date_of_birth || '', emergency_contact: patient.emergency_contact || '' });
  const [saved, setSaved] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  useEffect(() => {
    setDraft({ full_name: patient.full_name || '', email: patient.email || '', phone: patient.phone || '', date_of_birth: patient.date_of_birth || '', emergency_contact: patient.emergency_contact || '' });
  }, [patient]);
  const update = (key, value) => { setSaved(false); setDraft(current => ({ ...current, [key]: value })); };
  const submit = async event => {
    event.preventDefault();
    setError('');
    setBusy(true);
    try {
      const response = await apiFetch('/api/v1/patient/profile', {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ...draft, date_of_birth: draft.date_of_birth || null }),
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail || 'Could not update profile.');
      onSaved(body.profile);
      setSaved(true);
    } catch (err) {
      setError(err.message || 'Could not update profile.');
    } finally {
      setBusy(false);
    }
  };
  return <div className="hospital-patient-content">
    <div className="hospital-booking-intro"><span className="hospital-eyebrow">ACCOUNT SETTINGS</span><h2>My profile</h2><p>Keep your contact details up to date so we can reach you about your visits.</p></div>
    <form className="hospital-profile-form" onSubmit={submit}>
      <div className="hospital-profile-cover"><span className="hospital-profile-large-avatar">{initials(draft.full_name)}</span><div><b>{draft.full_name || 'Your name'}</b><small>Patient account · Profile details</small></div><span className="hospital-profile-verified"><ShieldCheck size={14} /> Verified account</span></div>
      <div className="hospital-profile-fields">
        <label>Full name<input required minLength="2" value={draft.full_name} onChange={event => update('full_name', event.target.value)} placeholder="Your full name" /></label>
        <label>Email address<input required type="email" value={draft.email} onChange={event => update('email', event.target.value)} placeholder="you@example.com" /></label>
        <label>Phone number<input required type="tel" value={draft.phone} onChange={event => update('phone', event.target.value)} placeholder="+20 1X XXX XXXX" /></label>
        <label>Date of birth<input type="date" value={draft.date_of_birth} onChange={event => update('date_of_birth', event.target.value)} /></label>
        <label className="full-width">Emergency contact<input value={draft.emergency_contact} onChange={event => update('emergency_contact', event.target.value)} placeholder="Contact name and phone number (optional)" /></label>
      </div>
      {error && <div className="hospital-form-error" role="alert">{error}</div>}
      <div className="hospital-profile-form-footer">{saved && <span className="hospital-saved-note"><CheckCircle2 size={15} /> Profile saved to your account</span>}<button className="hospital-primary-button" type="submit" disabled={busy}><Check size={16} /> {busy ? 'Saving…' : 'Save changes'}</button></div>
    </form>
    <div className="hospital-profile-security"><ShieldCheck size={18} /><div><b>Profile & privacy</b><p>Your profile is linked to your secure account. Avoid storing detailed medical records in your contact fields.</p></div></div>
  </div>;
}

export function PatientPortal({ patient: initialPatient, apiFetch, onSignOut, theme, onSetTheme }) {
  const [patient, setPatient] = useState(initialPatient);
  const [appointments, setAppointments] = useState([]);
  const [catalog, setCatalog] = useState({ departments: [], time_slots: [] });
  const [active, setActive] = useState('overview');
  const [confirmation, setConfirmation] = useState(null);
  const [reschedule, setReschedule] = useState(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState('');
  const [actionError, setActionError] = useState('');
  const [busyId, setBusyId] = useState(null);
  const patientAppointments = useMemo(() => appointments, [appointments]);

  const loadPortalData = async () => {
    setLoading(true);
    setLoadError('');
    try {
      const [profileResponse, appointmentsResponse, catalogResponse] = await Promise.all([
        apiFetch('/api/v1/patient/profile'),
        apiFetch('/api/v1/patient/appointments'),
        apiFetch('/api/v1/hospital/catalog'),
      ]);
      const [profileBody, appointmentsBody, catalogBody] = await Promise.all([
        profileResponse.json(), appointmentsResponse.json(), catalogResponse.json(),
      ]);
      if (!profileResponse.ok) throw new Error(profileBody.detail || 'Could not load patient profile.');
      if (!appointmentsResponse.ok) throw new Error(appointmentsBody.detail || 'Could not load appointments.');
      if (!catalogResponse.ok) throw new Error(catalogBody.detail || 'Could not load hospital departments.');
      setPatient(profileBody.profile);
      setAppointments(appointmentsBody.items || []);
      setCatalog(catalogBody);
    } catch (err) {
      setLoadError(err.message || 'Could not load your patient space.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { loadPortalData(); }, []);

  const createAppointment = async details => {
    const response = await apiFetch('/api/v1/patient/appointments', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(details),
    });
    const body = await response.json();
    if (!response.ok) throw new Error(body.detail || 'The appointment could not be booked.');
    setAppointments(current => [body, ...current]);
    setConfirmation(body);
    setActive('appointments');
  };

  const updateAppointment = async (id, changes) => {
    setActionError('');
    setBusyId(id);
    try {
      const response = await apiFetch(`/api/v1/patient/appointments/${id}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(changes),
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail || 'Could not update appointment.');
      setAppointments(current => current.map(item => item.id === id ? body : item));
      setReschedule(null);
    } catch (err) {
      setActionError(err.message || 'Could not update appointment.');
    } finally {
      setBusyId(null);
    }
  };

  const cancelAppointment = id => updateAppointment(id, { status: 'Cancelled' });
  const startReschedule = item => { setReschedule({ id: item.id, appointment_date: item.appointment_date, appointment_time: item.appointment_time }); setActive('appointments'); };
  const saveReschedule = event => {
    event.preventDefault();
    if (!reschedule) return;
    updateAppointment(reschedule.id, { appointment_date: reschedule.appointment_date, appointment_time: reschedule.appointment_time });
  };
  const saveProfile = profile => setPatient(profile);

  if (loading) return <div className="loading-screen"><div className="loader-mark"><Activity size={28} /></div><div className="loading-title">Loading your patient space…</div></div>;
  if (loadError) return <div className="error-screen"><div className="error-card"><div className="error-icon"><Hospital size={25} /></div><h1>Patient portal unavailable</h1><p>{loadError}</p><button className="primary-button" onClick={loadPortalData}><Activity size={16} /> Try again</button><button className="hospital-text-button" onClick={onSignOut}>Sign out</button></div></div>;

  return <div className="hospital-patient-shell">
    <HospitalThemeDecorations />
    <PatientNav active={active} onChange={id => { setActive(id); setConfirmation(null); setReschedule(null); setActionError(''); }} onSignOut={onSignOut} patient={patient} />
    <main className="hospital-patient-main">
      <PatientHeader title={active === 'overview' ? 'Your care dashboard' : active === 'book' ? 'Book an appointment' : active === 'appointments' ? 'My appointments' : 'My profile'} subtitle={active === 'overview' ? 'A simple place to manage your hospital visits.' : active === 'book' ? 'Find the right specialist and reserve your visit.' : active === 'appointments' ? 'All your bookings, in one organised timeline.' : 'Your personal information and contact details.'} patient={patient} onSignOut={onSignOut} onProfile={() => setActive('profile')} theme={theme} onSetTheme={onSetTheme} />
      {confirmation && <div className="hospital-confirmation-banner"><CheckCircle2 size={20} /><div><b>Appointment request submitted</b><span>Your reference is {confirmation.reference_code}. The reception team will review your request.</span></div><button onClick={() => { setConfirmation(null); setActive('appointments'); }}>View booking <ArrowRight size={15} /></button><button className="dismiss" onClick={() => setConfirmation(null)} aria-label="Dismiss"><X size={16} /></button></div>}
      {actionError && <div className="hospital-form-error" role="alert">{actionError}</div>}
      {active === 'overview' && <PatientOverview patient={patient} appointments={patientAppointments} onNavigate={setActive} onCancel={cancelAppointment} onReschedule={startReschedule} />}
      {active === 'book' && <BookingForm patient={patient} catalog={catalog} apiFetch={apiFetch} onSubmit={createAppointment} />}
      {active === 'appointments' && <div>
        {reschedule && <form className="hospital-reschedule-panel" onSubmit={saveReschedule}><div><b>Reschedule appointment</b><small>Choose a new date and time. The request returns to pending review.</small></div><input aria-label="New appointment date" type="date" min={todayISO()} max={futureDate(90)} required value={reschedule.appointment_date} onChange={event => setReschedule({ ...reschedule, appointment_date: event.target.value })} /><select aria-label="New appointment time" value={reschedule.appointment_time} onChange={event => setReschedule({ ...reschedule, appointment_time: event.target.value })}>{catalog.time_slots.map(item => <option key={item}>{item}</option>)}</select><button className="hospital-primary-button" type="submit" disabled={busyId === reschedule.id}>Save new time</button><button type="button" className="hospital-icon-button" onClick={() => setReschedule(null)}><X size={16} /></button></form>}
        <PatientAppointments appointments={patientAppointments} onCancel={cancelAppointment} onReschedule={startReschedule} />
      </div>}
      {active === 'profile' && <PatientProfile patient={patient} apiFetch={apiFetch} onSaved={saveProfile} />}
      <footer className="hospital-patient-footer"><span>CAREPOINT+ · PATIENT SERVICES</span><span>For emergencies, contact local emergency services.</span></footer>
    </main>
  </div>;
}


function ReceptionNav({ staff, onSignOut }) {
  return (
    <aside className="hospital-patient-sidebar reception-sidebar">
      <HospitalBrand />
      <div className="hospital-nav-caption">RECEPTION SPACE</div>
      <nav className="hospital-patient-nav" aria-label="Reception navigation">
        <button type="button" className="active" aria-current="page">
          <ClipboardList size={18} />
          <span>Appointment management</span>
          <i />
        </button>
      </nav>
      <div className="hospital-sidebar-help">
        <span><ShieldCheck size={18} /></span>
        <b>Front desk workspace</b>
        <p>Review online requests, register walk-in patients and keep the clinic schedule up to date.</p>
      </div>
      <div className="hospital-sidebar-patient">
        <span className="hospital-avatar">{initials(staff.full_name)}</span>
        <span className="hospital-sidebar-patient-meta">
          <b>{staff.full_name || 'Reception staff'}</b>
          <small>Reception staff</small>
        </span>
        <button type="button" title="Sign out" aria-label="Sign out" onClick={onSignOut}>
          <LogOut size={16} />
        </button>
      </div>
    </aside>
  );
}

export function ReceptionPortal({ staff, apiFetch, onSignOut, theme, onSetTheme }) {
  return (
    <div className="hospital-patient-shell reception-shell">
      <HospitalThemeDecorations />
      <ReceptionNav staff={staff} onSignOut={onSignOut} />
      <main className="hospital-patient-main reception-main">
        <header className="hospital-patient-header">
          <div>
            <div className="hospital-eyebrow">CAREPOINT+ · RECEPTION</div>
            <h1>Reception workspace</h1>
            <p>Manage patient bookings and the daily clinic schedule.</p>
          </div>
          <div className="hospital-header-actions">
            <span className="hospital-header-date">
              <CalendarDays size={15} />
              {formatDate(todayISO(), { weekday: 'short', month: 'short', day: 'numeric' })}
            </span>
            <div className="hospital-theme-options" role="group" aria-label="Choose appearance theme">
              <button
                type="button"
                className={theme === 'classic' ? 'hospital-theme-option active' : 'hospital-theme-option'}
                aria-pressed={theme === 'classic'}
                onClick={() => onSetTheme('classic')}
              >🌙 Classic</button>
              <button
                type="button"
                className={theme === 'pink' ? 'hospital-theme-option active' : 'hospital-theme-option'}
                aria-pressed={theme === 'pink'}
                onClick={() => onSetTheme('pink')}
              >🎀 Pink Bow</button>
            </div>
            <button className="hospital-mobile-signout" type="button" onClick={onSignOut} title="Sign out" aria-label="Sign out">
              <LogOut size={17} />
            </button>
          </div>
        </header>
        <AppointmentsWorkspace apiFetch={apiFetch} />
        <footer className="hospital-patient-footer">
          <span>CAREPOINT+ · RECEPTION SERVICES</span>
          <span>Use patient records only for authorised booking and scheduling tasks.</span>
        </footer>
      </main>
    </div>
  );
}

function ReceptionBookingDialog({ apiFetch, onClose, onCreated }) {
  const [catalog, setCatalog] = useState({ departments: [], time_slots: [] });
  const [catalogLoading, setCatalogLoading] = useState(true);
  const [mode, setMode] = useState('existing');
  const [patientSearch, setPatientSearch] = useState('');
  const [patientResults, setPatientResults] = useState([]);
  const [selectedPatient, setSelectedPatient] = useState(null);
  const [newPatient, setNewPatient] = useState({
    full_name: '', phone: '', email: '', date_of_birth: '', emergency_contact: '',
  });
  const [booking, setBooking] = useState({
    department: '', doctor_id: '', appointment_date: todayISO(),
    appointment_time: '', appointment_type: 'In-person consultation', reason: '',
  });
  const [availableSlots, setAvailableSlots] = useState([]);
  const [searching, setSearching] = useState(false);
  const [loadingSlots, setLoadingSlots] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    apiFetch('/api/v1/hospital/catalog')
      .then(async response => {
        const body = await response.json();
        if (!response.ok) throw new Error(body.detail || 'Could not load doctors and departments.');
        if (active) {
          setCatalog(body);
          setBooking(current => ({ ...current, department: body.departments?.[0]?.name || '' }));
        }
      })
      .catch(err => { if (active) setError(err.message || 'Could not load the hospital catalog.'); })
      .finally(() => { if (active) setCatalogLoading(false); });
    return () => { active = false; };
  }, []);

  useEffect(() => {
    let active = true;
    if (!booking.doctor_id || !booking.appointment_date) {
      setAvailableSlots([]);
      return () => { active = false; };
    }
    setLoadingSlots(true);
    setAvailableSlots([]);
    apiFetch('/api/v1/hospital/availability?doctor_id=' + encodeURIComponent(booking.doctor_id)
      + '&appointment_date=' + encodeURIComponent(booking.appointment_date))
      .then(async response => {
        const body = await response.json();
        if (!response.ok) throw new Error(body.detail || 'Could not load available times.');
        if (active) setAvailableSlots(body.available_slots || []);
      })
      .catch(err => { if (active) setError(err.message || 'Could not load available times.'); })
      .finally(() => { if (active) setLoadingSlots(false); });
    return () => { active = false; };
  }, [booking.doctor_id, booking.appointment_date]);

  const department = catalog.departments.find(item => item.name === booking.department);
  const doctors = department?.doctors || [];

  const searchPatients = async event => {
    event.preventDefault();
    const term = patientSearch.trim();
    if (term.length < 2) {
      setError('Enter at least two characters to search for a patient.');
      return;
    }
    setSearching(true);
    setError('');
    setSelectedPatient(null);
    try {
      const response = await apiFetch('/api/v1/reception/patients?query=' + encodeURIComponent(term));
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail || 'Could not search patient records.');
      setPatientResults(body.items || []);
    } catch (err) {
      setError(err.message || 'Could not search patient records.');
    } finally {
      setSearching(false);
    }
  };

  const updateNewPatient = (key, value) => {
    setNewPatient(current => ({ ...current, [key]: value }));
  };
  const updateBooking = (key, value) => {
    setError('');
    setBooking(current => ({ ...current, [key]: value }));
  };

  const submit = async event => {
    event.preventDefault();
    setError('');
    if (mode === 'existing' && !selectedPatient) {
      setError('Search and select an existing patient, or switch to New patient.');
      return;
    }
    if (!booking.doctor_id || !booking.appointment_time) {
      setError('Choose a doctor, date and available appointment time.');
      return;
    }
    setBusy(true);
    const details = {
      doctor_id: Number(booking.doctor_id),
      appointment_date: booking.appointment_date,
      appointment_time: booking.appointment_time,
      appointment_type: booking.appointment_type,
      reason: booking.reason.trim(),
    };
    if (mode === 'existing') {
      details.patient_id = selectedPatient.id;
      details.patient_phone = selectedPatient.phone || null;
    } else {
      details.patient_full_name = newPatient.full_name.trim();
      details.patient_phone = newPatient.phone.trim();
      details.patient_email = newPatient.email.trim() || null;
      details.patient_date_of_birth = newPatient.date_of_birth || null;
      details.patient_emergency_contact = newPatient.emergency_contact.trim() || null;
    }
    try {
      const response = await apiFetch('/api/v1/reception/appointments', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(details),
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail || 'Could not create the appointment.');
      onCreated(body);
    } catch (err) {
      setError(err.message || 'Could not create the appointment.');
    } finally {
      setBusy(false);
    }
  };

  return <div className="reception-booking-backdrop" role="presentation" onMouseDown={event => { if (event.target === event.currentTarget && !busy) onClose(); }}>
    <section className="reception-booking-dialog" role="dialog" aria-modal="true" aria-labelledby="reception-booking-title">
      <div className="reception-booking-header">
        <div><span className="hospital-eyebrow">FRONT DESK · IN-PERSON</span><h2 id="reception-booking-title">Create an appointment</h2><p>Book a visit for a patient who is at the hospital.</p></div>
        <button className="hospital-icon-button" type="button" onClick={onClose} disabled={busy} aria-label="Close booking form"><X size={18} /></button>
      </div>
      <form onSubmit={submit}>
        <div className="reception-booking-section">
          <div className="reception-booking-section-title"><span>01</span><div><b>Patient details</b><small>Find an existing patient or create a new profile.</small></div></div>
          <div className="reception-booking-tabs">
            <button type="button" className={mode === 'existing' ? 'active' : ''} onClick={() => { setMode('existing'); setError(''); }}>Existing patient</button>
            <button type="button" className={mode === 'new' ? 'active' : ''} onClick={() => { setMode('new'); setSelectedPatient(null); setError(''); }}>New patient</button>
          </div>
          {mode === 'existing' ? <div className="reception-patient-lookup">
            <div className="reception-inline-search"><label className="reception-field"><span>Patient name, phone or email</span><input value={patientSearch} onChange={event => setPatientSearch(event.target.value)} placeholder="e.g. Mariam or +20 100..." /></label><button type="button" className="hospital-primary-button" onClick={searchPatients} disabled={searching}><Search size={15} /> {searching ? 'Searching…' : 'Search'}</button></div>
            {selectedPatient && <div className="reception-selected-patient"><span className="hospital-avatar">{initials(selectedPatient.full_name)}</span><div><b>{selectedPatient.full_name}</b><small>{selectedPatient.phone || 'No phone saved'}{selectedPatient.email ? ' · ' + selectedPatient.email : ''}</small></div><button type="button" onClick={() => setSelectedPatient(null)} aria-label="Remove selected patient"><X size={15} /></button></div>}
            {!selectedPatient && patientResults.length > 0 && <div className="reception-patient-results">{patientResults.map(item => <button key={item.id} type="button" onClick={() => { setSelectedPatient(item); setPatientResults([]); setError(''); }}><span className="hospital-avatar">{initials(item.full_name)}</span><span><b>{item.full_name}</b><small>{item.phone || 'No phone'}{item.email ? ' · ' + item.email : ''}</small></span><ArrowRight size={15} /></button>)}</div>}
            {!selectedPatient && patientSearch.trim().length >= 2 && !searching && patientResults.length === 0 && <p className="reception-helper">No patients in the current results. Search again or switch to New patient.</p>}
          </div> : <div className="reception-form-grid">
            <label className="reception-field"><span>Full name *</span><input required minLength="2" maxLength="160" value={newPatient.full_name} onChange={event => updateNewPatient('full_name', event.target.value)} placeholder="Patient's full name" /></label>
            <label className="reception-field"><span>Phone number *</span><input required minLength="7" type="tel" value={newPatient.phone} onChange={event => updateNewPatient('phone', event.target.value)} placeholder="+20 1X XXX XXXX" /></label>
            <label className="reception-field"><span>Email address (optional)</span><input type="email" value={newPatient.email} onChange={event => updateNewPatient('email', event.target.value)} placeholder="patient@example.com" /></label>
            <label className="reception-field"><span>Date of birth (optional)</span><input type="date" max={todayISO()} value={newPatient.date_of_birth} onChange={event => updateNewPatient('date_of_birth', event.target.value)} /></label>
            <label className="reception-field reception-full-width"><span>Emergency contact (optional)</span><input value={newPatient.emergency_contact} onChange={event => updateNewPatient('emergency_contact', event.target.value)} placeholder="Contact name and phone number" /></label>
            <div className="reception-no-login-note"><ShieldCheck size={16} /><span>This creates a hospital patient record only. No patient portal login is enabled or sent.</span></div>
          </div>}
        </div>
        <div className="reception-booking-section">
          <div className="reception-booking-section-title"><span>02</span><div><b>Appointment details</b><small>Choose the specialist and an available time.</small></div></div>
          {catalogLoading ? <div className="reception-catalog-loading"><Activity size={17} /> Loading departments and doctors…</div> : <div className="reception-form-grid">
            <label className="reception-field"><span>Department *</span><select required value={booking.department} onChange={event => setBooking(current => ({ ...current, department: event.target.value, doctor_id: '', appointment_time: '' }))}><option value="">Choose a department</option>{catalog.departments.map(item => <option key={item.name} value={item.name}>{item.name}</option>)}</select></label>
            <label className="reception-field"><span>Doctor *</span><select required value={booking.doctor_id} onChange={event => updateBooking('doctor_id', event.target.value)}><option value="">Choose a doctor</option>{doctors.map(item => <option key={item.id} value={item.id}>{item.name} · {item.specialty}</option>)}</select></label>
            <label className="reception-field"><span>Appointment date *</span><input required type="date" min={todayISO()} max={futureDate(90)} value={booking.appointment_date} onChange={event => updateBooking('appointment_date', event.target.value)} /></label>
            <label className="reception-field"><span>Available time *</span><select required value={booking.appointment_time} onChange={event => updateBooking('appointment_time', event.target.value)} disabled={!booking.doctor_id || !booking.appointment_date || loadingSlots}><option value="">{loadingSlots ? 'Checking availability…' : 'Choose an available time'}</option>{availableSlots.map(slot => <option key={slot} value={slot}>{slot}</option>)}</select></label>
            <label className="reception-field"><span>Visit type</span><select value={booking.appointment_type} onChange={event => updateBooking('appointment_type', event.target.value)}><option>In-person consultation</option><option>Follow-up visit</option><option>Diagnostic consultation</option></select></label>
            <label className="reception-field reception-full-width"><span>Reason for visit (optional)</span><textarea rows="2" maxLength="500" value={booking.reason} onChange={event => updateBooking('reason', event.target.value)} placeholder="Brief reason for the appointment" /></label>
            {booking.doctor_id && booking.appointment_date && !loadingSlots && <div className="reception-availability-note"><Clock3 size={15} /> {availableSlots.length ? availableSlots.length + ' appointment times available' : 'No appointment times available for this date. Try another day.'}</div>}
          </div>}
        </div>
        {error && <div className="hospital-form-error" role="alert">{error}</div>}
        <div className="reception-booking-footer"><span><CheckCircle2 size={15} /> In-person appointments are confirmed immediately.</span><div><button type="button" className="hospital-secondary-button" onClick={onClose} disabled={busy}>Cancel</button><button type="submit" className="hospital-primary-button" disabled={busy || catalogLoading}><CalendarCheck size={16} /> {busy ? 'Saving booking…' : 'Confirm appointment'}</button></div></div>
      </form>
    </section>
  </div>;
}

export function AppointmentsWorkspace({ apiFetch }) {
  const [filter, setFilter] = useState('All');
  const [search, setSearch] = useState('');
  const [appointments, setAppointments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [busyId, setBusyId] = useState(null);
  const [bookingOpen, setBookingOpen] = useState(false);
  const filters = ['All', 'Pending', 'Confirmed', 'Completed', 'Cancelled'];

  const loadAppointments = async () => {
    setLoading(true);
    setError('');
    try {
      const response = await apiFetch('/api/v1/appointments?page=1&page_size=250');
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail || 'Could not load appointment requests.');
      setAppointments(body.items || []);
    } catch (err) {
      setError(err.message || 'Could not load appointment requests.');
    } finally {
      setLoading(false);
    }
  };
  useEffect(() => { loadAppointments(); }, []);

  const count = status => appointments.filter(item => item.status === status).length;
  const sorted = appointments.filter(item => filter === 'All' || item.status === filter)
    .filter(item => [item.patient_name, item.patient_email, item.patient_phone, item.department, item.doctor, item.reference_code].join(' ').toLowerCase().includes(search.toLowerCase()))
    .sort((a, b) => (a.appointment_date + a.appointment_time).localeCompare(b.appointment_date + b.appointment_time));

  const setStatus = async (item, status) => {
    setError('');
    setSuccess('');
    setBusyId(item.id);
    try {
      const response = await apiFetch(`/api/v1/appointments/${item.id}/status`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ status }),
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail || 'Could not update booking status.');
      setAppointments(current => current.map(row => row.id === item.id ? body : row));
    } catch (err) {
      setError(err.message || 'Could not update booking status.');
    } finally {
      setBusyId(null);
    }
  };

  const handleCreated = item => {
    setAppointments(current => [item, ...current.filter(row => row.id !== item.id)]);
    setBookingOpen(false);
    setFilter('All');
    setSearch('');
    setSuccess('Appointment ' + item.reference_code + ' has been confirmed.');
  };

  return <div className="hospital-ops-page">
    <div className="hospital-ops-heading"><div><span className="hospital-eyebrow">RECEPTION WORKSPACE</span><h2>Appointment management</h2><p>Review online requests and book patients directly at the hospital.</p></div><div className="hospital-ops-heading-actions"><button className="hospital-secondary-button" onClick={loadAppointments}><Activity size={15} /> Refresh</button><button className="hospital-primary-button" onClick={() => { setError(''); setSuccess(''); setBookingOpen(true); }}><Plus size={16} /> New in-person booking</button></div></div>
    <div className="hospital-ops-stats">
      <div><span className="ops-stat-icon"><ClipboardList size={18} /></span><small>Total bookings</small><b>{appointments.length}</b></div>
      <div><span className="ops-stat-icon pending"><Clock3 size={18} /></span><small>Pending review</small><b>{count('Pending')}</b></div>
      <div><span className="ops-stat-icon confirmed"><CheckCircle2 size={18} /></span><small>Confirmed</small><b>{count('Confirmed')}</b></div>
      <div><span className="ops-stat-icon complete"><CalendarCheck size={18} /></span><small>Completed</small><b>{count('Completed')}</b></div>
    </div>
    <section className="hospital-ops-panel"><div className="hospital-ops-toolbar"><div><h3>Appointment requests</h3><p>Live bookings stored in the hospital database</p></div><label className="hospital-ops-search"><Search size={16} /><input value={search} onChange={event => setSearch(event.target.value)} placeholder="Search patient, phone, reference, doctor or department" /></label></div>
      <div className="hospital-ops-filters">{filters.map(item => <button key={item} className={filter === item ? 'active' : ''} onClick={() => setFilter(item)}>{item}<span>{item === 'All' ? appointments.length : count(item)}</span></button>)}</div>
      {error && <div className="hospital-form-error" role="alert">{error}</div>}
      {success && <div className="reception-success-note" role="status"><CheckCircle2 size={17} /> {success}<button type="button" onClick={() => setSuccess('')} aria-label="Dismiss"><X size={15} /></button></div>}
      <div className="hospital-ops-table-wrap"><table className="hospital-ops-table"><thead><tr><th>Patient</th><th>Department & doctor</th><th>Appointment date</th><th>Visit type</th><th>Source</th><th>Status</th><th>Actions</th></tr></thead><tbody>
        {sorted.map(item => <tr key={item.id}><td><div className="hospital-table-patient"><span className="hospital-avatar">{initials(item.patient_name)}</span><span><b>{item.patient_name}</b><small>{item.patient_phone || item.patient_email || 'No contact saved'}</small><small>{item.reference_code}</small></span></div></td><td><b>{item.department}</b><small className="hospital-table-sub">{item.doctor}</small></td><td><b>{formatDate(item.appointment_date, { month: 'short', day: 'numeric', year: 'numeric' })}</b><small className="hospital-table-sub">{item.appointment_time}</small></td><td>{item.appointment_type}</td><td><span className={'hospital-source-pill ' + (item.booking_source === 'in_person' ? 'in-person' : 'online')}>{item.booking_source === 'in_person' ? 'In-person' : 'Online'}</span>{item.created_by_name && <small className="hospital-table-sub">By {item.created_by_name}</small>}</td><td><span className={statusClass(item.status)}>{item.status}</span></td><td><div className="hospital-table-actions">
          {item.status === 'Pending' && <><button title="Confirm appointment" disabled={busyId === item.id} onClick={() => setStatus(item, 'Confirmed')}><Check size={15} /></button><button title="Cancel appointment" className="cancel" disabled={busyId === item.id} onClick={() => setStatus(item, 'Cancelled')}><X size={15} /></button></>}
          {item.status === 'Confirmed' && <><button title="Mark as completed" disabled={busyId === item.id} onClick={() => setStatus(item, 'Completed')}><CheckCircle2 size={15} /></button><button title="Cancel appointment" className="cancel" disabled={busyId === item.id} onClick={() => setStatus(item, 'Cancelled')}><X size={15} /></button></>}
          {item.status === 'Cancelled' && <button title="Reopen as pending" disabled={busyId === item.id} onClick={() => setStatus(item, 'Pending')}><ArrowRight size={15} /></button>}
        </div></td></tr>)}
      </tbody></table>{loading && <div className="hospital-ops-empty"><Activity size={24} /><b>Loading appointments…</b></div>}{!loading && !sorted.length && <div className="hospital-ops-empty"><CalendarDays size={26} /><b>No appointments found</b><span>Try changing the status filter or search term.</span></div>}</div>
    </section>
    <div className="hospital-ops-note"><ShieldCheck size={17} /><span><b>Shared hospital records:</b> booking changes are saved to the central database and are visible to the patient and reception team. Each booking records whether it came from the online portal or the front desk.</span></div>
    {bookingOpen && <ReceptionBookingDialog apiFetch={apiFetch} onClose={() => setBookingOpen(false)} onCreated={handleCreated} />}
  </div>;
}
