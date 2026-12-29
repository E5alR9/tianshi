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
 const endpoint=window.TIANSHI_SERVER||'';
 let local=!endpoint||new URL(location.href).searchParams.get('practice')==='1';
 const messages={NO_ROOM:'找不到這個房號，請確認房號和房主是否在線。',FULL:'房間或伺服器已滿。',WAIT:'還有車手沒準備好。',HOST:'只有房主能開始比賽。',EXPIRED:'連線保留時間已過，請重新加入。',STARTED:'這場比賽已經開始，請等下一場。',SLOW:'傳送過於頻繁，請稍後重試。',LOOK:'請先確認車牌和車色。',PROTOCOL:'遊戲版本不同，請更新網頁。'};
 const sessionKey=()=>'tianshi.room.4.'+(local?'practice':endpoint);
 let wire,identity,room,handshake,alive=0,attempt=0,until=0,timer,retry,handTimer;
 let offset=0,latency=null,seq=0,lastSend=0,buffer=[],lastMsg='',lastSent='',timings=[],accum=0,goal=null;
 let framePeriod=50;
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
  if(quit)send({t:'leave'});
  const old=wire;wire=null;old?.close()
 }
 function leave(){
  forgetSocket(true);identity=room=handshake=goal=null;until=attempt=0;buffer=[];remember();note('');
  if(sim?.online)garage();else closePanel()
 }
 function fail(msg,retryConnection=false){
  const options=retryConnection&&handshake;
  leave();lounge.error(msg,options?()=>connect(options):null)
 }
 function switchMode(){
  if(!endpoint)return;
  leave();local=!local;
  const url=new URL(location.href);
  url.searchParams.delete('room');
  if(local)url.searchParams.set('practice','1');else url.searchParams.delete('practice');
  history.replaceState(null,'',url);
  lounge.open()
 }
 function practice(){
  const worker=new SharedWorker('practice-worker.js?v=7392b4b4180e90b5','tianshi-v4-7392b4b4180e90b5'),port=worker.port;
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
  const keys=data.kind==='join'||data.kind==='resume'?['kind','code']:['kind','mode','track'];
  for(const k of keys)if(data[k]!==undefined)u.searchParams.set(k,data[k]);
  return new WebSocket(u)
 }
 function lost(code){
  forgetSocket(false);
  if(code===4100)return fail('目前瀏覽器無法開啟同機練習，請使用支援共享背景程式的瀏覽器。');
  if(code===4003)return fail('這個車手已從其他分頁重新連線。');
  if(code===4004||code===4005||code===1013)return fail(messages[code===4004?'EXPIRED':'FULL']);
  if(!identity)return fail(local?'同機練習無法啟動，請重新整理網頁。':'無法連上賽道伺服器，請稍後再試。',true);
  if(!until)until=Date.now()+30000;
  if(Date.now()>=until)return fail(messages.EXPIRED);
  if(sim?.online&&state==='racing')note('連線中斷，正在重連…');
  else lounge.busy('正在重新連線…');
  const delay=min(3000,350*2**attempt++)*(.8+Math.random()*.4);
  retry=setTimeout(dial,min(delay,max(0,until-Date.now())))
 }
 function dial(){
  forgetSocket(false);
  if(!identity||!sim?.online){buffer=[];goal=null;framePeriod=50}
  if(until&&Date.now()>=until)return fail(messages.EXPIRED);
  const hello=identity?{kind:'resume',token:identity.token,code:identity.code}:handshake;
  let w;
  try{w=wire=socket(hello)}catch{return lost(local?4100:0)}
  handTimer=setTimeout(()=>{if(wire===w)lost(0)},until?min(7000,max(1,until-Date.now())):7000);
  w.onopen=()=>{
   if(w!==wire)return;
   send({...hello,t:'hello'});alive=Date.now();send({t:'ping',at:alive});
   timer=setInterval(()=>{
    if(Date.now()-alive>9500)return lost(0);
    send({t:'ping',at:Date.now()});remember()
   },2500)
  };
  w.onmessage=e=>{
   if(w!==wire)return;
   let data;try{data=JSON.parse(e.data)}catch{return fail(messages.PROTOCOL)}
   alive=Date.now();receive(data)
  };
  w.onclose=e=>{if(wire===w)lost(e.code)}
 }
 function connect(options){
  if(state!=='garage')return;
  enableSound();until=attempt=0;identity=room=null;timings=[];latency=null;
  handshake={...options,livery:livery(carlist[pref.car],paint[pref.car],pref.plate),manual:!pref.auto};
  lounge.busy(options.kind==='join'?'加入房間中…':options.kind==='match'?'尋找車手…':'建立房間中…');
  dial()
 }
 function receive(d){
  if(d.t==='error')return (d.fatal?fail:toast)(messages[d.error]||'連線失敗，請重新進入。');
  if(d.t==='welcome'){
   clearTimeout(handTimer);
   identity={id:d.id,code:d.code,token:d.token};remember();until=attempt=0;note('');
   offset=d.ts-Date.now();timings=[];lastSent='';return
  }
  if(d.t==='pong'){
   const rtt=Date.now()-d.at;
   if(rtt<0||rtt>3000)return;
   latency=round(rtt);timings.push({rtt,delta:d.ts-d.at-rtt/2});
   if(timings.length>6)timings.shift();
   offset=timings.reduce((a,b)=>a.rtt<b.rtt?a:b).delta;return
  }
  if(!identity)return;
  if(d.t==='room'){
   const id=identity.id,me=d.players.find(p=>p.id===id);
   if(!me)return fail(messages.EXPIRED);
   room=d;
   if(d.phase==='lobby'){
    if(sim?.online)garage();
    lounge.room(d,id)
   }else if(d.phase==='race'){
    if(!sim?.online||sim.round!==d.round)enter(d,me);
    else{
     sim.cars=sim.cars.filter(c=>d.players.some(p=>p.id===c.pid));
     sim.cars.forEach((c,i)=>{let p=d.players.find(p=>p.id===c.pid);c.i=i;c.offline=!p.online;c.dnf=p.dnf})
    }
   }else if(d.phase==='results'){
    if(sim?.online&&state==='racing'){
     if(me.finish!=null&&!local){
      pref.total++;if(me.rank===1)pref.wins++;
      pref.bests[d.track]=min(pref.bests[d.track]??Infinity,me.finish);
      pref.top=max(pref.top,round(sim.top*3.6));pref.jumps+=sim.jumps;persist()
     }
     state='finish';radio.dim();soundFrame();clearKeys();sfx(me.finish?'win':'tap')
    }
    note('');lounge.results(d,id)
   }
  }
  if(d.t==='frame'&&sim?.online&&d.round===sim.round&&state==='racing'){
   if(goal){
    if(d.ts<=goal.ts)return;
    const gap=limit(d.ts-goal.ts,16,650);
    framePeriod=mix(framePeriod,gap,gap>framePeriod?.38:.16)
   }
   d.byId=new Map(d.cars.map(v=>[v[0],v]));room.endAt=d.endAt;
   buffer.push(d);if(buffer.length>8)buffer.shift();goal=d
  }
 }
 function enter(d,me){
  const t=tracks[d.track],n=d.players.length;
  const spawn=p=>newRace(carlist[p.livery.model],t,d.mode===3?3:1,1,undefined,p.livery);
  const s=spawn(me);s.mode=d.mode;s.online=true;s.local=local;s.round=d.round;s.manual=me.manual;
  s.cars=[me,...d.players.filter(p=>p!==me)].map((p,i)=>{
   const c=i?spawn(p).me:s.me;
   c.i=i;c.pid=p.id;c.offline=!p.online;c.dnf=p.dnf;c.x=(p.slot-(n-1)/2)*min(3.82,15.5/(n-1));return c
  });
  s.followX=s.me.x;s.count=limit((d.startAt-now())*.001,0,3);s.rank=me.rank;
  seq=lastSend=accum=0;lastSent='';buffer=[];goal=null;
  startRace(s)
 }
 const fields={6:'x',7:'v',8:'y',9:'slip',10:'rack',11:'lean',12:'ramp',13:'turbo',14:'drift',15:'heave',16:'climb',21:'burst',22:'lateral',23:'steering',24:'sliding',25:'rpm',26:'shift',27:'hit',28:'air'};
 function other(s,c,a,b,k,lead,dt,visibility,stamp,expiry){
  a=a||b;b=b||a;if(!b)return;
  if(c.netStamp!=null&&stamp-c.netStamp>expiry){c.netDistance=null;c.netAlpha=0}
  c.netStamp=stamp;
  if(!visibility){c.netAlpha=0;c.netDistance=null;return}
  const L=s.track.L;
  let dist=mix(a[4]*L+a[5],b[4]*L+b[5],k)+(b[2]||b[3]?0:lead*b[7]);
  if(Number.isFinite(c.netDistance)&&b[2]==null&&!b[3]){
   const speed=mix(a[7],b[7],k),next=c.netDistance+speed*dt;
   dist=next+limit((dist-next)*(1-exp(-dt*18)),-max(.5,speed*.8)*dt,max(12,speed*.8)*dt)
  }
  c.netDistance=dist=s.mode===3?dist:min(L,dist);
  c.netAlpha=c.netAlpha===undefined?visibility:min(visibility,c.netAlpha+dt*6);
  if(s.mode===3)dist=s.me.d+mod(dist-s.me.d+L/2,L)-L/2;
  c.d=dist;
  for(const i in fields)c[fields[i]]=mix(a[i],b[i],k);
  c.gear=b[20];c.finish=b[2];c.braking=!!b[17];c.dnf=!!b[3];c.firing=c.turbo>.10;
  interpolateChassis(c,a,b,k,lead,dt)
 }
 // Use the cadence measured on this transport. Between sparse snapshots,
 // pulling a predicted car toward an old distance makes it move backwards.
 const horizon=()=>limit(2*framePeriod+(latency||0)*.6+100,300,850);
 function sync(s,m,dt,at){
  const c=s.me,L=s.track.L;
  const window=horizon();
  if(s.aligned&&m[2]==null&&at-goal.ts>window)return;
  const age=limit((at-room.startAt)*.001-goal.elapsed,0,window*.001);
  const previous=buffer.at(-2),older=previous?.byId.get(identity.id);
  const gap=older?goal.elapsed-previous.elapsed:0;
  const accel=gap>.02&&gap<.65?limit((m[7]-older[7])/gap,-35,30):0;
  const speed=max(0,m[7]+age*accel);
  const target=m[4]*L+m[5]+(m[2]!=null?0:age*(m[7]+speed)*.5);
  const error=target-(s.laps*L+c.d),hard=!s.aligned||m[2]!=null;
  const weight=hard?1:1-exp(-dt*9);
  const correction=hard?error:limit(weight*error,-max(.8,c.v*.60)*dt,max(8,c.v*.75)*dt);
  const distance=limit(s.laps*L+c.d+correction,0,s.mode===3?Infinity:L);
  s.laps=s.mode===3?floor(distance/L):0;c.d=distance-s.laps*L;
  if(s.mode===3)s.km=distance/1000;
  if(hard){
   for(const i in fields)c[fields[i]]=m[i];
   c.gear=m[20];c.braking=!!m[17];interpolateChassis(c,m,m,1,0,0);
   s.followX=c.x;s.followH=c.y*.78+c.ramp*.70;s.aligned=true
  }else{
   c.v=mix(c.v,speed,1-exp(-dt*5));
   const edge=s.track.width-1.25;
   const lateral=limit(m[6]+m[22]*age,-edge,edge);
   c.x+=limit((lateral-c.x)*weight,-16*dt,16*dt);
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
 function frame(s,keys,delta){
  if(!room||!identity)return;
  const at=now(),dt=min(.12,delta);
  const oldCount=s.count;
  s.count=limit((room.startAt-at)/1000,0,oldCount);
  if(Math.ceil(oldCount)>Math.ceil(s.count))sfx(s.count?'tick':'go');
  s.ping=latency;
  const k=$('modal').hidden&&!document.hidden?keys:{brake:true};
  const axis=round(limit((+!!k.right)-(+!!k.left)+(k.axis||0),-1,1)*100)/100;
  const input={axis,brake:!!k.brake,nitro:!!k.nitro,throttle:!!k.throttle,drift:!!k.drift};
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
   while(accum>=1/120&&!s.over){step(s,predicted,1/120,name=>{if(name!=='win')sfx(name)});accum-=1/120}
   // Hold the finish line while waiting for the official crossing.
   if(s.over){s.over=false;s.me.finish=null;s.me.d=s.track.L;accum=0}
   s.cars=cars;s.rank=rank
  }
  s.elapsed=max(0,(at-room.startAt)/1000);
  if(!m)return;
  if(!until)sync(s,m,dt,at);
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
 return {get local(){return local},canSwitch:!!endpoint,switchMode,connect,leave,invite,frame,pause,ready:ready=>send({t:'ready',ready}),start:()=>send({t:'start'}),rematch:()=>send({t:'rematch'})}
})();
