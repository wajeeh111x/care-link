import { initializeProtectedSession } from "../lib/auth";
import { listAppointments, type Appointment } from "../lib/appointments";
import { createConsultation, doctorDocuments, doctorDownloadDocument, doctorHistory, eligibleConsultationAppointments, listConsultations, listLinkedPatients } from "../lib/patient-records";

const status = document.querySelector<HTMLElement>("#doctor-record-status");
const patientList = document.querySelector<HTMLElement>("#patient-list");
const selected = document.querySelector<HTMLElement>("#selected-records");
const search = document.querySelector<HTMLInputElement>("#patient-search");
const params = new URLSearchParams(window.location.search);
const initialId = selected?.dataset.patientId ?? "";
const initialAppointmentId = params.get("appointment_id") ?? "";

function render(target: string, values: string[]): void {
  const el = document.querySelector<HTMLElement>(target); if (!el) return;
  el.replaceChildren(...(values.length ? values.map(value => { const p = document.createElement("article"); p.className = "record-card"; const [kind, ...rest] = value.split(":"); const heading = document.createElement("strong"); heading.textContent = kind; const body = document.createElement("p"); body.textContent = rest.join(":").trim(); p.append(heading, body); if (kind.toLowerCase().includes("allerg")) p.classList.add("allergy-card"); return p; }) : [Object.assign(document.createElement("p"), { className: "empty-state", textContent: "No records available." })]));
}

function renderConsultationChoices(appointments: Appointment[], existing: string[]): void {
  const select = document.querySelector<HTMLSelectElement>("#consultation-appointment"); const form = document.querySelector<HTMLFormElement>("#consultation-form"); if (!select || !form) return;
  const eligible = eligibleConsultationAppointments(appointments, existing);
  select.replaceChildren(...eligible.map(item => { const option = document.createElement("option"); option.value = item.id; option.textContent = `${new Date(item.start_at).toLocaleString()} · ${item.id.slice(0, 8)}`; return option; }));
  form.hidden = eligible.length === 0; if (eligible.length) form.dataset.appointmentId = eligible[0].id;
}

async function loadPatient(patient: string, name: string, requestedAppointmentId?: string): Promise<void> {
  const [history, docs, consultations, appointmentsPage] = await Promise.all([doctorHistory(patient), doctorDocuments(patient), listConsultations(patient), listAppointments("?page_size=100")]);
  render("#doctor-history", history.items.map(item => `${item.kind}: ${item.name}${item.details.notes ? ` — ${String(item.details.notes)}` : ""}`));
  const docsEl = document.querySelector<HTMLElement>("#doctor-documents");
  docsEl?.replaceChildren(...(docs.items.length ? docs.items.map(item => { const card = document.createElement("article"); card.className = "record-card"; const title = document.createElement("h3"); title.textContent = item.title; const meta = document.createElement("p"); meta.textContent = `${item.original_filename} · ${item.category} · ${item.processing_status}`; const button = document.createElement("button"); button.type = "button"; button.textContent = "Download securely"; button.onclick = async () => { button.disabled = true; button.textContent = "Downloading…"; if (status) status.textContent = "Preparing secure document download…"; try { const blob = await doctorDownloadDocument(patient, item.id); const url = URL.createObjectURL(blob); const link = document.createElement("a"); link.href = url; link.download = item.original_filename; document.body.appendChild(link); link.click(); link.remove(); window.setTimeout(() => URL.revokeObjectURL(url), 1000); if (status) status.textContent = "Document download started."; } catch (error) { if (status) status.textContent = error instanceof Error ? error.message : "Unable to download document."; } finally { button.disabled = false; button.textContent = "Download securely"; } }; card.append(title, meta, button); return card; }) : [Object.assign(document.createElement("p"), { textContent: "No authorized documents." })]));
  render("#doctor-consultations", consultations.items.map(item => `${new Date(item.consulted_at).toLocaleString()} · ${item.reason_for_visit}${item.summary ? ` — ${item.summary}` : ""}`));
  const initials = name.split(/\s+/).map((part) => part[0]).join("").slice(0, 2).toUpperCase();
  const avatar = document.querySelector<HTMLElement>(".patient-avatar"); if (avatar) avatar.textContent = initials;
  const historyStat = document.querySelector<HTMLElement>("#history-stat"); if (historyStat) historyStat.textContent = String(history.items.length);
  const documentStat = document.querySelector<HTMLElement>("#document-stat"); if (documentStat) documentStat.textContent = String(docs.items.length);
  const consultationStat = document.querySelector<HTMLElement>("#consultation-stat"); if (consultationStat) consultationStat.textContent = String(consultations.items.length);
  const heading = document.querySelector<HTMLElement>("#selected-patient"); if (heading) { heading.textContent = `${name} · Medical history`; const link = document.querySelector<HTMLAnchorElement>("#ai-link"); if (link) link.href = `/doctor/ai-chat?patient_id=${encodeURIComponent(patient)}`; const report = document.querySelector<HTMLAnchorElement>("#report-link"); if (report) report.href = `/doctor/comprehensive-report?patient_id=${encodeURIComponent(patient)}`; }
  const patientAppointments = appointmentsPage.items.filter(item => item.patient_id === patient); renderConsultationChoices(patientAppointments, consultations.items.map(item => item.appointment_id));
  const requested = patientAppointments.find(item => item.id === requestedAppointmentId && item.status === "completed"); const select = document.querySelector<HTMLSelectElement>("#consultation-appointment"); if (requested && select) select.value = requested.id;
  const form = document.querySelector<HTMLFormElement>("#consultation-form"); if (form && select?.value) form.dataset.appointmentId = select.value; if (selected) selected.hidden = false; if (status) status.textContent = "Authorized patient records loaded.";
}

async function loadPatients(): Promise<void> {
  const patients = await listLinkedPatients(search?.value ?? "");
  patientList?.replaceChildren(...patients.map(patient => { const card = document.createElement("article"); card.className = `record-card${patient.patient_id === initialId ? " selected-day" : ""}`; const heading = document.createElement("h3"); heading.textContent = patient.full_name; const meta = document.createElement("p"); meta.className = "record-meta"; meta.textContent = `Latest appointment: ${new Date(patient.latest_appointment_at).toLocaleString()} · ${patient.latest_appointment_status}`; const button = document.createElement("button"); button.type = "button"; button.textContent = "View records"; button.onclick = () => { history.replaceState({}, "", `/doctor/patient-records?patient_id=${patient.patient_id}`); void loadPatient(patient.patient_id, patient.full_name); }; card.append(heading, meta, button); return card; }));
  if (!patients.length && status) status.textContent = "No linked patients found.";
  if (patients.length && status) status.textContent = "Select a patient to view authorized records.";
  if (initialId) { const match = patients.find(patient => patient.patient_id === initialId); if (match) await loadPatient(match.patient_id, match.full_name, initialAppointmentId); }
}

search?.addEventListener("input", () => void loadPatients());
document.querySelector<HTMLSelectElement>("#consultation-appointment")?.addEventListener("change", event => { const form = document.querySelector<HTMLFormElement>("#consultation-form"); if (form) form.dataset.appointmentId = (event.target as HTMLSelectElement).value; });
document.querySelector<HTMLFormElement>("#consultation-form")?.addEventListener("submit", async event => { event.preventDefault(); const form = event.currentTarget as HTMLFormElement; const appointmentId = form.dataset.appointmentId; const values = new FormData(form); const reason = String(values.get("reason_for_visit") ?? "").trim(); const summary = String(values.get("summary") ?? "").trim(); if (!appointmentId || !reason) return; const button = form.querySelector<HTMLButtonElement>("button[type=submit]"); if (button) button.disabled = true; try { await createConsultation(appointmentId, reason, summary); form.reset(); if (status) status.textContent = "Consultation recorded."; if (initialId) { const title = document.querySelector<HTMLElement>("#selected-patient")?.textContent ?? ""; await loadPatient(initialId, title.split(" · ")[0], appointmentId); } } catch (error) { if (status) status.textContent = error instanceof Error ? error.message : "Unable to record consultation."; } finally { if (button) button.disabled = false; } });

initializeProtectedSession().then(user => { if (user.role !== "doctor") throw new Error("Doctor access required."); return loadPatients(); }).catch(error => { if (status) status.textContent = error instanceof Error ? error.message : "Unable to load authorized patients"; });
