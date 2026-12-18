import { publicApiRequest } from "../lib/auth";
import type { DoctorDirectory, PublicDoctor } from "../lib/doctors";

type Specialty = { slug: string; name: string; description: string; icon: string; verified_doctor_count: number };
const form = document.querySelector<HTMLFormElement>("#filters")!;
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
  categories.innerHTML = items.map(item => `<button type="button" class="specialty-card" data-specialty="${esc(item.slug)}"><span class="specialty-icon" aria-hidden="true">${esc(item.icon === "heart" ? "♡" : item.icon === "brain" ? "◉" : item.icon === "bone" ? "◇" : item.icon === "eye" ? "◌" : "✦")}</span><h2>${esc(item.name)}</h2><p>${esc(item.description)}</p><small>${item.verified_doctor_count} verified doctor${item.verified_doctor_count === 1 ? "" : "s"}</small></button>`).join("");
}
function renderDoctors(data: DoctorDirectory) {
  categories.hidden = true; results.hidden = false; back.hidden = false;
  results.innerHTML = data.items.map((doctor: PublicDoctor) => `<article class="doctor-card"><div class="doctor-top"><span class="doctor-avatar">${esc(initials(doctor.full_name))}</span><div><h2>${esc(doctor.full_name)}</h2><p>${esc(doctor.specialization ?? "Specialist")} · ${esc(doctor.city ?? "Location unavailable")}</p></div></div><span class="badge">✓ Verified</span><p>${esc(doctor.qualifications ?? "Qualifications not provided")}</p><p>${doctor.experience_years} years · PKR ${esc(doctor.fee)} · ★ ${esc(doctor.rating_avg)} (${doctor.rating_count})</p><p>${esc(doctor.consultation_types.join(" · ") || "Consultation type unavailable")}</p><div class="doctor-actions"><a class="button secondary" href="/patient/doctors/${encodeURIComponent(doctor.user_id)}">View profile</a><a class="button" href="/patient/doctors/${encodeURIComponent(doctor.user_id)}">Book appointment</a></div></article>`).join("");
  pages.innerHTML = `${data.page > 1 ? `<button class="secondary" type="button" id="prev">Previous</button>` : ""}${data.page * data.page_size < data.total ? `<button type="button" id="next">Next</button>` : ""}`;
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
