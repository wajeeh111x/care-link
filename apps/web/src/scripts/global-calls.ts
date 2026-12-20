import { ApiError, apiRequest, initializeProtectedSession } from "../lib/auth";
import { currentPreferences, playTone } from "../lib/communication-preferences";
import { calls, type Peer } from "./voice-call";

const notice = document.querySelector("#global-call-notice");
let noticeTimer: number;
export const callController = calls(message => {
  if (!notice) return;
  notice.textContent = message;
  clearTimeout(noticeTimer);
  noticeTimer = window.setTimeout(() => { notice.textContent = ""; }, 6500);
}, (frequency, duration) => {
  if (currentPreferences().call_ringtone) playTone(frequency, duration);
});

if (!document.querySelector("#dm")) {
  let timer: number;
  let stopped = false;
  async function poll() {
    try {
      const user = await initializeProtectedSession();
      if (user.role === "admin") return;
      if (!document.hidden || callController.busy()) {
        const rows = await apiRequest<Peer[]>("/messages/conversations");
        if (!stopped) await callController.update(rows, user.id, false);
      }
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        callController.stop(false);
        return;
      }
    }
    if (!stopped) timer = window.setTimeout(poll, 3500);
  }
  void poll();
  window.addEventListener("pagehide", () => { stopped=true; clearTimeout(timer); });
}

window.addEventListener("pagehide", () => callController.stop());
window.addEventListener("pageshow", event => { if (event.persisted) location.reload(); });

// The WebRTC connection belongs to this document. Keep it open while users
// follow a workspace link during a call.
document.addEventListener("click", event => {
  if (!callController.busy() || event.defaultPrevented || event.button !== 0
      || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
  const link = (event.target as Element | null)?.closest<HTMLAnchorElement>("a[href]");
  if (!link || link.target || link.hasAttribute("download")) return;
  const url = new URL(link.href);
  const workspace = /^\/(patient|doctor)\//.test(url.pathname)
    || url.pathname === "/communication-settings";
  if (url.origin !== location.origin || !workspace
      || url.pathname === location.pathname) return;
  link.target = "_blank";
  link.rel = "noopener";
  window.setTimeout(() => { link.removeAttribute("target"); link.removeAttribute("rel"); }, 0);
});
