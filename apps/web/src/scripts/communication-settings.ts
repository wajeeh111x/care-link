import { ApiError, apiRequest, initializeProtectedSession } from "../lib/auth";
import { invalidateAvatar, showAvatar } from "../lib/avatar";
import { loadPreferences } from "../lib/communication-preferences";

const node = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const status = node("settings-status");
const form = node<HTMLFormElement>("notification-settings");
const preferencesStatus = node("preferences-status");
const file = node<HTMLInputElement>("avatar-file");
const canvas = node<HTMLCanvasElement>("avatar-crop");
const controls = node("crop-controls");
const save = node<HTMLButtonElement>("avatar-save");
const remove = node<HTMLButtonElement>("avatar-remove");
const avatarStatus = node("avatar-status");
let source: ImageBitmap | undefined;
let selection = 0;
const slider = (id: string) => node<HTMLInputElement>(id).valueAsNumber;

function draw() {
  if (!source) return;
  const size = Math.min(source.width, source.height) / slider("crop-zoom");
  const x = (source.width - size) * slider("crop-x");
  const y = (source.height - size) * slider("crop-y");
  canvas.getContext("2d")?.drawImage(source, x, y, size, size, 0, 0, 320, 320);
}

file.onchange = async () => {
  const version = ++selection;
  source?.close();
  source = undefined;
  save.disabled = true;
  controls.hidden = true;
  const image = file.files?.[0];
  if (!image) return;
  try {
    if (image.size > 2 * 1024 * 1024 || !["image/jpeg", "image/png", "image/webp"].includes(image.type)) {
      throw new Error();
    }
    const bitmap = await createImageBitmap(image);
    if (version !== selection || bitmap.width * bitmap.height > 16_000_000) {
      bitmap.close();
      if (version === selection) throw new Error();
      return;
    }
    source = bitmap;
    controls.hidden = false;
    draw();
    save.disabled = false;
    avatarStatus.textContent = "";
  } catch {
    if (version === selection) avatarStatus.textContent = "Choose a valid JPEG, PNG or WebP under 2 MB.";
  }
};
controls.addEventListener("input", draw);
window.addEventListener("pagehide", () => { selection++; source?.close(); });

void (async () => {
  try {
    const user = await initializeProtectedSession();
    node<HTMLAnchorElement>("settings-back").href = `/${user.role}/dashboard`;
    if (user.role !== "admin") {
      node("avatar-settings").hidden = false;
      const updateAvatar = () => showAvatar(node("avatar-preview"), user.id, user.email.split("@")[0]);
      void updateAvatar();
      async function changePicture(method: "PUT" | "DELETE") {
        save.disabled = remove.disabled = file.disabled = true;
        avatarStatus.textContent = "Updating profile picture…";
        try {
          const body = method === "PUT" ? await new Promise<Blob | null>(resolve =>
            canvas.toBlob(resolve, "image/jpeg", 0.88)) : undefined;
          if (method === "PUT" && !body) throw new Error();
          await apiRequest("/communication/avatar", { method, body });
          invalidateAvatar(user.id);
          await updateAvatar();
          source?.close();
          source = undefined;
          controls.hidden = true;
          file.value = "";
          avatarStatus.textContent = method === "PUT" ? "Profile picture saved." : "Profile picture removed.";
        } catch {
          avatarStatus.textContent = "Could not update your profile picture. Try again.";
        } finally {
          remove.disabled = file.disabled = false;
          save.disabled = !source;
        }
      }
      save.onclick = () => void changePicture("PUT");
      remove.onclick = () => void changePicture("DELETE");
    }
    const preferences = await loadPreferences();
    for (const [key, value] of Object.entries(preferences)) {
      const field = form.elements.namedItem(key) as HTMLInputElement;
      field.checked = value;
    }
    form.hidden = false;
    status.textContent = "";
    form.onsubmit = async event => {
      event.preventDefault();
      preferencesStatus.textContent = "Saving…";
      try {
        const body = Object.fromEntries(Object.keys(preferences).map(key =>
          [key, (form.elements.namedItem(key) as HTMLInputElement).checked]));
        await apiRequest("/communication/preferences", {method:"PUT", body:JSON.stringify(body)});
        await loadPreferences();
        preferencesStatus.textContent = "Preferences saved.";
      } catch {
        preferencesStatus.textContent = "Could not save preferences. Try again.";
      }
    };
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) location.assign("/login");
    else status.textContent = "Settings are temporarily unavailable.";
  }
})();
node("enable-browser-alerts").onclick = async () => {
  preferencesStatus.textContent = "Notification" in window
    ? `Browser permission: ${await Notification.requestPermission()}.`
    : "Browser alerts are unavailable on this device.";
};
