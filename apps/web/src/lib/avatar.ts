import { apiDownload } from "./auth";

const requests = new Map<string, Promise<Blob | null>>();
const queued: (() => void)[] = [];
let pending = 0;

async function fetchAvatar(id: string) {
  if (pending >= 4) await new Promise<void>(resolve => queued.push(resolve));
  pending++;
  try {
    return await apiDownload("/communication/avatars/" + encodeURIComponent(id));
  } catch {
    return null;
  } finally {
    pending--;
    queued.shift()?.();
  }
}

export async function showAvatar(element: HTMLElement, id: string | undefined, name: string) {
  element.classList.add("profile-avatar");
  element.textContent = name.trim().split(/\s+/).slice(0, 2).map(word => word[0]).join("").toUpperCase();
  element.dataset.avatarId = id ?? "";
  if (!id) return;
  let request = requests.get(id);
  if (!request) {
    request = fetchAvatar(id);
    requests.set(id, request);
    if (requests.size > 64) {
      const oldest = requests.keys().next().value;
      if (oldest) requests.delete(oldest);
    }
  }
  const blob = await request;
  if (!blob || !element.isConnected || element.dataset.avatarId !== id) return;
  const image = new Image();
  image.alt = "";
  const url = URL.createObjectURL(blob);
  image.onerror = () => URL.revokeObjectURL(url);
  image.onload = () => {
    URL.revokeObjectURL(url);
    if (element.isConnected && element.dataset.avatarId === id) element.replaceChildren(image);
  };
  image.src = url;
}

export function invalidateAvatar(id: string) {
  requests.delete(id);
}
