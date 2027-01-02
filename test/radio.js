"use strict";
// Each scene has its own permutation and remembers its last pick across scene changes.
class ShuffleBag{
 constructor(){this.rest=[];this.last=null}
 choose(all){
  this.rest=this.rest.filter(x=>all.includes(x));
  if(!all.length)return null;
  if(!this.rest.length){
   this.rest=all.slice();
   for(let n=this.rest.length-1;n>0;n--){
    const i=Math.floor(Math.random()*(n+1));[this.rest[n],this.rest[i]]=[this.rest[i],this.rest[n]]
   }
   const end=this.rest.length-1;
   if(end>0&&this.rest[end]===this.last){
    const i=Math.floor(Math.random()*end);[this.rest[end],this.rest[i]]=[this.rest[i],this.rest[end]]
   }
  }
  this.last=this.rest.pop();return this.last
 }
 add(track){
  if(this.rest.length)this.rest.splice(Math.floor(Math.random()*(this.rest.length+1)),0,track)
 }
}
const radio=(()=>{
 const modes=['lobby','race'],shelf=window.TIANSHI_MUSIC,bags={lobby:new ShuffleBag,race:new ShuffleBag};
 const inFilm=()=>$('film')?.hidden===false, fading=new Set();
 // Each fetch is associated with the selected track, including when a deck is reused.
 let loadSerial=0;
 // Silent PCM is only used to activate the iOS media element during a real gesture.
 let primingURL=null;
 function primeIOS(deck){
  if(!ios||userPaused||!deck.loading||deck.primed||document.hidden||inFilm())return;
  if(navigator.userActivation&&!navigator.userActivation.isActive)return;
  if(!primingURL){
   const bytes=new Uint8Array(8044).fill(128,44),view=new DataView(bytes.buffer);
   for(const [offset,text] of [[0,"RIFF"],[8,"WAVE"],[12,"fmt "],[36,"data"]])for(let i=0;i<text.length;i++)bytes[offset+i]=text.charCodeAt(i);
   view.setUint32(4,8036,true);view.setUint32(16,16,true);view.setUint16(20,1,true);view.setUint16(22,1,true);view.setUint32(24,8000,true);view.setUint32(28,8000,true);view.setUint16(32,1,true);view.setUint16(34,8,true);view.setUint32(40,8000,true);
   primingURL=URL.createObjectURL(new Blob([bytes],{type:"audio/wav"}))
  }
  const token=deck.loadToken;
  deck.primed=true;deck.audio.loop=true;deck.audio.src=primingURL;
  try{deck.audio.play()?.catch(()=>{if(deck.loading&&deck.loadToken===token)deck.primed=false})}catch{deck.primed=false}
 }
 const labels={lobby:'大廳',race:'比賽'};
 let active='lobby',playing=null,sceneMusic='lobby',blocked=false,gesture=false,ac,db,memoryOnly=false,userPaused=false;
 const history={lobby:[],race:[]};
 let recoveryTimers=[],recovering=false,fromBackground=false;
 const ios=/iPad|iPhone|iPod/.test(navigator.userAgent)||(navigator.platform==="MacIntel"&&navigator.maxTouchPoints>1);
 pref.bgm??=true;pref.vol??=.48;
 const timestamp=t=>Number.isFinite(t)?Math.floor(Math.round(t)/60)+':'+String(Math.round(t)%60).padStart(2,'0'):'–:––';
 function showTime(){
  const b=$('audioTime'),deck=playing;if(!b)return;
  I18N.assign(b,"textContent",deck?timestamp(deck.loading?0:deck.audio.currentTime||0)+' / '+timestamp(deck.loading?deck.item.seconds:deck.audio.duration):'');
  $('tuneProgress').value=deck&&!deck.loading&&deck.audio.duration?(deck.audio.currentTime||0)/deck.audio.duration:0
 }
 const ui=()=>{
  const activeTrack=playing?.item;
  $('radio').classList.toggle('playing',!!playing&&!playing.loading&&!blocked&&!userPaused&&!playing.audio.paused);
  I18N.assign($('radio'),"title",activeTrack?'車載音樂 · '+activeTrack.title:'車載音樂');
  if(!$('nowSong'))return;
  showTime();
  $('nowSong').toggleAttribute('data-i18n-ignore',!!(pref.bgm&&!userPaused&&!blocked&&playing?.item?.key));
  I18N.assign($('nowSong'),"textContent",!pref.bgm?'音樂已關閉':userPaused?'已暫停'+(activeTrack?' · '+activeTrack.title:''):blocked?'點一下繼續播放':playing?playing.item.title+(playing.loading?' · …':''):labels[active]+'暫無音樂');
  I18N.assign($('nowWhere'),"textContent",labels[active]+(active===sceneMusic?'　隨機播放':'　試聽')+((playing?.item?.src||playing?.item?.packed)?'　/　Gemini':''));
  $('nextSong').disabled=!pref.bgm||!available().length;
  I18N.assign($('bgSwitch'),"textContent",pref.bgm?'音樂：開啟':'音樂：關閉');$('bgSwitch').classList.toggle('on',pref.bgm);$('bgSwitch').setAttribute('aria-pressed',String(pref.bgm));
  const prev=$('prevSong'),toggle=$('playSong'),clear=$('clearSongs');
  prev.disabled=!pref.bgm||!history[active].some(t=>available().includes(t)&&t!==activeTrack)&&!playing;
  const paused=!pref.bgm||userPaused||blocked||!playing||(!playing.loading&&playing.audio.paused);
  I18N.assign(toggle,"textContent",paused?'播放':'暫停');I18N.attr(toggle,'aria-label',paused?'播放音樂':'暫停音樂');toggle.disabled=!playing&&!available().length;
  clear.disabled=!shelf[pane].some(t=>t.key);
  document.querySelectorAll('#songList .song').forEach(b=>b.classList.toggle('now',b.track===playing?.item))
 };
 function available(){return shelf[active].filter(x=>!x.failed)}
 function gain(deck,level,d=.52){
  if(!deck)return;
  level*=deck.item.level??1;
  if(deck.node){
   const g=deck.node.gain,t=ac.currentTime;
   g.cancelScheduledValues(t);g.setValueAtTime(g.value,t);g.linearRampToValueAtTime(level,t+d)
  }else{
   clearInterval(deck.fader);
   let from=deck.audio.volume,t0=performance.now();
   deck.fader=setInterval(()=>{let s=Math.min(1,(performance.now()-t0)/(d*1000));deck.audio.volume=from*(1-s)+level*s;if(s>=1)clearInterval(deck.fader)},25)
  }
 }
 function volume(){return pref.vol*(state==='pause'?.33:state==='finish'?.75:1)}
 function fade(){
  const prev=playing;if(!prev)return;playing=null;prev.loading=false;prev.loadToken=++loadSerial;
  prev.audio.onended=prev.audio.onerror=prev.audio.ontimeupdate=prev.audio.onloadedmetadata=prev.audio.onplaying=null;
  fading.add(prev);gain(prev,0,.44);setTimeout(()=>{
   fading.delete(prev);
   clearInterval(prev.fader);prev.audio.pause();prev.audio.loop=false;prev.audio.removeAttribute('src');prev.audio.load();
   if(prev.url)URL.revokeObjectURL(prev.url);prev.url=null;
   prev.source?.disconnect();prev.node?.disconnect()
  },540)
 }
 function fail(deck){
  if(playing!==deck)return;
  deck.item.failed=true;toast('此音檔無法播放，已跳過');next()
 }
 function play(deck){
  if(deck.loading||userPaused||!pref.bgm)return;
  blocked=false;
  ac?.resume().catch(()=>{});
  const token=deck.loadToken;
  try{
   deck.audio.play()?.catch(e=>{
    if(playing!==deck||deck.loadToken!==token||document.hidden||e.name==='AbortError')return;
     if(recovering&&e.name!=='NotAllowedError')return;
    if(e.name==='NotAllowedError'){blocked=true;ui()}else fail(deck)
   });
  }catch{fail(deck)}
 }
 function next(pick=null,reuse=false,remember=true){
  if(remember&&playing?.kind===active&&playing.item!==pick&&!playing.item.failed){
   const h=history[active];if(h[h.length-1]!==playing.item)h.push(playing.item);
   if(h.length>100)h.shift()
  }
  // Keep the user-unlocked media element on iOS, even on a scene switch.
  let previous=(reuse||ios)?playing:null;
  if(previous){
   previous.loadToken=++loadSerial;previous.loading=false;
   previous.audio.onended=previous.audio.onerror=previous.audio.ontimeupdate=previous.audio.onloadedmetadata=previous.audio.onplaying=null;
   previous.audio.pause();previous.audio.loop=false;previous.audio.removeAttribute('src');previous.audio.load();
   if(previous.url)URL.revokeObjectURL(previous.url);
   previous.url=null;playing=null
  }else fade();
  blocked=false;
  if(inFilm()||!pref.bgm||!gesture||document.hidden){
   previous?.source?.disconnect();previous?.node?.disconnect();if(previous)clearInterval(previous.fader);
   ui();return
  }
  const bag=bags[active],item=pick||bag.choose(available());if(!item){previous?.source?.disconnect();previous?.node?.disconnect();if(previous)clearInterval(previous.fader);ui();return}
  if(pick){
   if(!bag.rest.length){
    bag.rest=available();
    for(let k=bag.rest.length-1;k>0;k--){const j=Math.floor(Math.random()*(k+1));[bag.rest[k],bag.rest[j]]=[bag.rest[j],bag.rest[k]]}
   }
   bag.rest=bag.rest.filter(x=>x!==pick);bag.last=pick
  }
  const audio=previous?.audio||new Audio(),deck=playing=previous||{item,audio};
  deck.item=item;deck.kind=active;deck.restoreTime=null;deck.loading=false;deck.primed=false;deck.loadToken=++loadSerial;audio.playsInline=true;
  audio.preload='auto';
  if(!previous)try{
   ac??=new (window.AudioContext||window.webkitAudioContext)();
   let src=ac.createMediaElementSource(audio),gn=ac.createGain();
   gn.gain.value=0;src.connect(gn);gn.connect(ac.destination);deck.source=src;deck.node=gn
  }catch{audio.volume=0}
  audio.ontimeupdate=audio.onloadedmetadata=()=>{if(playing===deck&&!deck.loading)showTime()};
  audio.onplaying=()=>{if(playing===deck&&!deck.loading){blocked=false;if(!deck.node||ac?.state==='running'){recovering=false;fromBackground=false}ui()}};
  audio.onended=()=>{if(playing===deck&&!deck.loading)next(null,true)};audio.onerror=()=>{if(!deck.loading&&!document.hidden&&!recovering)fail(deck)};
  const fallback=item.alt&&audio.canPlayType&&!audio.canPlayType('audio/mp4; codecs="mp4a.40.2"');
  if(item.packed){
   deck.loading=true;
   const token=deck.loadToken;
   // Resume while the initiating gesture is active; if Safari still requires
   // a second gesture for HTMLMediaElement.play, show the existing tap notice.
   ac?.resume().catch(()=>{});
   primeIOS(deck);
   const request=typeof packed==="undefined"?fetch(item.packed).then(r=>{if(!r.ok)throw Error("Missing audio");return r.blob()}):packed.read(item.packed,true);
   request.then(blob=>{
    if(playing!==deck||deck.loadToken!==token)return;
    deck.loading=false;audio.pause();audio.loop=false;
    deck.url=URL.createObjectURL(new Blob([blob],{type:item.packed.endsWith('.m4a')?'audio/mp4':'audio/mpeg'}));
    audio.src=deck.url;
    if(!document.hidden&&!inFilm()&&pref.bgm){play(deck);gain(deck,volume())}ui()
   }).catch(()=>{if(playing===deck&&deck.loadToken===token){deck.loading=false;deck.audio.pause();deck.audio.loop=false;fail(deck)}});
   ui();return
  }
  audio.src=item.file?(deck.url=URL.createObjectURL(item.file)):(fallback?item.alt:item.src);
  play(deck);gain(deck,volume());ui()
 }
 function clearRecovery(){for(const id of recoveryTimers)clearTimeout(id);recoveryTimers=[]}
 function pauseBackground(){
  clearRecovery();fromBackground=true;recovering=false;
  if(playing){playing.restoreTime=playing.audio.currentTime||0;playing.audio.pause()}
  for(const deck of fading)deck.audio.pause()
 }
 function nativeRecovery(deck){
  if(playing!==deck||!deck.node)return;
  const old=deck.audio,at=old.currentTime||deck.restoreTime||0,src=old.currentSrc||old.src;
  const audio=new Audio();audio.playsInline=true;audio.preload='auto';
  old.onended=old.onerror=old.ontimeupdate=old.onloadedmetadata=old.onplaying=null;
  old.pause();clearInterval(deck.fader);try{deck.source.disconnect();deck.node.disconnect()}catch{}
  deck.audio=audio;deck.source=deck.node=null;
  audio.ontimeupdate=()=>{if(playing===deck)showTime()};
  audio.onloadedmetadata=()=>{if(playing===deck){try{audio.currentTime=Math.min(at,Math.max(0,audio.duration-.1))}catch{}showTime()}};
  audio.onplaying=()=>{if(playing===deck){blocked=false;recovering=false;ui()}};
  audio.onended=()=>{if(playing===deck)next(null,true)};audio.onerror=()=>{if(!document.hidden&&!recovering)fail(deck)};
  audio.src=src;audio.volume=volume()*(deck.item.level??1);play(deck);ui()
 }
 function recover(trusted=false){
  if(inFilm()||!gesture||!pref.bgm||userPaused||document.hidden)return;
  if(!playing){if(available().length)next();return}
  const deck=playing;if(deck.loading){ac?.resume().catch(()=>{});if(trusted)primeIOS(deck);return}recovering=true;
  if(trusted&&ios&&fromBackground&&deck.node&&ac?.state==='interrupted'){nativeRecovery(deck);fromBackground=false;return}
  if(deck.audio.error&&deck.restoreTime!=null){try{deck.audio.load();deck.audio.addEventListener('loadedmetadata',()=>{if(playing===deck)try{deck.audio.currentTime=deck.restoreTime}catch{}},{once:true})}catch{}}
  ac?.resume().catch(()=>{});
  play(deck);gain(deck,volume(),.12);ui();
 }
 function scheduleRecovery(){
  if(document.hidden||!gesture||!pref.bgm||userPaused||inFilm())return;
  clearRecovery();recover();
  for(const delay of [180,700,1600])recoveryTimers.push(setTimeout(()=>{
   if(!playing||playing.audio.paused||(playing.node&&ac?.state!=='running'))recover();
   if(delay===1600){recovering=false;if(playing?.loading)return;if(playing&&!playing.audio.paused&&(!playing.node||ac?.state==='running'))fromBackground=false;else if(playing){blocked=true;ui()}}
  },delay))
 }
 function touch(event){
  if(inFilm())return;
  gesture=true;if(!pref.bgm||userPaused||document.hidden)return;
  if(!playing&&available().length)next();
  else if(playing&&(playing.loading||blocked||playing.audio.paused||playing.node&&ac?.state!=='running'))recover(!!event?.isTrusted);
  else if(ac&&ac.state!=='running')ac.resume().catch(()=>{})
 }
 function use(kind){active=sceneMusic=kind;next()}
 function dim(){gain(playing,volume(),.22)}
 // Pause every active deck, including a track that is still fading out.
 document.addEventListener('intro-start',()=>{
  if(pref.bgm)try{ac??=new (window.AudioContext||window.webkitAudioContext)();ac.resume().catch(()=>{})}catch{}
  playing?.audio.pause();
  for(const deck of fading)deck.audio.pause()
 });
 document.addEventListener('intro-end',touch);
 document.addEventListener('pointerdown',e=>{if(e?.pointerType!=='touch')touch()},{passive:true});
 document.addEventListener('pointerup',touch,{passive:true});
 document.addEventListener('click',touch,{passive:true});
 document.addEventListener('keydown',touch);
 document.addEventListener('visibilitychange',()=>{if(document.hidden)pauseBackground();else scheduleRecovery()});
 addEventListener('pagehide',pauseBackground);addEventListener('pageshow',scheduleRecovery);addEventListener('focus',scheduleRecovery);
 function write(op,data){
  return new Promise((resolve,reject)=>{
   if(!db)return reject();
   const tx=db.transaction('songs','readwrite');tx.oncomplete=resolve;tx.onabort=tx.onerror=reject;
   tx.objectStore('songs')[op](data)
  })
 }
 function storeSongs(){
  if(!window.indexedDB){memoryOnly=true;return}
  let req=indexedDB.open('tianshi-test.music',1);
  req.onupgradeneeded=()=>req.result.createObjectStore('songs',{keyPath:'key'});
  req.onerror=()=>{memoryOnly=true};
  req.onsuccess=()=>{
   db=req.result;
   const q=db.transaction('songs').objectStore('songs').getAll();
   q.onsuccess=()=>{
    for(let track of q.result){
     let {kind,key}=track;if(modes.includes(kind)&&!shelf[kind].some(t=>t.key===key)){shelf[kind].push(track);bags[kind].add(track)}
    }
    if(gesture&&!playing)next();if($('songList'))list()
   }
  }
 }
 try{storeSongs()}catch{memoryOnly=true}
 let pane='lobby',close;
 function list(){
  let ul=$('songList');if(!ul)return;ul.replaceChildren();
  let all=shelf[pane];
  if(!all.length)I18N.assign(ul,"textContent",'加入音檔，建立你的'+labels[pane]+'歌單。');
  all.forEach((t,i)=>{
   const row=document.createElement('div');row.className='song';row.track=t;
   const name=document.createElement('button');name.className='songPick';
   if(t.key){const rawTitle=document.createElement('span');rawTitle.dataset.i18nIgnore='';rawTitle.textContent=pad(i+1)+'　'+t.title;name.append(rawTitle);if(t.failed){const retry=document.createElement('span');I18N.assign(retry,'textContent',' · 重試');name.append(retry)}}else I18N.assign(name,"textContent",pad(i+1)+'　'+t.title+(t.failed?' · 重試':''));
   I18N.attr(name,'aria-label','播放 '+t.title);
   name.onclick=()=>{
    if(playing?.item===t&&!blocked&&!userPaused&&!playing.audio.paused)return;
    userPaused=false;pref.bgm=true;persist();t.failed=false;active=pane;next(t);list()
   };
   row.append(name);
   if(t.src||t.packed){const len=document.createElement('small');I18N.assign(len,"textContent",timestamp(t.seconds));row.append(len)}
   if(t.key){
    const x=document.createElement('button');I18N.assign(x,"innerHTML",svg('close'));I18N.attr(x,'aria-label','移除 '+t.title);x.onclick=async()=>{
     if(!confirm(I18N.translate('從'+labels[pane]+'歌單移除「'+t.title+'」？')))return;
     if(!t.temp)try{await write('delete',t.key)}catch{toast('無法移除音檔');return}
     all.splice(all.indexOf(t),1);if(playing?.item===t)next();list()
    };row.append(x)
   }
   ul.append(row)
  });
  I18N.assign($('fileNote'),"textContent",(memoryOnly?'這次加入的曲目只保留到關閉網頁。':'加入的音樂只存在這台裝置的瀏覽器。')+'點歌名試聽。大廳和比賽分開洗牌，每輪播完再重排。');
  ui()
 }
 async function addFiles(input){
  const kind=pane,files=Array.from(input.files||[]);if(!files.length)return;
  let count=0;
  for(let file of files){
   const key=JSON.stringify([kind,file.name,file.size,file.lastModified]);
   if(!file.size||shelf[kind].some(t=>t.key===key))continue;
   const t={kind,key,title:file.name.replace(/\.[^.]+$/,''),file};
   try{await write('put',t)}catch{t.temp=true;memoryOnly=true}
   shelf[kind].push(t);bags[kind].add(t);count++
  }
  input.value='';toast(count?'已加入 '+count+' 首至'+labels[kind]:'沒有新曲目');
  if(!playing&&count)next();list()
 }
 function previous(){
  if(playing&&!playing.loading&&playing.audio.currentTime>3){try{playing.audio.currentTime=0}catch{}showTime();ui();return}
  const h=history[active];let item;
  while(h.length){const t=h.pop();if(t!==playing?.item&&available().includes(t)){item=t;break}}
  if(item)next(item,false,false);else if(playing&&!playing.loading){try{playing.audio.currentTime=0}catch{}showTime();ui()}else ui()
 }
 function togglePlayback(){
  if(pref.bgm&&playing&&!userPaused&&!blocked&&(playing.loading||!playing.audio.paused)){
   userPaused=true;clearRecovery();recovering=false;playing.audio.pause();for(const deck of fading)deck.audio.pause()
  }else{
   userPaused=false;pref.bgm=true;gesture=true;persist();
   if(playing)recover(true);else next()
  }ui()
 }
 async function clearUploads(){
  const kind=pane,items=shelf[kind].filter(t=>t.key);
  if(!items.length||!confirm(I18N.translate('清除'+labels[kind]+'的 '+items.length+' 首自訂音樂？原有 Gemini 曲目會保留。')))return;
  const stored=items.filter(t=>!t.temp);
  if(stored.length)try{
   await new Promise((resolve,reject)=>{if(!db)return reject();const tx=db.transaction('songs','readwrite');tx.oncomplete=resolve;tx.onabort=tx.onerror=reject;for(const t of stored)tx.objectStore('songs').delete(t.key)})
  }catch{toast('無法清除自訂音樂');return}
  shelf[kind].splice(0,shelf[kind].length,...shelf[kind].filter(t=>!items.includes(t)));
  history[kind]=history[kind].filter(t=>!items.includes(t));
  if(items.includes(playing?.item))next(null,false,false);
  list();toast('已清除 '+items.length+' 首自訂音樂')
 }
 function show(back=closePanel,kind=active){
  pane=kind;
  close=()=>{if(sceneMusic!==active){active=sceneMusic;next()}back()};
  dialog('車載音樂','<div class="radioTop"><div><small id="nowWhere"></small><strong id="nowSong"></strong><div class="audioBar"><progress id="tuneProgress" max="1" value="0"></progress><span id="audioTime"></span></div></div><button id="nextSong" aria-label="下一首" title="下一首"><svg viewBox="0 0 24 24" fill="currentColor"><path d="M4 4v16l12-8zM17 4h3v16h-3z"/></svg></button></div><div class="row"><div class="choices"><button type="button" id="prevSong" aria-label="上一首">上一首</button><button type="button" id="playSong">播放</button></div></div><div class="row radioVol"><span>音量</span><input type="range" min="0" max="100" id="vol" aria-label="音樂音量" value="'+round(pref.vol*100)+'"><div class="choices"><button id="bgSwitch"></button></div></div>'+switchset('playlistTab',['大廳','比賽'],modes.indexOf(pane),'tabs')+'<div id="songList"></div><p id="fileNote"></p><div class="actions"><button class="secondary" id="closeList">完成</button><button class="secondary" id="clearSongs">清除自訂</button><button class="primary" id="pickSong">加入音檔</button></div><input id="audioFiles" type="file" accept="audio/*,.mp3,.m4a,.ogg,.wav,.aac,.flac" multiple hidden>',close);
  listen('playlistTab',i=>show(back,modes[i]));
  $('pickSong').onclick=()=>$('audioFiles').click();
  $('audioFiles').onchange=e=>addFiles(e.target);
  $('nextSong').onclick=()=>next();$('prevSong').onclick=previous;$('playSong').onclick=togglePlayback;$('clearSongs').onclick=clearUploads;$('closeList').onclick=close;
  $('vol').oninput=e=>{pref.vol=+e.target.value*.01;gain(playing,volume(),.03);persist()};
  $('bgSwitch').onclick=()=>{pref.bgm=!pref.bgm;userPaused=false;persist();next()};list()
 }
 icons.note='<path d="M9 17V5l12-3v14M9 9l12-3"/><ellipse cx="5.5" cy="18.5" rx="3.5" ry="2.5"/><ellipse cx="17.5" cy="17" rx="3.5" ry="2.5"/>';
 I18N.assign($('radio'),"innerHTML",svg('note'));$('radio').onclick=()=>show();
 return {use,dim,show}
})();
