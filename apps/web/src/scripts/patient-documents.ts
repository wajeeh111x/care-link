import { initializeProtectedSession } from "../lib/auth";
import { archiveDocument, downloadDocument, listDocuments, updateDocument, uploadDocument, type DocumentItem } from "../lib/patient-records";

const status = document.querySelector<HTMLElement>("#document-status");
const list = document.querySelector<HTMLElement>("#documents");
const form = document.querySelector<HTMLFormElement>("#document-upload");
const search = document.querySelector<HTMLInputElement>("#document-search");
let items: DocumentItem[] = [];
const node = (tag: string, value: string, className?: string) => { const element = document.createElement(tag); element.textContent = value; if (className) element.className = className; return element; };

function render() {
  if (!list) return;
  const query = (search?.value ?? "").toLowerCase();
  list.replaceChildren();
  for (const item of items.filter((entry) => `${entry.title} ${entry.category}`.toLowerCase().includes(query))) {
    const card = node("article", "", "record-card");
    card.append(node("h3", item.title), node("p", `${item.category} · ${item.mime_type} · ${item.processing_status}`), node("small", item.processing_status === "needs_review" ? "Scanned PDF: text extraction needs review" : "Text processing complete"));
    const download = node("button", "Download") as HTMLButtonElement;
    download.type = "button";
    download.onclick = async () => {
      download.disabled = true;
      download.textContent = "Downloading…";
      if (status) status.textContent = "Preparing secure download…";
      try {
        const blob = await downloadDocument(item.id);
        const url = URL.createObjectURL(blob);
        const anchor = document.createElement("a");
        anchor.href = url;
        anchor.download = item.original_filename;
        document.body.appendChild(anchor);
        anchor.click();
        anchor.remove();
        window.setTimeout(() => URL.revokeObjectURL(url), 1000);
        if (status) status.textContent = "Document download started.";
      } catch (error) {
        if (status) status.textContent = error instanceof Error ? error.message : "Unable to download document.";
      } finally {
        download.disabled = false;
        download.textContent = "Download";
      }
    };
    const edit = node("button", "Edit metadata"); edit.className = "secondary"; edit.onclick = async () => { const title = window.prompt("Document title", item.title); if (title?.trim()) { await updateDocument(item.id, { title: title.trim() }); await reload(); } };
    const archive = node("button", "Archive"); archive.className = "secondary"; archive.onclick = async () => { await archiveDocument(item.id); await reload(); };
    card.append(download, edit, archive); list.append(card);
  }
  if (!list.children.length) list.append(node("p", "No matching documents."));
}
async function reload() { items = (await listDocuments()).items; render(); }
search?.addEventListener("input", render);
form?.addEventListener("submit", async (event) => { event.preventDefault(); const data = new FormData(form); const file = data.get("file"); if (!(file instanceof File) || !file.size) return; if (status) status.textContent = "Uploading…"; await uploadDocument(String(data.get("title")), file, String(data.get("category"))); form.reset(); await reload(); if (status) status.textContent = "Document uploaded."; });
initializeProtectedSession().then(reload).catch((error) => { if (status) status.textContent = error instanceof Error ? error.message : "Unable to load documents"; });
