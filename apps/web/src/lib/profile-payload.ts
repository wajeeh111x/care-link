/** Match nullable text fields in DoctorProfileUpdate; never send protected fields. */
export function profilePayload(form: FormData): Record<string, unknown> {
  const payload: Record<string, unknown> = { full_name: String(form.get('full_name') ?? '').trim() };
  for (const field of ['specialization', 'qualifications', 'city', 'gender', 'clinic', 'bio']) {
    payload[field] = String(form.get(field) ?? '').trim() || null;
  }
  if (payload.specialization === 'Other') payload.specialization = String(form.get('specialization_custom') ?? '').trim() || 'Other';
  const experience = String(form.get('experience_years') ?? '').trim();
  if (experience) payload.experience_years = Number(experience);
  const fee = String(form.get('fee') ?? '').trim();
  if (fee) payload.fee = fee;
  payload.consultation_types = form.getAll('consultation_types').map(String);
  return payload;
}
