import { appointmentActionReason, appointmentActions, generatePreVisitSummary, listAppointments, transition, type Appointment, type AppointmentAction } from '../lib/appointments';
import { type SoapReport, type SignedSoap, addSoapAddendum, generateSoapDraft, getDoctorSoap, signSoap, updateSoap } from '../lib/soap';
import { calendarHours, moveCalendarDate, monthGridDates, weekDates, type CalendarView } from '../lib/calendar';
import { showAvatar } from '../lib/avatar';
function renderSoap(
  editor: HTMLElement, trigger: HTMLButtonElement, report: SoapReport,
  addenda: SignedSoap['addenda'], narrative?: string | null,
) {
  const signed = report.status === 'signed';
  editor.replaceChildren();
  editor.dataset.dirty = 'false';
  trigger.textContent = signed ? 'View signed SOAP report' : 'View/Edit SOAP draft';
  function paragraph(text: string) {
    const p = document.createElement('p');
    p.textContent = text;
    editor.append(p);
    return p;
  }
  function action(text: string) {
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = text;
    editor.append(button);
    return button;
  }
  const fields = ['subjective', 'objective', 'assessment', 'plan'] as const;
  if (signed) {
    paragraph('Signed SOAP report' + (report.signed_at ? ' · ' + new Date(report.signed_at).toLocaleString() : ''));
    for (const key of fields) {
      paragraph(key[0].toUpperCase() + key.slice(1) + ': ' + (report[key] || 'Not documented'));
    }
    for (const item of addenda) {
      paragraph('Addendum (' + new Date(item.created_at).toLocaleString() + '): ' + item.content);
    }
    action('Add addendum').dataset.addendum = report.appointment_id;
    return;
  }
  paragraph('Draft SOAP report — review before signing');
  const inputs = fields.map(key => {
    const label = document.createElement('label');
    label.textContent = key[0].toUpperCase() + key.slice(1);
    const field = document.createElement('textarea');
    field.dataset.field = key;
    field.rows = 3;
    field.value = report[key] ?? '';
    field.style.width = '100%';
    label.append(field);
    editor.append(label);
    return field;
  });
  if (narrative !== undefined) paragraph(narrative || 'AI narrative unavailable.');
  const status = paragraph('');
  status.setAttribute('role', 'status');
  const save = action('Save draft');
  const sign = action('Review and sign');
  function lock(busy: boolean) {
    for (const field of inputs) field.readOnly = busy;
    trigger.disabled = save.disabled = busy;
    sign.disabled = busy || editor.dataset.dirty === 'true';
  }
  for (const field of inputs) field.oninput = () => {
    editor.dataset.dirty = 'true';
    sign.disabled = true;
    status.textContent = 'Save changes before signing.';
  };
  save.onclick = async () => {
    lock(true);
    status.textContent = 'Saving…';
    try {
      const data = Object.fromEntries(inputs.map(field => [field.dataset.field!, field.value]));
      const saved = await updateSoap(report.appointment_id, data);
      inputs.forEach((field, i) => { field.value = saved[fields[i]] ?? ''; });
      editor.dataset.dirty = 'false';
      status.textContent = 'Draft saved.';
    } catch {
      status.textContent = 'Save failed. Your edits are still here. Try again.';
    } finally { lock(false); }
  };
  sign.onclick = async () => {
    if (sign.disabled || !window.confirm('Sign this SOAP report? Signed reports cannot be edited.')) return;
    lock(true);
    status.textContent = 'Signing…';
    try {
      const signedReport = await signSoap(report.appointment_id);
      if (signedReport.status !== 'signed') throw new Error('Unconfirmed signature');
      renderSoap(editor, trigger, signedReport, addenda);
    } catch {
      status.textContent = 'Signature unconfirmed. Reopen the report to check its status.';
    } finally { lock(false); }
  };
}

const calendar = document.querySelector<HTMLElement>('#calendar')!;
const agenda = document.querySelector<HTMLElement>('#agenda')!;
const feedback = document.querySelector<HTMLElement>('#feedback')!;
const title = document.querySelector<HTMLElement>('#calendar-title')!;
const viewSelect = document.querySelector<HTMLSelectElement>('#calendar-view')!;
const dialog = document.querySelector<HTMLDialogElement>('#appointment-dialog')!;
const detail = document.querySelector<HTMLElement>('#appointment-detail')!;
const actions = document.querySelector<HTMLElement>('#appointment-actions')!;
let cursor = new Date();
let appointments: Appointment[] = [];

const localKey = (date: Date): string => {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
};
const atLocalNoon = (key: string): Date => new Date(`${key}T12:00:00`);
const formatTime = (value: string): string => new Intl.DateTimeFormat(undefined, {
  hour: 'numeric', minute: '2-digit', timeZone: Intl.DateTimeFormat().resolvedOptions().timeZone,
}).format(new Date(value));
const formatDate = (date: Date, options: Intl.DateTimeFormatOptions = { weekday: 'short', month: 'short', day: 'numeric' }): string =>
  new Intl.DateTimeFormat(undefined, { ...options, timeZone: Intl.DateTimeFormat().resolvedOptions().timeZone }).format(date);
const inDay = (appointment: Appointment, key: string): boolean => localKey(new Date(appointment.start_at)) === key;

function viewRange(): { start: Date; end: Date } {
  const view = viewSelect.value as CalendarView;
  if (view === 'month') return { start: new Date(cursor.getFullYear(), cursor.getMonth(), 1, 0), end: new Date(cursor.getFullYear(), cursor.getMonth() + 1, 0, 23, 59, 59, 999) };
  if (view === 'week') {
    const start = weekDates(cursor)[0];
    start.setHours(0, 0, 0, 0);
    const end = new Date(start);
    end.setDate(end.getDate() + 6);
    end.setHours(23, 59, 59, 999);
    return { start, end };
  }
  const start = new Date(cursor.getFullYear(), cursor.getMonth(), cursor.getDate(), 0);
  const end = new Date(cursor.getFullYear(), cursor.getMonth(), cursor.getDate(), 23, 59, 59);
  return { start, end };
}

function visibleAppointments(): Appointment[] {
  const { start, end } = viewRange();
  return appointments.filter((item) => {
    const date = new Date(item.start_at);
    return date >= start && date <= end;
  }).sort((a, b) => a.start_at.localeCompare(b.start_at));
}

function eventButton(item: Appointment, compact = false): string {
  return `<button type="button" class="appointment-event status-${item.status}${compact ? ' compact' : ''}" data-appointment="${item.id}" aria-label="${formatTime(item.start_at)} appointment, ${item.status}"><time>${formatTime(item.start_at)}</time><span>${item.status.replace('_', ' ')}</span><small>${item.consultation_type}</small></button>`;
}

function paintMonth(): void {
  const month = cursor.getMonth();
  const labels = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
  const cells = monthGridDates(cursor).map((date) => {
    const key = localKey(date);
    const outside = date.getMonth() !== month;
    const events = appointments.filter((item) => inDay(item, key));
    return `<section class="month-cell${outside ? ' outside-month' : ''}${key === localKey(cursor) ? ' selected-day' : ''}"><button class="calendar-date" type="button" data-date="${key}" aria-label="Show appointments for ${formatDate(date)}">${date.getDate()}</button><div class="month-events">${events.slice(0, 3).map((item) => eventButton(item, true)).join('')}${events.length > 3 ? `<small>+${events.length - 3} more</small>` : ''}</div></section>`;
  }).join('');
  calendar.innerHTML = `<div class="month-grid">${labels.map((label) => `<div class="weekday-label">${label}</div>`).join('')}${cells}</div>`;
  title.textContent = new Intl.DateTimeFormat(undefined, { month: 'long', year: 'numeric' }).format(cursor);
}

function paintTimeline(days: Date[]): void {
  const columns = days.map((date) => {
    const key = localKey(date);
    const dayEvents = appointments.filter((item) => inDay(item, key));
    const events = dayEvents.map((item) => {
      const start = new Date(item.start_at);
      const minutes = start.getHours() * 60 + start.getMinutes();
      const duration = Math.max(30, (new Date(item.end_at).getTime() - start.getTime()) / 60_000);
      const top = (minutes / 60) * 48;
      const height = Math.max(42, duration * 0.8);
      return `<div class="timeline-event" style="top:${top}px;height:${height}px">${eventButton(item)}</div>`;
    }).join('');
    return `<section class="timeline-day"><button class="timeline-day-heading" type="button" data-date="${key}">${formatDate(date)}</button><div class="timeline-track">${calendarHours().map((hour) => `<div class="hour-line">${days.length === 1 ? `<span>${String(hour).padStart(2, '0')}:00</span>` : ''}</div>`).join('')}${events}</div></section>`;
  }).join('');
  calendar.innerHTML = `<div class="timeline-grid ${days.length === 1 ? 'single-day' : 'multi-day'}">${columns}</div>`;
}

function paint(): void {
  const view = viewSelect.value as CalendarView;
  if (view === 'month') paintMonth();
  else if (view === 'week') {
    const dates = weekDates(cursor);
    title.textContent = `${formatDate(dates[0], { month: 'short', day: 'numeric' })} – ${formatDate(dates[6], { month: 'short', day: 'numeric', year: 'numeric' })}`;
    paintTimeline(dates);
  } else {
    title.textContent = formatDate(cursor, { weekday: 'long', month: 'long', day: 'numeric', year: 'numeric' });
    paintTimeline([cursor]);
  }
  const selected = visibleAppointments();
  agenda.innerHTML = selected.length ? selected.map((item) => `<article class="agenda-item glass-panel"><button class="agenda-open" type="button" data-appointment="${item.id}"><time>${formatDate(new Date(item.start_at))} · ${formatTime(item.start_at)}</time><span class="status-pill status-${item.status}">${item.status.replace('_', ' ')}</span><span>${item.consultation_type}</span></button></article>`).join('') : '<p class="muted">No appointments in this period.</p>';
}

async function openAppointment(item: Appointment): Promise<void> {
  detail.innerHTML = `<p class="eyebrow">APPOINTMENT DETAILS</p><h3>${formatDate(new Date(item.start_at), { weekday: 'long', month: 'long', day: 'numeric', year: 'numeric' })}</h3><p>${formatTime(item.start_at)} – ${formatTime(item.end_at)} · ${Intl.DateTimeFormat().resolvedOptions().timeZone}</p><p>Status: <span class="status-pill status-${item.status}">${item.status.replace('_', ' ')}</span></p><p>Consultation: ${item.consultation_type}</p><p>Appointment reference: <code>${item.id}</code></p>`;
  const now = Date.now();
  const permitted = appointmentActions(item, now);
  const startReason = appointmentActionReason(item, 'start', now);
  const unavailable = startReason && !permitted.includes('start')
    ? `<button type="button" class="btn-primary" disabled title="${startReason}">start unavailable</button><small class="muted">${startReason}</small>`
    : '';
  let existingSoap = null;
  if (item.status === 'completed') { try { existingSoap = await getDoctorSoap(item.id); } catch (error) { if (!(error instanceof Error && error.message.includes('404'))) feedback.textContent = 'Unable to load SOAP report.'; } }
  const soap = item.status === 'completed' ? existingSoap ? `<button type="button" class="btn-primary" data-view-soap="${item.id}">${existingSoap.report.status === 'signed' ? 'View signed SOAP report' : 'View/Edit SOAP draft'}</button><div id="soap-editor" class="glass-panel" hidden></div>` : `<button type="button" class="btn-primary" data-soap="${item.id}">Generate AI SOAP draft</button><div id="soap-editor" class="glass-panel" hidden></div>` : '';
  actions.innerHTML = `<a class="button secondary" href="/doctor/patient-records?patient_id=${encodeURIComponent(item.patient_id)}&appointment_id=${encodeURIComponent(item.id)}">View patient records</a><button type="button" class="btn-primary" data-summary="${item.id}">Generate AI pre-visit summary</button><div id="previsit-summary" class="glass-panel" hidden></div>${soap}${unavailable}` + permitted.map((action) => `<button type="button" class="${action === 'cancel' ? 'btn-secondary' : 'btn-primary'}" data-action="${action}" data-id="${item.id}">${action.replace('-', ' ')}</button>`).join('');
  dialog.showModal();
  const avatar = document.createElement("span");
  avatar.setAttribute("aria-hidden", "true");
  detail.prepend(avatar);
  void showAvatar(avatar, item.patient_id, "Patient");
}

async function load(): Promise<void> {
  feedback.textContent = 'Restoring your session and loading appointments…';
  try {
    const page = await listAppointments('?page_size=100');
    appointments = page.items;
    feedback.textContent = `${page.total} appointment${page.total === 1 ? '' : 's'} · ${Intl.DateTimeFormat().resolvedOptions().timeZone}`;
    paint();
  } catch (error) {
    feedback.textContent = error instanceof Error ? error.message : 'Unable to load appointments.';
  }
}

function movePeriod(direction: number): void {
  const view = viewSelect.value as CalendarView;
  cursor = moveCalendarDate(cursor, view, direction);
  paint();
}

document.querySelector('#previous')?.addEventListener('click', () => movePeriod(-1));
document.querySelector('#next')?.addEventListener('click', () => movePeriod(1));
document.querySelector('#today')?.addEventListener('click', () => { cursor = new Date(); paint(); });
viewSelect.addEventListener('change', paint);
calendar.addEventListener('click', (event) => {
  const target = event.target as HTMLElement;
  const dateButton = target.closest<HTMLButtonElement>('[data-date]');
  const appointmentButton = target.closest<HTMLButtonElement>('[data-appointment]');
  if (appointmentButton) {
    const item = appointments.find((appointment) => appointment.id === appointmentButton.dataset.appointment);
    if (item) openAppointment(item);
  } else if (dateButton?.dataset.date) {
    cursor = atLocalNoon(dateButton.dataset.date);
    viewSelect.value = 'day';
    paint();
  }
});
agenda.addEventListener('click', (event) => {
  const button = (event.target as HTMLElement).closest<HTMLButtonElement>('[data-appointment]');
  const item = appointments.find((appointment) => appointment.id === button?.dataset.appointment);
  if (item) openAppointment(item);
});
actions.addEventListener('click', async (event) => {
  const button = (event.target as HTMLElement).closest<HTMLButtonElement>('[data-action][data-id]');
  const summaryButton = (event.target as HTMLElement).closest<HTMLButtonElement>('[data-summary]');
  const soapButton = (event.target as HTMLElement).closest<HTMLButtonElement>('[data-soap]');
  const viewSoap = (event.target as HTMLElement).closest<HTMLButtonElement>('[data-view-soap]');
  const trigger = viewSoap ?? soapButton;
  if (trigger) {
    const editor = document.querySelector<HTMLElement>('#soap-editor');
    const id = trigger.dataset.viewSoap ?? trigger.dataset.soap;
    if (!editor || !id || trigger.disabled) return;
    if (editor.dataset.dirty === 'true') {
      editor.querySelector('textarea')?.focus();
      return;
    }
    trigger.disabled = true;
    editor.hidden = false;
    editor.textContent = viewSoap ? 'Loading SOAP report…' : 'Generating SOAP draft…';
    try {
      const result = viewSoap ? await getDoctorSoap(id) : await generateSoapDraft(id);
      if (!editor.isConnected) return;
      delete trigger.dataset.soap;
      trigger.dataset.viewSoap = id;
      renderSoap(editor, trigger, result.report,
        'addenda' in result ? result.addenda : [],
        'ai_narrative' in result ? result.ai_narrative : undefined);
    } catch (error) {
      editor.textContent = error instanceof Error ? error.message : 'Unable to open SOAP report.';
    } finally {
      trigger.disabled = false;
    }
    return;
  }
  const addendumButton = (event.target as HTMLElement).closest<HTMLButtonElement>('[data-addendum]');
  if (addendumButton) { const content = window.prompt('Addendum correction:')?.trim(); if (!content) return; addendumButton.disabled = true; try { await addSoapAddendum(addendumButton.dataset.addendum!, content); addendumButton.insertAdjacentText('afterend', ' Addendum saved.'); } finally { addendumButton.disabled = false; } }
  if (summaryButton) {
    const panel = document.querySelector<HTMLElement>('#previsit-summary');
    if (!panel || summaryButton.disabled) return;
    summaryButton.disabled = true;
    panel.hidden = false;
    panel.textContent = 'Generating AI summary…';
    try {
      const result = await generatePreVisitSummary(summaryButton.dataset.summary!);
      panel.replaceChildren();
      const title = document.createElement('strong');
      title.textContent = 'AI-generated summary — doctor review required';
      panel.append(title);
      for (const [key, value] of Object.entries(result.summary)) {
        if (key === 'ai_generated' || key === 'doctor_review_required') continue;
        const section = document.createElement('p');
        const readable = Array.isArray(value) ? (value.length ? value.map((entry) => typeof entry === 'object' && entry ? Object.values(entry as Record<string, unknown>).filter(Boolean).join(' · ') : String(entry)).join(' • ') : 'Not documented') : typeof value === 'string' ? value : value && typeof value === 'object' ? Object.values(value as Record<string, unknown>).filter(Boolean).join(' · ') : String(value ?? 'Not documented');
        section.className = 'summary-section';
        section.innerHTML = `<span>${key.replaceAll('_', ' ')}</span><strong>${readable}</strong>`;
        panel.append(section);
      }
    } catch (error) {
      panel.textContent = error instanceof Error ? error.message : 'Unable to generate summary.';
    } finally { summaryButton.disabled = false; }
    return;
  }
  if (!button) return;
  const candidate = button.dataset.action;
  const actionNames: AppointmentAction[] = ['confirm', 'start', 'complete', 'cancel', 'no-show'];
  if (!candidate || !actionNames.includes(candidate as AppointmentAction)) return;
  const action = candidate as AppointmentAction;
  let reason: string | undefined;
  if (action === 'cancel') {
    reason = window.prompt('Reason for cancellation:')?.trim();
    if (!reason) return;
  }
  if (!window.confirm(`Confirm ${action.replace('-', ' ')} for this appointment?`)) return;
  button.disabled = true;
  try {
    await transition(button.dataset.id!, action, reason);
    dialog.close();
    await load();
  } catch (error) {
    feedback.textContent = error instanceof Error ? error.message : 'Appointment update failed.';
    button.disabled = false;
  }
});

void load();
