import { apiDownload, apiRequest } from "./auth";
import type { Appointment } from "./appointments";

export type HistoryKind = "condition" | "allergy" | "medication" | "surgery" | "family" | "lifestyle" | "vaccination";
export type HistoryItem = {
  id: string; kind: HistoryKind; name: string; details: Record<string, unknown>;
  severity: string | null; reaction: string | null; medication_status: "current" | "previous" | null;
  dosage: string | null; frequency: string | null; start_date: string | null; end_date: string | null;
  provenance: string; created_at: string; updated_at: string; archived_at: string | null;
};
export type DocumentItem = { id: string; appointment_id: string | null; title: string; category: string; original_filename: string; mime_type: string; file_size_bytes: number; processing_status: "processed" | "needs_review" | "failed"; uploaded_at: string };
export type TimelineItem = { id: string; event_type: "appointment" | "history" | "document" | "consultation"; occurred_at: string; title: string; summary: string | null; status: string | null };
type Page<T> = { items: T[]; page: number; page_size: number; total: number };
export const eligibleConsultationAppointments = (appointments: Appointment[], existingIds: string[]): Appointment[] => appointments.filter(item => item.status === "completed" && !existingIds.includes(item.id));

export const historyPayload = (form: FormData): Record<string, unknown> => {
  const kind = String(form.get("kind")) as HistoryKind;
  const payload: Record<string, unknown> = { kind, name: String(form.get("name") ?? "").trim(), details: {} };
  const details = String(form.get("details") ?? "").trim();
  if (details) payload.details = { notes: details };
  for (const key of ["start_date", "end_date"] as const) if (form.get(key)) payload[key] = form.get(key);
  if (kind === "allergy") { payload.severity = form.get("severity"); payload.reaction = form.get("reaction"); }
  if (kind === "medication") {
    payload.medication_status = form.get("medication_status"); payload.dosage = form.get("dosage"); payload.frequency = form.get("frequency");
  }
  return payload;
};

export const listHistory = () => apiRequest<Page<HistoryItem>>("/patients/me/history?page_size=100");
export const createHistory = (payload: Record<string, unknown>) => apiRequest<HistoryItem>("/patients/me/history", { method: "POST", body: JSON.stringify(payload) });
export const archiveHistory = (id: string) => apiRequest<void>(`/patients/me/history/${encodeURIComponent(id)}`, { method: "DELETE" });
export const updateHistory = (id: string, payload: Record<string, unknown>) => apiRequest<HistoryItem>(`/patients/me/history/${encodeURIComponent(id)}`, { method: "PATCH", body: JSON.stringify(payload) });
export const listDocuments = () => apiRequest<Page<DocumentItem>>("/patients/me/documents?page_size=100");
export function uploadDocument(title: string, file: File, category = "other"): Promise<DocumentItem> {
  const body = new FormData(); body.set("title", title); body.set("category", category); body.set("file", file);
  return apiRequest("/patients/me/documents", { method: "POST", body });
}
export const downloadDocument = (id: string) => apiDownload(`/patients/me/documents/${encodeURIComponent(id)}/download`);
export const archiveDocument = (id: string) => apiRequest<void>(`/patients/me/documents/${encodeURIComponent(id)}`, { method: "DELETE" });
export const updateDocument = (id: string, data: { title?: string; category?: string }) => apiRequest<DocumentItem>(`/patients/me/documents/${encodeURIComponent(id)}`, { method: "PATCH", body: JSON.stringify(data) });
export const getTimeline = () => apiRequest<{ items: TimelineItem[]; limit: number }>("/patients/me/timeline?limit=100");
export const listConsultations = (patientId?: string) => apiRequest<{ items: Array<{ id: string; appointment_id: string; patient_id: string; doctor_id: string; consulted_at: string; reason_for_visit: string; summary: string | null }>; total: number }>(patientId ? `/patients/${encodeURIComponent(patientId)}/consultations` : "/patients/me/consultations");
export const doctorHistory = (patientId: string) => apiRequest<Page<HistoryItem>>(`/patients/${encodeURIComponent(patientId)}/history?page_size=100`);
export const doctorDocuments = (patientId: string) => apiRequest<Page<DocumentItem>>(`/patients/${encodeURIComponent(patientId)}/documents?page_size=100`);
export const doctorDownloadDocument = (patientId: string, documentId: string) => apiDownload(`/patients/${encodeURIComponent(patientId)}/documents/${encodeURIComponent(documentId)}/download`);
export const doctorTimeline = (patientId: string) => apiRequest<{ items: TimelineItem[]; limit: number }>(`/patients/${encodeURIComponent(patientId)}/timeline?limit=100`);
export const createConsultation = (appointmentId: string, reason_for_visit: string, summary?: string) => apiRequest(`/appointments/${encodeURIComponent(appointmentId)}/consultation`, { method: "POST", body: JSON.stringify({ reason_for_visit, summary }) });
export const listLinkedPatients = (q = "") => apiRequest<Array<{ patient_id: string; full_name: string; latest_appointment_at: string; latest_appointment_id: string; latest_appointment_status: string }>>(`/doctors/me/patients${q ? `?q=${encodeURIComponent(q)}` : ""}`);
