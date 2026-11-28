const $=id=>document.getElementById(id);
let initialized=false;
let bluetoothAction=false;
async function refresh(){
  try{
    const response=await fetch('/api/status');if(!response.ok)throw new Error('Receiver unavailable');
    const data=await response.json();$('pairCode').textContent=data.pin;
    $('phoneCount').textContent=data.connected?'1':'0';$('eventCount').textContent=data.events.toLocaleString();
    $('demoNotice').hidden=!data.dryRun;
    $('receiverState').textContent=data.paused?'Paused':data.connected?'Phone connected':'Ready to pair';
    $('receiverState').classList.toggle('live',!data.paused);
    $('pauseReceiver').textContent=data.paused?'Resume control':'Pause control';
    $('dashboardMessage').textContent=data.paused?'Mouse control is paused.':data.connected?'Your phone is connected and ready.':'Waiting for a phone to connect.';
    if(data.bluetooth){
      const ble=data.bluetooth;
      $('bleStatus').textContent=ble.connected?`Connected: ${ble.name}`:ble.busy?'Bluetooth operation in progress. Approve any system pairing prompts.':'Bluetooth idle. Scan only starts when you click.';
      $('bleScan').disabled=bluetoothAction||ble.busy||ble.connected;
      $('bleConnect').disabled=bluetoothAction||ble.busy||ble.connected;
      $('bleDisconnect').disabled=bluetoothAction||(!ble.connected&&!ble.busy);
      if(ble.error&&!bluetoothAction)$('bleMessage').textContent=ble.error;
    }
    if(!initialized){
      for(const [id,urls] of [['addresses',data.urls],['secureAddresses',data.secureUrls]]){
        $(id).replaceChildren();for(const url of urls){const a=document.createElement('a');a.href=url;a.textContent=url;$(id).append(a,document.createElement('br'));}
        if(!urls.length)$(id).textContent='No LAN address found. Connect the computer to Wi-Fi and restart.';
      }
      initialized=true;
    }
  }catch{$('receiverState').textContent='Receiver offline';$('receiverState').classList.remove('live');$('dashboardMessage').textContent='Restart the receiver to connect.';}
}
$('pauseReceiver').onclick=async()=>{try{await fetch('/api/pause',{method:'POST'});await refresh();}catch{$('dashboardMessage').textContent='Could not reach receiver.';}};
refresh();setInterval(refresh,1500);
async function bleAction(action,body){
  if(bluetoothAction)return;
  bluetoothAction=true;for(const id of ['bleScan','bleConnect','bleDisconnect'])$(id).disabled=true;
  $('bleMessage').textContent=action==='scan'?'Scanning for 5 seconds…':action==='connect'?'Connecting. Approve Bluetooth pairing on the computer and iPhone.':'Disconnecting…';
  try{
    const response=await fetch(`/api/ble/${action}`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body||{})});
    if(!response.ok)throw new Error(await response.text());
    const result=await response.json();
    if(action==='scan'){
      $('bleDevice').replaceChildren();
      for(const device of result.devices){const option=document.createElement('option');option.value=device.id;option.textContent=`${device.name} · ${device.id}`;$('bleDevice').append(option);}
      if(!result.devices.length){const option=document.createElement('option');option.value='';option.textContent='No BrainMouse iPhone found';$('bleDevice').append(option);}
      $('bleMessage').textContent=result.devices.length?'Choose your phone and enter its displayed code.':'No phone found. Keep the iPhone app open with Bluetooth enabled; check the computer supports Bluetooth LE.';
    }else{$('bleMessage').textContent=action==='connect'?'Bluetooth connected. Use the iPhone touchpad.':'Bluetooth disconnected.';$('blePin').value='';}
  }catch(error){$('bleMessage').textContent=error.message;}
  finally{bluetoothAction=false;await refresh();}
}
$('bleScan').onclick=()=>bleAction('scan');
$('bleDisconnect').onclick=()=>bleAction('disconnect');
$('bleForm').onsubmit=event=>{event.preventDefault();bleAction('connect',{id:$('bleDevice').value,pin:$('blePin').value});};
