"use strict";
const envV=`precision highp float;
attribute vec3 pos,shade,uv;
uniform vec3 origin,rt,up,fw;
uniform vec4 lens;
varying vec3 color,info,worldPos;
varying float depth;
void main(){
 vec3 v=uv.z>10.5?pos:pos-origin;
 worldPos=pos;depth=dot(v,fw);color=shade;info=uv;
 gl_Position=vec4(vec2(dot(v,rt),dot(v,up))*lens.xy+depth*lens.zw,depth*.99993-.18,depth);
 if(uv.z>10.5)gl_Position.z=depth*.999999;
}`;
const envF=`precision highp float;
varying vec3 color,info,worldPos;
varying float depth;
uniform vec4 state,car0,car1,car2,car3,car4,car5,car6,car7;
uniform vec3 origin,sun;
uniform vec2 sunRoad;
uniform sampler2D surface,lightMap,signMap,skyPlate;
uniform float size,halfRoad,useStreet,hasSky;
uniform samplerCube streetEnv;
float hash(vec2 p){vec3 v=fract(vec3(p.xyx)*.1031);v+=dot(v,v.yzx+33.33);return fract((v.x+v.y)*v.z);}
float band(float d,float r,float aa){return 1.-smoothstep(r,r+aa,abs(d));}
vec3 haze(){
 return mix(mix(vec3(.87,.63,.55),vec3(.14,.19,.31),state.x),vec3(.72,.78,.81),state.y);
}
// Use the original bay art for distant clouds and shore only. A continuous
// angular mapping keeps it fixed to the world as cameras and paint probes turn.
vec3 skyColor(vec3 ray){
 if(hasSky<.5){
  float high=smoothstep(-.015,.73,ray.y);
  vec3 dusk=mix(vec3(.94,.50,.31),vec3(.17,.22,.39),high);
  vec3 night=mix(vec3(.29,.13,.38),vec3(.036,.055,.129),high);
  return mix(dusk,night,state.x);
 }
 float az=atan(ray.x,ray.z);
 float altitude=atan(ray.y,length(ray.xz));
 vec2 uv=vec2(.49+.405*sin(az+.04),2.*clamp(.472-altitude*.59,.01,.48));
 vec3 sky=texture2D(skyPlate,uv).rgb;
 float twilight=smoothstep(.18,.9,sky.r);
 vec3 neon=vec3(sky.r*.28+sky.b*.09,sky.g*.16+sky.b*.09,sky.b*.46+sky.r*.36);
 neon+=vec3(.004,.012,.039)+vec3(.07,.015,.069)*twilight;
 vec3 dusk=mix(sky,neon,state.x);
 vec3 coast=mix(sky*vec3(.89,.92,1.02),vec3(.44,.56,.71),.15);
 return mix(dusk,coast,state.y);
}
float shadow(vec4 car,vec2 coords,float surfaceHeight){
 float dz=mod(coords.y-car.y+size*.5,size)-size*.5;
 vec2 delta=vec2(coords.x-car.x,dz);
 if(max(abs(delta.x),abs(delta.y))>9.)return 0.;
 float h=clamp(car.z-surfaceHeight,0.,7.);
 mat2 rot=mat2(cos(car.w),sin(car.w),-sin(car.w),cos(car.w));
 vec2 r=abs(rot*delta);
 vec2 edge=max(r-vec2(.67,1.83),0.);
 float chassis=(1.-smoothstep(.06,.64,length(edge)))*.72;
 float tire=1.-smoothstep(.07,.34,length((r-vec2(.82,1.41))*vec2(1.,.75)));
 float inner=exp(-dot(r*vec2(.75,.39),r*vec2(.75,.39)));
  float ao=max(tire*.97,max(chassis,inner*.79))/(1.+h*2.);
 vec2 footprint=abs(rot*(delta+sunRoad*(.29+h)));
 float outline=length(max(footprint-vec2(.67,1.60),0.));
 float projected=(1.-smoothstep(.02,.69+.40*h,outline))*.35/(1.+h*.28);
 return max(ao,projected*(1.-.65*state.x));
}
float driverShadows(vec2 coords,float height){
 float v=max(max(shadow(car0,coords,height),shadow(car1,coords,height)),max(shadow(car2,coords,height),max(shadow(car3,coords,height),shadow(car4,coords,height))));
 if(car5.x<50.)v=max(v,max(shadow(car5,coords,height),max(shadow(car6,coords,height),shadow(car7,coords,height))));
 return v;
}
void main(){
 float m=info.z,night=state.x;
 if(m>10.5){gl_FragColor=vec4(skyColor(normalize(worldPos)),1.);return;}
 vec3 c=color;
 float fog=1.-exp(-max(0.,depth-48.)*mix(.0021,.0033,night));
 if(m<.5){
  float x=info.x,z=info.y,y=abs(x)/halfRoad;
  float aa=clamp(depth*.00072,.012,.29);
  vec4 stone=texture2D(surface,info.xy*.48);
  float patch=texture2D(surface,info.xy*vec2(.095,.037)).g;
  float seat=abs(fract(x/4.6+.5)-.5)*4.6;
  float tire=band(seat-.94,.20,.42);
  float repair=smoothstep(.38,.71,patch);
  float aggregate=texture2D(surface,info.xy*.87).g;
  c*=.74+.27*stone.r+.23*patch+.13*aggregate-.12*tire;
  vec2 worldView=normalize(origin-worldPos).xz;
  float sunPath=pow(max(0.,dot(-worldView,normalize(sun.xz))),8.);
  float wet=.32+.68*smoothstep(.27,.73,patch+.18*(stone.r-.5));
  vec3 sunset=mix(vec3(.27,.122,.058),vec3(.070,.095,.26),night);
  c+=sunset*(.12+sunPath*.88)*wet*(.52+.48*stone.g);
  c+=mix(vec3(.075,.048,.035),vec3(.095,.067,.17),night)*wet*(.22+.78*pow(y,3.));
  float rough=mix(.95,.57,repair)*mix(1.,.72,night);
  vec3 view=normalize(origin-worldPos);
  vec3 reflected=reflect(-view,vec3(0.,1.,0.));
  float horizon=pow(1.-max(view.y,.0),4.);
  if(useStreet>.5&&depth<100.){
   vec3 normal=normalize(vec3(.021*(stone.g-.5),1.,.029*(patch-.5)));
   vec3 street=textureCube(streetEnv,reflect(-view,normal),2.8).rgb;
   c+=street*(.04+.21*night)*horizon*wet*(1.-smoothstep(45.,100.,depth));
  }
  float sunLobe=pow(max(dot(reflected,sun),0.),mix(60.,18.,rough));
  c+=horizon*(mix(vec3(.072,.079,.095),vec3(.052,.068,.10),night)
    +vec3(.26,.15,.078)*sunLobe*(1.-night)*(.6+repair*.5));
  // Expansion joints are confined to the elevated deck. Lane paint wears with the binder.
  float joint=band(mod(z+1.4,28.)-14.,.026,aa);
  c*=1.-state.y*.33*joint;
  float dash=band(mod(z+4.,14.)-7.,2.9,aa);
  float paint=max(band(seat,.055,aa)*dash*step(y,.74),band(abs(x)-halfRoad+.52,.058,aa));
  vec3 marking=mix(vec3(.80,.77,.70),vec3(.66,.73,.80),night)*(.80+.17*stone.r);
  c=mix(c,marking,paint*.88);
  if(z<1.65){
   float tile=mod(floor((x+14.)/.55)+floor(z/.55),2.);
   c=mix(c,mix(vec3(.12,.13,.14),marking,tile),.81);
  }
  float occ=texture2D(lightMap,vec2(.5+x/(2.*(halfRoad+4.)),fract(z/size))).r;
  c*=mix(vec3(1.),mix(vec3(.56,.63,.72),vec3(.85,.89,.95),night),occ);
  float lamp=exp(-.22*abs(abs(x)-(halfRoad-1.6))-.13*abs(mod(z+18.,36.)-18.));
  float streak=.52+.32*patch+.16*stone.g;
  c+=night*lamp*mix(vec3(.11,.32,.49),vec3(.44,.085,.23),step(0.,x))*streak;
  float lightPath=pow(max(0.,1.-abs(abs(x)-halfRoad+2.7)*.35),2.);
  c+=night*lightPath*wet*(.18+.32*stone.g)*mix(vec3(.22,.40,.79),vec3(.70,.16,.47),step(0.,x));
  float tunnel=step(color.r,.09);
  c+=tunnel*vec3(.025,.045,.075)*(.72+.24*cos(z*.52));
  float shade=driverShadows(info.xy,0.);
  c*=1.-shade*.91;
  vec2 d=vec2(x-car0.x,mod(z-car0.y+size*.5,size)-size*.5);
  float tail=exp(-2.3*abs(abs(d.x)-.67)-1.42*abs(d.y+2.5));
  c+=vec3(.17,.013,.008)*tail*(.39+night*.72)/(1.+car0.z);
  c+=vec3(.14,.17,.23)*smoothstep(3.,7.,d.y)*(1.-smoothstep(13.,34.,d.y))
    *(1.-smoothstep(.3,2.7,abs(abs(d.x)-1.4)))*max(night,tunnel);
  c+=vec3(.014,.23,.51)*state.w*exp(-1.8*abs(abs(d.x)-.64)-.5*abs(d.y+3.))/(1.+car0.z);
 }else if(m>1.5&&m<2.5){
  vec2 uv=info.xy,f=fract(uv),id=floor(uv);
  float room=hash(id),floorLight=hash(vec2(floor(id.x*.34),id.y));
  float style=step(2.225,m),aa=clamp(depth*.0004,.016,.24);
  float az=(m-2.-.23*style)*(6.2831853/.19);
  vec3 normal=vec3(sin(az),0.,cos(az));
  vec3 facadeRay=reflect(normalize(worldPos-origin),normal);
  facadeRay.y=abs(facadeRay.y)*.82+.014*(room-.5);
  vec3 reflectedSky=skyColor(normalize(facadeRay));
  float sash=band(f.x-.5,.457,aa)*band(f.y-.53,mix(.36,.42,style),aa);
  float blinds=step(room,.30)*smoothstep(.48+room,.53+room,f.y);
  float reflection=texture2D(surface,worldPos.xz*.009+worldPos.y*vec2(.004,.012)).b;
  vec3 glass=mix(vec3(.17,.25,.29),vec3(.46,.47,.46),reflection)*mix(1.,.49,night);
  glass+=vec3(.12,.082,.057)*smoothstep(.45,1.,f.y)*(.53+room)*(1.-night);
  glass+=vec3(.067,.063,.052)*blinds;
  float on=smoothstep(.65,.79,room*.54+floorLight*.46);
  vec3 office=mix(vec3(.98,.72,.46),vec3(.62,.80,.82),step(.74,room));
  float reflectionBand=.5+.5*cos(worldPos.y*.15+uv.x*.42);
  vec3 coolSky=mix(vec3(.18,.29,.34),vec3(.063,.11,.18),night);
  vec3 sunsetSky=mix(vec3(.60,.37,.27),vec3(.20,.106,.26),night);
  glass=mix(glass,mix(coolSky,sunsetSky,reflectionBand),.38);
  glass=mix(glass,reflectedSky*mix(vec3(.77,.82,.88),vec3(.65,.75,.93),night),
    (.34+.23*smoothstep(.12,.73,abs(facadeRay.y)))*(1.-.72*blinds));
  float transom=band(f.y-.71,.012,aa*.47)*(1.-smoothstep(65.,170.,depth));
  glass*=1.-.16*transom;
  float split=band(f.x-.51,.006,aa*.22)*(1.-smoothstep(50.,140.,depth));
  glass*=1.-.16*split;
  float inside=.60+.30*step(.4,floorLight)+.09*smoothstep(.2,.65,f.x);
  glass=mix(glass,office*inside,on*(.37+.63*night));
  c=mix(c,glass,sash*(1.-.5*smoothstep(155.,340.,depth)));
  c*=1.-.17*(1.-smoothstep(.13,.24,f.y))*(1.-smoothstep(90.,240.,depth));
 }else if(m>2.5&&m<3.5){
  float q=fract(info.x*.56-abs(info.y-.5)*.68);
  c=mix(vec3(.095,.103,.108),c,step(q,.47));
 }else if(m>3.5&&m<4.5){
  
  float center=(color.b*2.-1.)*halfRoad;
  float u=clamp((info.x-center)/(color.r>.5?5.88:5.22)+.5,0.,1.),z=info.y;
  c=color.r>.5?vec3(.91,.46,.21):vec3(.22,.71,.80);
  float stripe=fract(z*.26+abs(u-.5)*1.30);
  c=mix(vec3(.14,.17,.20),c,smoothstep(.33,.36,stripe)*(.85+.12*texture2D(surface,info.xy*1.6).r));
  float sheet=band(mod(z,2.)-1.,.018,.038);
  float facet=texture2D(surface,info.xy*vec2(1.7,4.0)).g;
  float check=sin(info.x*99.+z*49.)*sin(info.x*99.-z*49.);
  c*=.84+.18*facet+.066*check*(1.-smoothstep(4.,13.,depth))-.23*sheet;
  float bolt=band(mod(z,1.)-.5,.034,.035)*band(abs(u-.5)-.38,.006,.005);
  c=mix(c,vec3(.24,.25,.25),bolt);
  float shoulder=abs(u-.5);
  if(shoulder>.443)c=mix(vec3(.26,.29,.30),vec3(.83,.72,.49),band(shoulder-.472,.009,.007));
  if(shoulder>.463&&shoulder<.486&&mod(z,2.4)<.74)c=mix(c,vec3(1.,.73,.35),.78);
  float level=(m-4.)*100.;
  c*=1.-.93*driverShadows(info.xy,level);
 }else if(m>4.5&&m<5.5){
  vec2 p=worldPos.xz;
  float swell=.67*(texture2D(surface,p*vec2(.017,.064)).g-.5)+.70*(texture2D(surface,p*vec2(.004,.018)).g-.5);
  float ripple=texture2D(surface,p*vec2(.044,.18)).g-.5;
  vec3 n=normalize(vec3(.09*swell+.022*ripple,1.,.16*swell+.052*ripple));
  vec3 v=normalize(origin-worldPos),r=reflect(-v,n);
  float fresnel=pow(1.-max(0.,dot(v,n)),2.);
  vec3 waterRay=normalize(vec3(r.x,abs(r.y)*.89+.015,r.z));
  vec3 sky=(skyColor(waterRay)+skyColor(normalize(waterRay+vec3(.009,.009,.006))))*.5;
  c=mix(vec3(.06,.16,.19),sky*vec3(.71,.73,.77),.38+.52*fresnel);
  float sunPath=pow(max(dot(r,sun),0.),64.)*smoothstep(.24,.65,.51+swell+.74*ripple);
  c+=vec3(.65,.37,.15)*sunPath*(1.-night);
  fog*=.062;
 }else if(m>5.5&&m<6.5){
  float h=info.x,z=info.y;
  vec2 tile=fract(vec2(z*.47,h*1.1));
  c=mix(vec3(.17,.19,.22),vec3(.31,.35,.39),smoothstep(.4,7.8,h));
  c*=.89+.10*texture2D(surface,vec2(h,z)*.5).r;
  c*=1.-.20*(band(tile.x-.5,.0,.018)+band(tile.y-.5,.0,.026));
  c+=vec3(.058,.096,.15)*pow(max(0.,cos(z*.52)),4.);
 }else if(m>6.5&&m<7.5){
  float leaf=texture2D(surface,worldPos.xy*vec2(.40,.68)+worldPos.z*.23).g;
  c*=.77+leaf*.42;
 }else if(m>7.5&&m<8.5){
  c+=.022*texture2D(surface,worldPos.xz*.47).g;
 }else if(m>9.5&&m<10.5){
  c=texture2D(signMap,info.xy).rgb*(.90+.10*night);
 }else if(m>8.5&&m<9.5){
  if(m>9.05){
   vec2 paving=worldPos.xz;
   float grit=texture2D(surface,paving*.44).g;
   if(m>9.20){
    float chips=texture2D(surface,paving*.038).g;
    c*=.74+.23*grit+.26*chips;
   }else{
    float seam=band(mod(info.x,1.16)-.58,.012,.022)+band(mod(info.y,1.6)-.8,.012,.022);
    c*=.91+.11*grit-.075*seam;
   }
  }else{
  vec2 uv=info.xy;
  float joint=band(mod(uv.y,4.)-2.,.024,.034);
  float anchor=band(mod(uv.y,2.)-1.,.041,.042)*band(uv.x-.53,.04,.027);
  c*=.83+.14*texture2D(surface,uv*.95).g-.16*joint-.27*anchor;
  }
 }

 gl_FragColor=vec4(mix(c,haze(),min(.90,fog)),1.);
}`;

// The surface tile packs aggregate, binder variation and a band-limited cloud field.
// Mipmaps filter them at the projected pixel footprint on both axes of the road.
function surfaceTexture(){
 const n=256,data=new Uint8Array(n*n*4),random=new Float32Array(n*n);
 let seed=2096;
 for(let i=0;i<random.length;i++){seed=(Math.imul(seed,1664525)+1013904223)>>>0;random[i]=seed/4294967296}
 const noise=(x,y,period)=>{
  const ix=floor(x),iy=floor(y),mask=period-1;
  let a=x-ix,b=y-iy;a*=a*(3-2*a);b*=b*(3-2*b);
  const read=(u,v)=>random[(u&mask)+((v&mask)<<8)];
  return mix(mix(read(ix,iy),read(ix+1,iy),a),mix(read(ix,iy+1),read(ix+1,iy+1),a),b)
 };
 for(let y=0;y<n;y++)for(let x=0;x<n;x++){
  const i=y*n+x,at=p=>noise(x*p/n,y*p/n,p);
  data[i*4]=255*(.68*random[i]+.32*at(128));
  data[i*4+1]=255*(.48*at(8)+.29*at(16)+.15*at(32)+.08*at(64));
  data[i*4+2]=255*(.44*at(4)+.28*at(8)+.16*at(16)+.08*at(32)+.04*at(64));data[i*4+3]=255
 }
 const tex=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,tex);
 gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,n,n,0,gl.RGBA,gl.UNSIGNED_BYTE,data);
 gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR_MIPMAP_LINEAR);
 const aniso=gl.getExtension('EXT_texture_filter_anisotropic');
 if(aniso)gl.texParameterf(gl.TEXTURE_2D,aniso.TEXTURE_MAX_ANISOTROPY_EXT,min(4,gl.getParameter(aniso.MAX_TEXTURE_MAX_ANISOTROPY_EXT)));
 gl.generateMipmap(gl.TEXTURE_2D);return tex
}
function courseSun(index){
 const direction=[[.327,.282,.902],[.327,.282,.902],[.327,.282,.902]][index],n=hypot(...direction);
 return direction.map(v=>v/n)
}
// Project static scenery into a wrapped, metre-scaled light map once per course.
// One filtered lookup then shades both the asphalt and the body passing over it.
function roadLighting(t,sun){
 const cvs=document.createElement('canvas'),w=cvs.width=128,h=cvs.height=min(4096,gl.getParameter(gl.MAX_TEXTURE_SIZE));
 const g=cvs.getContext('2d',{willReadFrequently:true}),extent=t.width+4,sx=w/(2*extent),sy=h/t.L;
 g.fillStyle='#000';g.fillRect(0,0,w,h);g.fillStyle='#fff';
 function silhouette(d,points){
  if(points.every(p=>p[0]>extent)||points.every(p=>p[0]<-extent))return;
  const sorted=points.sort((a,b)=>a[0]-b[0]||a[1]-b[1]),lower=[],upper=[];
  function append(list,p){
   while(list.length>1){
    let a=list[list.length-2],b=list[list.length-1];
    if((b[0]-a[0])*(p[1]-a[1])>(b[1]-a[1])*(p[0]-a[0]))break;
    list.pop()
   }
   list.push(p)
  }
  for(let p of sorted)append(lower,p);
  for(let i=sorted.length-1;i>=0;i--)append(upper,sorted[i]);
  lower.pop();upper.pop();let hull=lower.concat(upper);
  for(const wrap of [0,...(d<130?[t.L]:d>t.L-130?[-t.L]:[])]){
   g.beginPath();for(const p of hull)g.lineTo((p[0]+extent)*sx,(p[1]+d+wrap)*sy);
   g.closePath();g.fill()
  }
 }
 function box(d,x,y,width,height,length){
  let q=t.view(d),lx=sun[0]*q.c-sun[2]*q.s,lz=sun[0]*q.s+sun[2]*q.c;
  const slope=max(.21,sun[1]-lz*q.g),points=[];
  for(let level of [max(0,y),max(0,y+height)])for(let dx of [-width*.5,width*.5])for(let dz of [-length*.5,length*.5])
   points.push([x+dx-lx*level/slope,dz-lz*level/slope]);
  silhouette(d,points)
 }
 function finish(){
  const tex=gl.createTexture(),raw=g.getImageData(0,0,w,h).data,mask=new Uint8Array(w*h);
  for(let i=0;i<mask.length;i++)mask[i]=raw[4*i];
  gl.bindTexture(gl.TEXTURE_2D,tex);gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL,false);
  gl.texImage2D(gl.TEXTURE_2D,0,gl.LUMINANCE,w,h,0,gl.LUMINANCE,gl.UNSIGNED_BYTE,mask);
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR_MIPMAP_LINEAR);
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);gl.generateMipmap(gl.TEXTURE_2D);
  return {tex,at(x,d){
   const col=limit((x+extent)*sx-.5,0,w-1),row=mod(d*sy-.5,h),a=floor(col),b=floor(row);
   const read=(i,j)=>mask[(j%h)*w+min(i,w-1)]/255;
   return mix(mix(read(a,b),read(a+1,b),col-a),mix(read(a,b+1),read(a+1,b+1),col-a),row-b)
  }}
 }
 return {box,finish}
}
function courseSky(){
 const tex=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,tex);
 gl.texImage2D(gl.TEXTURE_2D,0,gl.RGB,1,1,0,gl.RGB,gl.UNSIGNED_BYTE,new Uint8Array([116,97,110]));
 gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);
 gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
 const img=new Image,source=getComputedStyle(bay).backgroundImage;
 img.onload=()=>{
  if(gl.isContextLost()||!gl.isTexture(tex))return;
  const plate=document.createElement('canvas');plate.width=2048;plate.height=512;
  plate.getContext('2d').drawImage(img,0,0,img.naturalWidth,img.naturalHeight*.5,0,0,plate.width,plate.height);
  gl.bindTexture(gl.TEXTURE_2D,tex);gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL,false);
  gl.texImage2D(gl.TEXTURE_2D,0,gl.RGB,gl.RGB,gl.UNSIGNED_BYTE,plate);
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR_MIPMAP_LINEAR);gl.generateMipmap(gl.TEXTURE_2D);
  tex.available=true;dirty=true;
  if(scene?.sky===tex){scene.probe.at=-1e5;scene.probe.face=0}
 };
 img.src=source.slice(source.indexOf('(')+1,-1).replace(/^["']|["']$/g,'');return tex
}
function courseSigns(){
 const c=document.createElement('canvas');c.width=1024;c.height=512;
 const g=c.getContext('2d'),rows=[
  ['SUNSET BAY','MARINA  /  WATERFRONT', '#245957'],['NIGHT LOOP','CENTRAL  /  EAST DOCKS','#27364c'],
  ['SKYBRIDGE','NORTH SPAN  /  COAST ROAD','#305367'],['TIANSHI','CIRCUIT  /  START - FINISH','#21252c']
 ];
 rows.forEach(([title,sub,bg],i)=>{
  let x=0,y=i*128;
  g.fillStyle=bg;g.fillRect(x,y,1024,128);g.strokeStyle='#bdc6bb';g.lineWidth=3;
  g.strokeRect(7,y+6,1010,116);g.fillStyle='#f1eadb';
  g.font='bold 64px Arial';g.fillText(title,42,y+82);
  if(i===3){
   for(let j=0;j<9;j++)for(let k=0;k<3;k++)if((j+k)%2===0)g.fillRect(715+j*28,y+22+k*28,28,28);
   g.font='bold 26px Arial';g.fillText('START / FINISH',400,y+82)
  }
  g.font='bold 18px Arial';g.fillText(sub,45,y+106);
  if(i===3)return;
  g.fillRect(898,y+34,12,59);g.beginPath();g.moveTo(875,y+54);g.lineTo(904,y+24);g.lineTo(933,y+54);g.lineTo(923,y+63);g.lineTo(904,y+44);g.lineTo(885,y+63);g.fill()
 });
 const tex=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,tex);
 gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL,false);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,c);
 gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR_MIPMAP_LINEAR);
 gl.generateMipmap(gl.TEXTURE_2D);return tex
}
function buildWorld(t){
 if(!ready||scene?.track===t)return;
 if(scene){
  gl.deleteBuffer(scene.vbo);gl.deleteTexture(scene.illumination.tex);
  for(const tex of scene.probe.maps)gl.deleteTexture(tex);
  gl.deleteFramebuffer(scene.probe.fbo);gl.deleteRenderbuffer(scene.probe.depth)
 }
 const Wd=t.width,night=t.index===1,bridge=t.index===2,sun=courseSun(t.index),lighting=roadLighting(t,sun);
 let verts=new Float32Array(t.N*9*450),ptr=0,first=[],road=night?0x232c38:bridge?0x494c4e:0x494749;
 const steel=night?0x424c57:0x697477,line=night?0x6bb4c0:0xcaa773,accent=night?0xd57989:0xd3b366;
 let ci=0;
 const V=(p,c,u=0,v=0,m=1)=>{
  if(ptr+9>verts.length){let bigger=new Float32Array(Math.ceil(verts.length*1.5));bigger.set(verts);verts=bigger}
  verts[ptr++]=p[0];verts[ptr++]=p[1];verts[ptr++]=p[2];
  verts[ptr++]=(c>>16)/255;verts[ptr++]=((c>>8)&255)/255;verts[ptr++]=(c&255)/255;
  verts[ptr++]=u;verts[ptr++]=v;verts[ptr++]=m
 };
 function face(a,b,c,d,col,m=1,x=1,y=1,u=0,v=0){
  V(a,col,u,v,m);V(b,col,x,v,m);V(c,col,x,y,m);V(a,col,u,v,m);V(c,col,x,y,m);V(d,col,u,y,m)
 }
 const tint=(color,f)=>((min(255,round((color>>16)*f))<<16)|(min(255,round((color>>8&255)*f))<<8)|min(255,round((color&255)*f)));
 function P(s,x,y=0){let a=t.view(s,x,y);return [a.x,a.y,a.z]}
 function span(a,b,x1,x2,y1,y2,clr,m=1){
  face(P(a,x1,y1),P(a,x2,y2),P(b,x2,y2),P(b,x1,y1),clr,m,x2,b,x1,a)
 }
 function block(at,x,y,w,h,len,col,shade,mode=1,top=0){
  let [X,Y,Z]=P(at,x,y),p=t.view(at),a=w*.5,b=len*.5;
  const Q=(f,g,l)=>[X+a*f*p.c+b*g*p.s,Y+l,Z-a*f*p.s+b*g*p.c];
  let A=Q(-1,-1,0),B=Q(1,-1,0),C=Q(1,1,0),D=Q(-1,1,0),E=Q(-1,-1,h),F=Q(1,-1,h),G=Q(1,1,h),J=Q(-1,1,h);
  const lit=(c,x,z)=>tint(c,.79+.26*max(0,x*(sun[0]*p.c-sun[2]*p.s)+z*(sun[0]*p.s+sun[2]*p.c)));
  const facade=(x,z)=>mode<1.5?mode:2+(mode>2.05?.23:0)+.19*mod(atan2(x*p.c+z*p.s,z*p.c-x*p.s)/TAU,1);
  face(A,B,F,E,lit(col,0,-1),facade(0,-1),w*.54,h*.34);face(B,C,G,F,lit(shade,1,0),facade(1,0),len*.54,h*.34);
  face(D,A,E,J,lit(shade,-1,0),facade(-1,0),len*.54,h*.34);face(C,D,J,G,lit(col,0,1),facade(0,1),w*.54,h*.34);
  face(E,F,G,J,top||col);
  if(len>.5&&(w>.4||h>4)&&y+h>1.1)lighting.box(at,x,y,w,h,len)
 }
 function beam(a,b,r,c,shade=c){
  const axis=b.map((v,i)=>v-a[i]),length=hypot(...axis);
  if(length<1e-5)return;
  const [x,y,z]=axis.map(v=>v/length),ground=hypot(x,z);
  const u=ground>.001?[z/ground,0,-x/ground]:[1,0,0];
  const v=[y*u[2],z*u[0]-x*u[2],-y*u[0]];
  const corner=(p,j)=>p.map((part,k)=>part+r*((j===0||j===3?-1:1)*u[k]+(j<2?-1:1)*v[k]));
  for(let j=0;j<4;j++)face(corner(a,j),corner(b,j),corner(b,(j+1)%4),corner(a,(j+1)%4),j===0?tint(shade,.79):j===2?c:shade)
 }
 const tube=beam;
 function palm(d,x,h){
  const crown=P(d,x+.85,h),root=P(d,x,.05),mid=P(d,x+.16,h*.54),collar=P(d,x+.61,h*.84);
  beam(root,mid,.17,0x746453,0x5a5348);beam(mid,collar,.14,0x8d7a64,0x655b4a);beam(collar,crown,.16,0x706e4e,0x4d5543);
  lighting.box(d,x,.15,.32,h,.34);
  for(let j=0;j<11;j++){
   const angle=j*2.4+ci*.41,reach=2.9+rnd(j+ci)*1.85,st=sin(angle),ct=cos(angle);
   const rise=3.1+rnd(ci-j)*1.7,sag=4.3+.8*rnd(4*j+ci);
   function point(k,side=0,drop=0){
    return [crown[0]+ct*reach*k-st*side,crown[1]+k*(rise-sag*k)-drop,crown[2]+st*reach*k+ct*side]
   }
   const green=tint(j%3?0x66724d:0x7e8054,.71+.34*max(0,ct*sun[0]+st*sun[2]));
   for(let seg=0;seg<4;seg++){
    const a=seg*.25,b=a+.25;
    face(point(a,-.028),point(a,.028),point(b,.016),point(b,-.016),0x746c4b)
   }
   for(let k=0;k<10;k++){
    const a=.07+k*.084,width=(.18+.69*sin(PI*a))*(1.15-.28*a);
    for(let side of [-1,1]){
     V(point(a),green);V(point(a+.101),green);V(point(a+.20,side*width,.15+width*.51),tint(green,.67))
    }
   }
  }
 }
 function sign(d,x,y,width,height,row){
  const a=P(d,x-width/2,y),b=P(d,x+width/2,y),c=P(d,x+width/2,y+height),e=P(d,x-width/2,y+height);
  face(a,b,c,e,0xffffff,10,1,row*.25+.002,0,(row+1)*.25-.002)
 }
 function gantry(d,start){
  const dark=night?0x3e495b:0x59656a,lit=night?0x86949d:0xa9adb0;
  for(let side of [-1,1]){
   const x=(Wd+.65)*side;
   block(d,x,0,.68,.72,1.25,0xa29c8b,0x817f76);
   for(let z of [-.42,.42])block(d+z,x,.71,.19,6.72,.20,lit,dark);
   for(let k=0;k<6;k++)beam(P(d-.41,x,k+1),P(d+.41,x,k+2),.064,dark)
  }
  for(let z of [-.44,.44])for(let y of [6.8,7.54])beam(P(d+z,-Wd-.7,y),P(d+z,Wd+.7,y),.073,lit,dark);
  for(let k=0;k<14;k++){
   let x=-(Wd+.7)+k*(Wd+.7)/7,to=x+(Wd+.7)/7;
   beam(P(d-.44,x,k%2?7.54:6.8),P(d-.44,to,k%2?6.8:7.54),.045,lit)
  }
  if(start){
   for(const side of [-1,1]){
    const at=(Wd+.63)*side,flag=night?(side>0?0xe468aa:0x52cadb):(side>0?0xf1b94d:0xe38646);
    block(d,at,7.4,.092,3.23,.10,lit,dark);
    for(let n=0;n<4;n++){
     const p=(k,h)=>P(d+.25*sin(k*1.45),at+side*(.04+k*.74),h+.14*sin(k*1.4));
     face(p(n,9.1),p(n+1,9.1),p(n+1,10.36),p(n,10.36),flag,3,2.6,1,n*.6)
    }
   }
  }
  const width=start?9.6:8.5,x=start?0:-2.7,y=start?6.7:6.3;
  block(d-.54,x,y,width,1.25,.21,dark,dark);
  sign(d-.68,x,y+.045,width-.12,1.14,start?3:t.index);
  if(start)for(let k=-2;k<=2;k++)block(d-.69,k*.61,6.46,.25,.155,.10,0x89ccb3,dark)
 }
 function piers(d,side){
  const x=-Wd-6,deck=-15.85-t.view(d).y;
  block(d,x-8,deck,16,.34,2.5,0x9e886e,0x615c57);
  block(d,x-16,deck,2.6,.32,23,0xaa987e,0x635c51);
  for(let z of [-9,0,9])block(d+z,x-16,deck-2,.42,2.8,.44,0x786d59,0x5b5751);
 }
 function sailing(d,x,scale){
  const wy=-16.5-t.view(d).y,span=7.1*scale;
  const keel=P(d,x,wy),mast=P(d,x,wy+span*1.6),bow=P(d+span*.62,x,wy+.85),stern=P(d-span*.5,x,wy+.64);
  for(let side of [-1,1]){
   const shoulder=P(d-.1,x+side*1.4*scale,wy+1.04);
   V(keel,0x41505c);V(bow,0xc5bbb0);V(shoulder,0xe3d6bf);
   V(keel,0x41505c);V(shoulder,0xd3c4b5);V(stern,0x9a9290);
  }
  beam(keel,mast,.045,0xbeb2a2);
  const foot=P(d,x+.16,wy+1.7),clew=P(d-span*.51,x+.75,wy+2.1);
  V(mast,0xf5e2be);V(foot,0xc6b5a1);V(clew,0xe0cdb2);
  V(P(d+.13,x,wy+span*1.32),0xede0c5);V(bow,0xd8c4ac);V(P(d+.25,x+.64,wy+1.4),0xf1d7aa)
 }
 function countryside(){
  // The water stays in world space. The original horizon plate supplies the distant shore.
  const cx=t.pts.reduce((s,p)=>s+p.x,0)/t.N,cz=t.pts.reduce((s,p)=>s+p.z,0)/t.N;
  const r=5200;face([cx-r,-16.5,cz-r],[cx+r,-16.5,cz-r],[cx+r,-16.5,cz+r],[cx-r,-16.5,cz+r],0x647272,5);
  const q=2300;
  for(const [a,b,c,d] of [
   [[-q,-q,q],[q,-q,q],[q,q,q],[-q,q,q]],[[q,-q,q],[q,-q,-q],[q,q,-q],[q,q,q]],
   [[q,-q,-q],[-q,-q,-q],[-q,q,-q],[q,q,-q]],[[-q,-q,-q],[-q,-q,q],[-q,q,q],[-q,q,-q]],
   [[-q,q,q],[q,q,q],[q,q,-q],[-q,q,-q]],[[-q,-q,q],[-q,-q,-q],[q,-q,-q],[q,-q,q]]])face(a,b,c,d,0xffffff,11);
 }
 function cedar(d,x,h,y){
  const foot=P(d,x,y),crown=P(d,x,y+h);
  beam(foot,crown,.14,0x635449,0x554b41);
  for(let tier=0;tier<6;tier++){
   const base=(.13+tier*.12)*h,width=h*(.225-.029*tier);
   for(let j=0;j<8;j++){
    const a=j*TAU/8+d+tier*.66,len=width*(.72+.38*rnd(d+tier*13+j));
    const local=(r,az,z)=>[foot[0]+cos(az)*r,foot[1]+z,foot[2]+sin(az)*r];
    const tip=local(len,a,base+h*(.01+.033*rnd(j-d))),peak=local(0,a,base+h*(tier===5?.27:.31));
    const left=local(len*.76,a-.43,base+.085*h),right=local(len*.81,a+.43,base+.069*h);
    const light=.67+.36*max(0.,cos(a)*sun[0]+sin(a)*sun[2]);
    const col=tint([0x414d3b,0x485841,0x4e6048][(j+tier)%3],light);
    for(const pair of [[left,tip],[tip,right]]){
     V(pair[0],tint(col,.82),0,0,7);V(peak,col,.5,1,7);V(pair[1],col,1,0,7)
    }
   }
  }
 }
 function observation(d,s){
  let ctr=P(d,48*s,25.5),r=24,guide=t.view(d),c=night?0xa1b6cb:0xd5b48e,b=night?0x98707d:0x8b6c66;
  let point=(a,l=0,z=0)=>[ctr[0]+guide.c*cos(a)*(r+z)+guide.s*l,ctr[1]+sin(a)*(r+z),ctr[2]-guide.s*cos(a)*(r+z)+guide.c*l];
  for(let k=0;k<48;k++){
   let a=k*TAU/48,beta=a+TAU/48;
   tube(point(a),point(beta),.25,c,b);tube(point(a,1.72,-1),point(beta,1.72,-1),.12,b,c);
   tube(point(a),point(beta,1.72,-1),.059,b,c);
   if(!(k%2)){
    tube(ctr,point(a),.064,c,steel);
    let x=s*48+r*cos(a),y=25.5+r*sin(a);
    block(d,x,y-2.47,1.78,1.61,1.73,k%4?accent:line,steel);
    block(d,x,y-2.03,1.81,.77,1.78,0x29283a,0x242849)
   }
  }
  for(let dx of [-13,13])tube(ctr,P(d,s*48+dx,-5),.89,b,steel);
  block(d,s*48,24.02,3,3,3,c,line)
 }
 function hillside(a,b,side,w){
  const ridge=(d,k)=>{
   let x=w+2+[1.2,5.93,23,48,76][k]+sin(d*.053+k)*[.17,1.02,2.84,5,8][k];
   let level=[-4,.73,9.5,19,28][k]+k*(sin(d*.049+k*4)*1.75+cos(d*.018+k)*1.25+sin(d*.09)*.49);
   return P(d,x*side,level)
  };
  for(let k=0;k<4;k++){
   const p=ridge(a,k),q=ridge(b,k),u=ridge(a,k+1),v=ridge(b,k+1);
   const colors=[[0x4c5155,0x665c5c],[0x324443,0x4e4944],[0x263938,0x37443b],[0x464553,0x374050]][k];
   const dark=sin(a*.2+k)>.26?1:0;
   V(p,colors[dark],0,0,7);V(q,colors[dark],0,0,7);V(v,colors[0],0,0,7);
   V(p,colors[dark],0,0,7);V(u,colors[1],0,0,7);V(v,colors[0],0,0,7)
  }
  if(ci%2===0)cedar(a,(w+6.6+rnd(ci)*3)*side,5+8*rnd(ci-3),.01);
  if(ci%3===0)cedar(a,(w+16+5*rnd(ci-8))*side,9+10*rnd(ci),3.41);
  if(ci%2)cedar(a+1,(w+11+4*rnd(ci))*side,3.9+6*rnd(-ci),.51);
  if(ci%2===0)cedar(a+1.8,(w+31+rnd(ci)*11)*side,8+10*rnd(411-ci),11.2)
 }
 function architecture(i,d,x,side){
  const seed=i+side*17,dark=night?0x303949:0x786e66,base=night?0x42434f:0xb8a189;
  const width=12+rnd(seed)*10,length=16+rnd(seed+27)*18;
  const tower=night||i%4===0,h=night?24+floor(rnd(seed+8)*23)*3.2:9+floor(rnd(seed+8)*6)*3.25;
  const body=night?[0x424763,0x393b48,0x55404f][i%3]:[0xb2a799,0xa6aaa5,0x998d89][i%3];
  block(d,x,-.65,width+2,4.45,length+2,base,base,2.11);
  block(d,x,3.67,width+3.2,.33,length+3.2,dark,base);
  block(d,x,4.0,width,h-4,length,body,body,tower?2.12:2.0);
  const faceX=x-side*(width*.5+.04);
  if(night){
   const trim=i%3===0?0xee578e:i%3===1?0x6299e4:0x59c6c6;
   block(d,faceX-side*.06,4.12,.24,.115,length+1.75,trim,trim);
   if(i%3!==1)block(d+length*.43,faceX-side*.04,6,.20,h-8,.16,trim,trim);
   if(i%4===2)block(d,x,h-.22,width+.46,.20,length+.46,trim,trim);
  }
  if(tower){
   // Projecting fins and a setback break up the large glazed elevations.
   for(let z=-length*.43;z<length*.46;z+=5.5)block(d+z,faceX,4,.38,h-4,.28,dark,body);
   for(let y=9.8;y<h-.4;y+=night?9.6:6.5)block(d,x,y,width+.57,.34,length+.57,body,dark);
   const crown=night?4.4:2.1;
   block(d,x,h,width*.69,crown,length*.72,body,dark,2.11);
   if(night&&i%3===0){
    block(d,x,h+crown-.14,width*.70,.26,length*.73,i%2?0xc2937f:0x76adb5,dark);
    block(d,x,h+crown,.14,3.3,.14,dark,dark)
   }
  }else{
   for(let y=6.7;y<h-.4;y+=3.25){
    block(d,faceX,y,2.08,.22,length*.96,0xd3c2a9,0x997f70);
    block(d,faceX-side*.88,y+.16,.12,.67,length*.92,0xa1aaa2,0x9aa39b);
   }
   for(let z=-length*.42;z<length*.45;z+=6)block(d+z,faceX-side*.77,4,.29,h-4,.32,base,dark);
   block(d,x,h,width+.7,.32,length+.7,base,base)
  }
  // Shaded walkways have individual supports, deep shopfronts and a roof edge.
  for(let z=-length*.39;z<length*.4;z+=5.7)block(d+z,faceX-side*1.12,.1,.32,3.48,.42,base,dark);
  if(!night&&i%3===1)for(let z=-length*.35;z<length*.4;z+=6.5){
   const a=P(d+z-2.2,faceX,3),b=P(d+z+2.2,faceX,3);
   face(a,b,P(d+z+2.2,faceX-side*1.65,2.53),P(d+z-2.2,faceX-side*1.65,2.53),i%2?0x577671:0xb1785d);
  }
  // A service core, plant enclosure and low parapet remain visible above the roof.
  block(d+length*.19,x,h+.1,width*.26,2.6,length*.27,dark,dark);
  if(night||i%3===2){
   const bx=x+side*(width*.72+18),rearH=night?h*1.38:h*.86;
   block(d+16,bx,-2,width*1.21,rearH,length*1.22,night?0x353e50:0xa89b97,night?0x3e4b5c:0xa39286,2.13);
   block(d+16,bx,rearH-2,width*.78,3.15,length*.69,dark,dark)
  }
 }
 function bridgeTower(d){
  const color=bridge?0xb56e52:0x9a9185,dark=bridge?0x874e42:0x6e6862;
  for(const side of [-1,1]){
   const at=x=>(Wd+x)*side;
   block(d,at(1.65),-16,2.8,18,4.8,0x938e82,0x7c776e);
   // Closed, tapered sections retain thickness when seen along the deck.
   const rings=[[at(1.60),.5,1.08,1.51],[at(3.0),13.5,.88,1.36],[at(-4.6),40.5,.57,1.02]];
   for(let n=0;n<2;n++){
    const corners=([x,y,w,l])=>[P(d-l,x-w,y),P(d-l,x+w,y),P(d+l,x+w,y),P(d+l,x-w,y)];
    const lower=corners(rings[n]),upper=corners(rings[n+1]);
    for(let k=0;k<4;k++)face(lower[k],lower[(k+1)%4],upper[(k+1)%4],upper[k],k%2?dark:color)
   }
   block(d,at(-4.6),40.3,1.21,.31,2.13,0xbca08a,dark);
   lighting.box(d,at(1.25),0,1.8,37,2.7);
   for(let k=1;k<=7;k++)for(let dir of [-1,1]){
    const z=dir*(10+8*k),head=30.4+k*1.24;
    const x=at(-1.8-k*.38);
    beam(P(d,x,head),P(d+z,at(.22),1.0),.066,0xc7bca6,0xa79e92);
    block(d+z,at(.35),.63,.48,.68,1.19,0x8c8580,dark)
   }
  }
  block(d,0,35.4,14.0,1.20,2.18,color,dark);
 }
 function fixtures(i,d,side,tunnel){
  const x=Wd*side;
  if(tunnel){
   face(P(d,x+.57*side,.66),P(d,x+.57*side,10),P(d+4,x+.57*side,10),P(d+4,x+.57*side,.66),0x40454f,6,10,d+4,.66,d);
   span(d,d+4,x,0,9,9,0x353c45,8);
   span(d,d+4,x+side*.48,x*.74,6.9,9.01,0x48545d);
   if(i%5===0){
    block(d,x*.77,8.67,.44,.12,2.26,0xe5e3cf,0xa3aaa6);
    block(d,x*.98,2.4,.19,1.48,1.07,0x417067,0x31473d)
   }
  }else if(i%11===(side>0?4:0)){
   const y=7.1,post=x+side*1.0;
   block(d,post,.15,.23,.49,.23,0x7a7973,steel);
   beam(P(d,post,.42),P(d,post,y-.85),.077,0x8d928d,0x5c6567);
   beam(P(d,post,y-.85),P(d,post-side*.32,y-.28),.072,0x969a93,steel);
   beam(P(d,post-side*.32,y-.28),P(d,x-side*1.8,y+.08),.062,0x9da29e,steel);
   block(d,x-side*1.9,y,.76,.15,.36,steel,0x4c5154);
   block(d,x-side*1.91,y-.035,.56,.056,.29,night?0xffe1af:0xd5d1bc,night?0xf5deb7:0xaaa89d);
   lighting.box(d,post,.1,.18,7,.25)
  }
 }
 function barrier(d,side,elevated,tunnel){
  const x=Wd*side;
  if(elevated||tunnel){
   span(d,d+4,x+.33*side,x+.01*side,0,.33,0x8f8880,9);
   span(d,d+4,x+.01*side,x+.19*side,.33,.66,0xa09b8f,9);
   span(d,d+4,x+.19*side,x+.51*side,.66,.68,0xb9b4a5);
   span(d,d+4,x+.28*side,x+.28*side,.96,1.035,steel);
   if(ci%2===0)block(d,x+.28*side,.65,.10,.36,.12,steel,steel);
  }else{
   span(d,d+4,x+.40*side,x+.40*side,0,.17,0x968d7b);
   span(d,d+4,x+.41*side,x+1.24*side,.17,.17,0xb2a89a);
   // Galvanized W-beam with a folded lip and individual posts.
   const folds=[[.41,.11],[.46,.035],[.53,.125],[.59,.06],[.65,.095]];
   for(let k=0;k<4;k++){
    let a=folds[k],b=folds[k+1];
    span(d,d+4,x+a[1]*side,x+b[1]*side,a[0],b[0],[0x737779,0xa6a49b,0x707579,0xb2afa2][k],9)
   }
   block(d,x+.24*side,.12,.11,.57,.16,0x6c6b64,0x767874)
  }
  if(ci%5===2){
   const anchor=elevated?.64:.62;
   block(d,x-.017*side,anchor,.046,.105,.16,side>0?0xd88258:0xe3cc9f,0xc5bdaf)
  }
 }
 countryside();
 const distantEnd=ptr/9;
 for(let i=0;i<t.N;i++){
  first[i]=ptr/9;ci=i;const a=i*4,b=a+4,n=i/t.N;
  const tunnel=isTunnel(t,a+.01),town=n<.174||n>.896||(n>.51&&n<.69);
  const elevated=!tunnel&&(bridge?(n<.28||n>.84||n>.46&&n<.66):n>.734&&n<.85);
  span(a,b,-Wd,Wd,0,0,tunnel?0x161d25:road,0);
  if(!bridge&&(i===36||i===floor(t.N*.63)))observation(a,i===36?-1:1);
  if(elevated&&i%46===20)bridgeTower(a);
  if(i===0||i===15||i===floor(t.N*.50)||i===floor(t.N*.11))gantry(a,i===0||i===15);
  for(let side of [-1,1]){
   const x=Wd*side,coast=side===1&&n>.188&&n<.314||!town&&side<0&&n>.4&&n<.49;
   const waterfront=!night&&side<0&&(n<.13||n>.91||n>.41&&n<.51);
   barrier(a,side,elevated,tunnel);fixtures(i,a,side,tunnel);
   if(tunnel)continue;
   if(elevated){
    span(a,b,x+.52*side,x+.52*side,.02,-1.28,0x847c71);
    if(i%14===0)block(a,x*.69,-22,1.3,21.3,1.68,0x8e8d84,0x797b75);
   }else{
    const far=waterfront?6.0:coast?13:160;
    const walk=min(far,6.4);
    span(a,b,x+.29*side,x+walk*side,.11,.12,town||waterfront?(night?0x4c4c52:0xa59c8b):0x787767,9.12);
    if(far>walk){
     span(a,b,x+walk*side,x+far*side,.09,-.38,night?0x393c44:town?0x74715f:0x61694e,9.28);
     if(!night&&i%3===0){
      const verge=x+(walk+3.1+rnd(i+side)*3.0)*side;
      block(a,verge,.11,1.85,.36,3.5,0x9b917e,0x847c6e);
      cedar(a,verge,2.1+rnd(i+side)*1.45,.44)
     }
     if(!night&&town&&i%5===0)cedar(a+2,x+side*(49+rnd(i)*29),6+rnd(i+2)*6,.12)
    }
    if(waterfront){
     span(a,b,x+far*side,x+far*side,.12,-23,0x92846e,9);
     if(i%31===6){piers(a,side);sailing(a+8,x-23,1.43);sailing(a-5,x-41,1.18)}
     if(i%12===3)palm(a,x+side*3.45,7.0+rnd(i)*3.3)
    }else if(!town&&!night&&coast)hillside(a,b,side,Wd);
    else if((town||night)&&i%8===(side<0?6:2)){
     const near=Wd+15.6+rnd(i+side)*6.9;
     architecture(i,a,side*near,side);
     if(!night&&i%3===0)palm(a+6,x+side*4.42,5.8+rnd(i)*3.7);
    }else if(!night&&!town&&i%5===1)cedar(a,x+side*(12.6+rnd(i)*13),5.9+rnd(i-5)*8,.1);
   }
   if(i%9===0&&t.view(a+14).k*side<-.0048){
    const post=x+.65*side;
    block(a,post,.63,.09,1.38,.12,0x8c8a82,steel);
    face(P(a,post-.47,1.32),P(a,post+.47,1.32),P(a,post+.47,2.01),P(a,post-.47,2.01),0xe7c47d,3,1.7,1)
   }
  }
  const it=t.items.find(v=>v.d===a);
  if(it&&it.typ!=='cell'){
   const w=it.typ==='ramp'?2.94:2.61,h=it.typ==='ramp'?1.75:.048,k=it.typ==='ramp'?0xf29054:0x44d9df;
   const near=a-16,far=a-4;
   // Use road coordinates for the receiver. The fractional material ID interpolates
   // the ramp's height in metres so a wheel casts onto the inclined surface.
   function corner(d,x,level){V(P(d,x,level),(k&0xffff00)|round((.5+.5*it.x/Wd)*255),x,d,4+level*.01)}
   corner(near,it.x-w,.04);corner(near,it.x+w,.04);corner(far,it.x+w,h);
   corner(near,it.x-w,.04);corner(far,it.x+w,h);corner(far,it.x-w,h);
   if(it.typ==='ramp'){
    face(P(far,it.x-w,.025),P(far,it.x+w,.025),P(far,it.x+w,h),P(far,it.x-w,h),0x555454);
    for(let side of [-1,1])beam(P(near,it.x+w*side,.025),P(far,it.x+w*side,.035),.055,0x747b7c,steel);
   }
   for(let sign of [-1,1]){let x=it.x+w*sign;face(P(a-16,x,.028),P(a-4,x,.028),P(a-4,x,h),P(a-16,x,.059),0x393a3c)}
  }
 }
 first[t.N]=ptr/9;
 let vbo=gl.createBuffer();
 gl.bindBuffer(gl.ARRAY_BUFFER,vbo);gl.bufferData(gl.ARRAY_BUFFER,verts.subarray(0,ptr),gl.STATIC_DRAW);
 const tile=scene?.tile||surfaceTexture(),signs=scene?.signs||courseSigns();
 scene={first,vbo,track:t,distantEnd,tile,signs,sun,sky:horizonTexture,illumination:lighting.finish(),probe:makeStreetProbe()}
}
// Capture only the static course. Complete all six faces at one origin before
// exposing them to a car. No texture is read while attached for drawing.
const cubeViews=[
 [[0,0,-1],[0,-1,0],[1,0,0]],[[0,0,1],[0,-1,0],[-1,0,0]],
 [[1,0,0],[0,0,1],[0,1,0]],[[1,0,0],[0,0,-1],[0,-1,0]],
 [[1,0,0],[0,-1,0],[0,0,1]],[[-1,0,0],[0,-1,0],[0,0,-1]]
];
function makeStreetProbe(){
 const res=64,fbo=gl.createFramebuffer(),depth=gl.createRenderbuffer(),maps=[];
 gl.bindRenderbuffer(gl.RENDERBUFFER,depth);
 gl.renderbufferStorage(gl.RENDERBUFFER,gl.DEPTH_COMPONENT16,res,res);
 for(let i=0;i<2;i++){
  const map=gl.createTexture();maps.push(map);gl.bindTexture(gl.TEXTURE_CUBE_MAP,map);
  for(let j=0;j<6;j++)gl.texImage2D(gl.TEXTURE_CUBE_MAP_POSITIVE_X+j,0,gl.RGBA,res,res,0,gl.RGBA,gl.UNSIGNED_BYTE,null);
  gl.texParameteri(gl.TEXTURE_CUBE_MAP,gl.TEXTURE_MIN_FILTER,gl.LINEAR_MIPMAP_LINEAR);
  gl.texParameteri(gl.TEXTURE_CUBE_MAP,gl.TEXTURE_MAG_FILTER,gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_CUBE_MAP,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);
  gl.texParameteri(gl.TEXTURE_CUBE_MAP,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);gl.generateMipmap(gl.TEXTURE_CUBE_MAP)
 }
 return {res,fbo,depth,maps,read:0,face:0,tick:0,available:false,at:-1e5,enabled:true}
}
function drawWorld(s,cam,drivers=s.cars){
 const t=s.track,w=WP,n=t.N,{first,vbo,tile,signs,sun,illumination,probe}=scene;
 w.use();gl.bindBuffer(gl.ARRAY_BUFFER,vbo);
 for(let i=0;i<3;i++)w.a(['pos','shade','uv'][i],3,gl.FLOAT,false,36,12*i);
 for(const [unit,texture] of [[0,tile],[1,illumination.tex],[2,signs],[4,scene.sky]]){
  gl.activeTexture(gl.TEXTURE0+unit);gl.bindTexture(gl.TEXTURE_2D,texture)
 }
 gl.activeTexture(gl.TEXTURE0);
 const frame=t.view(s.me.d);
 gl.activeTexture(gl.TEXTURE5);gl.bindTexture(gl.TEXTURE_CUBE_MAP,probe.maps[probe.read]);
 gl.activeTexture(gl.TEXTURE0);w.u('useStreet',0);
 w.u('sun',...sun);w.u('sunRoad',(sun[0]*frame.c-sun[2]*frame.s)/sun[1],(sun[0]*frame.s+sun[2]*frame.c)/sun[1]);
 w.u('state',+(t.index===1),+(t.index===2),cam.y,s.me.turbo);w.u('hasSky',scene.sky?.available?1:0);
 w.u('halfRoad',t.width);w.u('size',t.L);
 function camera(p,r,u,f,lens){
  w.u('origin',p.x,p.y,p.z);w.u('rt',...r);w.u('up',...u);w.u('fw',...f);w.u('lens',...lens)
 }
 function scenery(start,len){
  gl.drawArrays(gl.TRIANGLES,0,scene.distantEnd);
  const a=mod(start,n),b=a+len;
  gl.drawArrays(gl.TRIANGLES,first[a],first[min(n,b)]-first[a]);
  if(b>n)gl.drawArrays(gl.TRIANGLES,first[0],first[b-n]-first[0])
 }
 const refresh=probe.enabled&&pref.quality>0&&!light&&
   (probe.face!==0||abs(s.me.d-probe.at)>24)&&++probe.tick%(probe.available?4:1)===0;
 if(refresh){
  if(probe.face===0){probe.at=s.me.d;probe.p=t.view(s.me.d,s.me.x,1.08)}
  gl.bindFramebuffer(gl.FRAMEBUFFER,probe.fbo);
  gl.framebufferRenderbuffer(gl.FRAMEBUFFER,gl.DEPTH_ATTACHMENT,gl.RENDERBUFFER,probe.depth);
  gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0,gl.TEXTURE_CUBE_MAP_POSITIVE_X+probe.face,probe.maps[1-probe.read],0);
  if(probe.face===0&&gl.checkFramebufferStatus(gl.FRAMEBUFFER)!==gl.FRAMEBUFFER_COMPLETE)probe.enabled=false;
  if(probe.enabled){
   gl.viewport(0,0,probe.res,probe.res);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
   for(let i=0;i<8;i++)w.u('car'+i,100,0,0,0);
   camera(probe.p,...cubeViews[probe.face],[1,1,0,0]);
   scenery(floor(probe.at/4)-28,56);
   if(++probe.face===6){
    probe.face=0;probe.read=1-probe.read;gl.bindTexture(gl.TEXTURE_CUBE_MAP,probe.maps[probe.read]);
    gl.generateMipmap(gl.TEXTURE_CUBE_MAP);probe.available=true
   }
  }
  gl.bindFramebuffer(gl.FRAMEBUFFER,null);gl.viewport(0,0,screenEl.width,screenEl.height)
 }
 gl.activeTexture(gl.TEXTURE5);gl.bindTexture(gl.TEXTURE_CUBE_MAP,probe.maps[probe.read]);
 gl.activeTexture(gl.TEXTURE0);w.u('useStreet',probe.available&&pref.quality>0&&!light?1:0);
 camera(cam.p,cam.r,cam.u,cam.f,cam.lens);
 for(let i=0;i<8;i++){
  const car=drivers[i],fade=cam.fades?.get(car);
  const y=car?car.y+car.ramp:0,height=fade?((1+y*1.4)/fade-1)/1.4:y;
  w.u('car'+i,car?car.x:100,car?mod(car.d,t.L):0,height,car?.slip||0)
 }
 const len=[69,95,122][pref.quality];
 const behind=!cam.grid?7:s.count>2?len-10:s.count>1?floor(len*.5):7;
 scenery(floor(s.me.d/4)-behind,len)
}
function poly(a,col){
 if(a.some(p=>!p))return;
 ctx.fillStyle=col;ctx.beginPath();for(let q of a)ctx.lineTo(q.x,q.y);ctx.closePath();ctx.fill()
}
// WebGL needs none of the compatibility sprites. Load only the cars in play.
const viewNames=['dl','tl','tail','tr','dr'];
const angles=viewNames.map(()=>carlist.map(()=>new Image)),tails=angles[2];
function loadAngle(k,id){
 const img=angles[k][id];
 assets.image(img,'media/'+viewNames[k]+id+'.webp').catch(()=>{});
 return img
}
function warmAngles(ids){
 for(const k of [2,1,3,0,4])for(const id of ids){
  const img=loadAngle(k,id);
  if(id===pref.car)lacquer2D.warm(id,k,img)
 }
}
function warmPlayers(cars){
 if(ready)return;
 for(const k of [2,1,3,0,4])for(const car of cars){
  if(car.dnf)continue;
  const id=car.model.i;
  lacquer2D.warm(id,k,loadAngle(k,id),car.livery.paint,car.i!==0)
 }
}
let aux={};
function slabTexture(night){
 let key=night?'road1':'road0';
 if(aux[key])return aux[key];
 let el=document.createElement('canvas');el.width=512;el.height=512;let g=el.getContext('2d'),px=g.createImageData(512,512),d=px.data;
 for(let y=0;y<512;y++)for(let x=0;x<512;x++){
  let i=4*(x+y*512),u=abs(x/128-floor(x/128)-.5);
  let a=(rnd(i+3)-.5)*8+sin(x*.437)*.64+sin(x*2.816)*.32+(u>.136&&u<.268?-1.8:.9);
  let l=4*cos(x*.036)+2*cos(x*.137)+9;
  d[i]=a+(night?27+l*.3:52+.84*l);d[i+1]=a+(night?32+l*.3:54+.66*l);d[i+2]=a+(night?49+l*.5:61+.48*l);d[i+3]=255
 }
 g.putImageData(px,0,0);return aux[key]=el
}
function tower(i,night){
 let key='tow'+(i%4)+night;
 if(aux[key])return aux[key];
 let el=document.createElement('canvas');el.width=110;el.height=295;
 let g=el.getContext('2d');
 g.fillStyle=night?'#161931':'#38304b';g.fillRect(0,0,110,295);
 g.fillStyle=night?'#282843':'#654959';g.fillRect(0,0,32,295);
 for(let y=6;y<295;y+=7)for(let x=3;x<109;x+=6){
  let v=rnd(y*400+x+i);
  g.fillStyle=v<.21?(v<.128?'#ffb478':'#76dffd'):(x<32?'#9f687e44':'#868eb54f');
  g.fillRect(x,y,4,3)
 }
 g.fillStyle=night?'#4de4ff':'#f28378';g.fillRect(34,2,2,293);g.fillRect(0,1,110,2);
 return aux[key]=el
}
function compatibilityCar(s,c,car){
 const t=s.track,q=c.project(t.view(car.d,car.x,car.y+car.ramp+(car.heave||0)+.58));
 if(!q||q.z<3||q.x<-W*.35||q.x>W*1.35)return null;
 const a=limit(round((car.slip+ang(t.view(car.d).h-c.y)+atan2(q.x-c.origin,c.focus))/.218),-2,2);
 let which=2-a,img=angles[which][car.model.i];
 if(!img.naturalWidth){img=tails[car.model.i];which=2}
 const w=q.k*(s.online&&car!==s.me?.83:1)*(which===2?3.72:abs(which-2)===2?5.01:4.65);
 const h=w*(img.naturalHeight||488)/(img.naturalWidth||640);
 return {a,q,which,img,w,h}
}
function fallbackRoad(s,c,group){
 const t=s.track,w=t.width,m=s.me,night=t.index===1;
 const p=(d,x,h)=>c.project(t.view(d,x,h));
 let start=floor(m.d/4)-4;
 let cloud=c.horiz+c.focus*c.pitch,sky=max(0,cloud-3);
 let water=ctx.createLinearGradient(0,sky,0,H);
 water.addColorStop(0,night?'#482659':'#d58471');water.addColorStop(.07,night?'#252043':'#67506a');water.addColorStop(1,'#192132');
 ctx.fillStyle=water;ctx.fillRect(0,sky,W,H);
 for(let i=0;i<58;i++){ctx.fillStyle='#ffca8333';ctx.fillRect((i*137.11)%W,sky+rnd(i)*.26*H,W*.035,1)}
 const line=(a,b,weight,color)=>{if(!a||!b)return;ctx.beginPath();ctx.moveTo(a.x,a.y);ctx.lineTo(b.x,b.y);ctx.lineWidth=weight;ctx.strokeStyle=color;ctx.stroke()};
 let surf=slabTexture(night);
 for(let i=start+(light?40:[52,67,95][pref.quality]);i>=start;i--){
  let a=i*4,b=a+4,ia=mod(i,t.N),f=ia/t.N,P=p(a,0,0);
  // The closest four-metre slab frequently crosses the camera. Clip its near
  // edge before projection instead of exposing the background below the HUD.
  if(!P||P.z<.65||!p(a,-w,0)||!p(a,w,0)){
   const visible=d=>{const m=p(d,0,0);return m&&m.z>=.65&&p(d,-w,0)&&p(d,w,0)};
   if(!visible(b))continue;
   let lo=a,hi=b;
   for(let j=0;j<8;j++){const mid=(lo+hi)*.5;if(visible(mid))hi=mid;else lo=mid}
   a=hi;P=p(a,0,0)
  }
  let bridge=t.index===2?(f>.176&&f<.51||f>.71&&f<.895):f>.714&&f<.868;
  let city=!bridge&&(f<.176||f>.895||night||f>.51&&f<.71);
  let tunnel=isTunnel(t,a);
  ctx.globalAlpha=limit(1.34-P.z*.0042,.29,1);
  function slab(x,X,y,Y,col){poly([p(a,x,y),p(a,X,Y),p(b,X,Y),p(b,x,y)],col)}
  for(let q of [-1,1]){
   const promenade=t.index!==2&&(q<0&&ia<60||q>0&&abs(ia-t.N*.63)<41);
   if(promenade&&(q<0&&ia===43||q>0&&ia===floor(t.N*.63))){
    const hub=p(a,q*48,25.5);
    if(hub){
     let r=24*hub.k;
     if(hub.x+r>0&&hub.x-r<W){
      for(let g of [-14,14])line(p(a,q*48+g,-6),hub,max(1.7,.93*hub.k),'#93394d');
      ctx.beginPath();ctx.arc(hub.x,hub.y,r,0,TAU);ctx.strokeStyle=night?'#2de7fa':'#ffcf89';ctx.lineWidth=max(.98,.51*hub.k);ctx.stroke();
      for(let g=0;g<24;g++){
       let f=g*TAU/24+s.elapsed*.044,X=hub.x+r*cos(f),Y=hub.y+r*sin(f);
       line(hub,{x:X,y:Y},max(.48,.115*hub.k),'#ffdaca9e');ctx.fillStyle=g%2?'#ff4c71':'#ffbb52';ctx.fillRect(X-hub.k,Y,2*hub.k,1.7*hub.k)
      }
     }
    }
   }
   if(!tunnel&&!city&&!night&&q>0&&(f<.315||f>.41&&f<.51)){
    slab(15,47,-4,19+4*sin(a*.07),'#384745');
    if(ia%2===1){
     const h=7+rnd(ia)*9;
     for(let g of [0,1,2]){
      let d=19+5*rnd(ia+8),r=h*(.235-.031*g),b=h*(.34+.16*g);
      poly([p(a,d-r,b),p(a,d,b+.55*h),p(a,d+r,b)],['#1b2a35','#20393a','#324e40'][g])
     }
    }
   }
   if(!tunnel&&!bridge&&!night&&i%6===3&&(q<0||city)){
    const x=q*15.8,h=6.7+rnd(i)*5.3,v=p(a,x,h);
    if(v&&v.x>-4*v.k&&v.x<W+4*v.k){
     line(p(a,x-.48,-4),v,max(1,v.k*.214),'#38252c');
     for(let k=0;k<9;k++){
      let z=k*2.4,l=3.05+.81*sin(i+k),dx=l*cos(z),dz=l*sin(z),y=h+.47*sin(z);
      poly([v,p(a+dz*.53,x+dx*.53,y+1.42),p(a+dz,x+dx,y-.88),p(a+dz*.51,x+dx*.45,y+.56)],k%2?'#263e36':'#192c32')
     }
    }
   }
   if(!tunnel&&city&&!promenade&&ia%4===0){
    let k=p(a,(18+rnd(i*q)*14)*q,-5);
    if(k){let ht=(9+rnd(i*q+444)*31)*k.k,width=12*k.k;
     if(k.x+width>0&&k.x-width<W)ctx.drawImage(tower(i+4,night),k.x-width*.49,k.y-ht,width,ht)}
   }
  }
  if(P.z>120||light&&P.z>82){
   const k=night?'#181d35':'#414350';
   slab(-w,w,0,0,k);
   for(let q of [-1,1])slab(q*w,q*w,0,1.12,night?'#49d2ee':'#304056');
   continue
  }
  let l=p(a,-w,0),r=p(a,w,0),L=p(b,-w,0),R=p(b,w,0);
  if(!l||!r||!L||!R)continue;
  slab(-w,w,0,0,night?'#252b3c':'#44454c');
  if(P.z<(light?40:82)&&r.x>l.x&&P.y>0){
   // Project each near strip in its own road frame. Adjacent strips share
   // their screen edge and sample the same texel at the join.
   const steps=min(32,max(1,Math.ceil(abs(l.y-L.y)/11)));
   ctx.save();ctx.beginPath();ctx.moveTo(l.x,l.y+.6);ctx.lineTo(r.x,r.y+.6);
   ctx.lineTo(R.x,R.y-.6);ctx.lineTo(L.x,L.y-.6);ctx.clip();
   let left=L,right=R;
   for(let j=steps-1;j>=0;j--){
    const d=a+(b-a)*j/steps,nearL=j?p(d,-w,0):l,nearR=j?p(d,w,0):r;
    if(!nearL||!nearR)continue;
    const x0=min(nearL.x,left.x),x1=max(nearR.x,right.x),top=min(left.y,right.y),bottom=max(nearL.y,nearR.y);
    if(bottom>0&&top<H&&bottom>=top){
     const rows=(b-a)*16/steps,row=mod(-i-1,8)*64+(steps-1-j)*rows;
     ctx.drawImage(surf,0,row,512,rows,x0,top-.57,x1-x0,max(1.1,bottom-top+1.14))
    }
    left=nearL;right=nearR
   }
   ctx.restore()
  }
  if(ia===0)for(let j=0;j<18;j++){
   for(let k=0;k<2;k++)poly([p(a+k*1.11,(j-9)*w/9,0),p(a+k*1.11,(j-8)*w/9,0),p(a+(k+1)*1.11,(j-8)*w/9,0),p(a+(k+1)*1.11,(j-9)*w/9,0)],(j+k)%2?'#eceff2':'#151628')
  }
  if(i%3===0)for(let x of [-4.6,0,4.6])slab(x-.083,x+.083,.01,.01,'#e6e6e8');
  if(tunnel){
   slab(-w,w,9,9,'#131c32');for(let q of [-1,1]){slab(q*w,q*w,1,9,'#242644');slab(q*w,q*w,2,2.18,'#42e6ff');slab(q*5,q*5.4,8.9,8.9,'#eeeaff')}
  }
  for(let q of [-1,1]){
   let x=q*w;
   slab(x,x-.52*q,0,0,i%2?'#e3473b':'#f5ebcb');slab(x-.75*q,x-.89*q,0,0,'#ebe5e3');
   slab(x,x,.03,1,'#191e33');slab(x,x,.43,.6,night?'#34f9ff':'#ffb44b');
   slab(x,x+.6*q,1,1,'#a4aaba');slab(x,x,1.4,1.5,'#171729');
   let k=p(a,x,1);
   if(!k||k.x< -W*.55||k.x>W*1.55)continue;
   if(i%2===0)line(k,p(a,x,1.46),max(1,.138*k.k),'#272238');
   if(i%7===0&&!tunnel){
    let v=p(a,x,8.51),lamp=p(a,x-2.55*q,8.58);if(!v||!lamp)continue;
    line(k,v,max(1,k.k*.12),'#202039');line(v,lamp,max(1,k.k*.133),'#383750');ctx.fillStyle=night?'#bafaff':'#fff2bb';ctx.fillRect(lamp.x-k.k*.4,lamp.y,k.k*.83,k.k*.198);
    glow(lamp.x,lamp.y,max(2,k.k*.91),'255,212,133',.49)
   }
   if(!tunnel&&bridge&&i%20===0){
    let tip=p(a,x,24),far=p(a,-x,24);
    line(k,tip,k.k*.9,'#5f4661');line(tip,far,k.k*.9,'#926c7d');
    for(let j=1;j<=6;j++)line(tip,p(a+j*6,x,1),max(1,k.k*.046),'#ffe3c1')
   }
   if(i%3===0&&q*t.view(a+15).k<-.0034){
    let A=p(a,x,2.74);if(A){
     let r=k.k;ctx.fillStyle='#171e32';ctx.fillRect(A.x-r,A.y-r*.67,r*2,r*1.6);
     line({x:A.x+q*r*.65,y:A.y-r*.51},{x:A.x-q*r*.59,y:A.y+.08*r},r*.25,'#ffcf26');
     line({x:A.x-q*r*.59,y:A.y+.08*r},{x:A.x+q*r*.65,y:A.y+.73*r},r*.25,'#ffcf26')
    }
   }
  }
  if(ia===10||ia===floor(t.N/2)){
   let a1=p(a,-w,7.2),b1=p(a,w,7.2);
   if(a1&&b1){line(a1,l,.41*P.k,'#191427');line(b1,r,.41*P.k,'#191427');line(a1,b1,1.73*P.k,'#151b2b');line(a1,b1,.097*P.k,'#f4c15a');
    ctx.font='italic 900 '+max(5,P.k*1.22)+'px sans-serif';ctx.textAlign='center';ctx.fillStyle='#ffd43c';ctx.fillText('天 駛',(a1.x+b1.x)/2,(a1.y+b1.y)*.5+P.k*.43)}
  }
  let it=t.items.find(r=>r.d===ia*4);
  if(it&&it.typ!=='cell'){
   for(let j=1;j<=3;j++){
    let y=it.typ==='ramp'?(3-j)*.73:0;
    poly([p(a-4*j-3,it.x-2.75,y),p(a-4*j-3,it.x+2.75,y),p(a-4*j,it.x+2.75,y),p(a-4*j,it.x-2.75,y)],it.typ==='pad'?'#16cadd':'#ff6d2a');
    poly([p(a-4*j-2,it.x-2.24,y+.04),p(a-4*j-2,it.x+2.24,y+.04),p(a-4*j,it.x,y+.04)],'#fffae7')
   }
  }
 }
 ctx.globalAlpha=1;
 for(let car of group){
  const view=compatibilityCar(s,c,car);if(!view)continue;
  const {a,q,which,img,w,h}=view;
  ctx.save();ctx.translate(q.x,q.y);
  ctx.globalAlpha=c.fades?.get(car)??1;
  let ground=q.k*(.7+car.y),grad=ctx.createRadialGradient(0,0,0,0,0,1);
  grad.addColorStop(0,'#070911fa');grad.addColorStop(.69,'#090914e6');grad.addColorStop(1,'#08081900');
  ctx.save();ctx.translate(0,ground);ctx.scale(q.k*(1.6+abs(a)*.22),q.k*.46);ctx.fillStyle=grad;ctx.fillRect(-1,-1,2,2);ctx.restore();
  ctx.rotate(car.lean*.66);if(img.naturalWidth)ctx.drawImage(lacquer2D.frame(car.model.i,which,car.livery.paint)||img,-w*.5,-h*.566,w,h);
  if(img.naturalWidth&&w>58){
   ctx.translate(-w*.5,-h*.566);
   plates.sprite(ctx,car.model.i,viewNames[which],car.livery.plate,w,h)
  }
  ctx.restore()
 }
}

// Lamp height, lamp half-width, rear plane, outlet height, outlet X anchors in metres.
const rearAnchors=[
 [.68,.696,2.31,.261,[-.775,-.608,.608,.775]],[.672,.607,2.19,.233,[-.66,.66]],
 [.749,.63,2.34,.246,[-.791,-.613,.613,.791]],[.654,.687,2.338,.228,[-.124,.124]],
 [.72,.65,2.04,.226,[-.113,.113]],[.73,.642,2.305,.26,[-.65,.65]],
 [.681,.623,2.21,.365,[-.312,.312]],[.706,.655,2.165,.237,[-.629,.629]],
 [.567,.732,2.36,.526,[-.515,.515]],[.652,.678,2.435,.34,[-.407,.407]],
 [.748,.676,2.31,.234,[-.742,-.584,.584,.742]],[.619,.592,1.89,.196,[.482,.574]],
 [.744,.656,2.302,.206,[-.092,.092]],[.665,.653,2.211,.493,[-.399,.399]],
 [.738,.664,2.146,.199,[-.541,.541]],[.764,.651,2.49,.226,[-.449,-.313,.313,.449]],
 [.602,.71,2.145,.229,[-.11,0,.11]],[.713,.806,2.238,.229,[-.392,.392]],
 [.708,.699,2.435,.719,[-.192,.192]],[.67,.728,2.22,.619,[0]],
 // The sixth value locates the light plane independently of the tailpipes.
 [.644,.651,2.2623,.227,[-.7038,.7038],2.276],[.749,.688,2.3925,.224,[-.8689,-.6558,.6558,.8689],2.352],
 [.795,.697,1.9932,.278,[-.113,.113],1.922],[.553,.689,2.3155,.354,[-.312,.312],2.229],
 [.61,.722,2.7538,.522,[-.4755,.4755],2.679]
];
const tagObstacles=new Map();
function messageBounds(){
 const boxes=[];
 for(const id of ['feat','centerMsg']){
  const el=$(id),message=el.textContent;
  if(!message)continue;
  let item=tagObstacles.get(id);
  if(!item||item.message!==message||item.width!==W||item.height!==H){
   item={message,width:W,height:H,box:el.getBoundingClientRect()};tagObstacles.set(id,item)
  }
  boxes.push(item.box)
 }
 return boxes
}
function coversMessage(boxes,x,y,w,h){
 return boxes.some(rect=>x<rect.right+5&&x+w>rect.left-5&&y<rect.bottom+4&&y+h>rect.top-4)
}
function drawEffects(s,c,group,dt){
 let m=s.me,t=s.track,now=s.elapsed;
 ctx.save();ctx.globalCompositeOperation='lighter';
 for(let a of t.items){
  if(a.typ!=='cell'||a.d-m.d>142||a.d<m.d-3)continue;
  let point=c.project(t.view(a.d-6,a.x,1.13+.19*sin(now*4)));
  if(!point||point.z<4.6)continue;
  let {x,y,k}=point;k*=.91;glow(x,y,k*1.86,'41,203,255',.61);
  ctx.save();ctx.translate(x,y);ctx.scale(k,k);
  ctx.lineWidth=.052;ctx.strokeStyle='#81feff';ctx.fillStyle='#0889c48a';ctx.beginPath();ctx.moveTo(0,-.77);ctx.lineTo(.57,0);ctx.lineTo(0,.77);ctx.lineTo(-.57,0);ctx.closePath();ctx.fill();ctx.stroke();
  ctx.fillStyle='#dfffff';ctx.fill(new Path2D('M.16 -.52L-.26 .05H-.048L-.142 .491L.26 -.12H.05Z'));ctx.restore();
 }
 for(let car of group){
  let own=car===m;if(!ready&&!own&&car.d-m.d>24)continue;
  if(!own&&(car.offline||c.fades?.has(car)))continue;
  const mark=rearAnchors[car.model.i];
  const pose=ready?carPose(t,car,c):null,sprite=ready?null:compatibilityCar(s,c,car);
  const toSprite=sprite&&plates.projection(viewNames[sprite.which],sprite.w,sprite.h,car.model.i);
  const loc=(x,h,d)=>{
   if(!ready){
    if(!sprite)return null;
    const {w,h:height,q}=sprite,[a,b]=toSprite(-x,-d,h),dx=a-w*.5,dy=b-height*.566;
    const lean=car.lean*.66;
    return {x:q.x+dx*cos(lean)-dy*sin(lean),y:q.y+dx*sin(lean)+dy*cos(lean),k:q.k,z:q.z}
   }
   const q=pose.mat([1,0,0]),r=pose.mat([0,1,0]),z=pose.mat([0,0,1]),v=bodyMount(t,car,-x,-d,h);
   return c.project({x:pose.a.x+dot(v,q),y:pose.a.y+dot(v,r),z:pose.a.z+dot(v,z)})
  };
  if(car.turbo>.07){
   const tail=mark[4];
   for(const x of tail){
    const at=loc(x,mark[3],-mark[2]),tip=loc(x,mark[3]-.054,-mark[2]-.14-1.41*car.turbo);
    if(!at||!tip||at.z<1.7)continue;
    const w=at.k*(tail.length>2?.075:tail.length===1?.164:.106);
    glow(at.x,at.y,w*5.36,'19,136,255',car.turbo*.86);
    ctx.fillStyle='rgba(24,111,255,'+car.turbo+')';ctx.beginPath();ctx.moveTo(at.x-w,at.y);ctx.lineTo(at.x+w,at.y);
    ctx.lineTo(tip.x,tip.y+w*.57*sin(now*61));ctx.fill();
    glow(at.x,at.y,w*1.53,'113,239,255',car.turbo)
   }
  }
  for(let side of [-1,1]){
   let p=loc(side*mark[1],mark[0],-(mark[5]??(mark[2]-.082)));
   if(!p||p.z<2.4)continue;
   if(ready||car.drift||car.braking)glow(p.x,p.y,p.k*(car.drift||car.braking?.63:.378),'255,19,18',car.drift||car.braking?.68:.237);
   if(own&&car.drift>0&&s.sparks.length<78&&dt>0){
    let a=loc(side*.94,.142,-1.52);if(a)s.sparks.push({x:a.x,y:a.y,vx:side*115-car.slip*411,vy:175+Math.random()*153,life:.43,r:15+Math.random()*19})
   }
  }
 }
 for(let v of s.sparks){v.life-=dt;v.x+=v.vx*dt;v.y+=dt*v.vy;v.r+=dt*132;glow(v.x,v.y,v.r,'175,198,246',max(0,v.life*.36))}
 s.sparks=s.sparks.filter(v=>v.life>0);
 if(m.turbo>.04||m.v>72){
  ctx.save();ctx.translate(W/2,H*.42);ctx.scale(W,H);
  for(let i=0;i<44;i++){
   let f=mod(now*(1.5+rnd(i)*.75)+rnd(-i),1),ang=rnd(i+451)*TAU,r=.325+.298*f;
   let d=(.033+.119*m.turbo)*f;ctx.strokeStyle='rgba(126,223,255,'+(.086+.77*m.turbo)*f+')';ctx.lineWidth=.0006+rnd(i)*.0018;ctx.beginPath();ctx.moveTo(cos(ang)*r,sin(ang)*r);ctx.lineTo(cos(ang)*(r+d),sin(ang)*(r+d));ctx.stroke()
  }
  ctx.restore()
 }
 ctx.restore();
 if(s.online)return drawDriverTags(s,c,group);
 const labels=[],messages=messageBounds();
 for(const car of group.slice().sort((a,b)=>a.d-b.d)){
  if(car===m||car.d<m.d+5||car.d>m.d+63||car.finish!==null)continue;
  const v=c.project(t.view(car.d,car.x,car.y+car.ramp+1.96));
  if(!v||v.x<3||v.x>W-3)continue;
  const y=[v.y,v.y-23,v.y-46].find(y=>y>=H*.17&&!coversMessage(messages,v.x-20,y-17,40,20)&&
    !labels.some(p=>abs(p.x-v.x)<43&&abs(p.y-y)<20));
  if(y===undefined)continue;
  labels.push({x:v.x,y});
  ctx.textAlign='center';ctx.font='italic 700 '+limit(12+v.k*.07,13,18)+'px Dash';
  ctx.fillStyle='#101226c9';ctx.fillRect(v.x-20,y-17,40,20);
  ctx.fillStyle='white';ctx.fillText((1+s.cars.filter(z=>z.d>car.d).length)+'  '+(car.model.id||car.model.name.slice(0,3)),v.x,y-2)
 }
}

// Plates identify real drivers in both racing and free roam. Give the nearest
// car the first row and suppress distant tags if they would obscure the road.
function drawDriverTags(s,cam,group){
 if(s.count>0||s.over)return;
 const rows=[],messages=messageBounds(),size=limit(round(min(W,H)*.032),13,17),h=size+7;
 ctx.save();ctx.font='700 '+size+'px Dash, sans-serif';
 ctx.textAlign='center';ctx.textBaseline='middle';
 for(let i=group.length-1;i>=0;i--){
  const car=group[i];
  if(car===s.me||car.dnf||car.d-s.me.d>78||cam.fades?.has(car))continue;
  const p=cam.project(s.track.view(car.d,car.x,car.y+car.ramp+1.8));
  if(!p||p.x<0||p.x>W||p.y>H*.74)continue;
  const text=car.livery.plate+(car.offline?'  離線':'');
  const w=Math.ceil(ctx.measureText(text).width)+17;
  const x=limit(round(p.x-w/2),5,W-w-5);
  let y=round(p.y)-h-4;
  const floorY=max(H*.19,y-2*(h+3));
  while(y>=floorY&&(coversMessage(messages,x,y,w,h)||rows.some(r=>x<r.x+r.w+4&&x+w+4>r.x&&abs(y-r.y)<h+3)))y-=h+3;
  if(y<floorY)continue;
  rows.push({x,y,w});
  ctx.fillStyle='#080f1fe8';ctx.fillRect(x,y,w,h);
  ctx.fillStyle=car.offline?'#ffa462':car.livery.paint;ctx.fillRect(x,y,4,h);
  ctx.fillStyle=car.offline?'#ffd4ad':'#fff';ctx.fillText(text,x+w/2+2,y+h/2)
 }
 ctx.restore()
}
