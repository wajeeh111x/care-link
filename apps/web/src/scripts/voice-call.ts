import { apiRequest } from "../lib/auth";
type Signal={id:string;caller:string;phase:string;offer?:string;answer?:string};
type Peer={id:string;participant_name:string;call:Signal|null};
type Active={thread:string;id:string;name:string;pc?:RTCPeerConnection;stream?:MediaStream;sent:boolean;last:number};
export function calls(say:(s:string)=>void){
  const get=(id:string)=>document.getElementById(id)!;
  const ring=get("ring"), label=get("call-label"), accept=get("accept"), mute=get("mute"), end=get("end");
  const audio=get("remote") as HTMLAudioElement;
  let active:Active|undefined;
  const url=(a:Active)=>"/messages/conversations/"+a.thread+"/call";
  const signal=(a:Active,action:string,sdp="")=>apiRequest(url(a),{method:"POST",body:JSON.stringify({id:a.id,action,sdp})});
  function stop(notify=true){
    const a=active;if(!a)return;
    active=undefined;ring.hidden=true;a.pc?.close();a.stream?.getTracks().forEach(t=>t.stop());audio.srcObject=null;
    if(notify&&a.sent)void signal(a,"end").catch(()=>{});
  }
  function show(a:Active,incoming:boolean){
    active=a;ring.hidden=false;accept.hidden=!incoming;mute.hidden=true;
    end.textContent=incoming?"Decline":"End";mute.textContent="Mute";
    label.textContent=(incoming?"Incoming call · ":"Calling · ")+a.name;
  }
  async function connect(a:Active,answer:boolean){
    accept.hidden=true;end.textContent="End";
    try{
      const local=await navigator.mediaDevices.getUserMedia({audio:true});
      if(active!==a){local.getTracks().forEach(t=>t.stop());return}
      a.stream=local;
      const pc=new RTCPeerConnection({iceServers:[{urls:"stun:stun.l.google.com:19302"}]});
      a.pc=pc;local.getAudioTracks().forEach(t=>pc.addTrack(t,local));
      pc.ontrack=e=>{if(active===a){audio.srcObject=new MediaStream([e.track]);audio.play().catch(()=>{audio.controls=true})}};
      pc.onconnectionstatechange=()=>{
        if(active!==a)return;
        if(pc.connectionState==="connected"){label.textContent="On call · "+a.name;mute.hidden=false}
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
  mute.onclick=()=>{const track=active?.stream?.getAudioTracks()[0];if(track){track.enabled=!track.enabled;mute.textContent=track.enabled?"Mute":"Unmute"}};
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
        const remote=await apiRequest<Signal|null>(url(a));
        if(active===a&&remote?.id===a.id&&remote.answer)await a.pc.setRemoteDescription({type:"answer",sdp:remote.answer});
      }
      if(active===a&&Date.now()-a.last>10000){await signal(a,"heartbeat");a.last=Date.now()}
    }
  };
}
