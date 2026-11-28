import {estimateFlow, orient} from './flow.mjs';
const $=id=>document.getElementById(id);
let socket=null, connected=false, paused=false, localPaused=false, mode='touch';
let token=sessionStorage.getItem('brainmouse-token'), retry=null, stopped=false;
let pendingX=0,pendingY=0,pendingScroll=0, lastPacketAt=0, wakeLock=null;
let stream=null,cameraStarting=false,clutch=false,previousFrame=null,cameraTimer=null;
let smoothX=0,smoothY=0,lastFrameAt=0, torchOn=false;
const pointers=new Map();
let gesture=null;
let saved=null;
try{saved=JSON.parse(localStorage.getItem('brainmouse-settings')||'null');}catch{/* Ignore stale settings. */}
if(saved) for(const id of ['sensitivity','rotation','invertX','invertY']) {
  if(saved[id]!==undefined) { if(id.startsWith('invert')) $(id).checked=!!saved[id]; else $(id).value=saved[id]; }
}
const speed=()=>Number($('sensitivity').value);
function message(text,error=false){$('message').textContent=text;$('message').classList.toggle('error',error);}
function stateLabel(text,live=false){$('connection').textContent=text;$('connection').classList.toggle('live',live);}
function send(data){
  if(connected&&!paused&&!localPaused&&socket?.readyState===WebSocket.OPEN&&socket.bufferedAmount<4096) {
    socket.send(JSON.stringify(data)); return true;
  }
  return false;
}
function clearPending(){pendingX=pendingY=pendingScroll=0;}
function release(){
  clearPending(); clutch=false; gesture=null; pointers.clear();
  if(socket?.readyState===WebSocket.OPEN) socket.send(JSON.stringify({type:'release'}));
  $('drag').classList.remove('pressed');$('drag').setAttribute('aria-pressed','false');
  $('clutch').setAttribute('aria-pressed','false');$('touchDot').hidden=true;
  for(const id of ['leftClick','rightClick']) $(id).classList.remove('pressed');
}
function click(button='left'){
  if(document.hidden)return;
  send({type:'button',button,down:true});send({type:'button',button,down:false});
}
function queueMove(dx,dy){
  if(paused||localPaused||document.hidden)return;
  pendingX+=dx;pendingY+=dy;
}
function flush(time){
  if(time-lastPacketAt>16){
    // Bound and discard stale deltas, never replay a queue after reconnect.
    if(pendingX||pendingY)send({type:'move',dx:Math.max(-160,Math.min(160,pendingX)),dy:Math.max(-160,Math.min(160,pendingY))});
    if(pendingScroll)send({type:'scroll',dy:Math.max(-360,Math.min(360,pendingScroll))});
    clearPending();lastPacketAt=time;
  }
  requestAnimationFrame(flush);
}
requestAnimationFrame(flush);

function connect(){
  if(!token||stopped||document.hidden)return;
  clearTimeout(retry);
  stateLabel('Connecting…');
  const ws=new WebSocket(`${location.protocol==='https:'?'wss':'ws'}://${location.host}/ws`);
  socket=ws;
  ws.onopen=()=>ws.send(JSON.stringify({token}));
  ws.onmessage=event=>{
    let data;try{data=JSON.parse(event.data);}catch{return;}
    if(data.type==='ready'){
      connected=true;paused=!!data.paused;
      $('pairForm').hidden=true;$('disconnect').hidden=false;
      stateLabel(paused?'Receiver paused':data.dryRun?'Connected · demo':'Connected',!paused);
      message(data.dryRun?'Demo receiver connected. OS cursor movement is disabled.':'Connected to your computer. Ready when you are.');
      if(document.hidden)ws.close(1000,'Phone hidden');
    }else if(data.type==='pong'){
      const ms=Math.round(performance.now()-data.at);
      $('latency').textContent=`${ms} MS · ${location.protocol==='https:'?'SECURE WI-FI':'LOCAL WI-FI'}`;
    }else if(data.type==='state'){
      paused=!!data.paused;release();stateLabel(paused?'Receiver paused':'Connected',!paused);
      message(paused?'The computer paused mouse control.':'The computer resumed mouse control.');
    }else if(data.type==='error'){release();message(data.message,true);}
  };
  ws.onclose=event=>{
    if(socket!==ws)return;
    connected=false;clearPending();release();
    $('latency').textContent='OFFLINE';
    if([4001,4003,4009].includes(event.code)){
      token=null;sessionStorage.removeItem('brainmouse-token');$('pairForm').hidden=false;
      $('disconnect').hidden=true;stateLabel('Pair your phone');
      message(event.code===4009?'A controller is already connected. Disconnect it first.':'Pair again using the code on your computer.');
    }else if(!stopped){
      stateLabel('Reconnecting…');message('Connection lost. Mouse buttons have been released.');
      retry=setTimeout(connect,2000);
    }else stateLabel('Preview mode');
  };
  ws.onerror=()=>message('Cannot reach the receiver. Check Wi-Fi and the computer firewall.',true);
}
$('pairForm').addEventListener('submit',async event=>{
  event.preventDefault();const button=event.submitter;button.disabled=true;
  try{
    const response=await fetch('/api/pair',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({pin:$('pin').value.replace(/\s/g,'')})});
    if(!response.ok)throw new Error(await response.text());
    token=(await response.json()).token;sessionStorage.setItem('brainmouse-token',token);
    $('pin').value='';stopped=false;connect();
  }catch(error){message(error.message,true);}finally{button.disabled=false;}
});
$('disconnect').onclick=()=>{
  stopped=true;clearTimeout(retry);release();stopCamera();socket?.close(1000,'Disconnected');
  token=null;sessionStorage.removeItem('brainmouse-token');connected=false;
  $('pairForm').hidden=false;$('disconnect').hidden=true;stateLabel('Preview mode');
  message('Disconnected. Try the touchpad locally, or enter a new receiver code.');
};
setInterval(()=>{if(connected&&socket?.readyState===1)socket.send(JSON.stringify({type:'ping',at:performance.now()}));},1000);

const pad=$('touchpad');
function dot(point){const rect=pad.getBoundingClientRect();$('touchDot').hidden=false;$('touchDot').style.left=`${point.x-rect.left}px`;$('touchDot').style.top=`${point.y-rect.top}px`;}
function centroid(){const points=[...pointers.values()];return {x:points.reduce((n,p)=>n+p.x,0)/points.length,y:points.reduce((n,p)=>n+p.y,0)/points.length};}
pad.addEventListener('pointerdown',event=>{
  if(event.pointerType==='mouse'&&event.button!==0)return;
  event.preventDefault();pad.setPointerCapture(event.pointerId);
  pointers.set(event.pointerId,{x:event.clientX,y:event.clientY});
  if(pointers.size===1)gesture={start:performance.now(),distance:0,maxPointers:1,last:centroid(),cancelled:false};
  else if(gesture){gesture.maxPointers=pointers.size;gesture.last=centroid();}
  dot({x:event.clientX,y:event.clientY});
});
pad.addEventListener('pointermove',event=>{
  if(!pointers.has(event.pointerId)||!gesture)return;
  event.preventDefault();pointers.set(event.pointerId,{x:event.clientX,y:event.clientY});
  const current=centroid(),dx=current.x-gesture.last.x,dy=current.y-gesture.last.y;
  gesture.last=current;gesture.distance+=Math.hypot(dx,dy);
  if(pointers.size===1&&gesture.maxPointers===1)queueMove(dx*speed(),dy*speed());
  else if(pointers.size===2)pendingScroll+=dy*5;
  dot(current);
});
function endPointer(event,cancel=false){
  if(!pointers.has(event.pointerId))return;
  pointers.delete(event.pointerId);
  if(gesture&&cancel)gesture.cancelled=true;
  if(pointers.size&&gesture)gesture.last=centroid();
  else {
    if(gesture&&!gesture.cancelled&&gesture.maxPointers<=2&&performance.now()-gesture.start<260&&gesture.distance<9)click(gesture.maxPointers===2?'right':'left');
    gesture=null;$('touchDot').hidden=true;
  }
}
pad.addEventListener('pointerup',event=>endPointer(event));
pad.addEventListener('pointercancel',event=>endPointer(event,true));
pad.addEventListener('lostpointercapture',event=>endPointer(event,true));
pad.addEventListener('contextmenu',event=>event.preventDefault());
pad.addEventListener('wheel',event=>{event.preventDefault();pendingScroll-=event.deltaY;},{passive:false});
pad.addEventListener('keydown',event=>{
  const keys={ArrowLeft:[-10,0],ArrowRight:[10,0],ArrowUp:[0,-10],ArrowDown:[0,10]};
  if(keys[event.key]){event.preventDefault();queueMove(...keys[event.key].map(x=>x*speed()));}
  if(event.key==='Enter'||event.key===' '){event.preventDefault();click();}
});
function bindHold(id,onDown,onUp){
  const element=$(id);let held=null;
  const up=()=>{if(held!==null){held=null;element.classList.remove('pressed');element.setAttribute('aria-pressed','false');onUp();}};
  element.addEventListener('pointerdown',event=>{
    if(held!==null||event.button!==0||element.disabled)return;
    event.preventDefault();held=event.pointerId;element.setPointerCapture(event.pointerId);
    element.classList.add('pressed');element.setAttribute('aria-pressed','true');onDown();
  });
  for(const type of ['pointerup','pointercancel','lostpointercapture'])element.addEventListener(type,up);
  element.addEventListener('contextmenu',event=>event.preventDefault());
  element.addEventListener('keydown',event=>{
    if((event.key===' '||event.key==='Enter')&&!event.repeat){event.preventDefault();if(held===null){held='keyboard';onDown();}}
  });
  element.addEventListener('keyup',event=>{if(event.key===' '||event.key==='Enter'){event.preventDefault();up();}});
  element.addEventListener('blur',up);
}
for(const [id,button] of [['leftClick','left'],['rightClick','right'],['drag','left']])
  bindHold(id,()=>send({type:'button',button,down:true}),()=>send({type:'button',button,down:false}));

function changeMode(next){
  release();mode=next;
  for(const [name,id] of [['touch','touchTab'],['surface','surfaceTab']]){
    $(id).classList.toggle('selected',name===next);$(id).setAttribute('aria-selected',name===next);
  }
  $('touchPanel').hidden=next!=='touch';$('surfacePanel').hidden=next!=='surface';
  if(next==='touch')stopCamera();
  $('httpsHelp').hidden=window.isSecureContext;
}
$('touchTab').onclick=()=>changeMode('touch');$('surfaceTab').onclick=()=>changeMode('surface');
$('settingsToggle').onclick=()=>{$('settings').hidden=!$('settings').hidden;$('settingsToggle').setAttribute('aria-expanded',!$('settings').hidden);};
function saveSettings(){
  $('speedValue').textContent=`${speed().toFixed(1)}×`;
  localStorage.setItem('brainmouse-settings',JSON.stringify({sensitivity:speed(),rotation:$('rotation').value,invertX:$('invertX').checked,invertY:$('invertY').checked}));
}
for(const id of ['sensitivity','rotation','invertX','invertY'])$(id).oninput=saveSettings;
saveSettings();

const canvas=document.createElement('canvas');canvas.width=96;canvas.height=72;
const context=canvas.getContext('2d',{willReadFrequently:true});
function resetFlow(){previousFrame=null;smoothX=smoothY=0;lastFrameAt=0;}
function stopCamera(){
  clearTimeout(cameraTimer);stream?.getTracks().forEach(track=>track.stop());stream=null;clutch=false;torchOn=false;
  $('camera').srcObject=null;$('startCamera').textContent='Enable camera';$('clutch').disabled=true;$('torch').disabled=true;
  $('torch').setAttribute('aria-pressed','false');$('clutch').setAttribute('aria-pressed','false');
  $('tracking').textContent='Camera is off';$('quality').textContent='Rear camera · frames stay on your phone';resetFlow();
}
function cameraLoop(){
  if(!stream||mode!=='surface'||document.hidden)return;
  const video=$('camera'),now=performance.now();
  if(video.readyState>=2&&video.currentTime!==lastFrameAt){
    lastFrameAt=video.currentTime;context.drawImage(video,0,0,96,72);
    const rgba=context.getImageData(0,0,96,72).data,frame=new Uint8Array(96*72);
    for(let i=0;i<frame.length;i++)frame[i]=(rgba[i*4]*77+rgba[i*4+1]*150+rgba[i*4+2]*29)>>8;
    const result=estimateFlow(previousFrame,frame,96,72);previousFrame=frame;
    $('tracking').textContent=result.reason;
    $('quality').textContent=`${Math.round(result.confidence*100)}% confidence · ${clutch?'Moving':'Hold to move'}`;
    if(clutch&&result.confidence>=.22){
      const motion=orient(-result.dx,-result.dy,Number($('rotation').value),$('invertX').checked,$('invertY').checked);
      // Adaptive smoothing: keep fine control stable and respond faster to larger moves.
      const alpha=Math.hypot(motion.dx,motion.dy)>3?.85:.65;
      smoothX=alpha*motion.dx+(1-alpha)*smoothX;smoothY=alpha*motion.dy+(1-alpha)*smoothY;
      if(result.dx===0&&result.dy===0)smoothX=smoothY=0;
      queueMove(smoothX*speed()*3,smoothY*speed()*3);
    }else smoothX=smoothY=0;
  }
  cameraTimer=setTimeout(cameraLoop,Math.max(8,50-(performance.now()-now)));
}
$('startCamera').onclick=async()=>{
  if(stream){stopCamera();return;}
  if(cameraStarting)return;
  if(!window.isSecureContext||!navigator.mediaDevices?.getUserMedia){$('httpsHelp').hidden=false;message('Use your trusted HTTPS receiver address for camera mode.',true);return;}
  cameraStarting=true;$('startCamera').disabled=true;
  try{
    const media=await navigator.mediaDevices.getUserMedia({video:{facingMode:{ideal:'environment'},width:{ideal:640},height:{ideal:480},frameRate:{ideal:20,max:30}},audio:false});
    if(mode!=='surface'||document.hidden){media.getTracks().forEach(t=>t.stop());return;}
    stream=media;$('camera').srcObject=media;await $('camera').play();resetFlow();
    const track=media.getVideoTracks()[0];track.onended=()=>{stopCamera();message('Camera disconnected. Enable it again to resume.',true);};
    $('clutch').disabled=false;$('torch').disabled=!track.getCapabilities?.().torch;
    $('startCamera').textContent='Stop camera';message('Hold the phone above a textured surface. Hold “Hold to move” to steer.');cameraLoop();
  }catch(error){stopCamera();message(`Camera unavailable: ${error.message}`,true);}
  finally{cameraStarting=false;$('startCamera').disabled=false;}
};
bindHold('clutch',()=>{clutch=true;resetFlow();},()=>{clutch=false;clearPending();smoothX=smoothY=0;});
$('torch').onclick=async()=>{
  if(!stream)return;
  try{await stream.getVideoTracks()[0].applyConstraints({advanced:[{torch:!torchOn}]});torchOn=!torchOn;$('torch').setAttribute('aria-pressed',torchOn);}
  catch(error){message(`This camera cannot change its light: ${error.message}`,true);}
};
$('wake').onclick=async()=>{
  try{
    if(wakeLock){await wakeLock.release();wakeLock=null;return;}
    if(!navigator.wakeLock)throw new Error('Keep awake needs HTTPS and a supported browser.');
    wakeLock=await navigator.wakeLock.request('screen');$('wake').textContent='Stay awake: on';
    wakeLock.addEventListener('release',()=>{wakeLock=null;$('wake').textContent='Keep awake';});
  }catch(error){message(error.message,true);}
};
document.addEventListener('visibilitychange',()=>{
  localPaused=document.hidden;
  if(document.hidden){release();stopCamera();socket?.close(1000,'Phone hidden');}
  else if(token&&!connected&&!stopped)connect();
});
window.addEventListener('blur',release);window.addEventListener('pagehide',()=>{release();stopCamera();socket?.close();});
document.addEventListener('keydown',event=>{if(event.key==='Escape')release();});
if(token)connect();
