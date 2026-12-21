import { apiRequest, apiDownload, initializeProtectedSession } from "../lib/auth";
import { callController as call } from "./global-calls";
import { showAvatar } from "../lib/avatar";

type Contact = {participant_id:string; name:string; statuses:string[]};
type Thread = {id:string; participant_id:string; participant_name:string; unread_count:number; typing:boolean; pinned?:boolean; muted?:boolean; archived?:boolean; call:null|{id:string;caller:string;phase:string;kind?:"audio"|"video"}};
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
let recording:MediaRecorder|undefined, recordingTimer=0, recordingTick=0, recordingStarted=0,
  pausedTime=0, pausedAt=0, capturing=false, recordingStream:MediaStream|undefined,
  recordingBlob:Blob|undefined, recordingUrl="", waveFrame=0, recordingContext:AudioContext|undefined;
let activeAudio:HTMLAudioElement|undefined;
const urls=new Set<string>();
const drafts=new Map<string,string>();
type Pending={id:string; text:string; file?:Blob; fileName?:string; replyTo?:string};
const failed=new Map<string,Pending[]>();
function release(){activeAudio?.pause();activeAudio=undefined;for(const url of urls) URL.revokeObjectURL(url);urls.clear()}
function trackPlayback(audio:HTMLAudioElement){
  audio.onplay=()=>{if(activeAudio!==audio)activeAudio?.pause();activeAudio=audio};
  audio.onended=()=>{if(activeAudio===audio)activeAudio=undefined};
}
function button(text:string,run:()=>void){
  const b=document.createElement("button"); b.type="button"; b.textContent=text;b.onclick=run;return b;
}
function drawList(){
  const key=JSON.stringify([contacts,threads,peer,search.value]);
  if(key===priorList)return;
  priorList=key;list.replaceChildren();
  const archivedIds=new Set(threads.filter(t=>t.archived).map(t=>t.participant_id));
  const order=[...new Set([...threads.filter(t=>!t.archived).sort((a,b)=>Number(Boolean(b.pinned))-Number(Boolean(a.pinned))).map(t=>t.participant_id),...contacts.filter(c=>!archivedIds.has(c.participant_id)).map(c=>c.participant_id)])];
  for(const id of order){
    const c=contacts.find(x=>x.participant_id===id);
    if(!c||!c.name.toLowerCase().includes(search.value.toLowerCase()))continue;
    const t=threads.find(x=>x.participant_id===id);
    const b=button("",()=>void openChat(c));
    if(peer===id)b.className="chosen";
    const icon=document.createElement("span");icon.className="avatar";
    icon.textContent=c.name.split(" ").slice(0,2).map(w=>w[0]).join("").toUpperCase();
    const name=document.createElement("strong");name.textContent=(t?.pinned?"★ ":"")+c.name;
    const meta=document.createElement("small");
    meta.textContent=t?.typing?"Typing…":t?.muted?"Alerts muted":c.statuses.includes("confirmed")?"Upcoming visit":c.statuses.includes("completed")?"Previous visit":"Appointment requested";
    name.append(meta);b.append(icon,name);
    if(t?.unread_count){
      const count=document.createElement("span");count.className="count";
      count.textContent=String(t.unread_count);b.append(count);
    }
    list.append(b);void showAvatar(icon,id,c.name);
  }
  const archived=threads.filter(t=>t.archived&&contacts.some(contact=>
    contact.participant_id===t.participant_id&&contact.name.toLowerCase().includes(search.value.toLowerCase())
  ));
  if(archived.length){const heading=document.createElement("small");heading.textContent="Archived";heading.style.cssText="padding:12px 10px;color:#8ea4bf;text-transform:uppercase;letter-spacing:.12em";list.append(heading);for(const t of archived){const c=contacts.find(x=>x.participant_id===t.participant_id);if(!c||!c.name.toLowerCase().includes(search.value.toLowerCase()))continue;const b=button("▣ "+c.name,()=>void openChat(c));b.dataset.archived="true";list.append(b)}}
  if(!list.childElementCount)list.textContent=search.value?"No matches":"No eligible appointment contacts yet.";
}
const tools=el<HTMLDetailsElement>("tools");
tools.ontoggle=()=>{
  const t=threads.find(row=>row.id===current);
  el("pin-chat").textContent=t?.pinned?"Unpin chat":"Pin chat";
  el("mute-chat").textContent=t?.muted?"Unmute alerts":"Mute alerts";
};
document.addEventListener("click",event=>{
  if(!tools.contains(event.target as Node)||event.target instanceof HTMLButtonElement)tools.open=false;
});
document.addEventListener("keydown",event=>{
  if(event.key==="Escape"&&tools.open&&!document.querySelector("dialog[open]")){
    tools.open=false;
    tools.querySelector("summary")?.focus();
  }
});
function closeChat(){
  queryVersion++;
  tools.open=false;messageSearch.value="";el("clear-results").hidden=true;
  tools.hidden=true;
  el("peer-avatar").replaceChildren();
  generation++;if(current)drafts.set(current,draft.value);
  current="";peer="";last="";draft.value="";feed.replaceChildren();release();
  replying=undefined;editing=undefined;el("reply-preview").hidden=true;el("compose").hidden=true;root.classList.remove("open");el<HTMLButtonElement>("phone").disabled=true;el<HTMLButtonElement>("camera").disabled=true;el("pin-chat").hidden=true;el("mute-chat").hidden=true;
  el("who").textContent="Your messages";el("presence").textContent="Choose an appointment contact";say("");el("details").hidden=true;el("archive-chat").hidden=true;drawList();
}
async function openChat(c:Contact){
  if(recording||capturing||recordingBlob){say("Finish your voice note first.");return}
  closeChat();const token=generation;
  peer=c.participant_id;root.classList.add("open");el("who").textContent=c.name;drawList();
  const face=document.createElement("span");face.className="avatar";face.id="peer-avatar";
  face.setAttribute("aria-hidden","true");el("peer-avatar").replaceWith(face);
  void showAvatar(face,c.participant_id,c.name);
  try{
    const t=threads.find(x=>x.participant_id===c.participant_id)??await apiRequest<{id:string}>(base,post({participant_id:c.participant_id}));
    if(token!==generation)return;
    current=t.id;historySize=50;draft.value=drafts.get(current)??"";
    tools.hidden=false;
    el("compose").hidden=false;el<HTMLButtonElement>("phone").disabled=false;el<HTMLButtonElement>("camera").disabled=false;el("pin-chat").hidden=false;el("mute-chat").hidden=false;el("details").hidden=false;el("archive-chat").hidden=false;el("archive-chat").textContent=threads.find(x=>x.id===current)?.archived?"Unarchive chat":"Archive chat";
    el("presence").textContent="Private conversation";
    void apiRequest(base+"/"+current+"/presence",post({state:"online"})).catch(()=>{});
    await refresh();
  }catch{if(token===generation)say("Unable to open this conversation. Try again.")}
}
let fetchSeq=0;
async function refresh(){
  const id=current;if(!id||messageSearch.value.trim())return;
  const seq=++fetchSeq;
  const data=await apiRequest<{items:Msg[];total:number}>(base+"/"+id+"/messages?page_size="+historySize);
  if(seq!==fetchSeq||id!==current||messageSearch.value.trim())return;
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
        if(blob.type.startsWith("audio/")){
          const audio=new Audio(url);
          audio.controls=true;
          trackPlayback(audio);
          const speed=document.createElement("select");
          speed.setAttribute("aria-label","Voice note playback speed");
          for(const rate of [1,1.5,2]) speed.add(new Option(rate+"×",String(rate)));
          speed.onchange=()=>{audio.playbackRate=Number(speed.value)};
          b.replaceWith(audio,speed);
          void audio.play().catch(()=>{});
        }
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
  const menu=document.createElement("details");menu.className="bubble-menu";
  const toggle=document.createElement("summary");toggle.textContent="•••";toggle.setAttribute("aria-label","Message actions");
  menu.append(toggle,actions);item.append(menu);
  menu.ontoggle=()=>{if(menu.open)menu.scrollIntoView({block:"nearest"})};
  actions.onclick=()=>{menu.open=false};item.ondblclick=()=>void reactMessage(id,m.id,"❤️");
  const time=document.createElement("time");time.textContent=new Date(m.created_at).toLocaleString(undefined,{timeStyle:"short"})+(mine&&m.read_at?" · Seen":"");
  item.append(time);return item;
}
async function openDetails(tab:"media"|"documents"="media"){
  const id=current;
  if(!id)return;
  const version=++galleryVersion;
  const dialog=el<HTMLDialogElement>("conversation-details"), gallery=el("shared-gallery");
  el("details-title").textContent=(el("who").textContent||"Conversation")+" · Shared files";
  gallery.textContent="Loading shared files…";
  el("media-tab").classList.toggle("active",tab==="media");
  el("documents-tab").classList.toggle("active",tab==="documents");
  if(!dialog.open)dialog.showModal();
  try{
    const data=await apiRequest<{items:Msg[]}>(base+"/"+id+"/messages?page_size=100");
    if(version!==galleryVersion||id!==current||!dialog.open)return;
    const rows=data.items.filter(m=>!!m.media_type&&((tab==="documents"&&m.media_type==="application/pdf")||(tab==="media"&&m.media_type!=="application/pdf")));
    gallery.replaceChildren();
    if(!rows.length){gallery.textContent=tab==="documents"?"No shared documents yet.":"No shared media yet.";}
    for(const m of rows){
      const card=document.createElement("div");card.className="gallery-item";
      const label=button(m.media_type?.startsWith("image")?"Loading image…":`▣ ${m.file_name??"Document.pdf"}`,async()=>{try{const blob=await apiDownload(base+"/"+current+"/media/"+m.id);const url=URL.createObjectURL(blob);urls.add(url);if(blob.type.startsWith("image/")){el<HTMLImageElement>("full-image").src=url;el<HTMLDialogElement>("image-viewer").showModal()}else{const a=document.createElement("a");a.href=url;a.download=m.file_name||"carelink-document.pdf";document.body.append(a);a.click();setTimeout(()=>{a.remove();URL.revokeObjectURL(url);urls.delete(url)},30000)}}catch{say("Could not retrieve attachment.")}});
      if(m.media_type?.startsWith("image/")){try{const blob=await apiDownload(base+"/"+current+"/media/"+m.id);const url=URL.createObjectURL(blob);urls.add(url);const image=new Image();image.alt="Shared photo";image.src=url;image.onclick=()=>{el<HTMLImageElement>("full-image").src=url;el<HTMLDialogElement>("image-viewer").showModal()};card.append(image)}catch{card.append(label)}}else card.append(label);
      const meta=document.createElement("small");meta.textContent=(m.file_name||"Document")+" · "+(m.file_size?Math.ceil(m.file_size/1024)+" KB":"")+" · "+new Date(m.created_at).toLocaleDateString();card.append(meta);gallery.append(card);
    }
  }catch{if(version===galleryVersion)gallery.textContent="Unable to load shared files."}
}
let galleryVersion=0;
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
    if(p.file)await apiRequest(path+"/media?client_id="+p.id,{method:"POST",body:p.file,headers:p.fileName?{"X-File-Name":p.fileName}:undefined});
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
let queryVersion=0;
el("clear-results").onclick=()=>{
  queryVersion++;messageSearch.value="";last="";el("clear-results").hidden=true;
  void refresh().catch(()=>say("Could not reload the conversation."));
};
messageSearch.oninput=async()=>{
  const id=current,version=++queryVersion,q=messageSearch.value.trim();
  last="";el("clear-results").hidden=!q;
  try{
    if(!id||!q){await refresh();return}
    const rows=await apiRequest<Msg[]>(base+"/"+id+"/search?q="+encodeURIComponent(q));
    if(version!==queryVersion||id!==current)return;
    feed.replaceChildren(...rows.map(m=>bubble(m,id)));
    if(!rows.length)feed.textContent="No matching messages.";
  }catch{if(version===queryVersion&&current===id)say("Message search unavailable.")}
};
el("close-image").onclick=()=>el<HTMLDialogElement>("image-viewer").close();
el("details").onclick=()=>void openDetails();
el("close-details").onclick=()=>el<HTMLDialogElement>("conversation-details").close();
el("media-tab").onclick=()=>{el("media-tab").classList.add("active");el("documents-tab").classList.remove("active");void openDetails("media")};
el("documents-tab").onclick=()=>{el("documents-tab").classList.add("active");el("media-tab").classList.remove("active");void openDetails("documents")};
el("emoji").onclick=()=>{let picker=document.getElementById("emoji-picker");if(!picker){picker=document.createElement("div");picker.id="emoji-picker";for(const symbol of ["❤️","😂","😮","😢","👍","👏","🙏","😊","✨","✅"]){const b=button(symbol,()=>{draft.value+=symbol;draft.focus()});picker.append(b)}el("compose").append(picker)}else picker.remove()};
el("chats-tab").onclick=()=>{el("chats-tab").classList.add("active");el("calls-tab").classList.remove("active");el("contacts").hidden=false;el("call-history").hidden=true};
el("calls-tab").onclick=async()=>{el("calls-tab").classList.add("active");el("chats-tab").classList.remove("active");el("contacts").hidden=true;const history=el("call-history");history.hidden=false;history.replaceChildren();for(const t of threads){try{const rows=await apiRequest<CallRow[]>(base+"/"+t.id+"/calls");for(const row of rows){const item=document.createElement("div");item.className="call-row"+(row.status==="missed"?" missed":"");item.textContent=(row.kind??"audio")+" · "+row.status+" · "+t.participant_name;const time=document.createElement("small");time.textContent=new Date(row.started_at).toLocaleString();item.append(time);history.append(item)}}catch{}}};
el("pin-chat").onclick=async()=>{
  const id=current,t=threads.find(row=>row.id===id);
  if(!id)return;
  try{
    await apiRequest(base+"/"+id+"/preferences",{method:"PUT",body:JSON.stringify({pinned:!t?.pinned})});
    await sync();
  }catch{say("Unable to update preference.")}
};
el("mute-chat").onclick=async()=>{
  const id=current,t=threads.find(row=>row.id===id);
  if(!id)return;
  try{
    await apiRequest(base+"/"+id+"/preferences",{method:"PUT",body:JSON.stringify({muted:!t?.muted})});
    await sync();
  }catch{say("Unable to update preference.")}
};
el("archive-chat").onclick=async()=>{
  const id=current;
  if(!id)return;
  const archived=threads.find(x=>x.id===id)?.archived??false;
  try{
    await apiRequest(base+"/"+id+"/preferences",{method:"PUT",body:JSON.stringify({archived:!archived})});
    if(current===id)closeChat();
    await sync();
  }catch{if(current===id)say(archived?"Unarchive failed.":"Archive failed.")}
};
el("back").onclick=()=>{if(!recording&&!capturing&&!recordingBlob)closeChat()};
el("attach").onclick=()=>{const id=current;file.value="";file.onchange=()=>{const f=file.files?.[0];if(f&&current===id)void send(id,{id:crypto.randomUUID(),text:f.name,file:f,fileName:f.name})};file.click()};
el("phone").onclick=()=>{if(current&&!recording&&!capturing)void call.start(current,el("who").textContent??"","audio",peer)};
el("camera").onclick=()=>{if(current&&!recording&&!capturing)void call.start(current,el("who").textContent??"","video",peer)};
function releaseRecordingResources(){
  clearTimeout(recordingTimer);
  clearInterval(recordingTick);
  cancelAnimationFrame(waveFrame);
  recordingStream?.getTracks().forEach(track=>track.stop());
  recordingStream=undefined;
  if(recordingContext)void recordingContext.close().catch(()=>{});
  recordingContext=undefined;
}
function clearRecording(){
  if(recording){
    recording.onstop=null;
    if(recording.state!=="inactive")recording.stop();
  }
  recording=undefined;
  releaseRecordingResources();
  recordingBlob=undefined;
  const preview=el<HTMLAudioElement>("recording-preview");
  preview.pause();
  preview.removeAttribute("src");
  preview.hidden=true;
  if(recordingUrl)URL.revokeObjectURL(recordingUrl);
  recordingUrl="";
  el("recording-bar").hidden=true;
  el<HTMLButtonElement>("mic").disabled=false;
  el("mic").setAttribute("aria-label","Record voice note");
}
function drawWave(analyser:AnalyserNode){
  const canvas=el<HTMLCanvasElement>("recording-wave"),ctx=canvas.getContext("2d");
  if(!ctx)return;
  const values=new Uint8Array(analyser.fftSize);
  const frame=()=>{
    if(recording?.state==="recording"){
      analyser.getByteTimeDomainData(values);
      ctx.clearRect(0,0,canvas.width,canvas.height);
      ctx.strokeStyle="#55e5d5";
      ctx.beginPath();
      values.forEach((value,index)=>ctx.lineTo(index/values.length*canvas.width,value/255*canvas.height));
      ctx.stroke();
    }
    waveFrame=requestAnimationFrame(frame);
  };
  frame();
}
async function beginRecording(){
  if(capturing||call.busy()||!current)return;
  capturing=true;
  const id=current;
  try{
    const mime=["audio/webm","audio/mp4","audio/ogg"].find(type=>MediaRecorder.isTypeSupported(type));
    if(!mime)throw new Error();
    recordingStream=await navigator.mediaDevices.getUserMedia({audio:true});
    if(id!==current||call.busy()){clearRecording();return}
    const rec=new MediaRecorder(recordingStream,{mimeType:mime,audioBitsPerSecond:48000});
    const chunks:Blob[]=[];
    rec.ondataavailable=event=>chunks.push(event.data);
    rec.onstop=()=>{
      recording=undefined;
      releaseRecordingResources();
      const blob=new Blob(chunks,{type:mime});
      if(!blob.size||id!==current){clearRecording();return}
      recordingBlob=blob;
      recordingUrl=URL.createObjectURL(blob);
      const preview=el<HTMLAudioElement>("recording-preview");
      preview.src=recordingUrl;
      preview.hidden=false;
      trackPlayback(preview);
      el("recording-state").textContent="Preview";
      el<HTMLButtonElement>("pause-recording").disabled=true;
      el<HTMLButtonElement>("mic").disabled=true;
      el<HTMLButtonElement>("send-recording").disabled=false;
    };
    rec.onerror=()=>{clearRecording();say("Voice recording interrupted.")};
    rec.start(200);
    recording=rec;
    pausedTime=pausedAt=0;
    recordingStarted=Date.now();
    el("recording-bar").hidden=false;
    el("recording-state").textContent="Recording · press microphone to preview";
    el("pause-recording").textContent="Pause";
    el<HTMLButtonElement>("pause-recording").disabled=false;
    el<HTMLButtonElement>("send-recording").disabled=true;
    el("mic").setAttribute("aria-label","Stop and preview voice note");
    recordingContext=new AudioContext();
    const analyser=recordingContext.createAnalyser();
    analyser.fftSize=256;
    recordingContext.createMediaStreamSource(recordingStream).connect(analyser);
    drawWave(analyser);
    const tick=()=>{
      const seconds=Math.floor(((pausedAt||Date.now())-recordingStarted-pausedTime)/1000);
      el("recording-time").textContent=`${String(Math.floor(seconds/60)).padStart(2,"0")}:${String(seconds%60).padStart(2,"0")}`;
    };
    tick();
    recordingTick=window.setInterval(tick,250);
    recordingTimer=window.setTimeout(()=>{if(rec.state!=="inactive")rec.stop()},60000);
  }catch{
    clearRecording();
    say("Microphone unavailable. Check browser permissions.");
  }finally{capturing=false}
}
el("mic").onclick=()=>{
  if(recording){if(recording.state!=="inactive")recording.stop();return}
  if(!recordingBlob)void beginRecording();
};
el("pause-recording").onclick=()=>{
  if(recording?.state==="recording"){
    recording.pause();
    pausedAt=Date.now();
    el("recording-state").textContent="Paused";
    el("pause-recording").textContent="Resume";
  }else if(recording?.state==="paused"){
    recording.resume();
    pausedTime+=Date.now()-pausedAt;
    pausedAt=0;
    el("recording-state").textContent="Recording";
    el("pause-recording").textContent="Pause";
  }
};
el("cancel-recording").onclick=clearRecording;
el("recording-speed").onchange=()=>{
  el<HTMLAudioElement>("recording-preview").playbackRate=Number(el<HTMLSelectElement>("recording-speed").value);
};
el("send-recording").onclick=async()=>{if(!recordingBlob||!current)return;const id=current;const blob=recordingBlob;clearRecording();await send(id,{id:crypto.randomUUID(),text:"Voice note",file:blob});el<HTMLButtonElement>("mic").disabled=false};
let ticks=0, stopped=false;
async function sync(){
  if(syncing||stopped||(document.hidden&&!call.busy()))return;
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
      if(!messageSearch.value.trim())await refresh();
    }
    el("network").textContent="Up to date";el("network").dataset.ready="true";
  }catch{el("network").dataset.ready="false";el("network").textContent="Reconnecting…"}finally{syncing=false}
}
const syncTimer=window.setInterval(()=>void sync(),3000);
window.addEventListener("pagehide",()=>{
  stopped=true;
  clearInterval(syncTimer);
  current="";
  clearRecording();
  release();
});
void sync();
