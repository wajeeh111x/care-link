import { apiRequest, apiStream } from "./auth";

export interface ChatConversation { id: string; patient_id: string; title: string; created_at: string; }
export interface ChatCitation { source_id: string; source_type: string; source_reference?: string | null }
export interface ChatMessage { id?: string; role: "user" | "assistant"; content: string; citations?: ChatCitation[]; created_at?: string; }
export const listConversations = () => apiRequest<ChatConversation[]>("/chat/conversations");
export const createConversation = (patientId?: string) => apiRequest<ChatConversation>("/chat/conversations", { method: "POST", body: JSON.stringify(patientId ? { patient_id: patientId } : {}) });
export const listMessages = (id: string) => apiRequest<ChatMessage[]>(`/chat/conversations/${encodeURIComponent(id)}/messages`);
export async function streamQuestion(id: string, question: string, onToken: (token: string) => void, signal?: AbortSignal, onCitations?: (citations: ChatMessage["citations"]) => void): Promise<void> {
  const response = await apiStream(`/chat/conversations/${encodeURIComponent(id)}/messages`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ question }), signal });
  const header = response.headers.get("X-CareLink-Citations");
  if (header) { try { onCitations?.(JSON.parse(header) as ChatMessage["citations"]); } catch { /* ignore malformed metadata */ } }
  if (!response.body) throw new Error("Streaming is unavailable");
  const reader = response.body.getReader(); const decoder = new TextDecoder();
  while (true) { const part = await reader.read(); if (part.done) break; onToken(decoder.decode(part.value, { stream: true })); }
}
