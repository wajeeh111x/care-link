import { apiRequest, ApiError } from './auth';

export type AppointmentStatus = 'requested' | 'confirmed' | 'in_progress' | 'completed' | 'cancelled' | 'no_show';
export type AppointmentAction = 'confirm' | 'start' | 'complete' | 'cancel' | 'no-show';
export interface Appointment {
  id: string;
  patient_id: string;
  doctor_id: string;
  start_at: string;
  end_at: string;
  duration_minutes: number;
  status: AppointmentStatus;
  consultation_type: string;
  cancellation_reason?: string | null;
}
export interface AppointmentPage { items: Appointment[]; page: number; page_size: number; total: number; }
export function upcomingAppointments(items: Appointment[], now = Date.now()): Appointment[] {
  return items.filter((item) => item.start_at && Date.parse(item.start_at) > now && ["requested", "confirmed", "in_progress"].includes(item.status)).sort((a, b) => Date.parse(a.start_at) - Date.parse(b.start_at));
}
export interface Slot { start_at: string; end_at: string; scheduling_timezone: string; consultation_type: string; }
export interface SlotDay { doctor_id: string; date: string; slots: Slot[]; }
export interface BookingRequest { doctor_id: string; start_at: string; consultation_type: string; duration_minutes: number; }
export interface PreVisitSummary { appointment_id: string; patient_id: string; summary: Record<string, unknown>; }

export function bookingPayload(doctorId: string, slot: Slot, consultationType: string): BookingRequest {
  const start = new Date(slot.start_at);
  const end = new Date(slot.end_at);
  return {
    doctor_id: doctorId,
    start_at: start.toISOString(),
    consultation_type: consultationType,
    duration_minutes: Math.round((end.getTime() - start.getTime()) / 60_000),
  };
}

export function appointmentActions(item: Appointment, now = Date.now()): AppointmentAction[] {
  if (item.status === 'requested') return ['confirm', 'cancel'];
  if (item.status === 'confirmed') {
    const start = new Date(item.start_at).getTime();
    const end = new Date(item.end_at).getTime();
    return [
      ...(now >= start && now < end ? ['start' as const] : []),
      'cancel',
      ...(now >= end ? ['no-show' as const] : []),
    ];
  }
  if (item.status === 'in_progress') return ['complete'];
  return [];
}

export function appointmentActionReason(item: Appointment, action: AppointmentAction, now = Date.now()): string | undefined {
  if (item.status === 'confirmed' && action === 'start') {
    const start = new Date(item.start_at).getTime();
    const end = new Date(item.end_at).getTime();
    if (now < start) return `Start is available at ${formatAppointmentTime(item.start_at, Intl.DateTimeFormat().resolvedOptions().timeZone)}.`;
    if (now >= end) return 'The scheduled consultation window has ended; start is no longer available.';
  }
  return undefined;
}

export function isBookingConflict(error: unknown): boolean {
  return error instanceof ApiError && error.status === 409;
}

export function formatAppointmentTime(value: string, timezone: string): string {
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: 'medium', timeStyle: 'short', timeZone: timezone,
  }).format(new Date(value));
}

export function listAppointments(params = ''): Promise<AppointmentPage> {
  return apiRequest<AppointmentPage>(`/appointments${params}`);
}
export function getSlots(id: string, date: string, type = 'online'): Promise<SlotDay[]> {
  return apiRequest<SlotDay[]>(`/doctors/${encodeURIComponent(id)}/slots?start_date=${encodeURIComponent(date)}&consultation_type=${encodeURIComponent(type)}`);
}
export function bookAppointment(input: BookingRequest): Promise<Appointment> {
  return apiRequest<Appointment>('/appointments', { method: 'POST', body: JSON.stringify(input) });
}
export function transition(id: string, action: AppointmentAction, reason?: string): Promise<Appointment> {
  return apiRequest<Appointment>(`/appointments/${encodeURIComponent(id)}/${action}`, {
    method: 'POST',
    body: JSON.stringify(reason ? { reason } : {}),
  });
}
export function generatePreVisitSummary(id: string): Promise<PreVisitSummary> {
  return apiRequest<PreVisitSummary>(`/appointments/${encodeURIComponent(id)}/pre-visit-summary`, { method: 'POST' });
}
