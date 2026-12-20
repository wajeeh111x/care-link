import { apiRequest, initializeProtectedSession } from "../lib/auth";
import { currentPreferences, loadPreferences, playTone } from "../lib/communication-preferences";
import { showAvatar } from "../lib/avatar";

type Notice={id:string;kind:string;created_at:string;read_at:string|null;conversation_id:string|null;muted?:boolean};
const toggle=document.querySelector<HTMLButtonElement>("#notification-toggle");
const panel=document.querySelector<HTMLElement>("#notification-panel");
const list=document.querySelector<HTMLElement>("#notification-list");
const badge=document.querySelector<HTMLElement>("#notification-badge");
const read=document.querySelector<HTMLButtonElement>("#notification-read");
const label=(kind:string)=>kind.replaceAll("_"," ").replace(/\b\w/g,x=>x.toUpperCase());
function render(rows:Notice[]){
  const unread=rows.filter(row=>!row.read_at).length;
  if(badge){badge.hidden=!unread;badge.textContent=String(unread)}
  if(!list)return;
  list.replaceChildren();
  if(!rows.length){list.textContent="No notifications yet.";return}
  for(const row of rows){
    const item=document.createElement("div");item.className="notification-item"+(row.read_at?"":" unread");
    item.textContent=label(row.kind);
    const time=document.createElement("span");time.className="notification-time";time.textContent=new Date(row.created_at).toLocaleString();item.append(time);list.append(item);
  }
}
let seen: Set<string> | undefined;
let running = false;
let timer: number;
let stopped = false;

async function announce(userId: string, key: string, kind: string) {
  if (!navigator.locks || currentPreferences().do_not_disturb) return;
  await navigator.locks.request("carelink-alert-" + key, () => {
    if (stopped || currentPreferences().do_not_disturb) return;
    const storageKey = "carelink-alerts-" + userId;
    try {
      const recent: string[] = JSON.parse(localStorage.getItem(storageKey) ?? "[]");
      if (recent.includes(key)) return;
      localStorage.setItem(storageKey, JSON.stringify([...recent.slice(-95), key]));
    } catch { return; }
    const prefs = currentPreferences();
    if (kind === "new_message" && prefs.message_sounds) playTone(760, 140);
    if (prefs.browser_alerts && "Notification" in window && Notification.permission === "granted") {
      const body = kind === "appointment" ? "You have an upcoming appointment."
        : kind === "missed_call" ? "You have a missed call." : "You have a new message.";
      try { new Notification("CareLink", {body, tag:key}); } catch { /* Some mobile browsers require a service worker. */ }
    }
  });
}

async function refresh() {
  if (running || stopped || document.hidden) return;
  running = true;
  try {
    const user = await initializeProtectedSession();
    if (user.role === "admin") { render([]); return; }
    const prefs = await loadPreferences().catch(() => null);
    const rows = await apiRequest<Notice[]>("/messages/notifications");
    render(rows);
    for (const row of rows) {
      if (prefs && seen && !seen.has(row.id) && !row.read_at && !row.muted) {
        void announce(user.id, row.id, row.kind);
      }
    }
    seen = new Set(rows.map(row => row.id));
    if (prefs?.appointment_reminders) {
      const upcoming = await apiRequest<{id:string;start_at:string}[]>("/communication/reminders");
      reminderList?.replaceChildren();
      for (const reminder of upcoming) {
        const key = reminder.id + reminder.start_at;
        const item = document.createElement("div");
        item.className = "notification-item";
        item.textContent = "Upcoming appointment · " + new Date(reminder.start_at).toLocaleTimeString();
        reminderList?.append(item);
        if (!seenReminders.has(key)) void announce(user.id, key, "appointment");
        seenReminders.add(key);
      }
    } else reminderList?.replaceChildren();
  } catch { if (list) list.textContent = "Notifications unavailable."; }
  finally { running = false; }
}
const seenReminders = new Set<string>();
const reminderList = document.querySelector("#appointment-reminders");
toggle?.addEventListener("click",()=>{if(panel){panel.hidden=!panel.hidden;toggle.setAttribute("aria-expanded",String(!panel.hidden));if(!panel.hidden)void refresh()}});
read?.addEventListener("click",async()=>{await apiRequest("/messages/notifications/read",{method:"POST"}).catch(()=>{});await refresh()});
void initializeProtectedSession().then(user => {
  const avatar = document.querySelector<HTMLElement>("[data-account-avatar]");
  if (avatar && user.role !== "admin") void showAvatar(avatar, user.id, user.email.split("@")[0]);
}).catch(() => {});
async function poll() {
  await refresh();
  if (!stopped) timer = window.setTimeout(poll, 20_000);
}
void poll();
window.addEventListener("pagehide", () => { stopped=true; clearTimeout(timer); });
