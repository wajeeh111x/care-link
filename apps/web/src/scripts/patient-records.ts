import { initializeProtectedSession } from "../lib/auth";
import {
  archiveDocument, archiveHistory, createHistory, downloadDocument, getTimeline,
  historyPayload, listConsultations, listDocuments, listHistory, uploadDocument,
  type DocumentItem, type HistoryItem, type TimelineItem,
} from "../lib/patient-records";
import { getDoctor } from "../lib/doctors";
import { listSignedSoap } from "../lib/soap";

const status = document.querySelector<HTMLElement>("#records-status");
const historyList = document.querySelector<HTMLElement>("#history-list");
const documentList = document.querySelector<HTMLElement>("#document-list");
const timelineList = document.querySelector<HTMLElement>("#timeline-list");
const consultationList = document.querySelector<HTMLElement>("#consultation-list");
const soapList = document.querySelector<HTMLElement>("#soap-list");
const historyForm = document.querySelector<HTMLFormElement>("#history-form");
const uploadForm = document.querySelector<HTMLFormElement>("#document-form");
const kindSelect = document.querySelector<HTMLSelectElement>("#history-kind");

function message(text: string, isError = false): void {
  if (!status) return;
  status.textContent = text;
  status.classList.toggle("notice", isError);
}

function node(tag: string, text: string, className?: string): HTMLElement {
  const element = document.createElement(tag);
  element.textContent = text;
  if (className) element.className = className;
  return element;
}

function date(value: string): string {
  return new Intl.DateTimeFormat(undefined, { dateStyle: "medium" }).format(new Date(value));
}

function button(text: string, action: () => Promise<void>, secondary = true): HTMLButtonElement {
  const element = document.createElement("button");
  element.type = "button";
  element.textContent = text;
  if (secondary) element.className = "secondary";
  element.addEventListener("click", () => { void action().catch(showError); });
  return element;
}

function showError(error: unknown): void {
  message(error instanceof Error ? error.message : "The request could not be completed.", true);
}

function renderHistory(items: HistoryItem[]): void {
  if (!historyList) return;
  historyList.replaceChildren();
  if (!items.length) historyList.append(node("p", "No health history has been added yet.", "empty-state"));
  for (const item of items) {
    const card = node("article", "", "record-card");
    card.append(node("span", item.kind.replaceAll("_", " "), "badge"), node("h3", item.name));
    const notes = item.details.notes;
    if (typeof notes === "string" && notes) card.append(node("p", notes));
    if (item.severity) card.append(node("p", `Severity: ${item.severity}${item.reaction ? ` · Reaction: ${item.reaction}` : ""}`));
    if (item.medication_status) card.append(node("p", `${item.medication_status} · ${item.dosage} · ${item.frequency}`));
    if (item.start_date || item.end_date) card.append(node("p", `Dates: ${item.start_date ?? "—"} to ${item.end_date ?? "—"}`));
    card.append(node("small", `Patient reported · Added ${date(item.created_at)}`, "record-meta"));
    const actions = node("div", "", "record-actions");
    actions.append(button("Archive", async () => { await archiveHistory(item.id); message("History record archived."); await reload(); }));
    card.append(actions); historyList.append(card);
  }
}

function renderDocuments(items: DocumentItem[]): void {
  if (!documentList) return;
  documentList.replaceChildren();
  if (!items.length) documentList.append(node("p", "No documents uploaded yet.", "empty-state"));
  for (const item of items) {
    const card = node("article", "", "record-card");
    card.append(node("h3", item.title), node("p", `${item.mime_type} · ${Math.ceil(item.file_size_bytes / 1024)} KB`), node("small", `Uploaded ${date(item.uploaded_at)}`, "record-meta"));
    const actions = node("div", "", "record-actions");
    actions.append(button("Download securely", async () => {
      const blob = await downloadDocument(item.id);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a"); link.href = url; link.download = `${item.title}`; link.click();
      URL.revokeObjectURL(url);
    }, false));
    actions.append(button("Archive", async () => { await archiveDocument(item.id); message("Document archived."); await reload(); }));
    card.append(actions); documentList.append(card);
  }
}

function renderTimeline(items: TimelineItem[]): void {
  if (!timelineList) return;
  timelineList.replaceChildren();
  if (!items.length) timelineList.append(node("p", "Your timeline will appear here as records are added.", "empty-state"));
  for (const item of items) {
    const card = node("article", "", "record-card");
    card.append(node("h3", item.title), node("p", item.summary ?? item.event_type.replaceAll("_", " ")), node("small", `${date(item.occurred_at)}${item.status ? ` · ${item.status}` : ""}`, "record-meta"));
    timelineList.append(card);
  }
}

async function renderConsultations(): Promise<void> {
  if (!consultationList) return;
  const page = await listConsultations();
  count("consultation-count", page.total);
  consultationList.replaceChildren();
  if (!page.items.length) { consultationList.append(node("p", "No completed consultations are available yet.", "empty-state")); return; }
  const doctors = new Map<string, string>();
  await Promise.all([...new Set(page.items.map(item => item.doctor_id))].map(async id => {
    try { doctors.set(id, (await getDoctor(id)).full_name); } catch { doctors.set(id, "Verified doctor"); }
  }));
  for (const item of page.items) {
    const card = node("article", "", "record-card");
    card.append(node("span", "CONSULTATION", "badge"), node("h3", doctors.get(item.doctor_id) ?? "Verified doctor"), node("p", item.reason_for_visit));
    if (item.summary) card.append(node("p", item.summary));
    card.append(node("small", `${date(item.consulted_at)} · Appointment ${item.appointment_id.slice(0, 8)}`, "record-meta"));
    consultationList.append(card);
  }
}

async function renderSoap(): Promise<void> {
  if (!soapList) return;
  const reports = await listSignedSoap(); soapList.replaceChildren();
  if (!reports.length) { soapList.append(node("p", "No signed SOAP reports are available.", "empty-state")); return; }
  for (const entry of reports) {
    const report = entry.report;
    const card = node("article", "", "record-card");
    card.append(node("span", "SIGNED SOAP REPORT", "badge"), node("h3", `Appointment ${report.appointment_id.slice(0, 8)}`));
    for (const [label, value] of [["Subjective", report.subjective], ["Objective", report.objective], ["Assessment", report.assessment], ["Plan", report.plan]] as const) card.append(node("p", `${label}: ${value || "Not documented"}`));
    card.append(node("small", report.signed_at ? `Signed ${date(report.signed_at)}` : "Signed", "record-meta")); soapList.append(card);
    for (const addendum of entry.addenda) card.append(node("p", `Addendum (${date(addendum.created_at)}): ${addendum.content}`));
  }
}

function count(id: string, value: number) {
  const target = document.getElementById(id);
  if (target) target.textContent = String(value);
}

async function reload(): Promise<void> {
  async function section(target: HTMLElement | null, title: string, load: () => Promise<void>) {
    if (!target) return;
    try { await load(); }
    catch { target.textContent = "Unable to load " + title + ". Refresh to retry."; }
  }
  await Promise.all([
    section(historyList, "history", async () => {
      const data = await listHistory();
      renderHistory(data.items);
      count("record-count", data.total);
    }),
    section(documentList, "documents", async () => {
      const data = await listDocuments();
      renderDocuments(data.items);
      count("document-count", data.total);
    }),
    section(timelineList, "timeline", async () => renderTimeline((await getTimeline()).items)),
    section(consultationList, "consultations", renderConsultations),
    section(soapList, "signed reports", renderSoap),
  ]);
}

kindSelect?.addEventListener("change", () => {
  const isAllergy = kindSelect.value === "allergy";
  const isMedication = kindSelect.value === "medication";
  const allergy = document.querySelector<HTMLElement>("#allergy-fields");
  const medication = document.querySelector<HTMLElement>("#medication-fields");
  if (allergy) allergy.hidden = !isAllergy;
  if (medication) medication.hidden = !isMedication;
});

historyForm?.addEventListener("submit", async event => {
  event.preventDefault();
  const submit = historyForm.querySelector<HTMLButtonElement>("button[type=submit]");
  if (submit?.disabled) return;
  if (submit) submit.disabled = true;
  try {
    await createHistory(historyPayload(new FormData(historyForm)));
    historyForm.reset(); kindSelect?.dispatchEvent(new Event("change"));
    message("Health history saved."); await reload();
  } catch (error) { showError(error); }
  finally { if (submit) submit.disabled = false; }
});

uploadForm?.addEventListener("submit", async event => {
  event.preventDefault();
  const submit = uploadForm.querySelector<HTMLButtonElement>("button[type=submit]");
  if (submit?.disabled) return;
  const data = new FormData(uploadForm);
  const file = data.get("file");
  if (!(file instanceof File) || !file.size) { message("Choose a document to upload.", true); return; }
  if (submit) submit.disabled = true;
  try {
    await uploadDocument(String(data.get("title") ?? "").trim(), file);
    uploadForm.reset(); message("Private document uploaded."); await reload();
  } catch (error) { showError(error); }
  finally { if (submit) submit.disabled = false; }
});

void initializeProtectedSession().then(async user => {
  if (user.role !== "patient") { window.location.assign(`/${user.role}/dashboard`); return; }
  message("Your records are private to your account."); await reload();
}).catch(showError);
