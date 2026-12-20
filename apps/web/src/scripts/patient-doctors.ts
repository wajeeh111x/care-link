import { publicApiRequest } from "../lib/auth";
import { showAvatar } from "../lib/avatar";
import type { DoctorDirectory, PublicDoctor } from "../lib/doctors";

type Specialty = { slug: string; name: string; description: string; icon: string; verified_doctor_count: number };
const form = document.querySelector<HTMLFormElement>("#filters")!;
const specialtyIcons: Record<string, string> = {
  "cardiology": "M12 21C-8 8 6 -1 12 6C18 -1 32 8 12 21ZM4 12H9L11 9L13 15L15 12H20",
  "dermatology": "M12 2Q-4 21 12 22Q28 21 12 2ZM9 17L7 14M18 3V9M15 6H21",
  "neurology": "M12 5C11 1 5 2 6 7C1 7 1 14 5 15C3 21 11 23 12 19C13 23 21 21 19 15C23 14 23 7 18 7C19 2 13 1 12 5V19M6 7L8 9M19 15L16 14",
  "orthopedics": "M7 14L14 7C12 1 19 1 19 5C23 5 23 12 17 10L10 17C12 23 5 23 5 19C1 19 1 12 7 14Z",
  "ophthalmology": "M2 12Q12 -3 22 12Q12 27 2 12ZM15 12A3 3 0 1 1 9 12A3 3 0 1 1 15 12",
  "dentistry": "M12 5C4 0 2 7 5 13Q8 28 10 17Q12 10 14 17Q16 28 19 13C22 7 20 0 12 5Z",
  "pediatrics": "M21 12A9 9 0 1 1 3 12A9 9 0 1 1 21 12M9 10H9.5M15 10H15.5M9 15Q12 18 15 15M12 3Q9 8 14 6",
  "gynecology": "M18 8A6 6 0 1 1 6 8A6 6 0 1 1 18 8M12 14V22M8 18H16",
  "pulmonology": "M12 2V10L8 14M12 10L16 14M9 7Q4 7 2 19Q2 22 10 18V7ZM15 7Q20 7 22 19Q22 22 14 18V7Z",
  "general-medicine": "M9 3H15V9H21V15H15V21H9V15H3V9H9Z",
  "ent": "M5 10C4 0 20 0 19 10Q19 13 15 16C14 23 7 23 7 17M9 10C9 5 16 6 15 10L12 14",
  "endocrinology": "M12 2Q-4 21 12 22Q28 21 12 2ZM8 15H16M12 11V19",
  "psychiatry": "M8 21V17L4 16L6 11C5 0 21 1 20 11L17 17V21M10 10H16M13 7V13",
  "radiology": "M3 8V3H8M16 3H21V8M3 16V21H8M16 21H21V16M3 12H21M8 8H16M8 16H16",
  "nephrology": "M10 10C14 0 2 1 2 12C2 21 10 20 8 14L10 10ZM14 10C10 0 22 1 22 12C22 21 14 20 16 14L14 10ZM8 13Q11 13 11 22M16 13Q13 13 13 22",
  "other": "M3 3H10V10H3ZM14 3H21V10H14ZM3 14H10V21H3ZM14 14H21V21H14Z",
};

const categories = document.querySelector<HTMLElement>("#categories")!;
const results = document.querySelector<HTMLElement>("#results")!;
const status = document.querySelector<HTMLElement>("#status")!;
const pages = document.querySelector<HTMLElement>("#pages")!;
const advanced = document.querySelector<HTMLElement>("#advanced-filters")!;
const back = document.querySelector<HTMLButtonElement>("#back-categories")!;
const title = document.querySelector<HTMLElement>("#discovery-title")!;
const subtitle = document.querySelector<HTMLElement>("#discovery-subtitle")!;
const esc = (value: unknown) => String(value ?? "").replace(/[&<>'"]/g, char => ({"&":"&amp;","<":"&lt;",">":"&gt;","'":"&#39;",'"':"&quot;"}[char] ?? char));
const initials = (name: string) => name.split(/\s+/).map(part => part[0]).join("").slice(0, 2).toUpperCase();
let selected = new URLSearchParams(location.search).get("specialty") ?? "";
let page = Number(new URLSearchParams(location.search).get("page") || 1);
let timer: number | undefined;

function syncUrl() {
  const query = new URLSearchParams();
  for (const [key, value] of new FormData(form).entries()) if (value) query.set(key, String(value));
  if (selected) query.set("specialty", selected); else query.delete("specialty");
  if (page > 1) query.set("page", String(page)); else query.delete("page");
  history.pushState({}, "", `${location.pathname}?${query.toString()}`.replace(/\?$/, ""));
}
function queryValues() { return Object.fromEntries(new FormData(form).entries()) as Record<string, string>; }
function renderCategories(items: Specialty[]) {
  categories.hidden = false; results.hidden = true; back.hidden = true;
  categories.innerHTML = items.map(item => `<button type="button" class="specialty-card" data-specialty="${esc(item.slug)}"><span class="specialty-icon" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round"><path d="${specialtyIcons[item.slug] ?? specialtyIcons.other}"/></svg></span><h2>${esc(item.name)}</h2><p>${esc(item.description)}</p><small>${item.verified_doctor_count} verified doctor${item.verified_doctor_count === 1 ? "" : "s"}</small></button>`).join("");
}
function renderDoctors(data: DoctorDirectory) {
  categories.hidden = true; results.hidden = false; back.hidden = false;
  results.innerHTML = data.items.map((doctor: PublicDoctor) => `<article class="doctor-card"><div class="doctor-top"><span data-doctor-avatar="${esc(doctor.user_id)}" class="doctor-avatar">${esc(initials(doctor.full_name))}</span><div><h2>${esc(doctor.full_name)}</h2><p>${esc(doctor.specialization ?? "Specialist")} · ${esc(doctor.city ?? "Location unavailable")}</p></div></div><span class="badge">✓ Verified</span><p>${esc(doctor.qualifications ?? "Qualifications not provided")}</p><p>${doctor.experience_years} years · PKR ${esc(doctor.fee)} · ★ ${esc(doctor.rating_avg)} (${doctor.rating_count})</p><p>${esc(doctor.consultation_types.join(" · ") || "Consultation type unavailable")}</p><div class="doctor-actions"><a class="button secondary" href="/patient/doctors/${encodeURIComponent(doctor.user_id)}">View profile</a><a class="button" href="/patient/doctors/${encodeURIComponent(doctor.user_id)}">Book appointment</a></div></article>`).join("");
  pages.innerHTML = `${data.page > 1 ? `<button class="secondary" type="button" id="prev">Previous</button>` : ""}${data.page * data.page_size < data.total ? `<button type="button" id="next">Next</button>` : ""}`;
  results.querySelectorAll<HTMLElement>("[data-doctor-avatar]").forEach((node, index) => {
    const doctor = data.items[index];
    if (doctor) void showAvatar(node, doctor.user_id, doctor.full_name);
  });
  status.textContent = `${data.total} verified doctor${data.total === 1 ? "" : "s"}`;
}
async function loadCategories() { status.textContent = "Loading specialties…"; try { renderCategories(await publicApiRequest<Specialty[]>("/specialties")); status.textContent = "Choose a specialty to explore verified doctors."; } catch { status.textContent = "Unable to load specialties."; categories.innerHTML = `<button type="button" id="retry" class="secondary">Retry</button>`; } }
async function loadDoctors() { const values = queryValues(); const params = new URLSearchParams(); Object.entries(values).forEach(([key, value]) => { if (value) params.set(key, value); }); params.set("page", String(page)); params.set("page_size", "12"); params.set("specialty", selected); status.textContent = "Loading verified doctors…"; try { renderDoctors(await publicApiRequest<DoctorDirectory>(`/doctors?${params}`)); } catch { status.textContent = "Unable to load doctors. Please retry."; results.innerHTML = `<button type="button" id="retry" class="secondary">Retry</button>`; } }
function load() { syncUrl(); if (selected) { const item = selected.replaceAll("-", " "); title.textContent = `${item.replace(/\b\w/g, letter => letter.toUpperCase())} specialists`; subtitle.textContent = "Verified doctors available in this specialty."; void loadDoctors(); } else { title.textContent = "Find the right specialist"; subtitle.textContent = "Explore medical specialties and connect with verified doctors."; void loadCategories(); } }
categories.addEventListener("click", event => { const element = event.target as Element; const button = element.closest<HTMLButtonElement>("[data-specialty]"); if (button?.dataset.specialty) { selected = button.dataset.specialty; page = 1; load(); } else if (element.closest("#retry")) void loadCategories(); });
results.addEventListener("click", event => { if ((event.target as Element).closest("#retry")) void loadDoctors(); });
pages.addEventListener("click", event => { if ((event.target as Element).id === "prev") { page -= 1; loadDoctors(); } if ((event.target as Element).id === "next") { page += 1; loadDoctors(); } });
back.addEventListener("click", () => { selected = ""; page = 1; load(); });
document.querySelector("#toggle-filters")?.addEventListener("click", () => { advanced.hidden = !advanced.hidden; });
document.querySelector("#clear-filters")?.addEventListener("click", () => { form.reset(); page = 1; load(); });
form.addEventListener("submit", event => { event.preventDefault(); page = 1; load(); });
form.querySelector<HTMLInputElement>('input[name="q"]')?.addEventListener("input", () => { window.clearTimeout(timer); timer = window.setTimeout(() => { page = 1; if (selected) void loadDoctors(); }, 350); });
window.addEventListener("popstate", () => { const query = new URLSearchParams(location.search); selected = query.get("specialty") ?? ""; page = Number(query.get("page") || 1); load(); });
load();
