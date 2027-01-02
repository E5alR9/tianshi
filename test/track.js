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
 ['REVUELTO','','LAMBORGHINI','AWD',370,2.5,86,'#ff570b',.361,.941,1.087,'烈焰橘',true],
 ['P1','','McLAREN','RWD',365,2.7,84,'#ffae01',.35,1.13,1.171,'日冕金',true],
 ['KAIRO','S6 TA','寬體計時賽車','RWD',339,2.95,96,'#39d7aa',.344,1.19,1.158,'孔雀綠'],
 ['BRUTE','GTX','長鼻肌肉轎跑','RWD',359,3.35,78,'#c84537',.374,1.16,.724,'硃砂紅'],
 ['ION','RX4','越野拉力鋼砲','AWD',298,2.42,100,'#f4af21',.341,.77,1.072,'番紅花黃'],
 ['CORSA','DUE','雙峰敞篷跑車','RWD',332,2.66,94,'#6badd3',.348,1.11,1.24,'瓷釉藍'],
 ['PULSE','LT','長尾耐力原型車','RWD',367,2.8,87,'#cddbc0',.36,.88,1.335,'月岩綠'],
 ['X5','G05','BMW · SUV（工程估算）','AWD',243,5.5,66,'#506c81',.37513594742560485,.82,.64,'原始深藍',true],
 ['M3','E30','BMW · E30（工程估算）','RWD',235,6.7,85,'#b91919',.30325,1.1,.87,'原始紅',true]
].map(([name,id,style,drive,speed,acc,grip,color,r,driftBias,pitch,paintName,replica=false],i)=>
 ({name,id,style,drive,speed,acc,grip,color,r,driftBias,pitch,paintName,replica,i,full:id?name+' '+id:name}));
Object.assign(carlist[25],{externalPBR:2,stockRimsOnly:true,fixedSourcePlate:true,sourceViewScale:.72,assetRevision:"x5-v7-28dcb531-4b34c7a5-f743e5ac",prototype:true});
Object.assign(carlist[26],{externalPBR:2,stockRimsOnly:true,fixedSourcePlate:false,sourceViewScale:.96,assetRevision:"e30-f-6a0d014c-e34c539b-4ebed5b3",prototype:true});
// Fictional in-game tank units, not OEM vehicle fuel specifications.
const NITRO_BASE_CAPACITY=Object.freeze([110,122,134,94,136,116,104,132,120,90,112,96,108,100,124,118,98,106,114,102,140,142,128,126,130,146,92]);
const NITRO_CAPACITY_UPGRADE=Object.freeze([1,1.15,1.30,1.45]);
function nitroUpgradeLevel(v){return Number.isInteger(v)&&v>=0&&v<NITRO_CAPACITY_UPGRADE.length?v:0}
function nitroCapacityUnits(id,level=0){return round((NITRO_BASE_CAPACITY[id]??100)*NITRO_CAPACITY_UPGRADE[nitroUpgradeLevel(level)])}
function nitroFraction(units,capacity){return units*100/(Number.isFinite(capacity)&&capacity>0?capacity:100)}
const raceTimes=Object.freeze(['dawn','day','sunset','night']),raceWeathers=Object.freeze(['clear','cloudy','rain','fog']);
function validRaceEnvironment(v){return !!v&&raceTimes.includes(v.time)&&raceWeathers.includes(v.weather)&&Number.isInteger(v.seed)&&v.seed>=0&&v.seed<=0xffffffff}
function randomRaceEnvironment(){
 const a=new Uint32Array(3);if(globalThis.crypto?.getRandomValues)globalThis.crypto.getRandomValues(a);else for(let i=0;i<3;i++)a[i]=Math.floor(Math.random()*4294967296);
 return {time:raceTimes[a[0]%4],weather:raceWeathers[a[1]%4],seed:a[2]}
}
function raceEnvironmentOf(s){const e=s?.raceEnvironment;return validRaceEnvironment(e)?{time:e.time,weather:e.weather,seed:e.seed}: {time:s?.track?.index===1?'night':'sunset',weather:'clear',seed:0}}
function raceEnvironmentLabel(s){const e=raceEnvironmentOf(s);return ['黎明','白天','黃昏','夜晚'][raceTimes.indexOf(e.time)]+' / '+['晴朗','陰天','下雨','濃霧'][raceWeathers.indexOf(e.weather)]}
function raceVisualProfile(s){
 const e=raceEnvironmentOf(s),legacy=!validRaceEnvironment(s?.raceEnvironment),key=(legacy?'legacy:':'')+e.time+':'+e.weather+':'+e.seed;
 if(s?._raceVisual?.key===key)return s._raceVisual;
 const byTime={
  dawn:{low:[.94,.62,.46],high:[.21,.35,.57],sun:[-.67,.24,-.70],ambient:.50,exposure:.91,night:.13},
  day:{low:[.65,.81,.94],high:[.15,.43,.79],sun:[.33,.83,.45],ambient:.98,exposure:1.21,night:0},
  sunset:{low:[.95,.50,.32],high:[.18,.22,.40],sun:[.327,.282,.902],ambient:.62,exposure:1,night:0},
  night:{low:[.135,.20,.32],high:[.018,.036,.085],sun:[.55,.52,-.65],ambient:.14,exposure:.67,night:1}
 },byWeather={
  clear:{cloud:.20,haze:.025,ambient:1,exposure:1,rain:0},
  cloudy:{cloud:.79,haze:.19,ambient:.70,exposure:.84,rain:0},
  rain:{cloud:.96,haze:.47,ambient:.58,exposure:.70,rain:1},
  fog:{cloud:.72,haze:.92,ambient:.73,exposure:.88,rain:0}
 },t=byTime[e.time],w=byWeather[e.weather],sun=t.sun.slice(),a=((e.seed>>>8&1023)/1023-.5)*.46,c=cos(a),b=sin(a),length=hypot(...sun);
 const low=t.low.map((v,i)=>mix(v,[.66,.71,.76][i]*(e.time==='night'?.39:1),w.haze*.62)),high=t.high.map((v,i)=>mix(v,[.44,.49,.56][i]*(e.time==='night'?.38:1),w.cloud*.35+w.haze*.22));
 const out={key,legacy,time:e.time,weather:e.weather,seed:e.seed,low,high,sun:legacy?[.327,.282,.902].map(x=>x/hypot(.327,.282,.902)):[(sun[0]*c-sun[2]*b)/length,sun[1]/length,(sun[0]*b+sun[2]*c)/length],ambient:t.ambient*w.ambient,exposure:t.exposure*w.exposure,night:t.night,cloud:w.cloud,haze:w.haze,rain:w.rain};
 if(s)s._raceVisual=out;return out
}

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
// Add immediately after the existing `const tracks=[...];` block.
// Separate local free-drive option: never enter persistent tracks[]/online IDs.
const speedTrialTrack=(()=>{
 const straight=4000,arc=1100,L=2*(straight+arc);
 const yaw=d=>d<straight?0:d<straight+arc?PI*(d-straight)/arc:d<2*straight+arc?PI:PI+PI*(d-2*straight-arc)/arc;
 const t=course(0,'極速試驗場',L,18,a=>yaw(a/TAU*L)-a,()=>0,'晴朗・4 km 直線');
 t.rigidRouteIndex=3;t.speedTrial=true;t.items=[];
 return t;
})();

// Distinct fictional engineering alignments; metres, not a rescale of legacy circuits.
// Each waypoint is [east,north,minimum curve radius]. Symmetric curvature ramps
// give G2 continuous tangents at every straight/curve interface.
const longRouteDesigns=[
 {name:'潮岬海岸線',weather:'海岸公路 · 港灣、海岬、橋隧',theme:0,width:9.5,
  nodes:[[-2100,-1100,250], [250,-1100,450],[1200,-850,300],[1850,-300,190],[1700,250,160],[2350,760,260],[2450,1500,220],[1350,2000,380],[150,1850,300],[-1000,2150,280],[-2250,1500,300],[-2600,300,400]],
  height:[[0,18],[.16,24],[.28,86],[.39,31],[.50,52],[.66,120],[.78,55],[.91,15],[1,18]],
  sectors:[[0,.16,'harbor'],[.16,.28,'coast'],[.28,.36,'tunnel'],[.36,.44,'bridge'],[.44,.66,'coast'],[.66,.76,'ridge'],[.76,.91,'village'],[.91,1,'harbor']]},
 {name:'霓虹環城高速',weather:'都市高速 · 高架、地下、河岸',theme:1,width:11,
  nodes:[[-2600,-1000,350],[1800,-1000,350],[2350,-450,240],[2350,800,160],[1850,1350,160],[800,1350,260],[300,2100,260],[-900,2100,380],[-1300,1400,220],[-2500,1400,240],[-2850,650,380]],
  height:[[0,9],[.18,13],[.31,32],[.45,8],[.54,-3],[.65,11],[.78,26],[.90,9],[1,9]],
  sectors:[[0,.15,'city'],[.15,.32,'viaduct'],[.32,.46,'city'],[.46,.57,'tunnel'],[.57,.73,'river'],[.73,.86,'viaduct'],[.86,1,'city']]},
 {name:'雲嶺盤山環線',weather:'山區道路 · 髮夾、山谷、隘口',theme:2,width:8.5,
  nodes:[[-2000,-1000,170],[200,-1000,300],[1100,-850,200],[1850,-200,120],[1800,450,100],[1120,800,90],[850,1550,80],[1700,2000,130],[1100,2600,170],[-200,2700,240],[-1300,2050,150],[-2130,1820,90],[-1190,1360,80],[-2500,700,130],[-2500,-200,200]],
  height:[[0,44],[.16,70],[.28,145],[.40,220],[.52,290],[.64,215],[.78,130],[.90,53],[1,44]],
  sectors:[[0,.14,'village'],[.14,.29,'forest'],[.29,.47,'ridge'],[.47,.57,'tunnel'],[.57,.68,'bridge'],[.68,.87,'forest'],[.87,1,'village']]}
];
function engineeringRoute(design,id){
 const {nodes,width,height,sectors,theme}=design,n=nodes.length,unit=(a,b)=>{const x=b[0]-a[0],z=b[1]-a[1],l=hypot(x,z);return [x/l,z/l]},cross=(a,b)=>a[0]*b[1]-a[1]*b[0],dot=(a,b)=>a[0]*b[0]+a[1]*b[1];
 const corners=nodes.map((p,i)=>{
  const A=unit(nodes[mod(i-1,n)],p),B=unit(p,nodes[(i+1)%n]),turn=atan2(cross(A,B),dot(A,B)),sg=Math.sign(turn),theta=abs(turn),R=p[2],ramp=min(65,R*theta*.30),len=R*theta+ramp,step=.25,K=Math.ceil(len/step),ds=len/K;
  // Integrate smooth cosine curvature ramps, then a constant-radius arc.
  const integrated=s=>s<=ramp?(s/2-ramp/(2*PI)*sin(PI*s/ramp)):s>=len-ramp?(R*theta-(len-s)/2+ramp/(2*PI)*sin(PI*(len-s)/ramp)):s-ramp/2;
  const yaw=s=>sg*integrated(s)/R,curve=[[0,0,0]];let x=0,z=0;
  for(let j=0;j<K;j++){const h=yaw((j+.5)*ds);x+=cos(h)*ds;z+=sin(h)*ds;curve.push([x,z,yaw((j+1)*ds)])}
  const trim=x/(1+cos(turn)),entry=[p[0]-A[0]*trim,p[1]-A[1]*trim],exit=[p[0]+B[0]*trim,p[1]+B[1]*trim];
  if(!(trim>0))throw Error('invalid corner '+id+'/'+i);
  return {A,B,entry,exit,trim,len,curve,ds,k:sg/R,yaw}
 });
 const raw=[],segments=[];let total=0;
 function add(x,z,h,d){raw.push({x,z,h,d});}
 // Begin at exit of vertex 0; outgoing road is a long, true straight.
 for(let i=0;i<n;i++){
  const a=corners[i],b=corners[(i+1)%n],D=hypot(b.entry[0]-a.exit[0],b.entry[1]-a.exit[1]),heading=atan2(a.B[0],a.B[1]);
  const edge=hypot(nodes[(i+1)%n][0]-nodes[i][0],nodes[(i+1)%n][1]-nodes[i][1]);
  if(edge-a.trim-b.trim<20)throw Error('overlapping waypoints '+id+'/'+i);
  add(...a.exit,heading,total);segments.push({kind:'straight',start:total,end:total+D});
  total+=D;segments.push({kind:'curve',start:total,end:total+b.len,radius:nodes[(i+1)%n][2]});
  for(let j=0;j<b.curve.length;j++){const [x,z,h]=b.curve[j];add(b.entry[0]+b.A[0]*x-b.A[1]*z,b.entry[1]+b.A[1]*x+b.A[0]*z,heading-h,total+j*b.ds)}
  total+=b.len;
 }
 // Exact closed arc-length contract: correct at most 2 metres over 10+ km
 // solely to meet engine 4m samples, not a legacy track scale-up.
 const L=4*Math.round(total/4),N=L/4,scale=L/total;
 const elev=f=>{let j=height.findIndex(v=>v[0]>f);if(j<0)j=height.length-1;const a=height[j-1],b=height[j],q=(f-a[0])/(b[0]-a[0]);return mix(a[1],b[1],.5-.5*cos(PI*q))};
 let cursor=0,pts=[];
 for(let i=0;i<N;i++){
  const d=i*4/scale;while(cursor+1<raw.length-1&&raw[cursor+1].d<=d)cursor++;
  const a=raw[cursor],b=raw[cursor+1],f=(d-a.d)/(b.d-a.d||1),h=a.h+ang(b.h-a.h)*f;
  pts.push({x:(mix(a.x,b.x,f)-raw[0].x)*scale,z:(mix(a.z,b.z,f)-raw[0].z)*scale,y:elev(i/N),h,c:cos(h),s:sin(h),i})
 }
 const xmin=min(...pts.map(p=>p.x)),xmax=max(...pts.map(p=>p.x)),zmin=min(...pts.map(p=>p.z)),zmax=max(...pts.map(p=>p.z)),m=min(232/(xmax-xmin),170/(zmax-zmin));
 for(let i=0;i<N;i++){const p=pts[i],a=pts[mod(i-1,N)],b=pts[(i+1)%N];p.k=ang(b.h-a.h)/8;p.g=(b.y-a.y)/8;p.mx=130+(p.x-(xmin+xmax)*.5)*m;p.mz=100-(p.z-(zmin+zmax)*.5)*m}
 const view=(d,x=0,dy=0)=>{const v=mod(d,L)/4,p=pts[floor(v)],q=pts[(floor(v)+1)%N],f=v%1,h=p.h+ang(q.h-p.h)*f,c=cos(h),s=sin(h);return {x:mix(p.x,q.x,f)+c*x,z:mix(p.z,q.z,f)-s*x,y:mix(p.y,q.y,f)+dy,c,s,h,g:mix(p.g,q.g,f),k:mix(p.k,q.k,f),mx:mix(p.mx,q.mx,f),mz:mix(p.mz,q.mz,f)}};
 const sector=d=>sectors.find(v=>mod(d,L)/L>=v[0]&&mod(d,L)/L<v[1])?.[2]||sectors[0][2],items=[];
 // Genuine straight sections only: ramps do not occupy turns, bridge or tunnel.
 for(const seg of segments){if(seg.kind!=='straight'||seg.end-seg.start<300)continue;
  const mid=round((seg.start*.62+seg.end*.38)*scale/4)*4,type=sector(mid);
  if(mid<120||type==='tunnel')continue;
  items.push({d:mid,x:0,typ:'pad'});
  if(seg.end-seg.start>560){const d=round((seg.start*.30+seg.end*.70)*scale/4)*4;if(!['tunnel','bridge','viaduct'].includes(sector(d))&&abs(view(d).g)<.025)items.push({d,x:4.0,typ:'ramp'})}
  const d=mid+64;items.push({d,x:-3.5,typ:'cell'})
 }
 return {name:design.name,index:theme,rigidRouteIndex:id,longRoute:true,L,width,weather:design.weather,N,pts,view,items,sector,segments:segments.map(s=>({...s,start:s.start*scale,end:s.end*scale})),bounds:[xmin,xmax,zmin,zmax]};
}
const longRoutes=longRouteDesigns.map((d,i)=>engineeringRoute(d,4+i));

// Original open coast-to-highland alignment. Two separate towns, no closure.
// Race ends before the terminal runoff; the physical road itself never wraps.
function openSprint(){
 const nodes=[[0,0,0],[0,1250,300],[520,1900,220],[1410,2100,180],[2200,2700,260],[2100,3650,220],[2750,4400,170],[3620,4610,200],[4200,5300,180],[4320,6080,230],[5050,6750,250],[5050,8550,0]];
 const height=[[0,18],[.12,26],[.26,74],[.36,42],[.46,89],[.58,133],[.68,178],[.79,146],[.88,98],[1,96]];
 const sectors=[[0,.12,'harbor'],[.12,.22,'coast'],[.22,.30,'tunnel'],[.30,.37,'bridge'],[.37,.48,'village'],[.48,.62,'forest'],[.62,.78,'ridge'],[.78,.89,'forest'],[.89,1,'village']];
 const n=nodes.length,unit=(a,b)=>{const x=b[0]-a[0],z=b[1]-a[1],l=hypot(x,z);return [x/l,z/l]},cross=(a,b)=>a[0]*b[1]-a[1]*b[0],dot=(a,b)=>a[0]*b[0]+a[1]*b[1];
 const corners=nodes.map((p,i)=>{
  if(i===0)return {entry:p.slice(0,2),exit:p.slice(0,2),trim:0,B:unit(p,nodes[1])};
  if(i===n-1)return {entry:p.slice(0,2),exit:p.slice(0,2),trim:0};
  const A=unit(nodes[i-1],p),B=unit(p,nodes[i+1]),turn=atan2(cross(A,B),dot(A,B)),sg=Math.sign(turn),theta=abs(turn),R=p[2],ramp=min(65,R*theta*.30),len=R*theta+ramp,K=Math.ceil(len/.25),ds=len/K;
  const integrated=s=>s<=ramp?(s/2-ramp/(2*PI)*sin(PI*s/ramp)):s>=len-ramp?(R*theta-(len-s)/2+ramp/(2*PI)*sin(PI*(len-s)/ramp)):s-ramp/2;
  const yaw=s=>sg*integrated(s)/R,curve=[[0,0,0]];let x=0,z=0;
  for(let j=0;j<K;j++){const h=yaw((j+.5)*ds);x+=cos(h)*ds;z+=sin(h)*ds;curve.push([x,z,yaw((j+1)*ds)])}
  const trim=x/(1+cos(turn)),entry=[p[0]-A[0]*trim,p[1]-A[1]*trim],exit=[p[0]+B[0]*trim,p[1]+B[1]*trim];
  return {A,B,entry,exit,trim,len,curve,ds};
 });
 const raw=[],segments=[];let total=0;const add=(x,z,h,d)=>raw.push({x,z,h,d});
 for(let i=0;i<n-1;i++){
  const a=corners[i],b=corners[i+1],D=hypot(b.entry[0]-a.exit[0],b.entry[1]-a.exit[1]),heading=atan2(a.B[0],a.B[1]);
  if(hypot(nodes[i+1][0]-nodes[i][0],nodes[i+1][1]-nodes[i][1])-a.trim-b.trim<40)throw Error('sprint corner overlap '+i);
  add(...a.exit,heading,total);segments.push({kind:'straight',start:total,end:total+D});total+=D;add(...b.entry,heading,total);
  if(i+1<n-1){segments.push({kind:'curve',start:total,end:total+b.len,radius:nodes[i+1][2]});for(let j=0;j<b.curve.length;j++){const [x,z,h]=b.curve[j];add(b.entry[0]+b.A[0]*x-b.A[1]*z,b.entry[1]+b.A[1]*x+b.A[0]*z,heading-h,total+j*b.ds)}total+=b.len}
 }
 const L=4*Math.round(total/4),N=L/4,scale=L/total,finishDistance=L-960,width=9.5,pts=[];let cursor=0;
 const elev=f=>{let j=height.findIndex(v=>v[0]>f);if(j<0)j=height.length-1;const a=height[j-1],b=height[j],q=limit((f-a[0])/(b[0]-a[0]),0,1);return mix(a[1],b[1],.5-.5*cos(PI*q))};
 for(let i=0;i<=N;i++){const d=i*4/scale;while(cursor+1<raw.length-1&&raw[cursor+1].d<=d)cursor++;const a=raw[cursor],b=raw[cursor+1],f=limit((d-a.d)/(b.d-a.d||1),0,1),h=a.h+ang(b.h-a.h)*f;pts.push({x:mix(a.x,b.x,f)*scale,z:mix(a.z,b.z,f)*scale,y:elev(i/N),h,c:cos(h),s:sin(h),i})}
 const xmin=min(...pts.map(p=>p.x)),xmax=max(...pts.map(p=>p.x)),zmin=min(...pts.map(p=>p.z)),zmax=max(...pts.map(p=>p.z)),m=min(232/(xmax-xmin),170/(zmax-zmin));
 for(let i=0;i<=N;i++){const p=pts[i],a=pts[max(0,i-1)],b=pts[min(N,i+1)],span=i===0||i===N?4:8;p.k=ang(b.h-a.h)/span;p.g=(b.y-a.y)/span;p.mx=130+(p.x-(xmin+xmax)*.5)*m;p.mz=100-(p.z-(zmin+zmax)*.5)*m}
 const view=(d,x=0,dy=0)=>{const v=limit(d,0,L)/4,i=min(N-1,floor(v)),p=pts[i],q=pts[i+1],f=v-i,h=p.h+ang(q.h-p.h)*f,c=cos(h),s=sin(h);return {x:mix(p.x,q.x,f)+c*x,z:mix(p.z,q.z,f)-s*x,y:mix(p.y,q.y,f)+dy,c,s,h,g:mix(p.g,q.g,f),k:mix(p.k,q.k,f),mx:mix(p.mx,q.mx,f),mz:mix(p.mz,q.mz,f)}};
 const sector=d=>{const f=limit(d/L,0,.999999);return sectors.find(v=>f>=v[0]&&f<v[1])?.[2]||'village'},items=[];
 // No ramps on the point-to-point pilot: preserve coherent bridge, tunnel and runoff.
 for(const seg of segments){if(seg.kind!=='straight'||seg.end-seg.start<250)continue;const d=round((seg.start*.45+seg.end*.55)*scale/4)*4;if(d>150&&d<finishDistance-350&&!['tunnel','bridge'].includes(sector(d))){items.push({d,x:0,typ:'pad'},{d:d+50,x:-3.5,typ:'cell'})}}
 return {name:'海港・山城縱走',weather:'單程競速・海港至山城',index:0,rigidRouteIndex:7,longRoute:true,sprint:true,finishDistance,L,N,width,pts,view,items,sector,segments:segments.map(s=>({...s,start:s.start*scale,end:s.end*scale})),bounds:[xmin,xmax,zmin,zmax]};
}
const sprintRoutes=[openSprint()];


function trackIcon(t){
 return '<svg viewBox="0 0 260 200" fill="none" stroke-linejoin="round"><path d="M'+t.pts.filter((v,i)=>i%5===0).map(p=>p.mx.toFixed(1)+' '+p.mz.toFixed(1)).join('L')+(t.sprint?'':'Z')+'" stroke="#ffd536" stroke-width="11"/><circle cx="'+t.pts[0].mx+'" cy="'+t.pts[0].mz+'" r="13" fill="#fff" stroke="#161823" stroke-width="5"/>'+(t.sprint?'<circle cx="'+t.view(t.finishDistance).mx+'" cy="'+t.view(t.finishDistance).mz+'" r="11" fill="#ff7959" stroke="#161823" stroke-width="4"/>':'')+'</svg>'
}
function rnd(n){let a=sin(n*133.711+.17)*93325.6;return a-floor(a)}
// Keep the same four rivals for a whole cup and its start-line captures.
function raceGrid(car){
 // The original cars' compatibility films already contain their V4 opponents.
 const size=car.i<20?20:car.i<25?25:car.i<26?26:carlist.length;
 return [0,1,2,4,7].map(offset=>mod(car.i+offset,size))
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
function livery(model,paint,plate,upgrade=0){
 const out={v:1,model:model.i,paint:typeof paint==='string'&&/^#[0-9a-f]{6}$/i.test(paint)?paint.toUpperCase():model.color.toUpperCase(),plate:cleanPlate(plate)||('TS-'+pad(model.i+1))};
 if(nitroUpgradeLevel(upgrade))out.nitroUpgrade=nitroUpgradeLevel(upgrade);return out
}
// Formal offline races draw distinct models and independently assigned skill
// from the full roster once. Lineups are serializable, reproducible on retry,
// and deliberately separate from the old fixed-film/testing grid.
const AI_TIER_LABELS=Object.freeze(['新手','業餘','熟練','高手','大師']);
const AI_PAINTS=Object.freeze(['#D9DEE4','#252C35','#B92631','#2768A4','#245D4B','#CDA44A','#A5ABB3','#F0F0EA','#764D91','#CF6B22','#5D7186','#8B9A35']);
function shuffledRacePool(list,rng=Math.random){const a=list.slice();for(let i=a.length-1;i>0;i--){const j=Math.min(i,Math.max(0,floor(rng()*(i+1))));[a[i],a[j]]=[a[j],a[i]]}return a}
const OFFLINE_AI_OPPONENTS=12;
function randomRaceLineup(car,localLook=null,rng=Math.random,opponents=4,forcedSkill=null){
 const first=livery(car,localLook?.paint,localLook?.plate,localLook?.nitroUpgrade),used=new Set([first.plate]);
 const count=opponents===OFFLINE_AI_OPPONENTS?OFFLINE_AI_OPPONENTS:4;
 const ids=shuffledRacePool(carlist.filter(c=>c.i!==car.i).map(c=>c.i),rng).slice(0,count),skills=[];
 while(skills.length<ids.length)skills.push(...shuffledRacePool([0,1,2,3,4],rng));
 const colors=shuffledRacePool(AI_PAINTS,rng);
 return [{...first,skill:null},...ids.map((id,i)=>{
  const abc='ABCDEFGHJKLMNPQRSTUVWXYZ',pick=()=>abc[Math.min(abc.length-1,floor(rng()*abc.length))];
  let plate;for(let attempt=0;attempt<12;attempt++){plate=pick()+pick()+'-'+String(Math.min(9999,floor(rng()*10000))).padStart(4,'0');if(!used.has(plate))break}
  if(used.has(plate)){let n=i+1;do{plate='AI-'+String(n++).padStart(4,'0')}while(used.has(plate))}used.add(plate);
  return {...livery(carlist[id],colors[i],plate),skill:Number.isInteger(forcedSkill)&&forcedSkill>=0&&forcedSkill<=4?forcedSkill:skills[i]}
 })]
}
function validRaceLineup(lineup,car,roster=null){
 if(!Array.isArray(lineup)||![5,OFFLINE_AI_OPPONENTS+1].includes(lineup.length)||lineup[0]?.model!==car.i||new Set(lineup.map(v=>v?.model)).size!==lineup.length||new Set(lineup.map(v=>v?.plate)).size!==lineup.length)return null;
 if(roster&&lineup.some((v,i)=>v?.model!==roster[i]))return null;
 const tiers=new Set();for(let i=0;i<lineup.length;i++){const v=lineup[i];if(!v||v.v!==1||!Number.isInteger(v.model)||!carlist[v.model]||typeof v.paint!=='string'||!/^#[0-9a-f]{6}$/i.test(v.paint)||cleanPlate(v.plate)!==v.plate)return null;if(i){if(!Number.isInteger(v.skill)||v.skill<0||v.skill>4||(lineup.length===5&&tiers.has(v.skill)))return null;tiers.add(v.skill)}else if(v.skill!==null)return null}
 return lineup.map((v,i)=>({...livery(carlist[v.model],v.paint,v.plate,i===0?v.nitroUpgrade:0),skill:v.skill}))
}
const LAP_OPTIONS=Object.freeze([1,2,3,5,10]);
function validLapCount(value){return LAP_OPTIONS.includes(value)?value:1}
function targetLaps(track,mode,value){return mode===0||mode===2?track.sprint||track.speedTrial?1:validLapCount(value):1}
function newRace(car,track,mode,level,roster=undefined,localLook=null,lineup=null,lapsTarget=1){
 const solo=mode===1||mode===3,mixed=solo?null:validRaceLineup(lineup,car,roster)||(!roster?randomRaceLineup(car,localLook):null);
 const list=solo?[car]:(mixed?mixed.map(v=>v.model):roster||raceGrid(car)).map(id=>carlist[id]);
 const cars=list.map((model,i)=>({model,i,d:i?8+floor((i-1)/2)*8:0,x:i?(i%2?-3.5:3.5):0,v:0,ramp:0,spin:0,rack:0,load:0,pitch:0,steering:0,sliding:0,heave:0,damper:0,lateral:0,gear:1,rpm:.13,shift:0,braking:false,slip:0,y:0,climb:0,air:0,draft:0,hit:0,turbo:0,nitroTier:0,burst:0,finish:null,lap:0,checkpoint:0,raceDistance:i?8+floor((i-1)/2)*8:0,last:-1,drift:0,lean:0}));
 const usedPlates=new Set();
 for(const c of cars){
  const appearance=mixed?mixed[c.i]:c.i?null:localLook;
  c.livery=livery(c.model,appearance?.paint,appearance?.plate,c.i?0:(localLook?.nitroUpgrade??appearance?.nitroUpgrade));c.nitroCapacity=nitroCapacityUnits(c.model.i,c.livery.nitroUpgrade);if(c.i)c.aiNitro=.66;
  if(c.i&&usedPlates.has(c.livery.plate)){let n=c.i;do{c.livery.plate='AI-'+pad(n++)}while(usedPlates.has(c.livery.plate))}usedPlates.add(c.livery.plate);
  if(mixed&&c.i){c.aiSkill=appearance.skill;c.aiSkillLabel=AI_TIER_LABELS[c.aiSkill];c.aiNitro=.66}
 }
 return {track,cars,me:cars[0],mode,lapsTarget:targetLaps(track,mode,lapsTarget),level:mixed?1:level,mixedAI:!!mixed,raceLineup:mixed,elapsed:0,count:mode===3?0:3,km:0,laps:0,combo:0,points:0,streak:0,steerX:0,followX:0,followH:0,followGrade:track.view(0).g,zoom:0,pitch:0,nitro:.66,nitroCapacity:cars[0].nitroCapacity,shake:0,fly:0,top:0,drift:0,pass:0,air:0,cam:0,timer:0,msg:'',sparks:[],jumps:0,rank:list.length,over:false,elapsedFinish:0}
}
function isTunnel(t,d){
 if(t.speedTrial||t.field)return false;
 if(t.longRoute)return t.sector(d)==='tunnel';
 const f=mod(d/t.L,1);return (f>.318&&f<.396)||(t.index===1&&f>.695&&f<.766)
}
// Additive nitro stages: absent/invalid tier on a held legacy request means stage 1.
const NITRO_BOOST_SCALE=Object.freeze([0,1,1.4,1.9]),NITRO_DRAIN_SCALE=Object.freeze([0,1,1.65,2.5]);
function validNitroTier(value){return Number.isInteger(value)&&value>=1&&value<=3?value:1}
function requestedNitroTier(keys){return keys?.nitro?validNitroTier(keys.nitroTier):0}
function createNitroGesture(){return {down:false,tier:0,chain:0,pressedAt:0,releasedAt:-Infinity}}
// One aggregate press edge per tap. Holding (including key repeats or another
// finger/key while held) cannot advance stages; a long hold or pause starts over.
function updateNitroGesture(g,down,at,ready=true,wanted=3){
 if(!ready){g.chain=0;if(g.down)g.tier=1}
 if(!down){
  if(g.down){const held=at-g.pressedAt;g.chain=ready&&held>=25&&held<=350?g.tier:0;g.releasedAt=at}
  g.down=false;g.tier=0;return 0
 }
 if(!g.down){const gap=at-g.releasedAt;g.tier=ready&&gap>=10&&gap<=420?Math.min(3,g.chain+1):1;g.tier=Math.min(g.tier,validNitroTier(wanted));g.down=true;g.pressedAt=at}
 else g.tier=Math.min(g.tier,validNitroTier(wanted));
 return g.tier
}
function nitroVisual(car){return validNitroTier(car?.nitroTier)}
const NITRO_COLORS=Object.freeze([null,{glow:'19,136,255',jet:'24,111,255',core:'113,239,255',lines:'126,223,255'},{glow:'255,174,18',jet:'255,202,39',core:'255,247,144',lines:'255,218,90'},{glow:'142,48,255',jet:'194,66,255',core:'245,190,255',lines:'213,140,255'}]);
function nitroColors(car){return NITRO_COLORS[nitroVisual(car)]}
const gearTop=[0,.202,.333,.472,.614,.778,.937,1.203];
const rampLength=12,rampHeight=1.75,rampGrade=(rampHeight-.04)/rampLength,gravity=9.81;
// Average the front and rear contact patches at the foot of the wedge. At the
// lip the rear axle still supports the car, so continue its tangent into flight.
function rampContact(track,d,x){
 if(!track.sprint&&!track.speedTrial)d=mod(d,track.L);
 for(const it of track.items){
  if(it.typ!=='ramp')continue;
  const run=d-(it.d-16),side=limit((3.40-abs(it.x-x))/.80,0,1);
  if(run<=-1.4||run>rampLength||side===0)continue;
  const front=max(0,run+1.4),rear=max(0,run-1.4);
  return {height:side*((front+rear)*.5*rampGrade+.04*limit(front/2.8,0,1)),
   grade:side*rampGrade*(run<1.4?.5:1)}
 }
 return {height:0,grade:0}
}
function advanceChassis(c,t,prev,start,dt){
 const road=t.view(c.d,c.x),ds=c.d-prev,speed=ds/dt;
 const contact=rampContact(t,c.d,c.x);
 const oldHeight=c.ramp,lip=oldHeight>0&&contact.height===0;
 const roadAccel=(road.g-start.g)*speed/dt;
 const previousAir=c.air>0;
 const crest=!oldHeight&&!contact.height&&roadAccel < -gravity-.35;
 let impact=0,airTime=0;
 if(!previousAir&&(lip||crest)){
  c.climb=speed*start.g+(lip?min(rampGrade*speed,oldHeight/1.5*speed):0);
  c.y=oldHeight;c.air=Number.EPSILON
 }
 if(c.air>0){
  c.y+=start.y-road.y+c.climb*dt-.5*gravity*dt*dt;
  c.climb-=gravity*dt;c.air+=dt;
  if(c.y<=contact.height&&c.climb<=speed*(road.g+contact.grade)){
   impact=max(0,speed*(road.g+contact.grade)-c.climb);
   airTime=c.air;c.y=c.climb=c.air=0
  }
 }
 c.ramp=c.air?0:contact.height;
 const grade=c.air?atan2(c.climb,max(1,speed))-Math.atan(road.g):Math.atan(contact.grade);
 // Follow the trajectory gradually in flight. Attitude settles onto the tyre
 // plane at contact; the sprung mass takes the remaining impulse.
 c.pitch=mix(c.pitch,limit(grade,-.29,.29),1-exp(-dt*(c.air?3.4:20)));
 const target=c.air?.026:limit(-roadAccel*.0019,-.055,.036);
 c.damper=limit(c.damper-min(2.3,impact*.21),-2.4,1.6);
 c.damper+=((target-c.heave)*211-c.damper*(c.damper<0?13:16))*dt;
 c.heave=limit(c.heave+c.damper*dt,-.105,.072);
 const dx=road.x-start.x,dz=road.z-start.z;
 const path=hypot(dx,dz,road.y-start.y+c.ramp-oldHeight);
 const travelYaw=atan2(dx,dz);
 const rolling=c.air||previousAir?c.v*dt:path*cos(ang(travelYaw-road.h)-c.slip);
 c.spin+=rolling/c.model.r;
 return {impact,airTime,launched:!previousAir&&lip}
}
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
 const lapsTarget=targetLaps(t,sim.mode,sim.lapsTarget),raceLength=t.sprint?t.finishDistance:t.L;
 const multi=!sim.online&&!t.sprint&&!t.speedTrial&&lapsTarget>1,physicalGap=(a,b)=>multi?mod(a-b+t.L/2,t.L)-t.L/2:a-b;
 const nextItemGap=(d,item)=>!sim.online&&!t.sprint&&!t.speedTrial?mod(item-d,t.L):item-d;
 for(let car of cars){
  // In the isolated classic post-race clone, every driver keeps circulating.
  // Recorded finish timestamps remain immutable; the player is now AI-driven.
  const c=car,m=c.model,i=c.i,own=i===0&&!sim.rundown,grip=m.grip*.01;
  const start=t.view(c.d,c.x);
  let p=t.view(c.d+10),ahead=t.view(c.d+33),next=t.view(c.d+64),bend=.64*p.k+.36*ahead.k,k=abs(bend);
  const input=limit((+!!keys.right)-(+!!keys.left)+(keys.axis||0),-1,1);
  c.steering=mix(c.steering,input,1-exp(-dt*(input===0?13.2:7.1+grip*2.7)));
  let steer=c.steering,brake=own&&keys.brake,going=c.v>14;
  const throttle=!own||!sim.manual||keys.throttle||keys.nitro;
  c.braking=!!brake;
  const vBefore=c.v;
  c.crashCool=max(0,(c.crashCool||0)-dt);
  let sliding=own&&keys.drift&&(going||c.v>9&&c.sliding>.18)&&!c.air&&!brake&&abs(steer)>.1;
  // Model a stronger front bite only for deliberate steering in a sharp drift.
  // No new heading/position setter; the existing lateral-velocity model remains.
  const sharp=sliding?limit((abs(steer)-.25)/.75,0,1)*limit((k-.002)/.009,0,1)*limit((60-c.v)/30,0,1):0;
  const classicBeta=abs(atan2(c.lateral,max(14,c.v))-c.slip);
  const measuredSlide=sliding&&classicBeta>=.12&&classicBeta<=.94;
  // Keep ignition and depletion scoped to one continuous intentional press.
  if(own){if(!keys.nitro){sim.nitroEmpty=false;sim.nitroIgnited=false;}else if(sim.nitro<=.003)sim.nitroEmpty=true;}
  let gas=own&&keys.nitro&&!sim.nitroEmpty&&!keys.drift&&!brake&&sim.nitro>(sim.nitroIgnited?.003:.065)&&!c.finish;
  let top=m.speed/3.6,individual=!own&&sim.mixedAI&&Number.isInteger(c.aiSkill),skill=individual?[.74,.81,.88,.95,1][c.aiSkill]:[.859,.975,1.115][sim.level],goal=top;
  c.burst=max(0,c.burst-dt);c.hit=max(0,c.hit-dt);
  if(individual){
   // Classic compatibility: individual chosen speed/pedal, never rival or
   // player's location based power. The same nominal vehicle speed applies.
   const turn=Math.max(k,abs(next.k)*.81),lane=limit((i%2?1:-1)*2.35+limit(ahead.k*300,-2,2),-t.width+2,t.width-2);
   let target=lane;
   for(const v of cars)if(v!==c&&physicalGap(v.d,c.d)>0&&physicalGap(v.d,c.d)<Math.max(18,c.v*.56)&&abs(v.x-target)<2.8)target=limit(target+(v.x>0?-3.6:3.6),-t.width+2,t.width-2);
   steer=limit((target-c.x)*(.18+c.aiSkill*.015),-1,1);
   const traffic=cars.some(v=>v!==c&&physicalGap(v.d,c.d)>0&&physicalGap(v.d,c.d)<Math.max(20,c.v*.62)&&abs(v.x-c.x)<2.9);
   gas=c.aiSkill>=2&&!traffic&&turn<.0017&&abs(steer)<.22&&c.v>26&&(c.aiNitro??.66)>(c.firing?.015:.13)&&c.v<top+20;
   c.aiNitro=limit((c.aiNitro??.66)+nitroFraction((gas?-.272:.011)*dt,c.nitroCapacity??nitroCapacityUnits(m.i)),0,1);
   goal=top*skill*(1-min(.35,turn*28));
   if(traffic){let nextCar=cars.filter(v=>v!==c&&physicalGap(v.d,c.d)>0&&physicalGap(v.d,c.d)<Math.max(20,c.v*.62)&&abs(v.x-c.x)<2.9).sort((a,b)=>physicalGap(a.d,c.d)-physicalGap(b.d,c.d))[0];goal=min(goal,nextCar.v+max(0,(physicalGap(nextCar.d,c.d)-6)*.4))}
  }else if(!own){
   const phase=sim.elapsed*.57+i*4.8;
   let target=(i%2?1:-1)*3.24+sin(phase)*2.1+limit(ahead.k*360,-2.7,2.7);
   if(i>2)target=sin(phase+1)*4.9;
   let item=t.items.find(r=>nextItemGap(c.d,r.d)>0&&nextItemGap(c.d,r.d)<81);
   if(item&&((i+floor(item.d/147))%3===0))target=item.x;
   for(let v of cars){
    if(v===c||physicalGap(v.d,c.d)<0||physicalGap(v.d,c.d)>17)continue;
    if(abs(v.x-target)<2.65)target+=v.x>0?-3.6:3.6
   }
   steer=limit((limit(target,-6.8,6.8)-c.x)*.24,-1,1);
   gas=sin(phase*1.6)>.87&&c.v>44&&(c.aiNitro??.66)>.015;c.aiNitro=limit((c.aiNitro??.66)+nitroFraction((gas?-.272:.011)*dt,c.nitroCapacity??nitroCapacityUnits(m.i)),0,1);
   let adjust=limit(((sim.rundown?sim.finishReferenceD:me.d)-c.d)/1850,-.056,.047);
   goal=(84+i*1.03+sin(phase)*4)*(skill+adjust)*(1-min(.30,max(k,abs(next.k)*.81)*26));
  }else{
   let chase=cars.some(o=>o!==me&&physicalGap(o.d,me.d)>4.25&&physicalGap(o.d,me.d)<27&&abs(o.x-me.x)<1.95);
   c.draft=chase?min(3,c.draft+dt):0;
   if(chase&&c.draft>1&&c.draft-dt<=1)msg('尾流加速');
   sim.nitro=limit(sim.nitro+nitroFraction((gas?-.272*NITRO_DRAIN_SCALE[requestedNitroTier(keys)]:chase?.123:.011)*dt,sim.nitroCapacity??nitroCapacityUnits(m.i)),0,1);
   if(gas){sim.nitroIgnited=true;if(sim.nitro<.004){sim.nitro=0;sim.nitroEmpty=true;}}
   if(!gas)c.firing=false;
   drive(c,!!throttle,dt,sfx);
   if(gas&&!c.firing)sfx('jet');
   if(measuredSlide){
    sim.drift+=c.v*dt;c.drift+=dt;
    sim.nitro=min(1,sim.nitro+nitroFraction(dt*(m.i===1?.32:m.i===7?.35:.219),sim.nitroCapacity??nitroCapacityUnits(m.i)));
   }else if(c.drift>0){
    // Drift exit is regrip, not a synthetic automatic boost. Physical track pads still boost.
    c.drift=0;
   }
   // Automatic forward pedal never uses a scripted corner speed target.
   // Preserve the old manual compatibility curve and all AI behavior.
   if(sim.manual&&keys.touchDrive!==true&&going&&c.y<.12)goal*=1-min(.3,k*(sliding?4:13)+(steer?(.029+(1-grip)*.092):0));
   if(c.draft>.4)goal+=4
  }
  c.firing=!!gas;c.nitroTier=gas?(own?requestedNitroTier(keys):1):0;
  const boostScale=NITRO_BOOST_SCALE[c.nitroTier]||1;
  c.turbo=mix(c.turbo,gas||c.burst>0?1:0,1-exp(-dt*12));
  goal+=gas?24*boostScale:c.burst>0?16:0;
  let accel=(27.78/m.acc)*(c.v<28?1:1.74-.66*c.v/top)*(own?1:individual?skill:(.83*skill+.062))+(gas?21*boostScale:c.burst>0?18:0);
  if(brake)accel=-(25+9*grip)*(1-.17*c.sliding);
  else if(own&&!throttle)accel=-2.8-c.v*c.v*.00149;
  else if(c.v>goal)accel=-min(22,(c.v-goal)*2.1);
  if(c.shift>.076&&accel>0)accel*=.23;
  if(!c.air)accel-=gravity*(start.g+(c.ramp?rampGrade:0));
  else accel=-.0011*c.v*c.v;
  c.v=limit(c.v+accel*dt,0,top+27*(gas?boostScale:1));
  const driftBias=m.driftBias;
  c.sliding=mix(c.sliding,sliding?1:0,1-exp(-dt*(sliding?6.5:3.9)));
  const pull=(1+.08*abs(bend)*190)*c.v*c.v;
  if(own&&measuredSlide){sim.streak+=dt;sim.combo+=dt*c.v*(1+min(2,sim.streak*.67))*1.6}
  if(own&&!measuredSlide&&sim.streak){
   if(sim.combo>=24){sim.points+=round(sim.combo);msg('甩尾  +'+round(sim.combo),.85)}
   sim.combo=sim.streak=0
  }
  const force=own?limit(-bend*pull*.087*(1.69-grip)*(1-.70*c.sliding),-7.2,7.2):0;
  let vx=steer*(7.5+grip*6.3)*(1+.134*c.sliding)*(1+.26*sharp)*min(1,c.v/23)+force*(1-.16*sharp);
  // Edge assistance fades out for manual steering. Cruise can follow a lane unaided.
  if(own&&c.v>8){
   const margin=t.width-abs(c.x),level=sim.mode===3?.94:[.81,.28,0][sim.level];
   const aid=level*limit(1-abs(steer)*2.4,0,1);
   vx-=aid*(force+limit(c.x*(sim.mode===3?.54:.25),-2.12,2.12));
   if(margin<3&&vx*c.x>0&&abs(steer)<.12)vx*=limit((margin-1.29)*.64,1-level,1)
  }
  vx*=1-.12*min(1,c.v/97)*(1-c.sliding);
  const beforeLat=c.lateral;
  const response=c.air?.36:mix(7+grip*4.8,3.15+1.25*sharp,c.sliding)*(brake?1.16:1)*(c.hit>0&&c.nitroTier>1?1+.08*(c.nitroTier-1):1);
  c.lateral=mix(c.lateral,vx,1-exp(-dt*response));
  c.x+=c.lateral*dt;
  const pathYaw=atan2(c.lateral,max(14,c.v)),traction=min(1,c.v/16);
  const driftYaw=.355*(1+.56*sharp)*driftBias*c.sliding*steer,slipLimit=.64+.19*sharp;
  c.slip=mix(c.slip,limit(pathYaw*.78+driftYaw,-slipLimit,slipLimit)*traction,1-exp(-dt*(c.air?.75:6.3)));
  // Model +X is the driver's left. Steer into the turn on entry and align the
  // front tyres with the velocity vector once the rear slides outward.
  const rack=-steer*(.42-.265*min(1,c.v/66))-bend*2.65+c.sliding*(c.slip-pathYaw);
  c.rack=mix(c.rack,limit(rack,-.48,.48),1-exp(-dt*13));
  c.load=mix(c.load,c.air?0:limit((c.v-vBefore)/dt,-35,23),1-exp(-dt*8.6));
  const cornerLoad=(c.lateral-beforeLat)/dt+start.k*c.v*c.v;
  c.lean=mix(c.lean,c.air?0:limit(-.00185*cornerLoad,-.064,.064),1-exp(-dt*6.8));
  if(abs(c.x)>t.width-1.24){
   if(!c.hit&&c.v>23){
    c.v*=c.nitroTier===3?.90:c.nitroTier===2?.85:.8;c.hit=.78;c.damper=-.45;
    if(own){sim.shake=.28;sfx('crash');msg('擦撞護欄',.54)}
   }
   c.x=Math.sign(c.x)*(t.width-1.25);c.lateral*=-.45;c.x-=Math.sign(c.x)*.12;c.burst=0
  }
  let prev=c.d;
  const forward=sqrt(max(0,c.v*c.v-c.lateral*c.lateral));
  c.d+=dt*forward*limit(1/(1-c.x*start.k),.91,1.11);
  const motion=advanceChassis(c,t,prev,start,dt);
  if(own&&motion.launched){msg('飛躍');sfx('jet')}
  if(motion.airTime>.22){
   if(!own)c.burst=.68; // airborne landing awards resource, not automatic player boost
   if(own){
    sim.shake=limit(motion.impact*.006,.025,.09);sim.air+=motion.airTime;sim.jumps++;
    msg('飛躍  '+motion.airTime.toFixed(2)+' 秒');sim.nitro=min(1,sim.nitro+nitroFraction(.27,sim.nitroCapacity??nitroCapacityUnits(me.model.i)));sfx('land')
   }
  }
  for(let it of t.items){
   let at=it.d-(it.typ==='ramp'?4:6);if(!sim.online&&!t.sprint&&!t.speedTrial){at+=floor(prev/t.L)*t.L;if(at<prev)at+=t.L}
   if(prev<=at&&c.d>at&&abs(it.x-c.x)<(it.typ==='cell'?2.08:3.2)&&c.y<.3){
    if(it.typ==='pad'){c.burst=1.22;if(own){msg('加速帶');sfx('jet')}}
    if(it.typ==='cell'&&own){sim.nitro=min(1,sim.nitro+nitroFraction(.394,sim.nitroCapacity??nitroCapacityUnits(me.model.i)));msg('氮氣補給');sfx('pickup')}
   }
  }
  if(own){
   sim.km+=max(0,c.d-prev)/1000;
   sim.followX=mix(sim.followX,c.x,1-exp(-dt*7));
   sim.followH=mix(sim.followH,c.y*.78+c.ramp*.70,1-exp(-dt*(c.air?5.2:7)));
   sim.followGrade=mix(sim.followGrade,.65*t.view(c.d+11).g+.35*start.g,1-exp(-dt*5.4));
   sim.zoom=mix(sim.zoom,c.turbo*.082+.028*min(1,c.v/98),1-exp(-dt*5.2));
   if(!sim.rundown)for(const f of [.238,.527,.834]){const at=t.L*((sim.online?0:floor(prev/t.L))+f);if(prev<at&&c.d>=at){
    let n=round(c.v*3.6);sim.points+=n;msg('測速區  '+n+' km/h',1.4);sfx('pickup')
   }}
  }
  if(sim.mode===3&&c.d>=t.L){c.d-=t.L;sim.laps++;c.lap=sim.laps;c.raceDistance=sim.laps*t.L+c.d;msg('巡航  '+sim.km.toFixed(2)+' km');continue}
   if(sim.online){if(c.d>=t.L&&c.finish===null)c.finish=sim.elapsed-(c.d-t.L)/max(1,c.v);continue}
   if(c.finish===null&&sim.mode!==3){
    // Classic is constrained to the road coordinate; credit only the next
    // ordered checkpoint crossed by this actual forward step, never a jump.
    const n=Math.ceil(raceLength/80),span=raceLength/n,nextGate=c.lap*raceLength+(c.checkpoint+1)*span;
    if(prev<nextGate&&c.d>=nextGate){
     if(++c.checkpoint===n){c.checkpoint=0;c.lap++;if(own&&c.lap<lapsTarget)msg('第 '+(c.lap+1)+' / '+lapsTarget+' 圈',1.4)}
    }
    const from=c.lap*raceLength+c.checkpoint*span,to=from+span;
    c.raceDistance=min(lapsTarget*raceLength,limit(c.d,from,to));
    if(c.lap>=lapsTarget)c.finish=sim.elapsed-(c.d-lapsTarget*raceLength)/max(1,c.v);
    if(own)sim.laps=c.lap;
   }else if(sim.mode===3)c.raceDistance=sim.laps*t.L+c.d;
 }
 for(let i=0;i<cars.length;i++)for(let j=i+1;j<cars.length;j++){
  let a=cars[i],b=cars[j],dx=a.x-b.x,ds=physicalGap(a.d,b.d);
  if(abs(ds)>4.19||abs(dx)>1.979||abs(a.y-b.y)>.91)continue;
  let sign=dx===0?(j%2?-1:1):Math.sign(dx);
  if(!i&&a.hit===0){sfx('tap');sim.shake=.097;a.hit=.36;if(a.turbo>.62){msg('突破');b.v*=.875}}
  let pen=(1.99-abs(dx))*.52;
  a.x+=sign*pen;b.x-=sign*pen;
  if(abs(ds)>3.4&&abs(dx)<1.5){
   let fast=ds<0?a:b,slow=ds<0?b:a;
   if(fast.v>slow.v){let m=(fast.v-slow.v)*.52;slow.v+=m*.51;fast.v-=m*.85*(fast.nitroTier===3?.76:fast.nitroTier===2?.88:1)}
  }
  a.lateral=sign*2;b.lateral=-sign*2;
 }
 const pos=sim.online?1+cars.filter(c=>c.d>me.d).length:1+cars.filter(c=>c!==me&&(me.finish!==null?c.finish!==null&&c.finish<me.finish:c.finish!==null||c.raceDistance>me.raceDistance)).length;
 if(pos<sim.rank&&sim.elapsed>2){sim.pass++;sim.nitro=min(1,sim.nitro+nitroFraction(.079,sim.nitroCapacity??nitroCapacityUnits(me.model.i)))}
 sim.rank=pos;sim.top=max(sim.top,me.v);
 if(!sim.rundown&&me.finish!==null){sim.over=true;sfx('win')}
}

