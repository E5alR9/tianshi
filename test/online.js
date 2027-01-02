'use strict';
// V4 used columns 0–28. Wheel travel is unwrapped because a tyre can cover
// two revolutions between 20 Hz snapshots. Body attitude uses the short arc.
function interpolateChassis(c,a,b,k,lead,dt){
 const complete=row=>Number.isFinite(row[29])&&Number.isFinite(row[30])&&Number.isFinite(row[31])&&Number.isFinite(row[32]);
 if(!complete(b)){
  if(!c.finish&&!c.dnf)c.spin+=dt*c.v/c.model.r;
  return
 }
 if(!complete(a))a=b;
 c.load=mix(a[29],b[29],k);c.damper=mix(a[30],b[30],k);
 c.pitch=a[31]+k*ang(b[31]-a[31]);
 c.spin=mix(a[32],b[32],k)+(c.finish||c.dnf?0:lead*c.v/c.model.r)
}
// Two transports, one wire protocol. Practice is explicitly confined to this browser.
const online=(()=>{
 const rigidEndpoint=window.TIANSHI_RIGID_SERVER||'';
 const endpoint=rigidEndpoint||window.TIANSHI_SERVER||'';
 const testAccess=typeof URL==='function'&&typeof location!=='undefined'&&new URL(location.href).searchParams.get('practice')==='1';let local=testAccess;
 const rigidTransport=()=>!!rigidEndpoint&&!local;let rigFrames=[];
 const messages={ENV:'時間或天氣設定不正確，請重新選擇。',NO_ROOM:'找不到這個房號，請確認房號和房主是否在線。',FULL:'房間或伺服器已滿。',WAIT:'還有車手沒準備好。',HOST:'只有房主能開始比賽。',EXPIRED:'連線保留時間已過，請重新加入。',STARTED:'這場比賽已經開始，請等下一場。',SLOW:'傳送過於頻繁，請稍後重試。',LOOK:'請先確認車牌和車色。',MODEL_VERSION:'房間車款版本不同，請更新網頁。',READY_VERSION:'公開配對需要新版準備功能。請重新整理遊戲後再試。',PROTOCOL:'遊戲版本不同，請更新網頁。'};
 const sessionKey=()=>'tianshi-test.room.4.'+(local?'practice':endpoint);
 let wire,identity,room,handshake,alive=0,attempt=0,until=0,timer,retry,handTimer;
 let offset=0,latency=null,seq=0,lastSend=0,buffer=[],lastMsg='',lastSent='',timings=[],accum=0,goal=null;
 let framePeriod=50,preparedRound=null,connectionEpoch=0;
 const now=()=>Date.now()+offset;
 function note(text){if(lastMsg!==text){lounge.connection(text);lastMsg=text}}
 function send(data){if(wire?.readyState===1)wire.send(JSON.stringify(data))}
 function remember(){
  try{
   if(identity)sessionStorage.setItem(sessionKey(),JSON.stringify({...identity,at:Date.now()}));
   else sessionStorage.removeItem(sessionKey())
  }catch{}
 }
 function forgetSocket(quit){
  clearInterval(timer);clearTimeout(retry);clearTimeout(handTimer);
  timer=retry=handTimer=null;
  // Detach before any transport operation: failed sends/close or delayed
  // events cannot leave the lobby modal inert or reopen a canceled search.
  const old=wire;wire=null;
  if(!old)return;
  old.onopen=old.onmessage=old.onclose=old.onerror=null;
  try{if(quit&&old.readyState===1)old.send(JSON.stringify({t:'leave'}))}catch{}
  try{old.close()}catch{}
 }
 function leave(){
  connectionEpoch++;forgetSocket(true);identity=room=handshake=goal=null;preparedRound=null;until=attempt=0;buffer=[];rigFrames=[];remember();note('');
  if(sim?.online)garage();else closePanel()
 }
 function fail(msg,retryConnection=false){
  const options=retryConnection&&handshake;
  leave();lounge.error(msg,options?()=>connect(options):null)
 }
 function switchMode(){
  if(!testAccess||!endpoint)return;
  leave();local=!local;
  const url=new URL(location.href);
  url.searchParams.delete('room');
  if(local)url.searchParams.set('practice','1');else url.searchParams.delete('practice');
  history.replaceState(null,'',url);
  lounge.open()
 }
 function practice(){
  const worker=new SharedWorker('practice-worker.js?v=962b6741458677d2','tianshi-test-v5-962b6741458677d2'),port=worker.port;
  const sock={worker,readyState:0,send:s=>port.postMessage(s),close(){port.close();this.readyState=3}};
  worker.onerror=()=>sock.onclose?.({code:4100});
  port.onmessage=({data})=>typeof data==='string'?sock.onmessage({data}):sock.onclose(data);
  port.start();queueMicrotask(()=>{sock.readyState=1;sock.onopen()});return sock
 }
 function socket(data){
  if(local)return practice();
  const u=new URL(endpoint,location.href);
  if(u.protocol==='https:')u.protocol='wss:';
  if(u.protocol==='http:')u.protocol='ws:';
  const keys=data.kind==='matchAny'?['kind']:data.kind==='join'||data.kind==='resume'?['kind','code']:['kind','mode','track'];
  for(const k of keys)if(data[k]!==undefined)u.searchParams.set(k,data[k]);
  return new WebSocket(u)
 }
 function lost(code){
  forgetSocket(false);
  if(code===4100)return fail('目前瀏覽器無法開啟內部連線測試，請使用支援共享背景程式的瀏覽器。');
  if(code===4003)return fail('這個車手已從其他分頁重新連線。');
  if(code===4004||code===4005||code===1013)return fail(messages[code===4004?'EXPIRED':'FULL']);
  if(!identity)return fail(local?'內部連線測試無法啟動，請重新整理網頁。':'無法連上賽道伺服器，請稍後再試。',true);
  if(!until)until=Date.now()+30000;
  if(Date.now()>=until)return fail(messages.EXPIRED);
  if(sim?.online&&(state==='racing'||state==='loading'||state==='finish'&&sim.onlinePostFinish))note('連線中斷，正在重連…');
  else lounge.busy('正在重新連線…');
  const delay=min(3000,350*2**attempt++)*(.8+Math.random()*.4);
  const epoch=connectionEpoch;retry=setTimeout(()=>{if(epoch===connectionEpoch&&identity)dial()},min(delay,max(0,until-Date.now())))
 }
 function dial(){
  if(!identity&&!handshake)return;
  if((local||rigidTransport())&&(pref.car===26||handshake?.e30Queue===1)&&!sim?.online)return fail('BMW M3 E30 目前不支援內部練習或遠端剛體多人引擎。');
  forgetSocket(false);
  if(!identity||!sim?.online){buffer=[];rigFrames=[];goal=null;framePeriod=50}
  if(until&&Date.now()>=until)return fail(messages.EXPIRED);
  const hello=identity?{kind:'resume',token:identity.token,code:identity.code}:handshake;
  let w;
  try{w=wire=socket(hello);if(rigidTransport())w.binaryType='arraybuffer'}catch{return lost(local?4100:0)}
  handTimer=setTimeout(()=>{if(wire===w)lost(0)},until?min(7000,max(1,until-Date.now())):7000);
  w.onopen=()=>{
   if(w!==wire)return;
   send({...hello,t:'hello',environmentProtocol:1,loadingProtocol:1,postFinishProtocol:1,pingProtocol:1,lapProtocol:1,publicReadyProtocol:1,x5AssetRevision:"x5-v7-28dcb531-4b34c7a5-f743e5ac",e30AssetRevision:"e30-f-6a0d014c-e34c539b-4ebed5b3",...(rigidTransport()?{compact:1}:{})});alive=Date.now();send({t:'ping',at:alive,ts:alive});
   timer=setInterval(()=>{
    if(Date.now()-alive>9500)return lost(0);
    const stamp=Date.now();send({t:'ping',at:stamp,ts:stamp});remember()
   },2500)
  };
  w.onmessage=e=>{
   if(w!==wire)return;
   let data;try{data=typeof e.data==='string'?JSON.parse(e.data):decodeCompactFrame(e.data,room)}catch{return fail(messages.PROTOCOL)}
   alive=Date.now();receive(data)
  };
  w.onclose=e=>{if(wire===w)lost(e.code)}
 }
 function availability(){
  if(local)return typeof SharedWorker==='function'?{ok:true,text:'內部連線測試（僅開發測試）'}:{ok:false,text:'此瀏覽器不支援內部共享背景程式。'};
  if(!endpoint)return {ok:false,text:'尚未設定多人伺服器；可先遊玩離線賽事。'};
  if(typeof WebSocket!=='function')return {ok:false,text:'此瀏覽器不支援 WebSocket；可使用其他瀏覽器或遊玩離線賽事。'};
  if(typeof navigator!=='undefined'&&navigator.onLine===false)return {ok:false,text:'裝置目前離線；請恢復網路後再試，或遊玩離線賽事。'};
  if(rigidTransport()&&!ready)return {ok:false,text:'遠端剛體多人需要 WebGL 3D；可遊玩離線 2D 經典賽事。'};
  return {ok:true,text:rigidTransport()?'遠端剛體多人（伺服器連線待確認）':'相容多人（支援經典物理；伺服器連線待確認）'};
 }
 function connect(options){
  if(state!=='garage'){lounge.error('請回到車庫後再建立或加入多人房間。');return}
  const available=availability();if(!available.ok)return lounge.error(available.text);
  if((local||rigidTransport())&&(pref.car===26||options.e30Queue===1))return lounge.error('BMW M3 E30 目前支援離線及相容多人引擎，不支援內部練習或遠端剛體伺服器。');
  if((local||rigidTransport())&&(pref.car===25||options.x5Queue===1))return lounge.error('BMW X5 目前僅支援相容多人引擎，未支援內部練習或遠端剛體伺服器。');
  if(!local&&!endpoint)return lounge.error('多人伺服器暫未設定。');
  connectionEpoch++;forgetSocket(true);enableSound();until=attempt=0;identity=room=null;preparedRound=null;timings=[];latency=null;
  handshake={...(options.kind==='matchAny'?{kind:'matchAny',mode:0,lapsTarget:options.lapsTarget,x5Queue:options.x5Queue,e30Queue:options.e30Queue}:options),livery:livery(carlist[pref.car],paint[pref.car],pref.plate,pref.nitroUpgrades[pref.car]),manual:!pref.auto};
  lounge.busy(options.kind==='join'?'加入房間中…':options.kind==='matchAny'?'搜尋公開房間…':options.kind==='match'?'尋找車手…':'建立房間中…');
  dial()
 }
 // BEGIN shared compact-frame decoder
 function decodeCompactFrame(data,room){
  const d=data instanceof ArrayBuffer?new DataView(data):new DataView(data.buffer,data.byteOffset,data.byteLength);let o=0;
  const u8=()=>d.getUint8(o++),u16=()=>{const v=d.getUint16(o,true);o+=2;return v},i16=()=>{const v=d.getInt16(o,true);o+=2;return v},u32=()=>{const v=d.getUint32(o,true);o+=4;return v},i32=()=>{const v=d.getInt32(o,true);o+=4;return v},f32=()=>{const v=d.getFloat32(o,true);o+=4;return v},f64=()=>{const v=d.getFloat64(o,true);o+=8;return v};
  const vec=n=>Array.from({length:n},f32),unit=n=>{const a=Array.from({length:n},()=>i16()/32767),m=Math.hypot(...a);if(!Number.isFinite(m)||m<.1)throw Error('bad compact rotation');return a.map(v=>v/m)};
  if(d.byteLength<29||u32()!==0x32525354||!room?.players)throw Error('unsupported compact frame');
  const round=u32(),tick=u32(),ts=f64(),elapsed=f32(),countdown=f32(),n=u8();if(!n||n>8||![ts,elapsed,countdown].every(Number.isFinite))throw Error('invalid compact frame');
  const players=[],seen=new Set();
  for(let i=0;i<n;i++){
   const slot=u8(),model=u8(),member=room.players.find(p=>p.slot===slot);if(!member||member.model!==model||seen.has(slot))throw Error('unknown compact slot');seen.add(slot);
   const ack=i32(),nitro=u8(),rank=u8(),lap=u16(),checkpoint=u16(),contactCount=u8(),dnf=!!u8(),finishVal=f32(),speed=f32(),position=vec(3),rotation=unit(4),velocity=vec(3),angular=vec(3),up=unit(3);
   const wheels=[];for(let j=0;j<4;j++){const p=position.map(v=>v+i16()/1000),q=unit(4),knuckle=unit(4),contact=!!u8();wheels.push({position:p,rotation:q,knuckle,contact})}
   const l=u16();if(o+l*4>d.byteLength)throw Error('compact lapTimes length');const lapTimes=Array.from({length:l},f32);
   if(![speed,...position,...velocity,...angular,...lapTimes].every(Number.isFinite)||(!Number.isNaN(finishVal)&&!Number.isFinite(finishVal)))throw Error('bad compact values');
   players.push({id:member.id,slot,model,livery:member.livery,ack,nitro,rank,lap,checkpoint,contactCount,dnf,finish:Number.isNaN(finishVal)?null:finishVal,speed,position,rotation,velocity,angular,up,wheels,lapTimes});
  }
  if(o!==d.byteLength)throw Error('compact trailing bytes');return {t:'frame',round,tick,ts,elapsed,countdown,players}
 }
 // END shared compact-frame decoder
 function receive(d){
  if(d.t==='error')return (d.fatal?fail:toast)(messages[d.error]||'連線失敗，請重新進入。');
  if(d.t==='welcome'){
   clearTimeout(handTimer);
   identity={id:d.id,code:d.code,token:d.token};remember();until=attempt=0;note('');
   offset=d.ts-Date.now();timings=[];lastSent='';return
  }
  if(d.t==='pingProbe'){if(typeof d.nonce==='string'&&d.nonce.length<=64)send({t:'pingEcho',nonce:d.nonce});return}
  if(d.t==='pong'){
   const sent=d.at??d.ts,serverStamp=d.serverTs??d.ts;const rtt=Date.now()-sent;
   if(!Number.isFinite(rtt)||rtt<0||rtt>3000||!Number.isFinite(serverStamp))return;
   latency=round(rtt);timings.push({rtt,delta:serverStamp-sent-rtt/2});
   if(timings.length>6)timings.shift();
   offset=timings.reduce((a,b)=>a.rtt<b.rtt?a:b).delta;return
  }
  if(!identity)return;
  if(d.t==='room'){
   if((local||rigidTransport())&&d.players?.some(p=>p.model===26||p.livery?.model===26))return fail(messages.MODEL_VERSION);
   if(handshake?.kind==='matchAny'&&d.mode!==0)return fail(messages.PROTOCOL);
   if(!local&&!rigidTransport()&&d.quick&&d.phase==='lobby'&&d.publicReadyVersion!==1)return fail(messages.READY_VERSION);
   if(['create','match','matchAny'].includes(handshake?.kind)&&(handshake.lapsTarget||1)>1&&(d.lapVersion!==1||d.lapsTarget!==handshake.lapsTarget))return fail('伺服器尚未支援所選圈數，請改為一圈。');
   const id=identity.id,me=d.players.find(p=>p.id===id);
   if(!me)return fail(messages.EXPIRED);
   room=d;
   if(d.phase==='lobby'){
    preparedRound=null;if(sim?.online||state==='loading')garage();
    lounge.room(d,id);if(d.loadingError)toast(d.loadingError==='LOAD_TIMEOUT'?'有玩家載入逾時，請重新開始。':'玩家中斷連線，請重新開始。');
   }else if(d.phase==='loading'&&d.loadingVersion===1){
    prepareRound(d,me);
   }else if(d.phase==='race'){
    if(state==='loading'&&preparedRound?.round===d.round&&preparedRound.code===(d.code||identity.code)){prepareRound(d,me);}
    else if(!sim?.online||sim.round!==d.round)enter(d,me);
    else{
     sim.cars=sim.cars.filter(c=>d.players.some(p=>p.id===c.pid));
     sim.cars.forEach((c,i)=>{let p=d.players.find(p=>p.id===c.pid);c.i=i;c.offline=!p.online;c.dnf=p.dnf})
    }
    if(me.finish!=null&&d.postFinishVersion===1&&sim?.online&&state==='racing'&&!sim.rigidRemote)beginOnlinePost(d,me);
    else if(sim?.onlinePostFinish&&state==='finish')lounge.results(d,id);
   }else if(d.phase==='results'){
    if((!sim?.online||sim.round!==d.round)&&d.postFinishVersion===1&&me.finish!=null&&!rigidTransport()){enter(d,me);return}
    if(state==='loading'&&d.postFinishVersion===1&&me.finish!=null)return;
    if(sim?.online&&d.postFinishVersion===1&&!sim.rigidRemote&&me.finish!=null&&state==='racing')beginOnlinePost(d,me);
    if(sim?.online&&state==='racing'){
     if(me.finish!=null&&!local){
      pref.total++;if(me.rank===1)pref.wins++;
      if((d.lapsTarget||1)===1)pref.bests[d.track]=min(pref.bests[d.track]??Infinity,me.finish);
      pref.top=max(pref.top,round(sim.top*3.6));pref.jumps+=sim.jumps;persist()
     }
     state='finish';radio.dim();soundFrame();clearKeys();sfx(me.finish?'win':'tap')
    }
    note('');lounge.results(d,id)
   }
  }
  if(d.t==='frame'&&sim?.online&&sim.rigidRemote&&d.round===sim.round&&(state==='racing'||state==='finish'&&sim.onlinePostFinish)&&Array.isArray(d.players)){
   const last=rigFrames.at(-1);
   if(last&&d.tick<last.tick)return;
   if(last&&d.ts>last.ts)framePeriod=mix(framePeriod,limit(d.ts-last.ts,20,300),.17);
   d.byId=new Map(d.players.map(p=>[p.id,p]));rigFrames.push(d);if(rigFrames.length>12)rigFrames.shift();room.endAt=d.endAt??room.endAt;
   return
  }
  if(d.t==='frame'&&sim?.online&&d.round===sim.round&&(state==='racing'||state==='finish'&&sim.onlinePostFinish)){
   if(goal){
    if(d.ts<=goal.ts)return;
    const gap=limit(d.ts-goal.ts,16,650);
    framePeriod=mix(framePeriod,gap,gap>framePeriod?.38:.16)
   }
   d.byId=new Map(d.cars.map(v=>[v[0],v]));room.endAt=d.endAt;
   buffer.push(d);if(buffer.length>8)buffer.shift();goal=d
  }
 }
 function beginOnlinePost(d,me){
  const s=sim;if(!s?.online||s.onlinePostFinish||me.finish==null)return;
  s.me.finish=me.finish;s.over=true;s.rank=me.rank;s.onlinePostFinish=true;s.postFinish=true;s.postElapsed=0;s.finishCamera=null;
  // Anchor continuation at the live predicted position, not a newly wrapped
  // snapshot. On a fresh reconnect there is no existing pose to preserve.
  s.me.netDistance=s.aligned?s.laps*s.track.L+s.me.d:null;s.me.lap=s.lapsTarget||1;s.me.raceDistance=(s.lapsTarget||1)*s.track.L;s.me.netPost=true;accum=0;
  if(!local){
   const stamp='tianshi-test.post-result.'+identity.code+'.'+d.round+'.'+identity.id;let recorded=false;
   try{recorded=sessionStorage.getItem(stamp)==='1';if(!recorded)sessionStorage.setItem(stamp,'1')}catch{}
   if(!recorded){pref.total++;if(me.rank===1)pref.wins++;if((d.lapsTarget||1)===1)pref.bests[d.track]=min(pref.bests[d.track]??Infinity,me.finish);pref.top=max(pref.top,round(s.top*3.6));pref.jumps+=s.jumps;persist()}
  }
  state='finish';radio.dim();soundFrame();clearKeys();sfx('win');document.body.classList.add('post-finish');
  lounge.results(d,identity.id)
 }
 function validatedEnvironment(e){return e&&['dawn','day','sunset','night'].includes(e.time)&&['clear','cloudy','rain','fog'].includes(e.weather)&&Number.isInteger(e.seed)&&e.seed>=0&&e.seed<=0xffffffff?{time:e.time,weather:e.weather,seed:e.seed}:null}
 function onlineRace(d,me){
  const t=tracks[d.track],n=d.players.length;
  const spawn=p=>{const r=newRace(carlist[p.livery.model],t,d.mode===3?3:1,1,undefined,p.livery);
   // Old compatible race servers use a fixed tank. Only enable expanded
   // capacity after the authority advertises support; never change prediction alone.
   if(d.nitroCapacityVersion!==1||rigidTransport()){r.nitroCapacity=100;r.me.nitroCapacity=100;delete r.me.livery.nitroUpgrade}return r
  };
  const s=spawn(me);s.mode=d.mode;s.lapsTarget=d.mode===0&&[1,2,3,5,10].includes(d.lapsTarget)?d.lapsTarget:1;const environment=validatedEnvironment(d.raceEnvironment);if(environment)s.raceEnvironment=environment;s.online=true;s.local=local;s.round=d.round;s.manual=typeof me.manual==='boolean'?me.manual:!pref.auto;
  if(rigidTransport()){s.rigidRemote=true;s.rigid={remote:true,dispose(){},assist(lane){const c=s.me,look=t.view(c.d+max(10,c.v*.65));const err=ang(look.h-(c.phys?.heading??look.h));return limit(err*2.35+(lane*4.5-c.x)*.16,-1,1)}}}
  s.cars=[me,...d.players.filter(p=>p!==me)].map((p,i)=>{
   const c=i?spawn(p).me:s.me;
   c.i=i;c.pid=p.id;c.offline=!p.online;c.dnf=p.dnf;c.x=(p.slot-(n-1)/2)*min(3.82,15.5/(n-1));if(s.rigidRemote){c.d=32-floor(p.slot/2)*8;c.x=(p.slot%2?1:-1)*2.5}return c
  });
  s.followX=s.me.x;s.count=limit((d.startAt-now())*.001,0,3);s.rank=me.rank;
  seq=lastSend=accum=0;lastSent='';buffer=[];rigFrames=[];goal=null;
  return s
 }
 function enter(d,me){const epoch=connectionEpoch,code=identity?.code,s=onlineRace(d,me);startRace(s,null,null,null,true).then(p=>{
  if(epoch!==connectionEpoch||identity?.code!==code||!p||room?.round!==d.round||!['race','results'].includes(room.phase))return;
  const current=room.players.find(q=>q.id===identity?.id);
  if(activatePreparedRace(p,room.phase==='results'?0:limit((room.startAt-now())*.001,0,3))&&current?.finish!=null&&room.postFinishVersion===1&&!s.rigidRemote)beginOnlinePost(room,current)
 })}
 function prepareRound(d,me){
  const code=d.code||identity.code;
  if(!preparedRound||preparedRound.round!==d.round||preparedRound.code!==code){
   const current=preparedRound={code,round:d.round,sim:null};
   const s=onlineRace(d,me);
   startRace(s,null,null,null,true).then(p=>{if(preparedRound!==current||!p||room?.round!==current.round)return;current.sim=p;prepareRound(room,room.players.find(q=>q.id===identity?.id))});
   return;
  }
  const p=preparedRound.sim;if(!p||!me)return;
  if(d.phase==='loading'){
   if(!me.loaded&&wire?.readyState===1)send({t:'loaded',round:d.round});
   if(state==='loading')showRaceLoading((p.loadingDegraded?'相容模型・':'')+'已準備 '+d.players.filter(q=>q.loaded).length+' / '+d.players.length+' 位玩家，等待一起起跑',1);
  }else if(d.phase==='race'&&state==='loading'){if(activatePreparedRace(p,limit((d.startAt-now())*.001,0,3)))preparedRound=null}
 }
 const fields={6:'x',7:'v',8:'y',9:'slip',10:'rack',11:'lean',12:'ramp',13:'turbo',14:'drift',15:'heave',16:'climb',21:'burst',22:'lateral',23:'steering',24:'sliding',25:'rpm',26:'shift',27:'hit',28:'air'};
 // Classic wire y/ramp are relative to the row's road position, not an
 // absolute world altitude. Keep altitude coherent when distance is smoothed.
 function remoteAltitude(s,c,a,b,k,lead){
  const track=s.track,ground=track.view(c.d,c.x).y,support=rampContact(track,c.d,c.x).height;
  if(!(a[28]>0||b[28]>0)||(k>=1&&!(b[28]>0))||(k<=0&&!(a[28]>0))){c.y=0;c.ramp=support;c.climb=0;c.air=0;return}
  const wa=track.view(a[5],a[6]).y+a[8]+a[12],wb=track.view(b[5],b[6]).y+b[8]+b[12];
  let height=mix(wa,wb,k);
  if(b[28]>0&&lead>0)height+=b[16]*lead-.5*gravity*lead*lead;
  const relative=height-ground;
  if(relative<=support){c.y=0;c.ramp=support;c.climb=0;c.air=0;return}
  c.y=relative;c.ramp=0;c.air=max(Number.EPSILON,mix(a[28],b[28],k)+lead);
  c.climb=mix(a[16],b[16],k)-gravity*lead;
 }
 // v20 has nitroTier at 33 and a motion row at 34; pre-tier hosts nested
 // the 33-field continuation at 33. Never interpret the numeric tier as a row.
 function postMotionRow(row){
  if(!row||row[2]==null)return null;
  const modern=row[34],legacy=row[33];
  if(Array.isArray(modern)&&modern.length===34)return modern;
  return Array.isArray(legacy)&&legacy.length===33?legacy:null;
 }
 function other(s,c,a,b,k,lead,dt,visibility,stamp,expiry){
  a=a||b;b=b||a;if(!b)return;
  const continuation=postMotionRow(b),post=!!continuation;
  if(post){a=postMotionRow(a)||a;b=continuation}
  if(c.netStamp!=null&&stamp-c.netStamp>expiry){c.netDistance=null;c.netAlpha=0}
  c.netStamp=stamp;
  if(!visibility){c.netAlpha=0;c.netDistance=null;return}
  const L=s.track.L;
  let dist=mix(a[4]*L+a[5],b[4]*L+b[5],k)+(!post&&(b[2]||b[3])?0:lead*b[7]);
  if(Number.isFinite(c.netDistance)&&(b[2]==null||post)&&!b[3]){
   const speed=mix(a[7],b[7],k),next=c.netDistance+speed*dt;
   dist=next+limit((dist-next)*(1-exp(-dt*18)),-max(.5,speed*.8)*dt,max(12,speed*.8)*dt)
  }
  c.netDistance=dist=s.mode===3||post||s.onlinePostFinish?dist:min(L*(s.lapsTarget||1),dist);
  c.netAlpha=c.netAlpha===undefined?visibility:min(visibility,c.netAlpha+dt*6);
  c.raceDistance=b[2]!=null?(s.lapsTarget||1)*L:b[4]*L+b[5];c.lap=b[2]!=null?(s.lapsTarget||1):b[4];
  if(s.mode===3||post||s.onlinePostFinish||(s.lapsTarget||1)>1)dist=s.me.d+mod(dist-s.me.d+L/2,L)-L/2;
  c.d=dist;
  for(const i in fields)c[fields[i]]=mix(a[i],b[i],k);
  c.gear=b[20];c.finish=b[2];c.braking=!!b[17];c.dnf=!!b[3];c.firing=c.turbo>.10;c.nitroTier=c.firing?(b[33]===2||b[33]===3?b[33]:1):0;
  remoteAltitude(s,c,a,b,k,lead);interpolateChassis(c,a,b,k,lead,dt)
 }
 // Use the cadence measured on this transport. Between sparse snapshots,
 // pulling a predicted car toward an old distance makes it move backwards.
 const horizon=()=>limit(2*framePeriod+(latency||0)*.6+100,300,850);
 function sync(s,m,dt,at){
  const c=s.me,L=s.track.L;
  // Modern official finish is handed off by the room status, never snapped
  // onto a frozen legacy row or forced to zero velocity while it arrives.
  if(room.postFinishVersion===1&&m[2]!=null)return;
  const window=horizon();
  if(s.aligned&&m[2]==null&&at-goal.ts>window)return;
  const age=limit((at-room.startAt)*.001-goal.elapsed,0,window*.001);
  const previous=buffer.at(-2),older=previous?.byId.get(identity.id);
  const gap=older?goal.elapsed-previous.elapsed:0;
  const accel=gap>.02&&gap<.65?limit((m[7]-older[7])/gap,-35,30):0;
  const contact=goal.contactVersion===1&&Array.isArray(goal.contacts)?goal.contacts.find(q=>q[0]===identity.id):null;
  const recentContact=contact&&Number.isSafeInteger(contact[1])&&Number.isFinite(contact[2])&&Number.isFinite(contact[3])&&goal.elapsed-contact[3]>=-.02&&goal.elapsed-contact[3]<.65;
  const freshContact=recentContact&&contact[1]!==c.netContactRevision;
  const speed=max(0,m[7]+age*(recentContact?0:accel));
  const target=m[4]*L+m[5]+(m[2]!=null?0:age*(m[7]+speed)*.5);
  const error=target-(s.laps*L+c.d),hard=!s.aligned||m[2]!=null;
  const weight=hard?1:1-exp(-dt*9);
  const correction=hard?error:limit(weight*error,-max(.8,c.v*.60)*dt,max(8,c.v*.75)*dt);
  const oldWorld=s.track.view(c.d,c.x).y+c.y+c.ramp;
  const distance=limit(s.laps*L+c.d+correction,0,s.mode===3||room.postFinishVersion===1?Infinity:L);
  s.laps=s.mode===3||((s.lapsTarget||1)>1)?(s.mode===3?floor(distance/L):min((s.lapsTarget||1)-1,floor(distance/L))):0;c.d=distance-s.laps*L;
  c.raceDistance=m[2]!=null?(s.lapsTarget||1)*L:m[4]*L+m[5];c.lap=m[2]!=null?(s.lapsTarget||1):m[4];
  if(room.nitroVersion===1&&m[19]>=seq-1&&Number.isInteger(m[33]))c.nitroTier=m[33]>=0&&m[33]<=3?m[33]:0;
  if(s.mode===3)s.km=distance/1000;
  if(hard){
   for(const i in fields)c[fields[i]]=m[i];
   c.gear=m[20];c.braking=!!m[17];remoteAltitude(s,c,m,m,1,m[2]!=null?0:age);interpolateChassis(c,m,m,1,0,0);
   s.followX=c.x;s.followH=c.y*.78+c.ramp*.70;s.aligned=true
  }else{
   c.v=mix(c.v,speed,1-exp(-dt*(recentContact?18:5)));
   if(recentContact){
    // Authoritative collision velocity/angle only; position still reconciles
    // through the existing bounded prediction correction (never teleport).
    c.contactYawRate=contact[2];
    if(freshContact){
     c.netContactRevision=contact[1];c.v=m[7];c.lateral=m[22];c.slip=m[9];c.hit=max(c.hit||0,m[27]);
     if(!c.netContactCue||at-c.netContactCue>280){sfx('tap');s.shake=max(s.shake||0,.09);c.netContactCue=at}
    }else{const q=1-exp(-dt*14);c.lateral=mix(c.lateral,m[22],q);c.slip+=ang(m[9]-c.slip)*q;}
   }
   const edge=s.track.width-1.25;
   const lateral=limit(m[6]+m[22]*age,-edge,edge);
   c.x+=limit((lateral-c.x)*weight,-16*dt,16*dt);
   // Reconciliation is horizontal; retain absolute height in flight, update
   // support if grounded. Do not apply stale relative y at a different grade.
   const localRoad=s.track.view(c.d,c.x),support=rampContact(s.track,c.d,c.x).height;
   if(c.air){const relative=oldWorld-localRoad.y;if(relative<=support&&c.climb<=c.v*localRoad.g){c.y=c.air=c.climb=0;c.ramp=support;}else{c.y=relative;c.ramp=0;}}else{c.ramp=support;c.y=0;}
   // Compare heights at the same instant. A grounded snapshot may precede
   // our takeoff. In flight the stored climb is relative to world elevation.
   if(m[28]>0){
    const ground=s.track.view(m[5]).y-s.track.view(c.d).y;
    const height=max(0,m[8]+ground+age*(m[16]-.5*gravity*age));
    if(height>0&&(c.air||height>c.ramp+1.3)){
     if(!c.air){c.y=c.ramp;c.ramp=0;c.air=m[28]+age}
     c.y+=limit((height-c.y)*weight,-3*dt,3*dt);
     c.climb=mix(c.climb,m[16]-gravity*age,weight)
    }
   }
  }
  s.nitro=mix(s.nitro,m[18],weight);s.rank=m[1];c.finish=m[2];s.over=c.finish!=null;
  if(s.over){c.v=0;c.rpm=.112;c.firing=false;c.turbo=0}
 }
 const qmul=(a,b)=>[a[3]*b[0]+a[0]*b[3]+a[1]*b[2]-a[2]*b[1],a[3]*b[1]-a[0]*b[2]+a[1]*b[3]+a[2]*b[0],a[3]*b[2]+a[0]*b[1]-a[1]*b[0]+a[2]*b[3],a[3]*b[3]-a[0]*b[0]-a[1]*b[1]-a[2]*b[2]];
 const qinv=q=>[-q[0],-q[1],-q[2],q[3]],qrot=(q,v)=>qmul(qmul(q,[...v,0]),qinv(q)).slice(0,3),engine=v=>[v[2],v[1],v[0]];
 const sub3=(a,b)=>a.map((x,i)=>x-b[i]),mix3=(a,b,k)=>a.map((x,i)=>mix(x,b[i],k));
 function qslerp(a,b,k){
  let d=a.reduce((n,x,i)=>n+x*b[i],0);if(d<0){b=b.map(x=>-x);d=-d}
  if(d>.9995){const q=mix3(a,b,k),l=hypot(...q)||1;return q.map(x=>x/l)}
  const th=Math.acos(limit(d,-1,1)),s=sin(th);return a.map((x,i)=>(sin((1-k)*th)*x+sin(k*th)*b[i])/s)
 }
 function projectRoad(t,c,x,z){
  const n=t.pts.length,g=floor(c.d/4),start=g-54,end=g+54;
  function scan(lo,hi){let best={error:Infinity,d:c.d,x:c.x};for(let j=lo;j<=hi;j++){
   const i=mod(j,n),a=t.pts[i],b=t.pts[(i+1)%n],dx=b.x-a.x,dz=b.z-a.z,l=dx*dx+dz*dz||1,k=limit(((x-a.x)*dx+(z-a.z)*dz)/l,0,1);
   const ex=x-a.x-dx*k,ez=z-a.z-dz*k,e=ex*ex+ez*ez;
   if(e<best.error){const h=atan2(dx,dz);best={error:e,d:mod((i+k)*4,t.L),x:ex*cos(h)-ez*sin(h)}}
  }return best}
  const best=scan(start,end);return best.error>1200?scan(0,n-1):best
 }
 function applyRigidPose(s,c,a,b,k){
  if(!a||!b||!Array.isArray(a.position)||!Array.isArray(b.wheels)||b.wheels.length!==4)return;
  const position=mix3(a.position,b.position,k),q=qslerp(a.rotation,b.rotation,k),iq=qinv(q),view=engine(position);
  const spec=STUDIO_DATA.cars[c.model.i],height=spec.bounds[1][2]-spec.bounds[0][2],h=limit(height*.63,.72,.96);
  const forward=qrot(q,[1,0,0]),heading=hypot(forward[0],forward[2])>.2?atan2(forward[2],forward[0]):c.phys?.heading??0;
  const center=engine(sub3(position,qrot(q,[0,h,0]))),basis=[engine(qrot(q,[0,0,-1])),engine(qrot(q,[-1,0,0])),engine(qrot(q,[0,1,0]))];
  const wheels=b.wheels.map((w,i)=>{
   const prev=a.wheels[i]||w,p=mix3(prev.position,w.position,k),relative=qrot(iq,sub3(p,position)),rest=spec.wheels[i].center;
   const rot=qslerp(prev.rotation,w.rotation,k),knuckle=qslerp(prev.knuckle||prev.rotation,w.knuckle||w.rotation,k);
   return {center:[-relative[2],-relative[0],relative[1]+h],rest,rotation:qmul(iq,rot),knuckle:qmul(iq,knuckle)}
  });
  c.phys={origin:{x:center[0],y:center[1],z:center[2]},position:{x:view[0],y:view[1],z:view[2]},basis,heading,wheels,contacts:b.contactCount};
  const road=projectRoad(s.track,c,view[0],view[2]);c.d=road.d;c.x=road.x;c.y=max(0,center[1]-s.track.view(c.d,c.x).y);c.ramp=0;c.slip=ang(heading-s.track.view(c.d).h);c.lean=c.pitch=c.heave=0;
  c.v=mix(a.speed,b.speed,k);c.air=b.contactCount===0?.1:0;c.finish=b.finish;c.dnf=b.dnf;c.gear=limit(1+floor(c.v*3.6/c.model.speed*6),1,7);c.rpm=limit(.15+c.v*3.6/c.model.speed,.15,1);
  if(c.i===0){s.rank=b.rank;s.laps=b.lap;s.nitro=limit(b.nitro/100,0,1);s.top=max(s.top,c.v);
   if(s.rigid.lastPosition){const delta=hypot(...sub3(view,s.rigid.lastPosition));if(delta<4)s.km+=delta/1000}s.rigid.lastPosition=view.slice();
  }
 }
 function rigidFrame(s,keys,delta){
  if(!room||!identity)return;
  const at=now(),newest=rigFrames.at(-1);
  s.ping=latency;
  const k=$('modal').hidden&&!document.hidden?keys:{brake:true},axis=round(limit(Number(!!k.right)-Number(!!k.left)+(k.axis||0),-1,1)*100)/100;
  // Brake-to-reverse at low speed, equivalent to the offline test control.
  s.rigid.brakeHold=k.brake&&s.me.v<.45?(s.rigid.brakeHold||0)+delta:!k.brake?0:s.rigid.brakeHold||0;
  if(!k.brake)s.rigid.reverse=false;if(s.rigid.brakeHold>.50)s.rigid.reverse=true;
  const reverse=!!k.reverse||s.rigid.reverse;
  const input={axis,brake:k.brake&&!reverse?1:0,nitro:!!k.nitro,throttle:!k.brake&&(!s.manual||k.throttle)?1:0,drift:!!k.drift,reverse:!!reverse,touchDrive:k.touchDrive===true};
  const sign=JSON.stringify(input),ts=performance.now();
  if(!until&&!s.over&&(!lastSent||ts-lastSend>=(sign===lastSent?100:33))){send({t:'drive',round:s.round,seq:++seq,...input});lastSend=ts;lastSent=sign}
  if(!newest){s.count=max(0,(room.startAt-at)/1000);return}
  const displayAt=at-limit(framePeriod*1.7+(latency||0)*.35,65,220);
  let a=rigFrames[0],b=newest;
  for(const f of rigFrames){if(f.ts<=displayAt)a=f;else{b=f;break}}
  if(b.ts<a.ts)b=a;const blend=b.ts>a.ts?limit((displayAt-a.ts)/(b.ts-a.ts),0,1):1;
  for(const c of s.cars){const x=a.byId.get(c.pid),y=b.byId.get(c.pid);if(x&&y)applyRigidPose(s,c,x,y,blend)}
  const old=s.count;s.count=max(0,mix(a.countdown||0,b.countdown||0,blend));if(ceilSafe(old)>ceilSafe(s.count))sfx(s.count?'tick':'go');
  s.elapsed=max(0,mix(a.elapsed,b.elapsed,blend));s.over=s.me.finish!=null;s.aligned=true;
  const self=newest.byId.get(identity.id);if(self&&Number.isInteger(self.ack))seq=max(seq,self.ack);
  if(!until)note(at-newest.ts>1500?'等待物理伺服器快照…':s.over?'已完賽 · 等待其他車手':'')
 }
 function ceilSafe(v){return Math.ceil(v||0)}
 function classicDriveInput(k,axis=round(limit((+!!k.right)-(+!!k.left)+(k.axis||0),-1,1)*100)/100){
  return {axis,brake:!!k.brake,nitro:!!k.nitro,nitroTier:room?.nitroVersion===1?requestedNitroTier(k):k.nitro?1:0,throttle:!!k.throttle,drift:!!k.drift,touchDrive:k.touchDrive===true}
 }
 // Real press/release edges must survive the 20Hz analog input coalescer.
 // Capability-gated so old rooms receive their existing steady bool protocol.
 function nitroEdge(s,keys){
  if(!room||!identity||room.nitroVersion!==1||s.rigidRemote||s.over||until)return;
  const input=classicDriveInput(keys),sign=JSON.stringify(input);
  if(sign===lastSent)return;send({t:'drive',round:s.round,seq:++seq,...input});lastSend=performance.now();lastSent=sign
 }
 function frame(s,keys,delta){
  if(s.rigidRemote){rigidFrame(s,keys,delta);return}
  if(!room||!identity)return;
  s.onlineContact=room.contactVersion===1;
  const at=now(),dt=min(.12,delta);
  const oldCount=s.count;
  s.count=limit((room.startAt-at)/1000,0,oldCount);
  if(Math.ceil(oldCount)>Math.ceil(s.count))sfx(s.count?'tick':'go');
  s.ping=latency;
  const k=$('modal').hidden&&!document.hidden?keys:{brake:true};
  const axis=round(limit((+!!k.right)-(+!!k.left)+(k.axis||0),-1,1)*100)/100;
  const input=classicDriveInput(k,axis);
  const sign=JSON.stringify(input),ts=performance.now();
  // The authority holds controls for 1350 ms. Refresh steady inputs at 2.5 Hz
  // and coalesce analog changes to at most 20 Hz independently of render FPS.
  if(!s.over&&!until&&(!lastSent||ts-lastSend>=(sign===lastSent?400:50))){
   send({t:'drive',round:s.round,seq:++seq,...input});lastSend=ts;lastSent=sign
  }
  const m=goal?.byId.get(identity.id);
  if(!m&&!s.aligned)return;
  if(!s.count&&!s.over){
   // Match the hub's release of idle or disconnected controls. The car
   // continues to roll and brake during a gap, including while resuming.
   const predicted=!m||until||at-goal.ts>1350?{brake:true}:input;
   const cars=s.cars,rank=s.rank;s.cars=[s.me];s.rank=1;
   accum+=min(dt,max(0,(at-room.startAt)/1000));
   while(accum>=1/120&&!s.over){
    const beforeLap=s.laps;
    step(s,predicted,1/120,name=>{if(name!=='win')sfx(name)});
    if((s.lapsTarget||1)>1&&s.laps===beforeLap&&s.laps+1<s.lapsTarget&&s.me.d>=s.track.L){s.laps++;s.me.d-=s.track.L;s.me.finish=null;s.over=false}

    if(s.me.contactYawRate){s.me.contactYawRate*=exp(-3.5/120*(s.me.hit>0&&s.me.nitroTier>1?1+.16*(s.me.nitroTier-1):1));if(abs(s.me.contactYawRate)<.001)s.me.contactYawRate=0;s.me.slip=limit(s.me.slip+s.me.contactYawRate/120,-1.15,1.15);}
    accum-=1/120;
    // Crossing predicted locally is visual only. Keep motion continuous until
    // the server's immutable finish time arrives. No local result awarded.
    if(s.over&&room.postFinishVersion===1){s.over=false;s.me.finish=null}
   }
   if(s.over){s.over=false;s.me.finish=null;s.me.d=s.track.L;accum=0}
   s.cars=cars;s.rank=rank
  }
  s.elapsed=max(0,(at-room.startAt)/1000);
  if(!m)return;
  if(!until&&!s.onlinePostFinish)sync(s,m,dt,at);
  const renderAt=at-limit(max(65+(latency||0)*.58,framePeriod+25+(latency||0)*.5),70,600);
  let a=buffer[0],b=goal;
  for(const frame of buffer){if(frame.ts<=renderAt)a=frame;else{b=frame;break}}
  // Rivals have no local input stream. Extrapolate briefly, then hide the
  // stale position. A fresh sample places a hidden rival before fading in.
  const expiry=limit(framePeriod*2.5+(latency||0)*.75+240,550,1050);
  if(b.ts-a.ts>expiry)a=b;
  const weight=b.ts>a.ts?limit((renderAt-a.ts)/(b.ts-a.ts),0,1):1;
  const visibility=limit((expiry-(at-goal.ts))/160,0,1);
  const lead=limit((renderAt-b.ts)*.001,0,expiry*.001);
  if(s.onlinePostFinish){
   const self=s.me,finish=self.finish;
   if(postMotionRow(m)){
    // The local car continues from its most recent prediction and follows
    // the newest authoritative continuation, not rivals' delayed view time.
    const prev=buffer.at(-2)?.byId.get(self.pid)||m;
    other(s,self,prev,m,1,limit((at-goal.ts)*.001,0,.24),dt,1,goal.ts,expiry);
   }else if(at-goal.ts<expiry){
    // Old server / status-before-frame: coast visibly across the short gap.
    const distance=max(0,self.v)*dt;self.d+=distance;
    if(Number.isFinite(self.netDistance))self.netDistance+=distance;
    self.spin+=distance/self.model.r;
   }
   self.finish=finish;s.followX=self.x;s.followH=self.y*.78+self.ramp*.70;
  }
  for(const c of s.cars)if(c.i)other(s,c,a.byId.get(c.pid),b.byId.get(c.pid),weight,lead,dt,visibility,goal.ts,expiry);
  if(!until)note(at-goal.ts>1700?'等待連線恢復…':s.over?'已完賽 · 等待其他車手 '+max(0,Math.ceil((room.endAt-at)/1000))+' 秒':'')
 }
 function pause(){
  if(state!=='racing'||!$('modal').hidden)return;
  dialog(room.mode===3?'自由巡航':'多人競速','<p>其他車手仍在行駛。選單開啟時，車輛會自動煞車。</p><div class="actions"><button class="secondary" id="exitNet">離開房間</button><button class="primary" id="backNet">繼續駕駛</button></div>');
  $('exitNet').onclick=leave;$('backNet').onclick=closePanel
 }
 function invite(){const u=new URL(location.href);u.search='';u.hash='';if(local)u.searchParams.set('practice','1');u.searchParams.set('room',room.code);return u.href}
 addEventListener('pagehide',()=>{if(identity){remember();forgetSocket(false)}});
 addEventListener('pageshow',e=>{if(e.persisted&&identity&&!wire)dial()});
 document.addEventListener('intro-end',()=>{
  const code=new URL(location.href).searchParams.get('room')?.toUpperCase();
  if(code&&/^[A-Z0-9]{6}$/.test(code)){
   const url=new URL(location.href);url.searchParams.delete('room');
   try{history.replaceState(null,'',url.href)}catch{}
   lounge.open(code);return
  }
  let last;try{last=JSON.parse(sessionStorage.getItem(sessionKey()))}catch{}
  if(last?.token&&Date.now()-last.at<30000&&performance.getEntriesByType('navigation')[0]?.type==='reload'){
   identity=last;until=last.at+30000;lounge.busy('正在返回房間…');dial()
  }
 },{once:true});
 function playerList(s){
  if(!room||!identity||room.round!==s?.round)return [];
  // Use the newest authoritative pose/legacy frame, never interpolated telemetry
  // or locally predicted crossings. Room statuses are the fallback before a frame.
  const frame=s.rigidRemote?rigFrames.at(-1):goal;
  const fresh=frame?.round===room.round&&room.phase==='race';
  return room.players.map(p=>{
   const v=fresh?frame.byId?.get(p.id):null;
   const rank=p.dnf?null:(v?(s.rigidRemote?v.rank:v[1]):p.rank);
   const finish=p.finish!=null?p.finish:v?(s.rigidRemote?v.finish:v[2]):null;
   return {slot:p.slot,model:p.livery?.model,plate:p.livery?.plate,self:p.id===identity.id,
    pingMs:p.online&&!(p.id===identity.id&&until)&&!local&&Number.isInteger(p.pingMs)&&p.pingMs>=0&&p.pingMs<=10000&&Number.isFinite(p.pingAt)&&p.pingAt>0&&Date.now()+offset-p.pingAt<=12000&&Date.now()+offset-p.pingAt>=-1500?p.pingMs:null,rank,finish,dnf:p.dnf||!!(v&&(s.rigidRemote?v.dnf:v[3])),online:!!p.online&&!(p.id===identity.id&&until)};
  })
 }
 return {availability,serverNow:now,playerList,get local(){return local},canSwitch:testAccess&&!!endpoint,switchMode,connect,leave,invite,frame,nitroEdge,pause,ready:ready=>send({t:'ready',ready}),environment:environmentOptions=>send({t:'environment',environmentOptions}),start:()=>send({t:'start'}),rematch:()=>send({t:'rematch'})}
})();
