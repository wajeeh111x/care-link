import { apiRequest, apiStream } from "../lib/auth";

type Conversation = { id: string; participant_id: string; participant_name: string; unread_count: number; updated_at: string };
type Message = { id: string; sender_id: string; client_message_id: string; content: string; created_at: string; read_at: string | null };
type MessagePage = { items: Message[]; total: number };

const root = document.querySelector<HTMLElement>("[data-messaging]");
if (root) {
  const role = root.dataset.role ?? "patient";
  const list = root.querySelector<HTMLElement>("#conversation-list");
  const messages = root.querySelector<HTMLElement>("#message-list");
  const status = root.querySelector<HTMLElement>("#message-status");
  const connection = root.querySelector<HTMLElement>("#connection-status");
  const form = root.querySelector<HTMLFormElement>("#message-form");
  const input = root.querySelector<HTMLTextAreaElement>("#message-input");
  const participant = root.querySelector<HTMLSelectElement>("#participant-id");
  const start = root.querySelector<HTMLButtonElement>("#start-conversation");
  const typing = root.querySelector<HTMLElement>("#typing-status");
  let selected: string | null = null;
  let currentUserId = "";
  const failed = new Map<string, { content: string; error: string }>();

  const esc = (value: string) => value.replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c] ?? c));
  const formatDate = (value: string) => new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(new Date(value));

  function renderConversations(items: Conversation[]) {
    if (!list) return;
    list.innerHTML = items.length ? items.map(item => `<button class="conversation-row ${item.id === selected ? "active" : ""}" data-id="${esc(item.id)}" type="button"><strong>${esc(item.participant_name)}</strong><small>${item.unread_count ? `${item.unread_count} unread · ` : ""}${formatDate(item.updated_at)}</small></button>`).join("") : `<p class="empty-state">No conversations yet. Start one with an authorized ${role === "doctor" ? "patient" : "doctor"}.</p>`;
  }

  function renderMessages(items: Message[]) {
    if (!messages) return;
    const rendered = items.map(item => {
      const mine = item.sender_id === currentUserId;
      const retry = failed.has(item.client_message_id) ? `<button class="retry-message" data-client-id="${esc(item.client_message_id)}" type="button">Retry</button><small class="message-error">${esc(failed.get(item.client_message_id)?.error ?? "Not sent")}</small>` : "";
      return `<article class="message-bubble ${mine ? "mine" : "theirs"}"><p>${esc(item.content)}</p><time>${formatDate(item.created_at)}${mine && item.read_at ? " · Read" : ""}</time>${retry}</article>`;
    });
    for (const [clientId, pending] of failed) rendered.push(`<article class="message-bubble mine"><p>${esc(pending.content)}</p><time>Not sent</time><button class="retry-message" data-client-id="${esc(clientId)}" type="button">Retry</button><small class="message-error">${esc(pending.error)}</small></article>`);
    messages.innerHTML = rendered.length ? rendered.join("") : `<p class="empty-state">Select a conversation to view messages.</p>`;
    messages.scrollTop = messages.scrollHeight;
  }

  async function loadContacts() {
    if (!participant) return;
    try {
      const contacts = await apiRequest<{ participant_id: string; name: string; statuses: string[] }[]>("/messages/contacts");
      const previous = participant.value;
      participant.innerHTML = `<option value="">Choose a ${role === "doctor" ? "patient" : "doctor"}</option>` +
        contacts.map(contact => `<option value="${esc(contact.participant_id)}">${esc(contact.name)} · ${esc(contact.statuses.map(s => s.replaceAll("_", " ")).join(", "))}</option>`).join("");
      if (contacts.some(contact => contact.participant_id === previous)) participant.value = previous;
      participant.disabled = contacts.length === 0;
      if (start) start.disabled = !participant.value;
      participant.onchange = () => { if (start) start.disabled = !participant.value; };
      if (!contacts.length && status) status.textContent = "Book an appointment to start messaging.";
    } catch {
      participant.innerHTML = '<option value="">Unable to load contacts</option>';
      if (status) status.textContent = "Could not load appointment contacts. Refresh to retry.";
    }
  }

  async function loadMessages() {
    if (!selected) { renderMessages([]); return; }
    const data = await apiRequest<MessagePage>(`/messages/conversations/${selected}/messages?page_size=100`);
    renderMessages(data.items);
    await apiRequest(`/messages/conversations/${selected}/read`, { method: "POST" });
  }

  async function loadConversations() {
    const items = await apiRequest<Conversation[]>("/messages/conversations");
    renderConversations(items);
    const requested = new URLSearchParams(location.search).get(role === "doctor" ? "patient_id" : "doctor_id");
    if (!selected && requested) {
      const created = await apiRequest<{ id: string }>("/messages/conversations", { method: "POST", body: JSON.stringify({ participant_id: requested }) });
      selected = created.id;
    }
    if (!selected && items[0]) selected = items[0].id;
    renderConversations(items);
    await loadMessages();
  }

  async function send(clientId: string, content: string) {
    if (!selected) return;
    try {
      await apiRequest(`/messages/conversations/${selected}/messages`, { method: "POST", body: JSON.stringify({ client_message_id: clientId, content }) });
      failed.delete(clientId);
      if (status) status.textContent = "Message sent";
      await loadMessages();
    } catch (error) {
      failed.set(clientId, { content, error: error instanceof Error ? error.message : "Unable to send message" });
      if (status) status.textContent = "Message failed. Retry when connected.";
      await loadMessages();
    }
  }

  function connectEvents() {
    if (!selected) return;
    void apiStream(`/messages/conversations/${selected}/events`).then(response => {
      if (connection) connection.textContent = "Connected";
      const reader = response.body?.getReader();
      if (!reader) return;
      const decoder = new TextDecoder();
      const read = (): void => { void reader.read().then(({ done, value }) => { if (done) { if (connection) connection.textContent = "Reconnecting…"; setTimeout(connectEvents, 500); return; } const chunk = decoder.decode(value); if (chunk.includes("event: message")) void loadMessages(); if (chunk.includes("event: typing") && typing) typing.textContent = chunk.includes('"is_typing": true') ? "Typing…" : ""; read(); }); };
      read();
    }).catch(() => { if (connection) connection.textContent = "Polling for updates"; });
  }

  list?.addEventListener("click", event => { const button = (event.target as Element).closest<HTMLButtonElement>("[data-id]"); if (button) { selected = button.dataset.id ?? null; renderConversations([]); void loadMessages().then(connectEvents); } });
  start?.addEventListener("click", async () => { const id = participant?.value.trim(); if (!id) return; try { const created = await apiRequest<{ id: string }>("/messages/conversations", { method: "POST", body: JSON.stringify({ participant_id: id }) }); selected = created.id; if (status) status.textContent = "Conversation ready"; await loadConversations(); connectEvents(); } catch (error) { if (status) status.textContent = error instanceof Error ? error.message : "Unable to start conversation"; } });
  form?.addEventListener("submit", event => { event.preventDefault(); const content = input?.value.trim(); if (!content || !selected) return; const id = crypto.randomUUID(); if (input) input.value = ""; void send(id, content); });
  let typingTimer: number | undefined;
  input?.addEventListener("input", () => { if (!selected) return; void apiRequest(`/messages/conversations/${selected}/typing`, { method: "POST", body: JSON.stringify({ is_typing: true }) }); window.clearTimeout(typingTimer); typingTimer = window.setTimeout(() => { if (selected) void apiRequest(`/messages/conversations/${selected}/typing`, { method: "POST", body: JSON.stringify({ is_typing: false }) }); }, 1200); });
  messages?.addEventListener("click", event => { const button = (event.target as Element).closest<HTMLButtonElement>(".retry-message"); const id = button?.dataset.clientId; const pending = id ? failed.get(id) : undefined; if (id && pending) void send(id, pending.content); });
  void (async () => { try { const me = await apiRequest<{ id: string }>("/auth/me"); currentUserId = me.id; await loadContacts(); await loadConversations(); connectEvents(); } catch (error) { if (status) status.textContent = error instanceof Error ? error.message : "Unable to load messages"; if (connection) connection.textContent = "Offline"; } })();
}
