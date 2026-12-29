'use strict';
const introFilm=(()=>{
 const find=id=>document.getElementById(id),film=find('film'),video=find('opening'),enter=find('enter'),app=find('app'),progress=find('lengthBar'),tip=find('loadTip');
 const mute=find('filmMute'),src='vanta-r9-av.mp4?v=ac6e388b5ce05d52';
 let boot,loaded=false,active=false,skip=false,returning=false,seq=0;
 function sound(off){
  video.muted=off;
  mute.setAttribute('aria-pressed',String(off));
  mute.setAttribute('aria-label',off?'開啟片頭原聲':'片頭靜音')
 }
 function close(){
  if(!active)return;
  skip=true;
  if(!loaded){tip.textContent='正在載入車庫';return}
  active=false;returning=false;seq++;film.hidden=true;app.inert=false;
  video.pause();video.removeAttribute('src');video.load();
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
  video.playsInline=true;video.defaultMuted=false;sound(false);
  // Start with sound in the same trusted click that enters the game.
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
