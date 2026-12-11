import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError, apiRequest } from './auth';
import {
  appointmentActions,
  appointmentActionReason,
  bookAppointment,
  bookingPayload,
  formatAppointmentTime,
  getSlots,
  isBookingConflict,
  listAppointments,
  transition,
  type Appointment,
  type Slot,
} from './appointments';
import { wallTimeToUtc } from './timezones';
import { calendarHours, moveCalendarDate, monthGridDates, weekDates } from './calendar';
import {
  createAvailabilityException,
  createWeeklyAvailability,
  deleteAvailabilityException,
  deleteWeeklyAvailability,
  getAvailabilityExceptions,
  getWeeklyAvailability,
  updateWeeklyAvailability,
} from './availability';

vi.mock('./auth', async (importOriginal) => {
  const original = await importOriginal<typeof import('./auth')>();
  return { ...original, apiRequest: vi.fn() };
});

const mockedRequest = vi.mocked(apiRequest);
const slot: Slot = {
  start_at: '2026-12-10T09:30:00+05:00',
  end_at: '2026-12-10T10:00:00+05:00',
  scheduling_timezone: 'Asia/Karachi',
  consultation_type: 'online',
};
const appointmentFixture = (status: Appointment['status']): Appointment => ({
  id: 'appointment-1', patient_id: 'patient-1', doctor_id: 'doctor-1',
  start_at: '2026-12-09T23:00:00Z', end_at: '2026-12-10T00:00:00Z',
  duration_minutes: 60, status, consultation_type: 'online',
});

beforeEach(() => mockedRequest.mockReset());

describe('appointment API contracts and calendar behavior', () => {
  it('serializes a selected timezone slot as a UTC booking payload with the slot duration', () => {
    expect(bookingPayload('doctor-1', slot, 'online')).toEqual({
      doctor_id: 'doctor-1',
      start_at: '2026-12-10T04:30:00.000Z',
      consultation_type: 'online',
      duration_minutes: 30,
    });
  });

  it('requests slots using encoded doctor, date and consultation type', async () => {
    mockedRequest.mockResolvedValueOnce([]);
    await getSlots('doctor/id', '2026-12-10', 'in-person');
    expect(mockedRequest).toHaveBeenCalledWith('/doctors/doctor%2Fid/slots?start_date=2026-12-10&consultation_type=in-person');
  });

  it('sends a booking request only through the authenticated API client', async () => {
    mockedRequest.mockResolvedValueOnce({ id: 'appointment-1' });
    const payload = bookingPayload('doctor-1', slot, 'online');
    await bookAppointment(payload);
    expect(mockedRequest).toHaveBeenCalledWith('/appointments', {
      method: 'POST', body: JSON.stringify(payload),
    });
  });

  it('uses authenticated bounded appointment listing and lifecycle endpoints', async () => {
    mockedRequest.mockResolvedValueOnce({ items: [], page: 1, page_size: 50, total: 0 });
    await listAppointments('?page=1&page_size=50');
    expect(mockedRequest).toHaveBeenCalledWith('/appointments?page=1&page_size=50');
    mockedRequest.mockResolvedValueOnce({ id: 'appointment-1' });
    await transition('appointment-1', 'cancel', 'Patient request');
    expect(mockedRequest).toHaveBeenLastCalledWith('/appointments/appointment-1/cancel', {
      method: 'POST', body: JSON.stringify({ reason: 'Patient request' }),
    });
  });

  it('shows only lifecycle actions allowed for the current server status and time', () => {
    const appointment = (status: Appointment['status'], end_at = '2026-12-10T00:00:00Z'): Appointment => ({
      id: 'appointment-1', patient_id: 'patient-1', doctor_id: 'doctor-1',
      start_at: '2026-12-09T23:00:00Z', end_at, duration_minutes: 60,
      status, consultation_type: 'online',
    });
    expect(appointmentActions(appointment('requested'))).toEqual(['confirm', 'cancel']);
    expect(appointmentActions(appointment('confirmed'), Date.parse('2026-12-09T22:30:00Z'))).toEqual(['cancel']);
    expect(appointmentActions(appointment('confirmed'), Date.parse('2026-12-10T00:00:00Z'))).toEqual(['cancel', 'no-show']);
    expect(appointmentActions(appointment('in_progress'))).toEqual(['complete']);
    expect(appointmentActions(appointment('completed'))).toEqual([]);
  });

  it('explains why start is unavailable outside the scheduled window', () => {
    const reason = appointmentActionReason(appointmentFixture('confirmed'), 'start', Date.parse('2026-12-09T22:30:00Z'));
    expect(reason).toContain('Start is available at');
  });

  it('formats appointments in the requested scheduling timezone', () => {
    expect(formatAppointmentTime('2026-12-10T04:30:00Z', 'Asia/Karachi')).toContain('9:30');
  });

  it('provides a six-week month grid, a Monday-first seven-day week and 24 daily hours', () => {
    expect(monthGridDates(new Date(2026, 11, 15))).toHaveLength(42);
    expect(weekDates(new Date(2026, 11, 10))).toHaveLength(7);
    expect(weekDates(new Date(2026, 11, 10))[0].getDay()).toBe(1);
    expect(calendarHours()).toEqual(Array.from({ length: 24 }, (_, hour) => hour));
  });

  it('moves month, week and day cursors without month-end overflow', () => {
    const cursor = new Date(2026, 0, 31, 12);
    expect(moveCalendarDate(cursor, 'month', 1)).toEqual(new Date(2026, 1, 1, 12));
    expect(moveCalendarDate(cursor, 'week', 1).getDate()).toBe(7);
    expect(moveCalendarDate(cursor, 'day', 1).getDate()).toBe(1);
  });

  it('converts availability exception wall times in the selected timezone and rejects DST gaps', () => {
    expect(wallTimeToUtc('2026-12-10T09:30', 'Asia/Karachi')).toBe('2026-12-10T04:30:00.000Z');
    expect(wallTimeToUtc('2026-03-08T02:30', 'America/New_York')).toBeNull();
  });

  it('recognizes HTTP 409 booking conflicts for slot refresh handling', () => {
    expect(isBookingConflict(new ApiError('Conflict', 409))).toBe(true);
    expect(isBookingConflict(new ApiError('Unauthorized', 401))).toBe(false);
  });

  it('connects weekly schedule editing and blocked-period management to the protected API', async () => {
    mockedRequest.mockResolvedValueOnce([]);
    await getWeeklyAvailability();
    expect(mockedRequest).toHaveBeenLastCalledWith('/doctors/me/availability');

    const createRule = { weekday: 1, start_time: '09:00', end_time: '17:00', scheduling_timezone: 'Asia/Karachi', slot_duration_minutes: 30 };
    mockedRequest.mockResolvedValueOnce({ id: 'rule-1' });
    await createWeeklyAvailability(createRule);
    expect(mockedRequest).toHaveBeenLastCalledWith('/doctors/me/availability', { method: 'POST', body: JSON.stringify(createRule) });

    const patch = { start_time: '10:00', end_time: '16:00', scheduling_timezone: 'Asia/Karachi' };
    mockedRequest.mockResolvedValueOnce({ id: 'rule-1' });
    await updateWeeklyAvailability('rule-1', patch);
    expect(mockedRequest).toHaveBeenLastCalledWith('/doctors/me/availability/rule-1', { method: 'PATCH', body: JSON.stringify(patch) });

    const block = { start_at: '2026-12-10T04:30:00Z', end_at: '2026-12-10T05:00:00Z', scheduling_timezone: 'Asia/Karachi', is_available: false as const, reason: 'Synthetic clinic closure' };
    mockedRequest.mockResolvedValueOnce({ id: 'block-1' });
    await createAvailabilityException(block);
    expect(mockedRequest).toHaveBeenLastCalledWith('/doctors/me/availability/exceptions', { method: 'POST', body: JSON.stringify(block) });
    mockedRequest.mockResolvedValueOnce([]);
    await getAvailabilityExceptions();
    expect(mockedRequest).toHaveBeenLastCalledWith('/doctors/me/availability/exceptions');
    mockedRequest.mockResolvedValueOnce(undefined);
    await deleteAvailabilityException('block-1');
    expect(mockedRequest).toHaveBeenLastCalledWith('/doctors/me/availability/exceptions/block-1', { method: 'DELETE' });
    mockedRequest.mockResolvedValueOnce(undefined);
    await deleteWeeklyAvailability('rule-1');
    expect(mockedRequest).toHaveBeenLastCalledWith('/doctors/me/availability/rule-1', { method: 'DELETE' });
  });
});
