'use strict';
const introFilm=(()=>{
 const find=id=>document.getElementById(id),film=find('film'),video=find('opening'),enter=find('enter'),app=find('app'),progress=find('lengthBar'),tip=find('loadTip');
 const mute=find('filmMute'),src='vanta-r9-av.mp4?v=ac6e388b5ce05d52';
 // Match the game effects' .26 master gain. The source film peaks near 0 dBFS.
 const level=.26,ios=/iPad|iPhone|iPod/.test(navigator.userAgent)||(navigator.platform==='MacIntel'&&navigator.maxTouchPoints>1);
 let filmCtx,filmGain,filmSource;
 let boot,loaded=false,active=false,skip=false,returning=false,seq=0;
 function levelAudio(off){
  // Safari on iOS can ignore HTMLMediaElement.volume; use a reusable media
  // gain on a trusted input. Other browsers need no extra audio context.
  if(ios&&!off&&!filmSource)try{
   filmCtx??=new(window.AudioContext||window.webkitAudioContext)();
   const gain=filmCtx.createGain();gain.gain.value=0;gain.connect(filmCtx.destination);
   filmSource=filmCtx.createMediaElementSource(video);filmSource.connect(gain);filmGain=gain
  }catch{}
  if(filmGain){
   video.volume=1;filmGain.gain.value=off?0:level;
   if(!off)filmCtx.resume().catch(()=>{})
  }else video.volume=level
 }
 function sound(off){
  levelAudio(off);video.muted=off;
  mute.setAttribute('aria-pressed',String(off));
  mute.setAttribute('aria-label',off?'開啟片頭原聲':'片頭靜音')
 }
 function close(){
  if(!active)return;
  skip=true;
  if(!loaded){tip.textContent='正在載入車庫';return}
  active=false;returning=false;seq++;film.hidden=true;app.inert=false;
  video.pause();video.removeAttribute('src');video.load();filmCtx?.suspend().catch(()=>{});
  document.dispatchEvent(new Event('intro-end'))
 }
 function advance(frac){
  progress.style.transform='scaleX('+frac+')';
  if(!skip)tip.textContent='載入車庫　'+Math.round(100*frac)+'%'
 }
 function done(){
  loaded=true;advance(1);tip.textContent='點一下略過';
  if(skip)close()
 }
 function play(){
  const id=++seq;
  if(!video.muted&&filmCtx)filmCtx.resume().catch(()=>{});
  video.play().catch(()=>{
   if(id!==seq||!active)return;
   if(document.hidden)returning=true;
   else close()
  })
 }
 function show(replay=false){
  if(active||!boot)return;
  film.hidden=false;app.inert=true;active=true;skip=false;returning=false;
  enter.hidden=true;tip.hidden=false;mute.hidden=false;film.classList.add('running');
  document.dispatchEvent(new Event('intro-start'));
  if(!video.getAttribute('src'))video.src=src;
  video.playsInline=true;video.defaultMuted=!pref.sound;sound(!pref.sound);
  // Respect game sound preference on entry/replay; the film's mute button
  // overrides only this playback, not the saved game preference.
  video.currentTime=0;play();
  if(replay||loaded)done();
  else{advance(.01);boot(advance).finally(done)}
 }
 enter.addEventListener('click',e=>{e.stopPropagation();show()});
 film.addEventListener('click',e=>{
  if(!active)return;
  if(e.target.closest('#filmMute')){sound(!video.muted);return}
  close()
 });
 video.onended=close;video.onerror=()=>{if(active)close()};
 document.addEventListener('visibilitychange',()=>{
  if(!active)return;
  if(document.hidden){
   returning=!video.paused;
   if(returning){seq++;video.pause()}
  }else if(returning){returning=false;play()}
 });
 window.addEventListener('keydown',e=>{
  if(film.hidden||!['Enter','Space','Escape'].includes(e.code))return;
  e.preventDefault();e.stopImmediatePropagation();if(e.repeat)return;
  if(!active){if(e.code!=='Escape')show();return}
  if(e.target===mute&&e.code!=='Escape')sound(!video.muted);
  else close()
 },true);
 return {show,bind(fn){boot=fn;enter.disabled=false}}
})();
