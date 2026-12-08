export type CalendarView = 'month' | 'week' | 'day';

export function monthGridDates(cursor: Date): Date[] {
  const first = new Date(cursor.getFullYear(), cursor.getMonth(), 1, 12);
  const mondayOffset = (first.getDay() + 6) % 7;
  const start = new Date(first);
  start.setDate(first.getDate() - mondayOffset);
  return Array.from({ length: 42 }, (_, index) => {
    const date = new Date(start);
    date.setDate(start.getDate() + index);
    return date;
  });
}

export function weekDates(cursor: Date): Date[] {
  const mondayOffset = (cursor.getDay() + 6) % 7;
  const monday = new Date(cursor.getFullYear(), cursor.getMonth(), cursor.getDate(), 12);
  monday.setDate(monday.getDate() - mondayOffset);
  return Array.from({ length: 7 }, (_, index) => {
    const date = new Date(monday);
    date.setDate(monday.getDate() + index);
    return date;
  });
}

export function moveCalendarDate(cursor: Date, view: CalendarView, direction: number): Date {
  if (view === 'month') return new Date(cursor.getFullYear(), cursor.getMonth() + direction, 1, 12);
  const result = new Date(cursor);
  result.setDate(result.getDate() + direction * (view === 'week' ? 7 : 1));
  return result;
}

export function calendarHours(): number[] {
  return Array.from({ length: 24 }, (_, hour) => hour);
}
