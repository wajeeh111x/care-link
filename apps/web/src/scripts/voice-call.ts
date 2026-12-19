import { apiRequest } from "../lib/auth";
type Signal={id:string;caller:string;phase:string;kind?:"audio"|"video";offer?:string;answer?:string};
type Peer={id:string;participant_name:string;call:Signal|null};
type Active={thread:string;id:string;name:string;kind:"audio"|"video";pc?:RTCPeerConnection;stream?:MediaStream;sent:boolean;last:number};
export function calls(say:(s:string)=>void){
  const get=(id:string)=>document.getElementById(id)!;
  const ring=get("ring") as HTMLDialogElement, label=get("call-label"), accept=get("accept"), mute=get("mute"), end=get("end");
  const audio=get("remote") as HTMLAudioElement;
  const localVideo=get("local-video") as HTMLVideoElement;
  const remoteVideo=get("remote-video") as HTMLVideoElement;
  let active:Active|undefined;
  const timer=get("call-timer"), output=get("output"), hint=get("call-hint");
  const cameraToggle=get("camera-toggle"), switchCamera=get("switch-camera"), minimize=get("minimize-call");
  let clock:number|undefined;
  let deadline:number|undefined, ringtone:number|undefined;
  function tone(frequency:number,duration=420){try{const context=new AudioContext();const oscillator=context.createOscillator();const gain=context.createGain();oscillator.frequency.value=frequency;gain.gain.value=.035;oscillator.connect(gain).connect(context.destination);oscillator.start();oscillator.stop(context.currentTime+duration/1000);oscillator.onended=()=>void context.close()}catch{}}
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
  ring.onclick=event=>{if(ring.classList.contains("minimized")&&event.target===ring){ring.classList.remove("minimized");ring.showModal()}};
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
    active=undefined;window.clearTimeout(deadline);
    window.clearInterval(clock);clock=undefined;
    ring.close();audio.controls=false;a.pc?.close();a.stream?.getTracks().forEach(t=>t.stop());audio.srcObject=null;
    localVideo.srcObject=null;remoteVideo.srcObject=null;localVideo.hidden=true;remoteVideo.hidden=true;
    if(notify&&a.sent)void signal(a,"end").catch(()=>{});
  }
  function show(a:Active,incoming:boolean){
    active=a;accept.hidden=!incoming;mute.hidden=true;output.hidden=true;cameraToggle.hidden=a.kind!=="video";switchCamera.hidden=a.kind!=="video";minimize.hidden=false;
    ring.classList.remove("connected");timer.hidden=true;hint.textContent="";
    get("call-name").textContent=a.name;
    get("call-avatar").textContent=a.name.replace(/^Dr\.?\s+/i,"").trim().split(/\s+/).slice(0,2).map(word=>word[0]).join("").toUpperCase();
    get("end-caption").textContent=incoming?"Decline":"End";setMuted(false);
    label.textContent=incoming?`Incoming ${a.kind} call`:`Calling…`;
    if(incoming)ringTone();
    ring.showModal();
    (incoming?accept:end).focus();
  }
  async function connect(a:Active,answer:boolean){
    accept.hidden=true;get("end-caption").textContent="End";
    label.textContent="Waiting for microphone…";
    limit(a,40,"Call setup timed out. Check microphone permission and retry.");
    try{
      const local=await navigator.mediaDevices.getUserMedia({audio:true,video:a.kind==="video"});
      if(active!==a){local.getTracks().forEach(t=>t.stop());return}
      a.stream=local;window.clearInterval(ringtone);tone(880,180);
      if(a.kind==="video"){
        localVideo.hidden=false;localVideo.srcObject=local;
        ring.classList.add("video-call");
      }
      label.textContent="Finding audio routes…";
      const relay=await apiRequest<RTCIceServer[]>(url(a).replace(/call$/, "ice"));
      if(active!==a)return;
      const pc=new RTCPeerConnection({iceServers:[
        {urls:"stun:stun.l.google.com:19302"},...relay
      ]});
      const failure=relay.length?"Audio could not connect. Check the TURN relay or try another network.":"Direct audio failed. Try the same Wi-Fi or configure a TURN relay.";
      a.pc=pc;local.getAudioTracks().forEach(t=>pc.addTrack(t,local));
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
        if(pc.connectionState==="connected"){window.clearTimeout(deadline);hint.textContent="Good connection";label.textContent="On call";mute.hidden=false;output.hidden=false;
          ring.classList.add("connected");startClock()}
        if(pc.connectionState==="disconnected"){label.textContent="Reconnecting…";limit(a,15,failure)}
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
        else limit(a,48,"No answer. Try calling again.");
      }
    }catch{if(active===a){stop();say("Unable to connect. Check microphone access and network.")}}
  }
  end.onclick=()=>stop();
  mute.onclick=()=>{const track=active?.stream?.getAudioTracks()[0];if(track){track.enabled=!track.enabled;setMuted(!track.enabled)}};
  cameraToggle.onclick=()=>{const track=active?.stream?.getVideoTracks()[0];if(track){track.enabled=!track.enabled;cameraToggle.setAttribute("aria-pressed",String(track.enabled));cameraToggle.querySelector("span")!.textContent=track.enabled?"Camera":"Camera off"}};
  let facing:"user"|"environment"="user";
  switchCamera.onclick=async()=>{const track=active?.stream?.getVideoTracks()[0];if(!track)return;facing=facing==="user"?"environment":"user";try{await track.applyConstraints({facingMode:facing});hint.textContent=facing==="user"?"Front camera":"Rear camera"}catch{hint.textContent="Camera switch unavailable"}};
  minimize.onclick=()=>{ring.close();ring.classList.add("minimized")};
  return {
    stop,busy:()=>!!active,
    async start(thread:string,name:string,kind:"audio"|"video"="audio"){
      if(active)return;
      const a={thread,id:crypto.randomUUID(),name,kind,sent:false,last:0};
      show(a,false);await connect(a,false);
    },
    async update(rows:Peer[],me:string,recording:boolean){
      if(!active&&!recording){
        const t=rows.find(row=>row.call?.phase==="ringing"&&row.call.caller!==me);
        if(t?.call){
          const a={thread:t.id,id:t.call.id,name:t.participant_name,kind:t.call.kind??"audio",sent:true,last:0};
          show(a,true);accept.onclick=()=>void connect(a,true);
        }
        return;
      }
      const a=active;if(!a?.sent)return;
      const state=rows.find(r=>r.id===a.thread)?.call;
      if(state?.id!==a.id){stop(false);return}
      if(state.phase!=="active")return;
      if(a.pc?.signalingState==="have-local-offer"){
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
