import { apiRequest, apiDownload, initializeProtectedSession } from "../lib/auth";
import { calls } from "./voice-call";

type Contact = {participant_id:string; name:string; statuses:string[]};
type Thread = {id:string; participant_id:string; participant_name:string; unread_count:number; typing:boolean; call:null|{id:string;caller:string;phase:string;kind?:"audio"|"video"}};
type Msg = {id:string; sender_id:string; content:string; media_type:string|null; file_name?:string|null; file_size?:number|null; reply_to_id?:string|null; edited_at?:string|null; deleted_at?:string|null; created_at:string; read_at:string|null};
type CallRow = {kind:string;status:string;started_at:string};
const el = <T extends HTMLElement = HTMLElement>(id:string) => document.getElementById(id) as T;
const root=el("dm"), feed=el("feed"), list=el("contacts"), draft=el<HTMLTextAreaElement>("draft");
const search=el<HTMLInputElement>("search-chat"), file=el<HTMLInputElement>("file"), messageSearch=el<HTMLInputElement>("search-messages");
const say=(s:string)=>{el("notice").textContent=s};
const post=(body:unknown)=>({method:"POST",body:JSON.stringify(body)});
const base="/messages/conversations";
let me="", current="", peer="", generation=0, historySize=50, syncing=false;
let contacts:Contact[]=[], threads:Thread[]=[], last="", priorList="", replying:Msg|undefined, editing:Msg|undefined;
let recording:MediaRecorder|undefined, recordingTimer=0, capturing=false;
const urls=new Set<string>();
const drafts=new Map<string,string>();
type Pending={id:string; text:string; file?:Blob; replyTo?:string};
const failed=new Map<string,Pending[]>();
const call=calls(say);
function release(){for(const url of urls) URL.revokeObjectURL(url);urls.clear()}
function button(text:string,run:()=>void){
  const b=document.createElement("button"); b.type="button"; b.textContent=text;b.onclick=run;return b;
}
function drawList(){
  const key=JSON.stringify([contacts,threads,peer,search.value]);
  if(key===priorList)return;
  priorList=key;list.replaceChildren();
  const order=[...new Set([...threads.map(t=>t.participant_id),...contacts.map(c=>c.participant_id)])];
  for(const id of order){
    const c=contacts.find(x=>x.participant_id===id);
    if(!c||!c.name.toLowerCase().includes(search.value.toLowerCase()))continue;
    const t=threads.find(x=>x.participant_id===id);
    const b=button("",()=>void openChat(c));
    if(peer===id)b.className="chosen";
    const icon=document.createElement("span");icon.className="avatar";
    icon.textContent=c.name.split(" ").slice(0,2).map(w=>w[0]).join("").toUpperCase();
    const name=document.createElement("strong");name.textContent=c.name;
    const meta=document.createElement("small");
    meta.textContent=t?.typing?"Typing…":t?.unread_count?String(t.unread_count)+" unread":c.statuses.join(" · ").replaceAll("_"," ");
    name.append(meta);b.append(icon,name);list.append(b);
  }
  if(!list.childElementCount)list.textContent=search.value?"No matches":"No eligible appointment contacts yet.";
}
function closeChat(){
  generation++;if(current)drafts.set(current,draft.value);
  current="";peer="";last="";draft.value="";feed.replaceChildren();release();
  replying=undefined;editing=undefined;el("reply-preview").hidden=true;el("compose").hidden=true;root.classList.remove("open");el<HTMLButtonElement>("phone").disabled=true;el<HTMLButtonElement>("camera").disabled=true;el("pin-chat").hidden=true;el("mute-chat").hidden=true;
  el("who").textContent="Your messages";el("presence").textContent="Choose an appointment contact";say("");drawList();
}
async function openChat(c:Contact){
  if(recording||capturing){say("Finish your voice note first.");return}
  closeChat();const token=generation;
  peer=c.participant_id;root.classList.add("open");el("who").textContent=c.name;drawList();
  try{
    const t=threads.find(x=>x.participant_id===c.participant_id)??await apiRequest<{id:string}>(base,post({participant_id:c.participant_id}));
    if(token!==generation)return;
    current=t.id;historySize=50;draft.value=drafts.get(current)??"";
    el("compose").hidden=false;el<HTMLButtonElement>("phone").disabled=false;el<HTMLButtonElement>("camera").disabled=false;el("pin-chat").hidden=false;el("mute-chat").hidden=false;
    el("presence").textContent="Private conversation";await refresh();
  }catch{if(token===generation)say("Unable to open this conversation. Try again.")}
}
let fetchSeq=0;
async function refresh(){
  const id=current;if(!id)return;
  const seq=++fetchSeq;
  const data=await apiRequest<{items:Msg[];total:number}>(base+"/"+id+"/messages?page_size="+historySize);
  if(seq!==fetchSeq||id!==current)return;
  const key=JSON.stringify([data,failed.get(id)]);
  if(key!==last){
    const bottom=feed.scrollHeight-feed.scrollTop-feed.clientHeight<90||!last;
    last=key;release();feed.replaceChildren();
    if(data.total>data.items.length)feed.append(button("Earlier messages",()=>void older(id,2)));
    let day="";
    for(const m of data.items){
      const value=new Date(m.created_at);const today=new Date();const label=value.toDateString()===today.toDateString()?"Today":new Date(today.getTime()-86400000).toDateString()===value.toDateString()?"Yesterday":value.toLocaleDateString();
      if(label!==day){const sep=document.createElement("div");sep.className="date-separator";sep.textContent=label;feed.append(sep);day=label}
      feed.append(bubble(m,id));
    }
    if(!data.items.length)feed.append("Say hello to start this conversation.");
    for(const p of failed.get(id)??[])feed.append(button("Retry · "+p.text.slice(0,32),()=>void send(id,p)));
    if(bottom)feed.scrollTop=feed.scrollHeight;
  }
  if(!document.hidden&&data.items.some(m=>m.sender_id!==me&&!m.read_at))await apiRequest(base+"/"+id+"/read",{method:"POST"});
}
async function older(id:string,page:number){
  try{
    const data=await apiRequest<{items:Msg[];total:number}>(base+"/"+id+"/messages?page_size="+historySize+"&page="+page);
    if(current!==id)return;
    const height=feed.scrollHeight;feed.querySelector(":scope > button:first-child")?.remove();
    feed.prepend(...data.items.map(m=>bubble(m,id)));
    if(page*historySize<data.total)feed.prepend(button("Earlier messages",()=>void older(id,page+1)));
    feed.scrollTop+=feed.scrollHeight-height;
  }catch{say("Unable to load older messages.")}
}
function bubble(m:Msg,id:string){
  const item=document.createElement("article"),mine=m.sender_id===me;
  if(mine)item.className="mine";
  const body=document.createElement("div");
  if(m.deleted_at)body.textContent="Message deleted";
  else if(!m.media_type)body.textContent=m.content;
  else{
    const b=button(m.media_type.startsWith("audio")?"▶  Voice note":m.media_type.startsWith("image")?"Loading image…":`▣ ${m.file_name??"Document.pdf"} · ${m.file_size?Math.ceil(m.file_size/1024)+" KB":"PDF"}`,async()=>{
      b.disabled=true;
      try{
        const blob=await apiDownload(base+"/"+id+"/media/"+m.id);
        if(!b.isConnected||current!==id)return;
        const url=URL.createObjectURL(blob);urls.add(url);
        if(blob.type.startsWith("audio/")){const audio=new Audio(url);audio.controls=true;b.replaceWith(audio);void audio.play().catch(()=>{});}
        else if(blob.type.startsWith("image/")){const im=new Image();im.alt="Shared photo";im.src=url;im.onclick=()=>{const viewer=el<HTMLDialogElement>("image-viewer");el<HTMLImageElement>("full-image").src=url;viewer.showModal()};b.replaceWith(im)}
        else{
          const a=document.createElement("a");
          a.href=url;
          a.download="carelink.pdf";
          a.hidden=true;
          document.body.append(a);
          a.click();
          window.setTimeout(()=>{a.remove();URL.revokeObjectURL(url);urls.delete(url)},30_000);
        }
      }catch{say("Could not retrieve attachment.")}finally{b.disabled=false}
    });item.append(b);if(m.media_type.startsWith("image"))void (async()=>{try{const blob=await apiDownload(base+"/"+id+"/media/"+m.id);const url=URL.createObjectURL(blob);urls.add(url);const im=new Image();im.alt="Shared photo";im.loading="lazy";im.src=url;im.onclick=()=>{el<HTMLImageElement>("full-image").src=url;el<HTMLDialogElement>("image-viewer").showModal()};if(b.isConnected)b.replaceWith(im)}catch{}})();
  }
  item.prepend(body);
  if(m.reply_to_id){const quote=document.createElement("small");quote.textContent="↪ Reply";quote.className="reply-link";item.prepend(quote)}
  const actions=document.createElement("div");actions.className="message-actions";
  const react=button("♡",()=>void reactMessage(id,m.id,"❤️"));const reply=button("↩",()=>setReply(m));const copy=button("Copy",()=>void navigator.clipboard?.writeText(m.content));actions.append(react,reply,copy);
  if(mine&&!m.deleted_at){actions.append(button("Edit",()=>setEdit(m)),button("Delete",()=>void deleteMessage(id,m.id)))}
  item.append(actions);item.ondblclick=()=>void reactMessage(id,m.id,"❤️");
  const time=document.createElement("time");time.textContent=new Date(m.created_at).toLocaleString(undefined,{dateStyle:"short",timeStyle:"short"})+(mine&&m.read_at?" · Seen":"");
  item.append(time);return item;
}
function setReply(m:Msg){replying=m;editing=undefined;const box=el("reply-preview");box.hidden=false;box.textContent="Replying to: "+m.content.slice(0,100);draft.focus()}
function setEdit(m:Msg){editing=m;replying=undefined;const box=el("reply-preview");box.hidden=false;box.textContent="Editing message";draft.value=m.content;draft.focus()}
async function reactMessage(id:string,messageId:string,reaction:string){await apiRequest(base+"/"+id+"/messages/"+messageId+"/reaction",{method:"PUT",body:JSON.stringify({reaction})}).catch(()=>say("Reaction failed."));await refresh()}
async function deleteMessage(id:string,messageId:string){if(!window.confirm("Delete this message?"))return;await apiRequest(base+"/"+id+"/messages/"+messageId,{method:"DELETE"}).catch(()=>say("Delete failed."));await refresh()}
async function send(id:string,p:Pending){
  if(!id)return;
  if(p.file&&p.file.size>3*1024*1024){say("Choose a file under 3 MB.");return}
  if(id===current)say("Sending…");
  const path=base+"/"+id;
  try{
    if(p.file)await apiRequest(path+"/media?client_id="+p.id,{method:"POST",body:p.file});
    else await apiRequest(path+"/messages",post({content:p.text,client_message_id:p.id,reply_to_id:p.replyTo??null}));
    failed.set(id,(failed.get(id)??[]).filter(x=>x.id!==p.id));
    if(id===current)say("");
  }catch{
    const entries=failed.get(id)??[];if(!entries.includes(p))failed.set(id,[...entries,p]);
    if(id===current)say("Send failed. Retry below.");
  }
  if(current===id)await refresh().catch(()=>say("Waiting for updates…"));
}
el("compose").onsubmit=e=>{e.preventDefault();const text=draft.value.trim();if(!current||!text)return;if(editing){void apiRequest(base+"/"+current+"/messages/"+editing.id,{method:"PUT",body:JSON.stringify({content:text})}).then(()=>refresh()).catch(()=>say("Edit failed."));editing=undefined}else{draft.value="";void send(current,{id:crypto.randomUUID(),text,replyTo:replying?.id})}replying=undefined;el("reply-preview").hidden=true};
draft.onkeydown=e=>{if(e.key==="Enter"&&!e.shiftKey&&!e.isComposing){e.preventDefault();el<HTMLFormElement>("compose").requestSubmit()}};
let typed=0;
draft.oninput=()=>{if(current&&Date.now()-typed>1800){typed=Date.now();void apiRequest(base+"/"+current+"/typing",post({is_typing:true})).catch(()=>{})}};
search.oninput=drawList;
messageSearch.oninput=async()=>{if(!current||!messageSearch.value.trim()){await refresh();return}try{const rows=await apiRequest<Msg[]>(base+"/"+current+"/search?q="+encodeURIComponent(messageSearch.value));feed.replaceChildren(...rows.map(m=>bubble(m,current)))}catch{say("Message search unavailable.")}};
el("close-image").onclick=()=>el<HTMLDialogElement>("image-viewer").close();
el("emoji").onclick=()=>{let picker=document.getElementById("emoji-picker");if(!picker){picker=document.createElement("div");picker.id="emoji-picker";for(const symbol of ["❤️","😂","😮","😢","👍","👏","🙏","😊","✨","✅"]){const b=button(symbol,()=>{draft.value+=symbol;draft.focus()});picker.append(b)}el("compose").append(picker)}else picker.remove()};
el("chats-tab").onclick=()=>{el("chats-tab").classList.add("active");el("calls-tab").classList.remove("active");el("contacts").hidden=false;el("call-history").hidden=true};
el("calls-tab").onclick=async()=>{el("calls-tab").classList.add("active");el("chats-tab").classList.remove("active");el("contacts").hidden=true;const history=el("call-history");history.hidden=false;history.replaceChildren();for(const t of threads){try{const rows=await apiRequest<CallRow[]>(base+"/"+t.id+"/calls");for(const row of rows){const item=document.createElement("div");item.className="call-row"+(row.status==="missed"?" missed":"");item.textContent=(row.kind??"audio")+" · "+row.status+" · "+t.participant_name;const time=document.createElement("small");time.textContent=new Date(row.started_at).toLocaleString();item.append(time);history.append(item)}}catch{}}};
el("pin-chat").onclick=()=>{if(current)void apiRequest(base+"/"+current+"/preferences",{method:"PUT",body:JSON.stringify({pinned:true})})};
el("mute-chat").onclick=()=>{if(current)void apiRequest(base+"/"+current+"/preferences",{method:"PUT",body:JSON.stringify({muted:true})})};
el("back").onclick=()=>{if(!recording&&!capturing)closeChat()};
el("attach").onclick=()=>{const id=current;file.value="";file.onchange=()=>{const f=file.files?.[0];if(f&&current===id)void send(id,{id:crypto.randomUUID(),text:f.name,file:f})};file.click()};
el("phone").onclick=()=>{if(current&&!recording&&!capturing)void call.start(current,el("who").textContent??"","audio")};
el("camera").onclick=()=>{if(current&&!recording&&!capturing)void call.start(current,el("who").textContent??"","video")};
el("mic").onclick=async()=>{
  if(recording){if(recording.state==="recording")recording.stop();return}
  if(capturing||call.busy())return;
  capturing=true;const id=current;
  let stream:MediaStream|undefined;
  try{
    const mime=["audio/webm","audio/mp4","audio/ogg"].find(t=>MediaRecorder.isTypeSupported(t));
    if(!mime)throw Error();
    stream=await navigator.mediaDevices.getUserMedia({audio:true});
    if(id!==current||call.busy()){stream.getTracks().forEach(t=>t.stop());return}
    const rec=new MediaRecorder(stream,{mimeType:mime,audioBitsPerSecond:48000});
    const chunks:Blob[]=[];rec.ondataavailable=e=>chunks.push(e.data);
    rec.onstop=()=>{
      clearTimeout(recordingTimer);stream?.getTracks().forEach(t=>t.stop());recording=undefined;
      el("mic").textContent="🎙";say("");
      const blob=new Blob(chunks,{type:mime});
      if(blob.size&&current===id&&window.confirm("Send this voice note?"))void send(id,{id:crypto.randomUUID(),text:"Voice note",file:blob});
    };
    rec.start();recording=rec;el("mic").textContent="■";say("Recording · Tap stop to review sending · 60s max");
    recordingTimer=window.setTimeout(()=>rec.stop(),60000);
  }catch{stream?.getTracks().forEach(t=>t.stop());say("Microphone unavailable. Check browser permissions.")}finally{capturing=false}
};
let ticks=0;
async function sync(){
  if(syncing)return;
  syncing=true;
  try{
    if(!me)me=(await initializeProtectedSession()).id;
    if(ticks++%5===0||!contacts.length)contacts=await apiRequest<Contact[]>("/messages/contacts");
    const before=current;
    threads=await apiRequest<Thread[]>(base);drawList();
    if(before===current&&current&&!threads.some(t=>t.id===current)&&!recording)closeChat();
    await call.update(threads,me,Boolean(recording||capturing));
    if(current){
      el("presence").textContent=threads.find(t=>t.id===current)?.typing?"Typing…":"Private conversation";
      await refresh();
    }
    el("network").textContent="Up to date";
  }catch{el("network").textContent="Reconnecting…"}finally{syncing=false}
}
window.addEventListener("pagehide",()=>{current="";if(recording?.state==="recording")recording.stop();call.stop();release()});
setInterval(()=>void sync(),3000);void sync();
