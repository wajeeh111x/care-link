import { apiRequest } from "./auth";
export interface PublicDoctor { user_id: string; full_name: string; specialization: string | null; specialty_slug?: string | null; specialty_name?: string | null; qualifications: string | null; experience_years: number; fee: number | string; consultation_types: string[]; city: string | null; clinic: string | null; bio: string | null; rating_avg: number | string; rating_count: number }
export interface DoctorDirectory { items: PublicDoctor[]; page: number; page_size: number; total: number }
export const getDoctor = (id: string) => apiRequest<PublicDoctor>(`/doctors/${encodeURIComponent(id)}`);
