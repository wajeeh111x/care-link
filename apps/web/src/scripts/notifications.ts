import { apiRequest } from "../lib/auth";

type Notice={id:string;kind:string;created_at:string;read_at:string|null;conversation_id:string|null};
const toggle=document.querySelector<HTMLButtonElement>("#notification-toggle");
const panel=document.querySelector<HTMLElement>("#notification-panel");
const list=document.querySelector<HTMLElement>("#notification-list");
const badge=document.querySelector<HTMLElement>("#notification-badge");
const read=document.querySelector<HTMLButtonElement>("#notification-read");
const permission=document.querySelector<HTMLButtonElement>("#notification-permission");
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
async function refresh(){try{render(await apiRequest<Notice[]>("/messages/notifications"))}catch{if(list)list.textContent="Notifications unavailable."}}
toggle?.addEventListener("click",()=>{if(panel){panel.hidden=!panel.hidden;toggle.setAttribute("aria-expanded",String(!panel.hidden));if(!panel.hidden)void refresh()}});
read?.addEventListener("click",async()=>{await apiRequest("/messages/notifications/read",{method:"POST"}).catch(()=>{});await refresh()});
permission?.addEventListener("click",async()=>{if("Notification" in window){const result=await Notification.requestPermission();permission.textContent=result==="granted"?"Browser alerts enabled":"Browser alerts blocked"}});
void refresh();window.setInterval(()=>void refresh(),15_000);
