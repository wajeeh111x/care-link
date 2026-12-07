import { apiRequest } from "../lib/auth";
import { escapeHtml as esc } from "../lib/html";
import type { PublicDoctor } from "../lib/doctors";
type Doctor = PublicDoctor & {status:string;license_no:string};
type Result = {items:Doctor[];total:number;page_size:number};
const list=document.querySelector<HTMLElement>("#list")!,status=document.querySelector<HTMLElement>("#status")!,filter=document.querySelector<HTMLSelectElement>("#filter")!,pages=document.querySelector<HTMLElement>("#pages")!;
const dialog=document.querySelector<HTMLDialogElement>("#doctor-dialog")!,details=document.querySelector<HTMLElement>("#doctor-details")!,form=document.querySelector<HTMLFormElement>("#decision-form")!,feedback=document.querySelector<HTMLElement>("#decision-status")!,reason=document.querySelector<HTMLTextAreaElement>("#reason")!;
let page=1,selected="";
async function load(){status.textContent="Loading doctors…";try{
const data=await apiRequest<Result>(`/admin/doctors?page=${page}&page_size=10${filter.value?"&status="+encodeURIComponent(filter.value):""}`);
list.innerHTML='<table><thead><tr><th>Professional</th><th>Specialty</th><th>Verification</th><th>Review</th></tr></thead><tbody>'+data.items.map(d=>`<tr><td>${esc(d.full_name)}</td><td>${esc(d.specialization)||"Not provided"}</td><td><span class="badge">${esc(d.status)}</span></td><td><button data-id="${esc(d.user_id)}" class="secondary">View details</button></td></tr>`).join("")+'</tbody></table>';
status.textContent=data.total?`${data.total} doctors · Page ${page}`:"No doctors match this status.";
pages.innerHTML=(page>1?'<button data-page="previous" class="secondary">Previous</button>':'')+(page*data.page_size<data.total?'<button data-page="next">Next</button>':'');
}catch(e){status.textContent=e instanceof Error?e.message:"Unable to load doctors. Please retry.";}}
list.addEventListener("click",async e=>{if(!(e.target instanceof Element))return;const button=e.target.closest<HTMLButtonElement>("button[data-id]");if(!button?.dataset.id)return;selected=button.dataset.id;details.textContent="Loading professional details…";feedback.textContent="";form.hidden=true;reason.value="";dialog.showModal();try{const d=await apiRequest<Doctor>(`/admin/doctors/${encodeURIComponent(selected)}`);details.innerHTML=`<h3>${esc(d.full_name)}</h3><span class="badge">${esc(d.status)}</span><p>${esc(d.specialization)} · ${esc(d.city)}</p><p>License: ${esc(d.license_no)}</p><p>${esc(d.qualifications)}</p><p>${esc(d.experience_years)} years experience · Fee ${esc(d.fee)}</p><p>${esc(d.clinic)}</p><p>${esc(d.bio)}</p>`;form.hidden=d.status!=="pending";}catch(e){feedback.textContent=e instanceof Error?e.message:"Unable to load details";}});
document.querySelector("#close-dialog")!.addEventListener("click",()=>dialog.close());
dialog.addEventListener("click",e=>{if(e.target===dialog){const r=dialog.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)dialog.close();}});
form.addEventListener("submit",async e=>{e.preventDefault();const button=e.submitter;if(!(button instanceof HTMLButtonElement))return;const action=button.value;if(action==="reject"&&!reason.value.trim()){feedback.textContent="Enter a rejection reason.";reason.focus();return;}
const buttons=form.querySelectorAll<HTMLButtonElement>('button');buttons.forEach(b=>b.disabled=true);feedback.textContent="Recording decision…";
try{await apiRequest(`/admin/doctors/${encodeURIComponent(selected)}/${action}`,{method:"POST",body:JSON.stringify(action==="reject"?{reason:reason.value.trim()}:{})});form.hidden=true;feedback.textContent="Decision recorded successfully.";await load();}catch(e){feedback.textContent=e instanceof Error?e.message:"Decision failed. Please retry.";}finally{buttons.forEach(b=>b.disabled=false);}});
filter.addEventListener("change",()=>{page=1;void load();});pages.addEventListener("click",e=>{if(!(e.target instanceof HTMLButtonElement))return;page+=e.target.dataset.page==="next"?1:-1;void load();});void load();
