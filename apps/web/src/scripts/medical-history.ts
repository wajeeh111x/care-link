import { initializeProtectedSession } from "../lib/auth";
import { openRecordDialog } from "../lib/history-ui";
import { archiveHistory, createHistory, historyPayload, listConsultations, listHistory, updateHistory, type HistoryItem, type HistoryKind } from "../lib/patient-records";

const status = document.querySelector<HTMLElement>("#history-status");
const list = document.querySelector<HTMLElement>("#history-list");
const overview = document.querySelector<HTMLElement>("#history-overview");
const dialog = document.querySelector<HTMLDialogElement>("#history-dialog");
const form = document.querySelector<HTMLFormElement>("#history-form");
const kindSelect = document.querySelector<HTMLSelectElement>("#form-kind");
const kinds: HistoryKind[] = ["condition", "allergy", "medication", "surgery", "family", "lifestyle", "vaccination"];
let records: HistoryItem[] = [];
let editing: string | null = null;

function show(text: string, error = false): void { if (status) { status.textContent = text; status.classList.toggle("notice", error); } }
function payload(): Record<string, unknown> { return historyPayload(new FormData(form!)); }
function setFields(item?: HistoryItem): void {
  form?.reset(); editing = item?.id ?? null;
  if (item && form) { for (const [key, value] of Object.entries(item)) { const field = form.elements.namedItem(key); if (field instanceof HTMLInputElement || field instanceof HTMLTextAreaElement || field instanceof HTMLSelectElement) field.value = typeof value === "string" ? value : ""; } const details = form.elements.namedItem("details"); if (details instanceof HTMLTextAreaElement) details.value = typeof item.details.notes === "string" ? item.details.notes : ""; }
  kindSelect?.dispatchEvent(new Event("change")); if (dialog && !dialog.open) dialog.showModal();
}
function render(kind?: HistoryKind): void {
  if (!list) return; list.replaceChildren(); const visible = records.filter(item => !kind || item.kind === kind);
  for (const item of visible) { const card = document.createElement("article"); card.className = "record-card reveal"; const heading = document.createElement("h3"); heading.textContent = `${item.kind} · ${item.name}`; const meta = document.createElement("p"); meta.className = "record-meta"; meta.textContent = item.provenance; const actions = document.createElement("div"); actions.className = "record-actions"; const edit = document.createElement("button"); edit.className = "secondary"; edit.textContent = "Edit"; edit.onclick = () => setFields(item); const archive = document.createElement("button"); archive.className = "secondary"; archive.textContent = "Archive"; archive.onclick = async () => { await archiveHistory(item.id); show("Record archived."); await reload(kind); }; actions.append(edit, archive); card.append(heading, meta, actions); list.append(card); }
  if (!visible.length) list.append(Object.assign(document.createElement("p"), { textContent: "No records in this category. Add your first record to begin." }));
}
async function reload(kind?: HistoryKind): Promise<void> { const page = await listHistory(); records = page.items; if (overview) overview.textContent = `${page.total} active records`; render(kind); try { const consultations = await listConsultations(); const timeline = document.createElement("p"); timeline.className = "record-meta"; timeline.textContent = `${consultations.total} consultation records`; overview?.append(timeline); } catch { /* supplementary */ } }
kindSelect?.addEventListener("change", () => { const allergy = document.querySelector<HTMLElement>("#allergy-fields"); const medication = document.querySelector<HTMLElement>("#medication-fields"); if (allergy) allergy.hidden = kindSelect.value !== "allergy"; if (medication) medication.hidden = kindSelect.value !== "medication"; });
document.querySelector<HTMLButtonElement>("#add-record")?.addEventListener("click", event => { openRecordDialog(event, dialog); setFields(); });
document.querySelector<HTMLButtonElement>("#close-history")?.addEventListener("click", event => { event.preventDefault(); event.stopPropagation(); dialog?.close(); });
form?.addEventListener("submit", async event => { event.preventDefault(); const save = document.querySelector<HTMLButtonElement>("#save-history"); if (save) save.disabled = true; try { if (editing) await updateHistory(editing, payload()); else await createHistory(payload()); dialog?.close(); show(editing ? "Record updated." : "Record added."); await reload(); } catch (error) { show(error instanceof Error ? error.message : "Unable to save record.", true); } finally { if (save) save.disabled = false; } });
initializeProtectedSession().then(user => { if (user.role !== "patient") { window.location.assign(`/${user.role}/dashboard`); return; } const tabs = document.querySelector<HTMLElement>("#history-tabs"); for (const kind of kinds) { const button = document.createElement("button"); button.className = "secondary"; button.textContent = kind; button.onclick = () => void reload(kind); tabs?.append(button); } show("Your records are private to your account."); return reload(); }).catch(error => show(error instanceof Error ? error.message : "Unable to load medical history.", true));
