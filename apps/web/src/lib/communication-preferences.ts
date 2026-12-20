import { apiRequest } from "./auth";

export const defaultPreferences = {
  message_sounds: true,
  call_ringtone: true,
  browser_alerts: false,
  appointment_reminders: true,
  do_not_disturb: false,
};
export type Preferences = typeof defaultPreferences;
let preferences: Preferences = defaultPreferences;
let audio: AudioContext | undefined;

export const currentPreferences = () => preferences;
export async function loadPreferences() {
  preferences = await apiRequest<Preferences>("/communication/preferences");
  return preferences;
}

window.addEventListener("pointerdown", unlockAudio);
window.addEventListener("keydown", unlockAudio);
function unlockAudio() {
  if (!("AudioContext" in window)) return;
  audio ??= new AudioContext();
  if (audio.state === "suspended") void audio.resume().catch(() => {});
}
window.addEventListener("pagehide", () => {
  if (audio) void audio.close().catch(() => {});
  audio = undefined;
});

export function playTone(frequency: number, duration = 400) {
  if (!audio || audio.state !== "running" || preferences.do_not_disturb) return;
  const oscillator = audio.createOscillator();
  const gain = audio.createGain();
  oscillator.frequency.value = frequency;
  gain.gain.value = 0.03;
  oscillator.connect(gain).connect(audio.destination);
  oscillator.start();
  oscillator.stop(audio.currentTime + duration / 1000);
  oscillator.onended = () => { oscillator.disconnect(); gain.disconnect(); };
}
