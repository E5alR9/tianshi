"use strict";
const $=id=>document.getElementById(id);
const icons={
 throttle:'<path d="M6 20V4h12v16zM10 7v10m4-10v10"/>',
 brake:'<path d="M4 6h16v12H4zM8 9v6m4-6v6m4-6v6"/>',
 sound:'<path d="M11 4 5.6 9H2v6h3.6l5.4 5zM15 8a5.7 5.7 0 0 1 0 8m3-11a9.4 9.4 0 0 1 0 14"/>',
 quiet:'<path d="M11 4 5.6 9H2v6h3.6l5.4 5zM16 9l6 6m0-6-6 6"/>',
 full:'<path d="M3 9V4h6m6 0h6v5m0 6v5h-6m-6 0H3v-5"/>',
 cup:'<path d="M6 3h12v6a6 6 0 0 1-12 0zM6 5H2q0 7 5.5 7M18 5h4q0 7-5.5 7M12 15v4m-5 2h10m-8 0 1-2h4l1 2"/>',
 option:'<path d="M10 2h4l.7 2.6L17 6l2.6-.7 2 3.5-1.9 1.9v2.6l1.9 1.9-2 3.5L17 18l-2.3 1.4L14 22h-4l-.7-2.6L7 18l-2.6.7-2-3.5 1.9-1.9v-2.6L2.4 8.8l2-3.5L7 6l2.3-1.4z"/><circle cx="12" cy="12" r="3.3"/>',
 recover:'<path d="M3 12a9 9 0 1 1 3 6.8M3 12V5m0 7h7"/><path d="M10 9h6m-6 4h6"/>',
 camera:'<path d="M3 6h4l2-3h6l2 3h4v14H3z"/><circle cx="12" cy="13" r="4"/>',
 pause:'<path d="M6 4h4v16H6zm8 0h4v16h-4z" fill="currentColor" stroke="none"/>',
 close:'<path d="m5 5 14 14M5 19 19 5"/>',
 turn:'<path d="M7 5C1 6-1 11 5 13s15 2 17-2-1-5-5-6"/><path d="m4 10 2 4-4 1"/><path d="M11 3h2v7h-2z"/>',
 edit:'<path d="M3 6h7m4 0h7M3 18h3m4 0h11M3 12h12m4 0h2"/><circle cx="12" cy="6" r="2"/><circle cx="17" cy="12" r="2"/><circle cx="8" cy="18" r="2"/>',
 car:'<path d="m2 11 3-6h14l3 6v7H2zM3 11h18M5 14h3m8 0h3M4 18v2m16-2v2"/>',
 flag:'<path d="M4 21V3h16v12H4"/><path fill="currentColor" stroke="none" d="M4 3h4v4H4zm8 0h4v4h-4zM8 7h4v4H8zm8 0h4v4h-4zM4 11h4v4H4zm8 0h4v4h-4z"/>',
 nitro:'<path d="m14 2-10 12h7l-1 8 10-13h-7z" fill="currentColor"/>',
 drift:'<path d="M4 21q-3-4 1-6m6 7q-2-3 1-5M10 4l6-1 4 4 2 7-10 3-4-6zm0 6 10-3m-7 6h1m4-2h1"/>',
 left:'<path d="M18 4 8 12l10 8" stroke-width="3.4"/>',right:'<path d="m6 4 10 8-10 8" stroke-width="3.4"/>'
};
function svg(key){return '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round">'+icons[key]+'</svg>'}
for(let [id,n] of Object.entries({trophy:'cup',settings:'option',full:'full',music:'sound',deckicon:'car',flag:'flag',change:'edit',camera:'camera',recover:'recover',pause:'pause',boostIcon:'nitro'}))I18N.assign($(id),"innerHTML",svg(n));
const saveKey='tianshi-test.v1',backupKey='tianshi-test.v1.backup',saveFileLimit=64*1024;
const CUSTOM_RIM_IDS=new Set([0,1,2,3,4,5,6,7,8,9,10,13,16,17,19,20,21,22,23]);
function customRimSupported(id){return CUSTOM_RIM_IDS.has(id)}
function sanitizeRims(value,models){return models.map((c,i)=>customRimSupported(c.i??i)&&Array.isArray(value)&&Number.isInteger(value[i])&&value[i]>=0&&value[i]<=((c.i??i)===0?7:3)?value[i]:0)}
function sanitizeCarPlates(value,selected=0,legacy=''){
 const saved=Array.isArray(value)?value:[];
 const result=carlist.map((_,id)=>cleanPlate(saved[id])||null);
 if(carlist[selected]&&!result[selected])result[selected]=cleanPlate(legacy)||null;
 const used=new Set(result.filter(Boolean));
 for(const car of carlist){const id=car.i;if(result[id])continue;
  const number=String(id+1).padStart(2,'0');let plate='TS-'+number;
  // A migrated/custom plate may already equal someone's default. Do not rewrite
  // the owner-chosen label or any already stored other car; only fill blank rows.
  for(let suffix=0;used.has(plate);suffix++)plate='C'+(id+1).toString(36).toUpperCase()+'-'+suffix.toString(36).toUpperCase();
  result[id]=plate;used.add(plate);
 }
 return result
}
const QUICK_CAR_SLOTS=5;
function sanitizeQuickCars(value,selected=0){
 const seen=new Set();
 const list=Array.isArray(value)?value:[Number.isInteger(selected)&&carlist[selected]?selected:0];
 return Array.from({length:QUICK_CAR_SLOTS},(_,i)=>{
  const id=list[i];if(!Number.isInteger(id)||id<0||!carlist[id]||seen.has(id))return null;
  seen.add(id);return id
 })
}
const TOUCH_LAYOUT_ACTIONS=['left','right','brake','throttle','drift','nitro'];
function sanitizeTouchLayouts(value){
 const out={};if(!value||typeof value!=='object'||Array.isArray(value))return out;
 for(const mode of ['0','1','2'])for(const orientation of ['landscape','portrait']){
  const input=value[mode]?.[orientation];if(!input||typeof input!=='object')continue;const config={};
  for(const a of TOUCH_LAYOUT_ACTIONS){const v=input[a];if(v&&[v.x,v.y,v.size].every(Number.isFinite)&&v.x>=0&&v.x<=1&&v.y>=0&&v.y<=1&&v.size>=.085&&v.size<=.27)config[a]={x:v.x,y:v.y,size:v.size}}
  if(Object.keys(config).length){out[mode]??={};out[mode][orientation]=config}
 }return out
}
// Per-car visual-only finish. Default zero retains exact authored material.
const sanitizePaintFinishes=value=>carlist.map((_,i)=>Number.isInteger(value?.[i])&&value[i]>=0&&value[i]<=3?value[i]:0);
let paintFinishPreview=null;
const saveDefaults=()=>({car:0,track:0,level:1,aiMixed:true,mode:0,lapsTarget:1,camera:0,sound:true,quality:1,bests:{},total:0,wins:0,crowns:0,jumps:0,top:0,savedCup:null,help:false,auto:true,touchMode:1,tiltSensitivity:1,rigidTest:true,rayTrace:false,rims:[],nitroUpgrades:[],touchLayouts:{},quickCars:null,carPlates:null,paintFinishes:[]});
// Portable saves use the game's original JSON shape. Only these fields cross
// the file boundary. Session storage and the local music library stay separate.
function readPortableSave(raw){
 const requireValue=ok=>{if(!ok)throw Error('invalid save')};
 const fields=(obj,allowed)=>requireValue(obj!==null&&typeof obj==='object'&&!Array.isArray(obj)&&Object.keys(obj).every(k=>allowed.includes(k)));
 const number=(n,hi,whole=false)=>{requireValue(Number.isFinite(n)&&n>=0&&n<=hi&&(!whole||Number.isInteger(n)));return n};
 const lastCar=carlist.length-1,lastTrack=tracks.length-1;
 const card=id=>number(id,lastCar,true);
 requireValue(typeof raw==='string'&&raw.length<=saveFileLimit);
 const file=JSON.parse(raw),save=saveDefaults();
 fields(file,[...Object.keys(save),'plate','paint','fps','bgm','vol']);
 requireValue(Object.hasOwn(file,'car'));
 const ranges={car:lastCar,track:lastTrack,level:2,mode:3,camera:2,quality:4,touchMode:2,tiltSensitivity:2,
  total:1e9,wins:1e9,crowns:1e9,jumps:1e9,top:10000};
 for(const [key,hi] of Object.entries(ranges)){
  if(Object.hasOwn(file,key))save[key]=number(file[key],hi,true)
 }
 if(Object.hasOwn(file,'lapsTarget')){requireValue(LAP_OPTIONS.includes(file.lapsTarget));save.lapsTarget=file.lapsTarget}
 for(const key of ['sound','auto','help','fps','bgm','rigidTest','rayTrace','aiMixed']){
  if(Object.hasOwn(file,key)){requireValue(typeof file[key]==='boolean');save[key]=file[key]}
 }
 save.bgm??=true;save.vol=Object.hasOwn(file,'vol')?number(file.vol,1):.48;
 if(Object.hasOwn(file,'plate')){
  requireValue(typeof file.plate==='string'&&file.plate.length<=8&&cleanPlate(file.plate));
  save.plate=cleanPlate(file.plate)
 }else save.plate=rollPlate();
 if(Object.hasOwn(file,'carPlates'))requireValue(Array.isArray(file.carPlates)&&file.carPlates.length<=carlist.length&&file.carPlates.every(v=>v===null||typeof v==='string'&&v.length<=8&&!!cleanPlate(v)));
 save.carPlates=sanitizeCarPlates(file.carPlates,save.car,save.plate);
 save.plate=save.carPlates[save.car];
 if(Object.hasOwn(file,'paint'))requireValue(Array.isArray(file.paint)&&file.paint.length<=carlist.length);
 if(Object.hasOwn(file,'paintFinishes'))requireValue(Array.isArray(file.paintFinishes)&&file.paintFinishes.length<=carlist.length&&file.paintFinishes.every(x=>Number.isInteger(x)&&x>=0&&x<=3));
 save.paintFinishes=sanitizePaintFinishes(file.paintFinishes);
 if(Object.hasOwn(file,'rims'))requireValue(Array.isArray(file.rims)&&file.rims.length<=carlist.length&&file.rims.every((x,i)=>Number.isInteger(x)&&x>=0&&x<=(i===0?7:3)));
 save.rims=sanitizeRims(file.rims,carlist);
 if(Object.hasOwn(file,'nitroUpgrades'))requireValue(Array.isArray(file.nitroUpgrades)&&file.nitroUpgrades.length<=carlist.length&&file.nitroUpgrades.every(x=>nitroUpgradeLevel(x)===x));
 save.nitroUpgrades=carlist.map((_,i)=>nitroUpgradeLevel(file.nitroUpgrades?.[i]));
 save.touchLayouts=sanitizeTouchLayouts(file.touchLayouts);if(Object.hasOwn(file,'touchLayouts'))requireValue(file.touchLayouts&&typeof file.touchLayouts==='object'&&!Array.isArray(file.touchLayouts));
 // Omitted field migrates legacy saves without changing the selected car.
 if(Object.hasOwn(file,'quickCars')){
  requireValue(Array.isArray(file.quickCars)&&file.quickCars.length<=QUICK_CAR_SLOTS);
  const ids=file.quickCars.filter(x=>x!==null);
  requireValue(ids.every(id=>Number.isInteger(id)&&id>=0&&id<=lastCar&&!!carlist[id])&&new Set(ids).size===ids.length);
 }
 save.quickCars=sanitizeQuickCars(file.quickCars,save.car);
 save.paint=carlist.map((car,i)=>{
  if(i>=(file.paint?.length||0))return car.color.toUpperCase();
  const color=file.paint[i];
  if(typeof color==='number')return carlist[card(color)].color.toUpperCase();
  requireValue(typeof color==='string'&&color.length===7&&/^#[0-9a-f]{6}$/i.test(color));
  return color.toUpperCase()
 });
 if(Object.hasOwn(file,'bests')){
  fields(file.bests,tracks.map((_,i)=>String(i)));
  for(const [i,time] of Object.entries(file.bests))save.bests[i]=number(time,1e8)
 }
 if(Object.hasOwn(file,'savedCup')&&file.savedCup!==null){
  const cup=file.savedCup;
  fields(cup,['round','car','level','roster','drivers','lineup','lapsTarget']);
  if(Object.hasOwn(cup,'lapsTarget'))requireValue(LAP_OPTIONS.includes(cup.lapsTarget));
  const car=card(cup.car),round=number(cup.round,lastTrack,true),level=number(cup.level,2,true);
  let roster=cup.roster;
  if(!Object.hasOwn(cup,'roster')&&car<5)roster=[car,...[0,1,2,3,4].filter(id=>id!==car)];
  requireValue(Array.isArray(roster)&&[5,OFFLINE_AI_OPPONENTS+1].includes(roster.length)&&roster[0]===car&&new Set(roster).size===roster.length);
  roster=roster.map(card);
  requireValue(Array.isArray(cup.drivers)&&cup.drivers.length<=carlist.length&&roster.every(id=>id<cup.drivers.length));
  const drivers=carlist.map((_,i)=>{
   if(i>=cup.drivers.length)return {pts:0,time:0};
   const driver=cup.drivers[i];fields(driver,['pts','time','dnf']);
   return {pts:number(driver.pts,30,true),time:number(driver.time,3e8),...(Object.hasOwn(driver,'dnf')?{dnf:number(driver.dnf,3,true)}:{})}
  });
  const lineup=cup.lineup===undefined?null:validRaceLineup(cup.lineup,carlist[car],roster);
  requireValue(cup.lineup===undefined||lineup!==null);
  save.savedCup={car,round,level,roster,drivers,lapsTarget:validLapCount(cup.lapsTarget),...(lineup?{lineup}:{})}
 }
 return save
}
function replacePortableSave(storage,current,next){
 const previous=storage.getItem(backupKey);
 storage.setItem(backupKey,current);
 try{storage.setItem(saveKey,next)}catch(error){
  if(previous===null)storage.removeItem(backupKey);else storage.setItem(backupKey,previous);
  throw error
 }
}
const getSave=()=>{try{return JSON.parse(localStorage.getItem(saveKey))||{}}catch{return {}}};
// pref.track is the legacy three-course selector, never a physical route ID.
const legacyTrackIndex=value=>Number.isInteger(value)&&tracks[value]?value:0;
// Keep historical defaults for existing or imported profiles, but initialize a
// brand-new desktop profile for keyboard/manual driving, not phone tilt.
const deviceDefaults=()=>{const touchDevice=navigator.maxTouchPoints>0&&matchMedia('(pointer:coarse)').matches;return touchDevice?{}:{auto:false,touchMode:2}};
let newProfile=false;try{newProfile=localStorage.getItem(saveKey)===null}catch{}
let pref=Object.assign(saveDefaults(),newProfile?deviceDefaults():{},getSave());
pref.paintFinishes=sanitizePaintFinishes(pref.paintFinishes);pref.track=legacyTrackIndex(pref.track);pref.lapsTarget=validLapCount(pref.lapsTarget);
if(!Number.isInteger(pref.car)||!carlist[pref.car])pref.car=0;
pref.quickCars=sanitizeQuickCars(pref.quickCars,pref.car);
if(!Number.isInteger(pref.quality)||pref.quality<0||pref.quality>4)pref.quality=1;
pref.rayTrace=pref.rayTrace===true;pref.aiMixed=pref.aiMixed!==false;pref.rims=sanitizeRims(pref.rims,carlist);pref.nitroUpgrades=carlist.map((_,i)=>nitroUpgradeLevel(pref.nitroUpgrades?.[i]));pref.touchLayouts=sanitizeTouchLayouts(pref.touchLayouts);
 var rimUI;
if(!Number.isInteger(pref.touchMode)||pref.touchMode<0||pref.touchMode>2)pref.touchMode=1;
if(!Number.isInteger(pref.tiltSensitivity)||pref.tiltSensitivity<0||pref.tiltSensitivity>2)pref.tiltSensitivity=1;
pref.plate=cleanPlate(pref.plate)||rollPlate();
pref.carPlates=sanitizeCarPlates(pref.carPlates,pref.car,pref.plate);pref.plate=pref.carPlates[pref.car];
paint=carlist.map(({i})=>{
 const saved=pref.paint?.[i];
 if(typeof saved==='string'&&/^#[0-9a-f]{6}$/i.test(saved))return saved.toUpperCase();
 return carlist[Number.isInteger(saved)&&carlist[saved]?saved:i].color.toUpperCase()
});
// Original five-car saves stored results by model ID but no starting order.
if(pref.savedCup){
 const saved=pref.savedCup;saved.lapsTarget=validLapCount(saved.lapsTarget);
 if(!saved.roster)saved.roster=[saved.car,...[0,1,2,3,4].filter(id=>id!==saved.car)];
 saved.drivers=carlist.map(({i})=>saved.drivers[i]||{pts:0,time:0});
  if(saved.lineup){const lineup=validRaceLineup(saved.lineup,carlist[saved.car],saved.roster);if(lineup)saved.lineup=lineup;else delete saved.lineup}
}
let touchLane=0,tiltBase=null,tiltRaw=null,tiltAxis=0,tiltTarget=0,tiltDelta=0,tiltAngle=null,tiltStamp=-Infinity,tiltFilterStamp=-Infinity,touchActive=navigator.maxTouchPoints>0||matchMedia('(pointer:coarse),(any-pointer:coarse)').matches;
const touchGestures=new Map();
let sim=null,state='garage',keys={},pressed={},cup=null,passId=0,audioCtx,master,motor,filter,revs,buzz,whine,rush,airVol,toastId=0,last=0,elapsed=0;
function persist(){try{if($('paintBooth').hidden)pref.paint=paint.slice();localStorage.setItem(saveKey,JSON.stringify(pref))}catch{}}
function toast(s){I18N.assign($('toast'),"textContent",s);$('toast').className='show';clearTimeout(toastId);toastId=setTimeout(()=>$('toast').className='',2100)}
function enableSound(){
 if(!pref.sound)return;
 try{
  if(!audioCtx){
   let a=audioCtx=new(window.AudioContext||window.webkitAudioContext)();
   master=a.createGain();master.gain.value=.26;master.connect(a.destination);
   motor=a.createGain();motor.gain.value=0;motor.connect(master);
   filter=a.createBiquadFilter();filter.type='lowpass';filter.frequency.value=380;filter.connect(motor);
   revs=['sawtooth','triangle','sawtooth'].map(type=>{let o=a.createOscillator();o.type=type;o.connect(filter);o.start();return o});
   let buffer=a.createBuffer(1,a.sampleRate*2,a.sampleRate),d=buffer.getChannelData(0);for(let i=0;i<d.length;i++)d[i]=Math.random()*2-1;
   rush=a.createBufferSource();rush.buffer=buffer;rush.loop=true;whine=a.createBiquadFilter();whine.type='bandpass';airVol=a.createGain();airVol.gain.value=0;rush.connect(whine);whine.connect(airVol);airVol.connect(master);rush.start()
  }
  audioCtx.resume().catch(()=>{});master.gain.value=.26;
 }catch{}
}
function sfx(type){
 if(!audioCtx||!pref.sound)return;
 let a=audioCtx,o=a.createOscillator(),g=a.createGain(),t=a.currentTime;
 const [start,end,dur,gain,wave]=({gear:[111,46,.084,.112,'triangle'],tap:[92,38,.13,.34],tick:[690,612,.12,.4],go:[1450,1270,.32,.43],jet:[158,829,.45,.2],crash:[140,27,.25,.53,'sawtooth'],land:[98,34,.22,.47],pickup:[580,1430,.19,.22],win:[323,1280,.93,.27],click:[460,302,.061,.21]})[type]||[170,76,.15,.19];
 o.type=wave||'sine';o.frequency.value=start;o.frequency.exponentialRampToValueAtTime(end,t+dur);g.gain.setValueAtTime(gain,t);g.gain.exponentialRampToValueAtTime(.0001,t+dur);
 o.connect(g);g.connect(master);o.start();o.stop(t+dur)
}
function soundFrame(){
 if(!audioCtx)return;
 let t=audioCtx.currentTime,c=sim?.me,live=state==='racing'&&pref.sound;
 if(!live){motor.gain.setTargetAtTime(0,t,.035);airVol.gain.setTargetAtTime(0,t,.035);return}
 let v=c.v,gear=c.gear,rpm=c.rpm,base=(28+rpm*85+sin(t*52)*.51)*c.model.pitch;
 let tunnel=isTunnel(sim.track,c.d),load=(c.braking?.26:c.shift>.04?.48:sim.manual&&!keys.throttle&&!c.firing?.45:1);
 filter.Q.setTargetAtTime(tunnel?3:.74,t,.12);
 for(let i=0;i<3;i++)revs[i].frequency.setTargetAtTime(base*[1,2.006,2.998][i],t,.035);
 motor.gain.setTargetAtTime((.058+min(.067,v/1200))*load*(tunnel?1.33:1),t,.03);filter.frequency.setTargetAtTime(121+v*2.8+rpm*319,t,.037);
 whine.frequency.setTargetAtTime(c.drift?2130:475+v*4+c.turbo*1430,t,.02);whine.Q.value=c.drift?4.6:.82;airVol.gain.setTargetAtTime(.002+v*.00176+c.turbo*.32+(c.drift?.5:0),t,.035);
}
function setSound(){
 I18N.assign($('music'),"innerHTML",svg(pref.sound?'sound':'quiet'));
 $('music').setAttribute('aria-pressed',String(pref.sound));
 if(!pref.sound&&master)master.gain.value=0;
}
document.addEventListener('pointerdown',e=>{if(e.pointerType==='touch')touchActive=true;if(!$('film').hidden)return;if(pref.sound&&!audioCtx)enableSound();if(e.target.closest('button')&&!e.target.closest('.pads'))sfx('click')},{passive:true});
$('music').onclick=()=>{pref.sound=!pref.sound;setSound();if(pref.sound){enableSound();sfx('tick')}persist()};
// Real fullscreen is host-controlled; never simulate it by covering browser UI.
const fullscreenRoot=document.body,fullscreenButton=$('full');
let fullscreenAttempt=-Infinity,fullscreenNotice=-Infinity;
const currentFullscreen=()=>document.fullscreenElement||document.webkitFullscreenElement||null;
function fullscreenHelp(){
 const now=performance.now();if(now-fullscreenNotice<600)return;fullscreenNotice=now;
 toast('此瀏覽器不允許全螢幕；請改用 Safari 或外部瀏覽器開啟本頁。')
}
function syncFullscreenButton(){
 const active=!!currentFullscreen();fullscreenButton.hidden=false;
 fullscreenButton.setAttribute('aria-pressed',String(active));
 I18N.attr(fullscreenButton,'aria-label',active?'結束全螢幕':'全螢幕');
 I18N.assign(fullscreenButton,"title",active?'結束全螢幕':'全螢幕（由瀏覽器支援）');
 const settingsButton=$('settingsFullscreen');if(settingsButton){I18N.assign(settingsButton,"textContent",active?'結束全螢幕':'開啟全螢幕');settingsButton.setAttribute('aria-pressed',String(active));settingsButton.classList.toggle('on',active);I18N.assign(settingsButton,"title",I18N.canonical(fullscreenButton,"title"))}

}
function toggleFullscreen(){
 const active=currentFullscreen(),standard=active?document.exitFullscreen:fullscreenRoot.requestFullscreen;
 const webkit=active?document.webkitExitFullscreen:fullscreenRoot.webkitRequestFullscreen;
 const receiver=active?document:fullscreenRoot;
 // A policy denial cannot be bypassed using another spelling of the API.
 const method=typeof standard==='function'?(active||document.fullscreenEnabled!==false?standard:null):
  typeof webkit==='function'&&(active||document.webkitFullscreenEnabled!==false)?webkit:null;
 if(!method){fullscreenHelp();return}
 fullscreenAttempt=performance.now();
 try{const request=method.call(receiver);if(request&&typeof request.then==='function')request.then(syncFullscreenButton).catch(fullscreenHelp)}catch{fullscreenHelp()}
}
fullscreenButton.onclick=toggleFullscreen;
function onFullscreenChange(){syncFullscreenButton();scheduleViewportRefresh(true);setTimeout(()=>scheduleViewportRefresh(false),180);setTimeout(()=>scheduleViewportRefresh(false),520)}
function onFullscreenError(){if(performance.now()-fullscreenAttempt<2000)fullscreenHelp()}
for(const event of ['fullscreenchange','webkitfullscreenchange'])document.addEventListener(event,onFullscreenChange);
for(const event of ['fullscreenerror','webkitfullscreenerror'])document.addEventListener(event,onFullscreenError);
syncFullscreenButton();
function showColors(){
 const color=paint[pref.car];
 $('colors').hidden=false;
 $('openPaint').style.setProperty('--swatch',color);
 I18N.assign($('paintCode'),"textContent",color);rimUI?.update()
}
// s and v are normalised. Keep the hue when a grey swatch has no hue.
function fromHex(hex,lastHue=0){
 const n=parseInt(hex.slice(1),16),r=n>>16,g=(n>>8)&255,b=n&255;
 const hi=max(r,g,b),lo=min(r,g,b),span=hi-lo;
 const h=!span?lastHue:60*mod(hi===r?(g-b)/span:hi===g?(b-r)/span+2:(r-g)/span+4,6);
 return {h,s:hi?span/hi:0,v:hi/255}
}
function toHex({h,s,v}){
 const channel=offset=>{
  const k=(offset+h/60)%6;
  return round(255*v*(1-s*limit(min(k,4-k),0,1))).toString(16).padStart(2,'0')
 };
 return ('#'+channel(5)+channel(3)+channel(1)).toUpperCase()
}
const paintUI=(()=>{
 const box=$('paintBooth'),field=$('paintField'),hue=$('hueBar'),input=$('paintHex'),save=$('paintSave');
 let hsv,last,pending=0,activePointer=null;
 const finishNames=['原廠','消光','金屬','珠光'];
 const finishRow=document.createElement('div');finishRow.id='paintFinishes';finishRow.setAttribute('role','group');I18N.attr(finishRow,'aria-label','烤漆表面');
 const finishNote=document.createElement('small');finishNote.className='paintFinishNote';I18N.assign(finishNote,"textContent",'本機即時 3D 有效；相片/影片、2D 或其他玩家畫面使用原本材質。');
 const finishButtons=finishNames.map((name,id)=>{const b=document.createElement('button');b.type='button';I18N.assign(b,"textContent",name);b.onclick=()=>{if(!ready)return;paintFinishPreview={id:pref.car,value:id};refreshFinish();dirty=true;};return b});
 finishRow.append(...finishButtons,finishNote);save.closest('.paintFoot').before(finishRow);
 function refreshFinish(){const value=paintFinishPreview?.id===pref.car?paintFinishPreview.value:pref.paintFinishes[pref.car];for(const [i,b] of finishButtons.entries()){b.classList.toggle('on',i===value);b.setAttribute('aria-pressed',String(i===value));b.disabled=!ready}}
 // Suggested game colours per vehicle, not claims of OEM factory paint codes.
 const suggestions=[
  ['#D36B22','#314A66'],['#2C67B8','#CFEDF3'],['#A32737','#273849'],['#5947A3','#17A6A0'],
  ['#7A9DB7','#D5B36C'],['#12563D','#C29653'],['#DB4433','#1B8E9A'],['#1F3D78','#C12B4D'],
  ['#763986','#425EAD'],['#465D76','#B47D45'],['#2C416E','#A23D38'],['#255E86','#DFB382'],
  ['#275A9F','#D4B64A'],['#26B08A','#E76E26'],['#D46A2D','#344F7E'],['#285F89','#B33A36'],
  ['#A3181D','#E6B344'],['#D03435','#3D648B'],['#B73B26','#607E45'],['#A65A25','#315B84'],
  ['#146C73','#BD9250'],['#723033','#344A63'],['#D97145','#566B85'],['#214E7D','#BDA05C'],
  ['#547571','#B5A475'],['#384B65','#8B6D52'],['#A32B38','#49637A']
 ];
 const presetRow=document.createElement('div');presetRow.id='paintPresets';presetRow.setAttribute('role','group');I18N.attr(presetRow,'aria-label','車型推薦色（遊戲配色）');field.before(presetRow);
 function buildPresets(car){
  const base=car.color.toUpperCase(),extra=suggestions[car.i]||['#446B8A','#AE6542'];
  const colors=[{color:base,label:car.paintName||'原始色'},...extra.map((color,i)=>({color,label:'車型推薦色 '+(i+1)})),{color:'#18212B',label:'深石墨'},{color:'#E8EDF1',label:'冰白'}];
  const seen=new Set();presetRow.replaceChildren(...colors.filter(x=>!seen.has(x.color)&&(seen.add(x.color),true)).map(({color,label})=>{
   const el=document.createElement('button');el.type='button';el.className='paintPreset';el.dataset.color=color;I18N.assign(el,"title",label+' '+color);I18N.attr(el,'aria-label',el.title);
   const chip=document.createElement('i');chip.setAttribute('aria-hidden','true');chip.style.backgroundColor=color;el.append(chip);
   el.onclick=()=>{hsv=fromHex(color,hsv.h);preview()};return el;
  }));
 }
 function markPresets(color){for(const button of presetRow.children){const selected=button.dataset.color===color;button.classList.toggle('on',selected);button.setAttribute('aria-pressed',String(selected));}}
 function dotPosition(el,x,y){if(el.id==='hueDot'){const size=Math.min(27,el.parentElement.clientHeight);if(size>0){el.style.width=size+'px';el.style.height=size+'px'}}const diameter=el.offsetWidth||20;const height=el.offsetHeight||diameter;el.style.left='calc('+(100*x)+'% + '+((.5-x)*diameter)+'px)';if(y!==undefined)el.style.top='calc('+(100*y)+'% + '+((.5-y)*height)+'px)';}

 function refresh(){
  pending=0;dirty=true;refreshFinish();
  if(!ready)setFallbackView()
 }
 function preview(typing=false){
  const color=toHex(hsv);
  box.style.setProperty('--pigment','hsl('+hsv.h+' 100% 50%)');
  box.style.setProperty('--swatch',color);
  dotPosition($('paintDot'),hsv.s,1-hsv.v);dotPosition($('hueDot'),hsv.h/360);markPresets(color);
  hue.setAttribute('aria-valuenow',round(hsv.h));
  I18N.attr(field,'aria-label','飽和度 '+round(hsv.s*100)+'%，明度 '+round(hsv.v*100)+'%。左右調整飽和度，上下調整明度');
  if(!typing)input.value=color;
  save.disabled=false;input.setAttribute('aria-invalid','false');
  paint[pref.car]=color;
  if(!pending)pending=requestAnimationFrame(refresh)
 }
 function open(){
  if(!box.hidden||state!=='garage')return;
  last=paint[pref.car];hsv=fromHex(last);paintFinishPreview={id:pref.car,value:pref.paintFinishes[pref.car]};refreshFinish();
  const car=carlist[pref.car];
  I18N.assign($('paintModel'),"textContent",car.full+(car.replica?' · 非官方重製':''));
  box.hidden=false;$('app').classList.add('painting');buildPresets(car);preview();
  field.focus({preventScroll:true})
 }
 function close(commit){
  if(box.hidden||commit&&save.disabled)return;
  activePointer=null;
  if(!commit)paint[pref.car]=last;
  else if(paintFinishPreview?.id===pref.car)pref.paintFinishes[pref.car]=paintFinishPreview.value;
  paintFinishPreview=null;
  box.hidden=true;$('app').classList.remove('painting');
  if(pending)cancelAnimationFrame(pending);
  refresh();showColors();if(commit){persist();gridMovie.warm()}
  $('openPaint').focus({preventScroll:true})
 }
 function bindPicker(el,useHue){
  function pick(e){
   const rect=el.getBoundingClientRect(),x=limit((e.clientX-rect.left)/rect.width,0,1);
   if(useHue)hsv.h=x*360;
   else{hsv.s=x;hsv.v=1-limit((e.clientY-rect.top)/rect.height,0,1)}
   preview()
  }
  el.onpointerdown=e=>{
   if(e.button!==0||activePointer!==null)return;
   e.preventDefault();input.blur();activePointer=e.pointerId;el.setPointerCapture(e.pointerId);pick(e)
  };
  el.onpointermove=e=>{if(e.pointerId===activePointer)pick(e)};
  el.onpointerup=e=>{if(e.pointerId===activePointer){pick(e);activePointer=null}};
  el.onpointercancel=el.onlostpointercapture=e=>{if(e.pointerId===activePointer)activePointer=null};
  el.onkeydown=e=>{
   const dx=(e.key==='ArrowRight')-(e.key==='ArrowLeft'),dy=(e.key==='ArrowUp')-(e.key==='ArrowDown');
   if(!dx&&!dy)return;
   e.preventDefault();
   const step=e.shiftKey?10:1;
   if(useHue)hsv.h=mod(hsv.h+(dx+dy)*step,360);
   else{hsv.s=limit(hsv.s+dx*step/100,0,1);hsv.v=limit(hsv.v+dy*step/100,0,1)}
   preview()
  }
 }
 bindPicker(field,false);bindPicker(hue,true);
 input.onfocus=()=>input.select();
 input.oninput=()=>{
  const raw=input.value.trim().replace(/^#/,'');
  if(!/^(?:[0-9a-f]{3}|[0-9a-f]{6})$/i.test(raw)){
   input.setAttribute('aria-invalid','true');save.disabled=true;return
  }
  hsv=fromHex('#'+(raw.length===3?raw.replace(/./g,c=>c+c):raw),hsv.h);preview(true)
 };
 input.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();if(!save.disabled){input.value=toHex(hsv);input.blur()}}};
 $('openPaint').onclick=open;
 $('paintReset').onclick=()=>{hsv=fromHex(carlist[pref.car].color);if(ready)paintFinishPreview={id:pref.car,value:0};refreshFinish();preview()};
 $('paintCancel').onclick=()=>close(false);
 save.onclick=()=>close(true);
 return {cancel(){close(false)}}
})();
const plateUI=(()=>{
 const box=$('plateBooth'),field=$('plateText'),save=$('plateSave'),trigger=$('openPlate');
 let prior,raf=0;
 const frame=$('plateFrame'),caption=frame.querySelector('span'),plateCanvas=document.createElement('canvas');
 I18N.assign(box.querySelector('.paintHead b'),"textContent",'依車款儲存');
 plateCanvas.id='plateRendererPreview';plateCanvas.width=512;plateCanvas.height=128;I18N.attr(plateCanvas,'aria-label','實際遊戲車牌預覽');field.before(plateCanvas);

 function render(){
  raf=0;dirty=true;
  if(!ready)setFallbackView()
 }
 function preview(){
  const v=cleanPlate(field.value);
  save.disabled=!v;field.setAttribute('aria-invalid',String(!v));
  I18N.assign($('plateNote'),"textContent",v?(carlist[pref.car].fixedSourcePlate?'此車保留來源車牌，只更改遊戲中的玩家名牌。':'輸入 1 至 8 碼英數字，可加連字號。'):'限英數字，連字號請放在兩個字元之間。');
  $('plateNote').classList.toggle('invalid',!v);
  plateDraft=v||pref.plate;
  const fixed=carlist[pref.car].fixedSourcePlate===true;plateCanvas.hidden=fixed;I18N.assign(caption,"textContent",fixed?'來源車牌固定 · 玩家名牌仍可修改':'實際遊戲牌面 · 目前座駕');
  if(!fixed)plates.preview(plateCanvas,plateDraft);
  if(!raf)raf=requestAnimationFrame(render)
 }
 function open(){
  if(!box.hidden||state!=='garage')return;
  prior={rearView,yaw};gyro=0;yaw=PI-.12;rearView=true;
  $('app').classList.add('painting','plating');
  box.hidden=false;field.value=pref.plate;fitKeyboard();preview();
  field.focus({preventScroll:true});field.select()
 }
 function close(commit){
  const value=cleanPlate(field.value);
  if(box.hidden||commit&&!value)return;
  if(commit){pref.carPlates[pref.car]=value;pref.plate=value;I18N.assign($('plateLabel'),"textContent",value);persist()}
  plateDraft=null;box.hidden=true;$('app').classList.remove('plating','painting');
  field.blur();gyro=0;rearView=prior.rearView;yaw=prior.yaw;
  if(raf)cancelAnimationFrame(raf);
  render();trigger.focus({preventScroll:true})
 }
 const viewport=window.visualViewport;
 function fitKeyboard(){
  if(box.hidden)return;
  const raised=viewport&&viewport.height<H*.8;
  box.classList.toggle('keyboard',!!raised);
  if(raised){
   box.style.setProperty('--visibleY',viewport.offsetTop+viewport.height*.5+'px');
   box.style.setProperty('--visibleH',viewport.height+'px')
  }
 }
 viewport?.addEventListener('resize',fitKeyboard);
 viewport?.addEventListener('scroll',fitKeyboard);
 field.oninput=e=>{if(!e.isComposing)preview()};
 field.oncompositionend=preview;
 field.onkeydown=e=>{
  if(e.key==='Enter'&&!e.isComposing){e.preventDefault();e.stopPropagation();close(true)}
 };
 field.onfocus=()=>{field.select()};
 $('plateRoll').onclick=()=>{field.value=rollPlate();preview()};
 $('plateCancel').onclick=()=>close(false);
 save.onclick=()=>close(true);
 trigger.onclick=open;I18N.assign($('plateLabel'),"textContent",pref.plate);
 return {cancel:()=>close(false)}
})();
rimUI=(()=>{
 const box=$('rimBooth'),button=$('openRims'),choices=$('rimChoices'),note=$('rimNote');
 let before=0,opened=-1;
 function icon(style){
  let inner='';
  if(style>3){const n=[5,18,6,11][style-4],two=style===4||style===6;for(let i=0;i<n;i++)inner+='<g transform="rotate('+(i*360/n)+' 32 32)">'+(two?'<path d="M28 11L31 11L31 27L29 27ZM33 11L36 11L35 27L33 27Z"/>':style===7?'<path d="M30 11L35 12L33 20L34 27L31 27L29 20Z"/>':'<path d="M31 11L33 11L33 27L31 27Z"/>')+'</g>';inner+='<circle cx="32" cy="32" r="6"/>'}
  else if(style===0)inner='<circle cx="32" cy="32" r="16" fill="#263243"/><circle cx="32" cy="32" r="7"/>';
  else if(style===1||style===2){
   const n=style===1?5:10,w=style===1?6:3;
   for(let i=0;i<n;i++)inner+='<path transform="rotate('+(i*360/n)+' 32 32)" d="M'+(32-w)+' 14 L'+(32+w)+' 14 L35 28 L29 28 Z"/>';
   inner+='<circle cx="32" cy="32" r="8"/>';
  }else{inner='<circle cx="32" cy="32" r="21"/>';for(let i=0;i<10;i++)inner+='<path transform="rotate('+(i*36)+' 32 32)" d="M31 10L37 12L35 21L32 20Z" fill="#182232"/>';inner+='<circle cx="32" cy="32" r="7"/>'}
  return '<svg viewBox="0 0 64 64" aria-hidden="true"><circle cx="32" cy="32" r="28" fill="#111723"/><circle cx="32" cy="32" r="24" fill="none" stroke-width="3"/>'+inner+'</svg>'
 }
 I18N.assign(choices,"innerHTML",CUSTOM_RIM_NAMES.map((n,i)=>'<button type="button" data-rim="'+i+'" aria-pressed="false">'+icon(i)+'<span>'+n+'</span></button>').join(''));
 function update(){
  const id=pref.car,n=pref.rims?.[id]||0,supported=customRimSupported(id)&&!externalAvailable(id);
  button.disabled=!supported||!ready;I18N.assign(button,"title",!supported?'此車型輪圈尚未通過相容性驗證':!ready?'2D 相容模式使用原廠輪圈':'更換實際輪圈模型');
  I18N.assign($('rimLabel'),"textContent",!supported?'未支援':!ready?'僅原廠':CUSTOM_RIM_NAMES[n]);
  for(const b of choices.children){b.hidden=+b.dataset.rim>3&&id!==0;const active=+b.dataset.rim===n;b.classList.toggle('on',active);b.setAttribute('aria-pressed',String(active))}
 }
 function open(){
  if(button.disabled||opened!==-1)return;opened=pref.car;before=pref.rims[opened]||0;
  I18N.assign($('rimModel'),"textContent",carlist[opened].full);I18N.assign(note,"textContent",'更換實際輪圈模型；保留原廠輪胎、煞車。僅本機 3D 外觀，多人對手與 2D 相容模式維持原廠。');
  box.hidden=false;$('app').classList.add('painting','rimming');update();dirty=true;choices.querySelector('.on')?.focus()
 }
 function close(commit){
  if(opened===-1)return;if(!commit)pref.rims[opened]=before;
  opened=-1;box.hidden=true;$('app').classList.remove('painting','rimming');update();dirty=true;if(commit)persist();button.focus({preventScroll:true})
 }
 for(const b of choices.children)b.onclick=()=>{if(opened!==pref.car)return;pref.rims[opened]=+b.dataset.rim;update();dirty=true};
 button.onclick=open;$('rimCancel').onclick=()=>close(false);$('rimSave').onclick=()=>close(true);
 return {update,cancel:()=>close(false),get open(){return opened!==-1}}
})();


function markSelected(button,selected){
 button.classList.toggle('on',selected);button.setAttribute('aria-pressed',String(selected))
}
const fleet=$('fleet'),quickMenu=$('fleetPages');
I18N.assign($('totalCars'),"textContent",pad(carlist.length));
const rosterMeta=document.querySelector('meta[name="description"]');
if(rosterMeta)I18N.assign(rosterMeta,"content",'從 '+carlist.length+' 款車輛中選一輛，挑戰海灣巡迴賽。支援多人線上競速，也能邀好友一起自由巡航。');
// New model thumbnails may be absent or still decoding; never let an optional image
// prevent the entire garage from opening. Placeholder is labelled, not another real car.
const fleetCardPlaceholder=()=> 'data:image/svg+xml;charset=utf-8,'+encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 144"><rect width="256" height="144" rx="8" fill="#101d2d"/><path d="M60 79l10-22 26-8h51l24 16 23 8v17H60zM84 79a10 10 0 1 0 0 .1m87-.1a10 10 0 1 0 0 .1" fill="none" stroke="#7d91ab" stroke-width="4" stroke-linejoin="round"/><text x="128" y="110" fill="#c5d2e3" font-size="15" font-family="sans-serif" text-anchor="middle">暫無車圖</text></svg>'.replace('暫無車圖',I18N.translate('暫無車圖')));
document.addEventListener('skydrive-languagechange',()=>document.querySelectorAll('img[data-cover-missing]').forEach(img=>{img.src=fleetCardPlaceholder()}));
function buildFleetCard(c){
 const b=document.createElement('button'),img=document.createElement('img'),label=document.createElement('span');
 b.type='button';b.className='car'+(c.full.length>9?' longName':'');b.dataset.car=String(c.i);
 I18N.assign(img,"alt",'');img.draggable=false;I18N.assign(label,"textContent",c.full);b.append(img,label);
 const key='media/card'+c.i+'.webp';
 const unavailable=()=>{if(img.dataset.coverMissing)return;img.dataset.coverMissing='true';I18N.assign(img,"alt",'暫無車圖');img.src=fleetCardPlaceholder()};
 img.addEventListener('error',unavailable,{once:true});
 try{
  if(typeof packed!=='undefined'&&packed.has(key))packed.image(img,key,true).catch(unavailable);
  else{const url=assets.url(key);if(url)img.src=url;else unavailable()}
 }catch{unavailable()}
 return b
}
// The compact deck contains just five explicit favorites. Full roster stays in
// Brand Garage; changing the current vehicle never silently overwrites a slot.
I18N.attr(fleet,'aria-label','常用車位 1 至 5');
fleet.classList.add('quickFleet');
I18N.attr(quickMenu,'aria-label','常用車位管理');
quickMenu.classList.add('quickFleetMenu');
const quickManage=document.createElement('button');
quickManage.type='button';quickManage.id='quickCarsManage';I18N.assign(quickManage,"textContent",'設定常用');
quickManage.setAttribute('aria-haspopup','dialog');I18N.attr(quickManage,'aria-label','設定常用車位');
const quickCurrentNote=document.createElement('span');quickCurrentNote.id='quickCurrentNote';quickCurrentNote.setAttribute('role','status');quickMenu.replaceChildren(quickCurrentNote,quickManage);
quickManage.onclick=()=>openQuickSettings();
function renderQuickCars(){
 const signature=pref.quickCars.map(id=>id===null?'_':id).join(',');
 if(fleet.dataset.quickSignature!==signature){
  const slots=pref.quickCars.map((id,i)=>{
   const car=id===null?null:carlist[id];
   const b=car?buildFleetCard(car):document.createElement('button');
   b.type='button';b.classList.add('car','quickSlot');b.dataset.quickSlot=String(i);
   I18N.attr(b,'aria-label',car?'常用車位 '+(i+1)+'：'+car.full:'常用車位 '+(i+1)+'：空位，設定車輛');
   if(!car){
    b.classList.add('quickEmpty');
    const plus=document.createElement('strong'),label=document.createElement('span');
    plus.className='quickPlus';I18N.assign(plus,"textContent",'+');plus.setAttribute('aria-hidden','true');
    I18N.assign(label,"textContent",'空位');b.append(plus,label)
   }
   const badge=document.createElement('small');badge.className='quickBadge';I18N.assign(badge,"textContent",String(i+1));badge.setAttribute('aria-hidden','true');b.prepend(badge);
   b.onclick=()=>useQuickSlot(i);
   return b
  });
  fleet.replaceChildren(...slots);fleet.dataset.quickSignature=signature
 }
 for(const b of fleet.children){
  const id=pref.quickCars[+b.dataset.quickSlot];
  if(id!==null)markSelected(b,id===pref.car);
  else{b.classList.remove('on');b.removeAttribute('aria-pressed')}
 }
 I18N.assign(quickManage,"title",'已收藏 '+pref.quickCars.filter(id=>id!==null).length+' / '+QUICK_CAR_SLOTS);quickCurrentNote.hidden=pref.quickCars.includes(pref.car);I18N.assign(quickCurrentNote,"textContent",'目前座駕未收藏');I18N.assign(quickCurrentNote,"title",carlist[pref.car].full)
}
function useQuickSlot(i){
 if(state!=='garage'||!$('modal').hidden||!$('paintBooth').hidden||!$('plateBooth').hidden||rimUI?.open)return;
 const id=pref.quickCars[i];
 if(id===null){openQuickSettings(i);return}
 if(carlist[id]){select(id);sfx('pick')}
}
function cycleQuickSlot(dir){
 const filled=pref.quickCars.filter(id=>id!==null);if(!filled.length)return;
 const at=filled.indexOf(pref.car);
 select(filled[at<0?(dir>0?0:filled.length-1):mod(at+dir,filled.length)]);sfx('pick')
}
function setQuickSlot(slot,id){
 if(!Number.isInteger(slot)||slot<0||slot>=QUICK_CAR_SLOTS)return;
 const previous=pref.quickCars[slot],old=pref.quickCars.indexOf(id);
 if(id!==null&&old>=0&&old!==slot)pref.quickCars[old]=previous;
 pref.quickCars[slot]=id;
 pref.quickCars=sanitizeQuickCars(pref.quickCars,pref.car);
 renderQuickCars();persist();sfx('pick')
}
function openQuickSettings(initialSlot=-1){
 if(state!=='garage'||!$('modal').hidden||!$('paintBooth').hidden||!$('plateBooth').hidden||rimUI?.open)return;
 // Keep selected car fixed throughout this manager; the Brand Garage handles
 // finding another model, and every slot replacement is an explicit action.
 dialog('常用車位','<div id="quickSettings"><p id="quickCurrent"></p><p class="quickHelp">將目前座駕放入任一車位。已收藏的車會移動或交換；其他車款可從品牌車庫選擇。</p><div id="quickSettingsRows"></div><p class="quickHelp" id="quickStatus" role="status"></p><div class="actions"><button class="primary" id="quickDone">完成</button></div></div>',()=>{closePanel();quickManage.focus({preventScroll:true})});
 I18N.assign($('quickCurrent'),"textContent",'目前座駕：'+carlist[pref.car].full);
 const root=$('quickSettingsRows'),rows=[];
 for(let i=0;i<QUICK_CAR_SLOTS;i++){
  const row=document.createElement('div'),description=document.createElement('div'),key=document.createElement('b'),name=document.createElement('strong');
  row.className='quickSettingRow';description.className='quickSettingDesc';key.className='quickSettingNumber';I18N.assign(key,"textContent",String(i+1));description.append(key,name);
  const put=document.createElement('button'),remove=document.createElement('button');
  put.type=remove.type='button';put.className='quickPut';remove.className='quickRemove';put.id='quickPut'+i;remove.id='quickRemove'+i;
  put.onclick=()=>{setQuickSlot(i,pref.car);refresh();I18N.assign($('quickStatus'),"textContent",'已將目前座駕設為車位 '+(i+1));remove.focus({preventScroll:true})};
  remove.onclick=()=>{setQuickSlot(i,null);refresh();I18N.assign($('quickStatus'),"textContent",'已清除車位 '+(i+1));put.focus({preventScroll:true})};
  rows.push({name,put,remove});row.append(description,put,remove);root.append(row)
 }
 function refresh(){
  rows.forEach(({name,put,remove},i)=>{
   const id=pref.quickCars[i],occupied=id!==null,current=id===pref.car,already=pref.quickCars.includes(pref.car);
   I18N.assign(name,"textContent",occupied?carlist[id].full:'空位');
   I18N.assign(put,"textContent",current?'目前已設':occupied?(already?'交換':'取代'):(already?'移至此位':'放入'));
   put.disabled=current;I18N.attr(put,'aria-label','車位 '+(i+1)+'：'+put.textContent+'目前座駕');
   I18N.assign(remove,"textContent",'清除');remove.disabled=!occupied;I18N.attr(remove,'aria-label','清除常用車位 '+(i+1))
  })
 }
 refresh();$('quickDone').onclick=()=>{closePanel();quickManage.focus({preventScroll:true})};
 if(initialSlot>=0)rows[initialSlot]?.put.focus({preventScroll:true})
}
function select(n,save=true){
 n=mod(n,carlist.length);pref.car=n;pref.plate=pref.carPlates[n];I18N.assign($('plateLabel'),"textContent",pref.plate);wantNear(n);
 if(typeof carParts!=='undefined')carParts.reset();
 renderQuickCars();
 let car=carlist[n];
 $('replica').hidden=!car.replica;
 if(car.fixedSourcePlate){I18N.assign($('replica'),"title",'原模車牌固定，玩家名牌可改；僅原廠輪圈。工程估算，非BMW官方認證。')}else $('replica').removeAttribute('title');
 $('spec').classList.toggle('longModel',car.full.length>9);
 I18N.assign($('seq'),"innerText",pad(n+1));I18N.assign($('drive'),"innerText",car.drive);I18N.assign($('type'),"innerText",car.style);
 I18N.assign($('model'),"innerHTML",car.name+' <em>'+car.id+'</em>');
 I18N.assign($('bars'),"innerHTML",[['極速',car.speed,'km/h',car.speed/3.85],['0–100',car.acc.toFixed(1),'秒',101-(car.acc-2.42)*45],['操控',car.grip,'/ 100',car.grip]].map(([t,val,unit,num])=>'<div class="stat"><div><span>'+t+'</span><b>'+val+'<small>'+unit+'</small></b></div><div><i style="width:'+num+'%"></i></div></div>').join(''));
 // At initial selection the intro covers the garage. Request its 2D layers
 // once the renderer is known, including when a live context has been lost.
 rearView=false;if(!ready&&glGeneration)setFallbackView();yaw=.785;gyro=0;dirty=true;showColors();if(save)persist();eventLabel();if(ready&&state==='garage'&&buffers[n]?.far)garageRender()
}
// The compatibility renderer uses short, silent captures of the same GL scene.
let compatMode=false;
const gridMovie=(()=>{
 const el=$('gridVideo'),box=$('gridCompat'),decal=$('gridDecal').getContext('2d');
 let run=null,url='',stalled=0,frame=0,callback=0,painted=-1,still=null;
 function present(s,time){
  if(el.readyState<2)return;
  let source=el,snapshot=null;
  if(s.me.model.i>=20){
   // The native decoder can progress while a paint mask is being read. Keep
   // the background, paint and projected plate on the very same decoded image.
   if(typeof VideoFrame==='function'){
    try{
     snapshot=new VideoFrame(el);source=snapshot;
     const pts=snapshot.timestamp/1e6;
     if(Number.isFinite(pts)&&abs(pts-time)<.5)time=pts
    }catch{}
   }
   if(!snapshot){
    if(!still){
     const canvas=document.createElement('canvas');
     canvas.width=el.videoWidth;canvas.height=el.videoHeight;
     still=canvas.getContext('2d',{alpha:false})
    }
    still.drawImage(el,0,0);source=still.canvas
   }
  }
  try{
   const n=limit(round(time*30),0,89);
   if(n===painted)return;
   drawGridPlate(s,n/30,decal,source);painted=n
  }finally{snapshot?.close()}
 }
 function schedule(s){
  if(!el.requestVideoFrameCallback)return;
  callback=el.requestVideoFrameCallback((now,meta)=>{
   if(run!==s)return;
   present(s,meta.mediaTime);schedule(s)
  })
 }
 const src=(route,id,mode)=>'media/grid/'+route+id+(mode===1?'s':'')+'.mp4';
 // The first two seconds of each single-car film are byte-for-byte the
 // same H.264 picture data. The small companion file keeps its own header,
 // timing and final shot, where the four opponents are absent.
 let asset=null,objURL='',ticket=0;
 async function soloFilm(base,delta){
  const bytes=await Promise.all([base,delta].map(async file=>{
   const q=await assets.read(file);
   return new Uint8Array(await q.arrayBuffer())
  }));
  const [common,solo]=bytes,view=new DataView(solo.buffer);
  let index=0;
  function word(){const n=view.getUint32(index,true);index+=4;return n}
  const count=word(),out=[];
  if(count>4)throw Error('Bad grid clip');
  for(let i=0;i<count;i++){
   const unique=word(),start=word(),size=word();
   if(index+unique>solo.length||start+size>common.length)throw Error('Bad grid section');
   out.push(solo.subarray(index,index+unique),common.subarray(start,start+size));
   index+=unique
  }
  out.push(solo.subarray(index));
  return new Blob(out,{type:'video/mp4'})
 }
 function load(path){
  if(url===path&&!el.error)return asset;
  const request=++ticket;
  url=path;el.preload='auto';el.muted=true;
  if(objURL){URL.revokeObjectURL(objURL);objURL=''}
  asset=null;
  if(typeof packed==='undefined'&&!path.endsWith('s.mp4')){el.src=path;return null}
  el.removeAttribute('src');el.load();
  asset=(path.endsWith('s.mp4')?soloFilm(path.replace(/s\.mp4$/,'.mp4'),path.replace(/s\.mp4$/,'s.bin')):assets.read(path)).then(file=>{
   if(request===ticket){objURL=URL.createObjectURL(file);el.src=objURL}
  }).catch(()=>{if(request===ticket){url='';stop()}});
  return asset
 }
 function warm(){
  if(!compatMode||ready||state!=='garage')return;
  const cup=pref.mode===2&&pref.savedCup,id=cup?cup.car:pref.car;
  const mixed=cup?!!cup.lineup:pref.aiMixed&&pref.mode!==1&&pref.mode!==3;
  const roster=pref.mode===1||pref.mode===3?[id]:cup?cup.roster:mixed?[id]:raceGrid(carlist[id]);warmAngles(roster);if(mixed||roster.some(externalAvailable))return;
  if(pref.mode===3||matchMedia('(prefers-reduced-motion: reduce)').matches)return;
  const route=cup?cup.round:pref.mode===2?0:legacyTrackIndex(pref.track);
  gridFinish.warm(route,id);load(src(route,id,pref.mode))
 }
 function stop(){
  if(!run)return;
  if(callback)el.cancelVideoFrameCallback?.(callback);
  callback=0;run=null;box.hidden=true;el.pause()
 }
 function resume(){
  if(!run)return;
  const s=run;stalled=performance.now();
  el.play().catch(e=>{if(run===s&&state==='racing'&&e.name!=='AbortError')stop()})
 }
 function start(s){
  stop();
  if(ready||s.mixedAI||validRaceEnvironment(s.raceEnvironment)||!s.count||s.steadyStart||s.cars.some(c=>externalAvailable(c.model.i)))return;
  const clip=load(src(s.track.index,s.me.model.i,s.mode));
  const tint=gridFinish.warm(s.track.index,s.me.model.i);
  run=s;frame=0;painted=-1;stalled=performance.now();
  if(el.readyState>=1)el.currentTime=0;
  el.muted=true;box.style.opacity=1;
  if(tint||clip)Promise.all([clip,tint&&Promise.race([tint,new Promise(done=>setTimeout(done,480))])]).then(()=>{
   if(run===s){schedule(s);if(state==='racing')resume()}
  });
  else{schedule(s);resume()}
 }
 function tick(s,now,dt){
  if(run!==s)return dt;
  if(ready||el.error||now-stalled>1550){stop();return dt}
  let time=el.ended?3:el.currentTime;
  if(time>frame+.001){stalled=now;frame=time}
  if(el.readyState>=2&&time>0){
   if(!callback||(painted<0&&s.me.model.i<20))present(s,time);
   if(painted>=0){box.hidden=false;box.style.opacity=limit((3-time)/.107,0,1)}
  }
  const step=max(0,time-(3-s.count)-elapsed+1e-7);
  if(time>=2.9999){stop();return s.count+1e-6}
  return step
 }
 return {warm,start,tick,stop,resume,pause(){if(run)el.pause()},covering(){return run&&!box.hidden&&frame<2.8}}
})();
function eventLabel(){
 gridMovie.warm();
 const t=tracks[pref.mode===2?0:legacyTrackIndex(pref.track)];
 const laps=validLapCount(pref.lapsTarget),lapKm=(t.L/1000).toFixed(2),totalKm=(t.L*laps/1000).toFixed(2);
 const shortModes=['單場','計時','巡迴','巡航'];
 I18N.assign($('mode'),"textContent",shortModes[pref.mode]+' · '+(pref.mode===3?'不限圈數':pref.mode===2?'三站 · '+validLapCount(pref.savedCup?.lapsTarget??pref.lapsTarget)+'圈/站':pref.mode===0?laps+'圈 · '+totalKm+'km':lapKm+'km'));
 I18N.assign($('event'),"title",pref.mode===0?modes[0]+' · '+laps+' 圈 · 單圈 '+lapKm+' km · 全程 '+totalKm+' km':modes[pref.mode]+' · '+I18N.canonical($('mode'),'textContent'));
 I18N.assign($('route'),"textContent",pref.mode===2?'天駛巡迴盃':t.name);
 I18N.assign($('plan'),"innerHTML",trackIcon(t));I18N.assign($('startText'),"textContent",pref.mode===3?'出發巡航':pref.mode===2&&pref.savedCup?'繼續巡迴賽':'開始競速')
}
let rearView=false;
function setFallbackView(){
 plinth.style.setProperty('--garage-zoom',garageZoom);
  $('turnArea').classList.add('fixed');
 I18N.assign($('turn'),"innerHTML",svg('turn')+(rearView?'檢視車頭':'檢視車尾'));
 $('shadow').style.cssText=rearView?'transform:rotate(7deg)':'';
 I18N.attr($('turnArea'),'aria-label',rearView?'檢視車頭':'檢視車尾');
 return lacquer2D.showroom(pref.car,rearView?'aft':'show')
}
const turn=$('turnArea');
turn.onclick=()=>{if(!ready){rearView=!rearView;setFallbackView()}};
const garagePointers=new Map();
const pinchDistance=()=>{const [a,b]=[...garagePointers.values()];return a&&b?Math.hypot(a.x-b.x,a.y-b.y):0};
turn.onpointerdown=e=>{
 if(!ready)return;turn.setPointerCapture(e.pointerId);
 garagePointers.set(e.pointerId,{x:e.clientX,y:e.clientY,time:e.timeStamp});drag=e.clientX;gyro=0
};
turn.onpointermove=e=>{
 if(!garagePointers.has(e.pointerId))return;
 const prev=garagePointers.get(e.pointerId),before=pinchDistance();
 garagePointers.set(e.pointerId,{x:e.clientX,y:e.clientY,time:e.timeStamp});
 if(garagePointers.size>1){const after=pinchDistance();if(before>5)garageZoom=limit(garageZoom*after/before,.75,1.30);gyro=0}
 else{const delta=(e.clientX-prev.x)*.009,ms=limit(e.timeStamp-prev.time,8,80);yaw+=delta;gyro=mix(gyro,limit(delta*16.6667/ms,-.038,.038),.72);drag=e.clientX}
 dirty=true
};
turn.onlostpointercapture=e=>{const prev=garagePointers.get(e.pointerId);garagePointers.delete(e.pointerId);drag=garagePointers.size?[...garagePointers.values()][0].x:null;gyro=prev&&e.timeStamp-prev.time<120?limit(gyro,-.038,.038):0;dirty=true};
turn.onpointercancel=e=>{garagePointers.delete(e.pointerId);if(!garagePointers.size){drag=null;gyro=0}};
turn.addEventListener('wheel',e=>{e.preventDefault();garageZoom=limit(garageZoom*Math.exp(-e.deltaY*.001),.75,1.30);plinth.style.setProperty('--garage-zoom',garageZoom);dirty=true},{passive:false});
turn.ondblclick=()=>{yaw=.611;garageZoom=1;plinth.style.setProperty('--garage-zoom',1);gyro=0;dirty=true};
// Keep the same visual background but make it a canvas while racing. WebKit
// will otherwise offer the CSS background-resource save/copy menu on a hold.
const bayRaster=$('bayRaster'),bayRasterImage=new Image();
let bayRasterReady=false;
function rasterBay(){
 if(!sim||!bayRasterReady){bay.classList.remove('rasterized');bayRaster.hidden=true;return}
 const w=bay.clientWidth,h=bay.clientHeight;
 if(!w||!h)return;
 const ratio=Math.min(1.5,devicePixelRatio||1);
 if(bayRaster.width!==Math.round(w*ratio)||bayRaster.height!==Math.round(h*ratio)){
  bayRaster.width=Math.round(w*ratio);bayRaster.height=Math.round(h*ratio)
 }
 const ctx=bayRaster.getContext('2d'),iw=bayRasterImage.naturalWidth,ih=bayRasterImage.naturalHeight;
 if(w<h){const k=Math.max(w/iw,h/ih),dw=iw*k,dh=ih*k;ctx.clearRect(0,0,bayRaster.width,bayRaster.height);ctx.drawImage(bayRasterImage,(w-dw)*.62*ratio,(h-dh)*.5*ratio,dw*ratio,dh*ratio)}
 else ctx.drawImage(bayRasterImage,0,0,bayRaster.width,bayRaster.height);
 bay.classList.add('rasterized');bayRaster.hidden=false
}
bayRasterImage.onload=()=>{bayRasterReady=true;rasterBay()};
const bayBackground=getComputedStyle(bay).backgroundImage;
const bayUrl=/url\(["']?(.*?)["']?\)/.exec(bayBackground);
if(bayUrl)bayRasterImage.src=bayUrl[1];
function clearKeys(){
 const released=!!keys.nitro;for(const g of touchGestures.values())clearTimeout(g.timer);touchGestures.clear();pressed={};keys={};nitroGesture=createNitroGesture();document.querySelectorAll('.held').forEach(b=>b.classList.remove('held'));
 if(released&&sim?.online&&!sim.rigidRemote)online.nitroEdge?.(sim,touchInputs(keys))
}
function clearRecoveryKeys(){
 // A held throttle is still a real driver input after rescue. Clear steering,
 // braking and boost to avoid a second crash, but preserve W/Up manual gas.
 const pedal=Object.entries(pressed).filter(([k,a])=>a==='throttle'&&(k==='KeyW'||k==='ArrowUp'));
 clearKeys();for(const [k,a] of pedal)hold(k,a)
}
// Keep focus on the active modal across option rerenders; don't override page-specific focus.
let modalOpener=null,modalFocusEpoch=0;
const modalFocusSelector='button:not([disabled]),a[href],input:not([disabled]):not([type="hidden"]),textarea:not([disabled]),select:not([disabled]),[tabindex]:not([tabindex="-1"])';
function modalFocusable(el){return !!(el?.isConnected&&!el.disabled&&!el.closest('[hidden],[inert]')&&el.getClientRects().length)}
function modalFocusKey(el,panel){
 if(!el||!panel.contains(el))return null;
 if(el.id)return {id:el.id};
 const group=el.closest('[id]');
 if(group&&group!==panel&&el.hasAttribute('data-opt'))return {group:group.id,opt:el.getAttribute('data-opt')};
 const attrs=['data-brand-key','data-catalog-car','data-customize-category','data-mode','data-course','data-env','data-value'].filter(k=>el.hasAttribute(k)).map(k=>[k,el.getAttribute(k)]);
 return attrs.length?{attrs}:null
}
function findModalFocus(panel,key){
 if(!key)return null;
 if(key.id){const el=$(key.id);return panel.contains(el)?el:null}
 if(key.group){const group=$(key.group);return panel.contains(group)?[...group.querySelectorAll('[data-opt]')].find(el=>el.getAttribute('data-opt')===key.opt):null}
 return [...panel.querySelectorAll(modalFocusSelector)].find(el=>key.attrs.every(([k,v])=>el.getAttribute(k)===v))
}
function closePanel(){
 const modal=$('modal'),p=$('panel'),wasOpen=!modal.hidden,opener=modalOpener,epoch=++modalFocusEpoch;
 modalOpener=null;modal.hidden=true;delete p.dataset.dialogLayout;p.removeAttribute('aria-labelledby');I18N.assign(p,"innerHTML",'');$('garage').inert=false;$('race').inert=false;
 // A custom catalogue/hub may focus its own trigger immediately. Respect that.
 if(wasOpen&&opener)requestAnimationFrame(()=>{
  if(epoch!==modalFocusEpoch||!modal.hidden||!modalFocusable(opener))return;
  if(!modalFocusable(document.activeElement)||document.activeElement===document.body)opener.focus({preventScroll:true})
 })
}
function dialog(name,html,back=closePanel){
 const modal=$('modal'),p=$('panel'),active=document.activeElement,wasOpen=!modal.hidden,prior=wasOpen?modalFocusKey(active,p):null,epoch=++modalFocusEpoch;
 if(!wasOpen)modalOpener=active!==document.body&&modalFocusable(active)?active:null;
 clearKeys();modal.hidden=false;$('garage').inert=true;$('race').inert=true;delete p.dataset.dialogLayout;
 I18N.assign(p,"innerHTML",'<div class="head"><h2 id="gameDialogTitle">'+name+'</h2>'+(back?'<button aria-label="關閉" class="close">'+svg('close')+'</button>':'')+'</div>'+html);
 p.setAttribute('aria-labelledby','gameDialogTitle');
 if(back)p.querySelector('.close').onclick=back;
 p.scrollTop=0;
 requestAnimationFrame(()=>{
  if(epoch!==modalFocusEpoch||modal.hidden||modalFocusable(document.activeElement)&&p.contains(document.activeElement))return;
  const saved=findModalFocus(p,prior);
  const first=modalFocusable(saved)?saved:[...p.querySelectorAll(modalFocusSelector)].find(modalFocusable);
  if(first)first.focus({preventScroll:true});
  else{p.tabIndex=-1;p.focus({preventScroll:true})}
 })
}
document.addEventListener('keydown',e=>{
 if(e.key!=='Tab'||$('modal').hidden)return;
 const p=$('panel'),choices=[...p.querySelectorAll(modalFocusSelector)].filter(modalFocusable);
 if(!choices.length){e.preventDefault();p.tabIndex=-1;p.focus({preventScroll:true});return}
 const i=choices.indexOf(document.activeElement);
 if(i<0||e.shiftKey&&i===0||!e.shiftKey&&i===choices.length-1){
  e.preventDefault();(e.shiftKey?choices[choices.length-1]:choices[0]).focus({preventScroll:true})
 }
},true);
// Only settings and route selection: header/footer stay visible, body scrolls.
function fixedDialog(layout,footer,scroll=0){
 const p=$('panel'),body=document.createElement('div');body.className='dialogBody';
 const children=[...p.children].filter(el=>el!==footer&&!el.classList.contains('head'));
 if(layout==='settings'){
  const controls=document.createElement('section'),help=document.createElement('section');
  controls.className='settingsOptions';help.className='settingsHelp';
  for(const el of children)(el.classList.contains('row')?controls:help).append(el);
  body.append(controls,help);
 }else for(const el of children)body.append(el);
 p.dataset.dialogLayout=layout;footer.classList.add('dialogFooter');p.insertBefore(body,footer);body.scrollTop=scroll;
}
function switchset(tag,opts,num,cls='choices'){
 return '<div class="'+cls+'" id="'+tag+'"'+(tag==='gameLanguage'?' data-i18n-ignore':'')+'>'+opts.map((v,i)=>'<button data-opt="'+i+'"'+(v==='關閉'?' data-i18n-key="ui.toggle.off"':v==='開啟'?' data-i18n-key="ui.toggle.on"':'')+' class="'+(num===i?'on':'')+'">'+v+'</button>').join('')+'</div>'
}
function listen(id,fn){[...$(id).children].forEach((v,i)=>v.onclick=()=>fn(i))}
// Route selection is a transaction: tabs and choices edit only this draft.
function openTracks(){
 const draft={mode:pref.mode,track:pref.track,lapsTarget:validLapCount(pref.lapsTarget),level:pref.level,aiMixed:pref.aiMixed,special:null,resetCup:false};
 const cancel=()=>closePanel();
 function commit(){
  if(draft.mode===2&&draft.resetCup)pref.savedCup=null;
  Object.assign(pref,{mode:draft.mode,track:draft.track,lapsTarget:draft.lapsTarget,level:draft.level,aiMixed:draft.aiMixed});
  persist();eventLabel();closePanel();
  if(draft.special!==null){enableSound();startRace(null,draft.special)}
 }
 function render(){
  const scroll=$('panel').dataset.dialogLayout==='routes'?$('panel').querySelector('.dialogBody')?.scrollTop||0:0;
  const mode=draft.mode,savedCup=mode===2&&!draft.resetCup?pref.savedCup:null;
  const lapChoice=mode===0||mode===2?(savedCup?'<p>已保存巡迴賽：每站 '+validLapCount(savedCup.lapsTarget)+' 圈。重新開賽才能變更。</p>':'<div class="row"><b>每場圈數</b></div>'+switchset('lapPick',LAP_OPTIONS.map(v=>v+' 圈'),LAP_OPTIONS.indexOf(draft.lapsTarget))):'';
  const aiChoice=(mode===0||mode===2)&&!savedCup?'<div class="row"><b>AI 對手難度</b></div>'+switchset('raceAiPick',['混合隨機','入門','挑戰','高手'],draft.aiMixed?0:draft.level+1):'';
  dialog('選擇賽事',switchset('typePick',modes.map((label,i)=>i===2?'生涯・巡迴賽':label),mode,'tabs')+'<p>'+['和十二名 AI 車手跑完指定圈數，率先衝過終點。','獨自挑戰單圈紀錄，找出每個彎的最佳路線。','跑完三站，依名次取得 10、7、5、3、1 分。總分相同時，比較三站總用時。','不限圈數，沒有對手。沿途衝過測速區、練習甩尾或探索海岸，暫停就能回車庫。'][mode]+'</p>'+lapChoice+aiChoice+'<div id="locations">'+tracks.map((t,i)=>'<button type="button" class="item '+(mode!==2&&draft.special===null&&draft.track===i?'on':'')+'"'+(mode===2?' disabled':'')+'>'+trackIcon(t)+'<span class="detail"><strong>'+t.name+'</strong><small>'+t.weather+' · '+(t.L/1000).toFixed(2)+' km</small></span><span class="mono">'+(mode===2?'第 '+(i+1)+' 站':fmt(pref.bests[i]))+'</span></button>').join('')+'</div><div class="actions">'+(savedCup?'<button class="secondary" id="newcup">重新開賽</button>':'')+'<button class="secondary" id="routeCancel">取消</button><button class="primary" id="accept">'+(draft.special!==null?'確定並出發':'確定')+'</button></div>',cancel);
  listen('typePick',i=>{draft.mode=i;draft.special=null;if(i!==2)draft.resetCup=false;render()});
  if($('lapPick'))listen('lapPick',i=>{draft.lapsTarget=LAP_OPTIONS[i];render()});
  if($('raceAiPick'))listen('raceAiPick',i=>{draft.aiMixed=i===0;if(i>0)draft.level=i-1;render()});
  if(mode!==2)listen('locations',i=>{draft.track=i;draft.special=null;render()});
  $('accept').onclick=commit;$('routeCancel').onclick=cancel;
  if(mode!==2){
   const trialButton=document.createElement('button');trialButton.className='secondary'+(draft.special===true?' on':'');trialButton.id='speedTrial';I18N.assign(trialButton,"textContent",'極速試驗場・4 km 直線');$('locations').after(trialButton);trialButton.onclick=()=>{draft.special=true;render()};
   const longList=document.createElement('div');longList.className='long-route-list';
   I18N.assign(longList,"innerHTML",'<h3>長程公路 · 本機賽事</h3>'+longRoutes.map(t=>'<button type="button" class="item '+(draft.special===t?'on':'')+'">'+trackIcon(t)+'<span class="detail"><strong>'+t.name+'</strong><small>'+t.weather+' · '+(t.L/1000).toFixed(2)+' km</small></span><span>▶</span></button>').join(''));
   trialButton.after(longList);[...longList.querySelectorAll('button')].forEach((b,i)=>b.onclick=()=>{draft.special=longRoutes[i];render()});
   // Sprint routes are competitive or time-trial only, never cruise.
   if(mode!==3){
    const sprintList=document.createElement('div');sprintList.className='long-route-list sprint-route-list';I18N.assign(sprintList,"innerHTML",'<h3>單程地圖・本機競賽</h3>'+sprintRoutes.map(t=>'<button type="button" class="item '+(draft.special===t?'on':'')+'">'+trackIcon(t)+'<span class="detail"><strong>'+t.name+'</strong><small>起終點不同・'+(t.finishDistance/1000).toFixed(2)+' km</small></span><span>→</span></button>').join(''));longList.after(sprintList);[...sprintList.querySelectorAll('button')].forEach((b,i)=>b.onclick=()=>{draft.special=sprintRoutes[i];render()});
   }
  }
  if($('newcup'))$('newcup').onclick=()=>{
   dialog('重新開賽','<p>要清除尚未結束的巡迴賽進度嗎？個人紀錄會保留。返回選擇賽事後按「確定」才會清除。</p><div class="actions"><button class="secondary" id="cancel">取消</button><button class="primary" id="confirm">重新開賽</button></div>',cancel);
   $('cancel').onclick=render;$('confirm').onclick=()=>{draft.resetCup=true;render()}
  };
  fixedDialog('routes',$('accept').parentElement,scroll);
 }
 render()
}
$('event').onclick=openTracks;
let fpsStart=0,fpsFrames=0,fpsRead=0;
function drawStats(now){
 const box=$('perf');box.hidden=!pref.fps;
 if(!pref.fps)return;
 if(!fpsStart){fpsStart=now;fpsFrames=0;I18N.assign(box,"textContent",'… FPS')}
 else if(++fpsFrames&&now-fpsStart>=600){fpsRead=round(1000*fpsFrames/(now-fpsStart));fpsStart=now;fpsFrames=0;
  I18N.assign(box,"textContent",fpsRead+' FPS   ·   '+(ready?'WebGL':'2D')+'   '+renderSize())}
}
function renderSize(){let el=ready?screenEl:layer;return el.width+' × '+el.height}
function gpuInfo(){
 if(!ready)return '2D 相容模式';
 try{let ext=gl.getExtension('WEBGL_debug_renderer_info');if(ext)return 'WebGL  ·  '+String(gl.getParameter(ext.UNMASKED_RENDERER_WEBGL)).replace(/ANGLE \(([^,]*),/,'').replace(/Direct3D.*/,'')}
 catch{}
 return 'WebGL  ·  裝置未提供顯卡名稱'
}
function refreshRayStatus(){
 const el=$('rayStatus');if(!el)return;
 const r=typeof rtStatus==='function'?rtStatus():null;
 const label='光追　'+(!pref.rayTrace?'已關閉':pref.quality!==4?'需要最高畫質':r?.active?(r.scene==='garage'?'車庫：三角網格主燈陰影':'賽道：運算中（'+r.cars+' 台車）'):r?.state==='unsupported'?'裝置不支援，使用一般渲染':r?.state==='error'?'載入失敗，使用一般渲染':r?.state==='geometry'?'目前車輛網格不符，使用一般渲染':r?.state==='loading'?'正在載入加速資料':'準備中');
 if(I18N.canonical(el,"textContent")!==label)I18N.assign(el,"textContent",label);
}
function config(back=closePanel){
 const scroll=$('panel').dataset.dialogLayout==='settings'?$('panel').querySelector('.dialogBody')?.scrollTop||0:0;
 const row=(label,key,opt,n)=>'<div class="row"><span>'+label+'</span>'+switchset(key,opt,n)+'</div>';
 dialog('遊戲設定',row('遊戲語言','gameLanguage',I18N.names,I18N.index())+'<div class="row"><span>全螢幕</span><div class="choices"><button id="settingsFullscreen" type="button">開啟全螢幕</button></div></div>'+row('畫質','quality',['低','中','高','極高','最高'],pref.quality)+row('混合光線追蹤（最高畫質）','rayTraceToggle',['關閉','開啟'],+(pref.rayTrace&&pref.quality===4))+row('視角','cam',['追車','廣角',(sim?.me?.model?.i??pref.car)===24?'第一人稱座艙':'引擎蓋'],pref.camera)+row('音效','snd',['關閉','開啟'],+pref.sound)+
 row('真實物理（實驗）','realPhysics',['關閉','開啟'],+!!pref.rigidTest)+row(pref.touchMode===0?'一般油門（非 TouchDrive）':'油門','driveStyle',['手動','自動'],+pref.auto)+row('觸控駕駛模式','touchDriveMode',['TouchDrive','重力感應','點擊轉向'],pref.touchMode)+'<div class="row"><span>觸控按鍵配置</span><div class="choices"><button id="touchLayoutSettings">自訂大小與位置</button></div></div>'+(pref.touchMode===1?row('重力感應靈敏度','tiltSensitivity',['低','中','高'],pref.tiltSensitivity)+'<div class="row"><span>重力感應校正</span><div class="choices"><button id="tiltCalibration">啟用／校正</button></div></div>':'')+row('顯示 FPS','perfToggle',['關閉','開啟'],+!!pref.fps)+'<div class="row"><span>背景音樂</span><div class="choices"><button id="radioSettings">車載音樂</button></div></div><p class="device"><span id="renderDebug" hidden><b id="resolution"></b><br><span id="renderer"></span><br></span><span id="rayStatus"></span></p>'+
 '<p><b>混合光線追蹤（實驗）</b>　加強車庫主燈陰影、賽道附近車輛與路面的光線效果。使用一般渲染搭配局部光線追蹤，並非完整硬體光追；不相容時會回退。<br><a href="lab/raytrace/?w=640&amp;mesh=medium&amp;spp=24" target="_blank" rel="noopener" style="color:inherit">獨立 WebGPU 車庫光追展示</a></p><p><b>真實物理</b>　開啟後以實際物理引擎進行全部離線賽事，自由掉頭、倒車與真實碰撞。多人連線仍使用原本伺服器，直至新版驗證完成。<br></p><p><b>操作</b>　左右方向鍵或 A、D 轉向，按住空白鍵配合轉向甩尾，放開後出彎加速。手動油門用 W 或 ↑，Shift 使用氮氣，S 或 ↓ 煞車，C 換視角，Esc 暫停。</p><p><b>觸控</b>　TouchDrive：自動加速與車道輔助，左右滑動選車道。重力感應：傾斜手機轉向，左半螢幕甩尾、右半螢幕按住氮氣。點擊轉向：左半螢幕／右半螢幕轉向，另有甩尾與氮氣控制。未允許感應時仍可使用方向鍵。藍色晶體補充氮氣，藍色加速帶衝刺，橘色斜坡飛躍。</p><div class="actions">'+(!sim?'<button class="secondary" id="againMovie">重播開場影片</button>':'')+'<button class="primary" id="done">完成</button></div>',back);
 $('renderDebug').hidden=new URLSearchParams(location.search).get('debug')!=='1';
 const languageGroup=$('gameLanguage');languageGroup.dataset.i18nIgnore='';languageGroup.setAttribute('role','group');I18N.attr(languageGroup,'aria-label','選擇介面語言');
 [...languageGroup.children].forEach((button,i)=>{button.setAttribute('lang',I18N.locales[i]);button.setAttribute('aria-pressed',String(i===I18N.index()));button.onclick=()=>{I18N.choose(I18N.locales[i]);[...languageGroup.children].forEach((child,j)=>{child.classList.toggle('on',i===j);child.setAttribute('aria-pressed',String(i===j))})}});
 I18N.assign($('renderer'),"textContent",gpuInfo()+' · '+qualityProfile().label+(pref.quality===4?' · '+ '高階硬體目標':''));I18N.assign($('resolution'),"textContent",'渲染解析度　'+renderSize());
 refreshRayStatus();
 $('settingsFullscreen').onclick=toggleFullscreen;syncFullscreenButton();
 $('radioSettings').onclick=()=>radio.show(()=>config(back));$('touchLayoutSettings').onclick=()=>openTouchLayoutEditor(()=>config(back));
 const credits=document.createElement('button');credits.className='secondary';credits.id='assetCredits';I18N.assign(credits,"textContent",'關於・模型授權');$('done').parentElement.insertBefore(credits,$('done'));credits.onclick=()=>{dialog('模型來源及授權',"<p><b>PULSE LT / LC-LMDH</b><br>原始模型 <a href=\"https://sketchfab.com/3d-models/porsche-963-lmdh-hypercar-d786aa263a804254aa92543dda11dba0\" target=\"_blank\" rel=\"noopener\">Porsche 963 LMDh Hypercar</a>，作者 <a href=\"https://sketchfab.com/kilianhoffmann13\" target=\"_blank\" rel=\"noopener\">kilianhoffmann13</a>。採用 <a href=\"https://creativecommons.org/licenses/by/4.0/\" target=\"_blank\" rel=\"noopener\">CC BY 4.0 國際授權</a>。</p><p>LibreCorsa 衍生版本 LC-LMDH：優化、重新塗裝、移除原有塗裝編號與標誌、獨立車輪和轉向組件、移除空氣千斤頂動畫。<a href=\"https://github.com/librecorsa/librecorsa/blob/main/CREDITS.md\" target=\"_blank\" rel=\"noopener\">LibreCorsa 授權來源</a>。</p><p>天馳修改：轉換座標與遊戲網格格式、分級簡化、保留材質 UV、煞車卡鉗與虛構車牌、車輪尺寸對應物理、重新繪製預覽。不代表原作者、Porsche 或 LibreCorsa 贊助或認可本遊戲。</p><p><b>BMW X5 G05</b><br>BMW Car IT GmbH / BMW, <a href=\"https://github.com/bmwcarit/digital-car-3d/releases/tag/v1.0.0\" target=\"_blank\" rel=\"noopener\">digital-car-3d v1.0.0</a> · <a href=\"https://creativecommons.org/licenses/by/4.0/\" target=\"_blank\" rel=\"noopener\">CC BY 4.0</a>。本遊戲修改模型LOD、輪罩、材質映射及估算碰撞/懸吊；非BMW官方認證。原模車牌固定（玩家名牌仍可修改），僅原廠輪圈。性能為工程估算。</p><p><b>BMW M3 E30</b><br>Martin Trafas (Bexxie/TinoD2), <a href=\"https://sketchfab.com/3d-models/free-bmw-m3-e30-ac3c7013434e403e8faff87948caf422\" target=\"_blank\" rel=\"noopener\">[FREE] BMW M3 E30</a> · <a href=\"https://creativecommons.org/licenses/by/4.0/\" target=\"_blank\" rel=\"noopener\">CC BY 4.0</a>。由 auto-atlas 衍生來源重新編組車輪、修正內輪罩及卡鉗、LOD、材質和遊戲物理。工程估算，非 BMW 官方認證；原廠輪圈、後車牌。原外殼相連，未實裝可拆車身板件。</p><div class=\"actions\"><button class=\"primary\" id=\"creditsBack\">返回設定</button></div>",()=>config(back));$('creditsBack').onclick=()=>config(back)};
 if($('againMovie'))$('againMovie').onclick=()=>{closePanel();introFilm.show(true)};
 listen('realPhysics',i=>{pref.rigidTest=!!i;persist();config(back);toast(pref.rigidTest?'下次開始將使用真實物理':'下次開始將使用經典物理')});
 listen('touchDriveMode',i=>{pref.touchMode=i;touchLane=sim?limit(round(sim.me.x/4.5),-1,1):0;clearKeys();if(i===1)requestTilt();else resetTilt();applyTouchMode();if(sim){controls();resize();viewRace(sim,0)}persist();config(back)});
 if($('tiltCalibration'))$('tiltCalibration').onclick=()=>requestTilt();
 if($('tiltSensitivity')){
  const group=$('tiltSensitivity');group.setAttribute('role','group');I18N.attr(group,'aria-label','重力感應靈敏度');
  [...group.children].forEach((button,i)=>button.setAttribute('aria-pressed',String(i===pref.tiltSensitivity)));
  listen('tiltSensitivity',i=>{setTiltSensitivity(i);persist();config(back)});
 }
 listen('driveStyle',i=>{pref.auto=!!i;if(sim){controls();resize();viewRace(sim,0)}persist();config(back)});
 listen('perfToggle',i=>{pref.fps=!!i;fpsStart=0;persist();config(back)});
 listen('rayTraceToggle',i=>{pref.rayTrace=!!i;if(i)pref.quality=4;renderScale=1;lowTime=fastTime=0;light=false;persist();resize();if(sim){viewRace(sim,0);if(pref.quality>=4&&sim.rigid&&sim.me.model.i===0)prepareVantaWingPrototype().then(()=>{if(sim)viewRace(sim,0)}).catch(()=>{})}config(back)});
 listen('quality',i=>{pref.quality=i;renderScale=1;lowTime=fastTime=0;light=false;persist();resize();if(sim){viewRace(sim,0);if(pref.quality>=4&&sim.rigid&&sim.me.model.i===0)prepareVantaWingPrototype().then(()=>{if(sim)viewRace(sim,0)}).catch(()=>{})}config(back)});
 listen('cam',i=>{pref.camera=i;persist();config(back)});
 listen('snd',i=>{pref.sound=!!i;setSound();if(pref.sound)enableSound();persist();config(back)});$('done').onclick=back;
 fixedDialog('settings',$('done').parentElement,scroll);
}
$('settings').onclick=()=>config();
function showRecords(message=''){
 dialog('車手紀錄','<div class="driverResults"><div class="driverStats"></div><div class="recordLaps"><p><b>各賽道最快圈速</b></p>'+tracks.map((t,i)=>'<div class="item recordLap">'+trackIcon(t)+'<span>'+t.name+'</span><span class="mono">'+fmt(pref.bests[i])+'</span></div>').join('')+'</div></div>'+
  '<div class="saveFiles"><div class="choices"><button id="saveExport">匯出存檔</button><button id="saveImport">匯入存檔</button><button id="saveRestore" hidden>復原備份</button></div><input id="saveFile" type="file" accept=".json,application/json" hidden><p id="saveNote" role="status"></p></div>');
 for(const [label,value] of [['完賽場次',pref.total],['單場勝利',pref.wins],['巡迴賽冠軍',pref.crowns],['最速紀錄',pref.top+' km/h'],['飛躍次數',pref.jumps]]){
  const row=document.createElement('div'),name=document.createElement('span'),stat=document.createElement('b');
  row.className='row';I18N.assign(name,"textContent",label);stat.className='mono';I18N.assign(stat,"textContent",value);
  row.append(name,stat);$('panel').querySelector('.driverStats').append(row)
 }
 if(!pref.total&&!pref.wins&&!pref.crowns&&!pref.top&&!pref.jumps&&!Object.values(pref.bests||{}).some(Boolean)){
  const guide=document.createElement('p');guide.id='recordsGuide';I18N.assign(guide,"textContent",'還沒有比賽紀錄。回到車庫選擇賽事，跑完第一場比賽就會留下紀錄。');$('panel').querySelector('.driverResults').before(guide)
 }
 const note=$('saveNote'),input=$('saveFile');
 I18N.assign(note,"textContent",message||'可用 JSON 檔在裝置間搬移紀錄與設定。自訂音檔留在原裝置。');
 try{$('saveRestore').hidden=localStorage.getItem(backupKey)===null}catch{}
 $('saveExport').onclick=()=>{
  try{
   const save=readPortableSave(JSON.stringify({...pref,paint})),link=document.createElement('a');
   const url=URL.createObjectURL(new Blob([JSON.stringify(save,null,2)],{type:'application/json'}));
   link.href=url;link.download='天駛-'+save.plate+'.json';
   document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),30000);
   I18N.assign(note,"textContent",'已建立存檔，請將 JSON 檔保存在安全的位置。')
  }catch{I18N.assign(note,"textContent",'無法匯出目前的存檔。')}
 };
 $('saveImport').onclick=()=>input.click();
 input.onchange=async()=>{
  const file=input.files[0];input.value='';if(!file)return;
  if(!file.size||file.size>saveFileLimit){I18N.assign(note,"textContent",'請選擇大小在 64 KB 以內的非空白 JSON 存檔。');return}
  try{
   const save=readPortableSave(await file.text());
   if(input.isConnected)previewSave(save)
  }catch{I18N.assign(note,"textContent",'無法讀取這份存檔。請確認檔案是《天駛》的 JSON 存檔。')}
 };
 $('saveRestore').onclick=()=>{
  try{
   const backup=localStorage.getItem(backupKey);
   previewSave(readPortableSave(backup),backup)
  }catch{I18N.assign(note,"textContent",'無法讀取本機備份。')}
 }
}
function previewSave(save,backup=null){
 let original;
 try{original=localStorage.getItem(saveKey)}catch{I18N.assign($('saveNote'),"textContent",'瀏覽器無法讀取本機存檔。');return}
 const restoring=backup!==null,action=restoring?'復原':'匯入';
 const cancel=()=>{showRecords();$(restoring?'saveRestore':'saveImport').focus()};
 dialog(restoring?'復原備份':'匯入存檔','<dl id="saveSummary"></dl><p id="replaceNote" role="status"></p><div class="actions"><button class="secondary" id="saveCancel">取消</button><button class="primary" id="saveConfirm">確認'+action+'</button></div>',cancel);
 const cup=save.savedCup,colors=save.paint.filter((color,i)=>color!==carlist[i].color.toUpperCase()).length;
 for(const [name,value] of [
  ['車牌',save.plate],['座駕',carlist[save.car].full],['自訂烤漆',colors+' 輛'],['常用車位',save.quickCars.filter(id=>id!==null).length+' / '+QUICK_CAR_SLOTS],
  ['完賽／勝利',save.total+' 場／'+save.wins+' 場'],['最佳圈速',Object.keys(save.bests).length+' 條賽道'],
  ['巡迴賽',cup?'第 '+(cup.round+1)+' 站待賽':'無進行中賽事'],
  ['背景音樂',save.bgm?'開啟 · '+Math.round(save.vol*100)+'%':'關閉']
 ]){
  const term=document.createElement('dt'),detail=document.createElement('dd');
  I18N.assign(term,"textContent",name);I18N.assign(detail,"textContent",value);$('saveSummary').append(term,detail)
 }
 const note=$('replaceNote');
 I18N.assign(note,"textContent",restoring?'確認後，這份備份會取代目前紀錄與設定。':'確認後將取代目前紀錄與設定。本機保留最近一次匯入前的紀錄，可選「復原備份」還原。');
 $('saveCancel').onclick=cancel;$('saveCancel').focus({preventScroll:true});
 $('saveConfirm').onclick=()=>{
  try{
   if(localStorage.getItem(saveKey)!==original||(restoring&&localStorage.getItem(backupKey)!==backup)){
    showRecords('本機紀錄已變更。請重新選擇存檔或備份。');return
   }
   if(restoring)localStorage.setItem(saveKey,backup);
   else{
    const current=original??JSON.stringify({...pref,paint});
    readPortableSave(current);
    replacePortableSave(localStorage,current,JSON.stringify(save))
   }
  }catch{I18N.assign(note,"textContent",'儲存失敗，目前紀錄仍保留。請確認瀏覽器允許儲存且有足夠空間。');return}
  pref=save;paint=save.paint.slice();I18N.assign($('plateLabel'),"textContent",pref.plate);
  select(pref.car,false);setSound();resize();radio.use('lobby');gridMovie.warm();
  showRecords(restoring?'已復原本機備份。':'已匯入存檔。選「復原備份」可還原這次匯入前的紀錄。');
  $('saveRestore').focus({preventScroll:true})
 }
}
$('trophy').onclick=()=>showRecords();

function controls(){
 // Explicit TouchDrive is automatic on every device. The ordinary pedal
 // preference is preserved for the other driving modes.
 if(!sim.online)sim.manual=sim.track.speedTrial||pref.touchMode===0?false:!pref.auto;
 $('race').classList.toggle('manual',sim.manual);$('recover').hidden=!sim.rigid?.requestRecovery;
 $('race').classList.toggle('cruise',sim.mode===3);applyTouchMode();
 bindings.KeyW=bindings.ArrowUp='throttle';
 const tip=(keys,label)=>'<span class="keyTipGroup">'+keys.map(k=>'<kbd>'+k+'</kbd>').join('')+'<span>'+label+'</span></span>';
 I18N.assign($('keyTips'),"innerHTML",tip(['A','D'],'轉向')+(sim.manual?tip(['W'],'油門'):'')+tip(['S'],'煞車')+tip(['空白鍵'],'甩尾')+tip(['Shift'],'氮氣')+tip(['C'],'鏡頭')+(sim.rigid?tip(['B'],'倒車')+tip(['R','T'],'重置'):''))
}
let rigidLoading=null;
// 新物理試玩（?physics=next，調手感面板加 &tune=1）。沒有這個參數時以下都不作用。只有 VANTA＋落日海灣、沒有對手。
const nextTrial=new URLSearchParams(location.search).get('physics')==='next',nextTune=nextTrial&&new URLSearchParams(location.search).get('tune')==='1';
if(nextTrial)pref.car=18; // 一進來是番茄炒蛋；之後在車庫選哪台開哪台
let nextOn=nextTrial,nextLoading=null,nextCost=0;
function loadNextRuntime(){
 return nextLoading??=['next/physics-next.js','next/trial.js'].reduce((p,src)=>p.then(()=>new Promise((ok,no)=>{const e=document.createElement('script');e.src=src+'?t='+Date.now();e.onload=ok;e.onerror=()=>no(Error('Next physics missing'));document.head.append(e)})),Promise.resolve()).then(()=>window.TianshiNext.warm()).catch(e=>{nextLoading=null;throw e});
}
// 試玩時暫時換成 VANTA、落日海灣、單人，不寫進玩家的存檔
function startRace(...a){
 if(!nextTrial||a[0])return startRaceCore(...a);
 const keep={car:pref.car,track:pref.track,mode:pref.mode,rigidTest:pref.rigidTest};cup=null;Object.assign(pref,{car:pref.car,track:0,mode:1,rigidTest:true});
 // &map=test：測試場，固定白天晴天
 const field=new URLSearchParams(location.search).get('map')==='test'&&window.TianshiField;
 if(field){nextOn=true;try{return startRaceCore(null,testTrack??=field.makeTrack(),{time:'day',weather:window.TianshiRain?'rain':'clear',seed:7})}finally{Object.assign(pref,{car:keep.car,track:keep.track,mode:keep.mode,rigidTest:keep.rigidTest})}}
 try{return startRaceCore(null,false,a[2]??null)}finally{Object.assign(pref,{car:keep.car,track:keep.track,mode:keep.mode,rigidTest:keep.rigidTest})}
}
let testTrack=null;
/** 試玩用：切換下雨（nxWeather） */
function toggleRain(){if(!nextTrial||state!=='racing'||!sim)return;const on=!(sim.rigid?.world?sim.rigid.world.handling.wet:window.TianshiRain??sim.raceEnvironment?.weather==='rain'),e=sim.raceEnvironment;window.TianshiRain=on;toast(on?'下雨了，抓地變弱':'雨停了');startRace(null,false,{time:e?.time||'day',weather:on?'rain':'clear',seed:e?.seed??7})}
function switchPhysics(){if(sim?.track.field){toast('測試場只有新物理');return}if(!nextTrial||state!=='racing'||!sim||!ready)return;nextOn=!nextOn;toast(nextOn?'切到新物理':'切到舊物理');startRace(null,false,sim.raceEnvironment)}
function loadRigidRuntime(){
 if(window.TianshiRigid)return Promise.resolve(window.TianshiRigid);
 if(rigidLoading)return rigidLoading;
 rigidLoading=assets.read('media/physics0.bin',true).then(bytes=>new Promise((resolve,reject)=>{
  const url=URL.createObjectURL(new Blob([bytes],{type:'application/javascript'})),script=document.createElement('script');
  const done=()=>{script.remove();URL.revokeObjectURL(url)};
  script.onload=()=>{done();Promise.resolve(window.TianshiRigidReady).then(value=>{if(!value)throw Error('Physics unavailable');resolve(value)}).catch(reject)};
  script.onerror=()=>{done();reject(Error('Physics download failed'))};script.src=url;document.head.append(script)
 })).catch(e=>{rigidLoading=null;throw e});
 return rigidLoading
}
function begin(){
 if(typeof radio==='undefined')return;
 enableSound();
 if(nextTrial){startRace();return}
 if(pref.mode===2){
  if(pref.savedCup)cup=pref.savedCup;
  else{
   const lineup=randomRaceLineup(carlist[pref.car],livery(carlist[pref.car],paint[pref.car],pref.plate,pref.nitroUpgrades[pref.car]),Math.random,OFFLINE_AI_OPPONENTS,pref.aiMixed?null:[0,2,4][pref.level]);
   cup={round:0,car:pref.car,lapsTarget:validLapCount(pref.lapsTarget),level:pref.aiMixed?1:pref.level,roster:lineup?lineup.map(v=>v.model):raceGrid(carlist[pref.car]),drivers:carlist.map(()=>({pts:0,time:0})),...(lineup?{lineup}:{})};
   pref.savedCup=cup;persist();
  }
  if(pref.car!==cup.car){select(cup.car);toast('巡迴賽沿用 '+carlist[cup.car].full)}
 }else cup=null;
 startRace()
}
$('start').onclick=begin;
let raceLoadSerial=0;
const raceLoadingUI=document.createElement('section');
raceLoadingUI.id='raceLoading';raceLoadingUI.hidden=true;raceLoadingUI.setAttribute('role','status');
I18N.assign(raceLoadingUI,"innerHTML",'<div class="loadTitle"><strong>正在準備比賽</strong><span id="raceLoadValue">0%</span></div><div class="loadRail"><i></i></div><div class="loadFooter"><span id="raceLoadDetail">準備起跑車陣</span><button id="raceLoadCancel" type="button">取消</button></div>');
$('race').append(raceLoadingUI);
function showRaceLoading(detail='準備起跑車陣',fraction=0){
 raceLoadingUI.hidden=false;$('race').classList.add('assetLoading');
 I18N.assign($('raceLoadDetail'),"textContent",detail);I18N.assign($('raceLoadValue'),"textContent",Math.round(fraction*100)+'%');raceLoadingUI.querySelector('i').style.width=Math.round(fraction*100)+'%';
}
function clearRaceLoading(){raceLoadingUI.hidden=true;$('race').classList.remove('assetLoading')}
$('raceLoadCancel').onclick=()=>{if(sim?.online)online.leave();else garage()};
function renderRaceLoading(now){
 if(!sim?.loadingScene||!sim.loadRenderable||document.hidden)return;
 if(now-(sim.loadFrameAt||0)<32)return;
 sim.loadFrameAt=now;sim.loadingCameraStarted??=now;sim.loadingClock=(now-sim.loadingCameraStarted)/1000;
 viewRace(sim,0);
}
function activatePreparedRace(s,count=null){
 if(sim!==s||state!=='loading'||!s.assetsReady)return false;
 s.loadingScene=false;if(count!==null)s.count=count;
 clearRaceLoading();clearKeys();state='racing';document.body.dataset.screen=state;radio.use('race');
 elapsed=0;s.lastShot=null;hud(s);viewRace(s,0);last=performance.now();
 if(!s.online&&!s.loadingReal)gridMovie.start(s);
 if(s.count>0)sfx('tick');return true;
}
async function startRaceCore(netRace=null,trial=false,environmentOverride=null,replayLineup=null,holdForRoom=false,lapsOverride=null){
 if(state==='loading')return null;
 pref.track=legacyTrackIndex(pref.track);
 if(!netRace?.online)netRace=null;else cup=null;
 trial=!netRace&&trial;if(trial)cup=null;
 const requestedReal=!netRace&&(trial||pref.rigidTest);
 // An explicitly unavailable WebGL context can still run the tested Classic
 // renderer. Never change the saved physics preference or silently downgrade
 // a live/temporarily lost 3D context. The precision speed test requires 3D.
 const noWebGL=!ready&&!gl;
 if(requestedReal&&!ready&&!noWebGL){toast('3D 尚未準備好。請稍候或重新整理；亦可在設定關閉真實物理。');return}
 if(requestedReal&&noWebGL&&trial===true){toast('極速試驗場需要 WebGL 3D；仍可選擇一般 2D 賽道、競速或巡航。');return}
 const fallback2D=!!requestedReal&&noWebGL,real=!!requestedReal&&!fallback2D;
 if(fallback2D)toast('此瀏覽器無法使用 WebGL，這場使用 2D 經典物理；原設定保留。');

 const ticket=++raceLoadSerial;
 if(sim?.rigid)sim.rigid.dispose();clearDamageGeometry();document.body.classList.remove('post-finish');
 renderScale=1;light=false;lowTime=fastTime=0;fpsStart=0;fpsFrames=0;$('perf').hidden=true;
 closePanel();clearKeys();touchLane=0;resetTilt();state='loading';if(typeof carParts!=='undefined')carParts.reset();let t=netRace?.track||(trial?.longRoute||trial?.field?trial:trial?speedTrialTrack:tracks[cup?cup.round:pref.track]);
 const selected=carlist[pref.car],look=livery(selected,paint[pref.car],pref.plate,pref.nitroUpgrades[pref.car]);
 const competitive=!netRace&&!cup&&pref.mode!==1&&pref.mode!==3&&(!trial||trial?.sprint);
 const lineup=cup?.lineup||validRaceLineup(replayLineup,selected)||(competitive?randomRaceLineup(selected,look,Math.random,OFFLINE_AI_OPPONENTS,pref.aiMixed?null:[0,2,4][pref.level]):null);
 const roster=cup?.roster||(lineup?lineup.map(v=>v.model):pref.aiMixed?undefined:raceGrid(carlist[pref.car]));
 sim=netRace||newRace(carlist[pref.car],t,trial?.sprint?(pref.mode===1?1:0):trial?.longRoute?(pref.mode===0?0:pref.mode===1?1:3):trial?3:real&&pref.mode===3?0:pref.mode,cup?cup.level:pref.level,roster,livery(carlist[pref.car],paint[pref.car],pref.plate,pref.nitroUpgrades[pref.car]),lineup,cup?.lapsTarget??lapsOverride??(pref.mode===0||pref.mode===2?pref.lapsTarget:1));
 if(fallback2D)sim.compat2D=true;
 if(!netRace&&sim.mode===3&&trial!==true)sim.count=3;
 if(!netRace)sim.raceEnvironment=validRaceEnvironment(environmentOverride)?{time:environmentOverride.time,weather:environmentOverride.weather,seed:environmentOverride.seed}:randomRaceEnvironment();


 // Physical races use live 3-2-1 camera shots; only reduced-motion preference opts out.
 sim.steadyStart=matchMedia('(prefers-reduced-motion: reduce)').matches;

 $('garage').hidden=true;$('race').hidden=false;rasterBay();document.body.dataset.screen=state;
 bay.style.filter=['none','brightness(.44) hue-rotate(248deg) saturate(1.65)','hue-rotate(-22deg) brightness(1.08)'][t.index];
 I18N.assign($('stage'),"title",raceEnvironmentLabel(sim));I18N.assign($('stage'),"innerText",cup?'第 '+(cup.round+1)+' 站':t.name);
 $('keyTips').style.opacity=1;
 I18N.assign($('record'),"innerText",fallback2D?'2D 經典物理（WebGL 不可用）':real?'剛體物理 · 離線測試':pref.mode===3?'自由巡航':pref.bests[t.index]?'PB  '+fmt(pref.bests[t.index]):'');
 elapsed=0;resize();

 const prepared=sim;prepared.loadingScene=true;prepared.loadingReal=real;prepared.loadStarted=performance.now();prepared.assetsReady=false;prepared.loadRenderable=false;
 const ids=[...new Set(prepared.cars.map(c=>c.model.i))],total=ids.length+3;let done=0,degraded=0;const loadDeadline=performance.now()+35000;
 const live=()=>raceLoadSerial===ticket&&sim===prepared&&state==='loading';
 const report=text=>{if(live())showRaceLoading(text,done/total)};
 const finish=text=>{done++;report(text)};
 const bounded=(promise,ms=30000)=>{let timer;return Promise.race([promise,new Promise((_,reject)=>timer=setTimeout(()=>reject(Error('LOAD_TIMEOUT')),Math.max(1,Math.min(ms,loadDeadline-performance.now()))))]).finally(()=>clearTimeout(timer))};
 I18N.assign(raceLoadingUI.querySelector('strong'),"textContent",prepared.mode===3?'正在準備巡航':'正在準備比賽');showRaceLoading('載入物理與賽道',0);document.body.dataset.screen=state;radio.dim();
 try{
  if(nextTrial&&real)await bounded(loadNextRuntime());
  if(real&&!nextOn&&!window.TianshiRigid)await bounded(loadRigidRuntime());
  if(!live())return null;
  // Paired physical model only with exact near AND far geometry from the same release.
  if(real&&!(nextTrial&&nextOn)&&ids.includes(1)){
   const pair='kairo-tuck-b5m-0190f621-f2485b9b';
   if(window.TianshiRigid.kairoPairRevision!==pair||!globalThis.crypto?.subtle)throw Error('KAIRO_PAIR_REQUIRED');
   const bytes=await bounded(Promise.all([mesh(1,true),mesh(1,false)]));
   if(!live())return null;
   const hashes=await bounded(Promise.all(bytes.map(async b=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',b)),v=>v.toString(16).padStart(2,'0')).join(''))));
   if(!live())return null;
   if(hashes[0]!=='0190f6215db380dcf599ce96e9143d11bf993662f088c391d589c33cfdef059d'||hashes[1]!=='f2485b9b3ab807654ecae152166b4a00be7806173eb578ac58ab75e41bd77b7a')throw Error('KAIRO_PAIR_MISMATCH');
   prepared.kairoSuspensionRevision=pair;
  }
  if(real&&!(nextTrial&&nextOn)&&ids.includes(25)){
   if(!window.TianshiRigid||window.TianshiRigid.x5PairRevision!=='x5-v7-28dcb531-4b34c7a5-f743e5ac'||!globalThis.crypto?.subtle)throw Error('X5_PAIR_REQUIRED');
   const bytes=await bounded(Promise.all([mesh(25,true),mesh(25,false),assets.read('media/cinema25.bin',true).then(b=>b.arrayBuffer())]));
   if(!live())return null;
   const hashes=await bounded(Promise.all(bytes.map(async b=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',b)),v=>v.toString(16).padStart(2,'0')).join(''))));
   if(!live())return null;
   if(hashes[0]!=='4b34c7a519f1a8518049892f212444d2a3b028b4396b8fbae6b03fe7cd742bde'||hashes[1]!=='f743e5ac1dc1772fe87e38f947a5ef481120300cec00660905ed27b1c663d9da'||hashes[2]!=='28dcb531948e6f3749a4e0d74c18d717ae4990975d447f116f708facf655f254')throw Error('X5_PAIR_MISMATCH');
   prepared.x5PairRevision='x5-v7-28dcb531-4b34c7a5-f743e5ac';
  }
  if(real&&!(nextTrial&&nextOn)&&ids.includes(26)){
   if(!window.TianshiRigid||window.TianshiRigid.e30PairRevision!=='e30-f-6a0d014c-e34c539b-4ebed5b3'||!globalThis.crypto?.subtle)throw Error('E30_PAIR_REQUIRED');
   const bytes=await bounded(Promise.all([mesh(26,true),mesh(26,false),assets.read('media/cinema26.bin',true).then(b=>b.arrayBuffer())]));
   if(!live())return null;
   const hashes=await bounded(Promise.all(bytes.map(async b=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',b)),v=>v.toString(16).padStart(2,'0')).join(''))));
   if(!live())return null;
   if(hashes[0]!=='e34c539bccf08af867ec02936bd500c822570f6c098d20c96aab05690db46abd'||hashes[1]!=='4ebed5b33acad151c03dd9b3f0a21550a85ff1db0ea0e5229cd23471499ed221'||hashes[2]!=='6a0d014c977e2af40939e0edb9a6077f5b66ba7958b5db9f85c2ce4ebeac13ac')throw Error('E30_PAIR_MISMATCH');
   prepared.e30PairRevision='e30-f-6a0d014c-e34c539b-4ebed5b3';
  }
 if(real&&prepared.me.model.i===0){
   try{prepared.vantaWingReady=await bounded(prepareVantaWingPrototype(),12000)}catch(e){prepared.vantaWingReady=false;console.warn('VANTA wing candidate unavailable',e.message)}
   if(!live())return null;
  }
 if(real){try{if(trial===true||pref.mode===3&&!trial?.sprint||trial?.longRoute&&sim.mode===3){sim.mode=3;sim.count=trial===true?0:3}if(nextTrial){sim.mode=3;sim.count=3}sim.rigid=(nextOn?window.TianshiNext:window.TianshiRigid).mode(sim)}catch(e){throw e}}

  finish('物理已準備');controls();
  if(ready){buildWorld(t,raceVisualProfile(prepared));if(scene?.track!==t)throw Error('SCENE_NOT_READY')}
  prepared.loadRenderable=true;finish('賽道已準備');renderRaceLoading(performance.now());
  await Promise.all(ids.map(async id=>{
   try{
    if(ready){
     const entry=buffers[id];if(!entry?.far)throw Error('NO_FAR_MESH');
     if(!entry.near&&!entry.nearUnsupported){const generation=glGeneration;const bytes=await bounded(mesh(id,true));if(!live())return;if(!ready||generation!==glGeneration)throw Error('CONTEXT_LOST');if(!entry.near){if(canUploadMesh(bytes))entry.near=markSurface(upload(bytes),id,'near');else entry.nearUnsupported=true}dirty=true}
     if(entry.nearUnsupported)degraded++;
     if(id===prepared.me.model.i&&pref.quality>=4&&hasCinema(id)&&gl.getExtension('OES_element_index_uint')){
      wantCinema(id);const pending=meshData.get('media/cinema'+id+'.bin');if(pending)try{await bounded(pending)}catch{degraded++}
     }
     if(externalAvailable(id)){
      const rec=externalRecord(id);if(rec){await bounded(rec.load);if(!live())return;const selected=id===prepared.me.model.i,base=(selected&&pref.quality>=4?entry.cinema:null)||entry.near||entry.far;externalFor(id,base,entry,!selected,false);
       // Existing texture budgets determine which maps are mandatory; other
       // external cars retain their authored average materials.
       const deadline=Math.min(loadDeadline,performance.now()+18000);
       while(live()&&performance.now()<deadline){const tier=base===entry.cinema?'cinema':base===entry.near?'near':'far',uv=rec.tiers[tier],mapWait=pref.quality>=2&&selected&&!rec.imageTextures&&!rec.textureFailed;
        if((uv?.buffer||uv?.failed||rec.failed)&&!mapWait)break;
        await new Promise(resolve=>setTimeout(resolve,40));
       }
       if(!rec.tiers[base===entry.cinema?'cinema':base===entry.near?'near':'far']?.buffer||pref.quality>=2&&selected&&!rec.imageTextures)degraded++;
      }
     }
    }else{
     await bounded(Promise.all(viewNames.map((name,k)=>assets.image(angles[k][id],'media/'+name+id+'.webp'))));
    }
   }catch(e){if(!live())return;if(ready&&buffers[id]?.far){degraded++;console.warn('Race model fallback',id,e.message)}else throw e}
   if(live())finish(carlist[id].full+' 已準備')
  }));
  if(!live())return null;
  if(ids.includes(25)){
   if(!globalThis.crypto?.subtle)throw Error('X5_PAIR_REQUIRED');
   const verify=async(key,want)=>{const a=await assets.read(key,true).then(b=>b.arrayBuffer());const h=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',a)),v=>v.toString(16).padStart(2,'0')).join('');if(h!==want)throw Error('X5_PAIR_MISMATCH')};
   const checks=ready?{"media/car25.bin":"4b34c7a519f1a8518049892f212444d2a3b028b4396b8fbae6b03fe7cd742bde","media/far25.bin":"f743e5ac1dc1772fe87e38f947a5ef481120300cec00660905ed27b1c663d9da"}:{"media/dl25.webp":"5c4b74eb8b3a7507744916d410783dddd6d90f9d08929c4c55d526ad82f3997b","media/tint/dl25.webp":"7d5bfb65e5a8e9683e7255709c75478d6b4dd50c523b7e3dfdaf33a64db700f2","media/tl25.webp":"8676e5612b69d511e1b58faf278daa84a197771a2fe0a642adb3c77ee19fdba7","media/tint/tl25.webp":"5251f172f4c7666580bd6ee05c50f29a7cce5875a439e827eb04cdc16fceb5d0","media/tail25.webp":"007be9956393bad3fded32d6d4cb047b905ba6565a70ee6dbf00672eabd6569f","media/tint/tail25.webp":"d6762ff3dead4fe62211da7bb1dacced6026d54aa441651c803d84c0b8008441","media/tr25.webp":"d4fb22b7211084e9195e5eb6d56d6f250c1ac35cbad5cd67579592f2d10d2b14","media/tint/tr25.webp":"ade4eeb90fa0d54b807f8d49af38f4cf2bfe0e36f20dffc27e7d09b03188e7eb","media/dr25.webp":"f27b5d77eb432bb403a8196be956d8ed335afe6b0f2d719b9492ef1341904b2a","media/tint/dr25.webp":"fe41c635de92627fa430d595bd82c2eb0e87a355625b78456ec78d6d5ce2ddda"};
   await bounded(Promise.all(Object.entries(checks).map(([k,v])=>verify(k,v))));if(!live())return null;
   if(ready){const rec=externalRecord(25),entry=buffers[25],selected=prepared.me.model.i===25,base=(selected&&pref.quality>=4?entry.cinema:null)||entry.near||entry.far;
    const tier=base===entry.cinema?'cinema':base===entry.near?'near':'far';const end=Math.min(loadDeadline,performance.now()+8000);
    while(live()&&performance.now()<end){externalFor(25,base,entry,!selected,false);if(rec?.tiers[tier]?.colorBuffer&&(!(selected&&pref.quality>=2)||!rec.textureLoading&&rec.v2Plan?.entries.every(e=>e.indices.every(i=>rec.imageTextures?.[i]))))break;await new Promise(r=>setTimeout(r,40))}
    if(!rec?.tiers[tier]?.colorBuffer||selected&&pref.quality>=2&&(rec.textureLoading||!rec.v2Plan?.entries.every(e=>e.indices.every(i=>rec.imageTextures?.[i]))))throw Error('X5_SOURCE_NOT_READY');
   }
  }
  if(ids.includes(26)){
   if(!globalThis.crypto?.subtle)throw Error('E30_PAIR_REQUIRED');
   const verify=async(key,want)=>{const a=await assets.read(key,true).then(b=>b.arrayBuffer());const h=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',a)),v=>v.toString(16).padStart(2,'0')).join('');if(h!==want)throw Error('E30_PAIR_MISMATCH')};
   const checks=ready?{"media/car26.bin":"e34c539bccf08af867ec02936bd500c822570f6c098d20c96aab05690db46abd","media/far26.bin":"4ebed5b33acad151c03dd9b3f0a21550a85ff1db0ea0e5229cd23471499ed221"}:{"media/dl26.webp":"9d5df5eae91e12f235e40ff56a80d6e2fc4bae8f8fd2b5001e16e8fb4453f9d0","media/tint/dl26.webp":"1d46f6da9353ee957c1c8cd500c6f88b1bd676926e2da944ebac109d1f9a75a4","media/tl26.webp":"0c470e8239fedea8fe6b48f59d45e7c8aef7349a0904878351cae26f79868870","media/tint/tl26.webp":"434ba99eaf2d1bc794781fc51eec4b09d073617afa78578e73fa7d25488ea408","media/tail26.webp":"9e0eef79854b3e50021a49139f531a538753d2bc71f9d64fadc588af540ff572","media/tint/tail26.webp":"7359b26223c96e23fbc1ef66c37429a3ec2358a1eff8c533abc7d12c47d1838a","media/tr26.webp":"73b802ccfa5e01b6b6dffd7ba6baaaa244c2b1b911db389ee40aecc31ec4e51b","media/tint/tr26.webp":"8eaceda563e19a29a42b85f971059fbb05746b02f1ef3c7deaa97b01e86a5d8f","media/dr26.webp":"eeb21856c3c0a39ba431b9f2558787694888fe9fc190326e9217a958d5d5baf7","media/tint/dr26.webp":"461a1fba6fd1a52332aa12e4ad085f9970a1ccc96fa598a3276bfe22790b0041"};
   await bounded(Promise.all(Object.entries(checks).map(([k,v])=>verify(k,v))));if(!live())return null;
   if(ready){const rec=externalRecord(26),entry=buffers[26],selected=prepared.me.model.i===26,base=(selected&&pref.quality>=4?entry.cinema:null)||entry.near||entry.far;
    const tier=base===entry.cinema?'cinema':base===entry.near?'near':'far';const end=Math.min(loadDeadline,performance.now()+8000);
    while(live()&&performance.now()<end){externalFor(26,base,entry,!selected,false);if(rec?.tiers[tier]?.buffer&&(!(selected)||!rec.textureLoading&&rec.v2Plan?.entries.every(e=>e.indices.every(i=>rec.imageTextures?.[i]))))break;await new Promise(r=>setTimeout(r,40))}
    if(!rec?.tiers[tier]?.buffer||selected&&(rec.textureLoading||!rec.v2Plan?.entries.every(e=>e.indices.every(i=>rec.imageTextures?.[i]))))throw Error('E30_SOURCE_NOT_READY');
   }
  }
  if(!ready){await bounded(Promise.all(ids.flatMap(id=>viewNames.map((name,k)=>assets.image(angles[k][id],'media/'+name+id+'.webp')))));if(!live())return null;warmPlayers(prepared.cars)}else if(prepared.count>0)countdownWorld.warm(prepared);
  finish('起跑畫面已準備');
  prepared.assetsReady=true;prepared.loadingDegraded=degraded;report(degraded?'必要資源已就緒（部分使用相容模型）':holdForRoom?'已載入，等待其他玩家':'載入完成');
  if(!holdForRoom)activatePreparedRace(prepared);
  return prepared;
 }catch(e){
  if(!live())return null;
  console.warn('Race preparation failed',e);showRaceLoading('載入失敗，請取消或重試。',done/total);
  if(!holdForRoom){garage();toast('比賽載入失敗，請重試')}
  return null;
 }
}
function garage(){
 raceLoadSerial++;clearRaceLoading();gridMovie.stop();closePanel();clearKeys();if(sim?.rigid)sim.rigid.dispose();clearDamageGeometry();document.body.classList.remove('post-finish');sim=null;cup=null;state='garage';rasterBay();radio.use('lobby');document.body.dataset.screen=state;bay.style.cssText='';$('garage').hidden=false;$('race').hidden=true;dirty=true;select(pref.car);resize();soundFrame()
}
function paused(){
 if(sim?.online){online.pause();return}
 if(!sim||sim.over)return;
 state='pause';gridMovie.pause();soundFrame();radio.dim();dialog('暫停','<p>'+sim.track.name+'　·　'+modes[sim.mode]+'　·　'+fmt(sim.elapsed)+'</p><div class="actions"><button class="primary" id="continue">'+(sim.mode===3?'繼續巡航':'繼續比賽')+'</button></div><div class="actions"><button class="secondary" id="retry">重新開始</button><button class="secondary" id="tune">設定</button><button class="secondary" id="home">回車庫</button></div>',resume);
 $('continue').onclick=resume;$('tune').onclick=()=>config(paused);$('home').onclick=garage;$('retry').onclick=()=>startRace(null,sim?.track.longRoute||sim?.track.sprint?sim.track:!!sim?.track.speedTrial,sim?.raceEnvironment,sim?.raceLineup,false,sim?.lapsTarget)
}
function resume(){if(!sim||sim.over)return;closePanel();clearKeys();state='racing';gridMovie.resume();radio.dim();enableSound();fpsStart=0;last=performance.now();elapsed=0}
$('pause').onclick=paused;
function changeCamera(){pref.camera=((Number.isInteger(pref.camera)?pref.camera:0)+1)%3;persist();const cockpit=[0,18,24].includes(sim?.me?.model?.i??pref.car);toast(pref.camera===0?'追蹤視角':pref.camera===1?'寬廣視角':!ready?'相容模式：暫用追蹤視角':cockpit?'第一人稱座艙':'引擎蓋視角（未有座艙模型）');I18N.attr($('camera'),'aria-label',pref.camera===2?(cockpit?'第一人稱座艙':'引擎蓋視角（未有座艙模型）'):pref.camera===1?'寬廣視角':'追蹤視角')}
$('camera').onclick=changeCamera;
function requestRecovery(){if(state!=='racing'||!sim?.rigid?.requestRecovery||sim.count>0)return;clearRecoveryKeys();sim.rigid.requestRecovery();}
$('recover').onclick=requestRecovery;
// Result rows are observations, never an accelerated simulation of the future.
const RESULT_WAIT=45;
const resultWait=s=>RESULT_WAIT*validLapCount(s.lapsTarget);
function finishRows(s){
 const r=s.resultState,source=r.legacy?r.legacy.cars:s.cars;
 return source.map(c=>({i:c.i,id:c.model.i,finish:c.finish})).sort((a,b)=>(a.finish??Infinity)-(b.finish??Infinity)||a.i-b.i);
}
function finalizeResult(s){
 const r=s.resultState;if(!r||r.closed)return;
 r.closed=true;s.postResultsClosed=true;r.rows=finishRows(s);
 if(r.cup){
  r.rows.forEach((c,i)=>{const a=r.cup.drivers[c.id];if(c.finish!==null){a.pts+=points[i]??0;a.time+=c.finish}else a.dnf=(a.dnf||0)+1});
  r.standings=r.cup.roster.map(id=>({...r.cup.drivers[id],id})).sort((a,b)=>b.pts-a.pts||(a.dnf||0)-(b.dnf||0)||a.time-b.time);
  r.cup.round++;r.final=r.cup.round===3;pref.savedCup=r.final?null:r.cup;
  if(r.final&&r.standings[0].id===r.cup.car)pref.crowns++;
  persist();
 }
}
function resultHTML(s){
 const r=s.resultState,rows=r.closed?r.rows:finishRows(s),isSolo=s.mode===1,mine=r.mine;
 const title=r.final?'錦標賽總排名':r.title;
 const entry=(id,place,label,pts)=>'<div class="score '+(id===r.playerId?'me':'')+'"><span class="mono">'+place+'</span><strong>'+carlist[id].full+(id===r.playerId?' · 你':'')+'</strong><b>'+label+'</b>'+(r.cup?'<small>'+pts+' 分</small>':'')+'</div>';
 let html='<p><b>'+s.track.name+'</b>　'+(s.lapsTarget>1?s.lapsTarget+' 圈總成績 · ':'')+fmt(mine)+(r.pb&&!isSolo?'　個人新紀錄':'')+'</p>';
 if(!isSolo){
  html+=rows.map((c,i)=>entry(c.id,c.finish===null?'—':pad(i+1),c.finish===null?(r.closed?'未完賽 (DNF)':'行駛中'):fmt(c.finish),r.cup?(r.closed?r.cup.drivers[c.id].pts:(r.cup.drivers[c.id].pts+(c.finish===null?0:(points[i]??0)))):0)).join('');
  if(r.final)html+='<p>三場總積分 · 同分先比未完賽次數，再比實際完賽總時間</p>'+r.standings.map((a,i)=>entry(a.id,pad(i+1),(a.dnf===3?'無完賽時間':fmt(a.time))+(a.dnf?' · DNF × '+a.dnf:''),a.pts)).join('');
  if(!r.closed&&rows.some(c=>c.finish===null))html+='<p>'+(r.cup?'等待實際完賽中 · 剩餘 '+Math.max(0,Math.ceil(resultWait(s)-s.postElapsed))+' 秒；離開會將未完成車手列為 DNF。':'其餘車手仍在行駛，通過終點後才顯示成績。')+'</p>';
 }else if(!s.track.longRoute)html+='<div class="row">最佳成績<b class="mono">'+fmt(pref.bests[s.track.index])+'</b></div><div class="row">上次最佳<b class="mono">'+fmt(r.old)+'</b></div>';
 html+='<p>極速 '+round(s.top*3.6)+' km/h　甩尾 '+floor(s.drift)+' m　飛躍 '+s.jumps+' 次</p><div class="actions"><button class="secondary" id="home">返回車庫</button><button class="primary" id="again">'+(r.cup&&!r.final?(!r.closed&&r.cup.round===2?'結算並再跑':'下一場'):'再跑一次')+'</button></div>';
 return {title,html};
}
function refreshResults(s,force=false){
 const r=s.resultState;if(!r)return;
 const rows=finishRows(s),complete=rows.every(c=>c.finish!==null),expired=r.cup&&s.postElapsed>=resultWait(s);
 if(!r.closed&&(complete||expired))finalizeResult(s);
 // Rebuild only after the modal is open and a result/status/countdown changes.
 if(!r.shown)return;
 const signature=JSON.stringify([r.closed,r.final,rows.map(c=>c.finish),r.cup&&!r.closed?Math.max(0,Math.ceil(resultWait(s)-s.postElapsed)):0]);
 if(!force&&signature===r.signature)return;r.signature=signature;
 const {title,html}=resultHTML(s),panel=$('panel'),scroll=panel.scrollTop;
 dialog(title,html,null);panel.scrollTop=scroll;
 $('home').onclick=()=>{finalizeResult(s);garage()};$('again').onclick=()=>{finalizeResult(s);if(s.resultState.cup){begin();return}if(s.raceLineup){startRace(null,s.track.longRoute||s.track.sprint?s.track:false,s.raceEnvironment,s.raceLineup,false,s.lapsTarget);return}startRace(null,s.track.longRoute||s.track.sprint?s.track:false,s.raceEnvironment,null,false,s.lapsTarget)};
}
function endRace(s){
 if(s.resultState||s.track.speedTrial)return;
 state='finish';radio.dim();soundFrame();clearKeys();
 const mine=s.me.finish,t=s.track,old=t.longRoute?Infinity:pref.bests[t.index]??Infinity,isSolo=s.mode===1;
 const rank=s.cars.filter(c=>c.finish!==null&&(c.finish<mine||(c.finish===mine&&c.i===0))).length;
 const pb=!t.longRoute&&validLapCount(s.lapsTarget)===1&&mine<old;
 if(!t.longRoute){pref.top=max(pref.top,round(s.top*3.6));pref.jumps+=s.jumps;pref.total++;
 if(rank===1&&!isSolo)pref.wins++;
 if(pb)pref.bests[t.index]=mine;}
 s.resultState={mine,old,pb,playerId:s.me.model.i,rank,cup,closed:false,shown:false,legacy:null,title:isSolo?(pb?'個人新紀錄':'挑戰完成'):(rank===1?'贏得冠軍':'第 '+rank+' 名')};
 persist();
 document.body.classList.add('post-finish');
 if(s.rigid?.beginPostFinish?.()){elapsed=0}
 else{
  // Classic mode still uses its normal distance/finish engine at real-time dt.
  // Clone cars and race state so the completed player's statistics stay frozen.
  const cars=s.cars.map(c=>({...c}));s.postFinish=true;s.postElapsed=0;elapsed=0;
  s.resultState.legacy={...s,cars,me:cars[0],over:false,rundown:true,finishReferenceD:s.me.d,postElapsed:0};
 }
 refreshResults(s);
 let token=++passId;setTimeout(()=>{if(token!==passId||sim!==s)return;s.resultState.shown=true;refreshResults(s,true)},710)
}
// A reload/navigation away explicitly ends waiting, just like Home/Again.
window.addEventListener('pagehide',()=>{if(state==='finish'&&sim?.resultState?.cup)finalizeResult(sim)});
let lastMap=-10;
function drawMap(s){
 if(s.elapsed>lastMap&&s.elapsed-lastMap<.047)return;lastMap=s.elapsed;
 const el=$('map'),g=el.getContext('2d'),t=s.track;
 g.setTransform(1.3,0,0,1.3,10,13);g.clearRect(-12,-14,300,270);g.beginPath();
 for(let k=0;k<t.N;k+=4){let p=t.pts[k];g.lineTo(p.mx,p.mz)}
 if(t.sprint){const p=t.pts[t.N];g.lineTo(p.mx,p.mz)}else g.closePath();g.strokeStyle='#050819bb';g.lineWidth=11;g.stroke();g.lineWidth=5;g.strokeStyle='#e0edffde';g.stroke();
 g.fillStyle='white';g.fillRect(t.pts[0].mx-6,t.pts[0].mz-6,12,12);if(t.sprint){const f=t.view(t.finishDistance);g.fillStyle='#ff7959';g.fillRect(f.mx-5,f.mz-5,10,10)}
 for(let i=s.cars.length-1;i>=0;i--){
  let c=s.cars[i],p=t.view(c.d);if(c.dnf||c.netAlpha===0)continue;
  g.globalAlpha=c.netAlpha??1;TianshiArrow.draw(g,p.mx,p.mz,TianshiArrow.angle(t,c),i?9:14,i?'#ff4965':'#ffda21',i?1.8:2.4)
 }
 g.globalAlpha=1
}
function hud(s){
 let m=s.me;
 const shot=s.count>0?Math.ceil(s.count):0;
 const cinematic=shot>0&&!s.steadyStart;
 $('race').classList.toggle('gridShots',cinematic);
 $('race').classList.toggle('worldCountdown',shot>0&&countdownWorld.active(s));
 if(cinematic){
  if(s.lastShot!==shot){
   s.lastShot=shot;
   $('centerMsg').classList.remove('pedalHint');
   I18N.assign($('centerMsg'),"innerHTML",'<b>'+shot+'</b><small>'+s.track.name+'　'+(s.track.L/1000).toFixed(2)+' km</small>')
  }
  return
 }
 I18N.assign($('gear'),"textContent",m.gear);
 $('tach').firstElementChild.style.transform='scaleX('+m.rpm+')';
 $('speedo').classList.toggle('upshift',m.rpm>.902);
 let info=s.mode===3?'第 '+(s.laps+1)+' 圈':(pref.bests[s.track.index]?'PB '+fmt(pref.bests[s.track.index]):'');
 if(s.rigid)info='剛體即時 · '+(abs(m.slip)>PI*.5&&m.v>1?'逆向':s.mode===3?'自由駕駛':'檢查點競速');
 if(s.track.longRoute)info=((s.track.sprint?s.track.finishDistance:s.track.L)/1000).toFixed(2)+' km';
 if(s.track.speedTrial)info='MAX '+round(s.top*3.6)+' km/h';
 if(s.online)info=(s.mode===3?'第 '+(s.laps+1)+' 圈 · ':'')+(s.local?'同機練習':(s.ping??'–')+' ms');
 else if(s.points>0||s.combo>0)info+='  '+round(s.points+s.combo)+' PT';
 if(s.mode!==3&&!s.track.speedTrial){const count=validLapCount(s.lapsTarget),done=Number.isInteger(m.lap)?m.lap:s.laps||0;info='第 '+min(count,done+1)+' / '+count+' 圈'+(info?' · '+info:'')}
 if(validRaceEnvironment(s.raceEnvironment))info+=' · '+raceEnvironmentLabel(s);
 if(s.compat2D)info='2D 經典物理 · '+info;
 if(I18N.canonical($('record'),"textContent")!==info)I18N.assign($('record'),"textContent",info);
 let rank=s.mode===3?'<b>'+s.km.toFixed(s.km<10?2:s.km<100?1:0)+'</b> KM':s.mode===1?'<b>1</b> / 1':'<b>'+s.rank+'</b> / '+s.cars.length;if(I18N.canonical($('placing'),"innerHTML")!==rank)I18N.assign($('placing'),"innerHTML",rank);
 I18N.assign($('speed'),"textContent",round(m.v*3.6));I18N.assign($('timer'),"textContent",fmt(m.finish??s.elapsed));
 const tier=m.firing?nitroVisual(m):1;$('race').dataset.nitroTier=String(tier);$('tank').style.width=s.nitro*100+'%';const tankTotal=s.nitroCapacity??nitroCapacityUnits(m.model.i,m.livery?.nitroUpgrade);I18N.assign($('boostIcon'),"title",'氮氣 '+round(s.nitro*tankTotal)+' / '+tankTotal+' U');let progress=limit((s.mode===3?m.d:Number.isFinite(m.raceDistance)?m.raceDistance:s.rigid?s.realProgress:m.d)/((s.track.sprint?s.track.finishDistance:s.track.L)*(s.mode===3?1:validLapCount(s.lapsTarget)))*100,0,100);
 $('metres').style.width=progress+'%';I18N.assign($('progress'),"textContent",floor(progress)+'%');
 let center=!s.over&&s.manual&&m.v<.4&&s.count<=0?(matchMedia('(pointer:coarse),(max-width:900px)').matches?'按住油門':'按 W 起步'):s.over?'FINISH':s.count>0?min(3,Math.ceil(s.count))+'<small>'+s.track.name+'　'+((s.track.sprint?s.track.finishDistance:s.track.L)*(s.mode===3?1:validLapCount(s.lapsTarget))/1000).toFixed(2)+' km</small>':s.elapsed<.64?'GO':'';
 if(I18N.canonical($('centerMsg'),"innerHTML")!==center)I18N.assign($('centerMsg'),"innerHTML",center);$('centerMsg').classList.toggle('pedalHint',s.manual&&m.v<.4&&s.count<=0);
 I18N.assign($('feat'),"textContent",s.over?'':s.timer>0?s.msg:m.drift>.11?(s.rigid?'甩尾 + 氮氣':'甩尾  '+round(s.combo)+' PT'):m.firing?['','氮氣加速','二階氮氣','三階氮氣'][tier]:m.draft>.33?'尾流蓄氣':'');
 $('keyTips').style.opacity=s.elapsed>14?0:1;
 drawMap(s)
}
let nitroGesture=createNitroGesture();
function nitroFuelReady(){return !sim||sim.count<=0&&sim.nitro>(sim.rigid?.015:.004)&&!sim.nitroEmpty&&!sim.rigid?.entries?.[0]?.nitroEmpty}
const bindings={KeyA:'left',ArrowLeft:'left',KeyD:'right',ArrowRight:'right',KeyS:'brake',ArrowDown:'brake',Space:'drift',KeyB:'reverse',ShiftLeft:'nitro',ShiftRight:'nitro',ArrowUp:'throttle',KeyW:'throttle'};
function hold(id,act){
 const was=!!keys.nitro;if(act)pressed[id]=act;else delete pressed[id];
 let active=Object.values(pressed);keys={};for(let a of active)keys[a]=true;
 const down=!!keys.nitro,tier=updateNitroGesture(nitroGesture,down,performance.now(),nitroFuelReady());if(down)keys.nitroTier=tier;
 if(was!==down&&sim?.online&&!sim.rigidRemote)online.nitroEdge?.(sim,touchInputs(keys));
 document.querySelectorAll('[data-action],[data-touch-action]').forEach(b=>b.classList.toggle('held',!!keys[b.dataset.action||b.dataset.driveAction||b.dataset.touchAction]))
}
// Slide-to-switch uses one captured pointer and keeps the other thumb's
// independently held action intact. It is not a synthetic nitro double tap.
function touchLayoutOrientation(w,h){return w>=h?'landscape':'portrait'}
function touchLayoutDefaults(mode,w,h){
 const unit=min(w,h),large=limit(unit*(w<h?.15:.135),w<h?48:52,w<h?72:90),small=limit(unit*(w<h?.125:.108),w<h?42:44,w<h?62:74),gap=limit(unit*.018,6,13),left=w*.04,right=w-left,bottom=max(h*.04,10),low=h-bottom;
 const raw={drift:[left+large/2,low-large/2,large],nitro:[right-large/2,low-large/2,large],brake:[right-large-gap-small/2,low-small/2,small],throttle:[right-large-small-2*gap-small/2,low-small/2,small],left:[left+large/2,low-large/2,large],right:[left+large+gap+large/2,low-large/2,large]};
 if(mode===2){raw.brake=[right-small/2,low-small/2,small];raw.throttle=[right-small-gap-small/2,low-small/2,small];raw.nitro=[right-large/2,low-small-gap-large/2,large];raw.drift=[right-small-gap-small/2,low-small-gap-small/2,small]}
 if(mode===1){raw.left[1]-=large+gap;raw.right[1]-=large+gap}
 return Object.fromEntries(Object.entries(raw).map(([a,[x,y,z]])=>[a,{x:x/w,y:y/h,size:limit(z/unit,.085,.27)}]))
}
var liveTouchLayout=null;
function applyTouchLayout(){
 const race=$('race');if(!race)return;const box=race.getBoundingClientRect(),buttons=[...race.querySelectorAll('[data-action]')];
 for(const b of buttons){b.style.removeProperty('translate');b.style.removeProperty('width');b.style.removeProperty('height')}
 if(box.width<10||box.height<10||(!liveTouchLayout&&!matchMedia('(pointer:coarse),(any-pointer:coarse),(max-width:900px)').matches))return;
 const cfg=(liveTouchLayout?.draft??pref.touchLayouts)?.[pref.touchMode]?.[touchLayoutOrientation(box.width,box.height)];if(!cfg)return;
 for(const b of buttons){const v=cfg[b.dataset.action];if(!v||!b.getBoundingClientRect().width)continue;const z=limit(v.size*min(box.width,box.height),42,min(box.width,box.height)*.28);b.style.width=z+'px';b.style.height=z+'px'}
 for(const b of buttons){const v=cfg[b.dataset.action],r=b.getBoundingClientRect();if(!v||!r.width)continue;const x=box.left+limit(v.x*box.width,r.width/2+4,box.width-r.width/2-4),y=box.top+limit(v.y*box.height,r.height/2+4,box.height-r.height/2-4);b.style.translate=(x-r.left-r.width/2)+'px '+(y-r.top-r.height/2)+'px'}
}
// Edit the original racing buttons in place. The same DOM, dimensions and
// pointer hit targets are used during play, so there is no scaled mock-up.
function openTouchLayoutEditor(back){
 if(liveTouchLayout)return;
 const race=$('race'),garage=$('garage'),hadRace=!race.hidden,hadGarage=!garage.hidden;
 const labels={left:'左轉',right:'右轉',drift:'甩尾',nitro:'氮氣',brake:'煞車',throttle:'油門'};
 const draft=sanitizeTouchLayouts(pref.touchLayouts),editor={draft,selected:'nitro',drag:null};
 liveTouchLayout=editor;closePanel();clearKeys();race.hidden=false;if(hadGarage)garage.hidden=true;
 race.classList.add('layout-editing');race.classList.toggle('layout-garage-preview',!hadRace);
 applyTouchMode();applyTouchLayout();
 const bar=document.createElement('div');bar.id='liveTouchEditor';bar.className='liveTouchEditor';
 bar.setAttribute('role','group');I18N.attr(bar,'aria-label','實際遊戲按鍵配置');
 I18N.assign(bar,"innerHTML",'<div class="layoutHudTitle"><b>拖曳畫面上的按鍵</b><small>'+ (sim?.online?'連線賽事不會暫停':'目前方向 · 實際按鍵位置') +'</small></div><div class="layoutHudSize"><button type="button" data-layout="smaller" aria-label="縮小">−</button><strong id="liveLayoutSize"></strong><button type="button" data-layout="larger" aria-label="放大">＋</button></div><div class="layoutHudActions"><button type="button" data-layout="reset">恢復預設</button><button type="button" data-layout="cancel">取消</button><button type="button" data-layout="save" class="on">儲存</button></div>');
 race.append(bar);
 const button=a=>race.querySelector('[data-action="'+a+'"]'),box=()=>race.getBoundingClientRect();
 function configFor(){const r=box(),o=touchLayoutOrientation(r.width,r.height);draft[pref.touchMode]??={};return draft[pref.touchMode][o]??={}}
 function actual(a){const b=button(a),r=box(),q=b.getBoundingClientRect();return {x:(q.left+q.width/2-r.left)/r.width,y:(q.top+q.height/2-r.top)/r.height,size:limit(q.width/min(r.width,r.height),.085,.27)}}
 function visible(){return [...race.querySelectorAll('[data-action]')].filter(b=>b.getBoundingClientRect().width>0&&getComputedStyle(b).visibility==='visible')}
 function refresh(){const items=visible();if(!items.some(b=>b.dataset.action===editor.selected))editor.selected=items[0]?.dataset.action||'nitro';for(const b of items)b.classList.toggle('layout-selected',b.dataset.action===editor.selected);const v=actual(editor.selected);I18N.assign($('liveLayoutSize'),"textContent",labels[editor.selected]+' '+round(v.size*100)+'%')}
 function bind(e){const b=e.target.closest('[data-action]');if(!b||!race.contains(b))return;
  e.preventDefault();e.stopImmediatePropagation();
  if(e.type==='pointerdown'){if(e.button!==0||editor.drag)return;editor.selected=b.dataset.action;const r=b.getBoundingClientRect();editor.drag={id:e.pointerId,a:editor.selected,dx:e.clientX-r.left-r.width/2,dy:e.clientY-r.top-r.height/2};b.setPointerCapture(e.pointerId);refresh()}
  else if(e.type==='pointermove'&&editor.drag?.id===e.pointerId){const r=box(),a=editor.drag.a,v=actual(a),h=button(a).getBoundingClientRect().width/2+4;configFor()[a]={...v,x:limit((e.clientX-r.left-editor.drag.dx)/r.width,h/r.width,1-h/r.width),y:limit((e.clientY-r.top-editor.drag.dy)/r.height,h/r.height,1-h/r.height)};applyTouchLayout();refresh()}
  else if(['pointerup','pointercancel','lostpointercapture'].includes(e.type)&&editor.drag?.id===e.pointerId)editor.drag=null
 }
 const events=['pointerdown','pointermove','pointerup','pointercancel','lostpointercapture'];
 for(const evt of events)race.addEventListener(evt,bind,true);
 function keyboard(e){if(e.key==='Escape'){e.preventDefault();e.stopImmediatePropagation();finish(false)}else if(bindings[e.code]){e.preventDefault();e.stopImmediatePropagation()}}
 window.addEventListener('keydown',keyboard,true);
 function onresize(){if(liveTouchLayout===editor){applyTouchLayout();refresh()}}
 window.addEventListener('resize',onresize);
 function finish(save){for(const evt of events)race.removeEventListener(evt,bind,true);window.removeEventListener('resize',onresize);window.removeEventListener('keydown',keyboard,true);
  for(const b of race.querySelectorAll('.layout-selected'))b.classList.remove('layout-selected');bar.remove();race.classList.remove('layout-editing','layout-garage-preview');
  if(save){pref.touchLayouts=sanitizeTouchLayouts(draft);persist()}liveTouchLayout=null;race.hidden=!hadRace;garage.hidden=!hadGarage;clearKeys();applyTouchLayout();
  back();if(save)toast('已儲存實際按鍵配置')
 }
 bar.addEventListener('click',e=>{const a=e.target.closest('[data-layout]')?.dataset.layout;if(!a)return;
  if(a==='save'||a==='cancel')return finish(a==='save');
  if(a==='reset'){const r=box();delete draft[pref.touchMode]?.[touchLayoutOrientation(r.width,r.height)];applyTouchLayout();refresh();return}
  const v=actual(editor.selected);configFor()[editor.selected]={...v,size:limit(v.size+(a==='larger'?.015:-.015),.085,.27)};applyTouchLayout();refresh()
 });
 refresh();
}
function openTouchLayoutPreview(back){
 let mode=pref.touchMode,orientation=touchLayoutOrientation(innerWidth,innerHeight),selected='nitro',draft=sanitizeTouchLayouts(pref.touchLayouts);
 const labels={left:'左轉',right:'右轉',drift:'甩尾',nitro:'氮氣',brake:'煞車',throttle:'油門'};
 const actionList=()=>mode===0?['drift','nitro','brake']:['left','right','drift','nitro','brake','throttle'];
 dialog('自訂觸控按鍵','<div id="touchLayoutEditor"><p>拖曳按鍵到你習慣的位置。點選按鍵，再用下方按鈕調整大小。</p><div id="layoutModes" class="choices"></div><div id="layoutOrients" class="choices"></div><div id="layoutPreview"></div><div class="layoutSizeRow"><button class="secondary" id="layoutSmaller" type="button">−</button><strong id="layoutSizeLabel"></strong><button class="secondary" id="layoutLarger" type="button">＋</button></div><div class="actions"><button class="secondary" id="layoutReset">恢復本配置預設</button><button class="secondary" id="layoutCancel">取消</button><button class="primary" id="layoutApply">儲存配置</button></div></div>',back);
 const stage=$('layoutPreview'),modes=$('layoutModes'),orients=$('layoutOrients');let drag=null;
 function configFor(){draft[mode]??={};return draft[mode][orientation]??={}}
 function values(){const box=gameViewportBox(),short=min(box.width,box.height),long=max(box.width,box.height),w=orientation==='landscape'?long:short,h=orientation==='landscape'?short:long;return {...touchLayoutDefaults(mode,w,h),...configFor()}}
 function updateSize(){const v=values()[selected];I18N.assign($('layoutSizeLabel'),"textContent",labels[selected]+' · '+Math.round(v.size*100)+'% 短邊')}
 function menu(){
  I18N.assign(modes,"innerHTML",['TouchDrive','重力感應','點擊轉向'].map((name,i)=>'<button type="button" data-layout-mode="'+i+'" class="'+(i===mode?'on':'')+'">'+name+'</button>').join(''));
  I18N.assign(orients,"innerHTML",['landscape','portrait'].map((v,i)=>'<button type="button" data-layout-orientation="'+v+'" class="'+(v===orientation?'on':'')+'">'+(i?'直向':'橫向')+'</button>').join(''));
  modes.querySelectorAll('button').forEach(b=>b.onclick=()=>{mode=+b.dataset.layoutMode;selected='nitro';menu();render()});
  orients.querySelectorAll('button').forEach(b=>b.onclick=()=>{orientation=b.dataset.layoutOrientation;menu();render()})
 }
 function updateButtons(){const r=stage.getBoundingClientRect(),v=values();for(const b of stage.querySelectorAll('button')){const val=v[b.dataset.layoutAction],size=limit(val.size*min(r.width,r.height),26,min(r.width,r.height)*.28);b.style.left=limit(val.x*r.width,size/2,r.width-size/2)+'px';b.style.top=limit(val.y*r.height,size/2,r.height-size/2)+'px';b.style.width=b.style.height=size+'px';b.classList.toggle('on',b.dataset.layoutAction===selected);b.setAttribute('aria-pressed',String(b.dataset.layoutAction===selected))}updateSize()}
 function render(){
  stage.dataset.orientation=orientation;I18N.assign(stage,"innerHTML",'');
  for(const a of actionList()){
   const b=document.createElement('button');b.className='layoutPreviewButton';b.dataset.layoutAction=a;b.type='button';I18N.assign(b,"title",labels[a]);I18N.attr(b,'aria-label',labels[a]);I18N.assign(b,"innerHTML",svg(a));stage.append(b);
   b.onpointerdown=e=>{e.preventDefault();selected=a;const v=values()[a],r=stage.getBoundingClientRect();drag={id:e.pointerId,a,dx:e.clientX-r.left-v.x*r.width,dy:e.clientY-r.top-v.y*r.height};b.setPointerCapture(e.pointerId);updateButtons()};
   b.onpointermove=e=>{if(drag?.id!==e.pointerId||drag.a!==a)return;const r=stage.getBoundingClientRect(),v=values()[a],half=v.size*min(r.width,r.height)/2;configFor()[a]={...v,x:limit((e.clientX-r.left-drag.dx)/r.width,half/r.width,1-half/r.width),y:limit((e.clientY-r.top-drag.dy)/r.height,half/r.height,1-half/r.height)};updateButtons()};
   b.onpointerup=b.onpointercancel=b.onlostpointercapture=()=>{drag=null};b.onclick=()=>{selected=a;updateButtons()}
  }updateButtons()
 }
 function adjust(step){const v=values()[selected];configFor()[selected]={...v,size:limit(v.size+step,.085,.27)};updateButtons()}
 $('layoutSmaller').onclick=()=>adjust(-.015);$('layoutLarger').onclick=()=>adjust(.015);$('layoutReset').onclick=()=>{delete draft[mode]?.[orientation];render()};$('layoutCancel').onclick=back;
 $('layoutApply').onclick=()=>{pref.touchLayouts=sanitizeTouchLayouts(draft);persist();applyTouchLayout();back();toast('已儲存觸控配置')};
 menu();render()
}
function slideButtonAction(origin,x,y){
 const action=origin.dataset.action,group=['left','right'].includes(action)?['left','right']:['drift','nitro'].includes(action)?['drift','nitro']:null;
 if(!group)return action;
 const candidates=group.map(a=>document.querySelector('#race [data-action="'+a+'"]')).filter(b=>b&&b.getBoundingClientRect().width&&getComputedStyle(b).visibility==='visible');
 const hit=candidates.find(b=>{const q=b.getBoundingClientRect();return x>=q.left&&x<=q.right&&y>=q.top&&y<=q.bottom});
 if(hit)return hit.dataset.action;
 if(group[0]==='left'&&candidates.length===2){
  const [l,r]=candidates.map(b=>b.getBoundingClientRect()),a={x:l.left+l.width/2,y:l.top+l.height/2},b={x:r.left+r.width/2,y:r.top+r.height/2},dx=b.x-a.x,dy=b.y-a.y;
  const u=limit(((x-a.x)*dx+(y-a.y)*dy)/max(1,dx*dx+dy*dy),0,1);
  if(hypot(x-a.x-u*dx,y-a.y-u*dy)<=min(l.width,r.width)*.5+10)return u<.5?'left':'right'
 }
 return null
}
for(let b of document.querySelectorAll('[data-action]')){
 I18N.assign(b,"innerHTML",svg(b.dataset.action));
 b.onpointerdown=e=>{e.preventDefault();if(state!=='racing'||!sim||!$('modal').hidden||e.button!==0)return;touchActive=true;b.setPointerCapture(e.pointerId);hold(e.pointerId,b.dataset.action)};
 b.onpointermove=e=>{
  if(!b.hasPointerCapture(e.pointerId)||state!=='racing'||!sim)return;
  const act=slideButtonAction(b,e.clientX,e.clientY);if((pressed[e.pointerId]||null)===act)return;
  // Returning to nitro by sliding starts standard boost, not a fake tap chain.
  if(act==='nitro'&&!keys.nitro)nitroGesture=createNitroGesture();
  hold(e.pointerId,act)
 };
 b.onpointerup=b.onlostpointercapture=b.onpointercancel=e=>hold(e.pointerId,null)
}
// Three phone schemes share one input state and the authoritative race protocol.
const touchDisplay=matchMedia('(pointer:coarse),(any-pointer:coarse),(max-width:900px)');
// Sensitivity changes only gravity steering. Full tilt is dead + span (degrees).
// Medium is the default; high retains the old response curve if desired.
const TILT_PROFILES=Object.freeze([
 {dead:4,span:32,exponent:1.2,tau:45},
 {dead:3,span:25,exponent:1.06,tau:35},
 {dead:2.5,span:17,exponent:.86,tau:25}
]);
function tiltProfile(value=pref.tiltSensitivity){return TILT_PROFILES[value]||TILT_PROFILES[1]}
function tiltCurve(delta,value=pref.tiltSensitivity){
 const p=tiltProfile(value);return Math.sign(delta)*Math.pow(limit((Math.abs(delta)-p.dead)/p.span,0,1),p.exponent)
}
function sensorFresh(now=performance.now()){return now-tiltStamp<1300}
function resetTilt(){tiltBase=null;tiltRaw=null;tiltAxis=0;tiltTarget=0;tiltDelta=0;tiltAngle=null;tiltStamp=-Infinity;tiltFilterStamp=-Infinity}
// Millisecond time constant, not frame- or event-rate dependent. Advance on
// both sensor events and actual input reads so event throttling cannot freeze a partial turn.
function filteredTilt(now=performance.now()){
 if(!sensorFresh(now)){tiltAxis=0;tiltFilterStamp=now;return 0}
 const dt=Number.isFinite(tiltFilterStamp)?Math.max(0,Math.min(120,now-tiltFilterStamp)):0;
 tiltFilterStamp=now;tiltAxis+=(tiltTarget-tiltAxis)*(1-Math.exp(-dt/tiltProfile().tau));
 if(tiltTarget===0&&Math.abs(tiltAxis)<.002)tiltAxis=0;
 return tiltAxis
}
function setTiltSensitivity(value){filteredTilt();pref.tiltSensitivity=Number.isInteger(value)&&value>=0&&value<=2?value:1;tiltTarget=tiltCurve(tiltDelta)}
function tiltOrientation(){
 const a=typeof window.orientation==='number'&&Number.isFinite(window.orientation)?window.orientation:(screen.orientation?.angle||0);
 return ((Math.round(a/90)*90%360)+360)%360
}
function applyTouchMode(){
 const race=$('race'),m=pref.touchMode;
 race.dataset.touchMode=m;
 race.classList.toggle('tilt-ready',m===1&&sensorFresh());
 const zones=[...race.querySelectorAll('[data-touch-action]')];
 for(let i=0;i<zones.length;i++){
  const zone=zones[i],a=m===2?(i?'right':'left'):(i?'nitro':'drift');
  zone.dataset.driveAction=a;I18N.assign(zone.querySelector('span'),"innerHTML",svg(a)+(m===2?(i?'按住右轉':'按住左轉'):(i?'按住氮氣':'按住甩尾')))
 }
 applyTouchLayout();const hint=$('driveHint');
 I18N.assign(hint,"textContent",m===0?'TouchDrive · 滑動選車道':m===1?(sensorFresh()?'傾斜手機轉向':'重力感應未啟用 · 可用方向鍵'):'按住左下方向箭頭轉向') ;
}
function updateDriveHint(){
 const hint=$('driveHint');if(!hint||!sim)return;
 if(pref.touchMode===0){const label='TouchDrive · '+['左車道','中央車道','右車道'][touchLane+1]+' · 滑動選道';if(I18N.canonical(hint,"textContent")!==label)I18N.assign(hint,"textContent",label)}
 else if(pref.touchMode===1){
  const active=sensorFresh();$('race').classList.toggle('tilt-ready',active);
  const label=active?'傾斜手機轉向':'重力感應未啟用 · 可用方向鍵';if(I18N.canonical(hint,"textContent")!==label)I18N.assign(hint,"textContent",label)
 }
}
async function requestTilt(){
 resetTilt();
 try{
  if(typeof DeviceOrientationEvent==='undefined'){toast('此瀏覽器未提供重力感應，仍可使用方向鍵');return}
  if(typeof DeviceOrientationEvent.requestPermission==='function'){
   if(await DeviceOrientationEvent.requestPermission()!=='granted'){toast('未取得重力感應權限，仍可使用方向鍵');return}
  }
  toast('請將手機擺正，系統將自動校正')
 }catch{toast('重力感應不可用，仍可使用方向鍵')}
}
addEventListener('orientationchange',resetTilt);
addEventListener('deviceorientation',event=>{
 const a=tiltOrientation(),landscape=a===90||a===270;
 const raw=landscape?event.beta:event.gamma;
 if(raw===null||!Number.isFinite(raw))return;
 // Some WebViews update orientation angle without firing orientationchange.
 if(tiltAngle!==null&&tiltAngle!==a)resetTilt();
 const now=performance.now();filteredTilt(now);tiltAngle=a;tiltRaw=raw;
 if(tiltBase===null)tiltBase=raw;
 let delta=((raw-tiltBase+540)%360)-180;
 if(a===180||a===270)delta=-delta;
 tiltDelta=delta;tiltTarget=tiltCurve(delta);tiltStamp=now
},{passive:true});
for(const zone of document.querySelectorAll('[data-touch-action]')){
 zone.querySelector('span').insertAdjacentHTML('afterbegin',svg(zone.dataset.touchAction));
 zone.onpointerdown=e=>{
  if(state!=='racing'||!sim||!$('modal').hidden||e.button!==0)return;
  e.preventDefault();touchActive=true;zone.setPointerCapture(e.pointerId);
  const side=zone.dataset.touchAction,mode=pref.touchMode,act=zone.dataset.driveAction||side;
  if(mode===2){hold(e.pointerId,act);return}
  if(mode===1){hold(e.pointerId,act);return}
  const g={x:e.clientX,y:e.clientY,side,swiped:false,timer:null};
  touchGestures.set(e.pointerId,g);
   // Nitro is always an actual held pointer, never a timed/toggled action.
   // Explicit labels are holds; motion on the background can become a lane swipe,
   // cancelling the current pointer so changing lanes never leaves boost latched.
   if(side==='nitro'){g.direct=!!e.target.closest('span');hold(e.pointerId,'nitro')}
   else if(e.target.closest('span')){g.direct=true;hold(e.pointerId,'drift')}
   else g.timer=setTimeout(()=>{if(touchGestures.get(e.pointerId)===g&&!g.swiped&&state==='racing')hold(e.pointerId,'drift')},90)
 };
 zone.onpointermove=e=>{
  const g=touchGestures.get(e.pointerId);if(!g||g.swiped||g.direct)return;
  const dx=e.clientX-g.x,dy=e.clientY-g.y;
  if(abs(dx)>=max(28,W*.045)&&abs(dx)>abs(dy)*1.15){
   clearTimeout(g.timer);hold(e.pointerId,null);g.swiped=true;touchLane=limit(touchLane+Math.sign(dx),-1,1);updateDriveHint()
  }
 };
 zone.onpointerup=e=>{
  const g=touchGestures.get(e.pointerId);
  if(g){clearTimeout(g.timer);touchGestures.delete(e.pointerId)}
  hold(e.pointerId,null)
 };
 zone.onlostpointercapture=zone.onpointercancel=e=>{
  const g=touchGestures.get(e.pointerId);if(g){clearTimeout(g.timer);touchGestures.delete(e.pointerId)}
  hold(e.pointerId,null)
 }
}
// iOS WebKit may offer the CSS background image on long press. Cancel the
// gesture on the touch regions (real buttons keep click/accessibility behavior).
const raceTouch=$('race');
for(const event of ['touchstart','touchmove','touchend','gesturestart','gesturechange','gestureend']){
 raceTouch.addEventListener(event,e=>{if(state==='racing'&&!e.target.closest('#pause,#camera,#recover,#raceRosterToggle')&&e.cancelable)e.preventDefault()},{capture:true,passive:false})
}
raceTouch.addEventListener('contextmenu',e=>e.preventDefault(),{capture:true});
raceTouch.addEventListener('dblclick',e=>e.preventDefault(),{capture:true});
for(const name of ['gesturestart','gesturechange','gestureend']){
 document.addEventListener(name,e=>{if(state==='racing'&&e.cancelable)e.preventDefault()},{capture:true,passive:false})
}
let lastRaceTap={at:0,x:-1000,y:-1000};
document.addEventListener('touchend',e=>{
 if(state!=='racing'||!raceTouch.contains(e.target)||e.target.closest('#raceRosterToggle'))return;
 const now=performance.now(),q=e.changedTouches?.[0];if(!q)return;
 if(now-lastRaceTap.at<360&&hypot(q.clientX-lastRaceTap.x,q.clientY-lastRaceTap.y)<40&&e.cancelable)e.preventDefault();
 lastRaceTap={at:now,x:q.clientX,y:q.clientY}
},{capture:true,passive:false});

function touchInputs(base){
 if(!sim)return base;
 const m=pref.touchMode;
 // TouchDrive is an explicit driving mode, not a hardware-detection heuristic.
 // A desktop or WebView reporting zero touch points must still auto-drive.
 if(m!==0&&(!touchDisplay.matches||!touchActive))return base;
 if(m===2)return base;
 if(m===1){
  if(!sensorFresh()){filteredTilt();return base}
  if(base.left||base.right)return base;
  return {...base,axis:filteredTilt()}
 }
 if(base.left||base.right)return {...base,throttle:true,touchDrive:true};
 if(sim.rigid)return {...base,axis:sim.rigid.assist(touchLane),throttle:true,touchDrive:true,assisted:true,manualPedal:!!base.throttle};
 const c=sim.me,t=sim.track,target=touchLane*min(4.5,t.width*.45);
 let axis=limit((target-c.x)*.29-c.lateral*.055,-1,1);
 if(base.drift&&!base.brake){
  const bend=t.view(c.d+26).k,local=t.view(c.d+10).k,turn=abs(local)>abs(bend)?local:bend,tight=limit((abs(turn)-.002)/.009,0,1);
  if(tight>0){const side=Math.sign(turn),margin=t.width-abs(c.x),risk=limit((4.6-margin)/3,0,1)*(c.x*side>0?1:0);
   axis=limit(axis+side*(.18+.41*tight)*(1-risk),-1,1)}
  else if(abs(axis)<.17&&abs(bend)>.00035)axis=.18*Math.sign(bend)
 }
 return {...base,axis,throttle:true,touchDrive:true}
}
applyTouchMode();
addEventListener('keydown',e=>{
 let k=e.code;if(!$('film').hidden)return;
 if(!$('plateBooth').hidden){
  if(k==='Escape'){e.preventDefault();plateUI.cancel()}
  return
 }
 if(k==='Escape'&&rimUI?.open){e.preventDefault();rimUI.cancel();return}
 if(!$('paintBooth').hidden){
  if(k==='Escape'){e.preventDefault();paintUI.cancel()}
  return
 }
 if(k==='Escape'||k==='KeyP'){
  if(e.repeat)return;e.preventDefault();
  if(!$('modal').hidden){$('panel').querySelector('.close')?.click();return}
  if(state==='loading'){$('raceLoadCancel').click();return}if(state==='racing')paused();return
 }
 if(!$('modal').hidden)return;
 if(state==='garage'){
   // Numeric quick slots are usable only in the unoccluded garage, never
   // in a text field or during racing. Arrow/A/D cycle favorites only.
   const target=e.target,typing=target?.isContentEditable||/^(INPUT|TEXTAREA|SELECT)$/.test(target?.tagName||'');
   if(!typing&&!rimUI?.open&&!e.ctrlKey&&!e.altKey&&!e.metaKey&&!e.shiftKey){
    if(/^Digit[1-5]$/.test(k)||/^Numpad[1-5]$/.test(k)){e.preventDefault();if(!e.repeat)useQuickSlot(Number(k.at(-1))-1);return}
    if(k==='ArrowLeft'||k==='ArrowRight'||k==='KeyA'||k==='KeyD'){e.preventDefault();if(!e.repeat)cycleQuickSlot(k==='ArrowLeft'||k==='KeyA'?-1:1);return}
   }
  if(k==='Enter'&&!e.repeat&&document.activeElement.tagName!=='BUTTON'){e.preventDefault();begin()}
 }else if(state==='racing'){
  if(bindings[k]){e.preventDefault();if(!e.repeat||(bindings[k]!=='nitro'&&pressed[k]!==bindings[k]))hold(k,bindings[k])}
  if(k==='KeyC'&&!e.repeat)changeCamera();
  if(nextTrial&&k==='KeyV'&&!e.repeat){e.preventDefault();switchPhysics();return}
  if((k==='KeyT'||k==='KeyR')&&!e.repeat){e.preventDefault();requestRecovery()}
 }
});
addEventListener('keyup',e=>{if(bindings[e.code])hold(e.code,null)});
addEventListener('blur',()=>{clearKeys();if(state==='racing'&&!sim?.online)paused()});
document.addEventListener('visibilitychange',()=>{if(document.hidden&&state==='racing'){clearKeys();if(!sim?.online)paused()}});
// Some WebKit fullscreen/orientation transitions deliver resize on a later
// frame. Resync the real layout/canvas only; keyboard/zoom visual viewport
// movements must not resize gameplay or pretend native host chrome is ours.
let viewportRefreshFrame=0,viewportRefreshForce=false;
function fitGrantedFullscreenViewport(){
 const app=$('app'),vv=window.visualViewport,body=fullscreenRoot.getBoundingClientRect();
 const active=currentFullscreen()===fullscreenRoot,field=document.activeElement;
 const clear=()=>{app.classList.remove('fs-visible-viewport');for(const key of ['left','top','width','height'])app.style.removeProperty('--fs-visible-'+key)};
 // A granted fullscreen body is the top-layer viewport. Safari and embedded
 // browsers may later emit an old browser-chrome VisualViewport (e.g. top=153,
 // height=920 on a 1073px screen). Never displace or shrink the fullscreen game
 // using those transient visual offsets. The keyboard is handled per modal.
 if(active){clear();return}
 if(field?.matches?.(selectableGameField))return;
 // A pinch gesture is not an orientation/viewport resize.
 if(vv&&Math.abs((vv.scale||1)-1)>=.01)return;
 const valid=vv&&Number.isFinite(vv.width)&&Number.isFinite(vv.height)&&vv.width>0&&vv.height>0;
 if(valid){
  const x=Number(vv.offsetLeft)||0,y=Number(vv.offsetTop)||0;
  const shifted=Math.abs(x)>1||Math.abs(y)>1;
  const differs=Math.abs(vv.width-body.width)>1||Math.abs(vv.height-body.height)>1;
  // In host/browser fullscreen without a DOM fullscreen element, a nonzero
  // offset similarly must not be applied a second time to the fixed app.
  // Keep the layout viewport until the visual viewport settles at the origin.
  if(!shifted&&differs){
   app.style.setProperty('--fs-visible-left','0px');app.style.setProperty('--fs-visible-top','0px');
   app.style.setProperty('--fs-visible-width',vv.width+'px');app.style.setProperty('--fs-visible-height',vv.height+'px');app.classList.add('fs-visible-viewport');return
  }
 }
 clear()
}
function scheduleViewportRefresh(force=false){
 viewportRefreshForce=viewportRefreshForce||force;if(viewportRefreshFrame)return;
 viewportRefreshFrame=requestAnimationFrame(()=>{
  viewportRefreshFrame=0;fitGrantedFullscreenViewport();const box=gameViewportBox();
  const redraw=viewportRefreshForce||W!==box.width||H!==box.height||gameViewportLeft!==box.left||gameViewportTop!==box.top;viewportRefreshForce=false;
  if(!redraw)return;resize();applyTouchLayout();rasterBay();if((state==='pause'||state==='finish')&&sim)viewRace(sim,0)
 })
}
window.addEventListener('resize',()=>scheduleViewportRefresh(true));
window.addEventListener('orientationchange',()=>{scheduleViewportRefresh(true);setTimeout(()=>scheduleViewportRefresh(false),180);setTimeout(()=>scheduleViewportRefresh(false),520)});
if('ResizeObserver' in window)new ResizeObserver(()=>scheduleViewportRefresh(false)).observe($('app'));
function visualViewportChanged(){const vv=window.visualViewport;if(Math.abs((vv?.scale||1)-1)<.01)scheduleViewportRefresh(false)}
window.visualViewport?.addEventListener('resize',visualViewportChanged);
window.visualViewport?.addEventListener('scroll',visualViewportChanged);
document.addEventListener('focusout',visualViewportChanged);
// Preserve native long-press text selection/copy in fields; race UI still blocks browser menus.
const selectableGameField='input:not([type]),input[type="text"],input[type="search"],input[type="tel"],input[type="email"],input[type="url"],input[type="password"],textarea,[contenteditable="true"],[contenteditable="plaintext-only"]';
window.addEventListener('contextmenu',e=>{if(!e.target?.closest?.(selectableGameField))e.preventDefault()});
// Mobile keyboard may shrink only visualViewport, leaving a layout-height dialog hidden behind it.
// Keep this scoped to real text fields in modal dialogs, not gameplay or standalone paint/plate booths.
;(()=>{
 const modal=$('modal'),panel=$('panel'),vv=window.visualViewport;
 if(!modal||!panel||!vv)return;
 let frame=0;
 function clearKeyboardLayout(){
  modal.classList.remove('modalKeyboard');
  modal.style.removeProperty('--modal-keyboard-top');
  modal.style.removeProperty('--modal-keyboard-height');
 }
 function fitKeyboard(){
  frame=0;
  const field=document.activeElement;
  if(modal.hidden||!panel.contains(field)||!field?.matches?.(selectableGameField)){clearKeyboardLayout();return}
  const height=vv.height,layout=gameViewportBox().height;
  if(!Number.isFinite(height)||height<1||layout-height<90){clearKeyboardLayout();return}
  const appBox=gameViewportBox(),visible=Math.min(height,appBox.height);
  const top=Math.max(0,Math.min(appBox.height-visible,(Number(vv.offsetTop)||0)-appBox.top));
  modal.style.setProperty('--modal-keyboard-top',top+'px');
  modal.style.setProperty('--modal-keyboard-height',visible+'px');
  modal.classList.add('modalKeyboard');
  // Scroll only the existing dialog content, never the entire fixed game.
  const scroller=field.closest('.netScrollBody')||panel,box=scroller.getBoundingClientRect(),r=field.getBoundingClientRect();
  if(r.bottom>box.bottom-8)scroller.scrollTop+=r.bottom-box.bottom+8;
  else if(r.top<box.top+8)scroller.scrollTop-=box.top-r.top+8
 }
 function schedule(){if(!frame)frame=requestAnimationFrame(fitKeyboard)}
 document.addEventListener('focusin',schedule);
 document.addEventListener('focusout',schedule);
 vv.addEventListener('resize',schedule);
 vv.addEventListener('scroll',schedule);
 window.addEventListener('orientationchange',schedule);
 if('MutationObserver' in window)new MutationObserver(schedule).observe(modal,{attributes:true,attributeFilter:['hidden']});
})();
scheduleViewportRefresh(true);
function loop(now){
 // Match the three seconds to real time even if rendering stalls on a phone.
 let frameTime=max(0,(now-last)*.001);last=now;
 let dt=sim?.count>0?min(frameTime,sim.count+.05):min(.23,frameTime);
 if(state==='garage'){
  // Respond on every available animation frame, not a fixed 85ms timer.
  // Preserve the original idle angular speed independent of actual display Hz.
  const active=ready&&$('modal').hidden&&!document.hidden&&$('film').hidden;
  const reduced=matchMedia('(prefers-reduced-motion: reduce)').matches;
  const orbitDt=min(frameTime,.067);
  if(active&&drag===null&&!reduced&&orbitDt>0){
   if(abs(gyro)>.0005){const decay=Math.pow(.927,orbitDt*60);yaw+=gyro*(1-decay)/(1-.927);gyro*=decay}
   else{gyro=0;yaw+=orbitDt*(.0019/.085)}
   dirty=true;
  }else if(!active||reduced){if(drag===null)gyro=0}
  if(dirty&&!document.hidden)garageRender();
 }
 if(state==='loading'){renderRaceLoading(now)}
 if(state==='racing'){
  if(keys.nitro&&!nitroFuelReady()){updateNitroGesture(nitroGesture,true,performance.now(),false);keys.nitroTier=1}
  let inputs=touchInputs(keys);updateDriveHint();
  try{
   const pads=navigator.getGamepads?.(),pad=pads&&Array.from(pads).find(c=>c?.connected&&c.mapping==='standard');
   if(pad){
    const axis=pad.axes[0],active=Math.abs(axis)>.11||[7,6,1,0].some(i=>pad.buttons[i]?.pressed);
    // An idle connected gamepad must not silently cancel explicit TouchDrive.
    if(pref.touchMode!==0||active){inputs={...keys,axis:Math.sign(axis)*max(0,abs(axis)-.11)/.89};
     if(pref.touchMode===0){inputs.throttle=true;inputs.touchDrive=true;}
     for(const [k,i] of [['throttle',7],['brake',6],['drift',1],['nitro',0]])if(pad.buttons[i]?.pressed)inputs[k]=true;
    }
    if(pad.buttons[9]?.pressed&&!sim.padPause){sim.padPause=true;paused()}
    if(!pad.buttons[9]?.pressed)sim.padPause=false
   }
  }catch{}
  if(state!=='racing'){requestAnimationFrame(loop);return}
  if(sim.online){online.frame(sim,inputs,dt);adaptive(dt);viewRace(sim,min(dt,.1))}
  else if(sim.rigid){
   elapsed+=dt;
   // Recovery replaces the physical body and clears the input/camera state.
   // Do not catch up time accumulated for the *destroyed* vehicle by stepping
   // the newly spawned car dozens of times in the same slow frame.
   // 新物理：一格最多補 6 步，補不完就讓遊戲時間變慢，不累積
   if(nextTrial&&nextOn)elapsed=min(elapsed,6/120);const physicsStart=performance.now();
   while(elapsed>=1/120&&!sim.over){sim.rigid.step(inputs,1/120);elapsed-=1/120;if(sim.recoveryNotice){elapsed=0;break}}
   sim.rigid.flushDamageShell?.();nextCost=performance.now()-physicsStart;sim.rigid.present?.(elapsed*120);
   // Resolution pressure must reflect the actual slow render frame, not the
   // capped physics delta. Keep the user's high-quality tier policy unchanged.
   adaptive(min(.5,frameTime));viewRace(sim,min(dt,.1))
  }
  else{
  dt=gridMovie.tick(sim,now,dt);elapsed+=dt;
  while(elapsed>=1/120&&!sim.over){step(sim,inputs,1/120,sfx);elapsed-=1/120}
  if(!gridMovie.covering()){adaptive(dt);viewRace(sim,dt)}
  }
  if(sim.recoveryNotice){toast(sim.recoveryNotice);sim.recoveryNotice=null;clearRecoveryKeys()}
  drawStats(now);hud(sim);soundFrame();
  if(sim.over&&!sim.online)endRace(sim)
 }else if(state==='finish'&&sim?.onlinePostFinish){
  // Actual authoritative online scene, not local predictions or fake finish.
  if(!document.hidden){const backgroundDt=min(.1,dt);online.frame(sim,{},backgroundDt);sim.postElapsed+=backgroundDt;adaptive(backgroundDt);viewRace(sim,backgroundDt)}
 }else if(state==='finish'&&sim?.postFinish&&sim.resultState){
  // Fixed-step live background only. Do not call the racing HUD, inputs,
  // scoring, persistence or endRace again. Hidden tabs do not catch up.
  if(document.hidden){elapsed=0}
  else{const backgroundDt=min(.1,dt);elapsed+=backgroundDt;while(elapsed>=1/120){
   if(sim.rigid?.postStep)sim.rigid.postStep(1/120);
   else if(sim.resultState.legacy){step(sim.resultState.legacy,{},1/120);sim.postElapsed+=1/120;sim.resultState.legacy.postElapsed=sim.postElapsed}
   elapsed-=1/120;
   if(sim.resultState.cup&&!sim.resultState.closed&&sim.postElapsed>=resultWait(sim)-1e-7)finalizeResult(sim);
  }adaptive(backgroundDt);viewRace(sim.resultState.legacy||sim,backgroundDt);refreshResults(sim)}
 }
 if(nextTrial)try{window.TianshiTrial?.frame(sim,nextOn,nextCost,state==='racing',nextTune)}catch(e){console.error(e)}
 requestAnimationFrame(loop)
}
select(pref.car);setSound();resize();introFilm.bind(async advance=>{
 if(pref.sound)enableSound();
 await initGL(advance);compatMode=!ready;gridMovie.warm();dirty=true;setTimeout(ext2Warm,1200);
 requestAnimationFrame(loop)
},warmBootAssets);



/* Astra brand catalogue candidate. Append after the existing game script.
   Uses real playable carlist, existing select()/dialog()/persist path. */
;(()=>{
  const buttonId='brandGarageOpen';
  let watch=null;
  const canonical=s=>String(s||'').trim().replace(/\s+/g,' ').toLocaleUpperCase('en-US');
  const pretty={BMW:'BMW',MCLAREN:'McLaren',NISSAN:'Nissan',MAZDA:'Mazda',PORSCHE:'Porsche',LAMBORGHINI:'Lamborghini',TOYOTA:'Toyota',FERRARI:'Ferrari',BUGATTI:'Bugatti',KOENIGSEGG:'Koenigsegg','W MOTORS':'W Motors',SSC:'SSC',HENNESSEY:'Hennessey'};
  function modelBrand(c){
    // New explicit metadata wins. Existing replicas store brand · generation
    // in style; original car names are fictional brand names, not real labels.
    const explicit=[c.brand,c.manufacturer].find(v=>typeof v==='string'&&v.trim());
    const label=String(explicit||(c.replica?String(c.style||'').split('·')[0]:c.name)||'').trim().replace(/\s+/g,' ')||'其他';
    const key=canonical(label);
    return {key:(c.replica?'replica:':'original:')+key,label:pretty[key]||label};
  }
  function variantLabel(c){
    // Optional future catalog metadata; never invent stock/tuned alternatives.
    // A playable variant remains its own existing carlist ID; brand groups
    // naturally collect stock and tuned entries under the same manufacturer.
    const explicit=[c.variantLabel,c.variant].find(v=>typeof v==='string'&&v.trim());
    if(explicit)return explicit.trim();
    return c.variantType==='stock'?'原廠版':c.variantType==='tuned'?'改裝版':'';
  }
  function groups(){
    const list=carlist.filter(c=>c&&Number.isInteger(c.i)&&carlist[c.i]===c);
    const map=new Map();
    for(const c of list){
      const b=modelBrand(c);
      if(!map.has(b.key))map.set(b.key,{...b,cars:[],original:!c.replica});
      map.get(b.key).cars.push(c);
    }
    const sort=(a,b)=>a.label.localeCompare(b.label,'en',{sensitivity:'base'});
    return {list,original:list.filter(c=>!c.replica),brands:[...map.values()].filter(b=>!b.original).sort(sort),fiction:[...map.values()].filter(b=>b.original).sort(sort)};
  }
  function stopWatch(){watch?.disconnect();watch=null}
  function node(tag,klass,text){
    const e=document.createElement(tag);
    if(klass)e.className=klass;
    if(text!==undefined)I18N.assign(e,"textContent",text);
    return e;
  }
  function button(klass,title,fn){
    const b=node('button',klass,title);b.type='button';b.addEventListener('click',fn);return b;
  }
  const launch=()=>document.getElementById(buttonId);
  function closeCatalogue(){
    stopWatch();closePanel();launch()?.focus({preventScroll:true});
  }
  function appendHeading(container,s){container.append(node('h3','brandCatalogSection',s))}
  // The page owns a bounded decoded-thumbnail cache. Catalogue DOM nodes are
  // recreated on navigation, but a previously decoded cover should not fetch
  // or advertise "loading" again. Packed ranges and standalone URLs share it.
  const coverCache=new Map(),coverLimit=32,coverRetryMs=30000;
  function touchCover(key,record){coverCache.delete(key);coverCache.set(key,record)}
  function trimCovers(){
    if(coverCache.size<=coverLimit)return;
    for(const [key,r] of coverCache){
      if(coverCache.size<=coverLimit)break;
      if(r.pending||r.nodes.some(n=>n.isConnected))continue;
      if(r.objectUrl)URL.revokeObjectURL(r.url);
      coverCache.delete(key)
    }
  }
  function markUnavailable(img){
    img.hidden=true;const cover=img.closest('.brandCatalogCover');
    cover?.classList.remove('loaded');cover?.classList.add('unavailable')
  }
  function showDecodedCover(img,r){
    const cover=img.closest('.brandCatalogCover');if(!cover)return;
    let node=r.nodes.find(n=>!n.isConnected&&n.complete&&n.naturalWidth>0);
    if(node){
      // Reparent an already decoded image from the old, detached catalogue.
      // Its complete pixels and loaded class appear in this same DOM update.
      node.className=img.className;I18N.assign(node,"alt",img.alt);node.draggable=false;node.loading='eager';node.hidden=false;
      img.replaceWith(node);cover.classList.remove('unavailable');cover.classList.add('loaded');return
    }
    // A brand overview may contain the same real thumbnail simultaneously.
    // Use the same URL; wait for the image itself before marking it loaded.
    img.hidden=false;img.loading='eager';
    const loaded=()=>{if(img.complete&&img.naturalWidth>0){cover.classList.remove('unavailable');cover.classList.add('loaded')}};
    img.addEventListener('load',loaded,{once:true});img.addEventListener('error',()=>markUnavailable(img),{once:true});
    img.src=r.url;loaded();
    if(r.nodes.length<3)r.nodes.push(img)
  }
  function coverRecord(key){
    let r=coverCache.get(key);
    if(!r){r={state:'idle',nodes:[],pending:null,url:null,objectUrl:false,retryAt:0};coverCache.set(key,r)}
    touchCover(key,r);return r
  }
  function loadCover(key,r){
    if(r.pending)return r.pending;
    if(r.state==='loaded'||r.state==='missing'||(r.state==='unavailable'&&Date.now()<r.retryAt))return Promise.resolve();
    r.pending=(async()=>{
      try{
        if(typeof packed!=='undefined'&&packed.has(key)){
          const blob=await packed.read(key,true);
          r.url=URL.createObjectURL(blob);r.objectUrl=true
        }else{
          try{r.url=typeof assets!=='undefined'&&assets.url?assets.url(key):null}catch{}
          if(!r.url){r.state='missing';return}
        }
        const image=new Image();image.decoding='async';image.draggable=false;image.src=r.url;
        await image.decode();if(!image.naturalWidth)throw Error('Empty thumbnail');
        r.nodes=[image];r.state='loaded'
      }catch{
        if(r.objectUrl)URL.revokeObjectURL(r.url);
        r.url=null;r.objectUrl=false;r.nodes=[];r.state='unavailable';r.retryAt=Date.now()+coverRetryMs
      }
    })().finally(()=>{r.pending=null;trimCovers()});
    return r.pending
  }
  function attachCover(img,c){
    const key='media/card'+c.i+'.webp',r=coverCache.get(key);
    if(r)touchCover(key,r);
    if(r?.state==='loaded'){showDecodedCover(img,r);trimCovers();return}
    if(r?.state==='missing'||r?.state==='unavailable'){
      markUnavailable(img);
      if(r.state==='missing'||Date.now()<r.retryAt){trimCovers();return}
    }
    const image=()=>{
      const r=coverRecord(key);loadCover(key,r).then(()=>{
        if(!img.isConnected)return;
        if(r.state==='loaded')showDecodedCover(img,r);else markUnavailable(img)
      })
    };
    if('IntersectionObserver' in window&&watch){img._brandLoad=image;watch.observe(img)}
    else image();
    trimCovers()
  }
  function openRoot(restoreKey,restoreScroll=0){
    stopWatch();
    if(state!=='garage')return;
    const data=groups();
    dialog('品牌車庫','<div id="brandCatalog" class="brandCatalog"></div>',closeCatalogue);
    const root=document.getElementById('brandCatalog');
    root.append(node('p','brandCatalogLead','按品牌瀏覽所有可遊玩的車輛。選定座駕後，回車庫用「設定常用」放入快捷車位。'));
    // The category cards share the existing lazy packed thumbnail path.
    if('IntersectionObserver' in window)watch=new IntersectionObserver(entries=>{
      for(const e of entries)if(e.isIntersecting&&e.target.isConnected){watch?.unobserve(e.target);e.target._brandLoad?.();delete e.target._brandLoad}
    },{root:document.getElementById('panel'),rootMargin:'100px'});
    const quick=node('div','brandCatalogQuick');
    function groupCard(g,kind){
      const card=button('brandCatalogBrand '+kind,undefined,()=>openCars(g.key,g.label,g.cars));
      card.dataset.brandKey=g.key;
      const main=node('div','brandCatalogName',g.label);
      const info=node('span','brandCatalogCount',g.cars.length+' 輛');
      const arrow=node('span','brandCatalogArrow','›');arrow.setAttribute('aria-hidden','true');
      // Prefer the car already selected, otherwise the first actually playable member.
      const representative=g.cars.find(c=>c.i===pref.car)||g.cars[0];
      if(representative){
        const cover=node('div','brandCatalogCover brandCatalogGroupCover');
        const img=node('img','brandCatalogImage');I18N.assign(img,"alt",'');img.decoding='async';img.draggable=false;img.loading='lazy';
        cover.append(img);card.dataset.representativeCar=String(representative.i);attachCover(img,representative);
        card.append(cover);
      }
      card.append(main,info,arrow);
      I18N.attr(card,'aria-label',g.label+'，'+g.cars.length+' 輛車');
      return card;
    }
    quick.append(groupCard({key:'all',label:'所有車款',cars:data.list},'brandCatalogAll'));
    if(data.original.length)quick.append(groupCard({key:'original',label:'天駛原創',cars:data.original},'brandCatalogOriginal'));
    root.append(quick);
    if(data.brands.length){
      appendHeading(root,'實際品牌・非官方重製');
      const grid=node('div','brandCatalogGrid');data.brands.forEach(g=>grid.append(groupCard(g,'brandCatalogReplica')));root.append(grid);
    }
    if(data.fiction.length){
      appendHeading(root,'天駛原創品牌');
      const grid=node('div','brandCatalogGrid');data.fiction.forEach(g=>grid.append(groupCard(g,'brandCatalogFiction')));root.append(grid);
    }
    const choices=[...root.querySelectorAll('button[data-brand-key]')];
    const restored=choices.find(b=>b.dataset.brandKey===restoreKey)||choices[0];
    const panel=$('panel');
    // Preserve the catalogue's actual vertical position when returning from a brand.
    if(restoreKey&&restored){
      panel.scrollTop=restoreScroll;
      const view=panel.getBoundingClientRect(),card=restored.getBoundingClientRect(),head=panel.querySelector('.head')?.getBoundingClientRect(),visibleTop=Math.max(view.top,head?.bottom||view.top);
      if(card.bottom>view.bottom-8)panel.scrollTop+=card.bottom-view.bottom+8;
      else if(card.top<visibleTop+8)panel.scrollTop-=visibleTop-card.top+8
    }
    restored?.focus({preventScroll:true});
  }
  function openCars(key,label,cars){
    stopWatch();
    if(state!=='garage')return;
    const rootScroll=$('panel').scrollTop;
    dialog('品牌車庫','<div id="brandCatalog" class="brandCatalog"></div>',()=>openRoot(key,rootScroll));
    const root=document.getElementById('brandCatalog');
    const close=document.querySelector('#panel>.head>.close');
    if(close)I18N.attr(close,'aria-label','返回品牌分類');
    const top=node('div','brandCatalogHeader');
    const back=button('brandCatalogBack','‹ 返回品牌',()=>openRoot(key,rootScroll));
    const title=node('h3','brandCatalogTitle',label+' · '+cars.length+' 輛');
    top.append(back,title);root.append(top);
    const list=node('div','brandCatalogCars');
    if('IntersectionObserver' in window)watch=new IntersectionObserver(entries=>{
      for(const e of entries)if(e.isIntersecting&&e.target.isConnected){watch?.unobserve(e.target);e.target._brandLoad?.();delete e.target._brandLoad}
    },{root:document.getElementById('panel'),rootMargin:'100px'});
    for(const c of cars){
      const card=button('brandCatalogCar',undefined,()=>{
        if(!carlist[c.i]||carlist[c.i]!==c)return;
        stopWatch();select(c.i);sfx('pick');closePanel();
        launch()?.focus({preventScroll:true});
      });
      card.dataset.catalogCar=String(c.i);card.setAttribute('aria-pressed',String(pref.car===c.i));
      if(pref.car===c.i)card.classList.add('on');
      const cover=node('div','brandCatalogCover');
      const img=node('img','brandCatalogImage');I18N.assign(img,"alt",'');img.decoding='async';img.draggable=false;img.loading='lazy';cover.append(img);attachCover(img,c);
      const text=node('div','brandCatalogCarText');
      text.append(node('strong','brandCatalogModel',c.full||[c.name,c.id].filter(Boolean).join(' ')));
      const stats=node('span','brandCatalogMeta',[c.drive,c.style,c.speed&&c.speed+' km/h'].filter(Boolean).join(' · '));
      text.append(stats);
      const variant=variantLabel(c);
      if(variant)text.append(node('span','brandCatalogVariant',variant));
      if(pref.car===c.i)text.append(node('span','brandCatalogSelected','目前座駕'));
      card.append(cover,text);list.append(card);
    }
    root.append(list);back.focus({preventScroll:true});
  }
  function install(){
    const title=document.querySelector('#garage .selectionhead .sectiontitle');
    if(!title||launch())return;
    const b=button('brandGarageOpen','品牌車庫',()=>{if(state==='garage'&&document.getElementById('modal').hidden)openRoot()});
    b.id=buttonId;b.setAttribute('aria-haspopup','dialog');I18N.attr(b,'aria-label','開啟品牌車庫');
    const label=[...title.childNodes].find(n=>n.nodeType===Node.TEXT_NODE&&I18N.originalText(n).includes('選擇車輛'));
    if(label)label.replaceWith(b);else title.insertBefore(b,title.querySelector('.count'));

  }
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',install,{once:true});
  else install();
})();

/* Garage scene menu. Same booth pattern as paint, rims and plates; the car moves aside
   for it. The choice is remembered on its own, outside the game save. */
;(()=>{
 if(typeof garageScenes==='undefined'||!garageScenes)return;
 const make=(tag,id,text)=>{const e=document.createElement(tag);if(id)e.id=id;if(text)I18N.assign(e,'textContent',text);return e};
 const trigger=make('button','openScene');trigger.type='button';trigger.hidden=true;
 trigger.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M3 20V9l9-5 9 5v11M7 20v-7h10v7M7 16h10"/></svg>';const label=make('b','sceneLabel','灰色攝影棚');trigger.append(label);$('colors').append(trigger);
 const box=make('section','sceneBooth');box.hidden=true;I18N.attr(box,'aria-label','車庫場景');
 const head=make('div');head.className='paintHead';head.append(make('strong','','車庫場景'));
 const note=make('div','sceneNote');note.setAttribute('role','status');
 const choices=make('div','sceneChoices');choices.setAttribute('role','group');I18N.attr(choices,'aria-label','選擇車庫場景');
 const foot=make('div');foot.className='paintFoot';const cancel=make('button','sceneCancel','取消'),save=make('button','sceneSave','完成');cancel.type=save.type='button';foot.append(cancel,save);
 box.append(head,note,choices,foot);$('plateBooth').after(box);
 let before='studio',wanted='studio',names={studio:'灰色攝影棚'};
 function update(){
  const s=garageScenes.state,busy=s.status==='loading';if(!busy&&box.hidden)wanted=garageScenes.active||'studio';
  for(const b of choices.children){const on=b.dataset.scene===wanted;b.classList.toggle('on',on);b.classList.toggle('busy',busy&&on);b.setAttribute('aria-pressed',String(on))}
  I18N.assign(note,'textContent',busy?'正在載入場景…':s.status==='error'?'場景載入失敗，已保留原本的車庫。點一下可以重試。':'選擇車子停放的場景，不影響比賽。');
  I18N.assign(label,'textContent',names[garageScenes.active]||'灰色攝影棚')
 }
 async function pick(id){
  wanted=id;update();const result=await garageScenes.select(id);
  if(result.status==='error'||result.status==='unknown')wanted=garageScenes.active||'studio';
  if(result.status!=='stale')update()
 }
 async function fill(){
  const list=await garageScenes.list();names=Object.fromEntries(list.map(x=>[x.id,x.name]));
  if(choices.children.length!==list.length)choices.replaceChildren(...list.map(x=>{
   const b=make('button');b.type='button';b.dataset.scene=x.id;const img=make('img');img.alt='';img.width=640;img.height=360;img.loading='lazy';img.decoding='async';img.src=x.thumbnail;img.onerror=()=>{img.style.visibility='hidden'};
   b.append(img,make('span','',x.name));b.onclick=()=>pick(x.id);return b}));
  update()
 }
 function open(){
  if(!box.hidden||trigger.disabled)return;before=wanted=garageScenes.active||'studio';box.hidden=false;$('app').classList.add('painting','rimming');update();dirty=true;
  fill().then(()=>{if(!box.hidden)(choices.querySelector('.on')||cancel).focus({preventScroll:true})})
 }
 function close(commit){
  if(box.hidden)return;if(commit)garageScenes.remember(wanted);else if(wanted!==before||garageScenes.active!==before)garageScenes.select(before);
  box.hidden=true;$('app').classList.remove('painting','rimming');dirty=true;update()
 }
 trigger.onclick=open;cancel.onclick=()=>close(false);save.onclick=()=>close(true);
 // While the booth is open the garage shortcuts rest; buttons keep their own keys.
 window.addEventListener('keydown',e=>{if(box.hidden)return;e.stopImmediatePropagation();if(e.key==='Escape'){e.preventDefault();close(false)}},true);
 window.addEventListener('garage-scene',update);
 const gate=()=>{const off=!ready||!garageScenes.active;if(trigger.disabled!==off){trigger.disabled=off;I18N.assign(trigger,'title',off?'2D 相容模式沒有車庫場景':'選擇車子停放的場景')}};
 gate();garageScenes.gate=gate;fill()
})();

/* Astra garage customization hub. Append after game.js, independently of brand catalogue.
   Retains every underlying control and its actual original handlers. */
;(()=>{
  const hubId='customizeCarOpen';
  let activeSource=null;
  const ids=[
    {key:'paint',trigger:'openPaint',booth:'paintBooth',cancel:'paintCancel',title:'車身烤漆',detail:'顏色、飽和度與亮度'},
    {key:'rim',trigger:'openRims',booth:'rimBooth',cancel:'rimCancel',title:'輪圈工坊',detail:'選擇已支援的實體輪圈款式'},
    {key:'plate',trigger:'openPlate',booth:'plateBooth',cancel:'plateCancel',title:'自訂車牌',detail:'目前座駕的獨立車牌號碼'},
    {key:'scene',trigger:'openScene',booth:'sceneBooth',cancel:'sceneCancel',title:'車庫場景',detail:'選擇車子停放的場景'},
    {key:'parts',trigger:'openParts',booth:'partsBooth',cancel:'partsDone',title:'車門與車蓋',detail:'打開車門、前蓋、引擎蓋和尾翼'}
  ];
  const q=id=>document.getElementById(id);
  const node=(t,k,s)=>{let e=document.createElement(t);if(k)e.className=k;if(s!==undefined)I18N.assign(e,"textContent",s);return e};
  function btn(k,s,f){const b=node('button',k,s);b.type='button';b.addEventListener('click',f);return b}
  function focusHub(){q(hubId)?.focus({preventScroll:true})}
  function syncLiveHub(){
    const modal=q('modal'),app=q('app'),active=state==='garage'&&!!modal&&!modal.hidden&&!!(q('customizeCarPage')||q('nitroUpgradePage'));
    if(app.classList.contains('customizeLive')!==active){app.classList.toggle('customizeLive',active);if(modal)modal.classList.toggle('customizeLiveModal',active);dirty=true}
  }
  function closeHub(){closePanel();syncLiveHub();focusHub()}
  function boothOpen(){return ids.some(x=>q(x.booth)&&!q(x.booth).hidden)}
  function openHub(restoreKey){
    if(state!=='garage'||boothOpen()||!q('modal').hidden)return;
    rimUI?.update();if(typeof garageScenes!=='undefined')garageScenes?.gate?.();if(typeof carParts!=='undefined')carParts.gate();
    dialog('自訂車輛','<div id="customizeCarPage" class="customizeCarPage"></div>',closeHub);
    const page=q('customizeCarPage');
    const car=carlist[pref.car];
    const summary=node('div','customizeCarSummary');
    summary.append(node('small','customizeCarEyebrow','目前座駕'),node('strong','customizeCarModel',car?.full||'目前車輛'));
    page.append(summary,node('p','customizeCarHint','選擇要調整的項目。烤漆、輪圈、車牌與氮氣容量均可自訂。'));
    const list=node('div','customizeCarList');
    for(const def of ids){
      const original=q(def.trigger);
      if(!original||!q(def.booth))continue;
      const disabled=original.disabled;
      const card=btn('customizeCategory',undefined,()=>{
        if(original.disabled)return;
        closePanel();syncLiveHub();activeSource=def.key;original.click();
        // Keep the original opening path authoritative; if it refuses,
        // return to this category page without fabricating success.
        if(q(def.booth).hidden){activeSource=null;openHub(def.key)}
      });
      card.dataset.customizeCategory=def.key;card.disabled=disabled;
      card.setAttribute('aria-controls',def.booth);
      let value='';
      const icon=node('span','customizeCategoryIcon');
      icon.setAttribute('aria-hidden','true');
      if(def.key==='paint'){
        value=paint[pref.car]||q('paintCode')?.textContent||'';
        icon.classList.add('customizeSwatch');
        if(/^#[0-9a-f]{6}$/i.test(value))icon.style.setProperty('--customize-swatch',value);
      }else if(def.key==='rim'){
        value=q('rimLabel')?.textContent||'';
        if(original.querySelector('svg'))icon.append(original.querySelector('svg').cloneNode(true));
        else I18N.assign(icon,"textContent",'◉');
      }else if(def.key==='scene'||def.key==='parts'){
        value=q(def.key+'Label').textContent;icon.append(original.querySelector('svg').cloneNode(true));
      }else{
        value=pref.plate||q('plateLabel')?.textContent||'';
        icon.classList.add('customizePlateIcon');I18N.assign(icon,"textContent",'REG');
      }
      const middle=node('div','customizeCategoryText');
      middle.append(node('strong','customizeCategoryTitle',def.title),node('small','customizeCategoryDetail',disabled?(original.title||'目前車型不支援此功能'):def.detail));
      const tail=node('span','customizeCategoryValue',value||'');
      const arrow=node('span','customizeCategoryArrow',disabled?'—':'›');arrow.setAttribute('aria-hidden','true');
      card.append(icon,middle,tail,arrow);
      if(disabled)I18N.attr(card,'aria-label',def.title+'，'+(original.title||'目前不支援'));
      list.append(card);
    }
    const capacityCard=btn('customizeCategory',undefined,()=>{closePanel();openNitro()});
    capacityCard.dataset.customizeCategory='nitro';capacityCard.append(node('span','customizeCategoryIcon','⚡'));
    const capacityMiddle=node('div','customizeCategoryText');capacityMiddle.append(node('strong','customizeCategoryTitle','氮氣容量'),node('small','customizeCategoryDetail','獨立車型儲備與容量升級'));
    capacityCard.append(capacityMiddle,node('span','customizeCategoryValue',nitroCapacityUnits(pref.car,pref.nitroUpgrades[pref.car])+' U'),node('span','customizeCategoryArrow','›'));list.append(capacityCard);
    page.append(list);syncLiveHub();
    const exit=btn('customizeExit','返回車庫',closeHub);page.append(exit);
    const choices=[...list.querySelectorAll('button:not(:disabled)')];
    (choices.find(b=>b.dataset.customizeCategory===restoreKey)||choices[0]||exit).focus({preventScroll:true});
  }
  function openNitro(){
    const carId=pref.car,car=carlist[carId],original=nitroUpgradeLevel(pref.nitroUpgrades[carId]);let selected=original;
    const back=()=>{closePanel();openHub('nitro')};
    dialog('氮氣容量升級','<div id="nitroUpgradePage" class="customizeCarPage"></div>',back);
    syncLiveHub();
    const page=q('nitroUpgradePage'),summary=node('div','customizeCarSummary'),stat=node('strong','customizeCarModel');
    summary.append(node('small','customizeCarEyebrow',car.full+' · 原廠容量 '+nitroCapacityUnits(carId)+' U'),stat);
    page.append(summary,node('p','customizeCarHint','升級增加儲備量，不改變氮氣階段推力。賽中依實際消耗補充；三階仍比一階消耗快。多人容量依伺服器版本支援。'));
    const choices=node('div','customizeCarList');const buttons=[];
    function refresh(){I18N.assign(stat,"textContent",nitroCapacityUnits(carId,selected)+' U · '+(selected===0?'標準':('Lv. '+selected)));buttons.forEach((b,i)=>{b.classList.toggle('on',i===selected);b.setAttribute('aria-pressed',String(i===selected));b.style.borderColor=i===selected?'var(--accent)':'';})}
    NITRO_CAPACITY_UPGRADE.forEach((mul,i)=>{const b=btn('customizeCategory',undefined,()=>{selected=i;refresh()});b.dataset.nitroUpgrade=String(i);b.append(node('span','customizeCategoryIcon',i===0?'0':String(i)));const middle=node('div','customizeCategoryText');middle.append(node('strong','customizeCategoryTitle',i===0?'標準容量':'升級 Lv. '+i),node('small','customizeCategoryDetail',i===0?'車型原始配置':'容量 +'+Math.round((mul-1)*100)+'%'));b.append(middle,node('span','customizeCategoryValue',nitroCapacityUnits(carId,i)+' U'),node('span','customizeCategoryArrow','›'));buttons.push(b);choices.append(b)});
    page.append(choices);const actions=node('div','actions');actions.style.display='flex';actions.style.gap='10px';
    actions.append(btn('secondary','取消',back),btn('primary','套用容量',()=>{pref.nitroUpgrades[carId]=selected;persist();back()}));page.append(actions);refresh()
  }
  function install(){
    const colors=q('colors');
    if(!colors||q(hubId))return;
    const triggers=ids.filter(d=>q(d.trigger)&&q(d.booth)&&q(d.cancel));
    if(!triggers.length)return;
    const open=btn('customizeCarOpen','自訂車輛',()=>openHub());
    open.id=hubId;open.setAttribute('aria-haspopup','dialog');I18N.attr(open,'aria-label','開啟自訂車輛分類');
    const icon=node('span','customizeOpenIcon','＋');icon.setAttribute('aria-hidden','true');open.prepend(icon);
    const arrow=node('span','customizeOpenArrow','›');arrow.setAttribute('aria-hidden','true');open.append(arrow);
    colors.prepend(open);
    for(const d of triggers){
      // The old nodes stay in the DOM (hooks, disabled state, labels and
      // onclick handlers remain intact); the hub is their only visible entry.
      const trigger=q(d.trigger);trigger.hidden=true;
      const booth=q(d.booth),header=booth.querySelector('.paintHead');
      if(header&&!header.querySelector('.customizeBackToHub')){
        const back=btn('customizeBackToHub','‹ 自訂分類',()=>{
          q(d.cancel).click();
          if(booth.hidden)openHub(d.key);
        });
        I18N.assign(back,"title",'取消未儲存的變更並返回自訂分類');
        I18N.attr(back,'aria-label','取消未儲存的變更並返回自訂分類');
        header.append(back);
      }
    }
    // The original Save/Cancel and Escape preserve their original garage
    // return behaviour. Restore focus to the now-visible single entry.
    if('MutationObserver' in window){
      let wasOpen=boothOpen();
      const obs=new MutationObserver(()=>{
        const now=boothOpen();
        if(!now&&activeSource){
          const key=activeSource;activeSource=null;
          if(q('modal')?.hidden&&state==='garage')openHub(key);
        }else if(wasOpen&&!now&&q('modal')?.hidden&&state==='garage')focusHub();
        wasOpen=now;
      });
      triggers.forEach(d=>obs.observe(q(d.booth),{attributes:true,attributeFilter:['hidden']}));
      const liveObserver=new MutationObserver(syncLiveHub);liveObserver.observe(q('modal'),{attributes:true,attributeFilter:['hidden']});liveObserver.observe(q('panel'),{childList:true});
    }
  }
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',install,{once:true});
  else install();
})();

/* Career is the existing three-stage championship, not a new simulated progression system. */
(function(){
 const entry=$('entry'),event=$('event');if(!entry||!event||$('careerOpen'))return;
 const group=document.createElement('div');group.id='eventGroup';entry.insertBefore(group,event);group.append(event);
 const btn=document.createElement('button');btn.id='careerOpen';btn.type='button';I18N.attr(btn,'aria-label','生涯・巡迴賽');I18N.assign(btn,"title",'生涯・巡迴賽');I18N.assign(btn,"innerHTML",svg('cup')+'<span>生涯</span>');group.append(btn);
 const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const back=()=>{closePanel();requestAnimationFrame(()=>btn.focus({preventScroll:true}))};
 function career(){
  const saved=pref.savedCup,step=saved?Math.max(0,Math.min(tracks.length-1,saved.round)):0,car=carlist[saved?.car??pref.car],driver=saved?.drivers?.[saved.car];
  const name=car?.full||'目前車輛',pts=Number(driver?.pts)||0,champions=Number(pref.crowns)||0;
  dialog('生涯 · 巡迴賽','<div class="careerPanel"><div class="careerHero"><div><small>天駛錦標賽</small><strong>'+esc(name)+'</strong><span>'+(saved?'第 '+(step+1)+' 站／共 '+tracks.length+' 站':'三站積分制 · 使用目前車輛')+'</span></div><div class="careerPoints"><span>本季積分</span><b>'+pts+'</b><small>累計冠軍 '+champions+'</small></div></div><p>依序完成三站，按名次取得 10、7、5、3、1 分。中途離開仍保留已完成站次及原陣容。</p><div class="careerStages">'+tracks.map((t,i)=>'<div class="careerStage '+(saved&&i<step?'complete':i===step?'current':'later')+'"><span class="careerStageNum">'+String(i+1).padStart(2,'0')+'</span><span class="detail"><strong>'+esc(t.name)+'</strong><small>'+esc(t.weather)+' · '+(t.L/1000).toFixed(2)+' km</small></span><b>'+(saved&&i<step?'已完成':i===step?'下一站':'待挑戰')+'</b></div>').join('')+'</div><div class="actions careerActions">'+(saved?'<button class="secondary" id="careerRestart">重新開賽</button>':'')+'<button class="primary" id="careerBegin">'+(saved?'繼續第 '+(step+1)+' 站':'開始生涯')+'</button></div></div>',back);
  if($('careerRestart'))$('careerRestart').onclick=()=>{dialog('重新開賽','<p>清除目前巡迴賽進度？車手紀錄與已獲得的冠軍不受影響。</p><div class="actions"><button class="secondary" id="careerKeep">取消</button><button class="primary" id="careerReset">重新開賽</button></div>',career);$('careerKeep').onclick=career;$('careerReset').onclick=()=>{pref.savedCup=null;persist();eventLabel();career()}};
  $('careerBegin').onclick=()=>{pref.mode=2;persist();eventLabel();closePanel();begin()};
 }
 btn.onclick=career;
})();
