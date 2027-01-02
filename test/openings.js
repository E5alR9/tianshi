"use strict";
// 車庫開門：讀 CAR_PARTS（parts.js），有資料的車就能用。比賽中只有尾翼照速度動。
const carParts=(()=>{
 const COUNT=32,ALSO={door_L:[19,25],door_R:[20,26]}, /* TianshiDamage：鏡子、門玻璃有自己的編號，跟著門走 */ LABEL={door_L:'左門',door_R:'右門',hood:'前蓋',engine_cover:'引擎蓋',wing:'尾翼'};
 const partsOf=id=>typeof CAR_PARTS==='undefined'?null:CAR_PARTS[id]||null,ease=t=>t*t*(3-2*t);
 const listOf=id=>(partsOf(id)||[]).filter(p=>LABEL[p.id]);
 const fresh=()=>{const q=new Float32Array(COUNT*4),t=new Float32Array(COUNT*4);for(let i=0;i<COUNT;i++)q[i*4+3]=t[i*4+3]=1;return {q,t}};
 // 開度 u → 四元數與平移（繞軸點轉，再加分段位移）
 function write(s,p,u){
  let deg,dy=0,dz=0;
  if(p.states){const k=u*(p.states.length-1),i=Math.min(Math.floor(k),p.states.length-2),a=p.states[i],b=p.states[i+1],f=j=>a[j]+(b[j]-a[j])*(k-i);deg=f(0);dy=f(1);dz=f(2)}else deg=p.deg*u;
  const l=Math.hypot(...p.axis),h=deg*Math.PI/360,n=Math.sin(h)/l,x=p.axis[0]*n,y=p.axis[1]*n,z=p.axis[2]*n,w=Math.cos(h),[a,b,c]=p.pivot,g=p.group*4;
  const ux=y*c-z*b+w*a,uy=z*a-x*c+w*b,uz=x*b-y*a+w*c;
  s.q.set([x,y,z,w],g);s.t.set([-2*(y*uz-z*uy),-2*(z*ux-x*uz)+dy,-2*(x*uy-y*ux)+dz,1],g);
  for(const k of p.also||[]){s.q.copyWithin(k*4,g,g+4);s.t.copyWithin(k*4,g,g+4)}
  if(p.parent&&s===shot){const m=partsOf(car)?.find(r=>r.id===p.parent);if(m){const h=m.group*4,[X,Y,Z,W]=s.q.subarray(h,h+4),c=s.q.subarray(g,g+4),t=s.t.subarray(g,g+3),[a1,b1,c1,d1]=c,v=[...t],u=[Y*v[2]-Z*v[1]+W*v[0],Z*v[0]-X*v[2]+W*v[1],X*v[1]-Y*v[0]+W*v[2]];
   s.q.set([W*a1+X*d1+Y*c1-Z*b1,W*b1-X*c1+Y*d1+Z*a1,W*c1+X*b1-Y*a1+Z*d1,W*d1-X*a1-Y*b1-Z*c1],g);s.t.set([v[0]+2*(Y*u[2]-Z*u[1])+s.t[h],v[1]+2*(Z*u[0]-X*u[2])+s.t[h+1],v[2]+2*(X*u[1]-Y*u[0])+s.t[h+2]],g)}}
  for(const k of ALSO[p.id]||[]){s.q.copyWithin(k*4,g,g+4);s.t.copyWithin(k*4,g,g+4)}
 }
 // 跟著蓋子動的撐桿：aim＝底端固定、另一端對準蓋子上的點（管繞底端、桿繞蓋子那端轉）；stay＝開到 from 以後才立起來
 function follow(s,id,main,u){
  for(const f of partsOf(id)||[]){
   if(f.follow!==main.id)continue;
   if(f.type==='stay'){const t=Math.min(1,Math.max(0,(u-f.from)/(1-f.from)));write(s,f,Math.pow(t,f.pow));continue}
   const g=main.group*4,[x,y,z,w]=s.q.subarray(g,g+4),B=f.base,P=f.tip,cr=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
   const spin=(q,v)=>{const c=cr(q,v),d=cr(q,c.map((e,i)=>e+q[3]*v[i]));return v.map((e,i)=>e+2*d[i])},T=spin([x,y,z,w],P).map((e,i)=>e+s.t[g+i]);
   const unit=v=>{const l=Math.hypot(...v);return v.map(e=>e/l)},a=unit(P.map((e,i)=>e-B[i])),b=unit(T.map((e,i)=>e-B[i])),c=cr(a,b),k=1+a[0]*b[0]+a[1]*b[1]+a[2]*b[2],l=Math.hypot(...c,k),q=[...c.map(e=>e/l),k/l];
   const from=f.type==='aim_tube'?B:P,to=f.type==='aim_tube'?B:T,r=spin(q,from);s.q.set(q,f.group*4);s.t.set([to[0]-r[0],to[1]-r[1],to[2]-r[2],1],f.group*4)
  }
 }
 // ---- 車庫 ----
 let car=-1,now={},goal={},shot=fresh(),revision=0,raf=0,stamp=0,listeners=[];
 const moving=()=>Object.keys(goal).some(k=>now[k]!==goal[k]),opened=()=>Object.values(now).some(u=>u>0);
 function rebuild(){for(const p of listOf(car)){const u=ease(now[p.id]||0);write(shot,p,u);follow(shot,car,p,u)}revision++;dirty=true}
 function step(time){
  raf=0;const dt=stamp?Math.min(.05,(time-stamp)/1000):0;stamp=time;
  for(const p of listOf(car)){const g=goal[p.id]||0,u=now[p.id]||0,d=dt/Math.min(1.5,Math.max(1,p.sec));now[p.id]=u<g?Math.min(g,u+d):Math.max(g,u-d)}
  rebuild();if(moving())raf=requestAnimationFrame(step);else stamp=0
 }
 function go(){
  if(matchMedia('(prefers-reduced-motion: reduce)').matches){now={...goal};rebuild()}
  else if(!raf&&moving()){stamp=0;raf=requestAnimationFrame(step)}
  listeners.forEach(f=>f())
 }
 function set(id,on){
  if(state!=='garage'||!listOf(pref.car).some(p=>p.id===id))return false;
  if(car!==pref.car)reset();
  goal[id]=on?1:0;now[id]??=0;go();return true
 }
 function closeAll(){for(const k in goal)goal[k]=0;go()}
 // 換車、開賽：立刻回到全關
 function reset(){if(raf)cancelAnimationFrame(raf);raf=0;stamp=0;const had=opened();car=pref.car;now={};goal={};shot=fresh();if(had){revision++;dirty=true}listeners.forEach(f=>f(true))}
 // ---- 比賽中的尾翼：80 km/h 以上高下壓、250 km/h 以上低風阻；原廠沒公布門檻，這兩個速度是估計 ----
 const wings=new WeakMap();
 function wing(id,driver){
  const p=partsOf(id)?.find(p=>p.id==='wing');if(!p)return null;
  let r=wings.get(driver);const time=performance.now(),v=Math.abs(driver.v||0);if(!r)wings.set(driver,r={u:0,at:time,level:0,s:fresh()});
  if(r.level===0?v>22.2:v<18)r.level=v<18?0:1;if(r.level===1&&v>69.4)r.level=2;else if(r.level===2&&v<64)r.level=v<18?0:1;
  const goal=[0,1,.5][r.level],d=Math.min(.1,(time-r.at)/1000)/(p.sec*1.5);r.at=time;
  if(r.u!==goal)r.u=r.u<goal?Math.min(goal,r.u+d):Math.max(goal,r.u-d);
  if(!r.u)return null;write(r.s,p,r.u);follow(r.s,id,p,r.u);return r.s
 }
 const pose=(id,driver)=>driver?wing(id,driver):id===car&&opened()?shot:null;
 return {follow:(s,id,part,u)=>follow(s,id,partsOf(id).find(p=>p.id===part),u),LABEL,listOf,set,closeAll,reset,pose,isOpen:id=>!!goal[id],get busy(){return moving()},values:()=>({...now}),bayOpen:id=>id===car&&(now.hood>0||now.engine_cover>0||goal.hood>0||goal.engine_cover>0),revision:id=>id===car?revision:0,onChange(f){listeners.push(f)}}
})();
// 介面：跟烤漆、輪圈、場景同一種側邊面板；車子讓到旁邊。
;(()=>{
 const make=(tag,id,text)=>{const e=document.createElement(tag);if(id)e.id=id;if(text)I18N.assign(e,'textContent',text);return e};
 const trigger=make('button','openParts');trigger.type='button';trigger.hidden=true;
 trigger.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M3 17h18M5 17l2-5h7l4 5M8 12 13 3l4 2-3 7"/></svg>';
 const label=make('b','partsLabel','全部關上');trigger.append(label);$('colors').append(trigger);
 const box=make('section','partsBooth');box.hidden=true;I18N.attr(box,'aria-label','車門與車蓋');
 const head=make('div');head.className='paintHead';head.append(make('strong','','車門與車蓋'));
 const choices=make('div','partsChoices');choices.setAttribute('role','group');I18N.attr(choices,'aria-label','車門與車蓋');
 const foot=make('div');foot.className='paintFoot';const shut=make('button','partsShut','全部關上'),done=make('button','partsDone','完成');shut.type=done.type='button';foot.append(shut,done);
 box.append(head,choices,foot);$('plateBooth').after(box);
 let shown=-1,seen='';
 function update(){
  const list=carParts.listOf(pref.car),off=!ready||!list.length;
  if(shown!==pref.car){shown=pref.car;choices.replaceChildren(...list.map(p=>{const b=make('button');b.type='button';b.dataset.part=p.id;b.append(make('span','',carParts.LABEL[p.id]),make('small'));b.onclick=()=>{carParts.set(p.id,!carParts.isOpen(p.id));sfx('pick')};return b}))}
  const key=[pref.car,ready,I18N.index?.(),...list.map(p=>carParts.isOpen(p.id))].join();if(key===seen)return;seen=key; // 沒變就不動畫面，外層有監看 DOM 變動的程式
  let n=0;for(const b of choices.children){const on=carParts.isOpen(b.dataset.part);n+=on;b.classList.toggle('on',on);b.setAttribute('aria-pressed',String(on));I18N.assign(b.lastChild,'textContent',on?'打開':'關上')}
  shut.disabled=!n;I18N.assign(label,'textContent',n?'有打開的':'全部關上');
  trigger.disabled=off;I18N.assign(trigger,'title',off?(ready?'這台車還沒有可動零件':'2D 相容模式不能開門'):'打開車門、前蓋、引擎蓋和尾翼')
 }
 function open(){if(!box.hidden||state!=='garage')return;update();if(trigger.disabled)return;box.hidden=false;$('app').classList.add('painting','rimming');dirty=true;(choices.firstChild||done).focus({preventScroll:true})}
 function close(){if(box.hidden)return;box.hidden=true;$('app').classList.remove('painting','rimming');dirty=true}
 trigger.onclick=open;done.onclick=close;shut.onclick=()=>carParts.closeAll();
 window.addEventListener('keydown',e=>{if(box.hidden)return;e.stopImmediatePropagation();if(e.key==='Escape'){e.preventDefault();close()}},true);
 carParts.onChange(gone=>{if(gone)close();update()});carParts.gate=update;update()
})();
