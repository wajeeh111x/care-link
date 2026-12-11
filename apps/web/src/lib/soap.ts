import { apiRequest } from "./auth";

export interface SoapReport { id: string; appointment_id: string; patient_id: string; doctor_id: string; subjective: string; objective: string; assessment: string; plan: string; status: "draft" | "signed"; ai_generated: boolean; source_references: Array<Record<string, string>>; signed_at?: string | null; }
export interface SignedSoap { report: SoapReport; addenda: Array<{ content: string; created_at: string }> }
export interface SoapDraftResult { report: SoapReport; ai_narrative: string | null; ai_summary_status: "available" | "unavailable"; }
export const generateSoapDraft = (id: string) => apiRequest<SoapDraftResult>(`/appointments/${encodeURIComponent(id)}/soap/generate-draft`, { method: "POST" });
export const getSignedSoap = (id: string) => apiRequest<SoapReport>(`/appointments/${encodeURIComponent(id)}/soap`);
export const getDoctorSoap = (id: string) => apiRequest<{ report: SoapReport; addenda: Array<{ content: string; created_at: string }> }>(`/appointments/${encodeURIComponent(id)}/soap/doctor`);
export const updateSoap = (id: string, data: Partial<SoapReport>) => apiRequest<SoapReport>(`/appointments/${encodeURIComponent(id)}/soap`, { method: "PATCH", body: JSON.stringify(data) });
export const signSoap = (id: string) => apiRequest<SoapReport>(`/appointments/${encodeURIComponent(id)}/soap/sign`, { method: "POST" });
export const addSoapAddendum = (id: string, content: string) => apiRequest(`/appointments/${encodeURIComponent(id)}/soap/addenda`, { method: "POST", body: JSON.stringify({ content }) });
export const listSignedSoap = () => apiRequest<SignedSoap[]>("/appointments/patient/signed-soap");
