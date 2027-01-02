"use strict";
// 板金的畫面：凹痕參數、加細車殼、鬆掉／掉下來的板件、火花。數字全部來自 next-src/damage.ts（driver.damageRig），這裡不做物理。
// engine.js、openings.js 只留呼叫點（damage.py 補的）。只有 18 號車、只有新物理會用到。
const TianshiDamage=(()=>{
 const IDS=[0,18],EDGE=.09,rig=c=>c?.damageRig||null;
 // ---- 把外殼大三角形切小，凹痕才圓。整台只切一次（背景程式），之後每次撞只換參數，不會閃 ----
 // 只切車身（不含輪子、玻璃、粗座艙、粗機艙）；兩邊共用的邊一定切在同一點，不會裂。
 const WORKER=`self.onmessage=({data:{bytes,edge}})=>{const d=new DataView(bytes),n=d.getUint32(0,true),c=d.getUint32(4,true),o=20+n*12,w=(bytes.byteLength-o)/c,src=new Uint8Array(bytes,20,n*12),ix=w===2?new Uint16Array(bytes.slice(o)):new Uint32Array(bytes.slice(o));
  let cap=n+120000,V=new Uint8Array(cap*12),P=new Int16Array(V.buffer),N=new Int8Array(V.buffer),m=n,out=[];V.set(src);const mids=new Map(),lim=(edge*1e4)**2;
  const ok=a=>{const r=V[a*12+9],g=V[a*12+10],p=V[a*12+11];return g===0&&r!==30&&r!==2&&r!==28&&p<64&&(p<21||p>30)},len=(a,b)=>{let s=0;for(let k=0;k<3;k++){const q=P[a*6+k]-P[b*6+k];s+=q*q}return s};
  const mid=(a,b)=>{const k=a<b?a*1e6+b:b*1e6+a;let i=mids.get(k);if(i!==undefined)return i;if(m>=cap)throw 0;i=m++;for(let q=0;q<3;q++)P[i*6+q]=Math.round((P[a*6+q]+P[b*6+q])/2);let x=N[a*12+6]+N[b*12+6],y=N[a*12+7]+N[b*12+7],z=N[a*12+8]+N[b*12+8],l=Math.hypot(x,y,z)||1;N[i*12+6]=Math.round(x*127/l);N[i*12+7]=Math.round(y*127/l);N[i*12+8]=Math.round(z*127/l);for(let q=9;q<12;q++)V[i*12+q]=V[a*12+q];mids.set(k,i);return i};
  const split=(a,b,e,t)=>{const x=len(a,b),y=len(b,e),z=len(e,a),h=Math.max(x,y,z);if(h<=lim||t>14){out.push(a,b,e);return}let q;if(x===h){q=mid(a,b);split(a,q,e,t+1);split(q,b,e,t+1)}else if(y===h){q=mid(b,e);split(a,b,q,t+1);split(a,q,e,t+1)}else{q=mid(e,a);split(a,b,q,t+1);split(q,b,e,t+1)}};
  try{for(let i=0;i<c;i+=3){const a=ix[i],b=ix[i+1],e=ix[i+2];ok(a)?split(a,b,e,0):out.push(a,b,e)}}catch{self.postMessage(null);return}
  const r=new ArrayBuffer(20+m*12+out.length*4),v=new DataView(r);new Uint8Array(r).set(new Uint8Array(bytes,0,20));v.setUint32(0,m,true);v.setUint32(4,out.length,true);new Uint8Array(r,20).set(V.subarray(0,m*12));new Uint32Array(r,20+m*12).set(out);self.postMessage(r,[r])}`;
 const fines={};let pieces=new Map(),status={};
 const copyMarks=(m,b)=>{m.cinema=b.cinema;m.detail=b.detail;m.filmMaterials=b.filmMaterials;m.halfWidth=b.halfWidth;m.ax=b.ax;return m};
 function refine(base,id){const box=fines[id]??={fine:null,at:null};
  if(!base?.source||base.vertexCount>150000||box.at===base.source)return;box.at=base.source;box.fine=null;
  if(typeof Worker==='undefined'||!gl.getExtension('OES_element_index_uint'))return;const t=performance.now();
  const url=URL.createObjectURL(new Blob([WORKER],{type:'application/javascript'})),w=new Worker(url),want=base.source;
  w.onmessage=({data})=>{w.terminate();URL.revokeObjectURL(url);if(!data||box.at!==want)return;box.fine={bytes:data,mesh:null,generation:-1,base};status.fine={vertices:new Uint32Array(data,0,1)[0],was:base.vertexCount,ms:Math.round(performance.now()-t)}};
  w.onerror=()=>{w.terminate();box.fine=null};const b=want.slice(0);w.postMessage({bytes:b,edge:EDGE},[b])
 }
 function fineMesh(base,id){const fine=fines[id]?.fine;if(!fine||fine.base.source!==base.source)return base;if(fine.generation!==glGeneration||!fine.mesh){fine.mesh=copyMarks(upload(fine.bytes,false),base);fine.mesh.rimSource=fine.bytes;fine.generation=glGeneration}return fine.mesh}
 const has=r=>!!r&&(r.dents.length>0||r.panels.some(p=>p.state!=='fixed')||Object.values(r.glass).some(g=>g.broken||g.crack));
 /** 這一次要畫的網格：掉下來的板件＝只有那幾個編號的三角形；受傷的車＝加細的車殼 */
 function mesh(base,driver){
  const id=driver.model?.i??driver.damagePiece?.model??18,near=buffers[id]?.near,fine=fines[id]?.fine;if(driver.damagePiece){if(!near?.source)return null;return pieceMesh(fine&&fine.base.source===near.source?fineMesh(near,id):near,fine&&fine.base.source===near.source?fine.bytes:near.source,driver.damagePiece.groups)}
  if(typeof externalAvailable==='function'&&externalAvailable(id))return base; /* X5、E30 的貼圖座標照原本的頂點配，不能換成切細的（筆電 Claude 抓到） */ if(base===near){refine(base,id);return has(rig(driver))?fineMesh(base,id):base}return base
 }
 function pieceMesh(m,bytes,groups){
  const key=glGeneration+':'+m.vertexCount+':'+groups.join();let r=pieces.get(key);if(r&&r.v===m.v)return r;
  const n=m.vertexCount,wide=m.indexType===gl.UNSIGNED_INT,A=wide?Uint32Array:Uint16Array,ix=new A(bytes.slice(20+n*12)),v=new Uint8Array(bytes,20,n*12),o=[];
  for(let j=0;j<ix.length;j+=3){const a=ix[j]*12,p=v[a+11];if(groups[0]>100){if(v[a+10]===groups[0]%100&&!(groups[0]>200&&v[a+9]===10))o.push(ix[j],ix[j+1],ix[j+2]);continue}if(p<64&&v[a+10]===0&&v[a+9]!==30&&groups.includes(p))o.push(ix[j],ix[j+1],ix[j+2])}
  r={v:m.v,i:gl.createBuffer(),count:o.length,vertexCount:n,indexType:m.indexType,source:null,ax:m.ax,halfWidth:m.halfWidth,detail:m.detail,cinema:false,filmMaterials:m.filmMaterials};
  gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,r.i);gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,new A(o),gl.STATIC_DRAW);if(pieces.size>40)pieces.clear();pieces.set(key,r);return r
 }
 // ---- 每個編號的位置 ----
 let posed={r:null,rev:-1,alpha:-1,tick:-1,p:null};
 function pose(id,driver,base){
  const r=rig(driver);if(driver?.damagePiece)return null;if(!IDS.includes(id)||!has(r))return base;const g=r.groups(r.alpha),s={q:g.q,t:g.t},by=k=>r.panels.find(p=>p.def.id===k);
  if(base&&by('wing').state==='fixed')for(const k of [5,14,15,16,17]){s.q.set(base.q.subarray(k*4,k*4+4),k*4);s.t.set(base.t.subarray(k*4,k*4+4),k*4)}
  for(const k of ['hood','engine_cover']){const p=by(k);if(p.state==='loose')carParts.follow(s,id,k,Math.min(1,p.u/p.def.max))}return s
 }
 const loose=(r,k)=>{const p=r.panels.find(p=>p.def.id===k);return p.state==='off'||p.state==='loose'&&p.u>.02};
 /** 板件開了或掉了，要多畫哪幾包：座艙、機艙、裡面的結構 */
 function packs(driver){const r=rig(driver);if(!has(r)||driver.damagePiece)return null;const broken=Object.values(r.glass).some(g=>g.broken);return {cabin:loose(r,'door_L')||loose(r,'door_R')||broken,bay:loose(r,'hood')||loose(r,'engine_cover'),core:loose(r,'bumper_F')||loose(r,'bumper_R')||loose(r,'hood')||loose(r,'wing')}}
 // ---- 凹痕參數 ----
 const C=new Float32Array(32),N=new Float32Array(32);
 function bind(p,driver){
  const r=rig(driver),list=driver.damagePiece?driver.damagePiece.dents:r.dents,n=Math.min(8,list.length);p.u('uDentCount',n);
  for(let i=0;i<n;i++){const d=list[i],k=i*4,f=1+d.flat;C[k]=d.point[0];C[k+1]=d.point[1];C[k+2]=d.point[2];C[k+3]=d.radius+2*Math.floor(d.scratch*9);N[k]=d.normal[0]*f;N[k+1]=d.normal[1]*f;N[k+2]=d.normal[2]*f;N[k+3]=d.depth}
  if(n){p.v4('uDentCenterRadius[0]',C);p.v4('uDentNormalDepth[0]',N)}
  const a=r.glass.glass_F,b=Object.entries(r.glass).filter(([k,g])=>k!=='glass_F'&&g.crack&&!g.broken).sort((x,y)=>y[1].crack-x[1].crack)[0]?.[1],off=driver.damagePiece;
  p.u('uTorn',off||r.panels.some(x=>x.state!=='fixed')?1:0);p.u('uCrack[0]',...a.at,off||a.broken?0:a.crack);p.u('uCrack[1]',...(b?b.at:[0,0,0]),b&&!off?b.crack:0)
 }
 const clear=p=>{p.u('uTorn',0);p.u('uCrack[0]',0,0,0,0);p.u('uCrack[1]',0,0,0,0)};
 // ---- 掉下來的板件 ----
 const view=new WeakMap(),E=v=>[-v[0],v[2],-v[1]],rot=(q,v)=>{const c=[q[1]*v[2]-q[2]*v[1]+q[3]*v[0],q[2]*v[0]-q[0]*v[2]+q[3]*v[1],q[0]*v[1]-q[1]*v[0]+q[3]*v[2]];return [v[0]+2*(q[1]*c[2]-q[2]*c[1]),v[1]+2*(q[2]*c[0]-q[0]*c[2]),v[2]+2*(q[0]*c[1]-q[1]*c[0])]};
 /*RIVAL*/function draw(s,cam,each){
  const r=s.rigid?.damage;if(!r)return;for(const o of s.rigid.rivals||[]){if(o.damage.sparks.length)r.sparks.push(...o.damage.sparks.splice(0));if(o.damage.chips?.length)grains.push(...take(o.damage.chips));fallen(o.damage,o.c,cam,each)}fallen(r,s.me,cam,each);if(r.chips?.length)grains.push(...take(r.chips));chips(s,cam);sparks(s,cam,r)
 }
 function fallen(r,m,cam,each){const t=r.alpha;
  for(const p of r.pieces){
   const q=p.pq.map((a,i)=>a+(p.q[i]-a)*t),l=Math.hypot(...q)||1;for(let i=0;i<4;i++)q[i]/=l;const at=p.pp.map((a,i)=>a+(p.pos[i]-a)*t),c=rot(q,p.com),mid={x:-at[0],y:at[2],z:-at[1]},z=cam.view(mid)[2];if(z<-1.5||z>260)continue;
   const o={x:-(at[0]-c[0]),y:at[2]-c[2],z:-(at[1]-c[1])},basis=[[1,0,0],[0,1,0],[0,0,1]].map(a=>E(rot(q,a)));
   let d=view.get(p);if(!d){d=Object.create(m);d.damagePiece=p;d.damageRevision=0;d.damage=p.dents;d.firing=false;view.set(p,d)}d.phys={origin:o,basis,wheels:m.phys.wheels};
   each(d,a=>basis.map(x=>x[0]*a[0]+x[1]*a[1]+x[2]*a[2]),cam.view(o))
  }
 }
 // ---- 碎玻璃：小顆粒，落地彈兩下再躺著，8 秒後淡掉 ----
 const grains=[];let gLast=0,gProg=null,gBuf=null,gGen=-1;const gData=new Float32Array(600*6*7);
 const take=q=>{const o=[];for(let i=0;i+6<q.length;i+=7)o.push({p:E([q[i],q[i+1],q[i+2]]),v:E([q[i+3],q[i+4],q[i+5]]),f:q[i+6]+.006,t:0,s:.006+Math.random()*.011,a:Math.random()*6.28,w:(Math.random()-.5)*40});q.length=0;return o};
 function chips(s,cam){
  const now=s.elapsed,dt=Math.min(.05,Math.max(0,now-gLast));if(now<gLast)grains.length=0;gLast=now;if(!grains.length)return;if(grains.length>600)grains.splice(0,grains.length-600);
  for(let i=grains.length;i--;){const e=grains[i];e.t+=dt;if(e.t>8){grains.splice(i,1);continue}if(e.w===0)continue;e.v[1]-=9.8*dt;for(let k=0;k<3;k++)e.p[k]+=e.v[k]*dt;e.a+=e.w*dt;if(e.p[1]<e.f){e.p[1]=e.f;e.v[1]=Math.abs(e.v[1])*.28;e.v[0]*=.55;e.v[2]*=.55;e.w*=.5;if(Math.hypot(...e.v)<.5)e.w=0}}
  if(gGen!==glGeneration){gGen=glGeneration;try{gProg=program('precision highp float;attribute vec3 p;attribute vec4 h;uniform vec3 eye,rt,up,fw;uniform vec4 lens;varying vec4 k;void main(){vec3 d=p-eye;float z=dot(fw,d);k=h;gl_Position=vec4(vec2(dot(rt,d),dot(up,d))*lens.xy+z*lens.zw,.99993*z-.18,z);}','precision mediump float;varying vec4 k;void main(){gl_FragColor=vec4(mix(vec3(.35,.47,.46),vec3(.93,.99,1.),k.z),k.w);}');gBuf=gl.createBuffer()}catch(e){gProg=null;console.warn('chips',e)}}if(!gProg)return;
  let n=0;for(const e of grains){const g=.5+.5*Math.sin(e.a*3+e.s*900),f=Math.min(1,(8-e.t)/1.5)*(.55+.4*g),z=Math.hypot(e.p[0]-cam.p.x,e.p[1]-cam.p.y,e.p[2]-cam.p.z),w=Math.max(e.s,z*.0011),c=Math.cos(e.a)*w,q=Math.sin(e.a)*w,R=cam.r,U=cam.u,at=(x,y)=>{for(let k=0;k<3;k++)gData[n++]=e.p[k]+R[k]*x+U[k]*y;gData[n++]=x;gData[n++]=y;gData[n++]=g;gData[n++]=f};at(c,q);at(-q*.7,c*.7);at(-c*.8,-q*.8);at(c,q);at(-c*.8,-q*.8);at(q*.6,-c*.6)}
  gProg.use();gProg.u('eye',cam.p.x,cam.p.y,cam.p.z);gProg.u('rt',...cam.r);gProg.u('up',...cam.u);gProg.u('fw',...cam.f);gProg.u('lens',...cam.lens);gl.bindBuffer(gl.ARRAY_BUFFER,gBuf);gl.bufferData(gl.ARRAY_BUFFER,gData.subarray(0,n),gl.DYNAMIC_DRAW);gProg.a('p',3,gl.FLOAT,false,28,0);gProg.a('h',4,gl.FLOAT,false,28,12);
  gl.enable(gl.BLEND);gl.blendFuncSeparate(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA,gl.ZERO,gl.ONE);gl.depthMask(false);gl.drawArrays(gl.TRIANGLES,0,n/7);gl.depthMask(true);gl.disable(gl.BLEND);gProg.off('p');gProg.off('h')
 }
 // ---- 火花：金屬拖地、擦牆。一顆是一條亮線，照速度拉長 ----
 const live=[];let last=0,prog=null,buf=null,gen=-1;const data=new Float32Array(220*6*5);
 function sparks(s,cam,r){
  const now=s.elapsed,dt=Math.min(.05,Math.max(0,now-last));last=now;const q=r.sparks;
  for(let i=0;i<q.length;i+=6)for(let k=0;k<(pref.quality>1?3:1)&&live.length<220;k++){const j=()=>Math.random()-.5;live.push({p:E([q[i],q[i+1],q[i+2]]),v:E([q[i+3]*(.6+Math.random()*.6)+j()*3,q[i+4]*(.6+Math.random()*.6)+j()*3,q[i+5]+Math.random()*2.4]),t:0,l:.18+Math.random()*.4})}q.length=0;
  for(let i=live.length;i--;){const e=live[i];e.t+=dt;if(e.t>e.l||dt===0&&now===0){live.splice(i,1);continue}e.v[1]-=9.8*dt;for(let k=0;k<3;k++)e.p[k]+=e.v[k]*dt}
  if(!live.length)return;if(gen!==glGeneration){gen=glGeneration;try{prog=program('precision highp float;attribute vec3 p;attribute vec2 h;uniform vec3 eye,rt,up,fw;uniform vec4 lens;varying vec2 k;void main(){vec3 d=p-eye;float z=dot(fw,d);k=h;gl_Position=vec4(vec2(dot(rt,d),dot(up,d))*lens.xy+z*lens.zw,.99993*z-.18,z);}','precision mediump float;varying vec2 k;void main(){float a=(1.-abs(k.x))*k.y;gl_FragColor=vec4(mix(vec3(1.,.38,.06),vec3(1.,.93,.66),k.y*a),a);}');buf=gl.createBuffer()}catch(e){prog=null;console.warn('sparks',e)}}if(!prog)return;
  let n=0;const put=(p,x,y)=>{data[n++]=p[0];data[n++]=p[1];data[n++]=p[2];data[n++]=x;data[n++]=y};
  for(const e of live){const a=e.p,b=a.map((x,i)=>x-e.v[i]*.022),f=1-e.t/e.l,d=a.map((x,i)=>x-[cam.p.x,cam.p.y,cam.p.z][i]),w=.004+.0011*Math.hypot(...d),c=[e.v[1]*d[2]-e.v[2]*d[1],e.v[2]*d[0]-e.v[0]*d[2],e.v[0]*d[1]-e.v[1]*d[0]],l=Math.hypot(...c)||1,o=c.map(x=>x*w/l),A=a.map((x,i)=>x+o[i]),B=a.map((x,i)=>x-o[i]),G=b.map((x,i)=>x+o[i]),D=b.map((x,i)=>x-o[i]);put(A,1,f);put(B,-1,f);put(G,1,0);put(G,1,0);put(B,-1,f);put(D,-1,0)}
  prog.use();prog.u('eye',cam.p.x,cam.p.y,cam.p.z);prog.u('rt',...cam.r);prog.u('up',...cam.u);prog.u('fw',...cam.f);prog.u('lens',...cam.lens);gl.bindBuffer(gl.ARRAY_BUFFER,buf);gl.bufferData(gl.ARRAY_BUFFER,data.subarray(0,n),gl.DYNAMIC_DRAW);prog.a('p',3,gl.FLOAT,false,20,0);prog.a('h',2,gl.FLOAT,false,20,12);
  gl.enable(gl.BLEND);gl.blendFuncSeparate(gl.SRC_ALPHA,gl.ONE,gl.ZERO,gl.ONE);gl.depthMask(false);gl.drawArrays(gl.TRIANGLES,0,n/5);gl.depthMask(true);gl.disable(gl.BLEND);prog.off('p');prog.off('h')
 }
 return {pose,mesh,packs,bind,clear,draw,rig,has,status,get fine(){return Object.values(fines).find(x=>x.fine)?.fine||null}}
})();
