"use strict";
const lounge=(()=>{
 const riders=`<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"><circle cx="9" cy="8" r="3.5"/><path d="M2 20v-1a6 5 0 0 1 6-5h2a6 5 0 0 1 6 5v1M16 5a3.5 3.5 0 0 1 0 6.5M18 14a5 5 0 0 1 4 5v1"/></svg>`;
 const entry=document.createElement('div');
 entry.id='playRow';
 $('start').before(entry);
 I18N.assign(entry,"innerHTML",`<button id="multiPlay">${riders}<span id="netEntryLabel">${online.local?'內部連線測試':'多人連線'}</span></button><button id="randomPlay" type="button" aria-label="隨機匹配" title="跨賽道尋找公開競速房間（不含自由巡航）">隨機匹配</button>`);
 entry.append($('start'));
 $('multiPlay').onclick=()=>open();
 $('randomPlay').onclick=()=>randomMatch();

 const banner=document.createElement('div');
 banner.id='netSignal';
 banner.setAttribute('role','status');
 $('app').append(banner);
 function connection(message){
  I18N.assign(banner,"textContent",message||'');
  banner.hidden=!message;
 }
 connection('');
 const leave=()=>online.leave();
 const esc=value=>String(value??'').replace(/[&<>"']/g,c=>`&#${c.charCodeAt(0)};`);
 const clean=value=>String(value).replace(/[^a-zA-Z0-9]/g,'').toUpperCase().slice(0,6);
 const modeLabel=mode=>mode===3?'自由巡航':'賽道競速';
 const models=new Map(),portraits=new Map();
 function cached(map,key,capacity,load){
  let value=map.get(key);
  if(value)map.delete(key);
  else value=load().catch(error=>{
   if(map.get(key)===value)map.delete(key);
   throw error
  });
  map.set(key,value);
  if(map.size>capacity)map.delete(map.keys().next().value);
  return value
 }
 const packedCards=new Map();
 async function defaultCard(model){
  const key='media/card'+model+'.webp';
  if(typeof packed!=='undefined'&&packed.has(key)){
   let pending=packedCards.get(model);
   if(!pending){pending=packed.read(key,true).then(b=>URL.createObjectURL(b)).catch(e=>{packedCards.delete(model);throw e});packedCards.set(model,pending)}
   return pending
  }
  return assets.url(key)
 }
 function portrait(model,color){
  return cached(portraits,model+color,40,async()=>{
   const draw=await cached(models,model,8,async()=>{
    const source=new Image(),mask=new Image(),name='show'+model+'.webp';
    await Promise.all([assets.image(source,'media/'+name,true),assets.image(mask,'media/tint/'+name,true)]);
    const canvas=document.createElement('canvas');
    const coat=lacquer2D.layers(source,mask,canvas,320/mask.naturalWidth);
    return hex=>{coat(hex);return canvas.toDataURL()}
   });
   return draw(color)
  })
 }
 let mode,track,lastCode='',lapsTarget=1;
 const selectedLaps=()=>mode===0&&!tracks[track]?.sprint?lapsTarget:1;
 const envTimes={random:'隨機',dawn:'清晨',day:'白天',sunset:'黃昏',night:'夜晚'};
 const envWeather={random:'隨機',clear:'晴天',cloudy:'多雲',rain:'下雨',fog:'霧天'};
 const randomEnvironmentOptions=()=>({time:'random',weather:'random'});
 let createEnvironment=randomEnvironmentOptions();
 const envLabel=(e)=>e?esc(envTimes[e.time]||'隨機')+' / '+esc(envWeather[e.weather]||'隨機'):'隨機 / 隨機';
 function environmentEditor(e,apply=false){
  const opts=(key,map)=>Object.entries(map).map(([value,label])=>`<button type="button" data-env="${key}" data-value="${value}" aria-pressed="${e[key]===value}">${label}</button>`).join('');
  return `<section class="netEnvironment" aria-label="房間時間與天氣"><div class="netEnvRow"><span>時間</span><div>${opts('time',envTimes)}</div></div><div class="netEnvRow"><span>天氣</span><div>${opts('weather',envWeather)}</div></div>${apply?'<button type="button" id="netEnvApply" class="secondary netWide">套用房間環境</button>':'<small>僅建立好友房間時使用；快速配對一律隨機。</small>'}</section>`
 }
 function bindEnvironment(initial,change,apply){
  const value={...initial};
  for(const b of $('panel').querySelectorAll('button[data-env]'))b.onclick=()=>{
   value[b.dataset.env]=b.dataset.value;
   for(const el of $('panel').querySelectorAll('button[data-env="'+b.dataset.env+'"]'))el.setAttribute('aria-pressed',String(el===b));
   if(change)change({...value})
  };
  if(apply)$('netEnvApply').onclick=()=>apply({...value})
 }
 // Keep existing forms, choices, IDs and handlers. Only arrange the lobby/menu
 // or active room into scrollable content and a separate fixed action area.
 function wideNetDialog(layout){
  const p=$('panel'),net=p.querySelector('.netBody'),content=document.createElement('div');content.className='netScrollBody';
  const left=document.createElement('div'),right=document.createElement('div'),footer=document.createElement('div');
  left.className='netDialogLeft';right.className='netDialogRight';footer.className='netDialogFooter';
  for(const el of [...net.children]){
   if(el.classList.contains('actions')||el.classList.contains('netAlternate'))footer.append(el);
   else if(layout==='menu'?el.classList.contains('netEnvironment'):el.classList.contains('netList'))right.append(el);
   else left.append(el);
  }
  content.append(left,right);net.append(content,footer);p.dataset.dialogLayout='net-'+layout;
 }
 function panel(title,html,back=null,layout=''){
  connection('');
  dialog(title,`<div class="netBody">${html}</div>`,back);
  if(layout)wideNetDialog(layout);
  for(const img of $('panel').querySelectorAll('.netDriver img[data-model]')){
   const model=Number(img.dataset.model),color=img.dataset.paint;
   const pending=color?portrait(model,color).catch(()=>defaultCard(model)):defaultCard(model);
   pending.then(src=>{if(img.isConnected&&src)img.src=src}).catch(()=>{if(img.isConnected)img.removeAttribute('src')})
  }
 }
 function driver(style){
  const n=Number.isInteger(style.model)&&carlist[style.model]?style.model:0;
  const swatch=/^#[0-9a-f]{6}$/i.test(style.paint)?style.paint:carlist[n].color;
  const attr=`data-model="${n}"`+(swatch.toLowerCase()===carlist[n].color.toLowerCase()?'':` data-paint="${swatch.toUpperCase()}"`);
  return `<img alt="" ${attr}><div class="netCar"><strong>${esc(style.plate)}</strong><small><i style="background:${swatch}"></i>${esc(carlist[n].full)}</small></div>`;
 }
 function randomMatch(laps=1,x5Queue=0,e30Queue=0){lastCode='';online.connect({kind:'matchAny',mode:0,lapsTarget:[1,2,3,5,10].includes(laps)?laps:1,x5Queue,e30Queue})}
 function open(code=''){
  I18N.assign($('netEntryLabel'),"textContent",online.local?'內部連線測試':'多人連線');
  lastCode=clean(code);createEnvironment=randomEnvironmentOptions();lapsTarget=1;
  mode=pref.mode===3?3:0;
  track=tracks[pref.track]?pref.track:0;
  menu();
 }
 function switchButton(){
  return '';
 }
 function bindSwitch(){
  const button=$('netSwitch');if(button)button.onclick=online.switchMode;
 }
 function menu(){
  panel(lastCode?'加入房間':online.local?'內部連線測試':'多人連線',`
   ${online.local?'<div class="localNote">內部測試模式，非公開連線。</div>':''}
   <div class="netHint" role="status">${esc(online.availability().text)}</div>
   <div class="netDriver">${driver({model:pref.car,plate:pref.plate,paint:paint[pref.car]})}<small class="netCapacity">目前座駕<span>2–8 人</span></small></div>
   <form class="netJoin" id="netJoin">
    <input id="netCode" value="${lastCode}" aria-label="輸入六位房號" placeholder="輸入六位房號" maxlength="6" autocomplete="off" autocapitalize="characters" autocorrect="off" enterkeyhint="go" spellcheck="false">
    <button id="netEnter" class="${lastCode?'primary':'secondary'}">加入房間</button>
   </form>
   <div id="netMode" class="tabs">${[0,3].map(m=>`<button data-mode="${m}" aria-pressed="${m===mode}">${modeLabel(m)}</button>`).join('')}</div>
   <div id="netCourses">${tracks.map((t,i)=>`<button data-course="${i}" aria-pressed="${i===track}">${trackIcon(t)}<strong>${esc(t.name)}</strong><small>${(t.L/1000).toFixed(2)} km</small></button>`).join('')}</div>
   <section class="netEnvironment" id="netLapSection" aria-label="比賽圈數"><div class="netEnvRow"><span>圈數</span><div id="netLaps">${[1,2,3,5,10].map(n=>`<button type="button" data-laps="${n}" aria-pressed="${n===selectedLaps()}">${n} 圈</button>`).join('')}</div></div><small>自由巡航及衝刺固定一圈；快速配對依選定圈數。</small></section>
   ${environmentEditor(createEnvironment)}
   ${!online.local?(pref.car===26?'<small class="localNote">E30 相容多人：使用獨立車款相容配對（非遠端剛體）；可與已更新的 X5 及一般車款同場。</small>':pref.car===25?'<small class="localNote">X5 相容多人：僅與支援此車款版本的玩家配對；一般車款可加入已更新的私人房。</small>':'<label class="localNote"><input id="netX5Queue" type="checkbox"> 參與含 BMW X5 的相容配對</label>'):''}
    ${!online.local&&pref.car!==26?'<label class="localNote"><input id="netE30Queue" type="checkbox"> 參與含 BMW M3 E30 的相容配對（優先於 X5 配對）</label>':''}
   <div class="actions"><button id="netCreate" class="secondary">建立房間</button><button id="netMatch" class="primary">${pref.car===26?'E30 相容配對':pref.car===25?'X5 相容配對':riders+'快速配對'}</button><button id="netRandomMatch" class="secondary" type="button">隨機匹配</button></div>${switchButton()}`,closePanel,'menu');
  bindSwitch();
  const field=$('netCode');
  const sync=()=>{
   field.value=clean(field.value);
   $('netEnter').disabled=field.value.length!==6;
  };
  sync();
  field.oninput=sync;
  field.onkeydown=e=>{if(e.key!=='Escape')e.stopPropagation()};
  $('netJoin').onsubmit=e=>{
   e.preventDefault();
   sync();
   if(field.value.length!==6)return;
   lastCode=field.value;
   field.blur();
   online.connect({kind:'join',code:lastCode,mode,track,x5Queue:$('netX5Queue')?.checked?1:0,e30Queue:$('netE30Queue')?.checked?1:0});
  };
  const pick=(group,key,change)=>{
   const buttons=$(group).querySelectorAll('button');
   buttons.forEach(b=>b.onclick=()=>{
    change(Number(b.dataset[key]));
    buttons.forEach(el=>el.setAttribute('aria-pressed',String(el===b)));
   });
  };
  const refreshLaps=()=>{$('netLapSection').hidden=mode!==0||!!tracks[track]?.sprint;};
  pick('netMode','mode',m=>{mode=m;refreshLaps()});
  pick('netCourses','course',i=>{track=i;refreshLaps()});
  pick('netLaps','laps',n=>lapsTarget=n);refreshLaps();
  bindEnvironment(createEnvironment,e=>createEnvironment=e);
  $('netCreate').onclick=()=>{lastCode='';online.connect({kind:'create',mode,track,lapsTarget:selectedLaps(),environmentOptions:createEnvironment})};
  $('netMatch').onclick=()=>{lastCode='';online.connect({kind:'match',mode,track,lapsTarget:selectedLaps(),x5Queue:$('netX5Queue')?.checked?1:0,e30Queue:$('netE30Queue')?.checked?1:0})};
  $('netRandomMatch').onclick=()=>randomMatch(selectedLaps(),$('netX5Queue')?.checked?1:0,$('netE30Queue')?.checked?1:0);
 }
 function busy(message){
  panel(online.local?'內部連線測試':'多人連線',`<div class="netWait" role="status"><i></i>${esc(message)}</div><button class="secondary netWide" id="netCancel">取消連線</button>`);
  $('netCancel').onclick=leave;
 }
 function error(message,retry){
  panel('連線提示',`<p role="alert">${esc(message)}</p><div class="actions"><button class="secondary" id="netBack">回車庫</button><button class="primary" id="netRetry">${retry?'重新連線':'重新選擇'}</button></div>${switchButton()}`);
  $('netBack').onclick=leave;
  $('netRetry').onclick=retry||(()=>{leave();menu()});
  bindSwitch();
 }
 async function copy(value,label){
  const field=$('netManualCopy');
  try{
   await navigator.clipboard.writeText(value);
   toast(`已複製${label}`);
  }catch{
   if(!field.isConnected)return;
   field.hidden=false;
   field.value=value;
   field.focus();
   field.select();
   field.setSelectionRange(0,value.length);
   toast('請長按文字複製');
  }
 }
 function room(r,id){renderRoom(r,id,false)}
 function results(r,id){renderRoom(r,id,true)}
 function scrollHint(){
  const list=$('panel').querySelector('.netList');
  if(!list)return;
  const clipped=list.scrollHeight>list.clientHeight+1;
  $('netScrollNote').hidden=!clipped;
  list.tabIndex=clipped?0:-1
 }
 addEventListener('resize',scrollHint);
 function refreshQueueClock(){
  const q=document.getElementById('netQueueClock');if(!q||q.closest('[hidden]'))return;
  const left=Math.max(0,Math.ceil((Number(q.dataset.until)-online.serverNow())/1000));
  const text=left?'還有 '+left+' 秒配對時間':q.dataset.ready==='1'?'全員準備，等待伺服器開始':'等待全員準備';
  if(I18N.canonical(q,"textContent")!==text)I18N.assign(q,"textContent",text)
 }
 setInterval(refreshQueueClock,250);
 function renderRoom(r,id,ended){
  const me=r.players.find(p=>p.id===id);
  const host=r.host===id;
  const trackInfo=tracks[r.track];
  const cruise=r.mode===3,pending=ended&&r.phase!=='results';
  const players=[...r.players];
  const active=players.filter(p=>p.online);
  const publicReady=!ended&&r.quick&&r.publicReadyVersion===1;
  const allReady=active.length>=2&&players.every(p=>p.online&&(p.ready||!publicReady&&p.id===r.host));
  if(ended&&!cruise)players.sort((a,b)=>(a.rank||Infinity)-(b.rank||Infinity)||(a.finish??Infinity)-(b.finish??Infinity));
  function row(p){
   const rank=ended&&!cruise?`<b class="netRank">${Number.isInteger(p.rank)&&p.rank>0?p.rank:'–'}</b>`:'';
   const state=ended?(cruise?(p.dnf?'已離開':'已結束'):(p.dnf?'未完成 (DNF)':p.finish==null?(pending?'比賽中':'未完成'):fmt(p.finish))):
    !p.online?'離線':publicReady?(p.ready?'已準備':'未準備'):r.quick?'已加入':p.id===r.host?'房主':p.ready?'已準備':'準備中';
   const lit=ended?p.rank===1&&!cruise:p.online&&(p.ready||!publicReady&&(r.quick||p.id===r.host));
   return `<div role="listitem" class="netDriver${p.id===id?' netSelf':''}">${rank}${driver(p.livery)}${p.id===id?'<em>你</em>':''}<span class="netState${lit?' lit':''}">${state}</span></div>`;
  }
  const collecting=publicReady&&r.phase==='lobby';
  const capacity=Number.isInteger(r.queueCapacity)&&r.queueCapacity>=2?r.queueCapacity:8;
  const target=collecting&&Number.isInteger(r.queueTarget)?r.queueTarget:capacity;
  const gathering=collecting&&active.length>=2&&active.length===players.length&&r.queueAt>online.serverNow()&&(!r.mode?active.length<target:true);
  const collectingHint=active.length<players.length?'等待離線車手重連，座位保留 30 秒':
   active.length<2?'等待至少兩位車手加入，再開始計時':
   gathering?'已加入 '+active.length+' / '+capacity+' 人，可以先準備或取消':
   allReady?'全員準備，等待伺服器開始':'等待全員準備';
  const hint=collecting?collectingHint:active.length<players.length?'等待離線車手重連，座位保留 30 秒':
   online.local&&active.length<2?'等待測試客戶端':r.quick?(r.queueAt&&active.length>=2?'配對成功，即將自動出發':'配對成功後自動出發'):
   active.length<2?'等待另一名車手加入':!allReady?'等待所有車手準備就緒':host?'隊伍就緒，可以出發':'等待房主出發';
  const best=ended&&!cruise?r.leaders?.[0]:null;
  const tied=Number.isFinite(best?.time)&&r.leaders.some(entry=>entry.time===best.time&&entry.plate!==best.plate);
  const record=Number.isFinite(best?.time)?'<div class="netHint">賽道最快單圈　'+(tied?'並列':esc(best.plate))+'　'+fmt(best.time)+'</div>':'';
  const action=ended?'再來一場':publicReady?(me?.ready?'取消準備':'準備'):host?(cruise?'出發巡航':'開始競速'):me?.ready?'取消準備':'準備就緒';
  const actionButton=pending||!ended&&r.quick&&!publicReady?'':`<button class="primary" id="netGo" ${publicReady?`aria-pressed="${!!me?.ready}"`:!ended&&host&&!allReady?'disabled':''}>${action}</button>`;
  const invite=!ended&&!r.quick?`
    <div class="netShare">
     <button id="netCopy" aria-label="複製房號">房號 <strong>${clean(r.code)}</strong><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="8" y="8" width="12" height="13" rx="2"/><path d="M15 5V3H3v13h2"/></svg></button>
     <button id="netLink">${online.local?'另開測試視窗':'複製邀請連結'}</button>
    </div><input id="netManualCopy" aria-label="長按複製" readonly hidden>`:'';
  const supportsEnvironment=r.environmentVersion===1;
  const envSettings=r.environmentOptions||randomEnvironmentOptions();
  const envBlock=!supportsEnvironment?'<div class="netHint">目前伺服器尚未支援同步時間與天氣，使用賽道原有設定。</div>':
   ended?`<div class="netHint">本局環境　${r.raceEnvironment?envLabel(r.raceEnvironment):'賽道原有設定'}</div>`:
   !r.environmentCompatible?'<div class="netHint">有車手尚未使用新版，這局保留原賽道環境；所有車手更新後可同步自訂。</div>':
   r.quick?'<div class="netHint">時間與天氣將於出發時由伺服器隨機決定，所有車手相同。</div>':
   host?environmentEditor(envSettings,true):`<div class="netHint">房主設定　${envLabel(envSettings)}</div>`;
  const oldList=$('panel').querySelector('.netList');
  const scroll=oldList?.dataset.code===r.code?oldList.scrollTop:0;
  const bodyScroll=oldList?.dataset.code===r.code?oldList.closest('.netScrollBody')?.scrollTop||0:0;
  panel(ended?(cruise?'巡航結束':'比賽成績'):r.quick?'快速配對':online.local?'練習房間':'好友房間',`
    <div class="netLocation">${trackIcon(trackInfo)}<strong>${esc(trackInfo.name)}</strong><small>${modeLabel(r.mode)}${r.mode===0?'<span> ・ '+(r.lapsTarget||1)+' 圈</span>':''}</small><span>${ended?players.length+' 人':players.length+' / '+capacity+' 席'}<small id="netScrollNote" hidden>滑動名單</small></span></div>
    ${invite}
    ${envBlock}
    <div class="netList${players.length>4?' netFullGrid':''}" data-code="${clean(r.code)}" role="list" aria-label="車手名單">${players.map(row).join('')}</div>
    ${ended?(pending?'<div class="netHint">其他車手仍在比賽，實際通過終點才更新成績。</div>':record):`<div class="netHint" role="status">${esc(hint)}${gathering?' <span id="netQueueClock" data-until="'+r.queueAt+'" data-ready="'+(allReady?'1':'0')+'"></span>':''}</div>`}
    <div class="actions"><button class="secondary" id="netLeave">${!ended&&r.quick?'取消配對':'離開房間'}</button>${actionButton}</div>`,null,ended?'':'room');
  $('panel').querySelector('.netList').scrollTop=scroll;
  const body=$('panel').querySelector('.netScrollBody');if(body)body.scrollTop=bodyScroll;
  scrollHint();refreshQueueClock();
  if(invite){
   $('netCopy').onclick=()=>copy(clean(r.code),'房號');
   $('netLink').onclick=()=>online.local?window.open(online.invite(),'_blank','noopener'):copy(online.invite(),'邀請連結');
  }
  if(supportsEnvironment&&r.environmentCompatible&&!ended&&!r.quick&&host)bindEnvironment(envSettings,null,online.environment);
  $('netLeave').onclick=leave;
  if(actionButton)$('netGo').onclick=()=>ended?online.rematch():publicReady||!host?online.ready(!me?.ready):online.start();
 }
 return {open,busy,error,room,results,connection};
})();


// Hold Tab to inspect the actual participants without taking keyboard focus.
const racePlayerList=(()=>{
 const panel=document.createElement('section');
 panel.id='racePlayerList';panel.hidden=true;I18N.attr(panel,'aria-label','\u73a9\u5bb6\u5217\u8868');
 I18N.assign(panel,"innerHTML",'<header><strong>\u73a9\u5bb6\u5217\u8868</strong><small></small></header><table aria-label="\u53c3\u8cfd\u8eca\u624b"><thead><tr><th>\u540d\u6b21</th><th>\u8eca\u724c</th><th>\u8eca\u578b</th><th>\u72c0\u614b</th><th>\u5b8c\u8cfd\u6642\u9593</th><th>Ping</th></tr></thead><tbody></tbody></table><footer><kbd>Tab</kbd> \u653e\u958b\u95dc\u9589</footer>');
 const race=$('race');race.append(panel);
 const body=panel.querySelector('tbody'),header=panel.querySelector('small'),footer=panel.querySelector('footer');
 // Same live roster for keyboard hold and the phone's explicit toggle. No new roster data.
 const toggle=document.createElement('button');toggle.type='button';toggle.id='raceRosterToggle';
 toggle.setAttribute('aria-controls',panel.id);toggle.setAttribute('aria-expanded','false');toggle.setAttribute('aria-pressed','false');
 I18N.attr(toggle,'aria-label','開啟車手列表');I18N.assign(toggle,"title",'車手列表');
 I18N.assign(toggle,"innerHTML",'<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="5" cy="5" r="1"/><circle cx="5" cy="12" r="1"/><circle cx="5" cy="19" r="1"/><path d="M10 5h11M10 12h11M10 19h11"/></svg><span>車手</span>');
 race.querySelector('.hudRight').append(toggle);
 const touch=matchMedia('(pointer:coarse),(any-pointer:coarse),(max-width:900px)');
 let held=false,touchOpen=false,timer=0,signature='';
 const showing=()=>held||touchOpen;
 const active=()=>state==='racing'&&!!sim&&!sim.over&&!race.hidden&&!document.hidden&&$('modal').hidden&&$('film').hidden;
 function sync(){
  toggle.setAttribute('aria-expanded',String(showing()));toggle.setAttribute('aria-pressed',String(touchOpen));
  I18N.attr(toggle,'aria-label',touchOpen?'關閉車手列表':'開啟車手列表');
  I18N.assign(footer,"innerHTML",touchOpen?'再點車手關閉':'<kbd>Tab</kbd> 放開關閉')
 }
 const stop=()=>{held=false;touchOpen=false;panel.hidden=true;clearTimeout(timer);timer=0;signature='';sync()};
 function refresh(){sync();if(!showing()||!active())return stop();if(!timer)paint()}
 toggle.onclick=e=>{e.stopPropagation();if(!touch.matches||!active())return stop();touchOpen=!touchOpen;refresh()};
 const touchChange=()=>{if(!touch.matches&&touchOpen){touchOpen=false;refresh()}};
 if(touch.addEventListener)touch.addEventListener('change',touchChange);else touch.addListener?.(touchChange);
 function rows(s){
  if(s.online)return online.playerList(s);
  const entries=s.rigid?.entries;
  const progress=new Map((Array.isArray(entries)?entries:[]).map(e=>[e.c,e.rankValue]));
  const cars=s.cars.slice().sort((a,b)=>{
   if(a.finish!=null||b.finish!=null)return (a.finish??Infinity)-(b.finish??Infinity)||a.i-b.i;
   return (progress.get(b)??b.d)-(progress.get(a)??a.d)||a.i-b.i;
  });
  return cars.map((c,i)=>({slot:c.i,rank:i+1,model:c.model?.i,plate:c.livery?.plate,self:c===s.me,ai:c!==s.me,online:true,finish:c.finish,dnf:!!c.dnf}))
 }
 function paint(){
  timer=0;if(!showing()||!active())return stop();
  const cruise=sim.mode===3&&!sim.track.sprint;
  const data=rows(sim).sort((a,b)=>cruise?(a.slot??Infinity)-(b.slot??Infinity):(a.rank>0?a.rank:Infinity)-(b.rank>0?b.rank:Infinity)||(a.slot??Infinity)-(b.slot??Infinity));
  const text=data.map(p=>{
   const finish=Number.isFinite(p.finish)&&p.finish>=0;
   const rank=cruise&&Number.isInteger(p.slot)&&p.slot>=0?String(p.slot+1):!cruise&&!p.dnf&&Number.isInteger(p.rank)&&p.rank>0?String(p.rank):'\u2014';
   const name=String(p.plate||'\u2014');
   const model=Number.isInteger(p.model)?carlist[p.model]?.full:null;
   const status=p.dnf?'DNF':finish?'\u5df2\u5b8c\u8cfd':!p.online?'\u96e2\u7dda':sim.count>0?'\u6e96\u5099\u4e2d':cruise?'\u884c\u99db\u4e2d':'\u7af6\u901f\u4e2d';
   return {self:p.self,ai:p.ai,rank,name,model:model||'\u2014',status,time:finish&&!p.dnf?fmt(p.finish):'\u2014',ping:Number.isInteger(p.pingMs)?p.pingMs+' ms':'\u2014'};
  });
  const next=JSON.stringify(text);
  if(next!==signature){
   signature=next;I18N.assign(panel.querySelector('th'),"textContent",cruise?'\u8eca\u4f4d':'\u540d\u6b21');I18N.assign(header,"textContent",(sim.online?'\u591a\u4eba\u9023\u7dda':'\u55ae\u4eba\u6a21\u5f0f')+'  /  '+text.length+' \u8eca');
   const frag=document.createDocumentFragment();
   for(const p of text){
    const tr=document.createElement('tr');if(p.self)tr.className='raceListSelf';
    for(const [key,value] of Object.entries({rank:p.rank,name:p.name,model:p.model,status:p.status,time:p.time,ping:p.ping})){
     const td=document.createElement('td');I18N.assign(td,"textContent",value);if(key==='ping')I18N.assign(td,"title",value);
     if(key==='name'&&(p.self||p.ai)){const tag=document.createElement('span');tag.className='raceListTag';I18N.assign(tag,"textContent",p.self?'\u4f60':'AI');td.append(tag)}
     tr.append(td)
    }frag.append(tr)
   }body.replaceChildren(frag)
  }
  panel.hidden=false;timer=setTimeout(paint,220);
 }
 window.addEventListener('keydown',e=>{
  if(e.code!=='Tab'||!active())return;
  // Preserve Ctrl+Tab (browser tabs); ordinary/Shift+Tab during driving
  // does not change focus. A game menu is never in this active condition.
  if(e.ctrlKey||e.altKey||e.metaKey)return;e.preventDefault();
  if(!held){held=true;refresh()}
 },true);
 window.addEventListener('keyup',e=>{if(e.code==='Tab'&&held){e.preventDefault();held=false;refresh()}},true);
 window.addEventListener('blur',stop);window.addEventListener('pagehide',stop);
 document.addEventListener('visibilitychange',()=>{if(document.hidden)stop()});
 // Observe only actual screen or dialog transitions, not the simulation loop.
 const observer=new MutationObserver(()=>{if(showing()&&!active())stop()});
 observer.observe(document.body,{attributes:true,attributeFilter:['data-screen']});
 observer.observe($('modal'),{attributes:true,attributeFilter:['hidden']});
 observer.observe($('film'),{attributes:true,attributeFilter:['hidden']});
 observer.observe(race,{attributes:true,attributeFilter:['hidden']});
 return {hide:stop};
})();

/* NEO concept UI — real game controls, same simulation and save paths.
   Opt-in ?ui=neo previews the concept; no query and ?ui=classic keep the original layout. */
;(()=>{
 if(new URLSearchParams(location.search).get('ui')!=='neo')return;
 const $n=id=>document.getElementById(id);
 let mode='lobby',lastScreen='',lastPanel='',focusReturn=null;
 const n=(tag,cl,text)=>{const e=document.createElement(tag);if(cl)e.className=cl;if(text!=null)e.textContent=text;return e};
 const tr=k=>I18N.t('ui.neo.'+k);
 const label=k=>{const e=n('span','neoLabel');e.dataset.neoKey=k;e.dataset.i18nIgnore='';e.textContent=tr(k);return e};
 const icon=k=>{const e=n('i','neoIcon');e.setAttribute('aria-hidden','true');e.innerHTML=svg(k);return e};
 function button(key,k,fn,opts={}){
  const e=n('button','neoMenuButton'+(opts.primary?' neoPrimary':'')+(opts.compact?' neoCompact':''));e.type='button';
  if(k)e.append(icon(k));e.append(label(key));
  if(opts.number)e.append(n('small','neoBtnNum',opts.number));
  e.append(n('span','neoArrow','›'));e.lastChild.setAttribute('aria-hidden','true');
  e.onclick=fn;return e
 }
 function localized(e,key){e.dataset.neoKey=key;e.dataset.i18nIgnore='';e.textContent=tr(key);return e}
 function relabel(){document.querySelectorAll('[data-neo-key]').forEach(e=>e.textContent=tr(e.dataset.neoKey));syncLive()}
 const brandOf=c=>String(c.brand||c.manufacturer||(c.replica?c.style.split('·')[0]:c.name)).trim();
 function click(id){const el=$n(id);if(el&&!el.disabled)el.click()}
 function chooseMode(next,restoreFocus=false){mode=next;if(next!=='garage'&&typeof carParts!=='undefined')carParts.closeAll();document.body.classList.toggle('neo-garage-page',mode==='garage');localized($n('neoHeading'),next==='garage'?'garage':'lobby');$n('neoHeadingCode').textContent=next==='garage'?'GARAGE':'LOBBY';dirty=true;syncLive();if(restoreFocus)(mode==='garage'?$n('neoBrandValue'):$n('neoGarageOpen'))?.focus({preventScroll:false})}
 function modelStep(direction){
  const c=carlist[pref.car],group=carlist.filter(v=>brandOf(v).toUpperCase()===brandOf(c).toUpperCase());if(group.length<2){click('brandGarageOpen');return}
  const index=group.findIndex(v=>v.i===pref.car);select(group[mod(index+direction,group.length)].i);syncLive()
 }
 function openCategory(key){
  click('customizeCarOpen');
  const item=$n('panel').querySelector('[data-customize-category="'+key+'"]');
  if(item&&!item.disabled)item.click()
 }
 function row(key,valueId,handler,arrows=false){
  const r=n('div','neoGarageRow');r.append(label(key));
  if(arrows){const prev=n('button','neoChange','‹');prev.type='button';prev.setAttribute('aria-label','Previous');prev.onclick=()=>modelStep(-1);r.append(prev)}
  const b=n('button','neoValue');b.type='button';b.id=valueId;b.onclick=handler;r.append(b);
  if(arrows){const next=n('button','neoChange','›');next.type='button';next.setAttribute('aria-label','Next');next.onclick=()=>modelStep(1);r.append(next)}
  else{const chevron=n('span','neoArrow','›');chevron.setAttribute('aria-hidden','true');r.append(chevron);r.onclick=event=>{if(!event.target.closest('button'))b.click()}}
  return r
 }
 function syncLive(){
  if(!$n('neoModelNo')||!carlist[pref.car])return;
  const c=carlist[pref.car],color=paint[pref.car]||c.color,capacity=nitroCapacityUnits(pref.car,pref.nitroUpgrades[pref.car]),upgrade=nitroUpgradeLevel(pref.nitroUpgrades[pref.car]);
  function set(id,value){const el=$n(id);if(el&&el.textContent!==String(value))el.textContent=String(value)}
  set('neoModelNo',String(c.i).padStart(2,'0'));set('neoVehicleBrand',brandOf(c));set('neoPlateText',pref.plate);
  $n('neoPlatePaint').style.background=color;set('neoBrandValue',brandOf(c));set('neoModelValue',c.full);set('neoPaintValue',color.toUpperCase());set('neoPlateValue',pref.plate);
  // The original editor owns readiness, renderer support, external-asset and model gates.
  const rimSource=$n('openRims'),rimValue=$n('neoRimValue'),rimStatus=$n('rimLabel').textContent,rimReason=rimSource.title;
  rimValue.disabled=rimSource.disabled;
  set('neoRimValue',rimSource.disabled&&rimReason?rimStatus+' · '+rimReason:rimStatus);
  rimValue.title=rimReason;
  rimValue.setAttribute('aria-label',rimSource.disabled&&rimReason?rimStatus+' · '+rimReason:rimStatus);
  if($n('sceneLabel'))set('neoSceneValue',$n('sceneLabel').textContent);
  if($n('neoPartsValue')){const src=$n('openParts');carParts.gate();$n('neoPartsValue').disabled=src.disabled;$n('neoPartsValue').title=src.title;set('neoPartsValue',src.disabled?'—':$n('partsLabel').textContent)}
  set('neoNitroValue',capacity+' U · Lv '+upgrade);set('neoNitroNumber',capacity);set('neoNitroLevel','U · Lv '+upgrade);
  $n('neoNitroBar').style.width=Math.min(100,capacity/1.8)+'%';
  $n('neoPaintValue').style.setProperty('--neo-color',color);
  if(!$n('race').hidden&&sim){set('neoRaceModel',sim.me.model.full+' / '+String(sim.me.model.i).padStart(2,'0'));set('neoRacePlace',sim.online?(sim.local?tr('practice'):tr('online')):tr('local'))}
 }
 function syncPanel(){
  const panel=$n('panel'),modal=$n('modal');if(!panel||!modal)return;
  const routes=!modal.hidden&&panel.dataset.dialogLayout==='routes'&&state==='garage';
  document.body.classList.toggle('neo-event-open',routes);
  modal.classList.toggle('neo-event-modal',routes);
  const preview=$n('neoEventPreview');preview.hidden=!routes;
  if(!routes){lastPanel='';return}
  const chosen=panel.querySelector('#locations .item.on,.long-route-list .item.on,#speedTrial.on');
  const type=panel.querySelector('#typePick .on'),lap=panel.querySelector('#lapPick .on');
  const trackName=chosen?.querySelector('strong')?.textContent||chosen?.textContent||$n('route').textContent;
  const trackDetail=chosen?.querySelector('small')?.textContent||$n('mode').textContent;
  const selectedIcon=chosen?.querySelector('svg')||$n('plan').querySelector('svg');
  const signature=[trackName,trackDetail,type?.textContent,lap?.textContent,selectedIcon?.outerHTML].join('|');
  if(signature===lastPanel)return;lastPanel=signature;
  $n('neoEventName').textContent=trackName;$n('neoEventDetail').textContent=trackDetail;
  $n('neoEventMode').textContent=[type?.textContent,lap?.textContent].filter(Boolean).join(' / ');
  const map=$n('neoEventMap');map.replaceChildren();if(selectedIcon)map.append(selectedIcon.cloneNode(true))
 }
 function mount(){
  if($n('neoRail'))return;
  const garage=$n('garage'),entry=$n('entry'),deck=garage.querySelector('.deck'),selection=deck.querySelector('.selection'),header=garage.querySelector('header'),brand=$n('brand'),spec=$n('spec');
  if(!garage||!entry||!selection||!header||!brand||!spec||!$n('careerOpen')||!$n('brandGarageOpen'))return;
  document.body.classList.add('neo-ui');
  // Result layout is left-sided on desktop. Preserve every original shot,
  // camera path, lens and physics; move only its projection center.
  const classicFinishCamera=postFinishCamera;
  postFinishCamera=function(s,width=W,height=H){const v=classicFinishCamera(s,width,height);if(document.body.classList.contains('neo-ui')&&innerWidth>900&&innerWidth>innerHeight)v.origin=width*.70;return v};
  const rail=n('section','neoRail');rail.id='neoRail';garage.prepend(rail);rail.append(brand);
  const heading=n('div','neoHeadingRow'),h=n('h2');h.id='neoHeading';localized(h,'lobby');const code=n('b','neoCode','LOBBY');code.id='neoHeadingCode';heading.append(h,code);rail.append(heading);
  rail.append(entry);const eventGroup=$n('eventGroup'),event=$n('event'),career=$n('careerOpen'),play=$n('playRow'),multi=$n('multiPlay'),random=$n('randomPlay'),start=$n('start');
  const current=n('div','neoCurrent');current.append(label('currenttrack'),eventGroup);entry.prepend(current);
  const lobby=n('nav','neoLobbyMenu');lobby.id='neoLobbyMenu';
  lobby.append(button('single','flag',()=>click('event'),{primary:true,number:'01'}),
    button('garage','car',()=>chooseMode('garage',true),{number:'02'}));lobby.lastElementChild.id='neoGarageOpen';
  multi.classList.add('neoMenuButton');multi.append(n('small','neoBtnNum','03'),n('span','neoArrow','›'));lobby.append(multi,
    button('settings','option',()=>click('settings'),{number:'04'}),button('intro','camera',()=>introFilm.show(true)));
  entry.append(lobby);
  const shortcuts=n('div','neoShortcuts');shortcuts.id='neoShortcuts';shortcuts.append(career,random,start);entry.append(shortcuts);
  const gmenu=n('div','neoGarageMenu');gmenu.id='neoGarageMenu';
  gmenu.append(row('brand','neoBrandValue',()=>click('brandGarageOpen')),row('model','neoModelValue',()=>click('brandGarageOpen'),true),row('paint','neoPaintValue',()=>openCategory('paint')),row('rim','neoRimValue',()=>openCategory('rim')),row('nitro','neoNitroValue',()=>openCategory('nitro')),...(typeof garageScenes!=='undefined'&&garageScenes?[row('scene','neoSceneValue',()=>openCategory('scene'))]:[]),...(typeof carParts!=='undefined'?[row('parts','neoPartsValue',()=>openCategory('parts'))]:[]),row('plate','neoPlateValue',()=>openCategory('plate')));
  const colors=$n('colors');gmenu.append(colors);gmenu.append(button('backlobby','recover',()=>chooseMode('lobby',true),{primary:true}));rail.append(gmenu);
  const tag=spec.querySelector('.tag'),number=n('b','neoModelNo');number.id='neoModelNo';const maker=n('b','neoVehicleBrand');maker.id='neoVehicleBrand';tag.prepend(number,maker);
  const plate=n('div','neoPlate');plate.id='neoPlate';const swatch=n('i');swatch.id='neoPlatePaint';const pt=n('b');pt.id='neoPlateText';pt.dataset.i18nIgnore='';plate.append(swatch,pt);garage.append(plate);
  const favorites=n('div','neoFavorites');favorites.id='neoFavorites';favorites.append(selection);garage.append(favorites);
  const stats=n('div','neoStats');stats.id='neoStats';stats.append($n('bars'));const nitro=n('div','neoNitroStat stat'),top=n('div');top.append(label('nitro'));const val=n('b');const num=n('span');num.id='neoNitroNumber';const unit=n('small');unit.id='neoNitroLevel';val.append(num,unit);top.append(val);const meter=n('div'),bar=n('i');bar.id='neoNitroBar';meter.append(bar);nitro.append(top,meter);stats.append(nitro);garage.append(stats);
  const footer=n('footer','neoKeyFooter');footer.id='neoKeyFooter';
  for(const [key,action] of [['ESC','back'],['↑ ↓','select'],['← →','change'],['ENTER','confirm'],['Q / E','rotate']]){const pair=n('span','neoKeyPair');pair.append(n('kbd','',key),label(action));footer.append(pair)}
  garage.append(footer);
  const preview=n('aside','neoEventPreview');preview.id='neoEventPreview';preview.hidden=true;preview.setAttribute('aria-hidden','true');const details=n('div','neoEventDetails');details.append(n('small','neoCode','CIRCUIT'));const name=n('strong');name.id='neoEventName';const detail=n('p');detail.id='neoEventDetail';const opts=n('p');opts.id='neoEventMode';details.append(name,detail,opts);const map=n('div','neoEventMap');map.id='neoEventMap';preview.append(details,map);$n('modal').append(preview);
  const race=$n('race'),meta=n('div','neoRaceMeta');meta.id='neoRaceMeta';meta.append(n('strong','neoRaceBrand','SKYDRIVE'));const m=n('span');m.id='neoRaceModel';const where=n('b');where.id='neoRacePlace';meta.append(m,where);race.append(meta);
  const mapBox=n('div','neoMiniMap');mapBox.id='neoMiniMap';mapBox.append($n('map'));race.append(mapBox);
  document.addEventListener('skydrive-languagechange',()=>{relabel();lastPanel='';syncPanel()});
  const obs=new MutationObserver(()=>{syncLive();syncPanel();const screen=document.body.dataset.screen;if(screen!==lastScreen){if(screen==='garage'&&lastScreen&&lastScreen!=='garage')chooseMode('lobby');lastScreen=screen}});
  obs.observe($n('model'),{childList:true,subtree:true,characterData:true});obs.observe($n('bars'),{childList:true,subtree:true});obs.observe($n('plateLabel'),{childList:true,characterData:true,subtree:true});obs.observe($n('panel'),{childList:true,characterData:true,subtree:true,attributes:true,attributeFilter:['class','data-dialog-layout']});
  obs.observe($n('rimLabel'),{childList:true,characterData:true,subtree:true});obs.observe($n('openRims'),{attributes:true,attributeFilter:['disabled','title']});
  obs.observe($n('modal'),{attributes:true,attributeFilter:['hidden']});obs.observe(document.body,{attributes:true,attributeFilter:['data-screen']});obs.observe($n('race'),{attributes:true,attributeFilter:['hidden']});
  const update=()=>{syncLive();syncPanel()};document.addEventListener('click',()=>requestAnimationFrame(update),true);
  document.addEventListener('keydown',e=>{
   if(state!=='garage'||!film.hidden||!$n('modal').hidden||$n('app').classList.contains('painting')||$n('app').classList.contains('rimming')||$n('app').classList.contains('plating')||e.target.matches?.('input,textarea,select,[contenteditable]'))return;
   const menu=mode==='garage'?gmenu:entry;
   if(e.key==='Escape'&&mode==='garage'){e.preventDefault();e.stopImmediatePropagation();chooseMode('lobby',true);return}
   if(e.key==='ArrowUp'||e.key==='ArrowDown'){
    const buttons=[...menu.querySelectorAll('button:not(:disabled)')].filter(v=>v.getClientRects().length&&!v.hidden);
    if(!buttons.length)return;const i=buttons.indexOf(document.activeElement);buttons[i<0?(e.key==='ArrowUp'?buttons.length-1:0):mod(i+(e.key==='ArrowUp'?-1:1),buttons.length)].focus({preventScroll:false});e.preventDefault();e.stopImmediatePropagation();return
   }
   if(mode==='garage'&&(e.key==='ArrowLeft'||e.key==='ArrowRight')){e.preventDefault();e.stopImmediatePropagation();modelStep(e.key==='ArrowLeft'?-1:1);return}
   if(e.key.toLowerCase()==='q'||e.key.toLowerCase()==='e'){e.preventDefault();e.stopImmediatePropagation();yaw+=e.key.toLowerCase()==='q'?.18:-.18;gyro=0;dirty=true}
  },true);
  lastScreen=document.body.dataset.screen;chooseMode('lobby');syncPanel();syncLive()
 }
 if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',mount,{once:true});else mount()
})();
