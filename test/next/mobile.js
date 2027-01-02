// 手機／平板試玩用：數值面板收起來、左上角小字縮短、上方一排按鈕代替鍵盤。只在觸控裝置和 ?physics=next 生效
(()=>{
 const Q=new URLSearchParams(location.search);if(Q.get('physics')!=='next'||!(matchMedia('(pointer:coarse)').matches||navigator.maxTouchPoints>0&&!matchMedia('(any-pointer:fine)').matches))return;
 const field=Q.get('map')==='test',css=document.createElement('style');
 css.textContent=`#nxInfo{display:none}#nxHint#nxHint{top:auto;bottom:calc(46% + env(safe-area-inset-bottom));font-size:18px;white-space:nowrap}#nxTune#nxTune{top:auto;bottom:calc(34% + env(safe-area-inset-bottom));right:calc(8px + env(safe-area-inset-right));max-height:60vh;width:240px}#nxTune#nxTune.min{width:auto;padding:5px 8px;opacity:.75}#nxTune.min h3{margin:0}
#nxBar{position:fixed;z-index:62;top:calc(44px + env(safe-area-inset-top));left:50%;transform:translateX(-50%);display:flex;gap:4px;flex-wrap:wrap;justify-content:center;width:max-content;max-width:min(calc(100vw - 400px),620px)}@media(min-width:1100px){#nxBar{max-width:620px}}#nxBar button{font:600 11px/1 system-ui,sans-serif;white-space:nowrap;color:#fff;background:#111a;border:1px solid #fff5;border-radius:9px;padding:8px 7px;min-height:32px;touch-action:manipulation;-webkit-user-select:none;user-select:none}#nxBar[hidden]{display:none}
@media(orientation:portrait){#nxBar#nxBar{top:calc(200px + env(safe-area-inset-top));width:calc(100vw - 16px);max-width:none}}
/* 操作提示：不准擋在車子上。放到最底下、時速表下面，開賽 4 秒後收起來（主人 2027-01-02：「字怎麼還在上面 不是要放下去嗎」） */
#race#race#race #driveHint#driveHint{top:auto;bottom:2px;left:50%;transform:translateX(-50%);font-size:10px;line-height:1.2;padding:2px 8px;background:#0007;border:0;white-space:nowrap;max-width:60vw;z-index:1;opacity:1;transition:opacity .4s}body.nx-hint-off #race#race#race #driveHint#driveHint{opacity:0}`;
 document.head.append(css);const bar=document.createElement('div');bar.id='nxBar';bar.hidden=true;document.body.append(bar);
 const key=c=>{for(const t of ['keydown','keyup'])dispatchEvent(new KeyboardEvent(t,{code:c,key:c,bubbles:true}))};
 const btn=(t,f)=>{const b=document.createElement('button');b.type='button';b.textContent=t;for(const n of ['pointerdown','touchstart','mousedown'])b.addEventListener(n,e=>e.stopPropagation());b.onclick=e=>{e.stopPropagation();f(b)};bar.append(b);return b};
 const SAFE=window.isSecureContext,MODE=['只按甩尾','傾斜','左右按鈕'],mode=btn('',()=>{let n=field?(pref.touchMode===2?1:2):(pref.touchMode+1)%3;if(n===1&&!SAFE)n=field?2:2;pref.touchMode=n;touchLane=0;clearKeys();if(n===1)requestTilt();else resetTilt();applyTouchMode();persist();label()});
 const label=()=>{mode.textContent=MODE[pref.touchMode]};
 if(field){const S=['Digit3','Digit4','Digit9','Digit8','Digit1'],N=['90 度彎','120 度彎','迴轉彎','高速彎','大平台'];let i=-1;btn('換地點',b=>{i=(i+1)%S.length;key(S[i]);b.textContent='地點：'+N[i]})}
 btn('天氣',()=>toggleRain());btn('俯視',()=>key('KeyN'));btn('回賽道',()=>key('KeyR'));btn('修車',()=>key('KeyK'));btn(field?'落日海灣':'測試場',()=>{const q=new URLSearchParams(location.search);field?q.delete('map'):q.set('map','test');location.search=q});
 // 一般網址（沒有 https）iPhone 不給重力感應：不要停在重力模式
 const noTilt=()=>{if(!isSecureContext&&pref.touchMode===1){pref.touchMode=field?2:0;touchLane=0;clearKeys();resetTilt();applyTouchMode();persist()}};try{noTilt()}catch{}
 let first=true,hintAt=0,hintMode=-1;setInterval(()=>{noTilt();const on=document.body.dataset.screen==='racing';bar.hidden=!on;if(!on){hintMode=-1;return}
  if(hintMode!==pref.touchMode){hintMode=pref.touchMode;hintAt=performance.now()}if(typeof sim!=='undefined'&&sim?.count>0)hintAt=performance.now();document.body.classList.toggle('nx-hint-off',performance.now()-hintAt>4000&&!(pref.touchMode===1&&!sensorFresh()));
  if(first){first=false;let seen=null;try{seen=localStorage.getItem('tianshi-test.next.touch')}catch{}
   if(seen===null||field&&pref.touchMode===0){pref.touchMode=field?2:0;applyTouchMode();persist();try{localStorage.setItem('tianshi-test.next.touch','1')}catch{}}
   document.querySelector('#nxTune')?.classList.add('min');const h=document.querySelector('#nxTune h3 button');if(h)h.textContent='展開'}label()},300);
})();
