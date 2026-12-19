import { apiRequest } from "../lib/auth";
type Signal={id:string;caller:string;phase:string;offer?:string;answer?:string};
type Peer={id:string;participant_name:string;call:Signal|null};
type Active={thread:string;id:string;name:string;pc?:RTCPeerConnection;stream?:MediaStream;sent:boolean;last:number};
export function calls(say:(s:string)=>void){
  const get=(id:string)=>document.getElementById(id)!;
  const ring=get("ring") as HTMLDialogElement, label=get("call-label"), accept=get("accept"), mute=get("mute"), end=get("end");
  const audio=get("remote") as HTMLAudioElement;
  let active:Active|undefined;
  const timer=get("call-timer"), output=get("output"), hint=get("call-hint");
  let clock:number|undefined;
  function startClock(){
    if(clock!==undefined)return;
    const since=performance.now();
    const tick=()=>{
      const secs=Math.floor((performance.now()-since)/1000);
      timer.textContent=[Math.floor(secs/60),secs%60].map(n=>String(n).padStart(2,"0")).join(":");
    };
    tick();timer.hidden=false;clock=window.setInterval(tick,1000);
  }
  function setMuted(value:boolean){
    mute.setAttribute("aria-pressed",String(value));
    get("mute-caption").textContent=value?"Unmute":"Mute";
  }
  ring.oncancel=event=>{event.preventDefault();stop()};
  output.onclick=async()=>{
    const devices=navigator.mediaDevices as MediaDevices & {selectAudioOutput?:()=>Promise<MediaDeviceInfo>};
    const player=audio as HTMLAudioElement & {setSinkId?:(id:string)=>Promise<void>};
    if(!devices?.selectAudioOutput||!player.setSinkId){
      hint.textContent="Use your device’s audio controls to switch speakers.";
      return;
    }
    try{
      const chosen=await devices.selectAudioOutput();
      await player.setSinkId(chosen.deviceId);
      hint.textContent=chosen.label||"Audio output changed";
    }catch{hint.textContent="Audio output unchanged."}
  };
  const url=(a:Active)=>"/messages/conversations/"+a.thread+"/call";
  const signal=(a:Active,action:string,sdp="")=>apiRequest(url(a),{method:"POST",body:JSON.stringify({id:a.id,action,sdp})});
  function stop(notify=true){
    const a=active;if(!a)return;
    active=undefined;
    window.clearInterval(clock);clock=undefined;
    ring.close();audio.controls=false;a.pc?.close();a.stream?.getTracks().forEach(t=>t.stop());audio.srcObject=null;
    if(notify&&a.sent)void signal(a,"end").catch(()=>{});
  }
  function show(a:Active,incoming:boolean){
    active=a;accept.hidden=!incoming;mute.hidden=true;output.hidden=true;
    ring.classList.remove("connected");timer.hidden=true;hint.textContent="";
    get("call-name").textContent=a.name;
    get("call-avatar").textContent=a.name.replace(/^Dr\.?\s+/i,"").trim().split(/\s+/).slice(0,2).map(word=>word[0]).join("").toUpperCase();
    get("end-caption").textContent=incoming?"Decline":"End";setMuted(false);
    label.textContent=incoming?"Incoming voice call":"Calling…";
    ring.showModal();
    (incoming?accept:end).focus();
  }
  async function connect(a:Active,answer:boolean){
    accept.hidden=true;get("end-caption").textContent="End";
    if(answer)label.textContent="Connecting…";
    try{
      const local=await navigator.mediaDevices.getUserMedia({audio:true});
      if(active!==a){local.getTracks().forEach(t=>t.stop());return}
      a.stream=local;
      const pc=new RTCPeerConnection({iceServers:[{urls:"stun:stun.l.google.com:19302"}]});
      a.pc=pc;local.getAudioTracks().forEach(t=>pc.addTrack(t,local));
      pc.ontrack=e=>{if(active===a){audio.srcObject=new MediaStream([e.track]);audio.play().catch(()=>{audio.controls=true})}};
      pc.onconnectionstatechange=()=>{
        if(active!==a)return;
        if(pc.connectionState==="connected"){label.textContent="On call";mute.hidden=false;output.hidden=false;
          ring.classList.add("connected");startClock()}
        if(pc.connectionState==="disconnected")label.textContent="Reconnecting…";
        if(pc.connectionState==="failed"){stop();say("Call failed. Try another network.")}
      };
      if(answer){
        const remote=await apiRequest<Signal|null>(url(a));
        if(remote?.id!==a.id||!remote.offer)throw Error();
        await pc.setRemoteDescription({type:"offer",sdp:remote.offer});
      }
      await pc.setLocalDescription(answer?await pc.createAnswer():await pc.createOffer());
      if(pc.iceGatheringState!=="complete")await new Promise<void>(resolve=>{
        const timer=setTimeout(resolve,5000);
        pc.onicegatheringstatechange=()=>{if(pc.iceGatheringState==="complete"){clearTimeout(timer);resolve()}};
      });
      if(active!==a)return;
      await signal(a,answer?"answer":"offer",pc.localDescription!.sdp);
      a.sent=true;
      if(active!==a){void signal(a,"end").catch(()=>{});return}
      setTimeout(()=>{if(active===a&&pc.connectionState!=="connected"){stop();say("Call timed out.")}},55000);
    }catch{if(active===a){stop();say("Unable to connect. Check microphone access and network.")}}
  }
  end.onclick=()=>stop();
  mute.onclick=()=>{const track=active?.stream?.getAudioTracks()[0];if(track){track.enabled=!track.enabled;setMuted(!track.enabled)}};
  return {
    stop,busy:()=>!!active,
    async start(thread:string,name:string){
      if(active)return;
      const a={thread,id:crypto.randomUUID(),name,sent:false,last:0};
      show(a,false);await connect(a,false);
    },
    async update(rows:Peer[],me:string,recording:boolean){
      if(!active&&!recording){
        const t=rows.find(row=>row.call?.phase==="ringing"&&row.call.caller!==me);
        if(t?.call){
          const a={thread:t.id,id:t.call.id,name:t.participant_name,sent:true,last:0};
          show(a,true);accept.onclick=()=>void connect(a,true);
        }
        return;
      }
      const a=active;if(!a?.sent)return;
      const state=rows.find(r=>r.id===a.thread)?.call;
      if(state?.id!==a.id){stop(false);return}
      if(state.phase!=="active")return;
      if(a.pc?.signalingState==="have-local-offer"){
        label.textContent="Connecting…";
        const remote=await apiRequest<Signal|null>(url(a));
        if(active===a&&remote?.id===a.id&&remote.answer)await a.pc.setRemoteDescription({type:"answer",sdp:remote.answer});
      }
      if(active===a&&Date.now()-a.last>10000){await signal(a,"heartbeat");a.last=Date.now()}
    }
  };
}
