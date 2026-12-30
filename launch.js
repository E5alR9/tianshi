'use strict';
const introFilm=(()=>{
 const find=id=>document.getElementById(id),film=find('film'),video=find('opening'),enter=find('enter'),app=find('app'),progress=find('lengthBar'),tip=find('loadTip');
 const mute=find('filmMute');
 const variants=['vanta-r9-low.mp4?v=21c748f6ef43182d','vanta-r9-medium.mp4?v=4ba79832c2980a72','vanta-r9-av.mp4?v=ac6e388b5ce05d52'];
 const skipButton=document.createElement('button'),retryButton=document.createElement('button');
 skipButton.id='filmSkip';skipButton.type='button';I18N.assign(skipButton,"textContent",'\u7565\u904e\u5f71\u7247');skipButton.hidden=true;
 retryButton.id='filmRetry';retryButton.type='button';I18N.assign(retryButton,"textContent",'\u91cd\u65b0\u8f09\u5165');retryButton.hidden=true;
 enter.parentElement.append(skipButton,retryButton);
 // Match the game effects' .26 master gain. The source film peaks near 0 dBFS.
 const level=.26,ios=/iPad|iPhone|iPod/.test(navigator.userAgent)||(navigator.platform==='MacIntel'&&navigator.maxTouchPoints>1);
 let filmCtx,filmGain,filmSource;
 let boot,loaded=false,active=false,skip=false,returning=false,seq=0;
 let tier=1,watch=null,mediaLast=0,lastTime=0,seekTo=0,bootStarted=0,frac=0,bootFailed=false,seenFrame=false;
 let passive=false,passiveFailed=false,passiveWatch=null,passiveLast=0,passiveBuffered=0,passiveReady=0;
 function clearPassive(){passive=false;clearInterval(passiveWatch);passiveWatch=null}
 function preloadVariant(){
  // Preload is passive. Keep the source paused and muted; a trusted click
  // is still the only place that enables movie sound, playback or game boot.
  passive=true;passiveLast=performance.now();passiveBuffered=0;passiveReady=0;
  video.preload='auto';video.muted=true;video.defaultMuted=true;
  video.dataset.quality=['low','medium','high'][tier];video.src=variants[tier]
 }
 function passiveLower(){
  if(!passive||active)return;
  if(tier>0){tier=0;preloadVariant()}
  else{clearPassive();passiveFailed=true;video.removeAttribute('src');video.load()}
 }
 function passiveTick(){
  if(!passive||active||document.hidden)return;
  let buffered=0;try{for(let i=0;i<video.buffered.length;i++)buffered=Math.max(buffered,video.buffered.end(i))}catch{}
  if(buffered>passiveBuffered+.015||video.readyState>passiveReady){passiveLast=performance.now();passiveBuffered=buffered;passiveReady=video.readyState}
  // A paused browser may choose not to buffer the whole movie; a decoded
  // first frame is sufficient. The active stall watcher handles later stalls.
  if(video.readyState>=2)return;
  if(performance.now()-passiveLast>=(tier===0?3000:2000))passiveLower()
 }
 function preparePassive(){
  if(active||loaded||passive||passiveFailed)return;
  tier=quality();preloadVariant();clearInterval(passiveWatch);passiveWatch=setInterval(passiveTick,150)
 }
 function quality(){
  const c=navigator.connection||navigator.mozConnection||navigator.webkitConnection;
  const type=String(c?.effectiveType||'').toLowerCase(),down=Number(c?.downlink),rtt=Number(c?.rtt);
  // Safari lacks Network Information: use uncached same-origin resource throughput.
  // No test download, no high-quality preload; only the chosen movie is requested.
  const rates=performance.getEntriesByType('resource').filter(e=>e.transferSize>=32768&&e.duration>0&&e.name.startsWith(location.origin+'/')).map(e=>e.transferSize*8/e.duration/1000).sort((a,b)=>a-b);
  const measured=rates.length?rates[Math.floor(rates.length/2)]:NaN;
  const speed=Number.isFinite(down)&&down>0?down:measured;
  if(c?.saveData||/^(slow-2g|2g|3g)$/.test(type)||(Number.isFinite(rtt)&&rtt>=500)||(Number.isFinite(speed)&&speed<1.6))return 0;
  if(Number.isFinite(speed)&&speed>=7&&(!Number.isFinite(rtt)||rtt<300))return 2;
  return 1;
 }
 // Use the same decoder and the exact newly presented video frame. The
 // background is deliberately soft/small; keep expensive blur off the full viewport.
 const landscape=matchMedia('(orientation:landscape)'),nativeFrames=typeof video.requestVideoFrameCallback==='function';
 let backdrop,backdropContext,backdropFrame=null,backdropMedia=-1,backdropActive=false;
 function paintBackdrop(t,meta){
  backdropFrame=null;
  if(!active||document.hidden||!landscape.matches||!backdropActive)return;
  const media=meta?.mediaTime??video.currentTime;
  if(video.readyState>=2&&media!==backdropMedia){
   if(!backdrop){
    backdrop=document.createElement('canvas');backdrop.className='filmBackdrop';backdrop.width=320;backdrop.height=180;
    backdrop.setAttribute('aria-hidden','true');backdrop.hidden=true;
    video.parentElement.insertBefore(backdrop,video);backdropContext=backdrop.getContext('2d',{alpha:false});
    if(backdropContext){backdropContext.imageSmoothingQuality='high';if('filter' in backdropContext)backdropContext.filter='blur(1.8px) brightness(.68) saturate(1.08)'}
   }
   if(backdropContext)try{
    const w=video.videoWidth,h=video.videoHeight,cw=backdrop.width,ch=backdrop.height;
    if(w&&h){const scale=Math.max(cw/w,ch/h),sw=cw/scale,sh=ch/scale;
     backdropContext.drawImage(video,(w-sw)/2,(h-sh)*.55,sw,sh,0,0,cw,ch);
     // Older Safari lacks Canvas2D filter; shade at the tiny backing resolution.
     if(!('filter' in backdropContext)){backdropContext.fillStyle='rgba(0,0,0,.40)';backdropContext.fillRect(0,0,cw,ch)}
     backdropMedia=media;backdrop.hidden=false}
   }catch{backdrop.hidden=true}
  }
  queueBackdrop()
 }
 function queueBackdrop(){
  if(backdropFrame!==null||!backdropActive||!active||document.hidden||!landscape.matches)return;
  backdropFrame=nativeFrames?video.requestVideoFrameCallback(paintBackdrop):requestAnimationFrame(paintBackdrop)
 }
 function startBackdrop(){
  if(!active||document.hidden||!landscape.matches)return;
  backdropActive=true;queueBackdrop()
 }
 function stopBackdrop(){
  backdropActive=false;
  if(backdropFrame!==null){if(nativeFrames)video.cancelVideoFrameCallback(backdropFrame);else cancelAnimationFrame(backdropFrame);backdropFrame=null}
  backdropMedia=-1;if(backdrop)backdrop.hidden=true
 }
 function rotateBackdrop(){if(landscape.matches)startBackdrop();else stopBackdrop()}
 if(landscape.addEventListener)landscape.addEventListener('change',rotateBackdrop);
 else landscape.addListener(rotateBackdrop);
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
  I18N.attr(mute,'aria-label',off?'開啟片頭原聲':'片頭靜音')
 }
 function status(){
  const percent=Math.min(99,Math.floor(frac*100));
  if(bootFailed){I18N.assign(tip,"textContent",'\u904a\u6232\u8f09\u5165\u5931\u6557\uff0c\u8acb\u91cd\u65b0\u8f09\u5165');retryButton.hidden=false;return}
  if(loaded){I18N.assign(tip,"textContent",'\u8eca\u5eab\u5df2\u6e96\u5099\u5b8c\u6210');return}
  const slow=performance.now()-bootStarted>45000;
  retryButton.hidden=!slow;
  I18N.assign(tip,"textContent",(slow?'\u8f09\u5165\u8f03\u6162\uff0c\u53ef\u7e7c\u7e8c\u7b49\u5f85\u6216\u91cd\u65b0\u8f09\u5165':skip?'\u5df2\u7565\u904e\u5f71\u7247\uff0c\u6e96\u5099\u8eca\u5eab':'\u8f09\u5165\u8eca\u5eab')+'  '+percent+'%');
 }
 function stopMovie(){
  seq++;returning=false;stopBackdrop();video.pause();video.removeAttribute('src');video.load();video.hidden=true;
  filmCtx?.suspend().catch(()=>{});mute.hidden=true;skipButton.hidden=true;film.classList.add('skipMovie');
 }
 function finish(){
  if(!active||!loaded)return;
  active=false;clearInterval(watch);watch=null;if(!skip)stopMovie();skip=true;film.hidden=true;app.inert=false;
  document.dispatchEvent(new Event('intro-end'))
 }
 function close(){
  if(!active)return;
  if(!skip){skip=true;stopMovie()}
  if(loaded)finish();else status()
 }
 function advance(value){
  frac=Math.max(frac,Math.min(1,Number(value)||0));
  progress.style.transform='scaleX('+(loaded?1:Math.min(.99,frac))+')';status()
 }
 function done(){loaded=true;advance(1);retryButton.hidden=true;if(skip)finish()}
 function failed(error){console.warn('Garage load failed',error);bootFailed=true;close();status()}
 function lowerOrSkip(firstFrameTimeout=false){
  if(!active||skip)return;
  if(tier>0){seekTo=Math.max(0,Number(video.currentTime)||0);tier=firstFrameTimeout?0:tier-1;startVariant()}
  else close()
 }
 function play(){
  const id=++seq;
  if(!video.muted&&filmCtx)filmCtx.resume().catch(()=>{});
  const p=video.play();if(p&&typeof p.catch==='function')p.catch(()=>{
   if(id!==seq||!active||skip)return;
   if(document.hidden)returning=true;
   else lowerOrSkip()
  })
 }
 function startVariant(reuse=false){
  stopBackdrop();seq++;video.pause();lastTime=seekTo;seenFrame=false;mediaLast=performance.now();
  if(!reuse||video.getAttribute('src')!==variants[tier])video.src=variants[tier];video.dataset.quality=['low','medium','high'][tier];video.hidden=false;
  // Resume the same timestamp when a connection slows, not the intro from scratch.
  const restore=seekTo;video.onloadedmetadata=()=>{if(!active||skip)return;if(restore>0)try{video.currentTime=Math.min(restore,Math.max(0,video.duration-.15))}catch{}};
  play();startBackdrop()
 }
 function tick(){
  if(!active)return;
  if(!loaded)status();
  if(skip||document.hidden)return;
  const now=performance.now(),time=Number(video.currentTime)||0;
  if(video.readyState>=2&&!video.seeking&&Math.abs(time-lastTime)>.015){mediaLast=now;lastTime=time;seenFrame=true}
  // No first frame on an optimistic bitrate means the connection estimate was
  // wrong: jump straight to low, rather than wait through each bitrate.
  // A low rendition still gets a little longer; then release bandwidth to boot.
  const limit=tier===0?3000:(seenFrame?1800:2000);
  if(now-mediaLast>=limit)lowerOrSkip(!seenFrame)
 }
 function show(replay=false){
  if(active||!boot)return;
  // Preserve the selected source and buffered range on first entry. Replay
  // explicitly chooses a new source; a failed passive low source skips instead.
  const reuse=passive&&!replay,unavailable=passiveFailed&&!replay&&!loaded;
  clearPassive();
  film.hidden=false;app.inert=true;active=true;skip=false;returning=false;
  bootFailed=false;frac=loaded?1:0;bootStarted=performance.now();if(!reuse)tier=quality();seekTo=0;
  enter.hidden=true;tip.hidden=false;mute.hidden=false;skipButton.hidden=false;retryButton.hidden=true;film.classList.remove('skipMovie');film.classList.add('running');
  document.dispatchEvent(new Event('intro-start'));
  video.playsInline=true;video.defaultMuted=!pref.sound;if(unavailable)close();else{sound(!pref.sound);startVariant(reuse)}
  clearInterval(watch);watch=setInterval(tick,150);
  if(replay||loaded)done();
  else{advance(.01);Promise.resolve().then(()=>boot(advance)).then(done,failed)}
 }
 skipButton.addEventListener('click',e=>{e.stopPropagation();close()});
 retryButton.addEventListener('click',e=>{e.stopPropagation();location.reload()});
 enter.addEventListener('click',e=>{e.stopPropagation();show()});
 film.addEventListener('click',e=>{
  if(!active)return;
  if(e.target.closest('#filmMute')){sound(!video.muted);return}
  close()
 });
 video.onended=close;video.onerror=()=>{if(active&&!skip)lowerOrSkip();else if(passive)passiveLower()};
 document.addEventListener('visibilitychange',()=>{
  if(!active){if(passive&&!document.hidden)passiveLast=performance.now();return}
  if(skip)return;
  if(document.hidden){
   stopBackdrop();returning=true;
   if(returning){seq++;video.pause()}
  }else{mediaLast=performance.now();lastTime=Number(video.currentTime)||0;startBackdrop();if(returning){returning=false;play()}}
 });
 window.addEventListener('keydown',e=>{
  if(film.hidden||!['Enter','Space','Escape'].includes(e.code))return;
  if(e.target===retryButton&&e.code!=='Escape')return;
  e.preventDefault();e.stopImmediatePropagation();if(e.repeat)return;
  if(!active){if(e.code!=='Escape')show();return}
  if(e.target===mute&&e.code!=='Escape')sound(!video.muted);
  else close()
 },true);
 return {show,bind(fn,warm){boot=fn;preparePassive();try{warm?.()}catch{}enter.disabled=false}}
})();
