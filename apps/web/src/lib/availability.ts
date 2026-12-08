import { apiRequest } from './auth';

export interface WeeklyAvailability {
  id: string;
  weekday: number;
  start_time: string;
  end_time: string;
  scheduling_timezone: string;
  is_active: boolean;
  slot_duration_minutes: number;
}
export interface AvailabilityException {
  id: string;
  start_at: string;
  end_at: string;
  scheduling_timezone: string;
  is_available: boolean;
  reason: string | null;
}
export interface WeeklyAvailabilityCreate {
  weekday: number;
  start_time: string;
  end_time: string;
  scheduling_timezone: string;
  slot_duration_minutes: number;
  is_active?: boolean;
}
export interface WeeklyAvailabilityUpdate {
  start_time?: string;
  end_time?: string;
  scheduling_timezone?: string;
  is_active?: boolean;
}
export interface AvailabilityExceptionCreate {
  start_at: string;
  end_at: string;
  scheduling_timezone: string;
  is_available: false;
  reason?: string | null;
}
const path = '/doctors/me/availability';

export function getWeeklyAvailability(): Promise<WeeklyAvailability[]> {
  return apiRequest<WeeklyAvailability[]>(path);
}
export function createWeeklyAvailability(input: WeeklyAvailabilityCreate): Promise<WeeklyAvailability> {
  return apiRequest<WeeklyAvailability>(path, { method: 'POST', body: JSON.stringify(input) });
}
export function updateWeeklyAvailability(id: string, input: WeeklyAvailabilityUpdate): Promise<WeeklyAvailability> {
  return apiRequest<WeeklyAvailability>(`${path}/${encodeURIComponent(id)}`, { method: 'PATCH', body: JSON.stringify(input) });
}
export function deleteWeeklyAvailability(id: string): Promise<void> {
  return apiRequest<void>(`${path}/${encodeURIComponent(id)}`, { method: 'DELETE' });
}
export function getAvailabilityExceptions(): Promise<AvailabilityException[]> {
  return apiRequest<AvailabilityException[]>(`${path}/exceptions`);
}
export function createAvailabilityException(input: AvailabilityExceptionCreate): Promise<AvailabilityException> {
  return apiRequest<AvailabilityException>(`${path}/exceptions`, { method: 'POST', body: JSON.stringify(input) });
}
export function deleteAvailabilityException(id: string): Promise<void> {
  return apiRequest<void>(`${path}/exceptions/${encodeURIComponent(id)}`, { method: 'DELETE' });
}
