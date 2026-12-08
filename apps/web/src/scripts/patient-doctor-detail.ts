import { escapeHtml } from '../lib/html';
import { publicApiRequest } from '../lib/auth';
import { bookAppointment, bookingPayload, getSlots, isBookingConflict, type Slot } from '../lib/appointments';
import type { PublicDoctor } from '../lib/doctors';

const status = document.querySelector<HTMLElement>('#status')!;
const profile = document.querySelector<HTMLElement>('#profile')!;
const booking = document.querySelector<HTMLElement>('#booking')!;
const dateInput = document.querySelector<HTMLInputElement>('#booking-date')!;
const typeInput = document.querySelector<HTMLSelectElement>('#booking-type')!;
const slotsRoot = document.querySelector<HTMLElement>('#slots')!;
const feedback = document.querySelector<HTMLElement>('#booking-feedback')!;
const calendar = document.querySelector<HTMLElement>('#booking-calendar')!;
const monthTitle = document.querySelector<HTMLElement>('#booking-month')!;
const confirmDialog = document.querySelector<HTMLDialogElement>('#booking-confirm')!;
const summary = document.querySelector<HTMLElement>('#booking-summary')!;
const confirmButton = document.querySelector<HTMLButtonElement>('#confirm-booking')!;
const doctorId = profile.dataset.doctorId;
let doctor: PublicDoctor;
let monthCursor = new Date(new Date().getFullYear(), new Date().getMonth(), 1, 12);
let selectedSlot: Slot | null = null;
let submitting = false;

const dateKey = (date: Date): string => `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`;
const todayKey = (): string => dateKey(new Date());

async function loadSlots(): Promise<void> {
  selectedSlot = null;
  if (!doctorId || !dateInput.value) return;
  feedback.textContent = '';
  slotsRoot.textContent = 'Loading available times…';
  try {
    const days = await getSlots(doctorId, dateInput.value, typeInput.value);
    const available = days.flatMap((day) => day.slots);
    if (!available.length) {
      slotsRoot.innerHTML = '<p class="muted">No times are currently available for this date.</p>';
      return;
    }
    slotsRoot.innerHTML = available.map((slot, index) => `<button type="button" class="btn-secondary slot-choice" data-slot-index="${index}">${new Intl.DateTimeFormat(undefined, { hour: 'numeric', minute: '2-digit', timeZone: slot.scheduling_timezone }).format(new Date(slot.start_at))}<small>${escapeHtml(slot.scheduling_timezone)}</small></button>`).join('');
    slotsRoot.dataset.slots = JSON.stringify(available);
  } catch (error) {
    slotsRoot.textContent = error instanceof Error ? error.message : 'Unable to load available times.';
  }
}

function paintCalendar(): void {
  const year = monthCursor.getFullYear();
  const month = monthCursor.getMonth();
  monthTitle.textContent = new Intl.DateTimeFormat(undefined, { month: 'long', year: 'numeric' }).format(monthCursor);
  const first = new Date(year, month, 1, 12);
  const mondayOffset = (first.getDay() + 6) % 7;
  const cellCount = Math.ceil((mondayOffset + new Date(year, month + 1, 0).getDate()) / 7) * 7;
  const names = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
  calendar.innerHTML = `${names.map((name) => `<span class="booking-weekday">${name}</span>`).join('')}${Array.from({ length: cellCount }, (_, index) => {
    const date = new Date(year, month, index - mondayOffset + 1, 12);
    const key = dateKey(date);
    const unavailable = key < todayKey();
    const inMonth = date.getMonth() === month;
    return `<button type="button" class="booking-day${inMonth ? '' : ' outside-month'}${dateInput.value === key ? ' selected-day' : ''}" data-date="${key}" ${unavailable ? 'disabled' : ''} aria-pressed="${dateInput.value === key}">${date.getDate()}</button>`;
  }).join('')}`;
}

async function loadDoctor(): Promise<void> {
  if (!doctorId) {
    status.textContent = 'Doctor not found.';
    return;
  }
  try {
    doctor = await publicApiRequest<PublicDoctor>(`/doctors/${encodeURIComponent(doctorId)}`);
    profile.innerHTML = `<p class="eyebrow">VERIFIED CARE PROFESSIONAL</p><h1>${escapeHtml(doctor.full_name)}</h1><h2>${escapeHtml(doctor.specialization ?? 'General practice')}</h2><p>${escapeHtml(doctor.qualifications ?? '')}</p><p>${escapeHtml(doctor.experience_years)} years · ${escapeHtml(doctor.city ?? '')}</p><p>${escapeHtml(doctor.bio ?? '')}</p>`;
    profile.hidden = false;
    booking.hidden = false;
    typeInput.innerHTML = doctor.consultation_types.map((type) => `<option value="${escapeHtml(type)}">${escapeHtml(type)}</option>`).join('');
    const tomorrow = new Date();
    tomorrow.setDate(tomorrow.getDate() + 1);
    dateInput.value = dateKey(tomorrow);
    monthCursor = new Date(tomorrow.getFullYear(), tomorrow.getMonth(), 1, 12);
    paintCalendar();
    await loadSlots();
    status.textContent = '';
  } catch (error) {
    status.textContent = error instanceof Error ? error.message : 'Unable to load doctor profile.';
  }
}

calendar.addEventListener('click', async (event) => {
  const button = (event.target as HTMLElement).closest<HTMLButtonElement>('[data-date]');
  if (!button?.dataset.date || button.disabled) return;
  dateInput.value = button.dataset.date;
  selectedSlot = null;
  paintCalendar();
  await loadSlots();
});
document.querySelector('#booking-prev')?.addEventListener('click', () => {
  monthCursor.setMonth(monthCursor.getMonth() - 1);
  paintCalendar();
});
document.querySelector('#booking-next')?.addEventListener('click', () => {
  monthCursor.setMonth(monthCursor.getMonth() + 1);
  paintCalendar();
});
typeInput.addEventListener('change', () => void loadSlots());

slotsRoot.addEventListener('click', (event) => {
  const button = (event.target as HTMLElement).closest<HTMLButtonElement>('[data-slot-index]');
  if (!button) return;
  const slots = JSON.parse(slotsRoot.dataset.slots ?? '[]') as Slot[];
  selectedSlot = slots[Number(button.dataset.slotIndex)] ?? null;
  slotsRoot.querySelectorAll('.slot-choice').forEach((slot) => slot.classList.remove('selected-slot'));
  button.classList.add('selected-slot');
  if (!selectedSlot) return;
  summary.textContent = `${doctor.full_name} · ${new Intl.DateTimeFormat(undefined, { dateStyle: 'full', timeStyle: 'short', timeZone: selectedSlot.scheduling_timezone }).format(new Date(selectedSlot.start_at))} · ${selectedSlot.consultation_type}`;
  confirmDialog.showModal();
});

document.querySelector('#dismiss-booking')?.addEventListener('click', () => confirmDialog.close());
confirmButton.addEventListener('click', async () => {
  if (!selectedSlot || !doctorId || submitting) return;
  submitting = true;
  confirmButton.disabled = true;
  try {
    await bookAppointment(bookingPayload(doctorId, selectedSlot, typeInput.value));
    feedback.textContent = 'Appointment requested. Opening your appointments…';
    confirmDialog.close();
    window.location.assign('/patient/appointments');
  } catch (error) {
    confirmDialog.close();
    feedback.textContent = isBookingConflict(error)
      ? 'That time was just booked. Available times have been refreshed.'
      : error instanceof Error ? error.message : 'Unable to request this appointment.';
    await loadSlots();
  } finally {
    submitting = false;
    confirmButton.disabled = false;
  }
});

void loadDoctor();
