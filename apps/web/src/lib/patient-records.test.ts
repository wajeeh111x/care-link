import { beforeEach, describe, expect, it, vi } from "vitest";
import { apiDownload, apiRequest } from "./auth";
import { archiveDocument, archiveHistory, createHistory, downloadDocument, eligibleConsultationAppointments, getTimeline, historyPayload, listDocuments, listHistory, uploadDocument } from "./patient-records";

vi.mock("./auth", () => ({ apiRequest: vi.fn(), apiDownload: vi.fn() }));
const request = vi.mocked(apiRequest);
const download = vi.mocked(apiDownload);

beforeEach(() => { request.mockReset(); download.mockReset(); });

describe("patient records client", () => {
  it("offers only completed appointments without an existing consultation", () => {
    const base = { patient_id: "p", doctor_id: "d", start_at: "2026-01-01T10:00:00Z", end_at: "2026-01-01T11:00:00Z", duration_minutes: 60, consultation_type: "online" } as const;
    const completed = { ...base, id: "completed", status: "completed" as const };
    const future = { ...base, id: "future", status: "confirmed" as const };
    expect(eligibleConsultationAppointments([completed, future], [])).toEqual([completed]);
    expect(eligibleConsultationAppointments([completed, future], ["completed"])).toEqual([]);
  });
  it("serializes history fields by kind and leaves unrelated fields out", () => {
    const allergy = new FormData(); allergy.set("kind", "allergy"); allergy.set("name", "Peanuts"); allergy.set("severity", "severe"); allergy.set("reaction", "Hives"); allergy.set("details", "Avoid exposure");
    expect(historyPayload(allergy)).toEqual({ kind: "allergy", name: "Peanuts", details: { notes: "Avoid exposure" }, severity: "severe", reaction: "Hives" });
    const medication = new FormData(); medication.set("kind", "medication"); medication.set("name", "Synthetic medication"); medication.set("medication_status", "current"); medication.set("dosage", "10 mg"); medication.set("frequency", "Daily");
    expect(historyPayload(medication)).toMatchObject({ medication_status: "current", dosage: "10 mg", frequency: "Daily" });
  });

  it("uses protected API endpoints for history, documents and timeline", async () => {
    request.mockResolvedValue({ items: [], page: 1, page_size: 100, total: 0 } as never);
    await listHistory(); await listDocuments(); await getTimeline();
    expect(request.mock.calls.map(([path]) => path)).toEqual([
      "/patients/me/history?page_size=100", "/patients/me/documents?page_size=100", "/patients/me/timeline?limit=100",
    ]);
    request.mockResolvedValue(undefined);
    await archiveHistory("record/1"); await archiveDocument("doc/1");
    expect(request.mock.calls.slice(-2).map(([path]) => path)).toEqual([
      "/patients/me/history/record%2F1", "/patients/me/documents/doc%2F1",
    ]);
  });

  it("uploads multipart data without overriding the browser boundary header", async () => {
    const file = new File(["synthetic"], "synthetic.pdf", { type: "application/pdf" });
    request.mockResolvedValue({ id: "doc-1" } as never);
    await uploadDocument("Synthetic chart", file);
    const [, options] = request.mock.calls[0];
    expect(options?.method).toBe("POST");
    expect(options?.body).toBeInstanceOf(FormData);
    expect(new Headers(options?.headers).has("Content-Type")).toBe(false);
    expect((options?.body as FormData).get("file")).toBe(file);
  });

  it("downloads documents through authenticated binary request handling", async () => {
    const blob = new Blob(["synthetic document"]);
    download.mockResolvedValue(blob);
    await expect(downloadDocument("doc-1")).resolves.toBe(blob);
    expect(download).toHaveBeenCalledWith("/patients/me/documents/doc-1/download");
  });

  it("posts a real history payload through the authenticated client", async () => {
    request.mockResolvedValue({ id: "history-1" } as never);
    const payload = { kind: "condition", name: "Synthetic condition", details: {} };
    await createHistory(payload);
    expect(request).toHaveBeenCalledWith("/patients/me/history", { method: "POST", body: JSON.stringify(payload) });
  });
});
