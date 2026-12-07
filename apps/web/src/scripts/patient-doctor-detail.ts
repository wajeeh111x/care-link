import { escapeHtml as esc } from "../lib/html";
import { publicApiRequest } from "../lib/auth";
import type { PublicDoctor } from "../lib/doctors";
const status=document.querySelector<HTMLElement>("#status")!;const profile=document.querySelector<HTMLElement>("#profile")!;
const id=profile.dataset.doctorId;
async function load(){if(!id){status.textContent="Doctor not found";return;}try{const d=await publicApiRequest<PublicDoctor>(`/doctors/${encodeURIComponent(id)}`);profile.innerHTML=`<h1>${esc(d.full_name)}</h1><h2>${esc(d.specialization??"General practice")}</h2><p>${esc(d.qualifications??"")}</p><p>${esc(d.experience_years)} years · ${esc(d.city??"")} · ${esc(d.clinic??"")}</p><p>${esc(d.bio??"")}</p><p>Consultation: ${esc(d.consultation_types.join(" / "))} · Fee: ${esc(d.fee)}</p>`;profile.hidden=false;status.textContent="";}catch(e){status.textContent=e instanceof Error?e.message:"Unable to load doctor";}}void load();
