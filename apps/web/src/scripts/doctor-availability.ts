import { restoreSession } from '../lib/auth';
import { escapeHtml } from '../lib/html';
import { wallTimeToUtc } from '../lib/timezones';
import {
  createAvailabilityException,
  createWeeklyAvailability,
  deleteAvailabilityException,
  deleteWeeklyAvailability,
  getAvailabilityExceptions,
  getWeeklyAvailability,
  updateWeeklyAvailability,
} from '../lib/availability';

const form = document.querySelector<HTMLFormElement>('#availability-form')!;
const weeklyList = document.querySelector<HTMLElement>('#weekly-list')!;
const weeklyFeedback = document.querySelector<HTMLElement>('#weekly-feedback')!;
const exceptionForm = document.querySelector<HTMLFormElement>('#exception-form')!;
const exceptionList = document.querySelector<HTMLElement>('#exception-list')!;
const exceptionFeedback = document.querySelector<HTMLElement>('#exception-feedback')!;
const weekdayNames = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];
const weekdayInput = form.elements.namedItem('weekday') as HTMLSelectElement;
const durationInput = form.elements.namedItem('slot_duration_minutes') as HTMLInputElement;

function formValues(target: HTMLFormElement): Record<string, FormDataEntryValue> {
  return Object.fromEntries(new FormData(target).entries());
}

async function loadWeekly(): Promise<void> {
  const rows = await getWeeklyAvailability();
  weeklyList.innerHTML = rows.length ? rows.map((row) => `<article class="schedule-row glass-panel">
    <div><strong>${weekdayNames[row.weekday]}</strong><p>${escapeHtml(row.start_time)}–${escapeHtml(row.end_time)} · ${row.slot_duration_minutes} min</p><small>${escapeHtml(row.scheduling_timezone)} · ${row.is_active ? 'active' : 'paused'}</small></div>
    <div class="schedule-actions"><button class="btn-secondary" type="button" data-edit="${row.id}">Edit</button><button class="btn-secondary" type="button" data-delete="${row.id}">Delete</button></div>
  </article>`).join('') : '<p class="muted">No weekly hours are configured yet.</p>';
}

async function loadExceptions(): Promise<void> {
  const rows = await getAvailabilityExceptions();
  exceptionList.innerHTML = rows.length ? rows.map((row) => `<article class="schedule-row glass-panel">
    <div><strong>${new Date(row.start_at).toLocaleString()}</strong><p>Until ${new Date(row.end_at).toLocaleString()}</p><small>${escapeHtml(row.scheduling_timezone)}${row.reason ? ` · ${escapeHtml(row.reason)}` : ''}</small></div>
    <button class="btn-secondary" type="button" data-delete-exception="${row.id}">Remove block</button>
  </article>`).join('') : '<p class="muted">No date-specific blocks.</p>';
}

function resetEdit(): void {
  form.reset();
  (form.elements.namedItem('id') as HTMLInputElement).value = '';
  weekdayInput.disabled = false;
  durationInput.disabled = false;
  document.querySelector<HTMLElement>('#form-title')!.textContent = 'Weekly working hours';
  document.querySelector<HTMLButtonElement>('#save-availability')!.textContent = 'Add working hours';
  document.querySelector<HTMLButtonElement>('#cancel-edit')!.hidden = true;
}

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  const id = (form.elements.namedItem('id') as HTMLInputElement).value;
  const values = formValues(form);
  const button = document.querySelector<HTMLButtonElement>('#save-availability')!;
  button.disabled = true;
  try {
    if (id) {
      const patch = {
        start_time: String(values.start_time),
        end_time: String(values.end_time),
        scheduling_timezone: String(values.scheduling_timezone),
      };
      await updateWeeklyAvailability(id, patch);
      weeklyFeedback.textContent = 'Working hours updated.';
    } else {
      const payload = {
        weekday: Number(values.weekday),
        start_time: String(values.start_time),
        end_time: String(values.end_time),
        scheduling_timezone: String(values.scheduling_timezone),
        slot_duration_minutes: Number(values.slot_duration_minutes),
      };
      await createWeeklyAvailability(payload);
      weeklyFeedback.textContent = 'Working hours added.';
    }
    resetEdit();
    await loadWeekly();
  } catch (error) {
    weeklyFeedback.textContent = error instanceof Error ? error.message : 'Unable to save working hours.';
  } finally {
    button.disabled = false;
  }
});

weeklyList.addEventListener('click', async (event) => {
  const target = event.target as HTMLElement;
  const edit = target.closest<HTMLButtonElement>('[data-edit]');
  const remove = target.closest<HTMLButtonElement>('[data-delete]');
  if (edit?.dataset.edit) {
    try {
      const rows = await getWeeklyAvailability();
      const row = rows.find((item) => item.id === edit.dataset.edit);
      if (!row) throw new Error('Availability rule no longer exists.');
      (form.elements.namedItem('id') as HTMLInputElement).value = row.id;
      weekdayInput.value = String(row.weekday);
      weekdayInput.disabled = true;
      (form.elements.namedItem('start_time') as HTMLInputElement).value = row.start_time.slice(0, 5);
      (form.elements.namedItem('end_time') as HTMLInputElement).value = row.end_time.slice(0, 5);
      (form.elements.namedItem('scheduling_timezone') as HTMLInputElement).value = row.scheduling_timezone;
      durationInput.value = String(row.slot_duration_minutes);
      durationInput.disabled = true;
      document.querySelector<HTMLElement>('#form-title')!.textContent = `Edit ${weekdayNames[row.weekday]} hours`;
      document.querySelector<HTMLButtonElement>('#save-availability')!.textContent = 'Save changes';
      document.querySelector<HTMLButtonElement>('#cancel-edit')!.hidden = false;
      form.scrollIntoView({ behavior: 'smooth', block: 'center' });
    } catch (error) {
      weeklyFeedback.textContent = error instanceof Error ? error.message : 'Unable to load this rule.';
    }
    return;
  }
  if (remove?.dataset.delete && window.confirm('Delete this weekly availability rule?')) {
    remove.disabled = true;
    try {
      await deleteWeeklyAvailability(remove.dataset.delete);
      weeklyFeedback.textContent = 'Availability rule deleted.';
      await loadWeekly();
    } catch (error) {
      weeklyFeedback.textContent = error instanceof Error ? error.message : 'Unable to delete this rule.';
      remove.disabled = false;
    }
  }
});

document.querySelector('#cancel-edit')?.addEventListener('click', resetEdit);

exceptionForm.addEventListener('submit', async (event) => {
  event.preventDefault();
  const values = formValues(exceptionForm);
  const timezone = String(values.scheduling_timezone);
  const start = wallTimeToUtc(String(values.start_at), timezone);
  const end = wallTimeToUtc(String(values.end_at), timezone);
  if (!start || !end || new Date(end) <= new Date(start)) {
    exceptionFeedback.textContent = 'Choose a valid time range in the selected timezone. Daylight-saving gaps are not valid local times.';
    return;
  }
  const button = exceptionForm.querySelector<HTMLButtonElement>('button[type="submit"]')!;
  button.disabled = true;
  try {
    const payload = {
      start_at: start,
      end_at: end,
      scheduling_timezone: timezone,
      is_available: false as const,
      reason: String(values.reason ?? '').trim() || null,
    };
    await createAvailabilityException(payload);
    exceptionFeedback.textContent = 'Blocked period added.';
    exceptionForm.reset();
    (exceptionForm.elements.namedItem('scheduling_timezone') as HTMLInputElement).value = Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC';
    await loadExceptions();
  } catch (error) {
    exceptionFeedback.textContent = error instanceof Error ? error.message : 'Unable to add the blocked period.';
  } finally {
    button.disabled = false;
  }
});

exceptionList.addEventListener('click', async (event) => {
  const button = (event.target as HTMLElement).closest<HTMLButtonElement>('[data-delete-exception]');
  if (!button?.dataset.deleteException || !window.confirm('Remove this blocked period?')) return;
  button.disabled = true;
  try {
    await deleteAvailabilityException(button.dataset.deleteException);
    exceptionFeedback.textContent = 'Blocked period removed.';
    await loadExceptions();
  } catch (error) {
    exceptionFeedback.textContent = error instanceof Error ? error.message : 'Unable to remove the blocked period.';
    button.disabled = false;
  }
});

async function initialize(): Promise<void> {
  try {
    await restoreSession();
    await Promise.all([loadWeekly(), loadExceptions()]);
  } catch (error) {
    weeklyFeedback.textContent = error instanceof Error ? error.message : 'Unable to restore your session.';
    exceptionFeedback.textContent = 'Sign in again to manage date-specific availability.';
  }
}
void initialize();
