import { listLinkedPatients, uploadDocument } from "../lib/patient-records";
import { marked } from "marked";
import DOMPurify from "dompurify";
import { initializeProtectedSession } from "../lib/auth";
import { createConversation, listConversations, listMessages, streamQuestion, type ChatCitation, type ChatConversation, type ChatMessage } from "../lib/chat";
const status=document.querySelector<HTMLElement>("#chat-status"),messages=document.querySelector<HTMLElement>("#chat-messages"),history=document.querySelector<HTMLElement>("#chat-history"),form=document.querySelector<HTMLFormElement>("#chat-form"),input=document.querySelector<HTMLTextAreaElement>("#chat-input"),stop=document.querySelector<HTMLButtonElement>("#chat-stop");let current:string|null=null,controller:AbortController|null=null;const patientId=new URLSearchParams(location.search).get("patient_id")??undefined;const esc=(v:string)=>v.replace(/[&<>\"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;"}[c]??c));const md=(v:string)=>DOMPurify.sanitize(marked.parse(v,{gfm:true,breaks:true}) as string,{USE_PROFILES:{html:true}});const say=(v:string)=>{if(status)status.textContent=v};
function cite(items:ChatCitation[]|undefined){if(!items?.length)return null;const s=document.createElement("details");s.className="chat-citations";s.open=true;const summary=document.createElement("summary");summary.textContent=`Records searched for this answer (${items.length})`;s.append(summary);const ul=document.createElement("ul");ul.style.listStyle="none";ul.style.paddingLeft="0";items.forEach((x,index)=>{const li=document.createElement("li"),a=document.createElement("a");a.href=isDoctor && selected ? `/doctor/patient-records?patient_id=${encodeURIComponent(selected)}` : "/patient/records";const label=x.source_reference?.trim() || (x.source_type || "Medical record").replaceAll("_"," ");li.append(`[${index+1}] ${label} · `);a.textContent="View records";li.append(a);ul.append(li)});s.append(ul);return s}
function add(m:Pick<ChatMessage,"role"|"content"|"citations">){const c=document.createElement("article"),i=document.createElement("span"),b=document.createElement("div");c.className=`chat-message ${m.role}`;i.className="message-icon";i.textContent=m.role==="assistant"?"⌁":"You";c.append(i);b.className="chat-message-body";b.innerHTML=m.role==="assistant"?(m.content.includes("[streamed response]")?"<p class='unavailable-history'>Historical response unavailable.</p>":md(m.content)):`<p>${esc(m.content)}</p>`;c.append(b);if(m.role==="assistant"&&m.content&&!m.content.includes("[streamed response]")){const a=document.createElement("button");a.type="button";a.className="copy-message";a.textContent="Copy";a.onclick=()=>void navigator.clipboard?.writeText(m.content);c.append(a)}const sources=answerSources(m.content,m.citations);if(sources)c.append(sources);messages?.append(c);return c}
function render(items:ChatMessage[]){if(!messages)return;messages.replaceChildren();items.forEach(add);messages.scrollTop=messages.scrollHeight}
const context = document.querySelector<HTMLInputElement>("#patient-context");
const isDoctor = document.querySelector('.ai-page[data-role="doctor"]') !== null;
let selected = patientId;
let busy = true;
const names = new Map<string, string>();

function showPatient() {
  if (context) context.value = selected ? names.get(selected) || "Name unavailable" : "";
}

function answerSources(content: string, items?: ChatCitation[]) {
  const refusal = /^(?:i[’']?m sorry[, .]*|sorry[, .]*)?(?:but )?i (?:can[’']t|cannot|can only discuss records|do not have access|don[’']t have access)\b/i;
  return refusal.test(content.trim()) && !/(?:\[\d+\]|【\d+】)/.test(content) ? null : cite(items);
}

async function openChat(chat: ChatConversation) {
  const items = await listMessages(chat.id);
  current = chat.id;
  selected = chat.patient_id;
  showPatient();
  render(items);
  say("");
}

async function run(action: () => Promise<void>) {
  if (busy) return;
  busy = true;
  try {
    await action();
  } catch (error) {
    say(error instanceof Error ? error.message : "Unable to open chat.");
  } finally {
    busy = false;
  }
}

function sidebar(items: ChatConversation[]) {
  history?.replaceChildren(...items.map(chat => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = chat.id === current ? "active" : "";
    button.textContent = chat.title || "Medical history";
    button.onclick = () => void run(async () => {
      await openChat(chat);
      sidebar(items);
    });
    return button;
  }));
}

async function refreshHistory() {
  const items = await listConversations();
  return patientId ? items.filter(chat => chat.patient_id === patientId) : items;
}

async function newChat() {
  if (isDoctor && !selected) {
    say("Open AI assistant from a patient's records to select a patient.");
    return;
  }
  const chat = await createConversation(selected);
  current = chat.id;
  selected = chat.patient_id;
  showPatient();
  render([]);
  say("");
  sidebar(await refreshHistory());
}

document.querySelector("#new-chat")?.addEventListener("click", () => void run(async () => {
  current = null;
  render([]);
  history?.querySelector(".active")?.classList.remove("active");
  if (input) { input.value = ""; input.focus(); }
  say(isDoctor && !selected ? "Choose a patient from patient records." : "Ask a question to start.");
}));
stop?.addEventListener("click", () => controller?.abort());
document.querySelectorAll<HTMLButtonElement>(".prompt-grid button").forEach(button => {
  button.addEventListener("click", () => {
    if (!input || !form || busy) return;
    input.value = button.dataset.prompt ?? button.textContent?.trim() ?? "";
    input.focus();
    form.requestSubmit();
  });
});

form?.addEventListener("submit", event => {
  event.preventDefault();
  const question = input?.value.trim();
  if (!question || !input) return;
  void run(async () => {
    if (!current) await newChat();
    if (!current) return;
    const id = current;
    controller = new AbortController();
    stop?.removeAttribute("hidden");
    say("Searching authorized records…");
    const userCard = add({role:"user", content:question});
    const card = add({role:"assistant", content:""});
    const body = card.querySelector<HTMLElement>(".chat-message-body");
    let raw = "";
    let references: ChatCitation[] | undefined;
    try {
      await streamQuestion(id, question, token => {
        raw += token;
        if (body) body.innerHTML = md(raw);
        if (messages) messages.scrollTop = messages.scrollHeight;
      }, controller.signal, citations => {
        references = citations;
      });
      if (!raw.trim()) throw new Error("Empty response");
      const sources = answerSources(raw, references);
      if (sources) card.append(sources);
      if (input.value.trim() === question) input.value = "";
      say("Response complete.");
      void refreshHistory().then(sidebar).catch(() => {});
    } catch (error) {
      userCard.remove();
      card.remove();
      say(error instanceof Error && error.name === "AbortError"
        ? "Generation stopped."
        : "Could not complete the answer. Your question is available to retry.");
    } finally {
      controller = null;
      stop?.setAttribute("hidden", "true");
    }
  });
});

initializeProtectedSession().then(async () => {
  if (isDoctor) {
    const patients = await listLinkedPatients().catch(() => []);
    for (const patient of patients) names.set(patient.patient_id, patient.full_name);
    showPatient();
  }
  const items = await refreshHistory();
  sidebar(items);
  say(isDoctor && !patientId ? "Select a recent chat or open AI assistant from patient records." : "Ask a question to start.");
}).catch(() => say("Unable to load chat. Please refresh.")).finally(() => { busy = false; });


const picker = document.querySelector<HTMLInputElement>("#chat-file");
const upload = document.querySelector<HTMLButtonElement>("#chat-upload");
const notice = document.querySelector<HTMLElement>("#upload-status");
if (picker && upload && notice) {
  upload.onclick = () => picker.click();
  picker.onchange = async () => {
    const file = picker.files?.[0];
    picker.value = "";
    if (!file) return;
    upload.disabled = true;
    notice.textContent = "Uploading…";
    try {
      const result = await uploadDocument(file.name.slice(0, 160), file);
      notice.textContent = result.processing_status === "processed"
        ? "Uploaded. Ask about this document."
        : "Saved. Check processing status in Documents.";
    } catch (error) {
      notice.textContent = error instanceof Error ? error.message : "Upload failed. Please retry.";
    } finally {
      upload.disabled = false;
    }
  };
}
