import { apiRequest } from "../lib/auth";
import { callMeasurements, connectionQuality } from "../lib/call-quality";
import { showAvatar } from "../lib/avatar";
type Signal={id:string;caller:string;phase:string;kind?:"audio"|"video";offer?:string;answer?:string};
export type Peer={id:string;participant_id:string;participant_name:string;call:Signal|null};
type Active={thread:string;id:string;name:string;participant?:string;kind:"audio"|"video";pc?:RTCPeerConnection;stream?:MediaStream;sent:boolean;last:number};
export function calls(say:(s:string)=>void, tone:(frequency:number,duration?:number)=>void){
  const get=(id:string)=>document.getElementById(id)!;
  const ring=get("ring") as HTMLDialogElement, label=get("call-label"), accept=get("accept"), mute=get("mute"), end=get("end");
  const audio=get("remote") as HTMLAudioElement;
  const localVideo=get("local-video") as HTMLVideoElement;
  const remoteVideo=get("remote-video") as HTMLVideoElement;
  let active:Active|undefined;
  let releaseIncoming: (() => void) | undefined;
  let claiming = false;
  const timer=get("call-timer"), output=get("output"), hint=get("call-hint");
  const cameraToggle=get("camera-toggle"), switchCamera=get("switch-camera"), minimize=get("minimize-call");
  let clock:number|undefined;
  let deadline:number|undefined, ringtone:number|undefined, statsTimer:number|undefined;
  const quality=get("call-quality"), restore=get("restore-call");
  function monitor(a:Active, pc:RTCPeerConnection){
    window.clearInterval(statsTimer);
    let previous:ReturnType<typeof callMeasurements>|undefined;
    let sampling=false;
    statsTimer=window.setInterval(async()=>{
      if(sampling||pc.connectionState!=="connected")return;
      sampling=true;
      try{
        const sample=callMeasurements(await pc.getStats());
        if(active!==a||pc.connectionState!=="connected")return;
        const received=sample.received-(previous?.received??sample.received);
        const lost=Math.max(0,sample.lost-(previous?.lost??sample.lost));
        previous=sample;
        if(sample.latency===undefined||sample.jitter===undefined||received<0||received+lost<=0){
          quality.hidden=true;
          return;
        }
        const loss=100*lost/(received+lost);
        const {label,bars}=connectionQuality({latency:sample.latency,jitter:sample.jitter,loss});
        quality.hidden=false;
        quality.textContent=`${"▮".repeat(bars)}${"▯".repeat(4-bars)} ${label} · ${Math.round(sample.latency)} ms RTT · ${Math.round(sample.jitter)} ms jitter · ${loss.toFixed(1)}% loss`;
      }catch{if(active===a)quality.hidden=true}
      finally{sampling=false}
    },2500);
  }
  function ringTone(){window.clearInterval(ringtone);tone(660);ringtone=window.setInterval(()=>tone(660),1200)}
  function limit(a:Active,seconds:number,message:string){
    window.clearTimeout(deadline);window.clearInterval(ringtone);
    deadline=window.setTimeout(()=>{
      if(active===a){stop();say(message)}
    },seconds*1000);
  }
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
  const signal=(a:Active,action:string,sdp="")=>apiRequest(url(a),{method:"POST",body:JSON.stringify({id:a.id,action,sdp,kind:a.kind})});
  function stop(notify=true){
    const a=active;if(!a)return;
    active=undefined;releaseIncoming?.();releaseIncoming=undefined;
    window.clearTimeout(deadline);window.clearInterval(ringtone);
    window.clearInterval(statsTimer);quality.hidden=true;
    window.clearInterval(clock);clock=undefined;
    ring.close();ring.classList.remove("minimized","video-call");
    audio.controls=false;a.pc?.close();a.stream?.getTracks().forEach(t=>t.stop());audio.srcObject=null;
    localVideo.srcObject=null;remoteVideo.srcObject=null;localVideo.hidden=true;remoteVideo.hidden=true;
    if(a.pc?.currentRemoteDescription)tone(400,140);
    if(notify&&a.sent)void signal(a,"end").catch(()=>{});
  }
  function show(a:Active,incoming:boolean){
    active=a;accept.hidden=!incoming;mute.hidden=true;output.hidden=true;cameraToggle.hidden=a.kind!=="video";switchCamera.hidden=a.kind!=="video";minimize.hidden=incoming;restore.hidden=true;
    ring.classList.remove("connected");timer.hidden=true;hint.textContent="";
    get("call-name").textContent=a.name;
    showAvatar(get("call-avatar"), a.participant, a.name);
    get("end-caption").textContent=incoming?"Decline":"End";setMuted(false);
    label.textContent=incoming?`Incoming ${a.kind} call`:`Calling…`;
    if(incoming)ringTone();
    ring.showModal();
    (incoming?accept:end).focus();
  }
  async function connect(a:Active,answer:boolean){
    accept.hidden=true;get("end-caption").textContent="End";
    window.clearInterval(ringtone);
    label.textContent="Waiting for microphone…";
    limit(a,40,"Call setup timed out. Check microphone permission and retry.");
    try{
      let local:MediaStream;
      try{
        local=await navigator.mediaDevices.getUserMedia({audio:true,video:a.kind==="video"});
      }catch(error){
        if(a.kind!=="video"||active!==a)throw error;
        local=await navigator.mediaDevices.getUserMedia({audio:true});
        hint.textContent="Camera unavailable. Continuing with audio.";
      }
      if(active!==a){local.getTracks().forEach(t=>t.stop());return}
      a.stream=local;window.clearInterval(ringtone);
      if(a.kind==="video"){
        localVideo.hidden=!local.getVideoTracks().length;localVideo.srcObject=local;
        ring.classList.add("video-call");
      }
      label.textContent="Finding audio routes…";
      const relay=await apiRequest<RTCIceServer[]>(url(a).replace(/call$/, "ice"));
      if(active!==a)return;
      const pc=new RTCPeerConnection({iceServers:[
        {urls:"stun:stun.l.google.com:19302"},...relay
      ]});
      const failure=relay.length?"Audio could not connect. Check the TURN relay or try another network.":"Direct audio failed. Try the same Wi-Fi or configure a TURN relay.";
      a.pc=pc;
      for(const track of local.getTracks())pc.addTrack(track,local);
      if(a.kind==="video"&&!answer&&!local.getVideoTracks().length){
        pc.addTransceiver("video",{direction:"recvonly"});
      }
      cameraToggle.hidden=switchCamera.hidden=!local.getVideoTracks().length;
      cameraToggle.setAttribute("aria-pressed","true");
      cameraToggle.querySelector("span")!.textContent="Camera";
      facing="user";
      pc.ontrack=e=>{
        if(active!==a)return;
        if(a.kind==="video"){
          const stream=remoteVideo.srcObject instanceof MediaStream?remoteVideo.srcObject:new MediaStream();
          stream.addTrack(e.track);remoteVideo.hidden=false;remoteVideo.srcObject=stream;
          remoteVideo.play().catch(()=>{});
        }else{
          audio.srcObject=new MediaStream([e.track]);audio.play().catch(()=>{audio.controls=true});
        }
      };
      pc.onconnectionstatechange=()=>{
        if(active!==a)return;
        if(pc.connectionState==="connected"){window.clearTimeout(deadline);window.clearInterval(ringtone);hint.textContent="";label.textContent="On call";mute.hidden=false;output.hidden=false;minimize.hidden=false;
          if(!ring.classList.contains("connected"))tone(880,180);
          ring.classList.add("connected");startClock();monitor(a,pc)}
        if(pc.connectionState==="disconnected"){quality.hidden=true;label.textContent="Reconnecting…";limit(a,15,failure)}
        if(pc.connectionState==="failed"){stop();say(failure)}
      };
      if(answer){
        const remote=await apiRequest<Signal|null>(url(a));
        if(remote?.id!==a.id||!remote.offer||remote.kind!==a.kind)throw Error();
        await pc.setRemoteDescription({type:"offer",sdp:remote.offer});
      }
      await pc.setLocalDescription(answer?await pc.createAnswer():await pc.createOffer());
      if(pc.iceGatheringState!=="complete")await new Promise<void>(resolve=>{
        const timer=setTimeout(resolve,12000);
        pc.onicegatheringstatechange=()=>{if(pc.iceGatheringState==="complete"){clearTimeout(timer);resolve()}};
      });
      if(active!==a)return;
      const sdp=pc.localDescription?.sdp??"";
      if(!sdp.includes("a=candidate:")){
        stop();say("No audio network route found. Check browser WebRTC settings or configure TURN.");return;
      }
      label.textContent=answer?"Connecting audio…":"Calling…";
      await signal(a,answer?"answer":"offer",sdp);
      a.sent=true;
      if(active!==a){void signal(a,"end").catch(()=>{});return}
      if(pc.connectionState!=="connected"){
        if(answer)limit(a,25,failure);
        else {limit(a,48,"No answer. Try calling again.");ringTone()}
      }
    }catch{if(active===a){stop();say("Unable to connect. Check microphone access and network.")}}
  }
  end.onclick=()=>stop();
  mute.onclick=()=>{const track=active?.stream?.getAudioTracks()[0];if(track){track.enabled=!track.enabled;setMuted(!track.enabled)}};
  cameraToggle.onclick=()=>{const track=active?.stream?.getVideoTracks()[0];if(track){track.enabled=!track.enabled;cameraToggle.setAttribute("aria-pressed",String(track.enabled));cameraToggle.querySelector("span")!.textContent=track.enabled?"Camera":"Camera off"}};
  let facing:"user"|"environment"="user";
  switchCamera.onclick=async()=>{const track=active?.stream?.getVideoTracks()[0];if(!track)return;facing=facing==="user"?"environment":"user";try{await track.applyConstraints({facingMode:facing});hint.textContent=facing==="user"?"Front camera":"Rear camera"}catch{hint.textContent="Camera switch unavailable"}};
  minimize.onclick=()=>{ring.close();ring.classList.add("minimized");restore.hidden=false;ring.show();restore.focus()};
  restore.onclick=()=>{ring.close();ring.classList.remove("minimized");restore.hidden=true;ring.showModal()};
  return {
    stop,busy:()=>!!active,
    async start(thread:string,name:string,kind:"audio"|"video"="audio",participant?:string){
      if(active)return;
      const a={thread,id:crypto.randomUUID(),name,kind,participant,sent:false,last:0};
      show(a,false);await connect(a,false);
    },
    async update(rows:Peer[],me:string,recording:boolean){
      if(!active&&!recording){
        const t=rows.find(row=>row.call?.phase==="ringing"&&row.call.caller!==me);
        if(!t?.call||document.hidden||claiming)return;
        const a:Active={thread:t.id,id:t.call.id,name:t.participant_name,participant:t.participant_id,kind:t.call.kind??"audio",sent:true,last:0};
        const display=()=>{show(a,true);accept.onclick=()=>void connect(a,true)};
        if(!navigator.locks){if(document.hasFocus())display();return}
        claiming=true;
        void navigator.locks.request("carelink-call-"+a.id,{ifAvailable:true},async lock=>{
          if(!lock||active||document.hidden)return;
          await new Promise<void>(resolve=>{releaseIncoming=resolve;display()});
        }).catch(()=>{}).finally(()=>{claiming=false});
        return;
      }
      const a=active;if(!a?.sent)return;
      const state=rows.find(r=>r.id===a.thread)?.call;
      if(state?.id!==a.id){stop(false);return}
      if(state.phase!=="active")return;
      if(!a.pc&&!accept.hidden){stop(false);return}
      if(a.pc?.signalingState==="have-local-offer"){
        window.clearInterval(ringtone);
        label.textContent="Retrieving answer…";
        const remote=await apiRequest<Signal|null>(url(a));
        if(active===a&&remote?.id===a.id&&remote.answer&&remote.kind===a.kind){
          label.textContent="Connecting audio…";
          limit(a,25,"Audio connection timed out. Try the same Wi-Fi or check TURN settings.");
          try{await a.pc.setRemoteDescription({type:"answer",sdp:remote.answer})}
          catch{if(active===a){stop();say("Could not apply the call answer. Please redial.")}return}
        }
      }
      if(active===a&&Date.now()-a.last>10000){await signal(a,"heartbeat");a.last=Date.now()}
    }
  };
}
