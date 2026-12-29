"use strict";
const screenEl=document.querySelector('#screen'),layer=document.querySelector('#effects'),ctx=layer.getContext('2d'),bay=document.getElementById('bay'),hero=document.getElementById('hero'),plinth=document.getElementById('plinth');
let gl,CP,WP,ready=false,buffers=[],scene=null,W,H,ratio,paint=carlist.map(c=>c.i),dirty=true;
let hudClearance=Infinity;
const plateMounts=[[-2.4169,0.266,2.3019,0.436],[-2.331,0.2826,2.224,0.481],[-2.4386,0.297,2.3874,0.463],[-2.47,0.245,2.3134,0.463],[-2.153,0.331,2.016,0.498],[-2.5146,0.297,2.3314,0.463],[-2.2829,0.294,2.2239,0.523],[-2.419,0.338,2.168,0.248],[-2.4929,0.252,2.3739,0.468],[-2.433,0.245,2.4404,0.463],[-2.367,0.431,2.298,0.514],[-1.9779,0.374,1.9929,0.295],[-2.258,0.354,2.2862,0.446],[-2.2707,0.258,2.1992,0.293],[-2.2099,0.426,2.1989,0.504],[-2.2934,0.438,2.4994,0.711],[-2.3359,0.244,2.1469,0.596],[-2.3419,0.314,2.2699,0.431],[-2.4782,0.258,2.4122,0.293],[-2.3386,0.258,2.199,0.293]];
// The mesh has separate UV faces at each end of the car. A driver owns a
// registration even when several drivers are using the same vehicle model.
let plateDraft=null;
const plates=(()=>{
 const cache=new Map(),mounts=plateMounts;
 function clear(){cache.clear()}
 function get(text){
  if(cache.has(text))return cache.get(text);
  if(cache.size>=16){
   const key=cache.keys().next().value,old=cache.get(key);
   if(old.tex&&gl&&!gl.isContextLost())gl.deleteTexture(old.tex);
   cache.delete(key)
  }
  const canvas=document.createElement('canvas');
  canvas.width=512;canvas.height=128;
  const g=canvas.getContext('2d');
  g.fillStyle='#0b101b';g.fillRect(0,0,512,128);
  g.strokeStyle='#758697';g.lineWidth=3;g.strokeRect(2,2,508,124);
  g.fillStyle='#f9fafc';g.font='bold 126px Arial, sans-serif';
  g.textAlign='center';g.textBaseline='alphabetic';
  const metrics=g.measureText(text),top=metrics.actualBoundingBoxAscent||90,bottom=metrics.actualBoundingBoxDescent||1;
  g.save();g.translate(256,64);g.scale(min(1.08,465/max(1,metrics.width)),95/(top+bottom));
  g.fillText(text,0,(top-bottom)/2);g.restore();
  const small=document.createElement('canvas');
  small.width=128;small.height=32;
  const ctx=small.getContext('2d');ctx.imageSmoothingQuality='high';ctx.drawImage(canvas,0,0,128,32);
  const item={canvas,small,tex:null};cache.set(text,item);return item
 }
 function bind(text){
  const entry=get(text);
  gl.activeTexture(gl.TEXTURE1);
  if(!entry.tex){
   entry.tex=gl.createTexture();
   gl.bindTexture(gl.TEXTURE_2D,entry.tex);
   gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR_MIPMAP_LINEAR);
   gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);
   gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);
   gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
   gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL,false);
   gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,entry.canvas);
   gl.generateMipmap(gl.TEXTURE_2D)
  }else gl.bindTexture(gl.TEXTURE_2D,entry.tex);
  gl.activeTexture(gl.TEXTURE0)
 }
 // Apply the same plate in perspective to the compatibility views.
 function decal(g,id,front,project,text){
  const p=mounts[id],j=front?0:2,y=p[j],z=p[j+1],dir=front?1:-1;
  const point=(u,v)=>project(dir*u*.204,y,z-v*.0585);
  const a=point(-1,-1),b=point(1,-1),c=point(-1,1),d=point(1,1);
  if(!a||!b||!c||!d||b[0]-a[0]+d[0]-c[0]<1.8)return;
  const hx=(b[0]-a[0]+d[0]-c[0])/2,hy=(b[1]-a[1]+d[1]-c[1])/2;
  const vx=(c[0]-a[0]+d[0]-b[0])/2,vy=(c[1]-a[1]+d[1]-b[1])/2;
  g.save();
  g.transform(hx/512,hy/512,vx/128,vy/128,(a[0]+b[0]+c[0]+d[0])*.25-(hx+vx)*.5,(a[1]+b[1]+c[1]+d[1])*.25-(hy+vy)*.5);
  g.imageSmoothingQuality='medium';
  g.drawImage(hx<92?get(text).small:get(text).canvas,0,0,512,128);g.restore()
 }
 const shots={show:[.785,.137,8.14,1.42],aft:[2.309,.139,8.16,1.389],tail:[PI,.178,6.67,1.414],dl:[PI+.466,.207,7.42,1.323],dr:[PI-.466,.207,7.42,1.323],tl:[PI+.207,.193,6.91,1.26],tr:[PI-.207,.193,6.91,1.26]};
 function sprite(g,id,tag,text,w,h){
  const [r,p,dist,zoom]=shots[tag],S=sin(r),C=cos(r),A=sin(p),B=cos(p);
  decal(g,id,tag==='show',(x,y,z)=>{
   const span=C*y-S*x,depth=dist+span*B-z*A,k=w*zoom/depth;
   return [w*.5+k*(C*x+S*y),h*.5-k*(span*A+B*z-(r>2.5?.413:.628))]
  },text)
 }
 return {bind,sprite,decal,clear}
})();
let reflections=[];
function preparePaint(){
 const maps=reflections=tracks.map(()=>gl.createTexture());
 maps.forEach((tex,i)=>{
  gl.bindTexture(gl.TEXTURE_2D,tex);
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);
  gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,1,1,0,gl.RGBA,gl.UNSIGNED_BYTE,new Uint8Array([53,63,83,255]));
  const pic=new Image;
  pic.onload=()=>{
   if(reflections!==maps||gl.isContextLost())return;
   gl.bindTexture(gl.TEXTURE_2D,tex);
   gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL,false);
   gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,pic);
   tex.available=true;dirty=true
  };
  pic.src='probe'+i+'.webp?v=fleet312'
 })
}
let renderScale=1,light=false,lowTime=0,fastTime=0;
function adaptive(dt){
 if(pref.quality===2||!dt||sim.count>2.45)return;
 lowTime=dt>.042?lowTime+dt:max(0,lowTime-dt*.7);
 fastTime=dt<.023?fastTime+dt:max(0,fastTime-dt);
 if(lowTime>1.05&&renderScale>.64){
  renderScale=max(.64,renderScale-.18);light=renderScale<.81;lowTime=fastTime=0;resize()
 }else if(fastTime>6&&renderScale<.99){
  renderScale=min(1,renderScale+.18);light=renderScale<.81;lowTime=fastTime=0;resize()
 }
}
function resize(){
 W=innerWidth;H=innerHeight;
 hudClearance=Infinity;
 if(sim&&$('race').offsetHeight){
  const box=$('speedo').getBoundingClientRect();
  if(box.width&&box.left<W*.63)hudClearance=box.top
 }
 let quality=pref.quality,scale=quality===0?.78:quality===2?1.8:1.2;
 ratio=Math.min(Math.max(.8,devicePixelRatio),scale,Math.sqrt([830000,1700000,3600000][quality]/(W*H)));
 if(sim&&ready)ratio*=renderScale;screenEl.width=round(W*ratio);screenEl.height=round(H*ratio);
 let dr=ready?Math.min(1.5,ratio):Math.min(1.35,ratio,Math.sqrt([510000,940000,2200000][quality]/(W*H)))*renderScale;
 layer.width=round(W*dr);layer.height=round(H*dr);ctx.setTransform(dr,0,0,dr,0,0);
 if(gl)gl.viewport(0,0,screenEl.width,screenEl.height);
 dirty=true
}
function program(v,f){
 const p=gl.createProgram(),att={},un={};
 for(let s=0;s<2;s++){
  const a=gl.createShader(s?gl.FRAGMENT_SHADER:gl.VERTEX_SHADER);
  gl.shaderSource(a,s?f:v);gl.compileShader(a);
  if(!gl.getShaderParameter(a,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(a));
  gl.attachShader(p,a)
 }
 gl.linkProgram(p);if(!gl.getProgramParameter(p,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(p));
 return {use(){gl.useProgram(p)},unit(name,n){gl.uniform1i(gl.getUniformLocation(p,name),n)},a(name,count,t,n,stride,offset){let i=att[name]??(att[name]=gl.getAttribLocation(p,name));if(i>=0){gl.enableVertexAttribArray(i);gl.vertexAttribPointer(i,count,t,n,stride,offset)}},u(name,...val){let l=un[name]??(un[name]=gl.getUniformLocation(p,name));gl['uniform'+val.length+'f'](l,...val)}}
}
function upload(buf){
 let [n,count]=new Uint32Array(buf,0,2);
 if(buf.byteLength!==20+n*12+count*2)throw Error('mesh length');
 let v=gl.createBuffer(),i=gl.createBuffer();
 gl.bindBuffer(gl.ARRAY_BUFFER,v);gl.bufferData(gl.ARRAY_BUFFER,new Uint8Array(buf,20,n*12),gl.STATIC_DRAW);
 gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,i);gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,new Uint16Array(buf,20+n*12,count),gl.STATIC_DRAW);
 return {v,i,count,ax:[...new Float32Array(buf,8,3)]}
}
async function initGL(advance=()=>{}){
 try{
  gl=screenEl.getContext('webgl',{alpha:true,antialias:true,preserveDrawingBuffer:true,premultipliedAlpha:false,powerPreference:'high-performance'});
  if(!gl)throw Error('WebGL unavailable');
  let received=0;
  const get=async(file,b=false)=>{
   const ac=new AbortController(),timer=setTimeout(()=>ac.abort(),25000);
   try{
    if(b){const raw=await (await packed.read(file)).arrayBuffer();if(received<carlist.length+2)advance(++received/(carlist.length+3));return raw}
    let q=await fetch(file+"?v=fleet312",{signal:ac.signal});
    if(!q.ok)throw Error('missing '+file);
    const result=await (b?q.arrayBuffer():q.text());
    if(received<carlist.length+2)advance(++received/(carlist.length+3));
    return result
   }finally{clearTimeout(timer)}
  };
  let [v,f,...geometry]=await Promise.all([get('coach.vert'),get('coach.frag'),...carlist.map(c=>get('media/car'+c.i+'.bin',true))]);
  CP=program(v,f);WP=program(envV,envF);
  plates.clear();CP.use();CP.unit('uStreet',0);CP.unit('uPlate',1);
  scene=null;buffers=geometry.map(upload);preparePaint();
  // Prepare distant opponents separately, keeping the player and nearby cars at full detail.
  const fleet=buffers;
  fleet.forEach((base,i)=>get('media/far'+i+'.bin',true).then(v=>{
   if(ready&&buffers===fleet&&!gl.isContextLost())base.far=upload(v)
  }).catch(()=>{}));
  gl.enable(gl.DEPTH_TEST);gl.depthFunc(gl.LEQUAL);gl.clearColor(0,0,0,0);
  ready=true;dirty=true;resize();$('turnArea').classList.remove('fixed');$('turnArea').setAttribute('aria-label','拖曳旋轉車身');
  if(!sim){$('shadow').style.transform='';showColors();$('turn').innerHTML=svg('turn')+'拖曳旋轉'}
  else{buildWorld(sim.track);if(state!=='racing')viewRace(sim,0)}
 }catch(e){
  console.warn(e);ready=false;dirty=true;screenEl.style.display='none';
  showColors();setFallbackView();if(sim)warmPlayers(sim.cars);
 }
}
function renderCar(id,r,u,d,center,lens,wheel=0,brake=0,jet=0,night=0,reflection=false,ai=false,driver=null,heading=0,tunnel=false){
 const base=buffers[id],buf=ai&&base.far&&center[2]>(light?15:pref.quality===2?40:24)?base.far:base,p=CP;
 p.use();gl.bindBuffer(gl.ARRAY_BUFFER,buf.v);gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,buf.i);
 p.a('aPos',3,gl.SHORT,false,12,0);p.a('aNor',3,gl.BYTE,true,12,6);p.a('aMat',2,gl.UNSIGNED_BYTE,false,12,9);
 p.u('uAxle',...buf.ax);p.u('uRight',...r);p.u('uUp',...u);p.u('uLook',...d);p.u('uCenter',...center);
 p.u('uDynamics',driver?.rack||0,driver?.lean||0,driver?.heave||0,[0.864,0.836,0.885,0.943,0.823,0.869,0.825,0.853,0.905,0.932,0.8,0.748,0.8005,0.834,0.797,0.8085,0.797,0.8395,0.86,0.829][id]);
 p.u('uMotion',driver?.d||0,heading,driver?(tunnel?2:1):0);
 const track=scene?.track;
 const tex=track&&reflections[track.index];
 if(driver&&tex?.available){
  const rel=heading-track.view(driver.d).h;
  gl.bindTexture(gl.TEXTURE_2D,tex);
  p.u('uProbe',cos(rel),sin(rel),8*mod(driver.d,track.L)/track.L,1)
 }else p.u('uProbe',1,0,0,0);
 p.u('uLens',...lens);p.u('uWheel',wheel,+brake,jet,reflection?-1:1);p.u('uMood',night,0);
 const selected=paint[id];
 const hex=driver?.livery?.paint||(ai?carlist[id].color:typeof selected==='string'?selected:carlist[selected]?.color||carlist[id].color);
 if(gl.activeTexture)plates.bind(driver?.livery?.plate||plateDraft||pref.plate);
 let cc=parseInt(hex.slice(1),16);
 p.u('uPaint',(cc>>16)/255,(cc>>8&255)/255,(cc&255)/255);
 gl.drawElements(gl.TRIANGLES,buf.count,gl.UNSIGNED_SHORT,0)
}
let yaw=.785,gyro=0,drag=null,garageAnim=0;
function garageRender(){
 if(!dirty&&abs(gyro)<.0005)return;
 ctx.clearRect(0,0,W,H);
 if(!ready)return;
 hero.hidden=true;lacquer2D.off();
 if(!drag){yaw+=gyro;gyro*=.927}
 dirty=abs(gyro)>.0005||!!drag;
 const b=plinth.getBoundingClientRect(),w=b.width,cx=b.left+b.width/2,cy=b.top+b.height/2;
 let pitch=.137+.028*(1-sin(yaw)*sin(yaw)),q=sin(yaw),s=cos(yaw),a=sin(pitch),c=cos(pitch);
 const height=[.621,.606,.636,.583,.684,.619,.531,.624,.619,.582,.656,.584,.616,.574,.623,.667,.568,.597,.57,.583][pref.car];
 let f=w*1.42*[1,1.024,.968,.962,1.085,.957,1.029,1.056,.943,.954,.98,1.116,1,1.023,1.042,.962,1.029,1,.93,1][pref.car],d=8.14;
 let right=[s,q,0],up=[-q*a,s*a,c],forward=[-q*c,s*c,-a],center=[0,-height,d],lens=[f*2/W,f*2/H,cx*2/W-1,1-cy*2/H];
 let shadow=$('shadow');
 shadow.style.width=(40+46*abs(q))+'%';shadow.style.left=(30-23*abs(q))+'%';shadow.style.transform='rotate('+(-8*sin(yaw*2))+'deg)';
 shadow.style.top=(60-abs(s)*5)+'%';
 gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
 renderCar(pref.car,right,up,forward,center,lens,0,0,0,0,true);
 gl.clear(gl.DEPTH_BUFFER_BIT);
 renderCar(pref.car,right,up,forward,center,lens);
 if(abs(s)>.23){
  for(let x of [-.735,.735]){
   let y=s>0?-2.14:2.2,z=s>0?.61:.69;
   let at=dot([x,y,z],forward)+d,k=f/at;
   let xx=cx+(s*x+q*y)*k,yy=cy-(-q*a*x+s*a*y+c*z-height)*k;
   if((x*q>-.48||abs(q)<.68)&&abs(s)>.56)glow(xx,yy,w*.065,(s>0?'163,213,255':'255,30,42'),.32*abs(s));
  }
 }
}
function dot(a,b){return a[0]*b[0]+a[1]*b[1]+a[2]*b[2]}
function glow(x,y,r,rgb,amp){
 if(r<=0||r>W||!Number.isFinite(r+x+y))return;
 let g=ctx.createRadialGradient(x,y,0,x,y,r);
 g.addColorStop(0,'rgba('+rgb+','+amp+')');g.addColorStop(.24,'rgba('+rgb+','+amp*.4+')');g.addColorStop(1,'rgba('+rgb+',0)');
 ctx.fillStyle=g;ctx.fillRect(x-r,y-r,r*2,r*2)
}
function chaseCamera(s,film=false,width=W,height=H){
 const W=film?896:width,H=film?504:height;
 const t=s.track,m=s.me,narrow=W<H,factor=film||pref.camera===0?1:1.22;
 const pull=limit(s.elapsed/.86,0,1),shift=pull*pull*(3-2*pull);
 let far=(narrow?6.98-.53*shift:7.75-1.01*shift)*factor,up=(narrow?3.02-.64*shift:2.38-.49*shift)*factor;

 const follow=limit(m.x*.51+s.followX*.49-m.slip*.48,-t.width+1.51,t.width-1.51);
 let p=t.view(m.d-far,follow,up+s.followH),a=t.view(m.d,m.x,m.y),b=t.view(m.d+12,m.x*.91,0),dy=s.followGrade;
 const y=atan2(b.x-p.x,b.z-p.z)+m.slip*.157;
 let pitch=dy-(narrow?.109:.061)+.012*s.followH;

 let focus=narrow?min(W*1.13,H*.87):min(W*.87,H*1.015);
 let horiz=(narrow?.525+.025*shift:.492+.021*shift)*H;
 // Keep the static framing above the actual HUD. Air and suspension travel stay independent.
 if(!film&&hudClearance<H){
  const a=narrow?-.109:-.061,b=up,d=far;
  const back=d-2.46;
  const slope=ready?(b*cos(a)+back*sin(a))/(back*cos(a)-b*sin(a)):((b-.58)*cos(a)+d*sin(a)+.955)/(d*cos(a)-(b-.58)*sin(a));
  const space=hudClearance-.026*H;
  focus=min(focus,max(H*.283,(space-.356*H)/slope));
  horiz=min(horiz,max(.319*H,space-focus*slope))
 }
 focus*=1-s.zoom;
 horiz+=sin(s.elapsed*120)*s.shake*H*.045;
 let origin=W*.5+cos(s.elapsed*87)*s.shake*W*.014;
 return {p,y,pitch,focus,origin,horiz}
}
// Stage the three start-line moves in the selected car's road frame. The last
// one converges on the player's chase lens and position, including the HUD inset.
function gridCamera(s,chase,width=W,height=H){
 const W=width,H=height;
 const beat=Math.ceil(s.count),u=limit(beat-s.count,0,1);
 const ease=v=>v*v*(3-2*v);
 const k=.62*u+.38*ease(u),tall=W<H;
 const car=s.me,t=s.track,base=t.view(car.d,car.x);
 const point=(x,d,h)=>({x:base.x+x*base.c+d*base.s,
  z:base.z-x*base.s+d*base.c,y:base.y+base.g*d+h});
 function aim(x,d,h,z,targetH,lens){
  const p=point(x,d,h),at=point(0,z,targetH);
  const y=atan2(at.x-p.x,at.z-p.z),pitch=atan2(at.y-p.y,hypot(at.x-p.x,at.z-p.z));
  return {p,y,pitch,focus:lens,origin:W*.5,horiz:H*(tall?.565:.585)}
 }
 if(beat===3){
  // Track the nose from a low three-quarter angle.
  const a=.385+.505*k,r=5.62+.53*k;
  return aim(-sin(a)*r,cos(a)*r,.58+.56*k,.42-.13*k,.642,min(W*1.03,H*1.34))
 }
 if(beat===2){
  // Truck along the opposite door from the leading wheel to the rear quarter.
  return aim((tall?3.08:3.69)+sin(k*PI)*.22,2.12-4.25*k,.61+.35*k,
    1.31-2.62*k,.59,min(W*1.1,H*1.19))
 }
 // Sweep behind the wing and pull back. Interpolate angles on the short arc.
 const a=.94*(1-ease(k)),r=5.23+.28*k;
 const from=aim(-sin(a)*r,-cos(a)*r,.84+.69*k,-.52,.72,min(W*.895,H*1.29));
 const w=ease(limit((u-.18)/.82,0,1));
 for(const axis of ['x','y','z'])from.p[axis]=mix(from.p[axis],chase.p[axis],w);
 for(const attr of ['pitch','focus','horiz','origin'])from[attr]=mix(from[attr],chase[attr],w);
 from.y+=ang(chase.y-from.y)*w;
 return from
}
function cameraView(s,time,width=W,height=H){
 const film=Number.isFinite(time),W=film?896:width,H=film?504:height;
 const chase=chaseCamera(s,film,W,H);
 const grid=film||ready&&s.count>0&&!s.steadyStart;
 const {p,y,pitch,focus,origin,horiz}=grid?gridCamera(film?{...s,count:3-time}:s,chase,W,H):chase;
 let sy=sin(y),cy=cos(y),sp=sin(pitch),cp=cos(pitch);
 let r=[cy,0,-sy],u=[-sy*sp,cp,-cy*sp],f=[sy*cp,sp,cy*cp];
 let lens=[2*focus/W,2*focus/H,origin*2/W-1,1-horiz*2/H];
 let view=o=>{let v=[o.x-p.x,o.y-p.y,o.z-p.z];return [dot(v,r),dot(v,u),dot(v,f)]};
 let project=o=>{let [x,y,z]=view(o);if(z<.27)return null;return {x:origin+focus*x/z,y:horiz-focus*y/z,z,k:focus/z}};
 return {p,r,u,f,lens,y,focus,origin,horiz,pitch,view,project,grid};
}
function carPose(t,c,cam){
 let a=t.view(c.d,c.x,c.y+c.ramp+.009),q=a.h+c.slip,s=sin(q),k=cos(q),pitch=a.g+(c.y>.01?limit(c.climb*.011,-.16,.18)*min(1,c.y*.84):min(1,c.ramp*2)*.142);
 let A=[-k,0,s],B=[-s*cos(pitch),-sin(pitch),-k*cos(pitch)],Z=[-s*sin(pitch),cos(pitch),-k*sin(pitch)];
 let mat=o=>[dot(o,A),dot(o,B),dot(o,Z)];
 let v=cam.view(a);
 return {a,v,mat,ref:cam.project({...a,y:a.y+.45})}
}
// Each atlas holds 90 frames of material coefficients for a single model
// and camera path. Only fetch one on devices without WebGL and with a repaint.
const gridFinish=(()=>{
 const buffer=document.createElement('canvas');
 const w=buffer.width=352,h=buffer.height=198;
 const g=buffer.getContext('2d',{willReadFrequently:true});
 const source=document.createElement('canvas');source.width=w;source.height=h;
 const src=source.getContext('2d',{willReadFrequently:true});
 let current='',sheet=null,pending=null;
 function warm(route,id){
  const key=''+route+id;
  if(paint[id].toLowerCase()===carlist[id].color)return;
  if(key===current)return pending;
  current=key;sheet=null;
  const img=new Image();
  pending=packed.image(img,'media/finish/'+key+'.webp').then(()=>{if(key===current)sheet=img}).catch(()=>{if(key===current)current=''});
  return pending
 }
 function render(s,n,out,video){
  const {paint:hex,model}=s.me.livery;
  if(!sheet||current!==''+s.track.index+model||hex.toLowerCase()===s.me.model.color)return;
  g.clearRect(0,0,w,h);
  g.drawImage(sheet,(n%9)*w,floor(n/9)*h,w,h,0,0,w,h);
  const px=g.getImageData(0,0,w,h),o=px.data;
  // Recover the local brightness at silhouettes where video compression has
  // spread the old body colour into a neighbouring panel or window.
  src.drawImage(video,0,0,w,h);
  const raw=src.getImageData(0,0,w,h).data,dy=4*w;
  const orig=parseInt(s.me.model.color.slice(1),16),rr=(orig>>>16)/255,gg=(orig>>8&255)/255,bb=(orig&255)/255;
  const avg=(rr+gg+bb)/3,mr=rr-avg,mg=gg-avg,mb=bb-avg;
  const energy=max(.03,mr*mr+mg*mg+mb*mb);
  const c=parseInt(hex.slice(1),16),r=(c>>>16)/255,v=(c>>8&255)/255,b=(c&255)/255,night=s.track.index===1;
  for(let i=0;i<o.length;i+=4)if(o[i+3]===255){
   const a=o[i],k=o[i+1]*1.5,t=o[i+2]*.25;
   o[i]=(a+r*(k+t*r))*(night?.78:1);
   o[i+1]=(a+v*(k+t*v))*(night?.815:1);
   o[i+2]=(a+b*(k+t*b))*(night?.905:1)
  }
  for(let i=dy+4;i<o.length-dy-4;i+=4){
   if(o[i+3]||!(o[i-1]===255||o[i+7]===255||o[i+3-dy]===255||o[i+3+dy]===255||
        o[i-1+dy]===255||o[i+7+dy]===255||o[i+7-dy]===255||o[i-1-dy]===255))continue;
   const cr=raw[i],cg=raw[i+1],cb=raw[i+2];
   const f=limit((cr*mr+cg*mg+cb*mb)/energy,0,255);
   if(f<4)continue;
   const s=max(0,(cr+cg+cb)/3-f*avg);
   o[i]=s+r*f;o[i+1]=s+v*f;o[i+2]=s+b*f;o[i+3]=254
  }
  g.putImageData(px,0,0);
  out.drawImage(buffer,0,0,896,504)
 }
 return {warm,render}
})();
// Match the fixed camera track of the 30 fps compatibility film.
function drawGridPlate(s,at,g,video){
 const tick=limit(floor(at*30+.00001),0,89);
 const cam=cameraView(s,tick/30);
 g.clearRect(0,0,896,504);
 g.drawImage(video,0,0,896,504);
 gridFinish.render(s,tick,g,video);
 for(const car of s.cars.slice().reverse()){
  const {v,mat}=carPose(s.track,car,cam);
  const r=mat(cam.r),u=mat(cam.u),d=mat(cam.f);
  const front=dot(v,[r[1],u[1],d[1]])>0;
  const mount=plateMounts[car.model.i],y=mount[front?0:2];
  if((-dot(v,[r[1],u[1],d[1]])-y)*Math.sign(y)<.01)continue;
  if(v[2]<.1||v[2]>15||car!==s.me&&tick<60)continue;
  plates.decal(g,car.model.i,front,(x,y,z)=>{
   const p=[x,y,z],depth=dot(d,p)+v[2];
   if(depth<.2)return null;
   const k=cam.focus/depth;
   return [cam.origin+k*(dot(r,p)+v[0]),cam.horiz-k*(dot(u,p)+v[1])]
  },car.livery.plate)
 }
}
// Network cars can pass through one another. Keep the local body and the
// countdown camera clear, including when two players spawn in the same lane.
// Store fades on this camera only, never on the synchronised driver state.
function visibleDrivers(s,cam){
 const m=s.me;
 if(!s.online)return s.cars.filter(c=>c===m||(c.d>m.d-(ready?3:1.15)&&c.d<m.d+198)).sort((a,b)=>b.d-a.d);
 const group=[m],near=cam.grid?cam.view(s.track.view(m.d,m.x))[2]:0;
 for(const c of s.cars){
  if(c===m||c.dnf)continue;
  const d=c.d-m.d;
  if(d>=198||d<=(cam.grid?-55:-2.5))continue;
  const lateral=ready?(abs(c.x-m.x)-1.69)/.5:(abs(c.x-m.x)-1.80)/1.14;
  const height=abs(c.y+c.ramp-m.y-m.ramp);
  let alpha=limit(max(lateral,(abs(d)-4.12)/1.05,(height-1.12)/.58),0,1);
  if(cam.grid){
   const [x,,z]=cam.view(s.track.view(c.d,c.x,c.y+c.ramp));
   if(z<near+1.2)alpha=min(alpha,max(0,(abs(x)-1.85)/.68));
   alpha=min(alpha,max(0,(z-2.72)/1.25))
  }else alpha=min(alpha,(d+2.5)/1.35);
  if(alpha<=0)continue;
  if(alpha<1)(cam.fades??=new Map()).set(c,alpha);
  group.push(c)
 }
 return group.sort((a,b)=>b.d-a.d||b.i-a.i)
}
function viewRace(s,dt){
 let cam=cameraView(s),m=s.me,t=s.track;
 ctx.clearRect(0,0,W,H);
 let off=limit((cam.pitch*cam.focus/H)*100,-15,8);
 bay.style.backgroundPosition='50% 50%';
 bay.style.transform=ready?'translate3d('+(4*sin(cam.y))+'%,'+(3.8+off*.95)+'%,0) scale(1.26)':'scale(1.24) translateY(-4%)';
 const group=visibleDrivers(s,cam);
 if(ready){
  gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
  drawWorld(s,cam,s.online?[m,...group.filter(c=>c!==m)]:s.cars);
  // Draw opaque surfaces first so a passing driver cannot erase the player.
  const order=cam.fades?group.filter(c=>!cam.fades.has(c)).concat([...cam.fades.keys()]):group;
  for(let c of order){
   let {v,mat,ref}=carPose(t,c,cam);
   if(!ref||ref.x< -W*.13||ref.x>W*1.13)continue;
   const fade=cam.fades?.get(c);
   if(fade){
    gl.enable(gl.BLEND);gl.blendColor(0,0,0,fade);
    gl.blendFunc(gl.CONSTANT_ALPHA,gl.ONE_MINUS_CONSTANT_ALPHA)
   }
   renderCar(c.model.i,mat(cam.r),mat(cam.u),mat(cam.f),v,cam.lens,c.spin,c.drift>0||c.braking,c.turbo,t.index===1?1:0,false,c!==m,c,cam.y,isTunnel(t,c.d));
   if(fade)gl.disable(gl.BLEND)
  }
 }else fallbackRoad(s,cam,group);
 if(!cam.grid)drawEffects(s,cam,group,dt)
}
screenEl.addEventListener('webglcontextlost',ev=>{ev.preventDefault();ready=false;screenEl.style.display='none';hero.hidden=false;setFallbackView();dirty=true;showColors();if(sim)warmPlayers(sim.cars);else gridMovie.warm()});
screenEl.addEventListener('webglcontextrestored',()=>{screenEl.style.display='';initGL()});

// The compatibility renderer has no GL context. Coefficient maps are from
// the same paint shader, excluding lamps, carbon, windows, tyres and plates.
const lacquer2D=(()=>{
 let current=null,active=null,serial=0,frames=new Map(),wait=new Map();
 const preview=document.createElement('canvas');
 preview.id='finishPaint';preview.hidden=true;
 function attach(){if(!preview.parentNode)plinth.append(preview)}
 function off(){hero.style.opacity='';preview.hidden=true}
 function load(key){
  if(wait.has(key))return wait.get(key);
  const im=new Image;
  const p=packed.image(im,'media/tint/'+key+'.webp').then(()=>im);wait.set(key,p);
  if(wait.size>9)wait.delete(wait.keys().next().value);return p
 }
 function layers(im,mask,cvs,scale=1){
  let w=cvs.width=round(mask.naturalWidth*scale),h=cvs.height=round(mask.naturalHeight*scale);
  const g=cvs.getContext('2d',{willReadFrequently:true});
  g.drawImage(mask,0,0,w,h);
  const coef=g.getImageData(0,0,w,h).data;
  g.clearRect(0,0,w,h);g.drawImage(im,0,0,w,h);
  const data=g.getImageData(0,0,w,h),base=new Uint8ClampedArray(data.data);
  let index=new Uint32Array(w*h),n=0;
  for(let i=0;i<base.length;i+=4)if(coef[i+3]&&base[i+3])index[n++]=i;
  return hex=>{
   if(!hex){data.data.set(base);g.putImageData(data,0,0);return}
   const c=parseInt(hex.slice(1),16),r=(c>>>16)/255,v=(c>>8&255)/255,b=(c&255)/255,o=data.data;
   for(let m=0;m<n;m++){
    let i=index[m],a=min(1,coef[i+3]/base[i+3]),f=coef[i]*a,k=coef[i+1]*(1.5*a),s=coef[i+2]*(.25*a);
    o[i]=base[i]*(1-a)+f+r*(k+s*r);
    o[i+1]=base[i+1]*(1-a)+f+v*(k+s*v);
    o[i+2]=base[i+2]*(1-a)+f+b*(k+s*b)
   }
   g.putImageData(data,0,0)
  }
 }
 function showroom(id,tag){
  const key=tag+id,col=paint[id],seq=++serial;
  if(current!==key){current=key;active=null;off();packed.image(hero,'media/'+key+'.webp')}

  const display=()=>{
   active(col.toLowerCase()===carlist[id].color?null:col);
   plates.sprite(preview.getContext('2d'),id,tag,plateDraft||pref.plate,preview.width,preview.height);
   preview.hidden=false;hero.style.opacity='0'
  };
  if(active){display();return}
  Promise.all([packed.decoded(hero),load(key)]).then(([,mask])=>{
   if(seq!==serial||ready)return;
   attach();active=layers(hero,mask,preview,min(1,max(.75,(W||800)/1100)));display()
  }).catch(()=>{if(seq===serial)off()})
 }
 // Five views per player. Paint the remote views between tasks so decoding a
 // packed fleet does not queue 40 full pixel passes in the same event turn.
 let queue=Promise.resolve();
 function warm(id,angle,img,col=paint[id],remote=false){
  if(typeof col!=='string'||col.toLowerCase()===carlist[id].color)return;
  const tag=viewNames[angle]+id,key=tag+col.toUpperCase();
  if(frames.has(key)){
   const item=frames.get(key);frames.delete(key);frames.set(key,item);return
  }
  if(frames.size>=40)frames.delete(frames.keys().next().value);
  const item={canvas:null};frames.set(key,item);
  const drop=()=>{if(frames.get(key)===item)frames.delete(key)};
  Promise.all([packed.decoded(img),load(tag)]).then(([,m])=>{
   const tint=()=>{
    if(ready||frames.get(key)!==item)return drop();
    const c=document.createElement('canvas');layers(img,m,c)(col);item.canvas=c
   };
   if(!remote)return tint();
   queue=queue.then(()=>new Promise(done=>setTimeout(done,0))).then(tint).catch(drop)
  }).catch(drop)
 }
 function frame(id,k,col=paint[id]){
  return typeof col==='string'?frames.get(viewNames[k]+id+col.toUpperCase())?.canvas:null
 }
 return {showroom,warm,off,frame}
})();
