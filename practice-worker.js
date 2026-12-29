"use strict";
const PI=Math.PI,TAU=PI*2,{abs,min,max,cos,sin,sqrt,floor,round,exp,atan2,hypot}=Math;
const limit=(x,l,h)=>min(h,max(l,x)),mix=(a,b,t)=>a+(b-a)*t,mod=(x,l)=>(x%l+l)%l,ang=x=>mod(x+PI,TAU)-PI;
// Indices are persistent model IDs for saves, meshes, grid films and paint.
const carlist=[
 ['VANTA','R9','全能跑車','AWD',332,2.9,86,'#ffb109',.364,.91,1,'琥珀黃'],
 ['KAIRO','S6','甩尾跑車','RWD',317,3.0,96,'#08d5ef',.344,1.29,1.145,'冰川藍'],
 ['BRUTE','V8','美式肌肉車','RWD',346,3.2,74,'#ff3430',.374,1.10,.755,'競速紅'],
 ['ZENITH','X','極速超跑','AWD',358,2.8,72,'#9550ff',.357,.92,1.246,'星雲紫'],
 ['ION','RS','拉力鋼砲','AWD',308,2.5,99,'#f0f6ff',.341,.79,1.04,'珍珠白'],
 ['LYRA','GT','英式轎跑','RWD',341,3.1,85,'#10ad76',.369,1.06,.862,'翡翠綠'],
 ['CORSA','SP','雙座敞篷','RWD',327,2.7,92,'#ff7117',.348,1.14,1.19,'熔岩橙'],
 ['REIKA','86','經典改裝車','RWD',312,3.3,98,'#2474ff',.346,1.35,1.075,'鈷藍'],
 ['PULSE','LM','耐力原型車','RWD',351,2.8,89,'#fa3888',.360,.84,1.31,'霓虹粉'],
 ['ORBIT','Z','旗艦超跑','AWD',371,2.6,68,'#a9bdd6',.372,.88,.965,'鈦銀'],
 // These five cars use in-game tuning values, independent of stock performance.
 ['GT-R','R35','NISSAN','AWD',348,2.7,83,'#59647a',.355,.95,.89,'石墨灰',true],
 ['MX-5','ND','MAZDA','RWD',303,3.1,100,'#da173b',.307,1.28,1.165,'水晶紅',true],
 ['911','GT3','PORSCHE · 992','RWD',342,2.9,94,'#45cfff',.350,.985,1.223,'海洋藍',true],
 ['HURACÁN','EVO','LAMBORGHINI','AWD',363,2.7,77,'#a4e326',.340,.89,1.263,'萊姆綠',true],
 ['GR','SUPRA','TOYOTA · A90','RWD',334,3.0,90,'#ffca25',.340,1.21,1.01,'蜂蜜黃',true],
 ['M4','COMP','BMW · G82','RWD',328,3.1,88,'#c6dd32',.344,1.175,.945,'聖保羅黃',true],
 ['F40','','FERRARI','RWD',337,3.4,83,'#f20f14',.335,1.22,1.172,'躍馬紅',true],
 ['488','PISTA','FERRARI','RWD',350,2.75,91,'#eff1ec',.345,1.05,1.191,'冰白',true],
 ['REVUELTO','','LAMBORGHINI','AWD',370,2.5,86,'#ff570b',.365,.941,1.087,'烈焰橘',true],
 ['P1','','McLAREN','RWD',365,2.7,84,'#ffae01',.35,1.13,1.171,'日冕金',true]
].map(([name,id,style,drive,speed,acc,grip,color,r,driftBias,pitch,paintName,replica=false],i)=>
 ({name,id,style,drive,speed,acc,grip,color,r,driftBias,pitch,paintName,replica,i,full:id?name+' '+id:name}));
const pad=n=>String(n).padStart(2,'0'),fmt=t=>!Number.isFinite(t)?'--:--.---':pad(floor(t/60))+':'+pad(floor(t%60))+'.'+String(floor(1000*t)%1000).padStart(3,'0');
const modes=['單場競速','單圈計時','巡迴賽','自由巡航'], riders=['阿嶼','岑','洛奇','凜','雷恩'],points=[10,7,5,3,1];
function course(index,name,L,width,fn,elev,weather){
 let N=L/4,X=0,Z=0,pts=[],items=[],tmin=1e6,tmax=-1e6,zmin=1e6,zmax=-1e6;
 for(let i=0;i<N;i++){
  const a=i*TAU/N,yaw=fn(a)+a,c=cos(yaw),s=sin(yaw),y=elev(a);
  pts.push({x:X,y,z:Z,c,s,h:yaw,i});X+=4*s;Z+=4*c;
  tmin=min(tmin,X);tmax=max(tmax,X);zmin=min(zmin,Z);zmax=max(zmax,Z);
 }
 let scale=min(232/(tmax-tmin),170/(zmax-zmin));
 for(let k=0;k<N;k++){
  let p=pts[k],q=pts[(k+1)%N],r=pts[mod(k-1,N)];
  p.k=ang(q.h-r.h)/8;p.g=(q.y-r.y)/8;
  p.mx=130+(p.x-(tmin+tmax)*.5)*scale;p.mz=100-(p.z-(zmin+zmax)*.5)*scale;
 }
 const view=(d,x=0,dy=0)=>{
  let v=mod(d,L)/4,p=pts[floor(v)],q=pts[(floor(v)+1)%N],f=v%1,c=mix(p.c,q.c,f),s=mix(p.s,q.s,f);
  return {x:mix(p.x,q.x,f)+c*x,z:mix(p.z,q.z,f)-s*x,y:mix(p.y,q.y,f)+dy,c,s,h:p.h+ang(q.h-p.h)*f,g:mix(p.g,q.g,f),k:mix(p.k,q.k,f),mx:mix(p.mx,q.mx,f),mz:mix(p.mz,q.mz,f)};
 };
 // Reachable firing lanes and ramps, separated from curve apexes
 for(let k=0;k<floor(L/185);k++){
  let d=round((137+k*(L-175)/floor(L/185))/4)*4,typ=k%4===2?'ramp':k%4===0?'pad':'cell';
  let x=[0,4.5,-4.5,0,-4.5,4.5,0,-4.5,4.5][(k+index*2)%9];
  if(typ==='ramp')d+=16;
  items.push({d,x,typ});
 }
 return {name,index,L,width,fn,elev,weather,pts,items,N,view};
}
const tracks=[
 course(0,'落日海灣',2640,10,a=>.54*sin(2*a-.5)-.28*sin(4*a)+.17*sin(6*a+.9),a=>4.8*sin(4*a-.7)+3*cos(7*a),'濱海高架'),
 course(1,'霓光環線',3184,9.5,a=>.71*cos(2*a+.7)-.37*sin(6*a+.45)+.135*sin(10*a),a=>3.5*sin(4*a)+4*sin(8*a+.4),'午夜市區'),
 course(2,'凌雲飛橋',3840,10,a=>.58*sin(4*a)-.44*sin(2*a-.1)+.244*cos(10*a-.8),a=>12*sin(3*a+.35)+6*cos(7*a+.45)+3*cos(11*a),'山海大橋')
];
function trackIcon(t){
 return '<svg viewBox="0 0 260 200" fill="none" stroke-linejoin="round"><path d="M'+t.pts.filter((v,i)=>i%5===0).map(p=>p.mx.toFixed(1)+' '+p.mz.toFixed(1)).join('L')+'Z" stroke="#ffd536" stroke-width="11"/><circle cx="'+t.pts[0].mx+'" cy="'+t.pts[0].mz+'" r="13" fill="#fff" stroke="#161823" stroke-width="5"/></svg>'
}
function rnd(n){let a=sin(n*133.711+.17)*93325.6;return a-floor(a)}
// Keep the same four rivals for a whole cup and its start-line captures.
function raceGrid(car){
 return [0,1,2,4,7].map(offset=>mod(car.i+offset,carlist.length))
}
// Only appearance travels with a driver. Race records and local settings stay local.
function cleanPlate(text){
 if(typeof text!=='string')return '';
 const value=text.normalize('NFKC').trim().toUpperCase();
 return /^(?=.{1,8}$)[A-Z0-9]+(?:-[A-Z0-9]+)*$/.test(value)?value:''
}
function rollPlate(){
 const abc='ABCDEFGHJKLMNPQRSTUVWXYZ',pick=()=>abc[floor(Math.random()*abc.length)];
 return pick()+pick()+'-'+String(floor(Math.random()*10000)).padStart(4,'0')
}
function livery(model,paint,plate){
 return {v:1,model:model.i,paint:typeof paint==='string'&&/^#[0-9a-f]{6}$/i.test(paint)?paint.toUpperCase():model.color.toUpperCase(),plate:cleanPlate(plate)||('TS-'+pad(model.i+1))}
}
function newRace(car,track,mode,level,roster=raceGrid(car),localLook=null){
 const list=mode===1||mode===3?[car]:roster.map(id=>carlist[id]);
 const cars=list.map((model,i)=>({model,i,d:i?8+floor((i-1)/2)*8:0,x:i?[0,-3.5,3.5,-3.5,3.5][i]:0,v:0,ramp:0,spin:0,rack:0,load:0,steering:0,sliding:0,heave:0,damper:0,lateral:0,gear:1,rpm:.13,shift:0,braking:false,slip:0,y:0,climb:0,air:0,draft:0,hit:0,turbo:0,burst:0,finish:null,last:-1,drift:0,lean:0}));
 for(const c of cars){
  const appearance=c.i?null:localLook;
  c.livery=livery(c.model,appearance?.paint,appearance?.plate);
  if(c.i&&c.livery.plate===cars[0].livery.plate)c.livery.plate='AI-'+pad(c.model.i+1)
 }
 return {track,cars,me:cars[0],mode,level,elapsed:0,count:mode===3?0:3,km:0,laps:0,combo:0,points:0,streak:0,steerX:0,followX:0,followH:0,followGrade:track.view(0).g,zoom:0,pitch:0,nitro:.66,shake:0,fly:0,top:0,drift:0,pass:0,air:0,cam:0,timer:0,msg:'',sparks:[],jumps:0,rank:list.length,over:false,elapsedFinish:0}
}
function isTunnel(t,d){
 const f=mod(d/t.L,1);return (f>.318&&f<.396)||(t.index===1&&f>.695&&f<.766)
}
const gearTop=[0,.202,.333,.472,.614,.778,.937,1.203];
function drive(c,throttle,dt,sfx){
 const k=c.v*3.6/c.model.speed;
 c.shift=max(0,c.shift-dt);
 if(!c.shift){
  let prev=c.gear;
  if(c.gear<7&&k>gearTop[c.gear]*.982)c.gear++;
  else if(c.gear>1&&k<gearTop[c.gear-1]*.747)c.gear--;
  if(c.gear!==prev){c.shift=.135;if(prev<c.gear)sfx('gear')}
 }
 const target=limit(.112+k/gearTop[c.gear]*.85+.037*throttle+.072*min(c.drift,1),.112,1);
 c.rpm=mix(c.rpm,target,1-exp(-dt*16))
}
function step(sim,keys,dt,sfx=()=>{}){
 const {me,cars,track:t}=sim;
 const msg=(label,secs=.92)=>{sim.msg=label;sim.timer=secs};
 if(sim.count>0){
  let a=Math.ceil(sim.count);
  const left=sim.count-dt;
  sim.count=max(0,abs(left-round(left))<1e-7?round(left):left);
  if(Math.ceil(sim.count)<a)sfx(sim.count<=0?'go':'tick');
  return
 }
 if(sim.over)return;
 sim.elapsed+=dt;sim.timer-=dt;sim.shake*=exp(-dt*10);
 for(let car of cars){
  if(sim.rundown&&car.finish!==null)continue;
  const c=car,m=c.model,i=c.i,own=i===0,grip=m.grip*.01;
  let p=t.view(c.d+10),ahead=t.view(c.d+33),next=t.view(c.d+64),bend=.64*p.k+.36*ahead.k,k=abs(bend);
  const input=limit((+!!keys.right)-(+!!keys.left)+(keys.axis||0),-1,1);
  c.steering=mix(c.steering,input,1-exp(-dt*(input===0?13.2:7.1+grip*2.7)));
  let steer=c.steering,brake=own&&keys.brake,going=c.v>14;
  const throttle=!own||!sim.manual||keys.throttle||keys.nitro;
  c.braking=!!brake;
  const vBefore=c.v;
  c.crashCool=max(0,(c.crashCool||0)-dt);
  let sliding=own&&keys.drift&&going&&c.y<.12&&abs(steer)>.1;
  let gas=own&&keys.nitro&&sim.nitro>(c.firing?.003:.065)&&!c.finish;
  let top=m.speed/3.6,skill=[.859,.975,1.115][sim.level],goal=top;
  c.burst=max(0,c.burst-dt);c.hit=max(0,c.hit-dt);
  if(!own){
   const phase=sim.elapsed*.57+i*4.8;
   let target=(i%2?1:-1)*3.24+sin(phase)*2.1+limit(ahead.k*360,-2.7,2.7);
   if(i>2)target=sin(phase+1)*4.9;
   let item=t.items.find(r=>r.d>c.d&&r.d-c.d<81);
   if(item&&((i+floor(item.d/147))%3===0))target=item.x;
   for(let v of cars){
    if(v===c||v.d<c.d||v.d-c.d>17)continue;
    if(abs(v.x-target)<2.65)target+=v.x>0?-3.6:3.6
   }
   steer=limit((limit(target,-6.8,6.8)-c.x)*.24,-1,1);
   gas=sin(phase*1.6)>.87&&c.v>44;
   let adjust=limit((me.d-c.d)/1850,-.056,.047);
   goal=(84+i*1.03+sin(phase)*4)*(skill+adjust)*(1-min(.30,max(k,abs(next.k)*.81)*26));
  }else{
   let chase=cars.some(o=>o!==me&&o.d-me.d>4.25&&o.d-me.d<27&&abs(o.x-me.x)<1.95);
   c.draft=chase?min(3,c.draft+dt):0;
   if(chase&&c.draft>1&&c.draft-dt<=1)msg('尾流加速');
   sim.nitro=limit(sim.nitro+(gas?-.272:chase?.123:.011)*dt,0,1);
   if(gas&&sim.nitro<.004)sim.nitro=0;
   if(!gas)c.firing=false;
   drive(c,!!throttle,dt,sfx);
   if(gas&&!c.firing)sfx('jet');
   if(sliding){
    sim.drift+=c.v*dt;c.drift+=dt;
    sim.nitro=min(1,sim.nitro+dt*(m.i===1?.32:m.i===7?.35:.219));
   }else if(c.drift>0){
    if(c.drift>.32){c.burst=.37+min(.51,c.drift*.26);msg('甩尾出彎');sfx('pickup')}
    c.drift=0;
   }
   if(going&&c.y<.12)goal*=1-min(.3,k*(sliding?4:13)+(steer?(.029+(1-grip)*.092):0));
   if(c.draft>.4)goal+=4
  }
  c.firing=!!gas;
  c.turbo=mix(c.turbo,gas||c.burst>0?1:0,1-exp(-dt*12));
  goal+=gas?24:c.burst>0?16:0;
  let accel=(27.78/m.acc)*(c.v<28?1:1.74-.66*c.v/top)*(own?1:(.83*skill+.062))+(gas?21:c.burst>0?18:0);
  if(brake)accel=-27-9*grip;
  else if(own&&!throttle)accel=-2.8-c.v*c.v*.00149;
  else if(c.v>goal)accel=-min(22,(c.v-goal)*2.1);
  if(c.shift>.076&&accel>0)accel*=.23;
  if(c.y<=0)accel-=p.g*8.2;
  else accel=gas?3:-.94;
  c.v=limit(c.v+accel*dt,0,top+27);
  const driftBias=m.driftBias;
  c.sliding=mix(c.sliding,sliding?1:0,1-exp(-dt*(sliding?6.5:3.9)));
  const pull=(1+.08*abs(bend)*190)*c.v*c.v;
  if(own&&sliding){sim.streak+=dt;sim.combo+=dt*c.v*(1+min(2,sim.streak*.67))*1.6}
  if(own&&!sliding&&sim.streak){
   if(sim.combo>=24){sim.points+=round(sim.combo);msg('甩尾  +'+round(sim.combo),.85)}
   sim.combo=sim.streak=0
  }
  const force=own?limit(-bend*pull*.087*(1.69-grip)*(1-.70*c.sliding),-7.2,7.2):0;
  let vx=steer*(7.5+grip*6.3)*(1+.134*c.sliding)*min(1,c.v/23)+force;
  // Edge assistance fades out for manual steering. Cruise can follow a lane unaided.
  if(own&&c.v>8){
   const margin=t.width-abs(c.x),level=sim.mode===3?.94:[.81,.28,0][sim.level];
   const aid=level*limit(1-abs(steer)*2.4,0,1);
   vx-=aid*(force+limit(c.x*(sim.mode===3?.54:.25),-2.12,2.12));
   if(margin<3&&vx*c.x>0&&abs(steer)<.12)vx*=limit((margin-1.29)*.64,1-level,1)
  }
  vx*=1-.12*min(1,c.v/97)*(1-c.sliding);
  c.lateral=mix(c.lateral,vx,1-exp(-dt*(sliding?5.1:c.y>.25?3.4:6+grip*5)));
  c.x+=c.lateral*dt;
  c.slip=mix(c.slip,(.115+.351*driftBias*c.sliding)*steer*min(1,c.v/19)+bend*1.87,1-exp(-dt*(5.2+grip*2.8)));
  c.rack=mix(c.rack,limit(-steer*(.39-.24*min(1,c.v/64))+.45*steer*c.sliding-bend*4,-.46,.46),1-exp(-dt*14));
  c.load=mix(c.load,limit((c.v-vBefore)/dt,-32,22),1-exp(-dt*10));
  c.damper+=((c.load*.00147-c.heave)*235-18.6*c.damper)*dt;
  c.heave=limit(c.heave+c.damper*dt,-.069,.056);
  c.lean=mix(c.lean,limit((-steer-bend*91)*.031*min(1,c.v/26),-.058,.058),1-exp(-dt*7.65));
  if(abs(c.x)>t.width-1.24){
   if(!c.hit&&c.v>23){
    c.v*=.8;c.hit=.78;c.damper=-.45;
    if(own){sim.shake=.28;sfx('crash');msg('擦撞護欄',.54)}
   }
   c.x=Math.sign(c.x)*(t.width-1.25);c.lateral*=-.45;c.x-=Math.sign(c.x)*.12;c.burst=0
  }
  let prev=c.d;
  c.d+=dt*c.v*(1-.021*abs(steer))*limit(1+c.x*bend,.929,1.074);c.spin=mod(c.spin+dt*c.v/m.r,TAU);
  if(c.y>0||c.climb>0){
   c.climb-=dt*23;c.y+=c.climb*dt;c.air+=dt;
   if(c.y<=0){
    c.y=c.climb=0;
    c.damper=1.1;if(own){sim.shake=.125;sim.air+=c.air;sim.jumps++;msg('飛躍  '+c.air.toFixed(2)+' 秒');sim.nitro=min(1,sim.nitro+.27);sfx('land')}
    c.air=0;c.burst=.68;
   }
  }
  c.ramp=0;
  for(let it of t.items){
   let at=it.d-(it.typ==='ramp'?4:6);
   if(it.typ==='ramp'&&c.d<=at&&c.d>at-12&&abs(it.x-c.x)<3.2)c.ramp=1.75*(1-(at-c.d)/12);
   if(prev<=at&&c.d>at&&abs(it.x-c.x)<(it.typ==='cell'?2.08:3.2)&&c.y<.3){
    if(it.typ==='ramp'){c.y=1.75;c.climb=9.8+c.v*.051;c.burst=.88;if(own){msg('飛躍');sfx('jet')}}
    if(it.typ==='pad'){c.burst=1.22;if(own){msg('加速帶');sfx('jet')}}
    if(it.typ==='cell'&&own){sim.nitro=min(1,sim.nitro+.394);msg('氮氣補給');sfx('pickup')}
   }
  }
  if(own){
   sim.km+=max(0,c.d-prev)/1000;
   sim.followX=mix(sim.followX,c.x,1-exp(-dt*10));
   sim.followH=mix(sim.followH,c.y*.72+c.ramp*.64,1-exp(-dt*9));
   sim.followGrade=mix(sim.followGrade,t.view(c.d+7).g,1-exp(-dt*8));
   sim.zoom=mix(sim.zoom,c.turbo*.082+.028*min(1,c.v/98),1-exp(-dt*5.2));
   if(!sim.rundown)for(const f of [.238,.527,.834])if(prev<t.L*f&&c.d>=t.L*f){
    let n=round(c.v*3.6);sim.points+=n;msg('測速區  '+n+' km/h',1.4);sfx('pickup')
   }
  }
  if(sim.mode===3&&c.d>=t.L){c.d-=t.L;sim.laps++;msg('巡航  '+sim.km.toFixed(2)+' km');continue}
  if(c.d>=t.L&&c.finish===null)c.finish=sim.elapsed-(c.d-t.L)/max(1,c.v);
 }
 for(let i=0;i<cars.length;i++)for(let j=i+1;j<cars.length;j++){
  let a=cars[i],b=cars[j],dx=a.x-b.x,ds=a.d-b.d;
  if(abs(ds)>4.19||abs(dx)>1.979||abs(a.y-b.y)>.91)continue;
  let sign=dx===0?(j%2?-1:1):Math.sign(dx);
  if(!i&&a.hit===0){sfx('tap');sim.shake=.097;a.hit=.36;if(a.turbo>.62){msg('突破');b.v*=.875}}
  let pen=(1.99-abs(dx))*.52;
  a.x+=sign*pen;b.x-=sign*pen;
  if(abs(ds)>3.4&&abs(dx)<1.5){
   let fast=ds<0?a:b,slow=ds<0?b:a;
   if(fast.v>slow.v){let m=(fast.v-slow.v)*.52;slow.v+=m*.51;fast.v-=m*.85}
  }
  a.lateral=sign*2;b.lateral=-sign*2;
 }
 const pos=1+cars.filter(c=>c.d>me.d).length;
 if(pos<sim.rank&&sim.elapsed>2){sim.pass++;sim.nitro=min(1,sim.nitro+.079)}
 sim.rank=pos;sim.top=max(sim.top,me.v);
 if(!sim.rundown&&me.finish!==null){sim.over=true;sfx('win')}
}

// Shared, deterministic race authority. Clients send controls, never telemetry
// or elapsed times. Each driver has a separate simulation (non-contact racing).
function createHub({now=Date.now,makeCode,capacity=96}={}){
 const rooms=new Map(),peers=new Map(),records=tracks.map(()=>[]);
 const alphabet='ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
 const codeGen=makeCode||(()=>Array.from(crypto.getRandomValues(new Uint8Array(6)),n=>alphabet[n%32]).join(''));
 const dt=1/120,rejoinMs=30000,cap=8;
 const send=(w,data)=>{if(w)try{w.send(JSON.stringify(data))}catch{}};
 const tell=(r,data)=>{const raw=JSON.stringify(data);for(const p of r.players)if(p.w)try{p.w.send(raw)}catch{}};
 function status(r){
  return {t:'room',ts:now(),code:r.code,mode:r.mode,track:r.track,quick:r.quick,host:r.host,phase:r.phase,
   queueAt:r.queueAt,startAt:r.startAt,round:r.round,endAt:r.endAt,leaders:r.phase==='results'&&!r.mode?records[r.track]:[],
   players:r.players.map(p=>({id:p.id,livery:p.look,online:!!p.w,manual:p.manual,ready:p.ready,slot:p.slot,dnf:p.dnf,finish:p.finish,rank:p.rank}))}
 }
 function announce(r){tell(r,status(r))}
 function fail(w,error,fatal=false){
  send(w,{t:'error',error,fatal});
  if(fatal){detach(w);try{w.close(4001,error)}catch{}}
 }
 function govern(r){
  if(!r.players.length){rooms.delete(r.code);return}
  if(!r.players.some(p=>p.id===r.host&&p.w)){
   const next=r.players.find(p=>p.w);
   if(next){r.host=next.id;next.ready=true}
  }
  if(r.phase==='lobby'){
   if(r.quick&&r.players.length>=2&&r.players.every(p=>p.w)){
    if(!r.queueAt)r.queueAt=now()+2600
   }else r.queueAt=0
  }
  announce(r)
 }
 function detach(w,quit=false){
  const connection=peers.get(w);
  peers.delete(w);
  if(!connection?.p)return;
  const {r,p}=connection;
  if(p.w!==w)return;
  p.w=null;p.lost=now();p.keys={};
  if(quit){
   p.quit=true;p.token=null;
   if(r.phase==='lobby'||r.mode===3)r.players.splice(r.players.indexOf(p),1);
   else if(!p.finish)p.dnf=true
  }
  if(r.players.every(q=>q.quit))rooms.delete(r.code);
  else govern(r)
 }
 function attach(w){
  if(peers.size>=capacity){w.close(1013,'FULL');return false}
  peers.set(w,{last:now(),lastAction:-Infinity,meter:now(),packets:0});return true
 }
 function fresh(mode,track,quick){
  if(rooms.size>=64)return;
  for(let i=0;i<6;i++){
   const code=codeGen();
   if(rooms.has(code))continue;
   const r={code,track,mode,quick,players:[],host:'',phase:'lobby',queueAt:0,round:0,startAt:0,endAt:0,born:now()};
   rooms.set(code,r);return r
  }
 }
 function greet(w,c,a){
  const {kind,code,track,mode,livery:look}=a;
  if(!['create','match','join','resume'].includes(kind))return fail(w,'PROTOCOL',true);
  if((kind==='join'||kind==='resume')&&!/^[A-Z0-9]{6}$/.test(code))return fail(w,'NO_ROOM',true);
  let r=rooms.get(code),p;
  if(kind==='resume'){
   p=r?.players.find(q=>!q.quit&&q.token&&q.token===a.token&&!q.dnf);
   if(!p||(!p.w&&now()-p.lost>rejoinMs))return fail(w,'EXPIRED',true);
   const old=p.w;
   if(old){peers.delete(old);try{old.close(4003,'REPLACED')}catch{}}
   p.keys={};p.lastInput=now();p.seq=-1
  }else{
   if(!Number.isInteger(look?.model)||!carlist[look.model]||!cleanPlate(look.plate)||typeof look.paint!=='string'||!/^#[0-9a-fA-F]{6}$/.test(look.paint))return fail(w,'LOOK',true);
   if(kind!=='join'){
    if(!Number.isInteger(track)||!tracks[track]||![0,3].includes(mode))return fail(w,'PROTOCOL',true);
    r=kind==='match'&&Array.from(rooms.values()).find(q=>q.phase==='lobby'&&q.quick&&q.track===track&&q.mode===mode&&q.players.length<cap&&q.players.every(x=>x.w));
    if(!r)r=fresh(mode,track,kind==='match')
   }
   if(!r)return fail(w,kind==='join'?'NO_ROOM':'FULL',true);
   if(r.phase!=='lobby')return fail(w,'STARTED',true);
   if(r.players.length>=cap)return fail(w,'FULL',true);
   const id=crypto.randomUUID().slice(0,8);
   if(!r.host)r.host=id;
   p={id,token:crypto.randomUUID(),ready:r.quick||id===r.host,look:livery(carlist[look.model],look.paint,look.plate),keys:{},manual:!!a.manual,quit:false,dnf:false,finish:null,rank:0};
   r.players.push(p)
  }
  p.w=w;c.r=r;c.p=p;p.lost=0;
  send(w,{t:'welcome',id:p.id,token:p.token,code:r.code,ts:now()});
  govern(r);if(r.phase==='race')send(w,frame(r))
 }
 function begin(r){
  r.phase='race';r.queueAt=0;r.startAt=now()+3300;r.endAt=r.mode===3?0:r.startAt+210000;r.round++;r.steps=0;
  const n=r.players.length;
  for(let i=0;i<n;i++){
   const p=r.players[i];p.slot=i;p.seq=-1;p.keys={};p.lastInput=now();p.finish=null;p.dnf=false;p.rank=i+1;
   const s=p.s=newRace(carlist[p.look.model],tracks[r.track],r.mode===3?3:1,1,undefined,p.look);
   s.manual=p.manual;s.count=0;
   s.me.x=s.followX=(i-(n-1)/2)*min(3.82,15.5/(n-1))
  }
  announce(r);tell(r,frame(r))
 }
 function input(w,raw){
  const c=peers.get(w);if(!c)return;
  if(typeof raw!=='string'||raw.length>1250)return fail(w,'PROTOCOL',true);
  const at=now();
  if(at-c.meter>1000){c.meter=at;c.packets=0}
  if(++c.packets>75)return fail(w,'SLOW',true);
  let a;try{a=JSON.parse(raw)}catch{return fail(w,'PROTOCOL',true)}
  if(!a||typeof a.t!=='string')return;
  c.last=at;
  if(!c.p)return a.t==='hello'?greet(w,c,a):fail(w,'PROTOCOL',true);
  const {r,p}=c;
  if(a.t==='leave'){detach(w,true);try{w.close(1000,'LEFT')}catch{};return}
  if(a.t==='ping'&&Number.isFinite(a.at))return send(w,{t:'pong',at:a.at,ts:at});
  if(a.t==='drive'){
   if(r.phase!=='race'||p.finish||p.dnf||a.round!==r.round||!Number.isSafeInteger(a.seq)||a.seq<=p.seq)return;
   p.seq=a.seq;p.lastInput=at;
   p.keys={axis:Number.isFinite(a.axis)?limit(a.axis,-1,1):0,brake:!!a.brake,drift:!!a.drift,nitro:!!a.nitro,throttle:!!a.throttle};
   return
  }
  if(at-c.lastAction<90)return;
  c.lastAction=at;
  if(r.phase==='results'&&a.t==='rematch'){
   r.phase='lobby';r.startAt=r.endAt=r.queueAt=0;
   r.players=r.players.filter(q=>q.w);
   for(const q of r.players){q.s=null;q.finish=null;q.dnf=false;q.rank=0;q.ready=r.quick||q.id===r.host||p===q}
   govern(r);return
  }
  if(r.phase!=='lobby')return;
  if(a.t==='ready'&&!r.quick&&p.id!==r.host){p.ready=!!a.ready;announce(r)}
  if(a.t==='start'){
   if(r.host!==p.id)return fail(w,'HOST');
   if(r.players.length<2||!r.players.every(q=>q.w&&q.ready))return fail(w,'WAIT');
   begin(r)
  }
 }
 const round3=x=>round(x*1000)/1000;
 function frame(r){
  return {t:'frame',ts:now(),round:r.round,elapsed:r.steps*dt,endAt:r.endAt,cars:r.players.map(p=>{
   const s=p.s,c=s.me;
   return [p.id,p.rank,p.finish,p.dnf?1:0,s.laps,round3(c.d),round3(c.x),round3(c.v),round3(c.y),round3(c.slip),round3(c.rack),round3(c.lean),round3(c.ramp),round3(c.turbo),round3(c.drift),round3(c.heave),round3(c.climb),c.braking?1:0,round3(s.nitro),p.seq,c.gear,round3(c.burst),round3(c.lateral),round3(c.steering),round3(c.sliding),round3(c.rpm),round3(c.shift),round3(c.hit),round3(c.air)]
  })}
 }
 function order(r){
  const total=p=>p.s.laps*p.s.track.L+p.s.me.d;
  const sorted=r.players.slice().sort((a,b)=>Number(a.dnf)-Number(b.dnf)||(a.finish??Infinity)-(b.finish??Infinity)||total(b)-total(a)||a.slot-b.slot);
  sorted.forEach((p,i)=>p.rank=i+1)
 }
 function run(r,t){
  let changed=false;
  const until=min(r.steps+60,max(0,floor((t-r.startAt)/1000/dt)));
  for(let i=r.steps;i<until;i++)for(const p of r.players){
   if(p.dnf||p.finish)continue;
   const idle=!p.w||t-p.lastInput>1350;
   step(p.s,idle?{brake:true}:p.keys,dt);
   if(p.s.me.finish!==null){
    p.finish=round3(p.s.me.finish);changed=true;
    const board=records[r.track];
    board.push({plate:p.look.plate,time:p.finish,model:p.look.model});board.sort((a,b)=>a.time-b.time);if(board.length>10)board.pop();
    r.endAt=min(r.endAt,t+30000)
   }
  }
  r.steps=until;
  if(r.endAt&&t>=r.endAt)for(const p of r.players)if(!p.finish)p.dnf=true;
  order(r);tell(r,frame(r));
  if(r.players.every(p=>p.finish||p.dnf)){
   r.phase='results';r.done=t;changed=true
  }
  if(changed)announce(r)
 }
 function tick(){
  const t=now();
  for(const [w,c] of peers)if(t-c.last>(c.p?16000:6500)){detach(w);try{w.close(4002,'IDLE')}catch{}}
  for(const r of rooms.values()){
   if(t-r.born>3600000||r.phase==='results'&&t-r.done>180000){
    rooms.delete(r.code);for(const p of r.players)if(p.w){peers.delete(p.w);try{p.w.close(4004,'EXPIRED')}catch{}}
    continue
   }
   let changed=false;
   for(const p of r.players)if(!p.w&&!p.quit&&t-p.lost>rejoinMs){p.quit=true;p.token=null;p.dnf=!p.finish;changed=true}
   if(r.players.every(p=>p.quit)){rooms.delete(r.code);continue}
   if(changed){
    if(r.phase==='lobby'||r.mode===3)r.players=r.players.filter(p=>!p.quit);
    govern(r)
   }
   if(r.queueAt&&r.queueAt<=t&&r.phase==='lobby')begin(r);
   if(r.phase==='race')run(r,t)
  }
 }
 return {attach,detach,input,tick,stats:()=>({rooms:rooms.size,connections:peers.size})}
}
// Full race simulation shared by windows on the same device. No network.
const hub=createHub({capacity:16});
let ticker=0;
self.onconnect=({ports:[port]})=>{
 const peer={send(raw){port.postMessage(raw)},close(code,reason){port.postMessage({code,reason});port.close()}};
 if(!hub.attach(peer))return;
 port.onmessage=({data})=>hub.input(peer,data);
 port.onmessageerror=()=>hub.detach(peer);
 port.start();
 if(!ticker)ticker=setInterval(()=>{
  hub.tick();
  const {connections,rooms}=hub.stats();
  if(!connections&&!rooms){clearInterval(ticker);ticker=0}
 },50)
};
