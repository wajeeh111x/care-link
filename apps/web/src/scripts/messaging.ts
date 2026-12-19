import { apiRequest, apiDownload, initializeProtectedSession } from "../lib/auth";
import { calls } from "./voice-call";

type Contact = {participant_id:string; name:string; statuses:string[]};
type Thread = {id:string; participant_id:string; participant_name:string; unread_count:number; typing:boolean; call:null|{id:string;caller:string;phase:string}};
type Msg = {id:string; sender_id:string; content:string; media_type:string|null; created_at:string; read_at:string|null};
const el = <T extends HTMLElement = HTMLElement>(id:string) => document.getElementById(id) as T;
const root=el("dm"), feed=el("feed"), list=el("contacts"), draft=el<HTMLTextAreaElement>("draft");
const search=el<HTMLInputElement>("search-chat"), file=el<HTMLInputElement>("file");
const say=(s:string)=>{el("notice").textContent=s};
const post=(body:unknown)=>({method:"POST",body:JSON.stringify(body)});
const base="/messages/conversations";
let me="", current="", peer="", generation=0, historySize=50, syncing=false;
let contacts:Contact[]=[], threads:Thread[]=[], last="", priorList="";
let recording:MediaRecorder|undefined, recordingTimer=0, capturing=false;
const urls=new Set<string>();
const drafts=new Map<string,string>();
type Pending={id:string; text:string; file?:Blob};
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
  el("compose").hidden=true;root.classList.remove("open");el<HTMLButtonElement>("phone").disabled=true;el<HTMLButtonElement>("camera").disabled=true;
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
    el("compose").hidden=false;el<HTMLButtonElement>("phone").disabled=false;el<HTMLButtonElement>("camera").disabled=false;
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
    for(const m of data.items)feed.append(bubble(m,id));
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
  if(!m.media_type)item.textContent=m.content;
  else{
    const b=button(m.media_type.startsWith("audio")?"▶  Voice note":m.media_type.startsWith("image")?"View photo":"Download PDF",async()=>{
      b.disabled=true;
      try{
        const blob=await apiDownload(base+"/"+id+"/media/"+m.id);
        if(!b.isConnected||current!==id)return;
        const url=URL.createObjectURL(blob);urls.add(url);
        if(blob.type.startsWith("audio/")){const audio=new Audio(url);audio.controls=true;b.replaceWith(audio);void audio.play().catch(()=>{});}
        else if(blob.type.startsWith("image/")){const im=new Image();im.alt="Shared photo";im.src=url;b.replaceWith(im)}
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
    });item.append(b);
  }
  const time=document.createElement("time");time.textContent=new Date(m.created_at).toLocaleString(undefined,{dateStyle:"short",timeStyle:"short"})+(mine&&m.read_at?" · Seen":"");
  item.append(time);return item;
}
async function send(id:string,p:Pending){
  if(!id)return;
  if(p.file&&p.file.size>3*1024*1024){say("Choose a file under 3 MB.");return}
  if(id===current)say("Sending…");
  const path=base+"/"+id;
  try{
    if(p.file)await apiRequest(path+"/media?client_id="+p.id,{method:"POST",body:p.file});
    else await apiRequest(path+"/messages",post({content:p.text,client_message_id:p.id}));
    failed.set(id,(failed.get(id)??[]).filter(x=>x.id!==p.id));
    if(id===current)say("");
  }catch{
    const entries=failed.get(id)??[];if(!entries.includes(p))failed.set(id,[...entries,p]);
    if(id===current)say("Send failed. Retry below.");
  }
  if(current===id)await refresh().catch(()=>say("Waiting for updates…"));
}
el("compose").onsubmit=e=>{e.preventDefault();const text=draft.value.trim();if(current&&text){draft.value="";void send(current,{id:crypto.randomUUID(),text})}};
draft.onkeydown=e=>{if(e.key==="Enter"&&!e.shiftKey&&!e.isComposing){e.preventDefault();el<HTMLFormElement>("compose").requestSubmit()}};
let typed=0;
draft.oninput=()=>{if(current&&Date.now()-typed>1800){typed=Date.now();void apiRequest(base+"/"+current+"/typing",post({is_typing:true})).catch(()=>{})}};
search.oninput=drawList;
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
