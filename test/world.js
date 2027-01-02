"use strict";
const envV=`precision highp float;
attribute vec3 pos,shade,uv;
uniform vec3 origin,rt,up,fw;
uniform vec4 lens,bodySide,bodyUp,bodyForward;
varying vec3 localPoint;
varying vec3 color,info,worldPos;
varying float depth;
void main(){
 vec3 v=uv.z>10.5?pos:pos-origin;
 vec4 point=vec4(pos,1.);
 localPoint=vec3(dot(bodySide,point),dot(bodyUp,point),dot(bodyForward,point));
 worldPos=pos;depth=dot(v,fw);color=shade;info=uv;
 gl_Position=vec4(vec2(dot(v,rt),dot(v,up))*lens.xy+depth*lens.zw,depth*.99993-.18,depth);
 if(uv.z>10.5)gl_Position.z=depth*.999999;
}`;
const envF=`precision highp float;
varying vec3 color,info,worldPos;
varying float depth;
uniform vec4 state;
uniform sampler2D vehicleShadowAtlas;
uniform vec4 shadowX[8],shadowY[8],shadowZ[8],shadowCars[8];
uniform vec3 origin,sun;
uniform vec2 sunRoad;
uniform vec4 roadFrame;
varying vec3 localPoint;
uniform vec4 lightPower,lampMount;
// Nearest rival headlights and rear glow, in world metres and real chassis heading.
uniform vec4 rivalLamp[4],rivalForward[4],rivalRear[4];
uniform vec3 rivalUp[4];
uniform float rivalLampCount;
uniform vec4 outlets;
uniform vec3 wheels;
uniform vec2 bulbSize;
uniform sampler2D surface,lightMap,signMap,skyPlate,coastMirror,districtMap;
uniform vec4 mirrorInfo;
uniform float size,halfRoad,useStreet,hasSky;
uniform float realism,worldDetail,routeOpen;
uniform vec4 raceWeather; // enabled, cloud cover, haze, rain
uniform vec3 railLight; // constant pavement GB, unobstructed solar strength
uniform vec3 raceSkyLow,raceSkyHigh;
uniform float raceSkySeed,raceExposure;
uniform samplerCube streetEnv;
float hash(vec2 p){vec3 v=fract(vec3(p.xyx)*.1031);v+=dot(v,v.yzx+33.33);return fract((v.x+v.y)*v.z);}
float band(float d,float r,float aa){return 1.-smoothstep(r,r+aa,abs(d));}
// Project barrier()'s section onto the receiving pavement. The metric
// light vector is interpolated along the road, independent of the camera.
float railShadow(float edge,float dx,float dz,float z,float deck){
 if(dx<=.04)return 0.;
 float pen=.056+.0014*depth;
 float lo=.41*dx-.11,hi=max(.59*dx-.06,.65*dx-.095);
 float beam=smoothstep(lo-pen,lo+pen,edge)-smoothstep(hi-pen,hi+pen,edge);
 if(deck>.5){
  // Solid sloped parapet, then daylight below the steel top rail.
  float wall=max(.33*dx-.01,.66*dx-.19);
  lo=.96*dx-.28;hi=1.035*dx-.28;
  beam=max(1.-smoothstep(wall-pen,wall+pen,edge),
   smoothstep(lo-pen,lo+pen,edge)-smoothstep(hi-pen,hi+pen,edge));
 }
 if(depth<46.){
  // Back-project to the row of posts. Filter thin shadows before they
  // become subpixel in the distance, especially at grazing light angles.
  float spacing=mix(4.,8.,deck),slope=max(dx,.18),inset=mix(.24,.28,deck);
  float height=(edge+inset)/slope;
  float offset=mod(z+dz*height+spacing*.5,spacing)-spacing*.5;
  float width=mix(.08,.06,deck)+min(.13,.05*abs(dz)/slope);
  float aa=.045+depth*depth*.00034;
  float post=smoothstep(-width-aa,-width+aa,offset)-smoothstep(width-aa,width+aa,offset);
  post*=smoothstep(mix(.12,.65,deck)-.045,mix(.12,.65,deck)+.045,height);
  post*=1.-smoothstep(mix(.69,1.01,deck)-.045,mix(.69,1.01,deck)+.045,height);
  beam=max(beam,post*(1.-smoothstep(19.,46.,depth)));
 }
 return beam*smoothstep(.04,.32,dx);
}
vec3 haze(){
 if(raceWeather.x>.5)return raceSkyLow;
 return mix(mix(vec3(.87,.63,.55),vec3(.14,.19,.31),state.x),vec3(.72,.78,.81),state.y);
}
// Use the original bay art for distant clouds and shore only. A continuous
// angular mapping keeps it fixed to the world as cameras and paint probes turn.
vec3 skySample(vec3 ray,float blur){
 if(raceWeather.x>.5){
  float elev=max(0.,ray.y),high=smoothstep(-.035,.84,ray.y);
  vec3 air=mix(raceSkyLow,raceSkyHigh,high);
  float glow=pow(max(0.,dot(ray,sun)),7.);
  vec3 solar=mix(vec3(1.,.73,.42),vec3(.55,.67,.91),state.x);
  air+=solar*glow*(.14+.17*(1.-state.x))*(1.-raceWeather.y*.78);
  // Existing mip-filtered noise tile, world-angular cloud projection and
  // seeded drift. No new sky image or repeated fixed sunset photograph.
  vec2 cloudUV=ray.xz/(.22+elev)*.12+vec2(raceSkySeed*.047,raceSkySeed*.071);
  float broad=texture2D(surface,cloudUV,blur*.36).b;
  float detail=texture2D(surface,cloudUV*2.21+vec2(.17,.43),blur*.35).g;
  float field=.72*broad+.28*detail,threshold=mix(.70,.30,raceWeather.y);
  float clouds=smoothstep(threshold-.085,threshold+.10,field)*smoothstep(-.05,.062,ray.y);
  vec3 bright=mix(vec3(.91,.93,.94),vec3(.135,.18,.26),state.x);
  bright=mix(bright,vec3(.44,.49,.56)*(1.-state.x*.62),raceWeather.w*.78);
  vec3 shaded=mix(air*.65,bright,.59+.36*smoothstep(.30,.64,field));
  air=mix(air,shaded,clouds*(.74+.25*raceWeather.y));
  float disc=smoothstep(.99953,.99984,dot(ray,sun))*(1.-clouds)*smoothstep(.03,.12,ray.y);
  air=mix(air,mix(vec3(1.,.94,.78),vec3(.79,.86,1.),state.x),disc*(1.-raceWeather.z*.83));
  return mix(air,raceSkyLow,raceWeather.z*.48*(1.-high*.4));
 }
 if(hasSky<.5){
  float high=smoothstep(-.015,.73,ray.y);
  vec3 dusk=mix(vec3(.94,.50,.31),vec3(.17,.22,.39),high);
  vec3 night=mix(vec3(.29,.13,.38),vec3(.036,.055,.129),high);
  return mix(dusk,night,state.x);
 }
 float az=atan(ray.x,ray.z);
 float altitude=atan(ray.y,length(ray.xz));
 // Only the sun-facing sector contains the photographed harbour. Linear
 // azimuth gives it a fixed angular scale even as the racing camera turns.
 float front=1.-smoothstep(.65,.94,abs(az));
 // The original panorama ends below the zenith. Fade the last real cloud
 // band before its edge could stretch into vertical columns on a rising camera.
 vec3 zenith=vec3(.132,.157,.258)+vec3(.042,.020,.015)*max(0.,dot(ray.xz,normalize(sun.xz)));
 zenith*=1.-.12*smoothstep(.68,1.55,altitude);
 vec3 sky;
 if(front>0.){
  sky=texture2D(skyPlate,vec2(.506+.395*az,2.*clamp(.472-altitude*.59,.012,.48)),blur).rgb;
  sky=mix(sky,zenith,smoothstep(.58,.765,altitude));
 }
 if(front<1.){
  // Side and rear skies borrow open clouds only. Their lower atmosphere
  // meets actual distant land, not foreground palms or a repeated sun.
  float folded=1.-abs(2.*fract(az/3.141593+.23)-1.);
  float cloudU=.205+.33*folded;
  vec3 cloud=texture2D(skyPlate,vec2(cloudU,2.*clamp(.341-altitude*.53,.012,.365)),blur).rgb;
  float toward=.5+.5*dot(ray.xz,normalize(sun.xz));
  cloud*=mix(vec3(.76,.82,.98),vec3(.99,.96,.89),toward);
  vec3 lowSky=mix(vec3(.59,.46,.52),vec3(.96,.60,.43),toward);
  vec3 side=mix(lowSky,cloud,.21+.79*smoothstep(-.02,.30,altitude));
  side=mix(side,zenith,smoothstep(.43,.607,altitude));
  if(front>0.)sky=mix(side,sky,front);else sky=side;
 }
 float twilight=smoothstep(.18,.9,sky.r);
 vec3 neon=vec3(sky.r*.28+sky.b*.09,sky.g*.16+sky.b*.09,sky.b*.46+sky.r*.36);
 neon+=vec3(.004,.012,.039)+vec3(.07,.015,.069)*twilight;
 vec3 dusk=mix(sky,neon,state.x);
 // The shared legacy sky/reflection grade leaves bright sun/cloud cores intact.
 // Dynamic weather took the earlier branch, with its own sun and haze.
 float core=smoothstep(.72,.98,sky.g);
 vec3 coast=mix(sky*vec3(.93,.93,.98),vec3(.50,.53,.62),.10*(1.-core));
 return mix(dusk,mix(coast,sky,core),state.y);
}
vec3 skyColor(vec3 ray){return skySample(ray,0.);}
// Night key lights are the real masts: one row per side, 44 m apart, the right
// row 16 m further on. The lap length is no multiple of 44, so honour the seam.
vec2 mastA,mastB,mastPower;
// y fades out where the last mast of a lap hands over to the first one.
vec2 mastOffset(float z,float phase){
 float s=z-phase-44.*clamp(floor((z-phase)/44.+.5),0.,floor((size-4.-phase)/44.));
 float next=z-phase-size,nearer=abs(next)-abs(s);
 return vec2(nearer<0.?next:s,smoothstep(0.,5.,abs(nearer)));
}
float mastFall(vec2 toward){float q=1.+dot(toward,toward);return 1./(q*sqrt(q));}
void mastKeys(vec2 at,float open){
 vec2 a=mastOffset(at.y,0.),b=mastOffset(at.y,16.);
 mastA=vec2(1.9-halfRoad-at.x,-a.x)/7.1;
 mastB=vec2(halfRoad-1.9-at.x,-b.x)/7.1;
 mastPower=vec2(mastFall(mastA)*a.y,mastFall(mastB)*b.y);
 mastPower*=.84*open/(mastPower.x+mastPower.y+.075);
}
// Signed-distance silhouettes of tire contact and three clipped body height slabs, rasterized from
// the actual original far mesh of each car (no collider-box approximation).
vec4 silhouette(float model,vec2 xy){
 vec2 px=xy/.075+vec2(24.,40.);
 if(model<0.||model>26.){float d=length(max(abs(xy)-vec2(.45,1.48),0.))-.45;float mask=clamp(.5-d/.9,0.,1.);return vec4(0.,mask,mask*.9,0.);}
 if(any(lessThan(px,vec2(.5)))||any(greaterThan(px,vec2(47.5,79.5))))return vec4(0.);
 vec2 tile=vec2(mod(model,8.),floor(model/8.))*vec2(48.,80.);
 return texture2D(vehicleShadowAtlas,(tile+px)/vec2(384.,320.));
}
vec2 shadowUV(vec3 base,vec3 ray,float z,float halfH,out float hit){
 float dz=ray.z;
 // A near-horizontal local ray (banked or rolled car) can travel within
 // a slab instead of crossing its center plane. Keep a finite projected sample.
 if(abs(dz)<.025){
  hit=abs(z-base.z)<=halfH?max(0.,-dot(base.xy,ray.xy)/max(.001,dot(ray.xy,ray.xy))):-1.;
 }else{
  hit=(z-base.z)/dz;
  if(hit<0.&&abs(z-base.z)<=halfH)hit=0.;
 }
 return base.xy+ray.xy*max(0.,hit);
}
float slabCoverage(float sdf,float hit,float width){
 return (1.-step(14.,hit))*step(-.02,hit)*smoothstep(.5-width,.5+width,sdf);
}
float carProjection(float model,vec3 base,vec3 ray,float width){
 // Two projected silhouettes: broad sill/bonnet and actual narrower cabin.
 // The roof shape captures the difference from a swept box while bounding
 // fragment cost. The taller SUVs use their actual upper mask.
 float a,b;
 vec2 pa=shadowUV(base,ray,.42,.42,a);
 vec2 pb=shadowUV(base,ray,model==22.||model==25.?1.39:1.05,.42,b);
 vec4 low=silhouette(model,pa),top=silhouette(model,pb);
 return max(slabCoverage(low.g,a,width),slabCoverage(max(top.b,top.a),b,width));
}
float shadow(vec4 car,vec4 ax,vec4 ay,vec4 az,vec2 coords,float surfaceHeight){
 if(car.x>=9000.)return 0.;
 float dz=routeOpen>.5?coords.y-car.y:mod(coords.y-car.y+size*.5,size)-size*.5;
 vec2 delta=vec2(coords.x-car.x,dz);
 float h=clamp(car.z-surfaceHeight,0.,7.);
 if(max(abs(delta.x),abs(delta.y))>9.+h*1.25)return 0.;
 vec4 p=vec4(worldPos,1.);
 vec3 base=vec3(dot(ax,p),dot(ay,p),dot(az,p));
 float model=car.w;
 vec3 vertical=vec3(ax.y,ay.y,az.y);
 float contactHit;
 vec2 contact=shadowUV(base,vertical,.21,.21,contactHit);
 vec4 contactMask=silhouette(model,contact);
 // Soft underbody penumbra and tighter tire cores from actual source tread
 // contact patches, not four generic fixed wheel circles.
 float bodyAO=slabCoverage(contactMask.g,contactHit,min(.48,.35+.045*h))*.72/(1.+h*2.);
 float tireAO=slabCoverage(contactMask.r,contactHit,min(.43,.23+.035*h))*.94/(1.+h*3.4);
 float ao=max(bodyAO,tireAO);
 if(state.x>.5){
  // Existing road-light vectors transformed to the actual car's 3D basis.
  vec2 axis=normalize(roadFrame.xy);
  vec3 lightA=normalize(vec3(axis.x*mastA.x+axis.y*mastA.y,1.,-axis.y*mastA.x+axis.x*mastA.y));
  vec3 lightB=normalize(vec3(axis.x*mastB.x+axis.y*mastB.y,1.,-axis.y*mastB.x+axis.x*mastB.y));
  vec3 a=vec3(dot(ax.xyz,lightA),dot(ay.xyz,lightA),dot(az.xyz,lightA));
  vec3 b=vec3(dot(ax.xyz,lightB),dot(ay.xyz,lightB),dot(az.xyz,lightB));
  float projectedShade=(mastPower.x*carProjection(model,base,a,min(.48,.35+.035*h))+mastPower.y*carProjection(model,base,b,min(.48,.35+.035*h)))/(1.+h*.28);
  return max(ao,projectedShade);
 }
 vec3 ray=vec3(dot(ax.xyz,sun),dot(ay.xyz,sun),dot(az.xyz,sun));
 return max(ao,.40*carProjection(model,base,ray,min(.48,.32+.04*h))/(1.+h*.28));
}
float driverShadows(vec2 coords,float height){
 float v=0.;
 for(int i=0;i<8;i++){
  if(shadowCars[i].x<9000.)v=max(v,shadow(shadowCars[i],shadowX[i],shadowY[i],shadowZ[i],coords,height));
 }
 return v;
}
// Light arriving at the road from what stands beside it. The masts are spots at
// lamp height; shopfronts and neon are read from the baked map where the
// mirrored ray meets the building line. Both fade to nothing between emitters.
vec3 neonColour(vec4 lit){return vec3(.50,.315,.155)*lit.g+vec3(.055,.30,.42)*lit.b+vec3(.50,.075,.27)*lit.a;}
vec3 nightMirror(vec2 at,vec3 ray){
 float bend=(mod(at.y-roadFrame.w+size*.5,size)-size*.5)*roadFrame.z;
 vec2 axis=normalize(vec2(roadFrame.x-roadFrame.y*bend,roadFrame.y+roadFrame.x*bend));
 vec2 level=vec2(ray.x*axis.x-ray.z*axis.y,ray.x*axis.y+ray.z*axis.x);
 float rise=max(ray.y,.035),reach=7.1/rise;
 vec2 along=normalize(level+vec2(.0001)),across=vec2(-along.y,along.x),hit=at+level*reach;
 vec2 lobe=1./vec2(.35+.050*reach,min(7.,.20*reach/rise));
 float z=mod(hit.y,size);
 vec2 rowA=mastOffset(z,0.),rowB=mastOffset(z,16.);
 vec2 a=vec2(hit.x+halfRoad-1.9,rowA.x),b=vec2(hit.x-halfRoad+1.9,rowB.x);
 a=vec2(dot(a,across),dot(a,along))*lobe;b=vec2(dot(b,across),dot(b,along))*lobe;
 vec3 sum=vec3(1.7,1.32,.84)*(rowA.y*exp(-dot(a,a))+rowB.y*exp(-dot(b,b)))*(1.-smoothstep(70.,150.,reach));
 float wall=(halfRoad+8.-sign(level.x)*at.x)/max(abs(level.x),.02),high=rise*wall,far=level.y*wall;
 vec4 lit=texture2D(lightMap,vec2(level.x>0.?.95:.05,(at.y+far)/size),1.2);
 return sum+neonColour(lit)*2.6*exp(-high*high*.035)*(1.-smoothstep(40.,120.,abs(far)));
}
// Chassis space X points right, Y up and Z forward. Distances are metres.
vec3 vehicleLight(){
 if(lightPower.w<.5||localPoint.z>48.||localPoint.z< -12.||abs(localPoint.x)>18.)return vec3(0.);
 float z=localPoint.z-lampMount.x;
 if(z>0.&&lightPower.x>.001){
  float inv=1./max(1.1,z);
  // The outer reflector spreads across the verge; the horizontal upper
  // cutoff keeps a bank, wall, or rising/leaning chassis visibly distinct.
  float slope=(localPoint.y-lampMount.y)*inv;
  float x=abs(localPoint.x),pan=(x-bulbSize.x)*inv;
  float edge=1.-smoothstep(.22,.55,abs(pan-.075));
  float hot=1.-smoothstep(.06,.25,abs(pan-.035));
  float cutoff=1.-smoothstep(-.021,.006,slope);
  float vertical=smoothstep(-.59,-.15,slope);
  float reach=1./(1.+.00155*z*z);
  return vec3(.305,.336,.355)*lightPower.x*(.38*edge+.62*hot)*vertical*cutoff*reach;
 }
 float back=-localPoint.z-lampMount.z,dx=abs(localPoint.x);
 if(back< -1.2||back>9.)return vec3(0.);
 float torus=dx-lampMount.w,up=localPoint.y-bulbSize.y;
 float brakes=lightPower.y/(1.+torus*torus*1.7+up*up*3.1+back*back*.59);
 float trail=-localPoint.z-outlets.w-.85;
 float jetX=min(abs(localPoint.x-outlets.x),abs(localPoint.x-outlets.y)),jetY=localPoint.y-outlets.z;
 float boost=lightPower.z/(1.+jetX*jetX*2.9+jetY*jetY*6.2+trail*trail*.74);
 float outward=smoothstep(-1.2,.3,back);
 return outward*(vec3(.48,.029,.011)*brakes+vec3(.024,.35,.68)*boost);
}
vec3 rivalVehicleLight(){
 vec3 glow=vec3(0.);
 for(int i=0;i<4;i++){
  if(float(i)>=rivalLampCount)break;
  vec3 delta=worldPos-rivalLamp[i].xyz;
  vec3 f=rivalForward[i].xyz;
  float z=dot(delta,f);
  if(z>0.&&z<48.&&rivalLamp[i].w>.001){
   vec3 right=normalize(cross(rivalUp[i],f));
   float x=abs(dot(delta,right)),inv=1./max(1.1,z),pan=(x-rivalForward[i].w)*inv;
   float slope=dot(delta,rivalUp[i])*inv;
   float beam=(.38*(1.-smoothstep(.22,.55,abs(pan-.075)))+.62*(1.-smoothstep(.06,.25,abs(pan-.035))))*smoothstep(-.59,-.15,slope)*(1.-smoothstep(-.021,.006,slope))/(1.+.00155*z*z);
   glow+=vec3(.305,.336,.355)*rivalLamp[i].w*beam;
  }
  vec3 back=worldPos-rivalRear[i].xyz;
  float behind=-dot(back,f);
  if(behind> -1.2&&behind<9.)glow+=vec3(.48,.029,.011)*rivalRear[i].w*smoothstep(-1.2,.3,behind)/(1.+dot(back,back)*.65);
 }
 return glow;
}
void main(){
 float m=info.z,night=state.x;
 if(m>10.5){gl_FragColor=vec4(skyColor(normalize(worldPos)),1.);return;}
 if(mirrorInfo.x<-.5&&(m>4.5&&m<5.5||worldPos.y<mirrorInfo.y))discard;
 vec3 c=color;float receiver=.0;
 if(night>.5&&m<4.5)mastKeys(info.xy,m<.5?step(.09,color.r):1.);
 float fog=1.-exp(-max(0.,depth-48.)*mix(.0021,.0033,night));
 if(realism>.5)fog=1.-exp(-max(0.,depth-26.)*mix(.0019,.0027,night));
 if(m<-.5){
  // 測試場地面：每 10 公尺細線、50 公尺粗線；油漆標記（m<-1.5）不畫格線
  float pore=texture2D(surface,worldPos.xz*.31).r*.6+texture2D(surface,worldPos.xz*.037).g*.4;c*=.82+.34*pore;
  if(m>-1.5){float aa=clamp(depth*.0011,.012,.5);vec2 a10=abs(mod(info.xy+5.,10.)-5.),a50=abs(mod(info.xy+25.,50.)-25.);
   float thin=max(1.-smoothstep(.04,.04+aa,a10.x),1.-smoothstep(.04,.04+aa,a10.y))*(1.-smoothstep(60.,190.,depth)),wide=max(1.-smoothstep(.11,.11+aa,a50.x),1.-smoothstep(.11,.11+aa,a50.y))*(1.-smoothstep(260.,700.,depth));
   c=mix(c,vec3(.74,.78,.80),max(.34*thin,.62*wide));}
  c*=1.-.86*driverShadows(info.xy,0.);receiver=.8;
 }else if(m<.5){
  if(railLight.x>0.&&color.r>.09)c.gb=railLight.xy;
  float x=info.x,z=info.y,y=abs(x)/halfRoad;
  float aa=clamp(depth*.00072,.012,.29);
  vec4 stone=texture2D(surface,info.xy*.48);
  vec2 paving=texture2D(surface,info.xy*vec2(.095,.037)).gb;
  float patch=paving.x;
  float seat=abs(fract(x/4.6+.5)-.5)*4.6;
  float tire=band(seat-.94,.20,.42);
  float repair=smoothstep(.38,.71,patch);
  float aggregate=texture2D(surface,info.xy*.87).g;
  if(realism>.5){
   // Existing mip-filtered world-metre tile: material variation is subtle and
   // mostly neutral, not road-width blocks. Detail fades with pixel footprint.
   float grain=(stone.r-.5)*(1.-smoothstep(9.,45.,depth));
   float repairTone=(patch-.5)*.19+(aggregate-.5)*.18;
   vec3 binder=mix(vec3(.245,.239,.237),vec3(.165,.174,.184),night);
   c=mix(c,binder,(.68*(1.-step(.06,color.r))))*0.85;
   c*=.96+repairTone+.28*grain-.095*tire;
  }else c*=.68+.27*stone.r+.23*patch+.20*aggregate-.15*tire;
  // Sparse wandering repairs in the asphalt, not a repeating clean colour block.
  float oldPatch=smoothstep(.52,.78,texture2D(surface,info.xy*vec2(.18,.08)).b);
  c*=1.-.09*oldPatch;
  float dash=band(mod(z+4.,14.)-7.,2.9,aa);
  float paint=max(band(seat,.055,aa)*dash*step(y,.74),band(abs(x)-halfRoad+.52,.058,aa));
  float rain=step(.5,raceWeather.x)*raceWeather.w*(1.-step(color.r,.09));
  float rough=mix(.95,.57,repair)*mix(1.,.72,night);
  float sheen=1.;
  if(realism>.5&&worldDetail>.5&&depth<66.&&color.r>.09&&m<.06){
   // Sparse repaired pavement and non-loop fatigue paths, existing metre tile only.
   // Antialias by projected footprint and fade before the grain turns into flicker.
   float close=1.-smoothstep(18.,66.,depth);
   vec2 plot=vec2(floor(x/4.6+.5),floor(z/38.));
   float pick=hash(plot+17.),pick2=hash(plot*1.7+5.);
   vec2 cut=abs(vec2(x-plot.x*4.6-(pick2-.5)*1.5,z-(plot.y+.5)*38.-(pick2-.5)*20.))-vec2(.55+.65*pick2,1.2+2.9*fract(pick*7.));
   float rim=max(cut.x,cut.y)+.035*(stone.g-.5);
   float fix=step(.70,pick)*(1.-smoothstep(-aa*.5,aa*.5+.01,rim))*close;
   float tar=step(.70,pick)*band(rim,.014,aa)*close;
   vec2 stretch=vec2(plot.x,floor(z/46.));
   float seedA=hash(stretch*1.3+31.),seedB=hash(stretch+71.);
   float run=z-(stretch.y+.5)*46.-(seedB-.5)*16.;
   float path=x-plot.x*4.6-(seedB>.5?1.:-1.)*(.78+.40*seedA)-.13*sin(z*.41+seedA*40.)-.045*sin(z*1.27+seedB*17.)-.075*abs(fract(z*.83+seedA*9.)-.5);
   float reach=4.+9.*seedA,thin=.002+.007*stone.g*stone.g,soft=.006+aa*.5;
   float lineA=(1.-smoothstep(thin,thin+soft,abs(path)))*(1.-smoothstep(reach*.55,reach,abs(run)));
   float bay=floor(z/31.),seedC=hash(vec2(bay,7.)),seedD=hash(vec2(bay,53.));
   float across=z-(bay+.5)*31.-(seedD-.5)*18.-.13*sin(x*.8+seedC*30.)-.06*abs(fract(x*1.3+seedD)-.5);
   float lie=.006+.00036*depth*depth,width2=1.2+2.6*seedD;
   float lineC=min(1.,.030/lie)*(1.-smoothstep(thin,thin+lie,abs(across)))*(1.-smoothstep(width2*.6,width2,abs(x-(seedC-.5)*halfRoad*1.3)));
   float crack=max(lineA*step(.62,seedA*.5+seedB*.5),lineC*step(.68,seedC))*close*(1.-fix);
   c*=1.-.18*fix-.34*crack;
   c=mix(c,c*.56,tar*.62);
   if(worldDetail>1.5){
    // Centre wheel pairs in each lane using the fleet averages for half-track
    // (.873 m) and tread (.271 m). Work in absolute course metres.
    float lane=floor(x/4.6),centre=(lane+.5)*4.6;
    float drift=.18*sin(.081*z+1.71*lane)+.42*(paving.y-.5);
    float track=abs(x-centre-drift)-.87;
    float traffic=band(track,.135,.135+.12*paving.y+aa)*smoothstep(.85,1.5,halfRoad-abs(centre));
    float wear=traffic*smoothstep(.24,.68,.76*patch+.24*paving.y+.10*(stone.g-.5))*(1.-fix);
    float area=close*(1.-paint)*smoothstep(.70,1.5,halfRoad-abs(x))*smoothstep(1.65,6.,min(z,size-z));
    // Unwind the old constant bands locally. New repairs interrupt compaction.
    c*=1.+area*(.10*tire-.31*wear);
    // Compaction polishes dry stone. In rain, tyres clear a narrow strip
    // of the water film. Avoid amplifying the broad wetness field twice.
    float finish=mix(.90-.11*repair-.17*wear,.55+.044*(patch-.5)+.075*wear,rain);
    rough=mix(rough,finish,area);
    // Only the raster glints change. Keep wet, view and reflected for RT.
    sheen+=area*clamp(1.55*(mix(.765,.51,rain)-finish),-.22,.12);
   }
  }
  vec2 worldView=normalize(origin-worldPos).xz;
  float sunPath=pow(max(0.,dot(-worldView,normalize(sun.xz))),8.);
  float wet=.32+.68*smoothstep(.27,.73,patch+.18*(stone.r-.5));
  if(realism>.5)wet=mix(.20,.44,night)*(.55+.45*smoothstep(.33,.72,patch));
  wet=mix(wet,.80+.19*patch,rain);
  c*=1.-.19*rain;
  vec3 sunset=mix(vec3(.27,.122,.058),vec3(.060,.070,.185),night);
  c+=sheen*sunset*(.12+sunPath*mix(.88,.34,night))*wet*(.52+.48*stone.g);
  c+=mix(vec3(.075,.048,.035)*(.22+.78*pow(y,3.)),vec3(.016,.015,.040),night)*wet;
  vec3 view=normalize(origin-worldPos);
  vec3 reflected=reflect(-view,vec3(0.,1.,0.));
  float horizon=pow(1.-max(view.y,.0),4.);
  if(rain>.5)c+=sheen*skySample(reflected,2.8)*(.055+.24*horizon)*wet;
  if(useStreet>.5&&depth<100.){
   vec3 normal=normalize(vec3(.021*(stone.g-.5),1.,.029*(patch-.5)));
   vec3 street=textureCube(streetEnv,reflect(-view,normal),2.8).rgb;
   c+=sheen*street*(.04+.21*night+.26*rain)*horizon*wet*(1.-smoothstep(45.,100.,depth));
  }
  if(realism>.5&&worldDetail>.5&&depth<65.){
   // Real-size aggregate is sampled from the original tile's spare alpha.
   // Mipmaps remove stones smaller than the projected pixel. Do not flatten the
   // existing rain reflection or change any legacy/low-detail RGB noise.
   vec2 uv=info.xy*.4166667;
   float grainHeight=texture2D(surface,uv).a;
   vec2 grad=vec2(texture2D(surface,uv+vec2(.00390625,0.)).a-grainHeight,texture2D(surface,uv+vec2(0.,.00390625)).a-grainHeight);
   float detail=1.-smoothstep(10.,45.,depth);
   vec3 n=normalize(vec3(grad.x*.22*detail,1.,grad.y*.22*detail));
   reflected=reflect(-view,n);
   c*=1.+.11*detail*(grainHeight-.48)+.18*detail*dot(n-vec3(0.,1.,0.),normalize(sun));
  }
  float sunLobe=pow(max(dot(reflected,sun),0.),mix(60.,18.,rough));
  c+=sheen*horizon*(mix(vec3(.072,.079,.095),vec3(.034,.036,.070),night)
    +vec3(.26,.15,.078)*sunLobe*(1.-night)*(.6+repair*.5));
  // Expansion joints are confined to the elevated deck. Lane paint wears with the binder.
  float joint=band(mod(z+1.4,28.)-14.,.026,aa);
  c*=1.-step(.06,m)*.33*joint;
  // Thin sealed paving seams wander slowly along the asphalt, disappearing beyond
  // their pixel footprint. Only the shoulder has the inset storm drains.
  float near=1.-smoothstep(15.,64.,depth);
  float seal=band(x-2.36-.049*sin(z*.28)-.022*sin(z*.86),.016,aa);
  c*=1.-near*.21*seal*(.45+.55*repair);
  float grateWidth=band(abs(x)-halfRoad+.27,.134,aa);
  float grate=grateWidth*band(mod(z,24.)-12.,.62,aa)*near;
  c=mix(c,vec3(.094,.103,.114)+.15*band(mod(z,.17)-.085,.021,aa),grate*.90);
  vec3 marking=mix(vec3(.80,.77,.70),vec3(.66,.73,.80),night)*(.80+.17*stone.r);
  // Broken paint edges and wear along the wheel paths rather than uniform white tape.
  float paintWear=smoothstep(.47,.78,.55*stone.r+.45*aggregate)*near*(.16+.20*tire);
  c=mix(c,marking,paint*.88*(1.-paintWear));
  if(z<1.65){
   float tile=mod(floor((x+14.)/.55)+floor(z/.55),2.);
   c=mix(c,mix(vec3(.12,.13,.14),marking,tile),.81);
  }
  vec4 baked=texture2D(lightMap,vec2(.5+x/(2.*(halfRoad+mix(14.,4.,state.y))),(routeOpen>.5?clamp(z/size,0.,1.):fract(z/size))));
  float occ=baked.r;
  c*=mix(vec3(1.),mix(vec3(.56,.63,.72),vec3(.85,.89,.95),night),occ);
  float streak=.52+.32*patch+.16*stone.g;
  float tunnel=step(color.r,.09);
  if(night>.5&&tunnel<.5){
   // Pools under the masts, shopfronts and neon were summed at build time, so
   // colours meet by falloff across the full width instead of at a centre line.
   c+=neonColour(baked)*(.62+.30*stone.r+.24*(aggregate-.5))*(.80+.40*streak);
   vec3 ripple=normalize(vec3(.030*(stone.g-.5),1.,.034*(patch-.5)));
   float fresnel=.045+.955*pow(1.-max(view.y,0.),5.);
   c+=nightMirror(info.xy,reflect(-view,ripple))*wet*(.10+.90*fresnel)*(.62+.50*stone.g);
  }
  if(realism>.5){
   // AO only at shoulder contact and under parapets; no artificial full-width stripe.
   float edgeAO=exp(-max(0.,halfRoad-abs(x))/.28);
   c*=1.-.18*edgeAO;
   float edge=halfRoad-abs(x);
   if(railLight.z>0.&&tunnel<.5&&edge<5.&&depth<94.){
    float block=railShadow(edge,sign(x)*color.g,color.b,z,step(.06,m));
    // Block direct sun once. Keep road markings, wet sky and ambient fill.
    float key=railLight.z*(1.-occ)*(1.-.30*paint)*(1.-.48*wet)*(1.-smoothstep(47.,94.,depth));
    c*=vec3(1.)-vec3(.41,.345,.27)*block*key;
   }
  }
  if(tunnel>.5){
   float row=mod(z+10.,20.)-10.,side=abs(x)-halfRoad*.77;
   float pool=1./(1.+.031*row*row+.041*side*side);
   c=mix(c*.77+vec3(.007,.01,.017),c+.19*vec3(.84,.83,.72)*streak,pool);
  }
  float shade=driverShadows(info.xy,0.);
  c*=1.-shade*mix(.91,.86,realism);
  receiver=(.85+.23*patch+.13*stone.g)*(1.-.86*shade);
 }else if(m>1.45&&m<1.5){
  // Atmospheric colour is already baked into these distant, world-space
  // silhouettes. Normal track fog would turn the coast into a bright wall.
  fog=0.;
  if(m<1.465){
   vec2 rock=worldPos.xz*.064+vec2(.09,.044)*worldPos.y;
   float relief=texture2D(surface,rock*vec2(.71,1.83)).b;
   float bedding=texture2D(surface,vec2(rock.x+rock.y,worldPos.y*.14)).g;
   c*=.68+.47*relief+.31*bedding;
   float wet=smoothstep(.15,1.55,worldPos.y-mirrorInfo.y);
   c*=mix(vec3(.73,.76,.81),vec3(1.),wet);
   vec3 air=mix(vec3(.39,.34,.36),vec3(.13,.14,.21),night);
   c=mix(c,air,.31*smoothstep(160.,800.,depth));
  }else if(m>1.48){
   vec2 pane=fract(info.xy);
   float room=hash(floor(info.xy));
   float lit=band(pane.x-.50,.20,.10)*band(pane.y-.59,.18,.12)*smoothstep(.72,.87,room);
   c+=mix(vec3(.10,.077,.064),vec3(.27,.20,.15),night)*lit;
  }else{
   float relief=texture2D(surface,worldPos.xz*vec2(.0019,.0042)+worldPos.y*.0009).b;
   c*=.87+.26*relief;
  }
 }else if(m>1.12&&m<1.45){
  // Three recessed storefronts share the sign atlas and existing geometry.
  float kind=floor((m-1.149)*10.);
  float heading=(m-1.15-.1*kind)*(6.2831853/.074);
  vec3 faceNormal=vec3(sin(heading),0.,cos(heading)),eye=normalize(origin-worldPos);
  float shift=dot(eye,vec3(faceNormal.z,0.,-faceNormal.x))/max(.30,abs(dot(eye,faceNormal)));
  vec2 panel=vec2(fract(info.x),1.-info.y);
  float pane=smoothstep(.24,.27,panel.y)*(1.-smoothstep(.79,.82,panel.y));
  float u=clamp(panel.x+.033*clamp(shift,-1.6,1.6)*pane,.006,.994);
  float business=mod(kind+floor(info.x),3.);
  c=texture2D(signMap,vec2((business+u)*.25,.75+.25*clamp(panel.y,.006,.994))).rgb;
  float mullion=band(fract(panel.x*5.)-.5,.017,.025);
  float edge=1.-smoothstep(.018,.033,min(panel.x,1.-panel.x));
  c=mix(c,vec3(.095,.124,.14),pane*max(mullion,edge)*.78);
  c+=vec3(.045,.056,.085)*pane*(.40+.60*min(1.,abs(shift)));
  c*=mix(vec3(.91,.87,.83),vec3(.93,.89,.91),night);
 }else if(m>1.5&&m<2.5){
  vec2 uv=info.xy,f=fract(uv),id=floor(uv);
  float room=hash(id),floorLight=hash(vec2(floor(id.x*.34),id.y));
  float style=step(2.225,m),aa=clamp(depth*.0004,.016,.24);
  float az=(m-2.-.23*style)*(6.2831853/.19);
  vec3 normal=vec3(sin(az),0.,cos(az));
  float wallSun=max(0.,dot(normal,normalize(vec3(sun.x,0.,sun.z))));
  float facadeWeather=texture2D(surface,worldPos.xz*.043+worldPos.y*vec2(.013,.051)).r;
  c*=mix(.92+.18*facadeWeather,.71+.21*facadeWeather,night)*mix(.57+.43*wallSun,.81,night);
  // Directional daylight: preserve cooler shaded facades instead of flattening
  // the entire street to one evenly illuminated toy-like value.
  c*=mix(mix(vec3(.82,.89,1.02),vec3(1.03,1.00,.96),wallSun),vec3(1.),night);
  vec3 facadeRay=reflect(normalize(worldPos-origin),normal);
  facadeRay.y=abs(facadeRay.y)*.82+.014*(room-.5);
  vec3 reflectedSky=skyColor(normalize(facadeRay));
  float sash=band(f.x-.5,.457,aa)*band(f.y-.53,mix(.36,.42,style),aa);
  float blinds=step(room,.30)*smoothstep(.48+room,.53+room,f.y);
  float reflection=texture2D(surface,worldPos.xz*.009+worldPos.y*vec2(.004,.012)).b;
  vec3 glass=mix(vec3(.17,.25,.29),vec3(.46,.47,.46),reflection)*mix(1.,.49,night);
  glass+=vec3(.12,.082,.057)*smoothstep(.45,1.,f.y)*(.53+room)*(1.-night);
  glass+=vec3(.067,.063,.052)*blinds;
  float occupancy=hash(floor(vec2(id.x*.27,id.y*.48)));
  float on=smoothstep(.57,.76,room*.35+floorLight*.31+occupancy*.34);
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
  // Reveal one side of the recess as the viewing angle changes.
  vec3 eye=normalize(origin-worldPos);
  float shift=clamp(dot(eye,vec3(normal.z,0.,-normal.x))/max(.25,abs(dot(eye,normal))),-1.8,1.8);
  float corner=abs(f.x-.5+.16*shift);
  float reveal=smoothstep(.37,.49,corner);
  float inside=(.51+.19*step(.4,floorLight)+.17*f.y)*(1.-.31*reveal);
  inside+=.11*band(f.y-.88,.035,aa)*(1.-reveal);
  vec3 lived=office*inside;
  if(worldDetail>.5&&on>.02&&depth<120.){
   // View-dependent room recesses: no new sampler, no geometry, no new light sources.
   vec2 at=vec2(f.x*1.85,f.y*2.94);
   vec2 ray=clamp(vec2(dot(eye,vec3(normal.z,0.,-normal.x)),-eye.y)/max(.16,abs(dot(eye,normal))),-6.,6.);
   vec2 box=mix(-at,vec2(1.85,2.94)-at,step(0.,ray))/(ray+mix(vec2(-.0001),vec2(.0001),step(0.,ray)));
   float roomDepth=clamp(min(3.6,min(box.x,box.y)),0.,3.6);
   vec2 hit=at+ray*roomDepth;
   float back=step(3.599,roomDepth),sideWall=(1.-back)*step(box.x,box.y),flat2=(1.-back)*(1.-sideWall);
   float ceiling=flat2*step(0.,ray.y);
   float furniture=step(hit.y,.55+.75*fract(room*91.+floor(hit.x*1.3)*.37))*step(.3,fract(room*13.+floor(hit.x*1.3)*.61));
   float tone=back*(.70-.30*furniture)+sideWall*.52+ceiling*.80+(flat2-ceiling)*.30;
   tone+=ceiling*.70*band(fract(roomDepth*.55)-.5,.10,.06)*band(hit.x-.925,.55,.1);
   tone*=1.-.10*roomDepth;
   lived=mix(office*tone*(1.-.45*blinds),lived,smoothstep(70.,120.,depth));
   // Recess casts a short lintel shadow; retain original day/night sun and cloud colours.
   float facing=dot(normal,sun);
   vec2 slip=facing>.05?vec2(dot(sun,vec3(-normal.z,0.,normal.x))/1.85,sun.y/2.94)*(.22/max(.18,facing)):vec2(0.,.03);
   float veil=1.-band(f.x+slip.x-.5,.457,.02)*band(f.y+slip.y-.53,mix(.36,.42,style),.02);
   glass*=1.-(1.-smoothstep(60.,120.,depth))*veil*mix(.40,.18,night);
  }
  glass=mix(glass,lived,on*(.28+.72*night));
  c=mix(c,glass,sash*(1.-.5*smoothstep(155.,340.,depth)));
  c*=1.-.22*(1.-smoothstep(.13,.24,f.y))*(1.-smoothstep(90.,240.,depth));
  float edgeDirt=1.-smoothstep(.02,.10,min(min(f.x,1.-f.x),min(f.y,1.-f.y)));
  c*=1.-.07*edgeDirt*(.45+.55*facadeWeather);
  // Localized runoff beneath sill edges and expansion joints; fade from distant buildings.
  // This field follows vertical world coordinates, not screen-space speckle.
  float drip=texture2D(surface,vec2(uv.x*2.3,id.y*.137+f.y*.15)).b;
  float run=smoothstep(.59,.83,drip)*(1.-smoothstep(.12,.53,f.y))*edgeDirt;
  float weatherMask=1.-smoothstep(32.,135.,depth);
  c*=1.-weatherMask*(.16*run+.045*(1.-sash)*smoothstep(.61,.91,facadeWeather));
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
  float shade=driverShadows(info.xy,level);c*=1.-.93*shade;receiver=.80*(1.-.86*shade);
 }else if(m>4.5&&m<5.5){
  vec2 p=worldPos.xz,wind=vec2(.82,.57);
  float along=dot(p,wind),across=dot(p,vec2(-wind.y,wind.x)),time=state.z;
  float d=length(origin-worldPos);
  float fine=1.-smoothstep(48.,260.,d);
  float chop=texture2D(surface,vec2(along*.029-time*.010,across*.062+time*.004)).g-.5;
  float cell=texture2D(surface,vec2(along*.007+time*.002,across*.014)).b-.5;
  float fineRip=texture2D(surface,vec2(along*.061+time*.011,across*.18-time*.020)).g-.5;
  float swell=sin(along*.20+4.*cell-time*.61)*.08+cell;
  vec3 n=normalize(vec3(.068*swell+.067*chop+.056*fineRip*fine,1.,.061*swell-.073*chop+.049*fineRip*fine));
  vec3 v=normalize(origin-worldPos),r=reflect(-v,n);
  float fresnel=pow(1.-max(0.,dot(v,n)),3.);
  vec3 waterRay=normalize(vec3(r.x,max(.015,r.y)*.72+.035,r.z));
  vec3 sky=skySample(waterRay,3.6);
  float az=atan(r.x,r.z);
  float shore=1.-smoothstep(-.061,.087+.014*sin(az*5.),r.y);
  vec3 banks=mix(vec3(.31,.24,.28),vec3(.061,.072,.117),night);
  sky=mix(sky,banks,shore*.80);
  if(mirrorInfo.x>.5){
   vec2 facing=normalize(v.xz),side=vec2(facing.y,-facing.x);
   vec2 drift=vec2(dot(n.xz,side)*.14,dot(n.xz,facing)*.23);
   vec2 uv=clamp(gl_FragCoord.xy*mirrorInfo.zw+drift,vec2(.002),vec2(.998));
   vec2 blur=vec2(.0016,.0036);
   vec3 reflected=texture2D(coastMirror,uv).rgb*.5+
     (texture2D(coastMirror,uv-blur).rgb+texture2D(coastMirror,uv+blur).rgb)*.25;
   sky=mix(sky,reflected,.61);
  }
  vec3 deep=mix(vec3(.069,.134,.15),vec3(.031,.041,.074),night);
  c=mix(deep,sky,.31+.50*fresnel);
  c+=vec3(.092,.084,.073)*(chop+.53*fineRip*fine)*(.34+.66*fresnel);
  float sunPath=pow(max(dot(r,sun),0.),69.)*clamp(.42+.39*chop+.25*fineRip,0.,1.);
  c+=vec3(.33,.181,.076)*sunPath*(1.-night);
  float wharf=pow(.5+.5*cos(az*201.+2.*chop),12.)*pow(.5+.5*cos(az*21.+.66),6.);
  c+=night*shore*wharf*vec3(.095,.059,.032);
  fog*=.050;
 }else if(m>5.5&&m<6.5){
  float h=info.x,z=info.y;
  vec2 tile=fract(vec2(z*.47,h*1.1));
  c=mix(vec3(.17,.19,.22),vec3(.31,.35,.39),smoothstep(.4,7.8,h));
  c*=.89+.10*texture2D(surface,vec2(h,z)*.5).r;
  float distanceFade=1.-smoothstep(20.,78.,depth);
  c*=1.-.17*distanceFade*(band(tile.x-.5,.0,.026)+band(tile.y-.5,.0,.035));
  float dz=mod(z+10.,20.)-10.;
  float lit=1./(1.+.071*dz*dz+.11*(8.-h)*(8.-h));
  c*=.71+.29*lit;
  c+=vec3(.27,.26,.205)*lit;
  // A continuous rub strip and concrete plinth hug the lower tunnel wall.
  float strip=band(h-1.26,.102,.024),edge=band(h-1.38,.023,.014);
  c=mix(c,vec3(.082,.096,.102),strip*.74);
  c+=edge*vec3(.15,.14,.107);
  receiver=.91;
 }else if(m>7.19&&m<7.21){
  // Sparse clusters break the crown outline. Fade all fine geometry before
  // detail chunk eviction; the opaque core remains underneath.
  vec2 q=fract(info.xy)*2.-1.;
  float grain=texture2D(surface,info.xy*vec2(.19,.16)).g;
  float ragged=texture2D(surface,info.xy*.37).r;
  float coverage=(1.-smoothstep(45.,92.,depth))*smoothstep(.12,.44,ragged);
  if(dot(q,q)>.26+.70*grain||coverage<.15+.28*grain)discard;
  c*=mix(vec3(.76,.89,.69),vec3(.81,.84,.78),night)*(.84+.32*grain);
 }else if(m>6.5&&m<7.5){
  float leaf=texture2D(surface,worldPos.xy*vec2(.40,.68)+worldPos.z*.23).g;
  if(realism>.5){
   float clump=texture2D(surface,worldPos.xz*.13+worldPos.y*vec2(.19,.11)).b;
   float fine=1.-smoothstep(25.,100.,depth);
   c*=.91+.21*leaf+fine*(.34*(clump-.5));
   c=mix(c,c*vec3(.87,1.,.81),.24);
  }else c*=.77+leaf*.42;
 }else if(m>7.5&&m<8.5){
  float z=info.y,span=abs(info.x);
  float dv=span-halfRoad*.77,dz=mod(z+10.,20.)-10.;
  float light=1./(1.+.15*dv*dv+.12*dz*dz);
  c=c*(.63+.25*light)+vec3(.195,.198,.175)*light;
  c+=.022*texture2D(surface,worldPos.xz*.47).g;
 }else if(m>9.51&&m<9.70){
  vec2 st=info.xy*vec2(2.8,6.2);
  float variation=texture2D(surface,st*.125).g;
  float aa=clamp(depth*.0009,.015,.18),line=0.;
  if(m<9.56){
   st.x+=.50*mod(floor(st.y),2.);
   line=band(fract(st.x)-.5,.47,aa)*band(fract(st.y)-.5,.45,aa);
   c*=.77+.24*variation+.12*line;
  }else{
   float rib=band(fract(st.x*2.)-.5,.08,aa);
   c*=.85+.21*variation-.09*rib;
  }
 }else if(m>9.805&&m<9.90){
  float az=(m-9.81)*(6.2831853/.074);
  vec3 n=vec3(sin(az),0.,cos(az)),eye=normalize(origin-worldPos);
  float view=max(.15,abs(dot(n,eye)));
  float shift=clamp(dot(eye,vec3(n.z,0.,-n.x))/view,-1.7,1.7);
  vec2 uv=info.xy;float within=fract(uv.x*2.);
  uv.x+=(clamp(within+.035*shift,.006,.994)-within)*.5;
  vec3 inside=texture2D(districtMap,uv).rgb;
  vec3 reflection=skyColor(normalize(reflect(-eye,n)));
  c=mix(inside,reflection,.07+.13*pow(1.-view,2.));
  c+=vec3(.016,.014,.011)*night;
 }else if(m>9.7&&m<9.8){
  c=texture2D(districtMap,info.xy).rgb*mix(.92,1.05,night);
 }else if(m>9.5&&m<10.5){
  c=texture2D(signMap,info.xy).rgb*(.90+.10*night);
 }else if(m>8.5&&m<9.5){
  receiver=.84;
  if(m>9.05){
   vec2 paving=worldPos.xz;
   float grit=texture2D(surface,paving*.44).g;
   if(m>9.20){
    float chips=texture2D(surface,paving*.038).g;
    c*=.74+.23*grit+.26*chips;
   }else{
    float seam=band(mod(info.x,1.16)-.58,.012,.022)+band(mod(info.y,1.6)-.8,.012,.022);
    c*=.91+.11*grit-.075*seam;
    if(state.y<.5){
     vec4 street=texture2D(lightMap,vec2(.5+info.x/(2.*(halfRoad+14.)),(routeOpen>.5?clamp(info.y/size,0.,1.):fract(info.y/size))));
     c*=1.-mix(.29,.13,night)*street.r;
     if(night>.5)c+=neonColour(street)*(.70+.55*grit);
    }
   }
  }else{
  vec2 uv=info.xy;
  float joint=band(mod(uv.y,4.)-2.,.024,.034);
  float anchor=band(mod(uv.y,2.)-1.,.041,.042)*band(uv.x-.53,.04,.027);
  c*=.83+.14*texture2D(surface,uv*.95).g-.16*joint-.27*anchor;
  // Backlit inner folds retain the existing brushed ridges and concrete grain.
  if(railLight.z>0.&&m<8.999)c*=vec3(1.)-vec3(.34,.275,.21)*railLight.z*(9.-m)*4.;
  if(worldDetail>.5&&depth<95.){
   float streak=texture2D(surface,vec2(uv.y*.61,.37)).r*.5+texture2D(surface,vec2(uv.y*.083,.61)).g*.5;
   float runoff=1.-smoothstep(30.,95.,depth);
   c*=1.-runoff*.22*smoothstep(.47,.66,streak);
  }
  }
 }

 if(raceWeather.x>.5){
  // Tunnels have their own luminaires, not outdoor weather exposure.
  bool enclosed=(m<.5&&color.r<.09)||(m>5.5&&m<6.5)||(m>7.5&&m<8.5);
  if(!enclosed)c*=raceExposure;
  float air=1.-exp(-max(0.,depth-mix(34.,5.,raceWeather.z))*mix(.0015,.025,raceWeather.z));
  fog=max(fog,air*(enclosed?.30:1.));
 }
 if(receiver>.0)c+=receiver*(vehicleLight()+rivalVehicleLight());
 gl_FragColor=vec4(mix(c,haze(),min(raceWeather.x>.5?.96:.90,fog)),1.);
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
  data[i*4+2]=255*(.44*at(4)+.28*at(8)+.16*at(16)+.08*at(32)+.04*at(64));
  // Seamless staggered 18.75mm aggregate packed into the previously constant alpha.
  // Preserve every RGB sample (clouds, water, terrain and facade). Existing texture,
  // upload size and sampler remain unchanged. 2.4m / 128 cells.
  const cells=n/2,cx=x>>1,cy=y>>1,px=(x&1)*.5+.25,py=(y&1)*.5+.25;
  let nearest=9,stoneId=0;
  for(let dy=-1;dy<=1;dy++)for(let dx=-1;dx<=1;dx++){
   const k=(((cy+dy+cells)%cells)*cells+(cx+dx+cells)%cells)*4;
   const X=dx+.16+.68*random[k]-px,Y=dy+.16+.68*random[k+1]-py;
   const distance=(X*X+Y*Y)*(1.25-.50*random[k+2]);
   if(distance<nearest){nearest=distance;stoneId=k}
  }
  data[i*4+3]=255*max(0,1-nearest*2.4)*(.60+.40*random[stoneId+3])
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
 const cvs=document.createElement('canvas'),w=cvs.width=t.index<2?256:128,h=cvs.height=min(4096,gl.getParameter(gl.MAX_TEXTURE_SIZE));
 const g=cvs.getContext('2d',{willReadFrequently:true}),extent=t.width+(t.index<2?14:4),sx=w/(2*extent),sy=h/t.L;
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
  for(const wrap of (t.sprint?[0]:[0,...(d<130?[t.L]:d>t.L-130?[-t.L]:[])])){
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
 // Night emitters are summed once at the place where they are built. Channels:
 // green = warm lamps and windows, blue = cyan / blue neon, alpha = pink neon.
 // height is the emitter height that sets the falloff; half its half length.
 let spills=null;
 function emit(d,x,height,half,power,channel){
  if(!spills)spills=new Float32Array(w*h*3);
  const reach=height*sqrt(Math.pow(power/.007,2/3)-1),rows=Math.ceil((reach+half)*sy),mid=d*sy;
  const c0=max(0,floor((x-reach+extent)*sx)),c1=min(w-1,Math.ceil((x+reach+extent)*sx));
  for(let j=-rows;j<=rows;j++){
   const row=floor(mid)+j,dz=max(0,abs((row+.5-mid)/sy)-half),base=mod(row,h)*w;
   for(let i=c0;i<=c1;i++){
    const dx=(i+.5)/sx-extent-x,q=1+(dx*dx+dz*dz)/(height*height);
    spills[(base+i)*3+channel]+=max(0,power/(q*sqrt(q))-.007)
   }
  }
 }
 function finish(){
  const tex=gl.createTexture(),raw=g.getImageData(0,0,w,h).data,mask=new Uint8Array(w*h);
  for(let i=0;i<mask.length;i++)mask[i]=raw[4*i];
  gl.bindTexture(gl.TEXTURE_2D,tex);gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL,false);
  if(spills){
   const data=new Uint8Array(mask.length*4);
   for(let i=0;i<mask.length;i++){
    data[i*4]=mask[i];for(let k=0;k<3;k++)data[i*4+k+1]=255*min(1,spills[i*3+k])
   }
   gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,w,h,0,gl.RGBA,gl.UNSIGNED_BYTE,data)
  }else gl.texImage2D(gl.TEXTURE_2D,0,gl.LUMINANCE,w,h,0,gl.LUMINANCE,gl.UNSIGNED_BYTE,mask);
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR_MIPMAP_LINEAR);
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);gl.generateMipmap(gl.TEXTURE_2D);
  function sample(x,d,read){
   const col=limit((x+extent)*sx-.5,0,w-1),row=t.sprint?limit(d*sy-.5,0,h-1):mod(d*sy-.5,h),a=floor(col),b=floor(row);
   const at=(i,j)=>read((t.sprint?min(j,h-1):j%h)*w+min(i,w-1));
   return mix(mix(at(a,b),at(a+1,b),col-a),mix(at(a,b+1),at(a+1,b+1),col-a),row-b)
  }
  return {tex,at:(x,d)=>sample(x,d,i=>mask[i]/255),glowAt:(x,d)=>[0,1,2].map(k=>spills?sample(x,d,i=>min(1,spills[i*3+k])):0),lightAt:(x,d)=>spills?sample(x,d,i=>min(1,spills[i*3]+.65*spills[i*3+1]+.65*spills[i*3+2])):0}
 }
 return {box,emit,finish}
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
function districtSigns(){
 const atlas=document.createElement('canvas');atlas.width=512;atlas.height=512;
 const g=atlas.getContext('2d');
 const panels=[
  ['潮汐船具','SAIL LOFT','#29494d','#f0dca1'],['魚市','WHARF MARKET','#35534d','#eee0af'],
  ['渡輪碼頭','FERRY PIER','#405863','#dae3d2'],['海濱旅社','HARBOUR HOTEL','#724f44','#f2cf90'],
  ['流光戲院','LUMEN CINEMA','#392e43','#f4afc5'],['港夜食堂','HARBOUR KITCHEN','#793e39','#ffcd7e'],
  ['港城電車','HARBOUR TRAM','#1e525b','#9de6da'],['潮間音像','SHORE SOUND','#3e425a','#c7b6ea']
 ];
 panels.forEach(([title,latin,bg,ink],i)=>{
  const x=(i%2)*192,y=floor(i/2)*64;
  g.save();g.translate(x,y);g.fillStyle=bg;g.fillRect(0,0,192,64);
  g.strokeStyle=ink;g.lineWidth=1.5;g.strokeRect(4,4,184,56);g.fillStyle=ink;
  g.font='bold 24px sans-serif';g.fillText(title,15,34);g.font='bold 12px Arial';g.fillText(latin,16,51);
  g.fillRect(158,14,15,2);g.fillRect(164,20,9,2);g.fillRect(169,26,4,2);g.restore()
 });
 for(const [slot,id] of [3,4,5,6].entries()){
  const [title,,bg,ink]=panels[id],x=384+slot*32;
  g.fillStyle=bg;g.fillRect(x,0,32,256);g.fillStyle=ink;
  g.fillRect(x+2,4,1,248);g.fillRect(x+29,4,1,248);g.textAlign='center';g.font='bold 23px sans-serif';
  [...title].forEach((ch,j)=>g.fillText(ch,x+16,50+j*51));
 }
 // Eight small window interiors are painted into the same atlas as the signs.
 // Their rear wall, oblique side reveals, floor and front mullions sit on different planes.
 panels.forEach(([title,latin,bg,ink],id)=>{
  g.save();g.translate((id%2)*256,256+floor(id/2)*64);g.beginPath();g.rect(0,0,256,64);g.clip();
  const warm=['#ceae7d','#d3b684','#b3b9aa','#d9a66a','#cca88b','#e5ad68','#9fbdbe','#c4a59b'][id];
  const rear=g.createLinearGradient(0,0,0,64);rear.addColorStop(0,'#3b3939');rear.addColorStop(.3,warm);rear.addColorStop(.8,bg);rear.addColorStop(1,'#37363a');
  g.fillStyle=rear;g.fillRect(0,0,256,64);
  function shape(points,fill){g.fillStyle=fill;g.beginPath();for(const xy of points)g.lineTo(...xy);g.closePath();g.fill()}
  shape([[0,0],[256,0],[233,12],[18,12]],'#5a5049');shape([[0,64],[256,64],[230,49],[19,49]],'#7d7163');
  shape([[0,0],[18,12],[19,49],[0,64]],'#6f6258');shape([[256,0],[233,12],[230,49],[256,64]],'#473e3c');
  for(const x of [36,120,202]){
   g.fillStyle='#4b423f';g.fillRect(x,4,1,10);shape([[x-6,17],[x-3,12],[x+3,12],[x+7,17]],'#6b6257');
   g.fillStyle='#ffe3a1';g.fillRect(x-5,17,10,1.7)
  }
  if(id<2){
   for(let j=0;j<4;j++){
    const x=22+j*54;g.fillStyle='#665442';g.fillRect(x,28,45,2);g.fillRect(x+1,29,1,15);g.fillRect(x+43,29,1,15);
    for(let k=0;k<7;k++){
     const xx=x+3+k*5.5,yy=20+rnd(j*9+k)*5;g.fillStyle=['#757e6b','#a67655','#a89872','#73675a'][floor(rnd(j*k+8)*4)];g.fillRect(xx,yy,4.4,28-yy)
    }
    shape([[x-2,43],[x+39,40],[x+47,44],[x+5,49]],'#ceac78');g.fillStyle='#927752';g.fillRect(x+4,46,38,5)
   }
  }else if(id===2||id===6){
   g.fillStyle='#4c6164';g.fillRect(23,19,53,20);g.fillStyle='#d0dbca';g.fillRect(25,21,49,16);
   g.strokeStyle='#728b83';g.lineWidth=1.1;g.beginPath();g.moveTo(29,33);g.lineTo(40,26);g.lineTo(47,30);g.lineTo(62,24);g.stroke();
   for(let k=0;k<8;k++){
    const x=89+k*16;g.fillStyle=k%4===0?'#788c84':'#7d6560';g.fillRect(x,32,14,8);g.fillRect(x,41,14,2);g.fillStyle='#423f3b';g.fillRect(x+2,43,2,6)
   }
   g.fillStyle='#dae1d2';g.beginPath();g.arc(215,25,6,0,TAU);g.fill();g.strokeStyle='#4a4a48';g.beginPath();g.moveTo(215,20);g.lineTo(215,25);g.lineTo(219,26);g.stroke()
  }else if(id===4||id===7){
   for(let j=0;j<4;j++){
    const x=25+j*52;g.fillStyle='#322e34';g.fillRect(x-2,16,37,32);g.fillStyle=['#8c4755','#63726e','#c2996f','#6f6685'][j];g.fillRect(x,18,33,27);
    const poster=g.createLinearGradient(x,18,x+32,45);
    const shades=[['#584461','#d1947b'],['#385460','#c4b48f'],['#976b50','#e3c291'],['#51455a','#ac8289']];
    poster.addColorStop(0,shades[j][0]);poster.addColorStop(1,shades[j][1]);g.fillStyle=poster;g.fillRect(x,18,33,27);
    g.fillStyle=j%2?'#b7c5b3':'#f1d7a1';g.beginPath();g.arc(x+23,24,3.4,0,TAU);g.fill();
    if(j%2===0){
     g.fillStyle='#3d3745';for(let k=0;k<7;k++){const hh=3+rnd(k+j)*6;g.fillRect(x+k*4.7,38-hh,4.5,hh)}
     g.fillStyle='#34343f';g.beginPath();g.arc(x+12,28,2.1,0,TAU);g.fill();
     shape([[x+8,32],[x+12,30],[x+15,31],[x+17,40],[x+7,40]],'#3a3740')
    }else{
     g.strokeStyle='#d8c9b5';g.lineWidth=.7;g.beginPath();g.moveTo(x,35);g.quadraticCurveTo(x+14,23,x+33,33);g.stroke();
     shape([[x+6,38],[x+17,27],[x+16,38]],'#d9c9aa');shape([[x+5,39],[x+25,39],[x+20,42],[x+9,42]],'#40484e')
    }
    g.fillStyle='#efe6c8';g.fillRect(x+3,42,16,1);g.fillRect(x+3,44,8,.6)
   }
  }else{
   for(let j=0;j<3;j++){
    const x=28+j*58;g.fillStyle='#57433b';g.fillRect(x,37,34,3);g.fillRect(x+16,40,2,11);
    g.fillStyle='#795f4f';g.fillRect(x-3,30,7,17);g.fillRect(x+31,29,7,18);g.fillStyle='#d8c8a7';g.fillRect(x+8,35,5,2)
   }
   g.fillStyle='#79604d';g.fillRect(188,34,48,15);g.fillStyle='#ceb999';g.fillRect(186,32,52,3)
  }
  g.fillStyle='#3e4446';g.fillRect(0,0,256,3);g.fillRect(0,59,256,5);
  g.fillStyle='#bcc0b4';g.fillRect(0,8,256,1);g.restore()
 });

 const tex=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,tex);gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL,false);
 gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,atlas);
 gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR_MIPMAP_LINEAR);
 const anisotropic=gl.getExtension('EXT_texture_filter_anisotropic');
 if(anisotropic)gl.texParameterf(gl.TEXTURE_2D,anisotropic.TEXTURE_MAX_ANISOTROPY_EXT,min(4,gl.getParameter(anisotropic.MAX_TEXTURE_MAX_ANISOTROPY_EXT)));
 gl.generateMipmap(gl.TEXTURE_2D);
 return tex
}

function courseSigns(){
 const c=document.createElement('canvas');c.width=1024;c.height=512;
 const g=c.getContext('2d'),rows=[
  ['SUNSET BAY','MARINA  /  WATERFRONT', '#245957'],['NIGHT LOOP','CENTRAL  /  EAST DOCKS','#27364c'],
  ['SKYBRIDGE','NORTH SPAN  /  COAST ROAD','#305367'],['TIANSHI','CIRCUIT  /  START - FINISH','#21252c']
 ];
 g.save();g.scale(1,.75);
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
 g.restore();
 // The lower strip occupies the unused part of the original 1024 × 512 atlas.
 const shops=[
  ['潮 汐 書 房','TIDE BOOKS','#38494f','#c5b38d','#a78561'],
  ['夜 航 珈 琲','NIGHT COFFEE','#463a38','#d3b28c','#a67650'],
  ['城 南 工 房','SOUTH STUDIO','#33494a','#b1c7b8','#798e84']
 ];
 shops.forEach(([title,english,band,letter,interior],i)=>{
  g.save();g.translate(256*i,384);
  g.fillStyle=band;g.fillRect(0,0,256,128);
  g.fillStyle=letter;g.font='bold 16px sans-serif';g.fillText(title,13,21);
  g.font='bold 9px Arial';g.fillText(english,159,19);
  g.fillStyle='#171e25';g.fillRect(0,27,256,4);
  const gradient=g.createLinearGradient(0,31,0,111);
  gradient.addColorStop(0,interior);gradient.addColorStop(.48,letter);gradient.addColorStop(1,band);
  g.fillStyle=gradient;g.fillRect(4,31,248,81);
  if(i===0){
   for(let y=54;y<98;y+=16){
    for(let k=0;k<31;k++){
     const x=14+k*7.4,h=7+rnd(y+k)*6;
     g.fillStyle=['#584c49','#667a76','#ab8c69','#b5a99a'][Math.floor(rnd(k*y)*4)];
     g.fillRect(x,y-h,4+rnd(k-y)*1.4,h)
    }
    g.fillStyle='#554d46';g.fillRect(11,y,233,2)
   }
  }else if(i===1){
   for(const x of [32,91,149,205]){
    g.fillStyle='#473e36';g.fillRect(x,31,1,13);
    g.beginPath();g.moveTo(x-8,49);g.lineTo(x-2,43);g.lineTo(x+2,43);g.lineTo(x+8,49);g.fill();
    g.fillStyle='#f1d596';g.fillRect(x-8,49,16,1);
    g.fillStyle='#625446';g.fillRect(x-10,86,20,2);g.fillRect(x-1,88,2,12)
   }
   g.fillStyle='#735442';g.fillRect(118,79,127,21);g.fillStyle='#bdab87';g.fillRect(116,76,130,3)
  }else{
   for(const x of [24,78,169,205]){
    g.fillStyle='#4c625b';g.fillRect(x,51,16,29);g.fillStyle='#bcb394';g.fillRect(x+2,53,12,25);
    g.strokeStyle='#6c8175';g.strokeRect(x+4,57,8,15)
   }
   g.fillStyle='#5e625c';g.fillRect(12,90,231,10);g.fillStyle=letter;g.fillRect(11,88,233,2)
  }
  g.fillStyle=band;g.fillRect(0,102,256,26);g.fillStyle='#242a2c';g.fillRect(0,103,256,4);
  g.fillRect(104,31,3,72);g.fillRect(139,31,3,72);g.fillStyle='#d3ccb6';g.fillRect(135,70,1.5,12);
  g.restore()
 });
 g.save();g.translate(768,384);
 g.fillStyle='#1c614f';g.fillRect(0,0,256,128);g.strokeStyle='#c5dfcf';g.lineWidth=3;g.strokeRect(6,6,244,116);
 g.fillStyle='#d8e9d7';g.font='bold 26px sans-serif';g.fillText('安全出口',108,52);
 g.font='bold 19px Arial';g.fillText('EXIT   120 m',108,83);
 g.fillRect(18,27,6,72);g.fillRect(18,27,37,5);g.fillRect(18,95,39,5);
 g.lineWidth=7;g.lineCap='round';g.strokeStyle='#d8e9d7';g.beginPath();
 g.moveTo(73,47);g.lineTo(60,65);g.lineTo(78,76);g.lineTo(86,91);
 g.moveTo(62,64);g.lineTo(51,82);g.lineTo(35,86);
 g.moveTo(77,46);g.lineTo(86,62);g.lineTo(97,61);g.moveTo(73,47);g.lineTo(60,45);g.lineTo(51,53);g.stroke();
 g.beginPath();g.arc(78,33,7,0,TAU);g.fill();g.restore();
 const tex=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,tex);
 gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL,false);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,c);
 gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR_MIPMAP_LINEAR);
 gl.generateMipmap(gl.TEXTURE_2D);return tex
}
function elevatedRoad(t,d){
 if(t.speedTrial||t.field)return false;
 if(t.longRoute)return ['bridge','viaduct'].includes(t.sector(d))&&!isTunnel(t,d);
 const f=mod(d,t.L)/t.L;
 return !isTunnel(t,d)&&(t.index===2?(f<.28||f>.84||f>.46&&f<.66):f>.734&&f<.85)
}
// Immutable world-space bounds: scenery already lives in the course VBO.
// Group 32m of route at a time; bounds include the actual buildings, bridges,
// trees, frontage roads and other overhanging geometry, not just centerline.
function sceneChunks(data,rows,n){
 const result=[];
 for(let a=0;a<n;a+=8){
  const b=min(n,a+8),start=rows[a],count=rows[b]-start;
  if(!count)continue;
  let lx=Infinity,ly=Infinity,lz=Infinity,hx=-Infinity,hy=-Infinity,hz=-Infinity;
  for(let j=start*9,end=(start+count)*9;j<end;j+=9){
   const x=data[j],y=data[j+1],z=data[j+2];
   lx=min(lx,x);ly=min(ly,y);lz=min(lz,z);hx=max(hx,x);hy=max(hy,y);hz=max(hz,z)
  }
  result.push({start,count,x:(lx+hx)/2,y:(ly+hy)/2,z:(lz+hz)/2,ex:(hx-lx)/2,ey:(hy-ly)/2,ez:(hz-lz)/2})
 }
 return result
}
// Conservative padded frustum against actual AABBs. No distance along the
// spline, so folded roads and reverse-looking broadcast cameras stay present.
function sceneCullPlanes(cam,pad){
 const [sx,sy,ox,oy]=cam.lens,planes=[];
 for(const [axis,scale,offset] of [[cam.r,sx,ox],[cam.u,sy,oy]])for(const sign of [-1,1]){
  const k=1.16-sign*offset;
  const plane=[sign*scale*axis[0]-k*cam.f[0],sign*scale*axis[1]-k*cam.f[1],sign*scale*axis[2]-k*cam.f[2]];
  planes.push([plane,pad*hypot(...plane)])
 }
 return planes
}
function sceneChunkVisible(b,cam,far,pad,planes=null){
 const x=b.x-cam.p.x,y=b.y-cam.p.y,z=b.z-cam.p.z;
 const dx=max(0,abs(x)-b.ex),dy=max(0,abs(y)-b.ey),dz=max(0,abs(z)-b.ez);
 if(dx*dx+dy*dy+dz*dz>far*far)return false;
 const depth=cam.f[0]*x+cam.f[1]*y+cam.f[2]*z;
 const forwardExtent=abs(cam.f[0])*b.ex+abs(cam.f[1])*b.ey+abs(cam.f[2])*b.ez;
 if(depth+forwardExtent<-pad)return false;
 for(const [plane,threshold] of planes||sceneCullPlanes(cam,pad)){
  const proj=plane[0]*x+plane[1]*y+plane[2]*z;
  const extent=abs(plane[0])*b.ex+abs(plane[1])*b.ey+abs(plane[2])*b.ez;
  if(proj-extent>threshold)return false;
 }
 return true
}
function buildWorld(t,visual=raceVisualProfile({track:t})){
 if(!ready||scene?.track===t&&scene?.visual?.key===visual.key)return;
 if(scene){
  gl.deleteBuffer(scene.vbo);if(scene.geoVbo)gl.deleteBuffer(scene.geoVbo);gl.deleteTexture(scene.illumination.tex);
  for(const tex of scene.probe.maps)gl.deleteTexture(tex);
  gl.deleteFramebuffer(scene.probe.fbo);gl.deleteRenderbuffer(scene.probe.depth);
  if(scene.mirror){gl.deleteFramebuffer(scene.mirror.fbo);gl.deleteRenderbuffer(scene.mirror.depth);gl.deleteTexture(scene.mirror.tex)}
 }
 // Beach objects and bridge foundations all share one absolute water plane.
 const seaLevel=t.longRoute?(t.index===0?0:t.index===1?-12:18):min(-16.5,t.pts.reduce((low,p)=>min(low,p.y),Infinity)-8);
 const waterOffset=d=>seaLevel-t.view(d).y;
 const Wd=t.width,night=t.index===1,bridge=t.index===2,sun=visual.legacy?courseSun(t.index):visual.sun,lighting=roadLighting(t,sun);
 let verts=new Float32Array(t.N*9*(t.speedTrial?60:t.longRoute?135:450)),ptr=0,first=[],road=night?0x232c38:bridge?0x494c4e:0x494749;
 const steel=night?0x424c57:0x697477,line=night?0x6bb4c0:0xcaa773,accent=night?0xd57989:0xd3b366;
 let ci=0,geo=[],geoFirst=[],lod=false;
 const V=(p,c,u=0,v=0,m=1)=>{
  if(lod){geo.push(p[0],p[1],p[2],(c>>16)/255,((c>>8)&255)/255,(c&255)/255,u,v,m);return}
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
 // Lit open-road spans have a constant base colour. Move GB to one uniform
 // to carry the two projected sun components in the existing 36-byte VBO.
 const railLight=t.speedTrial||visual.night>.5||visual.rain||visual.haze>.5?[0,0,0]:
  [(road>>8&255)/255,(road&255)/255,(1-visual.night)*(1-.90*visual.cloud*visual.cloud)];
 let railFacing=0;
 function railVector(d){
  const q=t.view(d),lx=sun[0]*q.c-sun[2]*q.s,lz=sun[0]*q.s+sun[2]*q.c;
  const slope=max(.21,sun[1]-lz*q.g);
  return {dx:lx/slope,dz:lz/slope,lx}
 }
 function pavement(a,b,tunnel,elevated){
  const start=ptr;
  span(a,b,-Wd,Wd,0,0,tunnel?0x161d25:road,elevated?.10:0);
  if(tunnel||!railLight[2])return;
  // Sample local endpoints through the same view as the road mesh, including
  // open finishes. Keep the post phase in global metres across chunk seams.
  const from=railVector(a),to=railVector(b);
  railFacing=(from.lx+to.lx)*.5;
  for(let i=start;i<ptr;i+=9){
   const v=verts[i+7]===a?from:to;
   verts[i+4]=v.dx;verts[i+5]=v.dz
  }
 }
 function block(at,x,y,w,h,len,col,shade,mode=1,top=0){
  let [X,Y,Z]=P(at,x,y),p=t.view(at),a=w*.5,b=len*.5;
  const Q=(f,g,l)=>[X+a*f*p.c+b*g*p.s,Y+l,Z-a*f*p.s+b*g*p.c];
  let A=Q(-1,-1,0),B=Q(1,-1,0),C=Q(1,1,0),D=Q(-1,1,0),E=Q(-1,-1,h),F=Q(1,-1,h),G=Q(1,1,h),J=Q(-1,1,h);
  const lit=(c,x,z)=>tint(c,.79+.26*max(0,x*(sun[0]*p.c-sun[2]*p.s)+z*(sun[0]*p.s+sun[2]*p.c)));
  const shop=mode>1.12&&mode<1.45;
  function facade(x,z){
   const az=mod(atan2(x*p.c+z*p.s,z*p.c-x*p.s)/TAU,1);
   if(mode>9.51)return mode;
   return shop?mode+.074*az:mode<1.5?mode:2+(mode>2.05?.23:0)+.19*az
  }
  const uprights=shop?1:h*.34,front=shop?max(1,round(w/10)):w*.54,flank=shop?max(1,round(len/10)):len*.54;
  face(A,B,F,E,lit(col,0,-1),facade(0,-1),front,uprights);face(B,C,G,F,lit(shade,1,0),facade(1,0),flank,uprights);
  face(D,A,E,J,lit(shade,-1,0),facade(-1,0),flank,uprights);face(C,D,J,G,lit(col,0,1),facade(0,1),front,uprights);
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
  face(a,b,c,e,0xffffff,10,1,row*.1875+.002,0,(row+1)*.1875-.002)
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
  const x=-Wd-6,deck=waterOffset(d)+.65;
  block(d,x-8,deck,16,.34,2.5,0x9e886e,0x615c57);
  block(d,x-16,deck,2.6,.32,23,0xaa987e,0x635c51);
  for(let z of [-9,0,9])block(d+z,x-16,deck-2,.42,2.8,.44,0x786d59,0x5b5751);
 }
 function sailing(d,x,scale){
  const wy=waterOffset(d),span=7.1*scale;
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
  // The actual shoreline is centred on the course, giving side views parallax.
  const cx=t.pts.reduce((s,p)=>s+p.x,0)/t.N,cz=t.pts.reduce((s,p)=>s+p.z,0)/t.N;
  const r=5200;face([cx-r,seaLevel,cz-r],[cx+r,seaLevel,cz-r],[cx+r,seaLevel,cz+r],[cx-r,seaLevel,cz+r],0x647272,5);
  const radius=t.pts.reduce((outer,p)=>max(outer,hypot(p.x-cx,p.z-cz)),0);
  const shore=radius+565;
  const bank=(a,r,y)=>[cx+sin(a)*r,y,cz+cos(a)*r];
  const landWeight=a=>{
   const f=limit((abs(ang(a))-.80)/.75,0,1);return f*f*(3-2*f)
  };
  const reach=(a,layer)=>shore+layer*(300+70*sin(a*3+1.1))+98*sin(a*3+.2)+55*cos(7*a-.8)+19*sin(a*12+layer*.43);
  const crest=(a,layer)=>layer===0?12+15*sin(a*3+.8)**2+5*cos(a*11)+2*sin(a*36):
    57+43*sin(a*2-.73)**2+18*cos(a*7)+13*sin(a*13+.8)+8*cos(a*29)+4*sin(a*48);
  for(let layer=1;layer>=0;layer--){
   const soil=night?(layer?0x302d47:0x202433):(layer?0x806472:0x4d4a50);
   const flanks=night?(layer?0x302d46:0x28283b):(layer?0x906f78:0x65555c);
   const segments=256;
   function section(a){
    const at=reach(a,layer),weight=landWeight(a),h=weight*(crest(a,layer)-seaLevel);
    return [bank(a,at-11,seaLevel-1),bank(a,at+28+11*sin(a*19),seaLevel+h*.29),bank(a,at+97,h+seaLevel)]

   }
   for(let i=0;i<segments;i++){
    const a=i*TAU/segments,b=(i+1)*TAU/segments,A=section(a),B=section(b);
    for(let j=0;j<2;j++){
     const base=j?flanks:soil;
     const hue=(angle,k)=>tint(base,.83+.08*cos(angle-.35)+.08*k+.065*sin(angle*11+k)+.059*cos(angle*23));
     V(A[j],hue(a,j),0,0,1.47);V(B[j],hue(b,j),1,0,1.47);V(B[j+1],hue(b,j+1),1,1,1.47);
     V(A[j],hue(a,j),0,0,1.47);V(B[j+1],hue(b,j+1),1,1,1.47);V(A[j+1],hue(a,j+1),0,1,1.47);
    }
   }
  }
  // Distinct horizons break up the uniformly wrapped sea wall: layered foothill spurs,
  // compact nightlife districts and a stepped port rather than one repeated skyline.
  const ridges=t.index===2?[
   [1.53,155,550,0x454351],[2.32,188,650,0x504753],[3.72,135,550,0x53505a],[4.23,186,670,0x4c4551]
  ]:night?[[1.65,48,450,0x28283a],[3.07,44,430,0x292839],[4.34,59,510,0x272737]]:[
   [1.49,83,450,0x7a7476],[3.2,84,430,0x78685e],[4.55,58,490,0x695d5e]];
  for(const [az,peak,depth,clr] of ridges){
   const section=k=>{
    const f=k/12,b=az+(f-.5)*.73,w=sin(f*PI),rr=reach(b,0)-22;
    return [bank(b,rr,seaLevel-.5),bank(b,rr+depth*.37,seaLevel+peak*w*(.42+.12*sin(b*11))),
     bank(b,rr+depth,seaLevel+peak*w*(.83+.17*cos(b*18)))];
   };
   for(let j=0;j<12;j++){const A=section(j),B=section(j+1);for(let k=0;k<2;k++)
    face(A[k],B[k],B[k+1],A[k+1],tint(clr,(k===0?.84:1.01)+.10*sin(j*2.3)),1.47)}
  }
  // Housing and harbour blocks stand at the water line in small districts.
  for(let i=0;i<216;i++){
   const a=i*TAU/216,cluster=.47*cos(a*3-.8)+.31*sin(a*5)+.22*cos(a*8+.4);
   if(landWeight(a)<.41||cluster<-.05||rnd(i+12)>.58+.31*cluster)continue;
   const distance=reach(a,0)+1+rnd(i+31)*18;
   const x=cx+distance*sin(a),z=cz+distance*cos(a),w=4+rnd(i+6)*7,l=3+rnd(i+7)*7;
   const h=2+max(0,cluster)*27+rnd(i+9)*13+(rnd(i+29)>.89?27:0);
   const wall=night?0x232238:0x665459,b=night?0x2c2a40:0x796464;
   const base=seaLevel-.4,A=[x-w,base,z-l],B=[x+w,base,z-l],C=[x+w,base,z+l],D=[x-w,base,z+l];
   const top=base+(h+12)*landWeight(a),roof=o=>[o[0],top,o[2]],E=roof(A),F=roof(B),G=roof(C),J=roof(D),floors=(top-base)*.28;
   face(A,B,F,E,wall,1.49,w*.65,floors);face(B,C,G,F,b,1.49,l*.65,floors);
   face(C,D,J,G,b,1.49,w*.65,floors);face(D,A,E,J,wall,1.49,l*.65,floors);
   face(E,F,G,J,b,1.47)
  }
  const q=2300;
  for(const [a,b,c,d] of [
   [[-q,-q,q],[q,-q,q],[q,q,q],[-q,q,q]],[[q,-q,q],[q,-q,-q],[q,q,-q],[q,q,q]],
   [[q,-q,-q],[-q,-q,-q],[-q,q,-q],[q,q,-q]],[[-q,-q,-q],[-q,-q,q],[-q,q,q],[-q,q,-q]],
   [[-q,q,q],[q,q,q],[q,q,-q],[-q,q,-q]],[[-q,-q,q],[-q,-q,-q],[q,-q,-q],[q,-q,q]]])face(a,b,c,d,0xffffff,11);
 }
 // Layered conifer silhouettes are always present; smaller branches are budgeted separately.
 function cedar(d,x,h,y){
  const root=P(d,x,y),local=(r,a,z)=>[root[0]+cos(a)*r,root[1]+z,root[2]+sin(a)*r];
  beam(root,local(0,0,h*.79),h*.016,0x6a5848,0x4c483b);
  const greens=t.index===2?[0x3e4b37,0x4c5b40,0x566449]:[0x52614a,0x58684a,0x61734f];
  function tiers(n,segments,small){
   lod=small;
   for(let tier=0;tier<n;tier++)for(let j=0;j<segments;j++){
    const a=j*TAU/segments+d+tier*.41,b=(j+1)*TAU/segments+d+tier*.41;
    const z=h*(.19+tier*.62/n+(small?.048:0)),rad=h*(.27-.19*tier/n)*(small?1.09:1.);
    const ring=(az,k)=>(.87+.24*rnd(d+az*11+tier*13+k*.001))*rad;
    const A=local(ring(a,j),a,z),B=local(ring(b,j+1),b,z-h*.015),C=local(0,0,z+h*(.43-.13*tier/n));
    const c=tint(greens[(tier+j)%3],.76+.28*max(0,cos(a)*sun[0]+sin(a)*sun[2]));
    if(small){const tip=local(rad*1.12,a+(b-a)*.46,z-h*.054);V(A,c,0,0,7);V(C,c,.5,1,7);V(tip,tint(c,.77),1,0,7);V(tip,tint(c,.77),0,0,7);V(C,c,.5,1,7);V(B,c,1,0,7)}
    else {V(A,tint(c,.83),0,0,7);V(B,c,1,0,7);V(C,c,.5,1,7)}
   }
   lod=false;
  }
  tiers(4,6,false);
  if(abs(x)<Wd+39)tiers(4,6,true);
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
  const frontage=1.15+.10*floor(rnd(seed+31)*3);
  block(d,x,-.65,width+2,4.45,length+2,base,base,frontage);
  block(d,x,3.67,width+3.2,.33,length+3.2,dark,base);
  block(d,x,4.0,width,h-4,length,body,body,tower?2.12:2.0);
  const faceX=x-side*(width*.5+.04);
  if(night){
   const trim=i%3===0?0xee578e:i%3===1?0x6299e4:0x59c6c6;
   block(d,faceX-side*.06,4.12,.24,.115,length+1.75,trim,trim);
   // Shop row is the larger light source; narrow coloured trim tints its edge.
   lighting.emit(d,faceX-side*1.2,5.2,length*.46,.36,0);
   lighting.emit(d,faceX-side*.06,6.4,length*.5,i%3===0?.36:.24,i%3===0?2:1);
   if(i%3!==1){
    block(d,faceX-side*1.24,3.45,2.42,.20,length*.78,0x3e464d,dark);
    block(d,faceX-side*2.34,3.43,.10,.055,length*.76,0xc0b49b,0xa6937c)
   }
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
 // Signs and pavement structures share the original static geometry batch.
 function districtPanel(A,B,C,D,id,vertical=false){
  // Preserve the actual lettering proportions. A wide wall or narrow shelter
  // still has a natural-sized nameplate with space at its ends.
  const aspect=vertical?.125:3;
  const length=hypot(...A.map((v,i)=>B[i]-v)),height=hypot(...A.map((v,i)=>D[i]-v));
  const inset=(a,b,t)=>a.map((v,i)=>mix(v,b[i],t));
  if(length>height*aspect){
   const trim=(1-height*aspect/length)*.5;
   [A,B,C,D]=[inset(A,B,trim),inset(B,A,trim),inset(C,D,trim),inset(D,C,trim)]
  }else if(height>length/aspect){
   const trim=(1-length/(aspect*height))*.5;
   [A,B,C,D]=[inset(A,D,trim),inset(B,C,trim),inset(C,B,trim),inset(D,A,trim)]
  }
  const x=vertical?384+(id-3)*32:(id%2)*192,y=vertical?0:floor(id/2)*64;
  const w=vertical?32:192,h=vertical?256:64;
  face(A,B,C,D,0xffffff,9.75,(x+w-1)/512,(y+1)/512,(x+1)/512,(y+h-1)/512)
 }
 function streetFurniture(d,x,side){
  block(d,x,.10,.70,.31,3.1,0x514b42,0x3e4341);
  block(d,x,.41,.75,.13,3.36,0x9a7960,0x6c5a4d);
  for(const offset of [-1.08,1.08])block(d+offset,x+side*.26,.51,.09,.43,.09,0x515551,0x41494a);
  block(d,x+side*.27,.76,.10,.18,3.30,0x92745c,0x66574d)
 }
 // A small street tree grows out of an actual tree pit. Individual clumps
 // catch evening light and keep the canopy open above the driver sightline.
 function streetTree(d,x,height,side){
  const foot=P(d,x,.10),fork=P(d+.16,x+side*.10,height*.51);
  const pit=night?0x555457:0xa39985;
  block(d,x,-.12,2.12,.35,2.48,pit,0x6b675c);
  block(d,x,.23,1.75,.025,2.05,0x56544a,0x4c4d40);
  beam(foot,fork,.12,0x726453,0x584f46);
  for(let j=0;j<3;j++){
   const angle=j*TAU/3+.32*sin(d),radius=j===2?.42:1.08;
   const cx=x+cos(angle)*radius,cd=d+sin(angle)*radius,h=height*(j===2?.91:.75);
   const branch=P(cd,cx,h-.28);beam(fork,branch,.075,0x73664e,0x51483d);
   const center=P(cd,cx,h),r=height*(j===2?.255:.30),rings=[];
   const leaf=night?0x495747:0x788556;
   for(const [level,width] of [[-.56,.61],[-.02,1],[.52,.73]]){
    const ring=[];
    for(let k=0;k<7;k++){
     const a=angle+k*TAU/7,rough=.90+.18*rnd(k+j*7+d);
     const normalLight=.73+.25*max(0,width*(cos(a)*sun[0]+sin(a)*sun[2])+.75*level);
     ring.push([[center[0]+cos(a)*r*rough*width,center[1]+r*(level+.09*sin(3*a)),center[2]+sin(a)*r*rough*width],
      tint(leaf,normalLight*(.91+.19*level))])
    }
    rings.push(ring)
   }
   const peak=[center[0]-.13*r,center[1]+.78*r,center[2]],low=[center[0],center[1]-.72*r,center[2]];
   const emit=v=>V(v[0],v[1],0,0,7);
   for(let k=0;k<7;k++){
    const n=(k+1)%7;
    for(let layer=0;layer<2;layer++){
     const a=rings[layer],b=rings[layer+1];emit(a[k]);emit(a[n]);emit(b[n]);emit(a[k]);emit(b[n]);emit(b[k])
    }
    emit(rings[2][k]);V(peak,tint(leaf,1.08),0,0,7);emit(rings[2][n]);
    emit(rings[0][n]);V(low,tint(leaf,.54),0,0,7);emit(rings[0][k])
   }
   // Leaf clusters live only in detailed VBO; keep the existing low silhouette.
   // 12 cards per crown, varying normals, no extra textures, no collision.
   const oldLOD=lod;lod=true;
   for(let k=0;k<12;k++){
    const up=1-2*(k+.5)/12,a=k*2.39996+angle,fl=sqrt(1-up*up),n=[cos(a)*fl,up,sin(a)*fl];
    const reach=r*(.70+.22*rnd(k+d+j)),size=r*(.34+.12*rnd(k*5+j+d));
    const o=[center[0]+n[0]*reach,center[1]+n[1]*reach*.77,center[2]+n[2]*reach];
    const w=[n[0]+.5*(rnd(k+d)-.5),n[1]*.6+.4*(rnd(k*3+d)-.5),n[2]+.5*(rnd(k*7+d)-.5)],l=hypot(...w)||1;
    const g=hypot(w[0],w[2])||1,u=[w[2]/g,0,-w[0]/g],v=[-u[2]*w[1]/l,(u[2]*w[0]-u[0]*w[2])/l,u[0]*w[1]/l];
    const corner=(p,q)=>o.map((c,i)=>c+size*(p*u[i]+q*v[i]));
    const glow=tint(leaf,.72+.36*max(0,n[0]*sun[0]+n[1]*sun[1]+n[2]*sun[2])+.13*up),id=k+12*j;
    face(corner(-1,-1),corner(1,-1),corner(1,1),corner(-1,1),glow,7.2,id+.98,.98,id+.02,.02)
   }
   lod=oldLOD;
  }
  lighting.box(d,x,height*.50,2.6,height*.48,2.6)
 }

 function districtLot(i,d,side,originalX){
  const lot=floor((i-(side<0?6:2))/8);
  const kind=mod(lot+(side<0?1:3)+2*floor(lot/7),7),seed=i+side*31;
  const front=(Wd+5.9+rnd(seed)*2.1)*side,depth=10.7+2*rnd(seed+9),length=21+7*rnd(seed-3);
  const x=front+side*depth*.5,end=length*.5;
  const origin=P(d,front,0),guide=t.view(d);
  const point=(z,offset,y)=>[origin[0]+guide.s*z+guide.c*offset*side,origin[1]+y,origin[2]+guide.c*z-guide.s*offset*side];
  function pane(A,B,C,D,id,normal,slot=-1){
   const col=(id%2)*256,row=256+floor(id/2)*64;
   const start=slot<0?0:[0,.48,.16,.30][slot%4],span=slot<0?1:.52;
   face(A,B,C,D,0xffffff,9.81+.074*mod(normal/TAU,1),(col+1+254*(start+span))/512,(row+1)/512,(col+1+254*start)/512,(row+63)/512)
  }
  function wallSign(z,left,right,y,height,id){
   // The face toward the approaching driver can be read from the road.
   const lo=min(left,right),hi=max(left,right);
   districtPanel(point(z,(lo-front)*side,y),point(z,(hi-front)*side,y),point(z,(hi-front)*side,y+height),point(z,(lo-front)*side,y+height),id)
  }
  function blade(z,y,id){
   const anchor=front-side*.28;
   block(d+z,anchor,y+.34,.17,4.1,.18,0x585951,0x494846);
   block(d+z,anchor-side*.52,y+4.21,1.25,.13,.18,0x67655a,0x46453e);
   const left=min(anchor-side*.21,anchor-side*1.07),right=max(anchor-side*.21,anchor-side*1.07);
   block(d+z,(left+right)*.5,y,right-left,4,.15,0x5a534f,0x454442);
   districtPanel(P(d+z-.081,left,y),P(d+z-.081,right,y),P(d+z-.081,right,y+4),P(d+z-.081,left,y+4),id,true);
   districtPanel(P(d+z+.081,right,y),P(d+z+.081,left,y),P(d+z+.081,left,y+4),P(d+z+.081,right,y+4),id,true)
  }
  if(kind===1||kind===4||kind===6){
   // Offsets and varied gaps let the street turn reveal a second row of buildings.
   architecture(i,d+1.8*sin(seed),originalX+side*(2.0+3.1*rnd(seed+19)),side);
   const verge=(Wd+3.2)*side;
   if(kind===4){streetFurniture(d-5,verge,side);streetFurniture(d+2.0,verge,side)}
   if(kind!==1){
    streetTree(d+8.6,verge,night?4.8:5.3,side)
   }
   return
  }
  if(kind===3||kind===5)streetTree(d+end*.69,(Wd+2.61)*side,night?4.6:5.4,side);
  const hall=!night&&(kind===0||kind===3),theatre=night&&(kind===0||kind===3);
  const cream=night?0xb7aa9e:0xcaba9e,wood=night?0x60464a:0x8e715e;
  const trim=hall?0x57776c:theatre?0x9b6781:night?0x537978:0x776856;
  const id=hall?(kind===0?1:0):theatre?4:night?(kind===2?5:6):kind===2?2:3;
  const h=hall?5.7:theatre?9.8:night?6.4:5.1;
  // The plinth is buried beneath the sloping sidewalk; a shallow platform
  // meets the lower end of the lot on the curve.
  block(d,x,-1.1,depth+.54,1.47,length+.74,0x8d8375,0x756d61);
  block(d,x,.30,depth,h-.30,length,hall?0xc3b091:theatre?0x886d78:cream,wood,hall?9.59:9.54);
  const glass=.12,frame=night?0x383c48:0x566362;
  const bays=hall?4:3,bayWidth=(length-1.4)/bays;
  for(let j=0;j<bays;j++){
   const z=-end+.70+(j+.5)*bayWidth,half=bayWidth*.448,y=hall?.62:.46,top=hall?3.85:3.42;
   const A=point(z-half,-glass,y),B=point(z+half,-glass,y),C=point(z+half,-glass,top),D=point(z-half,-glass,top);
   // Rooms have their own window and mullions; shop names are on separate signs.
   if(side<0)pane(A,B,C,D,id,guide.h-side*PI*.5,j);
   else pane(B,A,D,C,id,guide.h-side*PI*.5,j);
   block(d+z,front-side*.16,y-.13,.16,.16,2*half+.25,frame,frame);
   block(d+z,front-side*.165,y,.12,top-y,.074,frame,frame)
  }
  // Small glass entry behind the existing street frame; visual-only detail.
  // Position in centre of one bay, leave the road and sidewalk width untouched.
  {
   const z=-end+.70+(floor(bays*.5)+.5)*bayWidth,out=front-side*.24,tall=2.42,base=hall?.36:.30;
   const oldLOD=lod;lod=true;
   for(const k of [-1,1])block(d+z+k*1.02,out,base,.20,tall+.12,.11,frame,frame);
   block(d+z,out,base+tall,.24,.16,2.15,frame,frame);
   for(const k of [-1,1])block(d+z+k*.04,out,base,.10,tall,.055,frame,frame);
   for(const k of [-1,1])block(d+z+k*.15,front-side*.36,base+.72,.05,.78,.045,0xc9c2ae,0x9c9686);
   block(d+z,front-side*.62,base-.17,.78,.10,2.3,0x8f897c,0x6c675e);
   lod=oldLOD;
  }
  // A continuous fascia faces the pavement, with one readable name per lot.
  function fascia(z,offset,y,half,height){
   const left=z+half*side,right=z-half*side;
   districtPanel(point(left,offset,y),point(right,offset,y),point(right,offset,y+height),point(left,offset,y+height),id)
  }
  if(hall){
   fascia(0,-.26,4.01,length*.31,1.39);
  }else if(theatre){
   fascia(0,-3.01,3.76,length*.33,.68);
   fascia(0,-.81,6.96,length*.24,1.88)
  }else fascia(0,-.22,3.91,length*.36,1.30);
  // The approach elevation has openings as well as a return onto the street.
  for(const z of [-end-.04,end+.04]){
   for(let k=0;k<2;k++){
    const lo=.55+k*depth*.47,hi=lo+depth*.40;
    pane(point(z,lo,.63),point(z,hi,.63),point(z,hi,3.19),point(z,lo,3.19),id,guide.h+(z<0?PI:0));
   }
  }
  if(hall){
   // A pitched market roof with a glazed clerestory stands low against the apartments.
   const steel=0x657d78,roof=0x8b9690;
   face(point(-end-.65,-.64,h),point(end+.65,-.64,h),point(end+.65,depth*.56,h+2.25),point(-end-.65,depth*.56,h+2.25),roof);
   face(point(-end-.65,depth*.56,h+2.25),point(end+.65,depth*.56,h+2.25),point(end+.65,depth+.5,h),point(-end-.65,depth+.5,h),steel);
   for(const z of [-end,end]){
    V(point(z,0,h),cream);V(point(z,depth*.56,h+2.25),cream);V(point(z,depth,h),trim)
   }
   block(d,front-side*.42,h-.62,1.1,.35,length+.78,steel,trim);
   for(const z of [-end+1,-end+length*.33,-end+length*.66,end-1]){
    block(d+z,front-side*1.84,.10,.14,2.98,.16,0x645b4b,wood);
    beam(point(z,-1.85,2.7),point(z,-.14,3.55),.055,wood)
   }
   for(let j=0;j<9;j++){
    const a=-end+length*j/9,b=-end+length*(j+1)/9;
    face(point(a,-.15,3.59),point(b,-.15,3.59),point(b,-2.20,3.03),point(a,-2.20,3.03),j%2?0xc4b899:0x759886)
   }
   for(const z of [-end*.53,end*.52]){
    const stall=front-side*1.25;
    block(d+z,stall,.12,.82,.75,2.18,0x927557,0x6e5947);
    block(d+z,stall,.86,.94,.10,2.35,0xb0946c,0x8c7758);
    for(let k=0;k<3;k++){
     const dz=z+(k-1)*.69;block(d+dz,stall,.96,.64,.21,.59,0xa88f68,0x806744);
     block(d+dz,stall,1.17,.53,.13,.47,[0xa98d55,0x7d8a58,0xa47951][k],0x7b714f)
    }
   }
   wallSign(-end-.035,front+side*1.2,front+side*(depth-1.2),3.75,1.50,id);
   block(d-end+2.3,front-side*.8,.12,1.2,.54,2.24,0xa78558,0x775f46);
   block(d-end+3.1,front-side*.85,.65,.76,.42,.8,0x8d784d,0x6f614a)
  }else if(theatre){
   // Stepped crown, shallow marquee and a double-sided vertical cinema sign.
   for(let k=0;k<3;k++)block(d+end*.1,x,h+k*.49,depth-.9*k,.51,length*(.77-.13*k),0x887785,0x624f60);
   block(d,front-side*1.38,3.66,3.15,.78,length*.78,0x725461,0x6a4d53);
   block(d,front-side*2.89,3.80,.105,.24,length*.80,0xeac4a1,0xd5aa92);
   for(const z of [-end*.36,0,end*.36]){
    block(d+z,front-side*.41,5.17,.64,4.28,.23,0xb2a2a0,0x816669);
    block(d+z,front-side*.73,5.49,.035,3.39,.07,0xe6c7a6,0x976b67)
   }
   blade(-end*.73,4.51,4);
   for(const off of [-.33,-.16,0,.16,.33])block(d+length*off,front-side*2.69,3.60,.18,.07,.29,0xf0dba6,0x93877a);wallSign(-end*.39-.06,front-side*2.84,front-side*.13,3.73,.58,4)
  }else{
   block(d,front-side*1.20,3.55,2.78,.23,length*.86,night?0x50636a:0x968777,trim);
   for(const z of [-end*.74,end*.74])block(d+z,front-side*2.25,.11,.20,3.45,.20,trim,trim);
   block(d,front-side*.16,h-.33,.42,.28,length+.28,trim,trim);
   wallSign(-end-.04,front+side*.6,front+side*(depth-.9),3.7,1.24,id);
   blade(-end*.55,3.18,night?(id===5?5:6):3);
   streetFurniture(d+end*.52,front-side*1.40,side)
  }
  // An offset upper building preserves skyline density without covering the low frontage.
  const rearX=x+side*(depth*.5+10.7),rearH=night?20+rnd(seed+8)*48:11+rnd(seed)*14;
  const back=night?0x414355:0xb0a398;
  block(d+6,rearX,-.9,14,rearH,length*.81,back,back,night?2.15:2);
  block(d+7,rearX,rearH-.9,10.7,night?2.6:1.15,length*.55,trim,trim);
  if(!night&&kind===0)block(d+4,rearX,rearH*.65,14.45,.36,length*.83,0xaa9986,0x908772);
  // Step and reveal at the doors give the illuminated business a grounded threshold.
  block(d-end*.48,front-side*.47,.12,.94,.16,1.98,night?0x777477:0x9f9889,0x706b63);
  if(night){
   lighting.emit(d,front-side*.6,4.6,length*.36,theatre?.62:.56,id===6?1:0);
   if(theatre)lighting.emit(d,front-side*2.9,5.4,length*.30,.46,2)
  }
 }

 function bridgeTower(d){
  const color=bridge?0xb56e52:0x9a9185,dark=bridge?0x874e42:0x6e6862;
  for(const side of [-1,1]){
   const at=x=>(Wd+x)*side;
   const bed=waterOffset(d)-1.3;
   block(d,at(1.65),bed,2.8,2-bed,4.8,0x938e82,0x7c776e,1.065);
   block(d,at(1.65),bed+.85,3.4,.92,5.4,0x888780,0x737673);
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
   if(i%15===(side>0?2:9)){
    const wall=x+side*.49,near=d+side*1.10,far=d-side*1.10;
    block(d,wall,1.71,.115,1.09,2.29,0x354740,0x39473e);
    const mount=wall-side*.075;
    face(P(near,mount,1.75),P(far,mount,1.75),P(far,mount,2.75),P(near,mount,2.75),
      0xffffff,10,.997,.753,.753,.997)
   }
   span(d,d+4,x,0,9,9,0x353c45,8);
   span(d,d+4,x+side*.48,x*.74,6.9,9.01,0x48545d,8);
   span(d,d+4,x+side*.46,x+side*.40,5.25,5.35,0x515455);
   span(d,d+4,x+side*.46,x+side*.40,5.41,5.48,0x424747);
   if(i%5===0){
    block(d,x*.77,8.67,.44,.12,2.26,0xe5e3cf,0xa3aaa6);
    block(d,x*.77,8.79,.52,.14,2.42,0x3f474a,0x323b3d)
   }
  }else if(i%11===(side>0?4:0)){
   const y=7.1,post=x+side*1.0;
   block(d,post,.15,.23,.49,.23,0x7a7973,steel);
   beam(P(d,post,.42),P(d,post,y-.85),.077,0x8d928d,0x5c6567);
   beam(P(d,post,y-.85),P(d,post-side*.32,y-.28),.072,0x969a93,steel);
   beam(P(d,post-side*.32,y-.28),P(d,x-side*1.8,y+.08),.062,0x9da29e,steel);
   block(d,x-side*1.9,y,.76,.15,.36,steel,0x4c5154);
   block(d,x-side*1.91,y-.035,.56,.056,.29,night?0xffe1af:0xd5d1bc,night?0xf5deb7:0xaaa89d);
   lighting.box(d,post,.1,.18,7,.25);
   if(night||!visual.legacy&&visual.night>.5)lighting.emit(d,x-side*1.9,7.1,0,.78,0)
  }
 }
 // Roadside geometry is visual only: every piece terminates beyond the driveable edge
 // or below its surface. Width, track spline and all collision data remain authored by track.js.
 function roadSupport(a,b,side,elevated,tunnel,town,waterfront){
  const x=Wd*side,S=n=>x+n*side,surface=(l,r,z,z1,col)=>span(a,b,S(l),S(r),z,z1,col);
  if(tunnel){
   // Outer side of the tunnel plus rectangular liner rings outside the drive envelope.
   surface(.58,1.3,8.99,8.99,0x716e66);surface(1.3,1.33,9.08,-.7,0x5d5b58);
   if(t.longRoute){
    // Enclose the bore in a cut-and-cover/rock mass connected to the valley floor.
    // A separate outer cap sits above fixture ceiling; nothing crosses the drive envelope.
    span(a,b,0,S(1.36),10.14,10.14,0x706958,1.46);
    const edge=[1.36,3.5,13,25,42],height=[10.14,10.2,6.5,-4,-15];
    for(let k=0;k<edge.length-1;k++){
     const col=tint(t.index===1?0x51535a:0x6e735e,.91+.09*sin(a*.03+k));
     surface(edge[k],edge[k+1],height[k],height[k+1],col)
    }
    if(!isTunnel(t,a-3.99)||!isTunnel(t,b+.01)){
     const d=!isTunnel(t,a-3.99)?a:b;
     for(let k=0;k<edge.length-1;k++)face(P(d,S(edge[k]),height[k]),P(d,S(edge[k+1]),height[k+1]),P(d,S(edge[k+1]),-15),P(d,S(edge[k]),-15),0x68665e,1.46)
    }
   }
   if(ci%4===0){block(a,S(.77),.73,.42,7.18,.34,0x7c776d,0x5a5953);
    block(a,S(.57),7.86,.31,1.21,.43,0x827b6c,0x656257)}
   if(!isTunnel(t,a-3.99)||!isTunnel(t,b+.01)){
    const d=!isTunnel(t,a-3.99)?a:b,off=side*1.3;
    block(d,S(1.15),-.95,1.45,10.67,1.55,0x8f8676,0x65645d);
    for(let j=0;j<3;j++)block(d+(j-1)*.37,S(1.06),1.00,.17,7.28,.14,0x898371,0x777365);
    if(side===1){
     block(d,0,9.07,2*Wd+5.8,.78,1.78,0x98907f,0x77726a);
     block(d,0,9.83,2*Wd+4.1,.22,2.10,0xa7a08d,0x89867e)
    }
    beam(P(d,S(.86),4.22),P(d+off,S(4.3),-1.04),.24,0x6c6861,0x545450)
   }
   return
  }
  if(elevated){
   // Visible load path: deck nosing, parallel beams, crosshead, twin piers, footing.
   surface(.44,.77,-.06,-.58,0x92887a);surface(.75,.27,-.58,-.97,0x625e58);
   surface(-2.38,-2.38,-1.28,-2.28,0x736e66);
   surface(-2.38,-3.22,-2.28,-2.28,0x575752);
   surface(-3.22,-3.22,-2.28,-1.28,0x686761);
   if(ci%14===0){
    const bed=t.longRoute?(t.sector(a)==='bridge'?min(-25,waterOffset(a)-1.1):-23):waterOffset(a)-1.1;
    block(a,S(-2.65),-2.78,5.4,.53,2.92,0x827c71,0x6a6963);
    block(a,S(-2.55),bed,2.15,max(.2,-2.73-bed),1.83,0x888377,0x6a675f,1.065);
    block(a,S(-2.55),bed,4.14,1.03,3.46,0x8d8577,0x716c64);
    block(a,S(-2.55),-1.42,2.22,.19,1.79,0x524f4a,0x57524a);
    if(side===1)block(a,0,-2.53,2*Wd-4.6,.45,1.32,0x7d7770,0x676360)
   }
   return
  }
  // Distinct cleaved concrete or gravel verge, recess and narrow drain trough.
  const curb=night?0x64616b:0xb0a48f,gravel=night?0x45484e:0x7f7969;
  surface(.29,.73,.12,.11,curb);surface(.73,.88,.11,-.10,0x514f46);
  surface(.88,1.22,-.10,-.10,night?0x282a33:0x585448);
  surface(1.22,1.43,-.10,.12,curb);surface(1.43,2.26,.124,.125,gravel);
  if(ci%6===(side===1?2:4)){
   block(a+1.8,S(1.07),-.095,.36,.027,1.18,0x5d5f5a,0x434640);
   lod=true;for(let k=0;k<4;k++)block(a+1.39+k*.24,S(1.07),-.061,.36,.021,.049,0x8b8e83,0x515955);lod=false
  }
  if(ci%3===0)block(a+1,S(.34),-.06,.40,.18,.37,0x8b8479,0x6c6860);
  if(waterfront&&ci%3===0){
   // Stone quays read as a wall with coping and anchored rail, not the edge of a flat strip.
   const at=S(5.5);
   block(a+2,at,.12,.58,.34,4.001,0x9b8b74,0x83725e);
   block(a+2,at,.4,.30,.95,.37,0x635f54,0x484740);
   beam(P(a,at,1.29),P(b,at,1.29),.049,0x756e60,0x5a584d)
  }
 }
 function barrier(d,side,elevated,tunnel){
  const x=Wd*side;
  // Keep the barrier material in [8.75, 9], encoding its back-facing cosine.
  const inner=tunnel?9:9-.25*max(0,side*railFacing);
  if(elevated||tunnel){
   span(d,d+4,x+.33*side,x+.01*side,0,.33,0x8f8880,inner);
   span(d,d+4,x+.01*side,x+.19*side,.33,.66,0xa09b8f,inner);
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
    span(d,d+4,x+a[1]*side,x+b[1]*side,a[0],b[0],[0x737779,0xa6a49b,0x707579,0xb2afa2][k],inner)
   }
   block(d,x+.24*side,.12,.11,.57,.16,0x6c6b64,0x767874)
  }
  if(ci%5===2){
   const anchor=elevated?.64:.62;
   block(d,x-.017*side,anchor,.046,.105,.16,side>0?0xd88258:0xe3cc9f,0xc5bdaf)
  }
 }
 // Procedural, metre-scale terrain unique to the long alignments. Real road
 // engineering inspiration, original authored coordinates, no copied map assets.
 function longLandscape(){
  const [loX,hiX,loZ,hiZ]=t.bounds,margin=650,step=64,near=t.pts.filter((_,i)=>i%8===0),nx=Math.ceil((hiX-loX+margin*2)/step),nz=Math.ceil((hiZ-loZ+margin*2)/step);
  const A=loX-margin,B=loZ-margin,grid=[];
  function sample(x,z){
   let best=Infinity,p=near[0];
   for(const q of near){const e=(q.x-x)**2+(q.z-z)**2;if(e<best){best=e;p=q}}
   const D=sqrt(best),side=(x-p.x)*p.c-(z-p.z)*p.s,sector=t.sector(p.i*4),wet=t.index===0&&side>0&&['coast','harbor','bridge'].includes(sector)||sector==='river'||sector==='bridge';
   const wave=sin(x*.0036)*cos(z*.0032)+.39*sin(x*.0107+z*.007)+.16*sin(x*.0201-z*.0272);
   let y=p.y-12+min(120,max(0,D-90))*(t.index===2?.68:.18)*wave;
   if(wet)y=mix(y,seaLevel-2,limit((D-22)/85,0,1));
   if(sector==='viaduct')y=min(y,p.y-18);
   if(sector==='bridge')y=min(y,p.y-23);
   // A generous clearance through the entire corridor avoids terrain clipping
   // on crests and inside bends despite the coarse distant grid.
   if(D<100)y=min(y,p.y-12);
   return [x,y,z]
  }
  for(let j=0;j<=nz;j++){const row=[];for(let i=0;i<=nx;i++)row.push(sample(A+i*step,B+j*step));grid.push(row)}
  for(let j=0;j<nz;j++)for(let i=0;i<nx;i++){
   const a=grid[j][i],b=grid[j][i+1],c=grid[j+1][i+1],d=grid[j+1][i];
   const color=tint(t.index===1?0x444650:t.index===2?0x52634c:0x69785c,.92+.08*sin(i*.74+j*.61)+.05*cos(j*.29-i*.53));
   face(a,b,c,d,color,1.46)
  }
  face([A-1500,seaLevel,B-1500],[A+(nx*step)+1500,seaLevel,B-1500],[A+nx*step+1500,seaLevel,B+nz*step+1500],[A-1500,seaLevel,B+nz*step+1500],0x647272,5);
  const q=max(10000,hiX-loX+3000,hiZ-loZ+3000);
  for(const [a,b,c,d] of [
   [[-q,-q,q],[q,-q,q],[q,q,q],[-q,q,q]],[[q,-q,q],[q,-q,-q],[q,q,-q],[q,q,q]],
   [[q,-q,-q],[-q,-q,-q],[-q,q,-q],[q,q,-q]],[[-q,-q,-q],[-q,-q,q],[-q,q,q],[-q,q,-q]],
   [[-q,q,q],[q,q,q],[q,q,-q],[-q,q,-q]],[[-q,-q,q],[-q,-q,-q],[q,-q,-q],[q,-q,q]]])face(a,b,c,d,0xffffff,11)
 }
 if(t.longRoute)longLandscape();
 else if(t.speedTrial){
  const xs=t.pts.map(p=>p.x),zs=t.pts.map(p=>p.z),loX=min(...xs)-1000,hiX=max(...xs)+1000,loZ=min(...zs)-1000,hiZ=max(...zs)+1000;
  face([loX,-.24,loZ],[hiX,-.24,loZ],[hiX,-.24,hiZ],[loX,-.24,hiZ],0x676f59);
 }else countryside();
 const distantEnd=ptr/9;
 if(t.field)TianshiField.draw({V,face,tint,first,geoFirst,N:t.N,at:()=>ptr/9,sun});else
 for(let i=0;i<t.N;i++){
  first[i]=ptr/9;geoFirst[i]=geo.length/9;ci=i;const a=i*4,b=a+4,n=i/t.N;
  if(t.speedTrial){
   // Flat, broad, unbroken proving ground: visual edges exactly match physical guards.
   span(a,b,-Wd,Wd,0,0,0x3d4145,0);
   for(const side of [-1,1]){
    const x=Wd*side;
    span(a,b,x,x+4*side,.005,-.16,0x848783);
    span(a,b,x-.3*side,x-.16*side,.014,.014,0xe5e7df);
    span(a,b,x+.06*side,x+.06*side,.0,1.35,0x929ba1,9);
    span(a,b,x+.06*side,x+.22*side,1.35,1.35,0x59636c);
    if(i%5===0)block(a,x+.18*side,0,.16,1.45,.20,0x677078,0x818991);
   }
   if(i%3===0)for(const x of [-Wd*.5,0,Wd*.5])span(a,b,x-.072,x+.072,.014,.014,0xe8e5d9);
   // Small 100m distance cues and a contrasting finish-of-straight braking band.
   if(i%25===0)for(const side of [-1,1])block(a,Wd*side+.6*side,0,.22,1.85,.28,0xd4c38a,0x818991);
   if((a>=3700&&a<4000)||(a>=8800&&a<9100))if(i%4===0)for(const side of [-1,1])span(a,b,(Wd-1.4)*side,(Wd-.55)*side,.018,.018,0xd5b35b);
   continue;
  }
  if(t.longRoute){
   const sector=t.sector(a+.01),tunnel=isTunnel(t,a+.01),elevated=elevatedRoad(t,a+.01),urban=['city','harbor','village','river'].includes(sector);
   pavement(a,b,tunnel,elevated);
   // Lane-scale paved shoulders and actual physical guard positions.
   if(i%3===0)for(const lane of [-Wd*.5,0,Wd*.5])span(a,b,lane-.065,lane+.065,.014,.014,0xe5e5db);
   if(t.sprint){
    // Distinct staging gantry and actual finish gate; runoff remains physical.
    if(i===12||a===t.finishDistance)gantry(a,true);
    else if(i%260===100&&a<t.finishDistance-100)gantry(a,false);
    if(a===t.finishDistance||i===12){for(let k=0;k<20;k++){let l=-Wd+k*Wd/10;span(a,b,l,l+Wd/10,.026,.026,k%2?0xf2eadd:0x292d34)}}
    if(i===0||i===t.N-1){const end=i===0?0:t.L;block(end,0,-.10,2*Wd+.12,2.14,.28,0x87857a,0x676861);for(let k=0;k<10;k++)block(end,-Wd+(k+.5)*Wd/5,.8,Wd/5-.025,.42,.34,k%2?0xe6d291:0x2e3540,0x535753);face(P(end,-Wd,0),P(end,Wd,0),P(end,Wd,-14),P(end,-Wd,-14),0x64665b,1.46)}
   }else if(i===0||i===15||i%260===100)gantry(a,i===0||i===15);
   for(const side of [-1,1]){
    const x=Wd*side;
    barrier(a,side,elevated,tunnel);fixtures(i,a,side,tunnel);roadSupport(a,b,side,elevated,tunnel,urban,t.index===0&&side>0&&['coast','harbor'].includes(sector));
    span(a,b,x-.26*side,x-.12*side,.013,.013,0xe3e3dc);
    if(tunnel)continue;
    // Deck edge and actual piers to valley floor; underpasses are scenic,
    // never an alternate racing route. No physical road self-intersection.
    if(elevated){
     span(a,b,x+.38*side,x+.38*side,.02,-1.35,0x747779);
     span(a,b,0,x+.38*side,-1.35,-1.35,0x696b6c);
     // Support piers now generated by roadSupport.
     if(sector==='viaduct'&&i%18===(side<0?7:0)){
      const setback=Wd+32+rnd(i+side)*20,height=26+rnd(i+97*side)*81;
      block(a,setback*side,-18,15+rnd(i)*15,height,20+rnd(i+77)*18,night?0x414657:0x92938b,0x393d4a,2.12)
     }
     if(sector==='viaduct'&&i%125===55){
      // Ground-level transverse road, >=11m clear below main deck.
      face(P(a-3,-78,-16),P(a-3,78,-16),P(a+3,78,-16),P(a+3,-78,-16),0x343940);
     }
     continue
    }
    const water=t.index===0&&side>0&&['coast','harbor'].includes(sector),ridge=['ridge','forest'].includes(sector)||sector==='coast'&&!water;
    span(a,b,x+2.26*side,x+4.8*side,.125,.06,urban?0x9c9a8d:0x888474,9.12);
    if(water){
      const edge=x+7*side;
      span(a,b,x+4.8*side,edge,.06,-.30,0x878777);
      face(P(a,edge,-.30),P(a,edge,waterOffset(a)-1),P(b,edge,waterOffset(b)-1),P(b,edge,-.30),0x8d816e,1.46);
      if(i%30===0&&sector==='harbor')piers(a,side);
    }else{
      const bank=(d,k)=>{
       const curve=abs(t.view(d).k),extent=min(80,.62/max(.0001,curve)),off=[4.8,12,23,39,80][k];
       const width=k===0?off:mix(4.8,extent,(off-4.8)/75.2)+sin(d*.012+side*k)*min(1.5,k*.45);
       const wave=sin(d*.020+side*2)+.47*sin(d*.054+k);
       const h=k===0?.06:ridge?[0,2,8,15,-13][k]+(k>1?wave*3.4:wave*.7):[0,-.25,-2,-8,-13][k]+(k>1?wave*.9:0);
       return P(d,x+side*width,h)
      };
      for(let k=0;k<4;k++){
       const A=bank(a,k),B=bank(b,k),C=bank(b,k+1),D=bank(a,k+1);
       const c=ridge?[0x68785b,0x707560,0x627455,0x65765a][k]:urban?0x6a6a64:0x747e62;
       const m=tint(c,.93+.08*sin(a*.029+k*2)+.04*cos(a*.077+side));
       face(A,B,C,D,m,1.46)
      }
      if(ridge&&i%6===0){
       const bankPos=bank(a,1),base=bankPos[1]-t.view(a).y,offset=Wd+Math.hypot(bankPos[0]-P(a,0)[0],bankPos[2]-P(a,0)[2])-Wd;
       cedar(a,offset*side,5.3+8*rnd(i*3),base-.10);
       if(i%12===0){const pos=bank(a,2),v=t.view(a),lateral=(pos[0]-v.x)*v.c-(pos[2]-v.z)*v.s;
        cedar(a,lateral,7+9*rnd(i+17),pos[1]-v.y-.10)}
      }
      if(urban&&i%14===(side<0?4:0)&&(!t.sprint||sector!=='village'||abs(mod(i-(side>0?24:94)+77,155)-77)>7))architecture(i,a,side*(Wd+24+rnd(i)*8),side);
    }
    if(t.sprint&&sector==='village'){
     // Continuous local frontage street links several closed access junctions.
     // Secondary road is scenery outside real protection barriers, not race physics.
     const S=n=>x+n*side,z=-7.82;
     span(a,b,S(74.1),S(82.5),z,z,0x535457);span(a,b,S(72.6),S(74.1),z+.02,z+.02,0xaca596);span(a,b,S(82.5),S(84),z+.02,z+.02,0xaca596);
     if(i%3===0)span(a,b,S(78.25),S(78.36),z+.026,z+.026,0xe5dfd0);
     for(const n of [72.6,84])span(a,b,S(n),S(n),z,-14,0x79766b,1.46);
     if(t.sector(a-3.99)!=='village'||t.sector(b+.01)!=='village'){const d=t.sector(a-3.99)!=='village'?a:b;block(d,S(78.3),z,10.9,.57,.34,0x908776,0x625f59)}
    }
    if(t.sprint&&sector==='village'&&i%155===(side>0?24:94)&&a>100&&a<t.finishDistance-80){
     // Closed access junctions: visible road and shoulders connect to a village
     // street beyond the race guard. Not an alternate drivable physics route.
     const ramp=(f)=>.15-8*f*f,loc=(f,lat)=>P(a+lat,(Wd+2.3+f*76)*side,ramp(f));
     for(let j=0;j<8;j++){const f=j/8,g=(j+1)/8;face(loc(f,-4.9),loc(f,4.9),loc(g,4.9),loc(g,-4.9),0x4a4b4b);face(loc(f,-6.1),loc(f,-4.9),loc(g,-4.9),loc(g,-6.1),0x9d9985);face(loc(f,4.9),loc(f,6.1),loc(g,6.1),loc(g,4.9),0x9d9985);if(j%2===0){const mark=(n,l)=>{const q=loc(n,l);q[1]+=.025;return q};face(mark(f,-.075),mark(f,.075),mark(g,.075),mark(g,-.075),0xe5dfd0)}for(const edge of [-6.1,6.1])face(loc(f,edge),loc(g,edge),P(a+edge,(Wd+2.3+g*76)*side,ramp(g)-3.4),P(a+edge,(Wd+2.3+f*76)*side,ramp(f)-3.4),0x817b69,1.46)}
     block(a,(Wd+3.2)*side,.12,.34,.93,9.6,0x787971,0x555b55);for(let q of [-3.4,3.4])block(a+q,(Wd+6.6)*side,.12,.16,1.8,.16,0xd5ba73,0x6f6d60);
    }
    if(i%10===0&&t.view(a+12).k*side<-.0038){
      block(a,x+.65*side,.6,.10,1.4,.12,0x97928b,steel);
      face(P(a,x+.18*side,1.32),P(a,x+1.12*side,1.32),P(a,x+1.12*side,2),P(a,x+.18*side,2),0xe7c47d,3,1.7,1)
    }
   }
  }else{
  const tunnel=isTunnel(t,a+.01),town=n<.174||n>.896||(n>.51&&n<.69);
  const elevated=elevatedRoad(t,a+.01);
  pavement(a,b,tunnel,elevated);
  if(!bridge&&(i===36||i===floor(t.N*.63)))observation(a,i===36?-1:1);
  if(elevated){
   span(a,b,-Wd-.52,Wd+.52,-1.28,-1.28,0x716e70,1.055);
   if(i%46===20)bridgeTower(a);
  }
  if(i===0||i===15||i===floor(t.N*.50)||i===floor(t.N*.11))gantry(a,i===0||i===15);
  for(let side of [-1,1]){
   const x=Wd*side,coast=side===1&&n>.188&&n<.314||!town&&side<0&&n>.4&&n<.49;
   const waterfront=!night&&side<0&&(n<.13||n>.91||n>.41&&n<.51);
   barrier(a,side,elevated,tunnel);fixtures(i,a,side,tunnel);roadSupport(a,b,side,elevated,tunnel,town,waterfront);
   if(tunnel)continue;
   if(elevated){
    span(a,b,x+.52*side,x+.52*side,.02,-1.28,0x847c71);
    // Piers and crossheads are part of roadSupport; no floating duplicate piers.
   }else{
    const far=waterfront?6.0:coast?13:160;
    const walk=min(far,6.4);
    // Land has a sloping side and an end face at each bridge approach. Their
    // toes are below the shared sea plane even on a raised mountain section.
    const shoreEarth=night?0x343943:0x645e50,shoreToe=night?0x292e3b:0x524c45;
    if(!waterfront){
     const rim=x+far*side;
     function profile(d){
      const width=21+5*sin(d*.031)+3*cos(d*.057);
      const low=waterOffset(d)-1.2;
      return [P(d,rim,-.38),P(d,rim+side*width*.52,low*.51+1.6*sin(d*.17)),P(d,rim+side*width,low)]
     }
     const A=profile(a),B=profile(b);
     face(A[0],B[0],B[1],A[1],shoreEarth,1.46);
     face(A[1],B[1],B[2],A[2],shoreToe,1.46)
    }
    for(const dir of [-1,1]){
     const top=dir<0?a:b;
     if(!elevatedRoad(t,top+.1*dir))continue;
     const extent=Wd+far,steps=Math.ceil(extent/8);
     function approach(radial){
      const toe=top+dir*limit((t.view(top).y-seaLevel)*1.7+8*sin(radial*.089)+4*sin(radial*.27),22,83);
      const middle=mix(top,toe,.51),y=radial<=Wd?-1.28:mix(.1,-.38,limit((radial-Wd)/far,0,1));
      return [P(top,radial*side,y),P(middle,radial*side,mix(y,waterOffset(middle),.48)+1.25*sin(radial*.12)),
       P(toe,radial*side,waterOffset(toe)-1.2)]
     }
     let A=approach(0);
     for(let k=1;k<=steps;k++){
      const B=approach(extent*k/steps);
      face(A[0],B[0],B[1],A[1],shoreEarth,1.46);face(A[1],B[1],B[2],A[2],shoreToe,1.46);A=B
     }
    }
    span(a,b,x+.29*side,x+walk*side,.11,.12,town||waterfront?(night?0x4c4c52:0xa59c8b):0x787767,9.12);
    if(far>walk){
     span(a,b,x+walk*side,x+far*side,.09,-.38,night?0x393c44:town?0x74715f:0x61694e,9.28);
     if(!night&&i%3===0&&(!town||bridge)){
      const verge=x+(walk+3.1+rnd(i+side)*3.0)*side;
      block(a,verge,.11,1.85,.36,3.5,0x9b917e,0x847c6e);
      cedar(a,verge,2.1+rnd(i+side)*1.45,.44)
     }
     if(!night&&town&&i%5===0)cedar(a+2,x+side*(49+rnd(i)*29),6+rnd(i+2)*6,.12)
    }
    if(waterfront){
     const edge=x+far*side;
     face(P(a,edge,.12),P(a,edge,waterOffset(a)-.8),P(b,edge,waterOffset(b)-.8),P(b,edge,.12),0x92846e,9,1,b,0,a);
     if(i%31===6){piers(a,side);sailing(a+8,x-23,1.43);sailing(a-5,x-41,1.18)}
     if(!bridge&&i%51===12){
      const at=x+side*3.77;
      streetFurniture(a,at,side);
      for(const dz of [-3.45,3.45])block(a+dz,at+side*.87,.10,.13,2.76,.16,0x566c6a,0x455b59);
      block(a,at,2.85,2.25,.18,8.16,0xb5b9ad,0x697b78);
      const l=min(at-.96,at+.96),r=max(at-.96,at+.96);
      districtPanel(P(a-4.12,l,2.34),P(a-4.12,r,2.34),P(a-4.12,r,2.94),P(a-4.12,l,2.94),2)
     }else if(i%12===3)palm(a,x+side*3.45,7.0+rnd(i)*3.3)
    }else if(!town&&!night&&coast)hillside(a,b,side,Wd);
    else if((town||night)&&i%8===(side<0?6:2)){
     const near=Wd+15.6+rnd(i+side)*6.9;
     if(bridge)architecture(i,a,side*near,side);else districtLot(i,a,side,side*near);
     if(!night&&i%3===0)palm(a+6,x+side*4.42,5.8+rnd(i)*3.7);
    }else if(!night&&!town&&i%5===1)cedar(a,x+side*(12.6+rnd(i)*13),5.9+rnd(i-5)*8,.1);
   }
   if(i%9===0&&t.view(a+14).k*side<-.0048){
    const post=x+.65*side;
    block(a,post,.63,.09,1.38,.12,0x8c8a82,steel);
    face(P(a,post-.47,1.32),P(a,post+.47,1.32),P(a,post+.47,2.01),P(a,post-.47,2.01),0xe7c47d,3,1.7,1)
   }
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
 first[t.N]=ptr/9;geoFirst[t.N]=geo.length/9;
 let vbo=gl.createBuffer();
 gl.bindBuffer(gl.ARRAY_BUFFER,vbo);gl.bufferData(gl.ARRAY_BUFFER,verts.subarray(0,ptr),gl.STATIC_DRAW);
 const geoVbo=geo.length?gl.createBuffer():null;
 if(geoVbo){gl.bindBuffer(gl.ARRAY_BUFFER,geoVbo);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(geo),gl.STATIC_DRAW)}
 const tile=scene?.tile||surfaceTexture(),signs=scene?.signs||courseSigns();
 const district=scene?.district||(!t.speedTrial&&t.index<2?districtSigns():null);
 WP.use();WP.unit('coastMirror',6);WP.unit('districtMap',7);
 scene={first,vbo,geoFirst,geoVbo,chunks:sceneChunks(verts,first,t.N),detailChunks:sceneChunks(geo,geoFirst,t.N),track:t,visual,seaLevel,distantEnd,tile,signs,district,sun,railLight,sky:horizonTexture,illumination:lighting.finish(),probe:makeStreetProbe()}
}
// Capture only the static course. Complete all six faces at one origin before
// exposing them to a car. No texture is read while attached for drawing.
const cubeViews=[
 [[0,0,-1],[0,-1,0],[1,0,0]],[[0,0,1],[0,-1,0],[-1,0,0]],
 [[1,0,0],[0,0,1],[0,1,0]],[[1,0,0],[0,0,-1],[0,-1,0]],
 [[1,0,0],[0,-1,0],[0,0,1]],[[-1,0,0],[0,-1,0],[0,0,-1]]
];
function makeStreetProbe(){
 const res=qualityProfile().streetProbe,fbo=gl.createFramebuffer(),depth=gl.createRenderbuffer(),maps=[];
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
// Inverse of the same rigid transform used for the visible car and its exhaust.
function raceLocalIllumination(s,car,visual,dt=0){
 const t=s.track,sceneLight=scene?.track===t?scene.illumination:null;
 // Tunnel ceiling occlusion is sampled at neighbouring real course points,
 // so entrances/exits have a measured transition length, not an index toggle.
 let cover=0;for(const [offset,weight] of [[-12,.10],[-6,.22],[0,.36],[6,.22],[12,.10]])cover+=(isTunnel(t,t.sprint?limit(car.d+offset,0,t.L):car.d+offset)?1:0)*weight;
 cover=cover*cover*(3-2*cover);
 const shadow=sceneLight?.at(car.x,car.d)??0,street=sceneLight?.lightAt?.(car.x,car.d)??0;
 const row=mod(car.d+10,20)-10,lane=abs(abs(car.x)-t.width*.77);
 const ceiling=1/(1+.071*row*row+.11*(lane*lane+4));
 const outdoor=visual.ambient*(1-.50*shadow)+(visual.night>.5?street*.12:0);
 const indoor=.105+ceiling*.17+street*.03;
 const ambient=limit(mix(outdoor,indoor,cover),0,1);
 const old=car.raceIllumination,reset=!old||old.key!==visual.key;
 const effective=ambient*(1-(.65*visual.haze+.20*visual.rain)*(1-cover));
 let on=reset?effective<.36:old.on;
 // Hysteresis avoids rapid toggling under adjacent trees and at tunnel portals.
 if(on&&effective>.46)on=false;else if(!on&&effective<.34)on=true;
 const power=reset?+on:mix(old.headlights,+on,1-exp(-max(0,min(dt,.15))*6));
 const measured={key:visual.key,ambient,effective,tunnel:cover,shadow,street,on,headlights:power};
 car.raceIllumination=measured;return measured
}
function updateRaceIllumination(s,visual,dt){
 for(const c of s.cars)raceLocalIllumination(s,c,visual,dt)
}
function raceWeatherOverlay(s,cam,visual){
 if(visual.legacy||!visual.rain&&ready)return;
 const cover=s.me.raceIllumination?.tunnel||0,open=1-cover;
 // The 3D scene already has distance fog from its shader. Canvas compatibility
 // gets a restrained veil, while rain streaks appear in both drawing paths.
 if(!ready&&visual.haze>.04){
  const color=visual.low.map(v=>round(255*v)).join(',');
  ctx.save();const fade=ctx.createLinearGradient(0,0,0,H);
  fade.addColorStop(0,'rgba('+color+','+(visual.haze*.06*open)+')');
  fade.addColorStop(.48,'rgba('+color+','+(visual.haze*.34*open)+')');
  fade.addColorStop(1,'rgba('+color+','+(visual.haze*.10*open)+')');
  ctx.fillStyle=fade;ctx.fillRect(0,0,W,H);ctx.restore()
 }
 if(visual.rain&&open>.02){
  // Deterministic seed/time, viewport-scaled atmospheric precipitation; no
  // force impulse, particles in the simulation, or frame-dependent RNG.
  const n=light||pref.quality===0?43:pref.quality===1?72:110;
  const seconds=s.count>0?3-s.count:s.elapsed+(s.postFinish?s.postElapsed||0:0),wind=.14*sin(cam.y+.7),speed=limit((s.me.v||0)/82,0,1),seed=(visual.seed%8191)*.011;
  ctx.save();ctx.strokeStyle='rgba(192,222,240,'+(.18*open)+')';ctx.lineWidth=max(.6,min(1.25,W*.0012));
  ctx.beginPath();
  for(let i=0;i<n;i++){
   const a=rnd(i*13.97+seed),b=rnd(i*7.71+seed*2),rate=.56+1.15*rnd(i*5.73-seed);
   const y=mod((b+seconds*rate)*H,H+80)-45,x=mod((a+seconds*(.09+wind)+y/H*(.05+speed*.08))*W,W+80)-35;
   const len=(8+18*rate)*(1+speed*.72)*max(.75,min(1.65,H/570));
   ctx.moveTo(x,y);ctx.lineTo(x-(.17+wind+speed*.22)*len,y-len)
  }
  ctx.stroke();ctx.restore()
 }
}
function raceCompatibilitySky(s,cam,horizon,visual){
 const rgb=a=>'rgb('+a.map(v=>round(limit(v,0,1)*255)).join(',')+')',g=ctx.createLinearGradient(0,0,0,max(1,horizon));
 g.addColorStop(0,rgb(visual.high));g.addColorStop(1,rgb(visual.low));ctx.fillStyle=g;ctx.fillRect(0,0,W,horizon+1);
 const cloud=visual.cloud;if(cloud>.1){ctx.save();ctx.globalAlpha=(.16+cloud*.17)*(visual.night>.5?.50:1);ctx.fillStyle=visual.rain?'#647589':'#dce5e9';
  const seed=(visual.seed%8191)*.01;for(let i=0;i<10;i++){const x=mod(rnd(i*5+seed)*W+sin(cam.y)*W*.24,W),y=rnd(i*8+seed)*max(1,horizon)*.78,r=W*(.12+.11*rnd(i+seed));ctx.beginPath();ctx.ellipse(x,y,r,max(4,r*.11),0,0,TAU);ctx.fill()}ctx.restore()
 }
}

// Source mesh area-weighted luminous front surfaces (role8; projector role15 for PULSE / X5).
// Symmetric averages; source optical axes/photometry not measured.
const raceHeadlamps=[[0.774,-2.0953,0.6599],[0.7326,-2.0546,0.5389],[0.661,-2.3534,0.6167],[0.6638,-2.3258,0.4131],[0.6268,-2.0432,0.5455],[0.7043,-2.3569,0.5042],[0.719,-1.9388,0.6415],[0.6323,-2.3411,0.5312],[0.8362,-2.2352,0.637],[0.5539,-2.3163,0.3903],[0.6849,-2.0961,0.6357],[0.5956,-1.7346,0.6331],[0.6379,-1.9525,0.5971],[0.6543,-1.8552,0.636],[0.5746,-2.1149,0.5316],[0.6031,-2.1961,0.6597],[0.6483,-2.0675,0.5332],[0.7326,-1.9162,0.6262],[0.663,-2.032,0.5415],[0.6722,-1.9214,0.6512],[0.7688,-2.1472,0.5255],[0.7059,-2.5926,0.5929],[0.5193,-1.936,0.6959],[0.7432,-1.9681,0.6355],[0.6555,-2.4021,0.3995],[0.7634,-2.0742,0.8501],[0.575,-2.0622,0.4123]];
function lampBodyMount(t,c,x,y,z){return c.phys?[x,y,z]:bodyMount(t,c,x,y,z)}
function vehicleLamps(w,s,cam){
 const car=s.me,t=s.track,pose=carPose(t,car,cam);
 const axes=[[1,0,0],[0,1,0],[0,0,1]].map(axis=>pose.mat(axis));
 const transform=(x,y,z)=>{
  const mounted=lampBodyMount(t,car,x,y,z);
  return axes.map(axis=>dot(mounted,axis))
 };
 const base=transform(0,0,0),center=[pose.a.x+base[0],pose.a.y+base[1],pose.a.z+base[2]];
 for(const [name,point] of [['bodySide',[-1,0,0]],['bodyUp',[0,0,1]],['bodyForward',[0,-1,0]]]){
  const axis=transform(...point).map((v,i)=>v-base[i]);
  w.u(name,...axis,-dot(axis,center))
 }
 const id=car.model.i,rear=rearAnchors[id],led=raceHeadlamps[id];
 const mesh=buffers[id].near||buffers[id].far;
 w.u('lampMount',-led[1],led[2],rear[5]??(rear[2]-.082),rear[1]);
 w.u('bulbSize',led[0],rear[0]);
 w.u('outlets',...(rear[4].length?[Math.min(...rear[4]),Math.max(...rear[4]),rear[3],rear[2]]:[0,0,0,0]));
 w.u('wheels',mesh.halfWidth,mesh.ax[0],mesh.ax[1]);
 const lamp=car.raceIllumination,night=lamp?max(lamp.headlights,scene?.visual?.night||0) : +(t.index===1||isTunnel(t,car.d));
 w.u('lightPower',lamp?lamp.headlights:night,(car.braking||car.drift>.05?1:.13)*mix(.68,1,night),(rear[4].length?car.turbo:0)*mix(.72,1,night),1)
}
function rivalVehicleLamps(w,s,cam,drivers){
 const t=s.track,cap=light||pref.quality===0?2:4;
 const list=drivers.filter(c=>c!==s.me).map(c=>({c,p:carPose(t,c,cam)}))
  .filter(v=>v.p.v[2]>-30&&v.p.v[2]<105&&(v.c.raceIllumination?.headlights>.025||v.c.braking))
  .sort((a,b)=>Math.hypot(a.p.v[0],a.p.v[1],a.p.v[2])-Math.hypot(b.p.v[0],b.p.v[1],b.p.v[2])).slice(0,cap);
 w.u('rivalLampCount',list.length);
 list.forEach(({c,p},i)=>{
  const axes=[[1,0,0],[0,1,0],[0,0,1]].map(o=>p.mat(o));
  const world=(x,y,z)=>{const a=lampBodyMount(t,c,x,y,z);return [p.a.x+dot(a,axes[0]),p.a.y+dot(a,axes[1]),p.a.z+dot(a,axes[2])]};
  const id=c.model.i,led=raceHeadlamps[id],rear=rearAnchors[id];
  const head=world(0,led[1],led[2]),tail=world(0,rear[5]??rear[2]-.082,rear[1]);
  const center=world(0,0,0),ahead=world(0,-1,0),dir=ahead.map((v,j)=>v-center[j]),len=Math.hypot(...dir)||1;
  w.u('rivalLamp['+i+']',...head,c.raceIllumination?.headlights??0);
  w.u('rivalForward['+i+']',...dir.map(v=>v/len),led[0]);
  const up=world(0,0,1).map((v,j)=>v-center[j]),upLen=Math.hypot(...up)||1;
  w.u('rivalUp['+i+']',...up.map(v=>v/upLen));
  w.u('rivalRear['+i+']',...tail,c.braking?1:.13);
 });
}
 // Colour and depth are capped at 192 / 320 pixels on the longest side.
function mirrorTarget(scene,width,height){
 let m=scene.mirror;
 if(!m)m=scene.mirror={tex:gl.createTexture(),depth:gl.createRenderbuffer(),fbo:gl.createFramebuffer()};
 if(m.width===width&&m.height===height)return m;
 m.width=width;m.height=height;gl.activeTexture(gl.TEXTURE6);gl.bindTexture(gl.TEXTURE_2D,m.tex);
 gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,width,height,0,gl.RGBA,gl.UNSIGNED_BYTE,null);
 gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);
 gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
 gl.bindFramebuffer(gl.FRAMEBUFFER,m.fbo);gl.bindRenderbuffer(gl.RENDERBUFFER,m.depth);
 gl.renderbufferStorage(gl.RENDERBUFFER,gl.DEPTH_COMPONENT16,width,height);
 gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0,gl.TEXTURE_2D,m.tex,0);
 gl.framebufferRenderbuffer(gl.FRAMEBUFFER,gl.DEPTH_ATTACHMENT,gl.RENDERBUFFER,m.depth);
 m.complete=gl.checkFramebufferStatus(gl.FRAMEBUFFER)===gl.FRAMEBUFFER_COMPLETE;
 gl.bindFramebuffer(gl.FRAMEBUFFER,null);gl.activeTexture(gl.TEXTURE0);return m
}
const railMobile=globalThis.matchMedia?.('(pointer:coarse),(max-width:900px)');
// Source-derived tire-contact and body signed-distance layers across all 27 packed far meshes.
 // Regenerate when source geometry is changed (generate-atlas.py, atlas.json).
const vehicleShadowRLE="8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDwkFHgUfDw8PAgceBx8HHwAHHw8PDwceBx8PDw8PDw8AAREhMSAcABEhMSEfDw8PABEjMSAcABEjMSAdABEjMSAeABEjMSAfDw8NABEjMSAcABEjMSAfDw8PDw8OABEgM0AwIBoAECAzQDEgHwceBx4AECA1QDAgGgAQIDVAMCAbABAgNUAwIBwAECA1QDAgHgccBx8AECA1QDAgGgAQIDVAMCAeCBwIHwAHHgceABAgMUNQQDAgGAAQIDBDUUAwIB0AESMxIBwAESMxIBwAECAwRVBAMCAYABAgMEVQQDAgGQAQIDBFUEAwIBoAECAwRVBAMCAcABEjMSAaABEjMSAdABAgMEVQQDAgGAAQIDBFUEAwIBwAESQxIBoAESQxIB4AESMxIBwAESMxIBwAECAwQVNgUEAgGAAQIEBTYVBAMCAbABAgNUAwIBoAECA1QDAgGgAQIDBAVWBQQCAYABAgQFVgUEAwIBgAECBAVWBQQCAaABAgQFVgUEAgGwAQIDVAMCAYABAgNUAwIBwAECBAVWBQQCAYABAgQFVgUEAgGwAQIDZAMCAYABAgNkAwIBwAECA1QDAgGgAQIDVAMCAbABAgQFJhkGBQQDAYABAwQFBhkmBQQCAaABAgMEVQQDAgGAAQIDBFUEAwIBkAECBAUWOQYFBAMBgAEDBAUGORYFBAIBgAEDBAUGOQYFBAMBoAEDBAUGOQYFBAMBoAECAwRVBAMCAWABAgMEVQQDAgGwAQMEBQY5BgUEAwGAAQMEBQY5BgUEAwGgAQIDBGUEAwIBYAECAwRlBAMCAaABAgMEVQQDAgGAAQIDBFUEAwIBoAEDBAUGOQYFBAMBgAEDBAUGOQYFBAMBoAECBAVWBQQDAgFgAQIDBAVWBQQCAZABAwQFBhkaCQYFBAMBgAEDBAUGCRoZBgUEAwGAAQMEBQYJGgkGBQQDAaABAwQFBgkaCQYFBAMBkAECAwQFVgUEAgFgAQIEBVYFBAMCAaABAwQFBgkaCQYFBAMBgAEDBAUGCRoJBgUEAwGgAQIEBWYFBAIBYAECBAVmBQQCAaABAgQFVgUEAgGAAQIEBVYFBAIBoAEDBAUGCRoJBgUEAwGAAQMEBQYJGgkGBQQDAaABAwQFBjkWBQQCAWABAgQFFjkGBQQDAZABAwQFBgkKCwoJBgUEAwGAAQMEBQYJCgsKCQYFBAMBgAEDBAUGCRoJBgUEAwGgAQMEBQYJGgkGBQQDAZABAgQFFjkGBQQDAWABAwQFBjkWBQQCAaABAwQFBgkaCQYFBAMBgAEDBAUGCRoJBgUEAwGgAQMEBQZJBgUEAwFgAQMEBQZJBgUEAwGgAQMEBQY5BgUEAwGAAQMEBQY5BgUEAwGgAQMEBQYJGgkGBQQDAYABAwQFBgkaCQYFBAMBoAEDBAUGCRoZBgUEAwFgAQMEBQYZGgkGBQQDAZABAwQFBgkKCwoJBgUEAwGAAQMEBQYJCgsKCQYFBAMBgAEDBAUGCRoJBgUEAwGgAQMEBQYJGgkGBQQDAZABAwQFBhkaCQYFBAMBYAEDBAUGCRoZBgUEAwGgAQMEBQYJGgkGBQQDAYABAwQFBgkaCQYFBAMBoAEDBAUGCSoJBgUEAwFgAQMEBQYJKgkGBQQDAaABAwQFBgkaCQYFBAMBgAEDBAUGCRoJBgUEAwGgAQMEBQYJGgkGBQQDAYABAwQFBgkaCQYFBAMBoAEDBAUGCQoLCgkGBQQDAWABAwQFBgkKCwoJBgUEAwGQAQMEBQYJCgsKCQYFBAMBgAEDBAUGCQoLCgkGBQQDAYABAwQFBgkaCQYFBAMBoAEDBAUGCRoJBgUEAwGQAQMEBQYJCgsKCQYFBAMBYAEDBAUGCQoLCgkGBQQDAaABAwQFBgkaCQYFBAMBgAEDBAUGCRoJBgUEAwGgAQMEBQYJCgsKCQYFBAMBYAEDBAUGCQoLCgkGBQQDAaABAwQFBgkaCQYFBAMBgAEDBAUGCRoJBgUEAwGgAQMEBQYJGgkGBQQDAYABAwQFBgkaCQYFBAMBoAEDBAUGCQoLCgkGBQQDAWABAwQFBgkKCwoJBgUEAwGQAQMEBQYJCgsKCQYFBAMBgAEDBAUGCQoLCgkGBQQDAYABAwQFBgkaCQYFBAMBoAEDBAUGCRoJBgUEAwGQAQMEBQYJCgsKCQYFBAMBYAEDBAUGCQoLCgkGBQQDAaABAwQFBgkaCQYFBAMBgAEDBAUGCRoJBgUEAwGgAQMEBQYJCgsKCQYFBAMBYAEDBAUGCQoLCgkGBQQDAaABAwQFBgkaCQYFBAMBgAEDBAUGCRoJBgUEAwGgAQMEBQYJGgkGBQQDAYABAwQFBgkaCQYFBAMBoAEDBAUGCQoLCgkGBQQDAWABAwQFBgkKCwoJBgUEAwGQAQMEBQYJCgsKCQYFBAMBgAEDBAUGCQoLCgkGBQQDAYABAwQFBgkaCQYFBAMBoAEDBAUGCRoJBgUEAwGQAQMEBQYJCgsKCQYFBAMBYAEDBAUGCQoLCgkGBQQDAaABAwQFBgkaCQYFBAMBgAEDBAUGCRoJBgUEAwGgAQMEBQYJCgsKCQYFBAMBYAEDBAUGCQoLCgkGBQQDAaABAwQFBgkaCQYFBAMBgAEDBAUGCRoJBgUEAwGgAQMEBQYJGgkGBQQDAYABAwQFBgkaCQYFBAMBoAEDBAUGCQoLCgkGBQQDAWABAwQFBgkKCwoJBgUEAwGQAQMEBQYJKgkGBQQDAYABAwQFBgkqCQYFBAMBgAEDBAUGGQoJBgUEAwGgAQMEBQYJChkGBQQDAZABAwQFBgkKCwoJBgUEAwFgAQMEBQYJCgsKCQYFBAMBoAEDBAUGOQYFBAMBgAEDBAUGOQYFBAMBoAEDBAUGCQoLCgkGBQQDAWABAwQFBgkKCwoJBgUEAwGgAQMEBQYJGgkGBQQDAYABAwQFBgkaCQYFBAMBoAEDBAUGOQYFBAMBgAEDBAUGOQYFBAMBoAEDBAUGCRoZBgUEAwFgAQMEBQYZGgkGBQQDAZABAwQFBkkGBQQDAYABAwQFBkkGBQQDAYABAgQFFikGBQQDAaABAwQFBikWBQQCAZABAwQFBgkqCQYFBAMBYAEDBAUGCSoJBgUEAwGgAQIEBVYFBAIBgAECBAVWBQQCAaABAwQFBgkqCQYFBAMBYAEDBAUGCSoJBgUEAwGgAQMEBQYJGgkGBQQDAYABAwQFBgkaCQYFBAMBoAECBAVWBQQCAYABAgQFVgUEAgGgAQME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AwQFBjkGBQQDAYABAwQFBjkGBQQDAZABAwQFBkkGBQQDAYABAwQFBkkGBQQDAZABAwQFBgkaCQYFBAMBgAEDBAUGCRoJBgUEAwGQAQMEBQZJBgUEAwGAAQMEBQZJBgUEAwFwAQMEBQZJBgUEAwGgAQMEBQZJBgUEAwGAAQMEBQYJCgsKCQYFBAMBYAEDBAUGCQoLCgkGBQQDAZABAwQFBgkqCQYFBAMBgAEDBAUGCSoJBgUEAwGQAQMEBQYJGhkGBQQDAWABAwQFBhkaCQYFBAMBoAEDBAUGCRoJBgUEAwGAAQMEBQYJGgkGBQQDAZABAwQFBgkqCQYFBAMBgAEDBAUGCSoJBgUEAwGQAQMEBQYJGgkGBQQDAYABAwQFBgkaCQYFBAMBkAEDBAUGCSoJBgUEAwGAAQMEBQYJKgkGBQQDAXABAwQFBgkqCQYFBAMBoAEDBAUGCSoJBgUEAwGAAQMEBQYJCgsKCQYFBAMBYAEDBAUGCQoLCgkGBQQDAZABAwQFBgkKCwoJBgUEAwGAAQMEBQYJCgsKCQYFBAMBkAEDBAUGCRoJFgUEAgFgAQIEBRYJGgkGBQQDAaABAwQFBgkaCQYFBAMBgAEDBAUGCRoJBgUEAwGQAQMEBQYJCgsKCQYFBAMBgAEDBAUGCQoLCgkGBQQDAZABAwQFBgkaCQYFBAMBgAEDBAUGCRoJBgUEAwGQAQMEBQYJCgsKCQYFBAMBgAEDBAUGCQoLCgkGBQQDAXABAwQFBgkKCwoJBgUEAwGgAQMEBQYJCgsKCQYFBAMBgAEDBAUGCQoLCgkGBQQDAWABAwQFBgkKCwoJBgUEAwGQAQMEBQYJCgsKCQYFBAMBgAEDBAUGCQoLCgkGBQQDAZABAwQFBgkaGQYFBAMBYAEDBAUGGRoJBgUEAwGgAQMEBQYJGgkGBQQDAYABAwQFBgkaCQYFBAMBkAEDBAUGCQoLCgkGBQQDAYABAwQFBgkKCwoJBgUEAwGQAQMEBQYJGgkGBQQDAYABAwQFBgkaCQYFBAMBkAEDBAUGCQoLCgkGBQQDAYABAwQFBgkKCwoJBgUEAwFwAQMEBQYJCgsKCQYFBAMBoAEDBAUGCQoLCgkGBQQDAYABAwQFBgkKCwoJBgUEAwFgAQMEBQYJCgsKCQYFBAMBkAEDBAUGCQoLCgkGBQQDAYABAwQFBgkKCwoJBgUEAwGQAQMEBQYJCgsKCQYFBAMBYAEDBAUGCQoLCgkGBQQDAaABAwQFBgkaCQYFBAMBgAEDBAUGCRoJBgUEAwGQAQMEBQYJCgsKCQYFBAMBgAEDBAUGCQoLCgkGBQQDAZABAwQFBgkaCQYFBAMBgAEDBAUGCRoJBgUEAwGQAQMEBQYJCgsKCQYFBAMBgAEDBAUGCQoLCgkGBQQDAXABAwQFBgkKCwoJBgUEAwGgAQMEBQYJCgsKCQYFBAMBgAEDBAUGCQoLCgkGBQQDAWABAwQFBgkKCwoJBgUEAwGQAQMEBQYJCgsKCQYFBAMBgAEDBAUGCQoLCgkGBQQDAZABAwQFBgkKCwoJBgUEAwFgAQMEBQYJCgsKCQYFBAMBoAEDBAUGCRoJBgUEAwGAAQMEBQYJGgkGBQQDAZABAwQFBgkKCwoJBgUEAwGAAQMEBQYJCgsKCQYFBAMBkAEDBAUGCRoJBgUEAwGAAQMEBQYJGgkGBQQDAZABAwQFBgkKCwoJBgUEAwGAAQMEBQYJCgsKCQYFBAMBcAEDBAUGCQoLCgkGBQQDAaABAwQFBgkKCwoJBgUEAwGAAQMEBQYZChkGBQQDAWABAwQFBhkKGQYFBAMBkAEDBAUGCSoJBgUEAwGAAQMEBQYJKgkGBQQDAZABAwQFBgkaGQYFBAMBYAEDBAUGGRoJBgUEAwGgAQMEBQYJGgkGBQQDAYABAwQFBgkaCQYFBAMBkAEDBAUGCSoJBgUEAwGAAQMEBQYJKgkGBQQDAZABAwQFBjkGBQQDAYABAwQFBjkGBQQDAZABAwQFBgkqCQYFBAMBgAEDBAUGCSoJBgUEAwFwAQMEBQYJKgkGBQQDAaABAwQFBgkqCQYFBAMBgAECBAUWKRYFBAIBYAECBAUWKRYFBAIBkAEDBAUGSQYFBAMBgAEDBAUGSQYFBAMBkAEDBAUGORYFBAIBYAECBAUWOQYFBAMBoAEDBAUGOQYFBAMBgAEDBAUGOQYFBAMBkAEDBAUGSQYFBAMBgAEDBAUGSQYFBAMBkAECBAVWBQQCAYABAgQFVgUEAgGQAQMEBQZJBgUEAwGAAQMEBQZJBgUEAwFwAQMEBQZJBgUEAwGgAQMEBQZJBgUEAwGAAQIDBAVGBQQDAgFgAQIDBAVGBQQDAgGQAQIEBWYFBAIBgAECBAVmBQQCAZABAgQFVgUEAwIBYAECAwQFVgUEAgGgAQIEBVYFBAIBgAECBAVWBQQCAZABAgQFFgk2BQQCAYABAgQFNgkWBQQCAZABAgMEVQQDAgGAAQIDBFUEAwIBkAECBAVmBQQCAYABAgQFZgUEAgFwAQIEBWYFBAIBoAECBAVmBQQCAZABAgMERQQDAgGAAQIDBEUEAwIBoAECAwRlBAMCAYABAgMEZQQDAgGQAQIDBFUEAwIBgAECAwRVBAMCAaABAgMEVQQDAgGAAQIDBFUEAwIBkAECAwQFJiUEAwIBgAECAwQlJgUEAwIBoAECA1QDAgGgAQIDVAMCAaABAgMEZQQDAgGAAQIDBGUEAwIBcAECAwRlBAMCAaABAgMEZQQDAgGgAQIDRAMCAaABAgNEAwIBwAECA2QDAgGgAQIDZAMCAbABAgNUAwIBoAECA1QDAgHAAQIDVAMCAaABAgNUAwIBsAECAwQlJAMCAaABAgMkJQQDAgHAARIzEgHAARIzEgHAAQIDZAMCAaABAgNkAwIBkAECA2QDAgHAAQIDZAMCAcABEiMSAcABEiMSAeABEkMSAcABEkMSAdABEjMSAcABEjMSAeABEjMSAcABEjMSAdABAgMkExIBwAESEyQDAgHgceBx4AESQxIBwAESQxIBsAESQxIB4AESQxIB4GHgYfAAgeCB8HHgcfAAceBx8AESAxIh4CESAxIB8PDw4IHggdCB8ACB8PDw8PDw8PDw8PDw4EHwQEHw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDwgeCB4HHwAHHw8PDw8PDw8PDw8PDw8PDwEGHQYfABEkMSAcABEkMSAcABEjMSAeABEjMSAfBxwHHw8PDw8PDw8PDw8PDwIAESIxIBsAESIxIB0AECA2QDAgGgAQIDZAMCAaABAgNUAwIBwAECA1QDAgHQARIzEgGgARIzEgHw8PDw8PDwEGHgcfDw8PAAAQIDRAMCAZABAgNEAwIBsAECAwRlBAMCAYABAgMEZQQDAgGAAQIDBFUEAwIBoAECAwRVBAMCAbABAgNUAwIBgAECA1QDAgHw8PDwAHHAcfAQARIjEgHAARIzEgHwAHHAcfAAAQIDBEUEAwIBcAECAwRFBAMCAaABAgQFZgUEAgGAAQIEBWYFBAIBgAECBAVWBQQCAaABAgQFVgUEAgGgAQIDBFUEAwIBYAECAwRVBAMCAfAAYcBh8CABEjMSAaABEjMSAfABAgNEAwIBoAECA1QDAgHgARIzEgGgARIzEgHgAQIDBAVGBQQCAWABAgMEBUYFBAIBoAEDBAUGSQYFBAMBgAEDBAUGSQYFBAMBgAEDBAUGOQYFBAMBoAEDBAUGOQYFBAMBoAECBAVWBQQCAWABAgQFVgUEAgHwARIjEgGgARIjEgHwAAECA1QDAgGAAQIDVAMCAdABAgMERQQDAgGAAQIDBFUEAwIBwAECA1QDAgGAAQIDVAMCAdABAgQFFikGBQQDAWABAgQFFikGBQQDAaABAwQFBgkqCQYFBAMBgAEDBAUGCSoJBgUEAwGAAQMEBQYJGgkGBQQDAgGAAQIDBAUGCRoJBgUEAwGgAQMEBQY5BgUEAwFgAQMEBQY5BgUEAwHgAQIDRAMCAYABAgNEAwIB4AECAwRVBAMCAWABAgMEVQQDAgGwAQIDBAVGBQQCAYABAgQFVgUEAgGwAQIDBFUEAwIBYAECAwRVBAMCAcABAwQFBhkKCQYFBAMBYAEDBAUGGQoJBgUEAwGgAQMEBQYJCgsKCQYFBAMBgAEDBAUGCQoLCgkGBQQDAYABAwQFBgkaCRYFBAIBgAECBAUWCRoJBgUEAwGgAQMEBQYJGgkGBQQDAWABAwQFBgkaCQYFBAMB0AECAwRFBAMCAWABAgMERQQDAgHQAQIEBVYFBAIBYAECBAVWBQQCAbABAgQFFikGBQQDAYABAwQFBjkGBQQDAbABAgQFVgUEAgFgAQIEBVYFBAIBwAEDBAUGCRoJBgUEAwFgAQMEBQYJGgkGBQQDAaABAwQFBgkKCwoJBgUEAwGAAQMEBQYJCgsKCQYFBAMBgAEDBAUGCRoZBgUEAwGAAQMEBQYZGgkGBQQDAaABAwQFBgkaCQYFBAMBYAEDBAUGCRoJBgUEAwHQAQIEBUYFBAIBYAECBAVGBQQCAdABAwQFBjkGBQQDAWABAwQFBjkGBQQDAbABAwQFBhkKCQYFBAMBgAEDBAUGCRoJBgUEAwGwAQMEBQY5BgUEAwFgAQMEBQY5BgUEAwHAAQMEBQYJGgkGBQQDAWABAwQFBgkaCQYFBAMBoAEDBAUGCQoLCgkGBQQDAYABAwQFBgkKCwoJBgUEAwGAAQMEBQYJCgsKCQYFBAMBgAEDBAUGCQoLCgkGBQQDAaABAwQFBgkaCQYFBAMBYAEDBAUGCRoJBgUEAwHQAQMEBQYpBgUEAwFgAQMEBQYpBgUEAwHQAQMEBQYJGgkGBQQDAWABAwQFBgkaCQYFBAMBsAEDBAUGCRoJBgUEAwGAAQMEBQYJGgkGBQQDAbABAwQFBgkaCQYFBAMBYAEDBAUGCRoJBgUEAwHAAQMEBQYJGgkGBQQDAWABAwQFBgkaCQYFBAMBoAEDBAUGCQoLCgkGBQQDAYABAwQFBgkKCwoJBgUEAwGAAQMEBQYJGhkGBQQDAYABAwQFBhkaCQYFBAMBoAEDBAUGCRoJBgUEAwFgAQMEBQYJGgkGBQQDAdABAwQFBgkKCQYFBAMBYAEDBAUGCQoJBgUEAwHQAQMEBQYJGgkGBQQDAWABAwQFBgkaCQYFBAMBsAEDBAUGCRoJBgUEAwGAAQMEBQYJGgkGBQQDAbABAwQFBgkaCQYFBAMBYAEDBAUGCRoJBgUEAwHAAQMEBQYJGgkGBQQDAWABAwQFBgkaCQYFBAMBoAEDBAUGCSoJBgUEAwGAAQMEBQYJKgkGBQQDAYABAwQFBgkaCRYFBAIBgAECBAUWCRoJBgUEAwGgAQMEBQYJGgkGBQQDAWABAwQFBgkaCQYFBAMB0AEDBAUGCQoJBgUEAwFgAQMEBQYJCgkGBQQDAdABAwQFBgkaCQYFBAMBYAEDBAUGCRoJBgUEAwGwAQMEBQYJGgkGBQQDAYABAwQFBgkaCQYFBAMBsAEDBAUGCRoJBgUEAwFgAQMEBQYJGgkGBQQDAcABAwQFBgkaCQYFBAMBYAEDBAUGCRoJBgUEAwGgAQMEBQZJBgUEAwGAAQMEBQZJBgUEAwGAAQMEBQY5BgUEAwIBgAECAwQFBjkGBQQDAaABAwQFBgkaCQYFBAMBYAEDBAUGCRoJBgUEAwHQAQMEBQYJCgkGBQQDAWABAwQFBgkKCQYFBAMB0AEDBAUGCRoJBgUEAwFgAQMEBQYJGgkGBQQDAbABAwQFBgkaCQYFBAMBgAEDBAUGCRoJBgUEAwGwAQMEBQYJGgkGBQQDAWABAwQFBgkaCQYFBAMBwAEDBAUGCQoZBgUEAwFgAQMEBQY5BgUEAwGgAQIEBWYFBAIBgAECBAVmBQQCAYABAgQFNgkGBQQDAaABAwQFBgk2BQQCAaABAwQFBjkGBQQDAWABAwQFBjkGBQQDAdABAwQFBgkKCQYFBAMBYAEDBAUGCQoJBgUEAwHQAQMEBQYJGgkGBQQDAWABAwQFBgkaCQYFBAMBsAEDBAUGCRoJBgUEAwGAAQMEBQYJChkGBQQDAbABAwQFBgkaCQYFBAMBYAEDBAUGCRoJBgUEAwHAAQMEBQYpFgUEAgFgAQIEBRYZFgUEAgGgAQIDBGUEAwIBgAECAwRlBAMCAYABAgMEJSYFBAIBoAECBAUmJQQDAgGgAQIEBVYFBAIBYAECBAVWBQQCAdABAwQFBgkKCQYFBAMBYAEDBAUGCQoJBgUEAwHQAQMEBQYJGgkGBQQDAWABAwQFBgkaCQYFBAMBsAEDBAUGOQYFBAMBgAEDBAUGKRYFBAIBsAEDBAUGCRoJBgUEAwFgAQMEBQYJGgkGBQQDAcABAgQFRgUEAwIBYAECAwQFNgUEAwIBsAECA2QDAgGgAQIDZAMCAaABAgMkJQQDAgGgAQIDBCUkAwIBsAEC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BQQDAWABAwQFBjkGBQQDAdABAwQFBgkKCQYFBAMBYAEDBAUGCQoJBgUEAwHQAQMEBQYJGgkGBQQDAWABAwQFBgkaCQYFBAMBsAECAwQFBgkaCQYFBAMBYAEDBAUGCRoJFgUEAgGwAQMEBQYJGgkGBQQDAWABAwQFBgkaCQYFBAMBwAECBAUWKQYFBAMBYAECBAUWGRYFBAIBoAEDBAUGSQYFBAMBgAEDBAUGSQYFBAMBcAEDBAUGGRoJBgUEAwGgAQMEBQYJGhkGBQQDAZABAwQFBgkaCQYFBAMBYAEDBAUGCRoJBgUEAwHQAQMEBQYJCgkGBQQDAWABAwQFBgkKCQYFBAMB0AEDBAUGCRoJBgUEAwFgAQMEBQYJGgkGBQQDAbABAgQFFgkaCQYFBAMBYAEDBAUGCRoZBgUEAwGwAQMEBQYJGgkGBQQDAWABAwQFBgkaCQYFBAMBwAEDBAUGGQoJBgUEAwFgAQMEBQY5BgUEAwGgAQMEBQYJKgkGBQQDAYABAwQFBgkqCQYFBAMBcAEDBAUGCQoLCgkGBQQDAaABAwQFBgkKCwoJBgUEAwGQAQMEBQYJGgkGBQQDAWABAwQFBgkaCQYFBAMB0AEDBAUGCQoJBgUEAwFgAQMEBQYJCgkGBQQDAdABAwQFBgkaCQYFBAMBYAEDBAUGCRoJBgUEAwGwAQMEBQYZGgkGBQQDAWABAwQFBgkaGQYFBAMBsAEDBAUGCRoJBgUEAwFgAQMEBQYJGgkGBQQDAcABAwQFBgkaCQYFBAMBYAEDBAUGCRoJBgUEAwGgAQMEBQYJCgsKCQYFBAMBgAEDBAUGCQoLCgkGBQQDAXABAwQFBgkKCwoJBgUEAwGgAQMEBQYJCgsKCQYFBAMBkAEDBAUGCRoJBgUEAwFgAQMEBQYJGgkGBQQDAdABAwQFBgkKCQYFBAMBYAEDBAUGCQoJBgUEAwHQAQMEBQYJGgkGBQQDAWABAwQFBgkaCQYFBAMBsAECBAUWCRoJBgUEAwFgAQMEBQYJGgkWBQQCAbABAwQFBgkaCQYFBAMBYAEDBAUGCRoJBgUEAwHAAQMEBQYJGgkGBQQDAWABAwQFBgkaCQYFBAMBoAEDBAUGCQoLCgkGBQQDAYABAwQFBgkKCwoJBgUEAwFwAQMEBQYJCgsKCQYFBAMBoAEDBAUGCQoLCgkGBQQDAZABAwQFBgkaCQYFBAMBYAEDBAUGCRoJBgUEAwHQAQMEBQYpBgUEAwFgAQMEBQYpBgUEAwHQAQMEBQYJGgkGBQQDAWABAwQFBgkaCQYFBAMBsAECAwQFBgkaCQYFBAMBYAEDBAUGCRoJBgUEAwIBsAEDBAUGCRoJBgUEAwFgAQMEBQYJGgkGBQQDAcABAwQFBgkaCQYFBAMBYAEDBAUGCRoJBgUEAwGgAQMEBQYJCgsKCQYFBAMBgAEDBAUGCQoLCgkGBQQDAXABAwQFBgkKCwoJBgUEAwGgAQMEBQYJCgsKCQYFBAMBkAEDBAUGCRoJBgUEAwFgAQMEBQYJGgkGBQQDAdABAgQFRgUEAgFgAQIEBUYFBAIB0AEDBAUGOQYFBAMBYAEDBAUGOQYFBAMBwAEDBAUGCRoJBgUEAwFgAQMEBQYJGgkGBQQDAcABAwQFBjkGBQQDAWABAwQFBjkGBQQDAcABAwQFBgkaCQYFBAMBYAEDBAUGCRoJBgUEAwGgAQMEBQYJCgsKCQYFBAMBgAEDBAUGCQoLCgkGBQQDAXABAwQFBgkKCwoJBgUEAwGgAQMEBQYJCgsKCQYFBAMBkAEDBAUGCRoJBgUEAwFgAQMEBQYJGgkGBQQDAdABAgMERQQDAgFgAQIDBEUEAwIB0AECBAVWBQQCAWABAgQFVgUEAgHAAQMEBQY5BgUEAwFgAQMEBQY5BgUEAwHAAQIEBVYFBAIBYAECBAVWBQQCAcABAwQFBgkaCQYFBAMBYAEDBAUGCRoJBgUEAwGgAQMEBQYJKgkGBQQDAYABAwQFBgkqCQYFBAMBcAEDBAUGCSoJBgUEAwGgAQMEBQYJKgkGBQQDAZABAwQFBjkGBQQDAWABAwQFBjkGBQQDAeABAgNEAwIBgAECA0QDAgHgAQIDBFUEAwIBYAECAwRVBAMCAcABAgQFVgUEAgFgAQIEBVYFBAIBwAECAwRVBAMCAWABAgMEVQQDAgHAAQMEBQYJChkGBQQDAWABAwQFBgkaCQYFBAMBoAEDBAUGSQYFBAMBgAEDBAUGSQYFBAMBcAEDBAUGSQYFBAMBoAEDBAUGSQYFBAMBkAECBAVWBQQCAWABAgQFVgUEAgHwARIjEgGgARIjEgHwAAECA1QDAgGAAQIDVAMCAdABAgMEVQQDAgFgAQIDBFUEAwIB0AECA1QDAgGAAQIDVAMCAdABAwQFBikWBQQCAWABAwQFBjkGBQQDAaABAgQFZgUEAgGAAQIEBWYFBAIBcAECBAVmBQQCAaABAgQFZgUEAgGQAQIDBFUEAwIBYAECAwRVBAMCAfAAYcBh8CABEjMSAaABEjMSAfABAgNUAwIBgAECA1QDAgHwARIzEgGgARIzEgHgAQIEBUYFBAMCAWABAgQFVgUEAgGgAQIDBGUEAwIBgAECAwRlBAMCAXABAgMEZQQDAgGgAQIDBGUEAwIBoAECA1QDAgGAAQIDVAMCAfDw8PAAccBx8BABEjMSAaABEjMSAfAQccBx8AECAwRFBAMCAXABAgMEVQQDAgGwAQIDZAMCAaABAgNkAwIBkAECA2QDAgHAAQIDZAMCAcABEjMSAaABEjMSAfDw8PDw8PAQccBx8PDw8AABAgNEAwIBkAECA1QDAgHQARJDEgHAARJDEgGwARJDEgHgARJDEgHgccBx8PDw8PDw8PDw8PDw8BABEiMSAbABEjMSAfCB4IHQgfAAgfDw8PDw8PDw8PDw8PDw8PBh0HHw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDwcfAggfDw8PDw8PDw8PDw8NBx4HHw8PDw8PDQARIzEgHwAAESQxIB8PDw8PDw8PDwwHHgcfABEjMSAcABEjMSAfCBwIHwcfAAcbABAgNUAwIB4AECA2QDAgGgcfAAceCB4IHwAHHAcfAAARIzEgHAARIzEgHQAQIDVAMCAaABAgNUAwIB0AESQxIBoAESQxIB0AESMxIB4AESMxIBkAECAwRVBAMCAcABAgMEZQQDAgGAARIzEgHgARIzEgHAARJDEgHAARJDEgHgARIzEgGgARIzEgHgAQIDVAMCAaABAgNUAwIBsAECAwRVBAMCAYABAgMEVQQDAgGwAQIDZAMCAYABAgNkAwIBsAECA1QDAgHAAQIDVAMCAXABAgMEBVYFBAIBwAECBAVmBQQCAXABAgNUAwIBwAECA1QDAgGgAQIDZAMCAaABAgNkAwIBwAECA1QDAgGAAQIDVAMCAcABAgMEVQQDAgGAAQIDBFUEAwIBoAECBAVWBQQCAYABAgQFVgUEAgGgAQIDBGUEAwIBYAECAwRlBAMCAZABAgMEVQQDAgGgAQIDBFUEAwIBYAECBAUWOQYFBAMBwAEDBAUGSQYFBAMBYAECAwRVBAMCAaABAgMEVQQDAgGAAQIDBGUEAwIBgAECAwRlBAMCAaABAgMEVQQDAgFgAQIDBFUEAwIBsAECBAVWBQQCAYABAgQFVgUEAgGgAQMEBQY5BgUEAwGAAQMEBQY5BgUEAwGgAQIEBWYFBAIBYAECBAVmBQQCAZABAgQFVgUEAgGgAQIEBVYFBAIBYAEDBAUGGRoJBgUEAwHAAQMEBQYJKgkGBQQDAWABAgQFVgUEAgGgAQIEBVYFBAIBgAECBAVmBQQCAYABAgQFZgUEAgGgAQIEBVYFBAIBYAECBAVWBQQCAbABAwQFBjkGBQQDAYABAwQFBjkGBQQDAaABAwQFBgkaCQYFBAMBgAEDBAUGCRoJBgUEAwGgAQMEBQZJBgUEAwFgAQMEBQZJBgUEAwGAAQIDBAUGOQYFBAMBoAEDBAUGOQYFBAMCAVABAwQFBgkKCwoJBgUEAwHAAQMEBQYJCgsKCQYFBAMBYAEDBAUGOQYFBAMBoAEDBAUGOQYFBAMBgAEDBAUGSQYFBAMBgAEDBAUGSQYFBAMBoAEDBAUGOQYFBAMBYAEDBAUGOQYFBAMBsAEDBAUGCRoJBgUEAwGAAQMEBQYJGgkGBQQDAaABAwQFBgkaCQYFBAMBgAEDBAUGCRoJBgUEAwGgAQMEBQYJKgkGBQQDAWABAwQFBhkaCQYFBAMBgAECBAUWCRoJBgUEAwGgAQMEBQYJGgkWBQQCAVABAwQFBgkKCwoJBgUEAwHAAQMEBQYJCgsKCQYFBAMBYAEDBAUGCRoJBgUEAwGgAQMEBQYJGgkGBQQDAYABAwQFBgkqCQYFBAMBgAEDBAUGCSoJBgUEAwGgAQMEBQYJGgkGBQQDAWABAwQFBgkaCQYFBAMBsAEDBAUGCRoJBgUEAwGAAQMEBQYJGgkGBQQDAaABAwQFBgkaCQYFBAMBgAEDBAUGCRoJBgUEAwGgAQMEBQYJCgsKCQYFBAMBYAECBAUWCRoJBgUEAwGAAQMEBQYZGgkGBQQDAaABAwQFBgkaGQYFBAMBUAEDBAUGCQoLCgkGBQQDAcABAwQFBgkKCwoJBgUEAwFgAQMEBQYJGgkGBQQDAaABAwQFBgkaCQYFBAMBgAEDBAUGCQoLCgkGBQQDAYABAwQFBgkKCwoJBgUEAwGgAQMEBQYJGgkGBQQDAWABAwQFBgkaCQYFBAMBsAEDBAUGCRoJBgUEAwGAAQMEBQYJGgkGBQQDAaABAwQFBgkaCQYFBAMBgAEDBAUGCRoJBgUEAwGgAQMEBQYJCgsKCQYFBAMBYAEDBAUGGRoJBgUEAwGAAQMEBQYJCgsKCQYFBAMBoAEDBAUGCQoLCgkGBQQDAVABAwQFBgkKCwoJBgUEAwHAAQMEBQYJCgsKCQYFBAMBYAEDBAUGCRoJBgUEAwGgAQMEBQYJGgkGBQQDAYABAwQFBgkKCwoJBgUEAwGAAQMEBQYJCgsKCQYFBAMBoAEDBAUGCRoJBgUEAwFgAQMEBQYJGgkGBQQDAbABAwQFBgkaCQYFBAMBgAEDBAUGCRoJBgUEAwGgAQMEBQYJGgkGBQQDAYABAwQFBgkaCQYFBAMBoAEDBAUGCQoLCgkGBQQDAWABAwQFBgkKCwoJBgUEAwGAAQMEBQYZGgkGBQQDAaABAwQFBgkaGQYFBAMBUAEDBAUGCQoLCgkGBQQDAcABAwQFBgkKCwoJBgUEAwFgAQMEBQYJGgkGBQQDAaABAwQFBgkaCQYFBAMBgAEDBAUGCQoLCgkGBQQDAYABAwQFBgkKCwoJBgUEAwGgAQMEBQYJGgkGBQQDAWABAwQFBgkaCQYFBAMBsAEDBAUGCRoJBgUEAwGAAQMEBQYJGgkGBQQDAaABAwQFBgkaCQYFBAMBgAEDBAUGCRoJBgUEAwGgAQMEBQYJCgsKCQYFBAMBYAEDBAUGGRoJBgUEAwGAAQIEBRYJGgkGBQQDAaABAwQFBgkaCRYFBAIBUAEDBAUGCSoJBgUEAwHAAQMEBQYJKgkGBQQDAWABAwQFBgkaCQYFBAMBoAEDBAUGCRoJBgUEAwGAAQMEBQYJCgsKCQYFBAMBgAEDBAUGCQoLCgkGBQQDAaABAwQFBgkaCQYFBAMBYAEDBAUGCRoJBgUEAwGwAQMEBQYJGgkGBQQDAYABAwQFBgkaCQYFBAMBoAEDBAUGOQYFBAMBgAEDBAUGOQYFBAMBoAEDBAUGGQoZBgUEAwFgAQIEBRYJChkGBQQDAYABAgMEBQYJGgkGBQQDAaABAwQFBgkaCQYFBAMCAVABAwQFBkkGBQQDAcABAwQFBkkGBQQDAWABAwQFBgkaCQYFBAMBoAEDBAUGCRoJBgUEAwGAAQMEBQYJKgkGBQQDAYABAwQFBgkqCQYFBAMBoAEDBAUGCRoJBgUEAwFgAQMEBQYJGgkGBQQDAbABAwQFBjkGBQQDAYABAwQFBjkGBQQDAaABAgQFVgUEAgGAAQIEBVYFBAIBoAECBAUWKRYFBAIBYAECAwQFBikWBQQCAZABAwQFBjkGBQQDAaABAwQFBjkGBQQDAWABAgQFZgUEAgHAAQIEBWYFBAIBYAEDBAUGOQYFBAMBoAEDBAUGOQYFBAMBgAEDBAUGSQYFBAMBgAEDBAUGSQYFBAMBoAEDBAUGOQYFBAMBYAEDBAUGOQYFBAMBsAECBAVWBQQCAYABAgQFVgUEAgGgAQIDBFUEAwIBgAECAwRVBAMCAaABAgMEBUYFBAMCAXABAgQFRgUEAwIBkAECBAVWBQQCAaABAgQFVgUEAgFgAQIDBGUEAwIBwAECAwRlBAMCAWABAgQFNgkGBQQDAaABAwQFBgk2BQQCAYABAgQFZgUEAgGAAQIEBWYFBAIBoAECBAVWBQQCAWABAgQFVgUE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YAEDBAUGCRoJBgUEAwGgAQMEBQYJGgkGBQQDAYABAwQFBgkqCQYFBAMBgAEDBAUGGRoJBgUEAwGQAQMEBQYJChsKCQYFBAMBQAEDBAUGCQobCgkGBQQDAaABAgQFFgkaCQYFBAMBYAEDBAUGCRoJFgUEAgGgAQMEBQYJGhkGBQQDAWABAwQFBhkaCQYFBAMBsAEDBAUGCRoJBgUEAwFgAQMEBQYJGgkGBQQDAZABAwQFBgkKCwoJBgUEAwGgAQMEBQYJCgsKCQYFBAMBUAEDBAUGCSoJBgUEAwHAAQMEBQYJKgkGBQQDAWABAwQFBgkaCQYFBAMBoAEDBAUGCRoJBgUEAwGAAQMEBQYJCgsKCQYFBAMBgAECBAUWCRoJBgUEAwGQAQMEBQYJCgsKGQYFBAMBQAEDBAUGGQoLCgkGBQQDAaABAwQFBhkaCQYFBAMBYAEDBAUGCRoZBgUEAwGgAQMEBQYJCgsKCQYFBAMBYAEDBAUGCQoLCgkGBQQDAbABAwQFBgkaCQYFBAMBYAEDBAUGCRoJBgUEAwGQAQMEBQYJCgsKCQYFBAMBoAEDBAUGCQoLCgkGBQQDAVABAwQFBgkKCwoJBgUEAwHAAQMEBQYJCgsKCQYFBAMBYAEDBAUGCRoJBgUEAwGgAQMEBQYJGgkGBQQDAYABAwQFBgkaGQYFBAMBgAEDBAUGGRoJBgUEAwGQAQMEBQYJCgsKCRYFBAIBQAECBAUWCQoLCgkGBQQDAaABAgQFFgkaCQYFBAMBYAEDBAUGCRoJFgUEAgGgAQMEBQYJCgsKCQYFBAMBYAEDBAUGCQoLCgkGBQQDAbABAwQFBgkaCQYFBAMBYAEDBAUGCRoJBgUEAwGQAQMEBQYJCgsKCQYFBAMBoAEDBAUGCQoLCgkGBQQDAVABAwQFBgkKCwoJBgUEAwHAAQMEBQYJCgsKCQYFBAMBYAEDBAUGCRoJBgUEAwGgAQMEBQYJGgkGBQQDAYABAwQFBgkaCRYFBAIBgAECBAUWCRoJBgUEAwGQAQMEBQYJKhkGBQQDAUABAwQFBhkqCQYFBAMBoAECAwQFBgkaCQYFBAMBYAEDBAUGCRoJBgUEAwIBoAEDBAUGCQoLCgkGBQQDAWABAwQFBgkKCwoJBgUEAwGwAQMEBQYJGgkGBQQDAWABAwQFBgkaCQYFBAMBkAEDBAUGCQoLCgkGBQQDAaABAwQFBgkKCwoJBgUEAwFQAQMEBQYJCgsKCQYFBAMBwAEDBAUGCQoLCgkGBQQDAWABAwQFBgkaCQYFBAMBoAEDBAUGCRoJBgUEAwGAAQMEBQYJGgkGBQQDAgGAAQIDBAUGCRoJBgUEAwGQAQMEBQZJFgUEAgFAAQIEBRZJBgUEAwGwAQMEBQYJGgkGBQQDAWABAwQFBgkaCQYFBAMBsAEDBAUGCQoLCgkGBQQDAWABAwQFBgkKCwoJBgUEAwGwAQMEBQYJGgkGBQQDAWABAwQFBgkaCQYFBAMBkAEDBAUGCRoZBgUEAwGgAQMEBQYZGgkGBQQDAVABAwQFBgkKCwoJBgUEAwHAAQMEBQYJCgsKCQYFBAMBYAEDBAUGOQYFBAMBoAEDBAUGOQYFBAMBgAEDBAUGCRoJBgUEAwGgAQMEBQYJGgkGBQQDAZABAgQFZgUEAwIBQAECAwQFZgUEAgGwAQMEBQY5BgUEAwFgAQMEBQY5BgUEAwGwAQMEBQYJGhkGBQQDAWABAwQFBhkaCQYFBAMBsAEDBAUGOQYFBAMBYAEDBAUGOQYFBAMBkAEDBAUGORYFBAIBoAECBAUWOQYFBAMBUAEDBAUGCSoJBgUEAwHAAQMEBQYJKgkGBQQDAWABAgQFNgkGBQQDAaABAwQFBgk2BQQCAYABAwQFBjkGBQQDAaABAwQFBjkGBQQDAZABAgMEZQQDAgFgAQIDBGUEAwIBsAECBAVWBQQCAWABAgQFVgUEAgGwAQMEBQY5FgUEAgFgAQIEBRY5BgUEAwGwAQIEBVYFBAIBYAECBAVWBQQCAZABAgQFVgUEAwIBoAECAwQFVgUEAgFQAQMEBQZJBgUEAwHAAQMEBQZJBgUEAwFgAQIDBCUmBQQCAaABAgQFJiUEAwIBgAECBAVWBQQCAaABAgQFVgUEAgGgAQIDZAMCAYABAgNkAwIBwAECAwRVBAMCAWABAgMEVQQDAgGwAQIEBVYFBAMCAWABAgMEBVYFBAIBsAECAwRVBAMCAWABAgMEVQQDAgGQAQIDBFUEAwIBwAECAwRVBAMCAVABAgQFZgUEAgHAAQIEBWYFBAIBcAECAyQlBAMCAaABAgMEJSQDAgGQAQIDBFUEAwIBoAECAwRVBAMCAbABEkMSAaABEkMSAeABAgNUAwIBgAECA1QDAgHAAQIDBFUEAwIBgAECAwRVBAMCAcABAgNUAwIBgAECA1QDAgGwAQIDVAMCAeABAgNUAwIBYAECAwRlBAMCAcABAgMEZQQDAgGAARITJAMCAcABAgMkExIBsAECA1QDAgHAAQIDVAMCAdCBwIHwAAESMxIBoAESMxIB4AECA1QDAgGgAQIDVAMCAeABEjMSAaABEjMSAdABEjMSAfAAARIzEgGAAQIDZAMCAeABAgNkAwIBoCESAxIB4AESAxIh0AESMxIB4AESMxIB8PDw8HHAcfAAARIzEgHAARIzEgHwAHHAcfBx8CBxoAESQxIB8AABEkMSAeBB8ABB8BBx8ABx8PDw8PDw8HHgcfDw8PDw8NCB8CCB8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw0IHAgfDw8PDw8PDw8PDw8PDw8PDw8PDw8PABEkMSAaABEkMSAfAAccCB8PDw8PDw8PDw8PDw8PDw8PDw4AECA2QDAgGAAQIDZAMCAeABEjMSAaABEkMSAfDw8PDw8PDw8PDw8PDw8PDw8MABAgMEZQQDAgFgAQIDBGUEAwIBwAECA1QDAgGAAQIDZAMCAfAAcaBx8PDw8PDw8PDw8PDw8PDw8AECBAVmBQQCAWABAgQFZgUEAgGwAQIDBFUEAwIBYAECAwRlBAMCAeABEjMSAYABEjMSAfDw8PDw8PDw8PDw8PDw8OABAwQFBkkGBQQDAWABAwQFBkkGBQQDAaABAgMEBVYFBAIBYAECBAVmBQQCAdABAgNUAwIBYAECA1QDAgHw8PDw8PDw8PDw8PDw8PDQAQMEBQYJKgkGBQQDAWABAwQFBgkqCQYFBAMBoAECBAUWOQYFBAMBYAEDBAUGSQYFBAMBwAECAwRVBAMCAUABAgMEVQQDAgHw8PDw8PDw8PDw8PDw8PDAAQMEBQYJCgsKCQYFBAMBYAEDBAUGCQoLCgkGBQQDAaABAwQFBhkaCQYFBAMBYAEDBAUGCSoJBgUEAwHAAQIEBVYFBAIBQAECBAVWBQQCAfDw8PDw8PDw8PDw8PDw8MABAwQFBgkKCwoJBgUEAwFgAQMEBQYJCgsKCQYFBAMBoAEDBAUGCQoLCgkGBQQDAWABAwQFBgkKCwoJBgUEAwHAAQMEBQY5BgUEAwFAAQMEBQY5BgUEAwHw8PDw8PDw8PDw8PDw8PDAAQMEBQYJCgsKCQYFBAMBYAEDBAUGCQoLCgkGBQQDAaABAwQFBgkKCwoJBgUEAwFgAQMEBQYJCgsKCQYFBAMBwAEDBAUGCRoJBgUEAwFAAQMEBQYJGgkGBQQDAfDw8PDw8PDw8PDw8PDw8MABAwQFBgkKCwoJBgUEAwFgAQMEBQYJCgsKCQYFBAMBoAEDBAUGCQoLCgkGBQQDAWABAwQFBgkKCwoJBgUEAwHAAQMEBQYJGgkGBQQDAUABAwQFBgkaCQYFBAMB8PDw8PDw8PDw8PDw8PDwwAEDBAUGCQoLCgkGBQQDAWABAwQFBgkKCwoJBgUEAwGgAQMEBQYJCgsKCQYFBAMBYAEDBAUGCQoLCgkGBQQDAcABAwQFBgkaCQYFBAMBQAEDBAUGCRoJBgUEAwHw8PDw8PDw8PDw8PDw8PDAAQMEBQYJKgkGBQQDAWABAwQFBgkqCQYFBAMBoAEDBAUGCQoLCgkGBQQDAWABAwQFBgkKCwoJBgUEAwHAAQMEBQYJGgkGBQQDAUABAwQFBgkaCQYFBAMB8PDw8PDw8PDw8PDw8PDwwAEDBAUGSQYFBAMBYAEDBAUGSQYFBAMBoAEDBAUGGRoJBgUEAwFgAQMEBQYJGhkGBQQDAcABAwQFBgkaCQYFBAMBQAEDBAUGCRoJBgUEAwHw8PDw8PDw8PDw8PDw8PDAAQIEBWYFBAIBYAECBAVmBQQCAaABAgQFFjkGBQQDAWABAwQFBjkWBQQCAcABAwQFBgkaCQYFBAMBQAEDBAUGCRoJBgUEAwHw8PDw8PDw8PDw8PDw8PDAAQIDBGUEAwIBYAECAwRlBAMCAaABAgMEBVYFBAIBYAECBAVWBQQDAgHAAQMEBQY5BgUEAwFAAQMEBQY5BgUEAwHw8PDw8PDw8PDw8PDw8PDQAQIDZAMCAYABAgNkAwIBwAECAwRVBAMCAWABAgMEVQQDAgHQAQIEBVYFBAIBQAECBAVWBQQCAfDw8PDw8PDw8PDw8PDw8OABEkMSAaABEkMSAeABAgNUAwIBgAECA1QDAgHgAQIDBFUEAwIBQAECAwRVBAMCAfDw8PDw8PDw8PDw8PDw8PCBwIHwAAESMxIBoAESMxIB8AABAgNUAwIBYAECA1QDAgHw8PDw8PDw8PDw8PDw8PDw8PDwEHHAcfAgARIzEgGAARIzEgHw8PDw8PDw8PDw8PDw8PDw8PDw8PDwMHGgcfDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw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kAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwGQAQMEBQYJCgsMDQ7/DgwLCgkGBQQDAgGQAQIEBRYJCgsMDu8ODQsKGQYFBAMBoAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGQAQMEBQYZCgsNDv8fDgwLCgkGBQQDAYABAwQFBgkKCwwO/y8ODAsKCQYFBAMBcAEDBAUGCQoLDA0O/y8ODQwLCgkGBQQDAYABAwQFBhkKCw0O7w4NCwoZBgUEAwGQAQMEBQYJCgsMDv8vDgwLCgkGBQQDAYABAgMEBQYJCgsMDv8PDgwLCgkWBQQCAZABAwQFBhkKCw0O7w4NDAsKCQYFBAMBoAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGQAQMEBQYJCgsMDQ7/Hw4MCwoJBgUEAwGAAQMEBQYJCgsMDv8vDgwLCgkGBQQDAXABAwQFBgkKCwwO/08ODAsKCQYFBAMBgAEDBAUGCQoLDA0O7w4NDAsKCQYFBAMBkAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwGAAQIEBRYJCgsMDv8PDg0LChkGBQQDAZABAwQFBgkKCwwNDv8ODAsKCQYFBAMBkAECAwQFBgkKCwwO/w8ODAsKCQYFBAMCAYABAwQFBgkKCwwO/y8ODAsKCQYFBAMBgAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwFwAQMEBQYJCgsMDv9PDgwLCgkGBQQDAYABAwQFBgkKCwwO/w8ODAsKCQYFBAMBkAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwGAAQMEBQYZCgsNDv8PDg0MCwoJBgUEAwGQAQMEBQYJCgsMDv8PDgwLCgkGBQQDAZABAgQFFgkKCwwO/w8ODAsKCRYFBAIBgAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwGAAQMEBQYJCgsMDv8vDgwLCgkGBQQDAXABAwQFBgkKCwwO/08ODAsKCQYFBAMBgAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGQAQMEBQYJCgsMDv8vDgwLCgkGBQQDAYABAwQFBgkKCwwNDv8fDgwLCgkGBQQDAZABAwQFBgkKCwwO/w8ODAsKCQYFBAMBkAEDBAUGGQoLDQ7/Dw4NCwoZBgUEAwGAAQMEBQYJCgsMDv8vDgwLCgkGBQQDAYABAwQFBgkKCwwO/y8ODAsKCQYFBAMBcAEDBAUGCQoLDA0O/y8ODQwLCgkGBQQDAYABAwQFBgkKCwwO/w8ODAsKCQYFBAMBkAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwGAAQMEBQYJCgsMDv8vDgwLCgkGBQQDAZABAwQFBgkKCwwO/w8ODAsKCQYFBAMBkAEDBAUGGQoLDQ7/Dw4NCwoZBgUEAwGAAQMEBQYJCgsMDv8vDgwLCgkGBQQDAYABAwQFBgkKCwwO/y8ODAsKCQYFBAMBcAEDBAUGGQoLDQ7/Lw4NCwoZBgUEAwGAAQMEBQYJCgsMDv8PDgwLCgkGBQQDAZABAwQFBgkKCwwO/y8ODAsKCQYFBAMBgAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwGQAQMEBQYJCgsMDv8PDgwLCgkGBQQDAZABAgQFFgkKCwwO/w8ODAsKCRYFBAIBgAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwFwAQIDBAUGCQoLDA7/Lw4MCwoJBgUEAwIBYAECBAUWCQoLDA7/Lw4MCwoJFgUEAgGAAQMEBQYJCgsMDv8PDgwLCgkGBQQDAZABAwQFBgkKCwwO/y8ODAsKCQYFBAMBgAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwGQAQMEBQYJCgsMDv8PDgwLCgkGBQQDAZABAgMEBQYJCgsMDv8PDgwLCgkGBQQDAgGAAQMEBQYJCgsMDv8vDgwLCgkGBQQDAXABAgQFFgkKCwwO/y8ODAsKCRYFBAIBYAECAwQFBgkKCwwO/y8ODAsKCQYFBAMCAYABAwQFBgkKCwwO/w8ODAsKCQYFBAMBkAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwFwAQIDBAUGCQoLDA7/Lw4MCwoJBgUEAwIBgAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGgAQMEBQYJCgsMDv8PDgwLCgkGBQQDAZABAwQFBgkKCwwO/y8ODAsKCQYFBAMBcAEDBAUGGQoLDQ7/Lw4NCwoZBgUEAwFwAQMEBQYJCgsMDv8vDgwLCgkGBQQDAZABAwQFBgkKCwwO/w8ODAsKCQYFBAMBkAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwFwAQIEBRYJCgsMDQ7/Dw4NDAsKCRYFBAIBgAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGgAQMEBQYJCgsMDv8PDgwLCgkGBQQDAgGAAQMEBQYJCgsMDv8vDgwLCgkGBQQDAXABAgQFFgkKCwwO/y8ODAsKCRYFBAIBYAECAwQFBgkKCwwNDv8PDg0MCwoJBgUEAwIBgAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGQAQMEBQYJCgsMDv8vDgwLCgkGBQQDAXABAwQFBikKCw0O/w8ODQsKKQYFBAMBgAEDBAUGCQoLDA0O7w4NDAsKCQYFBAMBoAEDBAUGCQoLDA7/Dw4MCwoJFgUEAgGAAQMEBQYJCgsMDQ7/Dw4NDAsKCQYFBAMBcAECAwQFBgkKCwwO/y8ODAsKCQYFBAMCAVABAgMEFQYZCgsNDv8PDg0LChkGFQQDAgFwAQMEBQYJCgsMDv8PDgwLCgkGBQQDAZABAwQFBgkKCwwNDv8fDgwLCgkGBQQDAXABAgQFJgkKCwwO/w8ODAsKCSYFBAIBgAEDBAUGGQoLDQ7vDg0LChkGBQQDAaABAwQFBgkKCwwO/w8ODQsKGQYFBAMBgAEDBAUGGQoLDQ7/Dw4NCwoZBgUEAwGAAQMEBQYJCgsMDv8vDgwLCgkGBQQDAWABAgQFNgkKCwwO/w8ODAsKCTYFBAIBcAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGQAQMEBQYZCgsNDv8PDg0MCwoJBgUEAwFwAQIDBBUGCQoLDA7/Dw4MCwoJBhUEAwIBgAECBAUWCQoLDA7vDgwLCgkWBQQCAaABAwQFBgkKCwwO/w8ODAsKCRYFBAIBgAECBAUWCQoLDA7/Dw4MCwoJFgUEAgGAAQMEBQYJCgsMDv8vDgwLCgkGBQQDAWABAwQFBjkKCw0O/w8ODQsKOQYFBAMBcAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGQAQIEBRYJCgsMDv8PDg0LChkGBQQDAYABAgMEBQYJCgsMDv8PDgwLCgkGBQQDAgGQAQIDBAUGCQoLDA7vDgwLCgkGBQQDAgGgAQMEBQYJCgsMDv8PDgwLCgkWBQQCAYABAgMEBQYJCgsMDv8PDgwLCgkGBQQDAgGAAQMEBQYJCgsMDv8vDgwLCgkGBQQDAWABAwQFBjkKCw0O/w8ODQsKOQYFBAMBcAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGQAQIDBAUGCQoLDA7/Dw4MCwoJFgUEAgGAAQIDBAUGCQoLDA7/Dw4MCwoJBgUEAwIBoAEDBAUGCQoLDA7vDgwLCgkGBQQDAbABAwQFBgkKCwwO/w8ODQsKGQYFBAMBkAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGQAQMEBQYJCgsMDQ7/Dw4NDAsKCQYFBAMBYAECBAU2CQoLDA7/Dw4MCwoJNgUEAgFwAQMEBQYJCgsMDv8PDgwLCgkGBQQDAaABAwQFBgkKCwwO/w8ODAsKCQYFBAMCAYABAgQFFgkKCwwO/w8ODAsKCRYFBAIBoAEDBAUGCQoLDA7vDgwLCgkGBQQDAbABAwQFBgkKCwwO/w8ODAsKCRYFBAIBkAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGQAQMEBQYZCgsNDv8PDg0LChkGBQQDAWABAgMEJQYJCgsMDv8PDgwLCgkGJQQDAgFwAQMEBQYJCgsMDv8PDgwLCgkGBQQDAaABAwQFBgkKCwwO/w8ODAsKCQYFBAMBkAEDBAUGGQoLDQ7/Dw4NCwoZBgUEAwGgAQMEBQYJCgsMDu8ODAsKCQYFBAMBsAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwIBkAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGQAQIEBRYJCgsMDv8PDgwLCgkWBQQCAXABAgMUBQYJCgsMDv8PDgwLCgkGBRQDAgGAAQMEBQYJCgsMDv8PDgwLCgkGBQQDAaABAwQFBgkKCwwO/w8ODAsKCQYFBAMBkAEDBAUGCQoLDA0O/w8ODQwLCgkGBQQDAaABAwQFBgkKCwwO7w4MCwoJBgUEAwGwAQMEBQYJCgsMDv8PDgwLCgkGBQQDAaABAwQFBgkKCwwO/w8ODAsKCQYFBAMCAYABAgMEBQYJCgsMDv8PDgwLCgkGBQQDAgGAAQIDBAUGCQoLDA7/Dw4MCwoJBgUEAwIBkAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGgAQMEBQYJCgsMDv8PDgwLCgkGBQQDAZABAwQFBhkKCw0O/w8ODQsKGQYFBAMBoAEDBAUGCQoLDA7vDgwLCgkGBQQDAbABAwQFBgkKCwwO/w8ODAsKCQYFBAMBoAEDBAUGCQoLDA7/Dw4MCwoJFgUEAgGQAQMEBQYJCgsMDv8PDgwLCgkGBQQDAaABAwQFBgkKCwwO/w8ODAsKCQYFBAMBoAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGgAQMEBQYJCgsMDv8PDgwLCgkGBQQDAZABAgQFFgkKCwwO/w8ODAsKCRYFBAIBoAEDBAUGCQoLDA7vDgwLCgkGBQQDAbABAwQFBgkKCwwO/w8ODAsKCQYFBAMBoAEDBAUGCQoLDA7/Dw4NCwoZBgUEAwGQAQMEBQYJCgsMDv8PDgwLCgkGBQQDAaABAwQFBgkKCwwNDu8ODQwLCgkGBQQDAaABAwQFBgkKCwwO/w8ODAsKCQYFBAMBoAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGQAQIDBAUGCQoLDA7/Dw4MCwoJBgUEAwIBoAEDBAUGCQoLDA7vDgwLCgkGBQQDAbABAwQFBgkKCwwO/w8ODAsKCQYFBAMBoAEDBAUGCQoLDA7/Dw4MCwoJFgUEAgGQAQMEBQYJCgsMDv8PDgwLCgkGBQQDAaABAwQFBhkKCw0O7w4NCwoZBgUEAwGgAQMEBQYJCgsMDv8PDgwLCgkGBQQDAaABAwQFBgkKCwwNDu8ODQwLCgkGBQQDAaABAwQFBgkKCwwO/w8ODAsKCQYFBAMBsAEDBAUGCQoLDA7vDgwLCgkGBQQDAaABAgMEBQYJCgsMDv8PDgwLCgkGBQQDAgGQAQMEBQYJCgsMDv8PDgwLCgkGBQQDAgGQAQMEBQYJCgsMDv8PDgwLCgkGBQQDAaABAgQFFgkKCwwO7w4MCwoJFgUEAgGgAQMEBQYJCgsMDv8PDgwLCgkGBQQDAaABAwQFBhkKCw0O7w4NCwoZBgUEAwGgAQMEBQYJCgsMDv8PDgwLCgkGBQQDAbABAwQFBgkKCwwO7w4MCwoJBgUEAwGgAQIEBRYJCgsMDv8PDgwLCgkWBQQCAZABAwQFBgkKCwwO/w8ODAsKCQYFBAMBoAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGgAQMEBQYZCgsNDu8ODQsKGQYFBAMBoAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGgAQIEBRYJCgsMDu8ODAsKCRYFBAIBoAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGwAQMEBQYJCgsMDu8ODAsKCQYFBAMBoAEDBAUGGQoLDQ7/Dw4NCwoZBgUEAwGQAQMEBQYJCgsMDv8PDgwLCgkGBQQDAaABAwQFBgkKCwwO/w8ODAsKCQYFBAMBoAECBAUWCQoLDA7vDgwLCgkWBQQCAaABAwQFBgkKCwwO/w8ODAsKCQYFBAMBoAECAwQFBgkKCwwO7w4MCwoJBgUEAwIBoAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGwAQMEBQYJCgsMDu8ODAsKCQYFBAMBoAEDBAUGCQoLDA0O/w8ODQwLCgkGBQQDAZABAwQFBgkKCwwO/w8ODAsKCQYFBAMBoAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGgAQIDBAUGCQoLDA7vDgwLCgkWBQQCAaABAwQFBgkKCwwO/w8ODAsKCQYFBAMBoAECAwQFBgkKCwwO7w4MCwoJFgUEAgGgAQMEBQYJCgsMDv8PDgwLCgkGBQQDAbABAwQFBgkKCwwO7w4MCwoJBgUEAwGgAQMEBQYJCgsMDv8vDgwLCgkGBQQDAYABAgMEBQYJCgsMDv8PDgwLCgkGBQQDAaABAwQFBgkKCwwO/w8ODAsKCQYFBAMBoAECBAUWCQoLDA7vDg0LChkGBQQDAaABAwQFBgkKCwwO/w8ODAsKCQYFBAMBoAECBAUWCQoLDA7vDg0LChkGBQQDAaABAwQFBgkKCwwO/w8ODAsKCQYFBAMBsAEDBAUGCQoLDA7vDgwLCgkGBQQDAaABAwQFBgkKCwwO/y8ODAsKCQYFBAMBgAECBAUWCQoLDA7/Dw4MCwoJBgUEAwGgAQMEBQYJCgsMDv8PDgwLCgkGBQQDAaABAwQFBhkKCw0O7w4NDAsKCQYFBAMBoAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGgAQMEBQYZCgsNDu8ODQwLCgkGBQQDAaABAwQFBgkKCwwO/w8ODAsKCQYFBAMBsAEDBAUGCQoLDA7vDgwLCgkGBQQDAaABAwQFBgkKCwwO/y8ODAsKCQYFBAMBgAEDBAUGGQoLDQ7/Dw4MCwoJBgUEAwGgAQMEBQYJCgsMDv8PDgwLCgkGBQQDAaABAwQFBgkKCwwNDv8ODAsKCQYFBAMBoAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGgAQMEBQYJCgsMDQ7/DgwLCgkGBQQDAaABAwQFBgkKCwwO/w8ODAsKCQYFBAMBsAEDBAUGCQoLDA7vDgwLCgkGBQQDAaABAwQFBgkKCwwO/y8ODAsKCQYFBAMBgAECBAUWCQoLDA7/Dw4MCwoJBgUEAwIBkAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwIBkAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGgAQMEBQYJCgsMDv8PDgwLCgkGBQQDAaABAwQFBgkKCwwO/w8ODAsKCQYFBAMBoAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGwAQMEBQYJCgsMDu8ODAsKCQYFBAMBoAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwGAAQIEBRYJCgsMDv8PDgwLCgkWBQQCAYABAgMEBQYJCgsMDv8PDgwLCgkWBQQCAZABAwQFBgkKCwwO/w8ODAsKCQYFBAMCAZABAwQFBgkKCwwO/w8ODAsKCQYFBAMBoAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGgAQMEBQYJCgsMDv8PDgwLCgkGBQQDAbABAwQFBgkKCwwO7w4MCwoJBgUEAwGgAQMEBQYJCgsMDv8vDgwLCgkGBQQDAYABAwQFBhkKCw0O/w8ODQsKGQYFBAMBgAECBAUWCQoLDA7/Dw4NCwoZBgUEAwGAAQIDBAUGCQoLDA7/Dw4MCwoJFgUEAgGQAQMEBQYJCgsMDv8PDgwLCgkGBQQDAaABAwQFBgkKCwwO/w8ODAsKCQYFBAMBoAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGwAQMEBQYJCgsMDu8ODAsKCQYFBAMBoAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwGAAQIEBRYJCgsMDv8PDgwLCgkWBQQCAYABAwQFBhkKCw0O/w8ODQwLCgkGBQQDAYABAgQFFgkKCwwO/w8ODQsKGQYFBAMBkAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGQAQIDBAUGCQoLDA7/Dw4MCwoJBgUEAwIBkAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGgAQIDBAUGCQoLDA7vDgwLCgkGBQQDAaABAwQFBgkKCwwO/y8ODAsKCQYFBAMBgAEDBAUGGQoLDQ7/Dw4NCwoZBgUEAwGAAQMEBQYJCgsMDQ7/Hw4MCwoJBgUEAwGAAQMEBQYZCgsNDv8PDg0MCwoJBgUEAwGQAQMEBQYJCgsMDv8PDgwLCgkGBQQDAZABAgQFFgkKCwwO/w8ODAsKCRYFBAIBkAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGgAQIEBRYJCgsMDu8ODAsKCQYFBAMCAYABAgMEBQYJCgsMDv8vDgwLCgkGBQQDAgFwAQMEBQYJCgsMDQ7/Dw4NDAsKCQYFBAMCAXABAwQFBgkKCwwO/y8ODAsKCQYFBAMBgAEDBAUGCQoLDA0O/x8ODAsKCQYFBAMCAYABAwQFBgkKCwwO/w8ODAsKCQYFBAMBkAEDBAUGGQoLDQ7/Dw4NCwoZBgUEAwGQAQMEBQYJCgsMDv8PDgwLCgkGBQQDAaABAwQFBhkKCw0O7w4MCwoJFgUEAgGAAQIEBRYJCgsMDv8vDgwLCgkWBQQCAXABAwQFBgkKCwwO/y8ODAsKCRYFBAIBcAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwFwAQIDBAUGCQoLDA7/Lw4MCwoJFgUEAgGAAQMEBQYJCgsMDv8PDgwLCgkGBQQDAZABAgQFFgkKCwwO/w8ODAsKCRYFBAIBkAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGgAQMEBQYJCgsMDQ7vDg0LChkGBQQDAYABAwQFBhkKCw0O/y8ODQsKGQYFBAMBcAEDBAUGCQoLDA7/Lw4NCwoZBgUEAwFwAQMEBQYJCgsMDv8vDgwLCgkGBQQDAXABAgQFFgkKCwwO/y8ODQsKGQYFBAMBgAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGQAQMEBQYZCgsNDv8PDg0LChkGBQQDAZABAwQFBgkKCwwO/w8ODAsKCQYFBAMCAYABAgMEBQYJCgsMDv8ODQwLCgkGBQQDAgFwAQMEBQYJCgsMDQ7/Lw4NCwoZBgUEAwFwAQMEBQYJCgsMDv8vDgwLCgkWBQQCAXABAwQFBgkKCwwO/y8ODAsKCQYFBAMBcAEDBAUGGQoLDQ7/Lw4NDAsKCQYFBAMBgAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGQAQMEBQYJCgsMDQ7/Dw4NDAsKCQYFBAMBgAECAwQFBgkKCwwO/w8ODAsKCQYVBAMCAXABAgQFFgkKCwwO/w8ODAsKCRYFBAIBcAEDBAUGGQoLDQ7/Lw4MCwoJFgUEAgFwAQMEBQYJCgsMDv8vDgwLCgkGBQQDAgFwAQMEBQYJCgsMDv8vDgwLCgkGBQQDAXABAwQFBgkKCwwNDv8/DgwLCgkGBQQDAYABAwQFBgkKCwwO/w8ODAsKCQYFBAMBkAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwGAAQIEBRYJCgsMDv8PDgwLCgkmBQQCAXABAwQFBhkKCw0O/w8ODQsKGQYFBAMBcAECBAUWCQoLDA7/Lw4NCwoZBgUEAwFwAQMEBQYJCgsMDv8vDgwLCgkGBQQDAYABAwQFBgkKCwwO/y8ODAsKCQYFBAMBcAEDBAUGCQoLDA7/Tw4MCwoJBgUEAwGAAQMEBQYJCgsMDv8PDgwLCgkGBQQDAZABAwQFBgkKCwwO/y8ODAsKCQYFBAMBgAEDBAUGGQoLDQ7/Dw4NCwopBgUEAwFwAQMEBQYJCgsMDQ7/Dw4NDAsKCQYFBAMBcAECAwQFBgkKCwwO/y8ODAsKCRYFBAIBcAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwGAAQMEBQYJCgsMDv8vDgwLCgkGBQQDAXABAwQFBgkKCwwO/08ODAsKCQYFBAMBgAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGQAQMEBQYJCgsMDv8vDgwLCgkGBQQDAYABAwQFBgkKCwwNDv8PDg0MCwoJFgUEAgFwAQMEBQYJCgsMDv8vDgwLCgkGBQQDAYABAwQFBgkKCwwO/y8ODAsKCQYFBAMCAXABAwQFBgkKCwwO/y8ODAsKCQYFBAMBgAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwFwAQMEBQYJCgsMDv9PDgwLCgkGBQQDAYABAwQFBgkKCwwO/w8ODAsKCQYFBAMBkAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwGAAQMEBQYJCgsMDv8vDgwLCgkGBQQDAgFwAQMEBQYJCgsMDv8vDgwLCgkGBQQDAYABAwQFBgkKCwwO/y8ODAsKCQYFBAMBgAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwGAAQMEBQYJCgsMDv8vDgwLCgkGBQQDAXABAwQFBgkKCwwO/08ODAsKCQYFBAMBgAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGQAQMEBQYJCgsMDv8vDgwLCgkGBQQDAYABAwQFBgkKCwwO/y8ODAsKCQYFBAMBgAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwGAAQMEBQYJCgsMDv8vDgwLCgkGBQQDAYABAwQFBgkKCwwO/y8ODAsKCQYFBAMBgAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwFwAQMEBQYJCgsMDv9PDgwLCgkGBQQDAYABAwQFBgkKCwwO/w8ODAsKCQYFBAMBkAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwGAAQMEBQYJCgsMDv8vDgwLCgkGBQQDAYABAwQFBgkKCwwNDv8PDg0MCwoJBgUEAwFwAQIDBAUGCQoLDA7/Lw4MCwoJBgUEAwIBcAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwGAAQMEBQYJCgsMDv8vDgwLCgkGBQQDAXABAwQFBgkKCwwO/08ODAsKCQYFBAMBgAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGQAQMEBQYJCgsMDv8vDgwLCgkGBQQDAYABAwQFBgkKCwwO/y8ODAsKCQYFBAMBgAEDBAUGGQoLDQ7/Dw4NCwoZBgUEAwFwAQIEBRYJCgsMDv8vDgwLCgkWBQQCAXABAwQFBgkKCwwO/y8ODAsKCQYFBAMBgAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwFwAQMEBQYJCgsMDv9PDgwLCgkGBQQDAYABAwQFBgkKCwwO/w8ODAsKCQYFBAMBkAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwGAAQMEBQYJCgsMDv8vDgwLCgkGBQQDAYABAgQFFgkKCwwO/w8ODAsKCRYFBAIBcAEDBAUGGQoLDQ7/Lw4NCwoZBgUEAwFwAQMEBQYJCgsMDQ7/Dw4NDAsKCQYFBAMBgAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwFwAQMEBQYJCgsMDv9PDgwLCgkGBQQDAYABAwQFBgkKCwwNHs8eDQwLCgkGBQQDAZABAwQFBgkKCwwO/y8ODAsKCQYFBAMBgAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwGAAQIDBAUGCQoLDA0O7w4NDAsKCQYFBAMCAXABAgQFFgkKCwwO/y8ODAsKCRYFBAIBcAEDBAUGGQoLDQ7/Dw4NCwoZBgUEAwGAAQMEBQYJCgsMDv8vDgwLCgkGBQQDAXABAwQFBgkKCwwO/08ODAsKCQYFBAMBgAEDBAUGGQoLDB1OL04dDAsKGQYFBAMBkAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwGAAQMEBQYJCgsMDQ7/Dw4NDAsKCQYFBAMBkAEDBAUGGQoLDQ7vDg0LChkGBQQDAYABAgMEBQYJCgsMDv8vDgwLCgkGBQQDAgFwAQIEBRYJCgsMDv8PDgwLCgkWBQQCAYABAwQFBgkKCwwO/y8ODAsKCQYFBAMBcAEDBAUGCQoLDA7/Tw4MCwoJBgUEAwGAAQIEBRYZChs8HS4dPBsKGRYFBAIBkAEDBAUGCQoLDA0O/w8ODQwLCgkGBQQDAYABAwQFBhkKCw0e7x4NCwoZBgUEAwGQAQIEBRYJCgsMDu8ODAsKCRYFBAIBkAEDBAUGCQoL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CgkGBQQDAbABAwQFBgkKCwwO7w4MCwoJBgUEAwHAAQMEBQYJCgsMDu8ODAsKCQYFBAMBkAEDBAUGGQoLDQ7/Lw4NCwoZBgUEAwFgAQMEBQYJCgsMDv9PDgwLCgkGBQQDAYABAwQFBhkKCw0O7w4NCwoZBgUEAwGwAQIDBAUGCQoLDB6/DgwLCgkWBQQCAcABAwQFBgkKCwwO7w4MCwoJBgUEAwGwAQMEBQYJCgsMDQ7/DgwLCgkGBQQDAbABAwQFBgkKCwwO7w4MCwoJBgUEAwHAAQMEBQYJCgsMDu8ODAsKCQYFBAMBkAECBAUWCQoLDA7/Lw4MCwoJFgUEAgFgAQMEBQYJCgsMDv9PDgwLCgkGBQQDAYABAwQFBgkKCwwNDu8ODQwLCgkGBQQDAbABAgQFFgkKCwwOzw4NCwoZBgUEAwHAAQMEBQYJCgsMDu8ODAsKCQYFBAMBsAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGwAQMEBQYJCgsMDu8ODAsKCQYFBAMBwAEDBAUGCQoLDA7vDgwLCgkGBQQDAZABAgMEBQYJCgsMDv8vDgwLCgkGBQQDAgFgAQMEBQYJCgsMDQ7/Lw4NDAsKCQYFBAMBgAEDBAUGCQoLDA0O7w4NDAsKCQYFBAMBsAEDBAUGGQoLDQ7PDg0MCwoJBgUEAwHAAQMEBQYJCgsMDu8ODAsKCQYFBAMBsAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGwAQMEBQYJCgsMDu8ODAsKCQYFBAMBwAEDBAUGCQoLDA7vDgwLCgkGBQQDAaABAwQFBgkKCwwO/y8ODAsKCQYFBAMBcAEDBAUGGQoLDQ7/Lw4NCwoZBgUEAwGAAQMEBQYZCgsNDu8ODQsKGQYFBAMBsAEDBAUGCQoLDA0O3w4MCwoJBgUEAwHAAQMEBQYJCgsMDu8ODAsKCQYFBAMBsAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGwAQMEBQYJCgsMDu8ODAsKCQYFBAMBwAEDBAUGCQoLDA7vDgwLCgkGBQQDAZABAgMEBQYJCgsMDv8vDgwLCgkGBQQDAgFgAQIEBRYJCgsMDv8vDgwLCgkWBQQCAYABAgQFFgkKCwwO7w4MCwoJFgUEAgGwAQMEBQYJCgsMDu8ODAsKCQYFBAMBwAEDBAUGCQoLDA7vDgwLCgkGBQQDAbABAwQFBgkKCwwO/w8ODAsKCQYFBAMBsAEDBAUGCQoLDA7vDgwLCgkGBQQDAcABAwQFBgkKCwwO7w4MCwoJBgUEAwGQAQIEBRYJCgsMDv8vDgwLCgkWBQQCAWABAgMEBQYJCgsMDv8vDgwLCgkGBQQDAgGAAQIDBAUGCQoLDA7vDgwLCgkGBQQDAgGwAQMEBQYJCgsMDu8ODAsKCQYFBAMBwAEDBAUGCQoLDA7vDgwLCgkGBQQDAbABAwQFBgkKCwwNDu8ODQwLCgkGBQQDAbABAwQFBgkKCwwO7w4MCwoJBgUEAwHAAQMEBQYJCgsMDu8ODAsKCQYFBAMBkAEDBAUGGQoLDQ7/Lw4NCwoZBgUEAwFwAQMEBQYJCgsMDv8vDgwLCgkWBQQCAYABAgQFFgkKCwwO7w4MCwoJFgUEAgGwAQMEBQYJCgsMDQ7PDg0MCwoJBgUEAwHAAQMEBQYJCgsMDu8ODAsKCQYFBAMBsAEDBAUGGQoLDQ7vDg0LChkGBQQDAbABAwQFBgkKCwwO7w4MCwoJBgUEAwHAAQMEBQYJCgsMDu8ODAsKCQYFBAMBkAEDBAUGGQoLDQ7/Lw4NCwoZBgUEAwFgAQIDBAUGCQoLDA7/Lw4NCwoZBgUEAwGAAQMEBQYZCgsNDu8ODQsKGQYFBAMBsAEDBAUGGQoLDQ7PDg0LChkGBQQDAcABAwQFBgkKCwwO7w4MCwoJBgUEAwGwAQIEBRYJCgsMDu8ODAsKCRYFBAIBsAEDBAUGCQoLDA7vDgwLCgkGBQQDAcABAwQFBgkKCwwO7w4MCwoJBgUEAwGQAQIEBRYJCgsMDv8vDgwLCgkWBQQCAVABAgMEFQYJCgsMDv8vDgwLCgkWBQQDAgFwAQMEBQYZCgsNDu8ODQsKGQYFBAMBsAECBAUWCQoLDA7PDgwLCgkWBQQCAcABAwQFBgkKCwwO7w4MCwoJBgUEAwGgAQIDBAUGGQoLDQ7vDg0LChkGBQQDAgGgAQMEBQYJCgsMDu8ODAsKCQYFBAMBwAEDBAUGCQoLDA7vDgwLCgkGBQQDAZABAgMEBQYJCgsMDv8vDgwLCgkGBQQDAgFQAQIEBSYJCgsMDv8vDgwLCgkmBQQCAXABAgQFFgkKCwwO7w4MCwoJFgUEAgGwAQIDBAUGCQoLDA7PDgwLCgkGBQQDAgHAAQMEBQYJCgsMDu8ODAsKCQYFBAMBoAECBAUWCQoLDA0O7w4NDAsKCRYFBAIBoAEDBAUGCQoLDA7vDgwLCgkGBQQDAcABAwQFBgkKCwwO7w4MCwoJBgUEAwGQAQIEBRYJCgsMDv8vDgwLCgkWBQQCAVABAwQFBikKCwwNDv8PDg0MCwopBgUEAwFwAQIDBAUGCQoLDA7vDgwLCgkGBQQDAgHAAQMEBQYJCgsMDs8ODAsKCQYFBAMB0AEDBAUGCQoLDA7vDgwLCgkGBQQDAaABAwQFBhkKCwwNDu8ODQwLChkGBQQDAaABAwQFBgkKCwwO7w4MCwoJBgUEAwHAAQMEBQYJCgsMDu8ODAsKCQYFBAMBkAEDBAUGGQoLDQ7/Lw4NCwoZBgUEAwFQAQMEBQY5CgsNDv8PDg0LCjkGBQQDAXABAgMEBQYJCgsMDu8ODAsKCQYFBAMB0AEDBAUGCQoLDA7PDgwLCgkGBQQDAdABAwQFBgkKCwwO7w4MCwoJBgUEAwGgAQMEBQYpCgsNDu8ODQsKKQYFBAMBoAEDBAUGCQoLDA7vDgwLCgkGBQQDAcABAwQFBgkKCwwO7w4MCwoJBgUEAwGQAQMEBQYZCgsMDQ7/Dw4NDAsKGQYFBAMBUAECBAU2CQoLDA7/Dw4MCwoJNgUEAgFwAQIEBRYJCgsMDu8ODAsKCQYFBAMB0AEDBAUGCQoLDA7PDgwLCgkGBQQDAdABAwQFBgkKCwwO7w4MCwoJBgUEAwGgAQIEBSYJCgsMDu8ODAsKCSYFBAIBoAEDBAUGCQoLDA7vDgwLCgkGBQQDAcABAwQFBgkKCwwO7w4MCwoJBgUEAwGQAQIEBRYZCgsNDv8PDg0LChkWBQQCAVABAgMEJQYJCgsMDv8PDgwLCgkWFQQDAgFwAQMEBQYZCgsNDu8ODAsKCQYFBAMB0AEDBAUGCQoLDA7PDgwLCgkGBQQDAdABAwQFBgkKCwwO7w4MCwoJBgUEAwGgAQIDBBUGCQoLDA7vDgwLCgkGFQQDAgGgAQMEBQYJCgsMDu8ODAsKCQYFBAMBwAEDBAUGCQoLDA7vDgwLCgkGBQQDAZABAgMEBRYJCgsMDv8PDgwLCgkWBQQDAgFgAQIDFAUGCQoLDA7/Dw4NCwoZBgUEAwIBgAECBAUWCQoLDA7vDgwLCgkGBQQDAdABAwQFBgkKCwwOzw4MCwoJBgUEAwHQAQMEBQYJCgsMDu8ODAsKCQYFBAMBsAECAwQFBgkKCwwO7w4MCwoJBgUEAwIBsAEDBAUGCQoLDA7vDgwLCgkGBQQDAcABAwQFBgkKCwwO7w4MCwoJBgUEAwGgAQIDBAUGCQoLDA7/Dw4MCwoJBgUEAwIBgAECAwQFBgkKCwwO/w8ODAsKCRYFBAIBkAECAwQFBgkKCwwO7w4MCwoJBgUEAwHQAQMEBQYJCgsMDs8ODAsKCQYFBAMB0AEDBAUGCQoLDA0Ozw4NDAsKCQYFBAMBwAEDBAUGCQoLDA7vDgwLCgkGBQQDAcABAwQFBgkKCwwO7w4MCwoJBgUEAwHAAQMEBQYJCgsMDu8ODAsKCQYFBAMBsAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGQAQIDBAUGCQoLDA7/Dw4MCwoJBgUEAwIBoAEDBAUGCQoLDA7vDgwLCgkGBQQDAcABAgMEBQYJCgsMDs8ODAsKCQYFBAMCAcABAwQFBhkKCw0Ozw4NCwoZBgUEAwHAAQMEBQYJCgsMDu8ODAsKCQYFBAMBwAEDBAUGCQoLDA7vDgwLCgkGBQQDAcABAwQFBgkKCwwO7w4MCwoJBgUEAwGwAQMEBQYJCgsMDv8PDgwLCgkGBQQDAZABAgQFFgkKCwwO/w8ODAsKCRYFBAIBoAEDBAUGCQoLDA7vDgwLCgkGBQQDAbABAgMEBRYJCgsMDs8ODAsKCRYFBAMCAbABAgQFFgkKCwwOzw4MCwoJFgUEAgHAAQMEBQYJCgsMDu8ODAsKCQYFBAMBwAEDBAUGCQoLDA7vDgwLCgkGBQQDAcABAwQFBgkKCwwO7w4MCwoJBgUEAwGwAQMEBQYJCgsMDv8PDgwLCgkGBQQDAZABAwQFBhkKCw0O/w8ODQsKGQYFBAMBoAEDBAUGCQoLDA7vDgwLCgkGBQQDAbABAgQFFhkKCw0Ozw4NCwoZFgUEAgGwAQIDBAUGCQoLDA7PDgwLCgkGBQQDAgHAAQMEBQYJCgsMDu8ODAsKCQYFBAMBwAEDBAUGCQoLDA7vDgwLCgkGBQQDAcABAwQFBgkKCwwO7w4MCwoJBgUEAwGwAQMEBQYJCgsMDv8PDgwLCgkGBQQDAZABAgQFFgkKCwwO/w8ODAsKCRYFBAIBoAEDBAUGCQoLDA7vDgwLCgkGBQQDAbABAwQFBhkKCwwNDs8ODQwLChkGBQQDAcABAwQFBgkKCwwOzw4MCwoJBgUEAwHQAQMEBQYJCgsMDu8ODAsKCQYFBAMBwAEDBAUGCQoLDA7vDgwLCgkGBQQDAcABAwQFBgkKCwwO7w4MCwoJBgUEAwGwAQMEBQYJCgsMDv8PDgwLCgkGBQQDAZABAgMEBQYJCgsMDv8PDgwLCgkGBQQDAgGgAQMEBQYJCgsMDu8ODAsKCQYFBAMBsAECBAUWGQoLDQ7PDg0LChkWBQQCAcABAwQFBgkKCwwOzw4MCwoJBgUEAwHQAQMEBQYJCgsMDu8ODAsKCQYFBAMBwAEDBAUGCQoLDA7vDgwLCgkGBQQDAcABAwQFBgkKCwwO7w4MCwoJBgUEAwGwAQMEBQYJCgsMDv8PDgwLCgkGBQQDAgGAAQIDBAUGCQoLDA7/Dw4MCwoJBgUEAwIBoAEDBAUGCQoLDA7vDgwLCgkGBQQDAbABAgMEBRYJCgsMDs8ODAsKCRYFBAMCAcABAwQFBgkKCwwOzw4MCwoJBgUEAwHQAQMEBQYJCgsMDu8ODAsKCQYFBAMBwAEDBAUGCQoLDA7vDgwLCgkGBQQDAcABAwQFBgkKCwwO7w4MCwoJBgUEAwGgAQIDBAUGCQoLDA7/Dw4MCwoJFgUEAgGAAQIEBRYJCgsMDv8PDgwLCgkWBQQCAaABAwQFBgkKCwwO7w4MCwoJBgUEAwHAAQIDBAUGCQoLDA7PDgwLCgkGBQQDAgHQAQMEBQYJCgsMDs8ODAsKCQYFBAMCAcABAwQFBgkKCwwO7w4MCwoJBgUEAwHAAQMEBQYJCgsMDu8ODAsKCQYFBAMBwAEDBAUGCQoLDA7vDgwLCgkGBQQDAaABAgQFFgkKCwwO/w8ODQsKGQYFBAMBcAECAwQFBhkKCw0O/w8ODQsKGQYFBAMCAZABAwQFBgkKCwwO7w4MCwoJBgUEAwIBwAEDBAUGCQoLDA7PDgwLCgkGBQQDAdABAgMEBQYJCgsMDs8ODAsKCRYFBAIBwAEDBAUGCQoLDA7vDgwLCgkGBQQDAcABAwQFBgkKCwwO7w4MCwoJBgUEAwHAAQMEBQYJCgsMDu8ODAsKCQYFBAMBoAEDBAUGGQoLDQ7/Dw4NDAsKCQYFBAMBcAECBAUWCQoLDA0O/w8ODQwLCgkWBQQCAZABAwQFBgkKCwwO7w4MCwoJFgUEAgHAAQMEBQYJCgsMDs8ODAsKCQYFBAMB0AECBAUWCQoLDA7PDg0LChkGBQQDAcABAwQFBgkKCwwO7w4MCwoJBgUEAwHAAQMEBQYJCgsMDu8ODAsKCQYFBAMBwAEDBAUGCQoLDA7vDgwLCgkGBQQDAaABAwQFBgkKCwwNDv8fDgwLCgkGBQQDAXABAwQFBhkKCw0O/y8ODQsKGQYFBAMBgAECAwQFBgkKCwwO7w4NCwoZBgUEAwHAAQMEBQYJCgsMDs8ODAsKCQYFBAMB0AEDBAUGGQoLDQ7PDg0MCwoJBgUEAwHAAQMEBQYJCgsMDu8ODAsKCQYFBAMBwAEDBAUGCQoLDA7vDgwLCgkGBQQDAcABAwQFBgkKCwwO7w4MCwoJBgUEAwGgAQMEBQYJCgsMDv8vDgwLCgkGBQQDAXABAgQFFgkKCwwO/y8ODAsKCRYFBAIBgAECBAUWCQoLDA7vDg0MCwoJBgUEAwHAAQMEBQYJCgsMDs8ODAsKCQYFBAMB0AEDBAUGCQoLDA0O3w4MCwoJBgUEAwHAAQMEBQYJCgsMDu8ODAsKCQYFBAMBwAEDBAUGCQoLDA7vDgwLCgkGBQQDAcABAwQFBgkKCwwO7w4MCwoJBgUEAwGgAQMEBQYJCgsMDv8vDgwLCgkGBQQDAXABAwQFBhkKCw0O/y8ODQsKGQYFBAMBgAEDBAUGGQoLDQ7/DgwLCgkGBQQDAcABAwQFBgkKCwwOzw4MCwoJBgUEAwHQAQMEBQYJCgsMDu8ODAsKCQYFBAMBwAEDBAUGCQoLDA7vDgwLCgkGBQQDAgGwAQMEBQYJCgsMDu8ODAsKCQYFBAMBwAEDBAUGCQoLDA7vDgwLCgkGBQQDAaABAwQFBgkKCwwO/y8ODAsKCQYFBAMBcAEDBAUGGQoLDQ7/Lw4NCwoZBgUEAwGAAQMEBQYJCgsMDQ7/DgwLCgkGBQQDAcABAwQFBgkKCwwOzw4MCwoJBgUEAwHQAQMEBQYJCgsMDu8ODAsKCQYFBAMBsAECAwQFBgkKCwwO7w4MCwoJFgUEAgGwAQMEBQYJCgsMDu8ODAsKCQYFBAMBwAEDBAUGCQoLDA7vDgwLCgkGBQQDAaABAwQFBgkKCwwO/y8ODAsKCQYFBAMBcAECBAUWCQoLDA7/Lw4MCwoJFgUEAgGAAQMEBQYJCgsMDv8PDgwLCgkGBQQDAcABAwQFBgkKCwwOzw4MCwoJBgUEAwHQAQMEBQYJCgsMDu8ODAsKCQYFBAMBsAECBAUWCQoLDA7vDg0LChkGBQQDAbABAwQFBgkKCwwO7w4MCwoJBgUEAwHAAQMEBQYJCgsMDu8ODAsKCQYFBAMBoAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwFwAQMEBQYZCgsNDv8vDg0LChkGBQQDAYABAwQFBgkKCwwO/w8ODAsKCQYFBAMBwAEDBAUGCQoLDA7PDgwLCgkGBQQDAgHAAQMEBQYJCgsMDu8ODAsKCQYFBAMBsAEDBAUGGQoLDQ7vDg0MCwoJBgUEAwGwAQMEBQYJCgsMDu8ODAsKCQYFBAMBwAEDBAUGCQoLDA7vDgwLCgkGBQQDAaABAwQFBgkKCwwO/y8ODAsKCQYFBAMCAVABAgMEBRYJCgsMDv8vDg0MCwoJBgUEAwIBcAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGwAQIDBAUGCQoLDA7PDgwLCgkWBQQCAcABAwQFBgkKCwwO7w4MCwoJBgUEAwGwAQMEBQYJCgsMDQ7/DgwLCgkGBQQDAbABAwQFBgkKCwwO7w4MCwoJBgUEAwHAAQMEBQYJCgsMDu8ODAsKCQYFBAMBkAECAwQFBgkKCwwO/y8ODAsKCRYFBAIBUAECBAUWGQoLDQ7/Pw4MCwoJFgUEAgFwAQMEBQYJCgsMDQ7vDg0MCwoJBgUEAwGwAQIEBRYJCgsMDs8ODQsKGQYFBAMBwAEDBAUGCQoLDA7vDgwLCgkGBQQDAbABAwQFBgkKCwwO/w8ODAsKCQYFBAMCAaABAwQFBgkKCwwO7w4MCwoJBgUEAwGwAQIDBAUGCQoLDA7vDgwLCgkGBQQDAgGAAQIEBRYJCgsMDv8vDg0LChkGBQQDAVABAwQFBhkKCwwNDv8/Dg0LChkGBQQDAXABAwQFBhkKCw0O7w4NCwoZBgUEAwGwAQMEBQYZCgsNDs8ODQwLCgkGBQQDAcABAwQFBgkKCwwO7w4MCwoJBgUEAwGwAQMEBQYJCgsMDv8PDgwLCgkWBQQCAaABAwQFBgkKCwwO7w4MCwoJBgUEAwGwAQIEBRYJCgsMDu8ODAsKCRYFBAIBgAEDBAUGGQoLDQ7/Lw4NCwoZBgUEAwFQAQIEBRYJCgsMDv9PDgwLCgkWBQQCAXABAgQFFgkKCwwO7w4MCwoJFgUEAgGwAQMEBQYJCgsMDQ7fDgwLCgkGBQQDAcABAwQFBgkKCwwO7w4MCwoJBgUEAwGwAQMEBQYJCgsMDv8PDg0LChkGBQQDAaABAwQFBgkKCwwO7w4MCwoJBgUEAwGwAQMEBQYZCgsNDu8ODQsKGQYFBAMBgAECBAUWCQoLDA7/Lw4MCwoJFgUEAgFQAQIDBAUGCQoLDA7/Tw4MCwoJBgUEAwIBcAECBAUWCQoLDA7vDgwLCgkWBQQCAbABAwQFBgkKCwwO7w4MCwoJBgUEAwHAAQMEBQYJCgsMDu8ODAsKCQYFBAMBsAEDBAUGCQoLDA7/Dw4MCwoJFgUEAgGgAQMEBQYJCgsMDu8ODAsKCQYFBAMBsAECBAUWCQoLDA7vDgwLCgkWBQQCAYABAgMEBQYJCgsMDv8vDgwLCgkGBQQDAgFgAQMEBQYJCgsMDv9PDgwLCgkGBQQDAYABAwQFBhkKCw0O7w4NCwoZBgUEAwGwAQMEBQYJCgsMDu8ODAsKCQYFBAMBwAEDBAUGCQoLDA7vDgwLCgkGBQQDAbABAwQFBgkKCwwO/w8ODAsKCQYFBAMCAaABAwQFBgkKCwwO7w4MCwoJBgUEAwGwAQIDBAUGCQoLDA7vDgwLCgkGBQQDAgGAAQIDBAUGCQoLDA7/Lw4MCwoJFgUEAgFgAQMEBQYJCgsMDv9PDgwLCgkGBQQDAYABAwQFBgkKCwwNDu8ODQwLCgkGBQQDAbABAwQFBgkKCwwO7w4MCwoJBgUEAwHAAQMEBQYJCgsMDu8ODAsKCQYFBAMBsAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGwAQMEBQYJCgsMDu8ODAsKCQYFBAMBwAEDBAUGCQoLDA7vDgwLCgkGBQQDAZABAgQFFgkKCwwO/y8ODQsKGQYFBAMBYAEDBAUGCQoLDA7/Tw4MCwoJBgUEAwGAAQMEBQYJCgsMDv8PDgwLCgkGBQQDAbABAwQFBgkKCwwO7w4MCwoJBgUEAwHAAQMEBQYJCgsMDu8ODAsKCQYFBAMBsAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGwAQMEBQYJCgsMDu8ODAsKCQYFBAMBwAEDBAUGCQoLDA7vDgwLCgkGBQQDAZABAwQFBhkKCw0O/y8ODQwLCgkGBQQDAWABAwQFBgkKCwwO/08ODAsKCQYFBAMBgAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGwAQMEBQYJCgsMDQ7PDg0MCwoJBgUEAwHAAQMEBQYJCgsMDu8ODAsKCQYFBAMBoAECAwQFBgkKCwwO/w8ODAsKCQYFBAMCAaABAwQFBgkKCwwO7w4MCwoJBgUEAwHAAQMEBQYJCgsMDu8ODAsKCQYFBAMBkAEDBAUGCQoLDA0O/z8ODAsKCQYFBAMBYAEDBAUGCQoLDA7/Tw4MCwoJBgUEAwGAAQMEBQYJCgsMDQ7vDg0MCwoJBgUEAwGwAQMEBQYZCgsNDs8ODQsKGQYFBAMBwAEDBAUGCQoLDA7vDgwLCgkGBQQDAaABAgQFFgkKCwwO/w8ODAsKCRYFBAIBoAEDBAUGCQoLDA7vDgwLCgkGBQQDAcABAwQFBgkKCwwO7w4MCwoJBgUEAwGQAQMEBQYJCgsMDv9PDgwLCgkGBQQDAWABAwQFBgkKCwwO/08ODAsKCQYFBAMBgAEDBAUGGQoLDQ7vDg0LChkGBQQDAbABAgQFFgkKCwwerx4MCwoJFgUEAgHAAQMEBQYJCgsMDu8ODAsKCQYFBAMBoAEDBAUGGQoLDQ7/Dw4NCwoZBgUEAwGgAQMEBQYJCgsMDu8ODAsKCQYFBAMBwAEDBAUGCQoLDA7vDgwLCgkGBQQDAZABAwQFBgkKCwwO/08ODAsKCQYFBAMBYAEDBAUGCQoLDA7/Tw4MCwoJBgUEAwGAAQIEBRYJCgsMDu8ODAsKCRYFBAIBsAECAwQFBgkKCwwdPi8+HQwLCgkGBQQDAgHAAQMEBQYJCgsMDu8ODAsKCQYFBAMBoAECBAUWCQoLDA7/Dw4MCwoJFgUEAgGgAQMEBQYJCgsMDu8ODAsKCQYFBAMBwAEDBAUGCQoLDA7vDgwLCgkGBQQDAZABAwQFBgkKCwwO/08ODAsKCQYFBAMBYAEDBAUGCQoLDA7/Tw4MCwoJBgUEAwGAAQIDBAUGCQoLDA7vDg0LChkGBQQDAcABAwQFBhkKGywdLh0sGwoZBgUEAwHQAQMEBQYJCgsMDu8ODAsKCQYFBAMBoAECAwQFBgkKCwwO/w8ODAsKCQYFBAMCAaABAwQFBgkKCwwO7w4MCwoJBgUEAwHAAQMEBQYJCgsMDu8ODAsKCQYFBAMBkAEDBAUGCQoLDA7/Tw4MCwoJBgUEAwFgAQMEBQYJCgsMDv9PDgwLCgkGBQQDAZABAwQFBgkKCwwO7w4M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/w8ODAsKCQYFBAMBoAEDBAUGGQoLDQ7vDg0LChkGBQQDAXABAgQFFgkKCwwO/08ODAsKCRYFBAIBMAEDBAUGCQoLDA7/jw4MCwoJBgUEAwFAAQIEBRYJCgsMDv8vDg0LChkGBQQDAXABAwQFBgkKCwwO/y8ODAsKCQYFBAMCAYABAgQFFgkKCwwO7w4MCwoJFgUEAgGgAQMEBQYJCgsMDv8PDgwLCgkGBQQDAZABAgMEBQYJCgsMDv8PDgwLCgkGBQQDAgGQAQMEBQYJCgsMDQ7vDg0MCwoJBgUEAwFwAQIDBAUGCQoLDA7/Tw4MCwoJFgUEAgEwAQMEBQYJCgsMDv+PDgwLCgkGBQQDAUABAwQFBhkKCw0O/y8ODQwLCgkGBQQDAXABAwQFBgkKCwwO/y8ODAsKCRYFBAIBgAECAwQFBgkKCwwO7w4MCwoJBgUEAwIBoAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGQAQIEBRYJCgsMDv8PDgwLCgkWBQQCAZABAwQFBgkKCwwO/w8ODAsKCQYFBAMCAXABAwQFBgkKCwwO/08ODQsKGQYFBAMBMAEDBAUGCQoLDA7/jw4MCwoJBgUEAwFAAQMEBQYJCgsMDQ7/Pw4MCwoJBgUEAwFwAQMEBQYJCgsMDv8vDg0LChkGBQQDAZABAwQFBgkKCwwO7w4MCwoJBgUEAwGwAQMEBQYJCgsMDv8PDgwLCgkGBQQDAZABAwQFBhkKCw0O/w8ODQsKGQYFBAMBkAEDBAUGCQoLDA7/Dw4MCwoJFgUEAgFwAQMEBQYJCgsMDv9PDgwLCgkWBQQCATABAwQFBgkKCwwO/48ODAsKCQYFBAMBQAEDBAUGCQoLDA7/Tw4MCwoJBgUEAwFwAQMEBQYJCgsMDv8vDg0LChkGBQQDAZABAwQFBgkKCwwO7w4MCwoJBgUEAwGwAQMEBQYJCgsMDv8PDgwLCgkGBQQDAZABAwQFBhkKCw0O/w8ODQsKGQYFBAMBkAEDBAUGCQoLDA7/Dw4NCwoZBgUEAwFwAQMEBQYJCgsMDv9PDgwLCgkGBQQDAgEwAQMEBQYJCgsMDv+PDgwLCgkGBQQDAUABAwQFBgkKCwwO/08ODAsKCQYFBAMBcAEDBAUGCQoLDA7/Lw4MCwoJFgUEAgGQAQMEBQYJCgsMDu8ODAsKCQYFBAMBsAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGQAQIEBRYJCgsMDv8PDgwLCgkWBQQCAZABAwQFBgkKCwwO/w8ODAsKCRYFBAIBcAEDBAUGCQoLDA7/Tw4MCwoJBgUEAwFAAQMEBQYJCgsMDv+PDgwLCgkGBQQDAUABAwQFBgkKCwwO/08ODAsKCQYFBAMBcAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwIBkAEDBAUGCQoLDA7vDgwLCgkGBQQDAbABAwQFBgkKCwwO/w8ODAsKCQYFBAMBkAECAwQFBgkKCwwO/w8ODAsKCQYFBAMCAZABAwQFBgkKCwwO/w8ODAsKCQYFBAMCAXABAwQFBgkKCwwO/08ODAsKCQYFBAMBQAEDBAUGCQoLDA7/jw4MCwoJBgUEAwFAAQMEBQYJCgsMDv9PDgwLCgkGBQQDAXABAwQFBgkKCwwO/y8ODAsKCQYFBAMBoAEDBAUGCQoLDA7vDgwLCgkGBQQDAbABAwQFBgkKCwwO/w8ODAsKCQYFBAMBoAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGgAQMEBQYJCgsMDv8PDgwLCgkGBQQDAXABAgMEBQYJCgsMDv9PDgwLCgkGBQQDAgEwAQMEBQYJCgsMDv+PDgwLCgkGBQQDAUABAwQFBgkKCwwO/08ODAsKCQYFBAMBYAECAwQFBgkKCwwO/y8ODAsKCQYFBAMCAZABAwQFBgkKCwwO7w4MCwoJBgUEAwGwAQMEBQYJCgsMDv8PDgwLCgkGBQQDAaABAwQFBgkKCwwO/w8ODAsKCQYFBAMBoAEDBAUGCQoLDA0O7w4NDAsKCQYFBAMBcAECBAUWCQoLDA7/Tw4MCwoJFgUEAgEwAQMEBQYJCgsMDv+PDgwLCgkGBQQDAUABAwQFBgkKCwwO/08ODAsKCQYFBAMBYAECBAUWCQoLDA7/Lw4MCwoJFgUEAgGQAQMEBQYJCgsMDu8ODAsKCQYFBAMBsAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGgAQMEBQYJCgsMDv8PDgwLCgkGBQQDAaABAwQFBhkKCw0O7w4NCwoZBgUEAwFwAQMEBQYZCgsNDv9PDg0LChkGBQQDATABAwQFBgkKCwwNDv9vDg0MCwoJBgUEAwFAAQMEBQYJCgsMDv9PDgwLCgkGBQQDAWABAwQFBhkKCw0O/y8ODQsKGQYFBAMBkAEDBAUGCQoLDA7vDgwLCgkGBQQDAbABAwQFBgkKCwwO/w8ODAsKCQYFBAMBkAECAwQFBgkKCwwO/w8ODAsKCQYFBAMCAZABAgQFFgkKCwwO7w4MCwoJFgUEAgFwAQIEBRYJCgsMDv9PDg0LChkGBQQDATABAwQFBhkKCw0O/28ODQsKGQYFBAMBQAEDBAUGCQoLDA0O/y8ODQwLCgkGBQQDAWABAgQFFgkKCwwO/y8ODQsKGQYFBAMBkAEDBAUGCQoLDA7vDgwLCgkGBQQDAaABAgMEBQYJCgsMDv8PDgwLCgkGBQQDAgFwAQIDBAUWCQoLDA7/Dw4MCwoJFgUEAwIBgAEDBAUGGQoLDQ7vDg0LChkGBQQDAXABAgMEBQYJCgsMDv9PDgwLCgkWBQQCATABAgQFFgkKCwwO/28ODAsKCRYFBAIBQAEDBAUGGQoLDA0O/x8ODQsKGQYFBAMBYAECAwQFBgkKCwwO/y8ODAsKCRYFBAIBgAECAwQFBgkKCwwO7w4MCwoJBgUEAwIBkAECBAUWCQoLDA7/Dw4MCwoJFgUEAgFwAQIEBRYZCgsNDv8PDg0LChkWBQQCAYABAgQFFgkKCwwO7w4MCwoJFgUEAgGAAQMEBQYJCgsMDv9PDgwLCgkGBQQDAgEwAQIDBAUGCQoLDA7/bw4MCwoJBgUEAwIBQAECBAUWGQoLDQ7/Dw4NDAsKCRYFBAIBcAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwIBcAECAwQFFgkKCwwO7w4MCwoJFgUEAwIBgAEDBAUGGQoLDA0O7w4NDAsKGQYFBAMBcAEDBAUGGRoLDA0O7w4NDAsaGQYFBAMBgAECAwQFBgkKCwwO7w4MCwoJBgUEAwIBgAEDBAUGCQoLDA7/Tw4MCwoJBgUEAwFQAQMEBQYJCgsMDv9vDgwLCgkGBQQDAVABAgMEBRYJCgsMDv8PDg0LChkGBQQDAgFwAQMEBQYJCgsMDv8vDgwLCgkGBQQDAYABAgQFFhkKCw0O7w4NCwoZFgUEAgGAAQMEBQYpCgsNDu8ODQsKKQYFBAMBcAECBAUWKQoLDQ7vDg0LCikWBQQCAZABAwQFBgkKCwwO7w4MCwoJBgUEAwGQAQMEBQYJCgsMDv9PDgwLCgkGBQQDAVABAwQFBgkKCwwO/28ODAsKCQYFBAMBYAECAwQFBgkKCwwO/w8ODAsKCRYFBAIBgAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwGAAQMEBQYZCgsMDQ7vDg0MCwoZBgUEAwGAAQIEBSYJCgsMDu8ODAsKCSYFBAIBcAECAwQFJgkKCwwO7w4MCwoJJgUEAwIBkAEDBAUGCQoLDA7vDgwLCgkGBQQDAZABAwQFBgkKCwwO/08ODAsKCQYFBAMBUAEDBAUGCQoLDA7/bw4MCwoJBgUEAwFwAQMEBQYJCgsMDv8PDgwLCgkGBQQDAgGAAQMEBQYJCgsMDv8vDgwLCgkGBQQDAYABAwQFBgkaCwwNDu8ODQwLChkGBQQDAYABAgMEFQYJCgsMDu8ODAsKCQYVBAMCAYABAgMEFQYJCgsMDu8ODAsKCQYVBAMCAaABAwQFBgkKCwwO7w4MCwoJBgUEAwGQAQMEBQYJCgsMDv9PDgwLCgkGBQQDAVABAwQFBgkKCwwO/28ODAsKCQYFBAMBcAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGQAQMEBQYJCgsMDv8vDgwLCgkGBQQDAYABAwQFBikKCw0O7w4NCwoZFgUEAgGQAQIDBAUGCQoLDA7vDgwLCgkGBQQDAgGgAQIDBAUGCQoLDA7vDgwLCgkGBQQDAgGwAQMEBQYJCgsMDu8ODAsKCQYFBAMBkAEDBAUGCQoLDA7/Tw4MCwoJBgUEAwFQAQMEBQYJCgsMDv9vDgwLCgkGBQQDAXABAwQFBgkKCwwO/w8ODAsKCQYFBAMBkAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwGAAQIEBSYJCgsMDu8ODAsKCRYFBAMCAaABAwQFBgkKCwwO7w4MCwoJBgUEAwHAAQMEBQYJCgsMDu8ODAsKCQYFBAMBwAEDBAUGCQoLDA0Ozw4NDAsKCQYFBAMBkAEDBAUGCQoLDA7/Tw4MCwoJBgUEAwFQAQMEBQYJCgsMDv9vDgwLCgkGBQQDAXABAwQFBgkKCwwO/w8ODAsKCQYFBAMBkAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwGAAQIDBBUGCQoLDA7vDgwLCgkGBQQDAgGwAQMEBQYJCgsMDu8ODAsKCQYFBAMBwAEDBAUGCQoLDA7vDgwLCgkGBQQDAcABAwQFBhkKCw0Ozw4NCwoZBgUEAwGQAQMEBQYJCgsMDv9PDgwLCgkGBQQDAVABAwQFBgkKCwwO/28ODAsKCQYFBAMBcAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGQAQMEBQYJCgsMDv8vDgwLCgkGBQQDAZABAgMEBQYJCgsMDu8ODAsKCQYFBAMBwAEDBAUGCQoLDA7vDgwLCgkGBQQDAcABAwQFBgkKCwwO7w4MCwoJBgUEAwHAAQIEBRYJCgsMDs8ODAsKCRYFBAIBkAEDBAUGCQoLDA7/Tw4MCwoJBgUEAwFQAQMEBQYJCgsMDv9vDgwLCgkGBQQDAXABAwQFBgkKCwwO/w8ODAsKCQYFBAMBkAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwGgAQMEBQYJCgsMDu8ODAsKCQYFBAMBwAEDBAUGCQoLDA7vDgwLCgkGBQQDAcABAwQFBgkKCwwO7w4MCwoJBgUEAwHAAQIDBAUGCQoLDA7PDgwLCgkGBQQDAgGQAQMEBQYJCgsMDv9PDgwLCgkGBQQDAVABAwQFBgkKCwwO/28ODAsKCQYFBAMBYAECAwQFBgkKCwwO/w8ODAsKCQYFBAMCAYABAwQFBgkKCwwO/y8ODAsKCQYFBAMBoAEDBAUGCQoLDA7vDgwLCgkGBQQDAcABAwQFBgkKCwwO7w4MCwoJBgUEAwHAAQMEBQYJCgsMDu8ODAsKCQYFBAMB0AEDBAUGCQoLDA7PDgwLCgkGBQQDAaABAwQFBgkKCwwO/08ODAsKCQYFBAMBUAEDBAUGCQoLDA7/bw4MCwoJBgUEAwFgAQIEBRYJCgsMDv8PDgwLCgkWBQQCAYABAwQFBgkKCwwO/y8ODAsKCQYFBAMBoAEDBAUGCQoLDA7vDgwLCgkGBQQDAcABAwQFBgkKCwwO7w4MCwoJBgUEAwHAAQMEBQYJCgsMDu8ODAsKCQYFBAMCAcABAwQFBgkKCwwOzw4MCwoJBgUEAwIBkAEDBAUGCQoLDA7/Tw4MCwoJBgUEAwFQAQMEBQYJCgsMDv9vDgwLCgkGBQQDAWABAwQFBhkKCw0O/w8ODQsKGQYFBAMBgAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwGgAQMEBQYJCgsMDu8ODAsKCQYFBAMBwAEDBAUGCQoLDA7vDgwLCgkGBQQDAbABAgMEBQYJCgsMDu8ODAsKCRYFBAIBsAECAwQFBgkKCwwOzw4MCwoJFgUEAgGQAQMEBQYJCgsMDv9PDgwLCgkGBQQDAVABAwQFBgkKCwwO/28ODAsKCQYFBAMBYAEDBAUGCQoLDA0O/w8ODQwLCgkGBQQDAYABAwQFBgkKCwwO/y8ODAsKCQYFBAMBoAEDBAUGCQoLDA7vDgwLCgkGBQQDAcABAwQFBgkKCwwO7w4MCwoJBgUEAwGwAQIEBRYJCgsMDu8ODQsKGQYFBAMBsAECBAUWCQoLDA7PDg0LChkGBQQDAZABAwQFBgkKCwwO/08ODAsKCQYFBAMBUAEDBAUGCQoLDA7/bw4MCwoJBgUEAwFgAQMEBQYJCgsMDv8vDgwLCgkGBQQDAYABAwQFBgkKCwwO/y8ODAsKCQYFBAMBkAECAwQFBgkKCwwO7w4MCwoJBgUEAwIBsAEDBAUGCQoLDA7vDgwLCgkGBQQDAbABAwQFBhkKCw0O7w4NDAsKCQYFBAMBsAEDBAUGGQoLDQ7PDg0MCwoJBgUEAwGQAQMEBQYJCgsMDv9PDgwLCgkGBQQDAVABAwQFBgkKCwwO/28ODAsKCQYFBAMBYAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwGAAQMEBQYJCgsMDv8vDgwLCgkGBQQDAZABAgQFFgkKCwwO7w4MCwoJFgUEAgGwAQMEBQYJCgsMDu8ODAsKCQYFBAMBsAEDBAUGCQoLDA0O/w4MCwoJBgUEAwGwAQMEBQYJCgsMDQ7fDgwLCgkGBQQDAZABAwQFBgkKCwwO/08ODAsKCQYFBAMBUAEDBAUGCQoLDA7/bw4MCwoJBgUEAwFgAQMEBQYJCgsMDv8vDgwLCgkGBQQDAYABAwQFBgkKCwwO/y8ODAsKCQYFBAMBkAEDBAUGGQoLDQ7vDg0LChkGBQQDAbABAwQFBgkKCwwO7w4MCwoJBgUEAwGwAQMEBQYJCgsMDv8PDgwLCgkGBQQDAbABAwQFBgkKCwwO7w4MCwoJBgUEAwGQAQMEBQYJCgsMDv9PDgwLCgkGBQQDAVABAwQFBgkKCwwO/28ODAsKCQYFBAMCAVABAwQFBgkKCwwO/y8ODAsKCQYFBAMBgAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwGQAQMEBQYJCgsMDQ7vDg0MCwoJBgUEAwGwAQMEBQYJCgsMDu8ODAsKCQYFBAMBsAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGwAQMEBQYJCgsMDu8ODAsKCQYFBAMBgAECAwQFBgkKCwwO/08ODAsKCQYFBAMCAUABAwQFBgkKCwwO/28ODAsKCRYFBAIBQAECAwQFBgkKCwwO/y8ODAsKCQYFBAMCAXABAwQFBgkKCwwO/y8ODAsKCQYFBAMBkAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGwAQMEBQYJCgsMDu8ODAsKCQYFBAMCAaABAwQFBgkKCwwO/w8ODAsKCQYFBAMCAaABAwQFBgkKCwwO7w4MCwoJBgUEAwIBcAECBAUWCQoLDA7/Tw4MCwoJFgUEAgFAAQMEBQYJCgsMDv9vDg0LChkGBQQDAUABAgQFFgkKCwwO/y8ODAsKCRYFBAIBcAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwGQAQMEBQYJCgsMDv8PDgwLCgkGBQQDAaABAgMEBQYJCgsMDu8ODAsKCRYFBAIBkAECAwQFBgkKCwwO/w8ODAsKCRYFBAIBkAECAwQFBgkKCwwO7w4MCwoJFgUEAgFwAQMEBQYZCgsNDv9PDg0LChkGBQQDAUABAwQFBgkKCwwO/28ODAsKCRYFBAIBQAEDBAUGGQoLDQ7/Lw4NCwoZBgUEAwFgAQIDBAUGCQoLDA7/Lw4MCwoJBgUEAwIBgAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGgAQIEBRYJCgsMDu8ODQsKGQYFBAMBkAECBAUWCQoLDA7/Dw4NCwoZBgUEAwGQAQIEBRYJCgsMDu8ODQsKGQYFBAMBcAECBAUWCQoLDA7/Tw4MCwoJFgUEAgFAAQMEBQYJCgsMDv9vDgwLCgkGBQQDAgFAAQIEBRYJCgsMDv8vDgwLCgkWBQQCAVABAgMEBRYJCgsMDv8vDgwLCgkWBQQDAgFwAQMEBQYJCgsMDv8PDgwLCgkGBQQDAaABAwQFBhkKCw0O7w4NDAsKCQYFBAMBgAECAwQFBhkKCw0O/w8ODQwLCgkGBQQDAgGAAQMEBQYZCgsNDu8ODQwLCgkGBQQDAXABAgMEBQYJCgsMDv9PDgwLCgkGBQQDAgEwAQIDBAUGCQoLDA7/bw4MCwoJBgUEAwIBQAEDBAUGGQoLDQ7/Lw4NCwoZBgUEAwFQAQIEBRYZCgsNDv8vDg0LChkWBQQCAXABAwQFBgkKCwwO/w8ODAsKCQYFBAMBoAEDBAUGCQoLDA0O/w4MCwoJBgUEAwGAAQIEBRYJCgsMDQ7/Hw4MCwoJFgUEAgGAAQMEBQYJCgsMDQ7/DgwLCgkGBQQDAXABAgQFFgkKCwwO/08ODAsKCRYFBAIBMAECBAUWCQoLDA7/bw4MCwoJFgUEAgFAAQMEBQYJCgsMDQ7/Lw4NDAsKCQYFBAMBUAEDBAUGKQoLDQ7/Lw4NCwopBgUEAwFwAQMEBQYJCgsMDv8PDgwLCgkGBQQDAaABAwQFBgkKCwwO/w8ODAsKCQYFBAMBgAEDBAUGGQoLDA0O/w8ODQwLChkGBQQDAYABAwQFBgkKCwwO/w8ODAsKCQYFBAMBcAEDBAUGGQoLDQ7/Tw4NCwoZBgUEAwEwAQMEBQYZCgsNDv9vDg0LChkGBQQDAUABAwQFBgkKCwwO/08ODAsKCQYFBAMBUAECBAUmCQoLDA7/Lw4MCwoJJgUEAgFwAQMEBQYJCgsMDv8PDgwLCgkGBQQDAaABAwQFBgkKCwwO/w8ODAsKCQYFBAMBgAEDBAUGKQoLDQ7/Dw4NCwopBgUEAwGAAQMEBQYJCgsMDv8PDgwLCgkGBQQDAXABAwQFBgkKCwwNDv9PDg0MCwoJBgUEAwEwAQMEBQYJCgsMDQ7/bw4NDAsKCQYFBAMBQAEDBAUGCQoLDA7/Tw4MCwoJBgUEAwFQAQIDBBUGCQoLDA7/Lw4MCwoJBhUEAwIBcAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGgAQMEBQYJCgsMDv8PDgwLCgkGBQQDAYABAgQFJgkKCwwO/w8ODAsKCSYFBAIBgAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwFwAQMEBQYZCgsNDv9fDgwLCgkGBQQDATABAwQFBgkKCwwO/48ODAsKCQYFBAMBQAEDBAUGCQoLDA7/Tw4MCwoJBgUEAwFgAQIDBAUGCQoLDA7/Lw4MCwoJBgUEAwIBgAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGgAQMEBQYJCgsMDv8PDgwLCgkGBQQDAYABAgMEBQYZCgsNDv8PDg0LChkGBQQDAgGAAQMEBQYJCgsMDv8PDgwLCgkGBQQDAXABAgQFFgkKCwwO/18ODAsKCQYFBAMBMAEDBAUGCQoLDA7/jw4MCwoJBgUEAwFAAQMEBQYJCgsMDv9PDgwLCgkGBQQDAXABAwQFBgkKCwwO/y8ODAsKCRYFBAIBgAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGgAQMEBQYJCgsMDv8PDgwLCgkGBQQDAZABAwQFBgkKCwwNDv8PDg0MCwoJBgUEAwGQAQMEBQYJCgsMDv8PDgwLCgkGBQQDAXABAwQFBhkKCw0O/18ODAsKCQYFBAMBMAEDBAUGCQoLDA7/jw4MCwoJBgUEAwFAAQMEBQYJCgsMDv9PDgwLCgkGBQQDAXABAwQFBgkKCwwO/y8ODQsKGQYFBAMBgAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGgAQMEBQYJCgsMDv8PDgwLCgkGBQQDAZABAwQFBgkKCwwO/y8ODAsKCQYFBAMBkAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwFwAQMEBQYJCgsMDQ7/Xw4MCwoJBgUEAwEwAQMEBQYJCgsMDv+PDgwLCgkGBQQDAUABAwQFBgkKCwwO/08ODAsKCQYFBAMBcAEDBAUGCQoLDA7/Lw4MCwoJFgUEAgGAAQMEBQYJCgsMDv8PDgwLCgkGBQQDAaABAwQFBgkKCwwO/w8ODAsKCQYFBAMBkAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwGQAQMEBQYJCgsMDv8PDgwLCgkGBQQDAXABAwQFBgkKCwwO/28ODAsKCQYFBAMBMAEDBAUGCQoLDA7/jw4MCwoJBgUEAwFAAQMEBQYJCgsMDv9PDgwLCgkGBQQDAXABAwQFBgkKCwwO/y8ODAsKCQYFBAMCAYABAwQFBgkKCwwO/w8ODAsKCQYFBAMBoAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGQAQMEBQYJCgsMDv8vDgwLCgkGBQQDAZABAwQFBgkKCwwO/w8ODAsKCQYFBAMBcAEDBAUGCQoLDA7/bw4MCwoJBgUEAwEwAQMEBQYJCgsMDv+PDgwLCgkGBQQDAUABAwQFBgkKCwwO/08ODAsKCQYFBAMBYAECAwQFBgkKCwwO/y8ODAsKCQYFBAMCAYABAwQFBgkKCwwO/w8ODAsKCQYFBAMBoAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGQAQMEBQYJCgsMDQ7/Dw4NDAsKCQYFBAMBkAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwFwAQMEBQYJCgsMDv9vDgwLCgkGBQQDATABAwQFBgkKCwwO/48ODAsKCQYFBAMBQAEDBAUGCQoLDA7/Tw4MCwoJBgUEAwFgAQIEBRYJCgsMDv8vDgwLCgkWBQQCAYABAwQFBgkKCwwO/w8ODAsKCQYFBAMBoAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGQAQMEBQYZCgsNDv8PDg0LChkGBQQDAZABAwQFBgkKCwwO/w8ODAsKCQYFBAMBcAEDBAUGCQoLDA0O/08ODQwLCgkGBQQDATABAwQFBgkKCwwO/48ODAsKCQYFBAMBQAEDBAUGCQoLDA0O/y8ODQwLCgkGBQQDAWABAwQFBhkKCw0O/y8ODQsKGQYFBAMBgAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGgAQMEBQYJCgsMDv8PDgwLCgkGBQQDAZABAgQFFgkKCwwO/w8ODAsKCRYFBAIBkAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwFwAQMEBQYJGgsMDQ7/Lw4NDAsaCQYFBAMBMAEDBAUGCQoLDA7/jw4MCwoJBgUEAwFAAQMEBQYZCgsMDU6PTg0MCwoZBgUEAwFgAQIEBRYJCgsMDv8vDgwLCgkWBQQCAYABAwQFBgkKCwwO/w8ODAsKCQYFBAMBoAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGQAQIDBAUGCQoLDA7/Dw4MCwoJBgUEAwIBkAEDBAUGCQoLDA0O7w4NDAsKCQYFBAMBcAEDBAUGKQoLDQ7/Lw4NCwopBgUEAwEwAQMEBQYJCgsMDQ7/bw4NDAsKCQYFBAMBQAECBAUWGQoLPB2OHTwLChkWBQQCAWABAgMEBQYJCgsMDv8vDgwLCgkGBQQDAgGAAQMEBQYJCgsMfi9+DAsKCQYFBAMBoAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGQAQIDBAUGCQoLDA7/Dw4MCwoJBgUEAwIBkAEDBAUGGQoLDS6vLg0LChkGBQQDAXABAgQFJgkKCwwO/y8ODAsKCSYFBAIBMAEDBAUGCRoLDA0O/08ODQwLGgkGBQQDAUABAgMEBRYZCkusSwoZFgUEAwIBcAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwGQAQMEBQYJCgscDTwdLh08DRwLCgkGBQQDAaABAwQFBgkKCwwNDu8ODQwLCgkGBQQDAZABAgQFFgkKCwwO/w8ODAsKCRYFBAIBkAECBAUWCQoLHB1OD04dHAsKCRYFBAIBcAECAwQVBgkKCwwNDv8PDg0MCwoJBhUEAwIBMAEDBAUGKQoLDQ7/Tw4NCwopBgUEAwFQAQIDBAUWGUqrShkWBQQDAgGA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DA7/Dw4MCwoJBgUEAwIBkAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGwAQIEBRYJCgsMDs8ODAsKCRYFBAIB8PDw8PDw8PDw8PDw8PDwsAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGgAQMEBQYJCgsMDv8PDgwLCgkGBQQDAbABAgMEBQYJCgsMDs8ODAsKCQYFBAMCAfDw8PDw8PDw8PDw8PDw8LABAwQFBgkKCwwO/w8ODAsKCQYFBAMBoAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGwAQIEBRYJCgsMDs8ODAsKCQYFBAMCAfDw8PDw8PDw8PDw8PDw8LABAwQFBgkKCwwO/w8ODAsKCQYFBAMBoAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGwAQMEBQYZCgsNDs8ODAsKCRYFBAIB8PDw8PDw8PDw8PDw8PDwsAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGgAQMEBQYJCgsMDv8PDgwLCgkGBQQDAbABAgQFFgkKCwwOzw4NCwoZBgUEAwHw8PDw8PDw8PDw8PDw8PCwAQMEBQYJCgsMDv8PDgwLCgkGBQQDAaABAwQFBgkKCwwO/w8ODAsKCQYFBAMBsAECAwQFBgkKCwwOzw4NDAsKCQYFBAMB8PDw8PDw8PDw8PDw8PDwsAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGgAQMEBQYJCgsMDv8PDgwLCgkGBQQDAcABAwQFBgkKCwwNDq8ODQwLChkGBQQDAfDw8PDw8PDw8PDw8PDw8LABAwQFBgkKCwwO/w8ODAsKCQYFBAMBoAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwHAAQMEBQYZCgsNDq8ODQsKGRYFBAIB8PDw8PDw8PDw8PDw8PDwsAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGgAQMEBQYJCgsMDv8PDgwLCgkGBQQDAcABAgQFFgkKCwwOrw4MCwoJFgUEAwIB8PDw8PDw8PDw8PDw8PDwsAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGgAQMEBQYJCgsMDv8PDgwLCgkGBQQDAcABAgMEBQYJCgsMDq8ODAsKCQYFBAMCAfDw8PDw8PDw8PDw8PDw8MABAwQFBgkKCwwO/w8ODAsKCQYFBAMBoAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwHQAQMEBQYJCgsMDq8ODAsKCQYFBAMB8PDw8PDw8PDw8PDw8PDwwAECAwQFBgkKCwwO/w8ODAsKCQYFBAMCAZABAwQFBgkKCwwO/w8ODAsKCQYFBAMB0AEDBAUGCQoLDA6vDgwLCgkGBQQDAfDw8PDw8PDw8PDw8PDw8MABAgQFFgkKCwwO/w8ODAsKCRYFBAIBkAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwHQAQMEBQYJCgsMDq8ODAsKCQYFBAMB8PDw8PDw8PDw8PDw8PDwwAEDBAUGGQoLDQ7/Dw4NCwoZBgUEAwGQAQMEBQYJCgsMDv8PDgwLCgkGBQQDAdABAwQFBgkKCwwOrw4MCwoJBgUEAwHw8PDw8PDw8PDw8PDw8PDAAQIEBRYJCgsMDv8PDgwLCgkWBQQCAZABAwQFBgkKCwwO/w8ODAsKCQYFBAMBwAECAwQFBgkKCwwOrw4MCwoJBgUEAwHw8PDw8PDw8PDw8PDw8PDAAQMEBQYZCgsNDv8PDg0LChkGBQQDAZABAwQFBgkKCwwO/w8ODAsKCQYFBAMBwAECBAUWCQoLDA6vDgwLCgkGBQQDAfDw8PDw8PDw8PDw8PDw8MABAgQFFgkKCwwO/w8ODAsKCRYFBAIBkAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwHAAQMEBQYZCgsNDq8ODAsKCQYFBAMCAfDw8PDw8PDw8PDw8PDw8LABAgMEBQYJCgsMDv8PDgwLCgkGBQQDAgGQAQMEBQYJCgsMDv8PDgwLCgkGBQQDAcABAgQFFgkKCwwOrw4MCwoJFgUEAgHw8PDw8PDw8PDw8PDw8PDAAQMEBQYJCgsMDv8PDgwLCgkGBQQDAaABAwQFBgkKCwwO/w8ODAsKCQYFBAMBwAEDBAUGGQoLDQ6vDg0LChkGBQQDAfDw8PDw8PDw8PDw8PDw8MABAwQFBgkKCwwO/w8ODAsKCQYFBAMBoAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwHAAQMEBQYJCgsMDQ6vDg0MCwoJBgUEAwHw8PDw8PDw8PDw8PDw8PDAAQMEBQYJCgsMDv8PDgwLCgkGBQQDAaABAwQFBgkKCwwO/w8ODAsKCQYFBAMBwAEDBAUGCQoLDA7PDgwLCgkGBQQDAfDw8PDw8PDw8PDw8PDw8MABAwQFBgkKCwwO/w8ODAsKCQYFBAMBoAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwHAAQMEBQYJCgsMDs8ODAsKCQYFBAMB8PDw8PDw8PDw8PDw8PDwwAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGQAQIDBAUGCQoLDA7/Dw4MCwoJBgUEAwIBsAEDBAUGCQoLDA7PDgwLCgkGBQQDAfDw8PDw8PDw8PDw8PDw8MABAwQFBgkKCwwO/w8ODAsKCQYFBAMBkAECBAUWCQoLDA7/Dw4MCwoJFgUEAgGgAQIDBAUGCQoLDA7PDgwLCgkGBQQDAgHw8PDw8PDw8PDw8PDw8PCgAQIDBAUGCQoLDA7/Dw4MCwoJBgUEAwIBgAEDBAUGGQoLDQ7/Dw4NCwoZBgUEAwGgAQIEBRYJCgsMDs8ODAsKCRYFBAIB8PDw8PDw8PDw8PDw8PDwoAECBAUWCQoLDA7/Dw4MCwoJFgUEAgGAAQIEBRYJCgsMDv8PDgwLCgkWBQQCAaABAwQFBhkKCw0Ozw4NCwoZBgUEAwHw8PDw8PDw8PDw8PDw8PCgAQMEBQYZCgsNDv8PDg0LChkGBQQDAYABAgMEBQYJCgsMDv8PDgwLCgkGBQQDAgGgAQIEBRYJCgsMDs8ODAsKCRYFBAIB8PDw8PDw8PDw8PDw8PDwoAECBAUWCQoLDA7/Dw4MCwoJFgUEAgGQAQMEBQYJCgsMDv8PDgwLCgkGBQQDAbABAgQFFgkKCwwOzw4NCwoZBgUEAwHw8PDw8PDw8PDw8PDw8PCgAQIEBRYJCgsMDv8PDgwLCgkWBQQCAYABAgMEBQYJCgsMDv8PDgwLCgkGBQQDAgGgAQMEBQYZCgsNDs8ODAsKCRYFBAIB8PDw8PDw8PDw8PDw8PDwoAEDBAUGGQoLDQ7/Dw4NCwoZBgUEAwGAAQIEBRYJCgsMDv8PDgwLCgkWBQQCAaABAwQFBhkKCw0Ozw4MCwoJFgUEAgHw8PDw8PDw8PDw8PDw8PCgAQMEBQYZCgsNDv8PDg0MCwoJBgUEAwGAAQMEBQYZCgsNDv8PDg0LChkGBQQDAaABAgQFFgkKCwwOzw4NCwoZBgUEAwHw8PDw8PDw8PDw8PDw8PCgAQIEBRYJCgsMDv8PDg0LChkGBQQDAYABAgQFFgkKCwwO/w8ODAsKCRYFBAIBoAEDBAUGGQoLDQ7PDg0MCwoJBgUEAwHw8PDw8PDw8PDw8PDw8PCgAQIDBAUGCQoLDA7/Dw4MCwoJFgUEAgGAAQMEBQYZCgsNDv8PDg0LChkGBQQDAaABAgQFFgkKCwwOzw4NCwoZBgUEAwHw8PDw8PDw8PDw8PDw8PCgAQIEBRYJCgsMDv8PDgwLCgkWBQQCAYABAwQFBgkKCwwNDv8PDg0MCwoJBgUEAwGgAQIDBAUGCQoLDA7PDgwLCgkWBQQCAfDw8PDw8PDw8PDw8PDw8KABAwQFBhkKCw0O/w8ODQsKGQYFBAMBgAEDBAUGGQoLDQ7/Dw4NCwoZBgUEAwGwAQMEBQYJCgsMDs8ODAsKCQYFBAMCAfDw8PDw8PDw8PDw8PDw8KABAgQFFgkKCwwO/w8ODQsKGQYFBAMBgAECBAUWCQoLDA7/Dw4MCwoJFgUEAgGwAQMEBQYJCgsMDs8ODAsKCQYFBAMB8PDw8PDw8PDw8PDw8PDwsAEDBAUGGQoLDQ7/Dw4MCwoJFgUEAgGAAQIDBAUGCQoLDA7/Dw4MCwoJBgUEAwIBsAEDBAUGCQoLDA7PDgwLCgkGBQQDAfDw8PDw8PDw8PDw8PDw8LABAwQFBhkKCw0O/w8ODQsKGQYFBAMBkAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwHAAQMEBQYJCgsMDs8ODAsKCQYFBAMB8PDw8PDw8PDw8PDw8PDwsAECBAUWCQoLDA7/Dw4MCwoJFgUEAgGQAQMEBQYJCgsMDv8PDgwLCgkGBQQDAcABAwQFBgkKCwwOzw4MCwoJBgUEAwIB8PDw8PDw8PDw8PDw8PDwoAECAwQFBgkKCwwO/w8ODAsKCQYFBAMCAZABAwQFBgkKCwwO/w8ODAsKCQYFBAMBwAEDBAUGCQoLDA7PDgwLCgkWBQQCAfDw8PDw8PDw8PDw8PDw8LABAwQFBgkKCwwO/w8ODAsKCQYFBAMBoAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwHAAQMEBQYJCgsMDs8ODQsKGQYFBAMB8PDw8PDw8PDw8PDw8PDwsAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGgAQMEBQYJCgsMDv8PDgwLCgkGBQQDAcABAwQFBgkKCwwOzw4MCwoJFgUEAgHw8PDw8PDw8PDw8PDw8PCwAQMEBQYJCgsMDv8PDgwLCgkGBQQDAgGQAQMEBQYJCgsMDv8PDgwLCgkGBQQDAcABAwQFBgkKCwwOzw4MCwoJFgUEAgHw8PDw8PDw8PDw8PDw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DA7PDgwLCgkGBQQDEgGAAQIEBUYJCgsMDs8ODAsKCUYFBAIBsAECBAU2BQQTEgEAARITBAU2BQQCAfAAAQMEBQYJCgsMDq8ODAsKCQYFBAMB4BEDBAUGCQoLDA7PDgwLCgkGBQQDEcABAwQFBhkKCw0Ozw4NCwoZBgUEAwGwAQMEBQYJCgsMDv8PDgwLCgkGBQQDAeABAwQFBgkKCwwOjw4MCwoJBgUEAwHwEQMEBQYJCgsMDs8ODAsKCQYFBAMRkAECAwQ1BgkKCwwOzw4MCwoJBjUEAwIBsAECAwQ1RAMCAQIDRDUEAwIB8AABAwQFBgkKCwwOrw4MCwoJBgUEAwHwAQMEBQYJCgsMDs8ODAsKCQYFBAMB0AEDBAUGCQoLDA0Ozw4NDAsKCQYFBAMBsAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwHgAQMEBQYJCgsMDo8ODAsKCQYFBAMB8AABAwQFBgkKCwwOzw4MCwoJBgUEAwGwAQIDJAUGCQoLDA7PDgwLCgkGBSQDAgHQAQIDNEUEAwIDBEU0AwIB8BABAwQFBgkKCwwOrw4MCwoJBgUEAwHwAQMEBQYJCgsMDs8ODAsKCQYFBAMB0AEDBAUGCQoLDA7vDgwLCgkGBQQDAbABAwQFBgkKCwwO/w8ODAsKCQYFBAMB4AEDBAUGCQoLDA6PDgwLCgkGBQQDAfAAAQMEBQYJCgsMDs8ODAsKCQYFBAMBwAESAwQFBgkKCwwOzw4MCwoJBgUEAxIB8AESAwQFRgUEAwQFRgUEAxIB8CABAwQFBgkKCwwOrw4MCwoJBgUEAwHwAQMEBQYJCgsMDs8ODAsKCQYFBAMB0AEDBAUGCQoLDA7vDgwLCgkGBQQDAbABAwQFBgkKCwwO/w8ODAsKCQYFBAMB0AECAwQFBgkKCwwOjw4MCwoJBgUEAwIB8AEDBAUGCQoLDA7PDgwLCgkGBQQDAdABAgMEBQYJCgsMDs8ODAsKCQYFBAMCAfAQAQIEBRYpFgUEBRYpFgUEAgHwMAEDBAUGCQoLDA6vDgwLCgkGBQQDAfABAwQFBgkKCwwOzw4MCwoJBgUEAwHQAQMEBQYJCgsMDu8ODAsKCQYFBAMBsAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwHQAQIEBRYJCgsMDo8ODAsKCRYFBAIB8AEDBAUGCQoLDA7PDgwLCgkGBQQDAdABAgQFFgkKCwwOzw4MCwoJFgUEAgHwAAECAwQFBhkKGQYFBAUGGQoZBgUEAwIB8CABAwQFBgkKCwwOrw4MCwoJBgUEAwHwAQMEBQYJCgsMDs8ODAsKCQYFBAMB0AEDBAUGCQoLDA7vDgwLCgkGBQQDAbABAwQFBgkKCwwO/w8ODAsKCQYFBAMB0AEDBAUGGQoLDQ6PDg0LChkGBQQDAfABAwQFBgkKCwwOzw4MCwoJBgUEAwHQAQMEBQYZCgsNDs8ODQsKGQYFBAMB8AABAgQFFgkKCwoJFgUWCQoLCgkWBQQCAfAgAQMEBQYJCgsMDq8ODAsKCQYFBAMB8AEDBAUGCQoLDA7PDgwLCgkGBQQDAgHAAQMEBQYJCgsMDu8ODAsKCQYFBAMBsAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwHQAQMEBQYJCgsMDQ6PDg0MCwoJBgUEAwHwAQMEBQYJCgsMDs8ODAsKCQYFBAMB0AEDBAUGCQoLDA0Ozw4NDAsKCQYFBAMB8AABAwQFBhkKCwoZBgUGGQoLChkGBQQDAfAgAQMEBQYJCgsMDq8ODAsKCQYFBAMB4AECAwQFBgkKCwwOzw4MCwoJFgUEAgHAAQMEBQYJCgsMDu8ODAsKCQYFBAMBoAECAwQFBgkKCwwO/w8ODAsKCQYFBAMCAcABAwQFBgkKCwwOrw4MCwoJBgUEAwHwAQMEBQYJCgsMDs8ODAsKCQYFBAMCAbABAgMEBQYJCgsMDu8ODAsKCQYFBAMCAfABAwQFBgkKCwwLCgkGBQYJCgsMCwoJBgUEAwHwIAEDBAUGCQoLDA6vDgwLCgkGBQQDAeABAgQFFgkKCwwOzw4NCwoZBgUEAwHAAQMEBQYJCgsMDu8ODAsKCQYFBAMBoAECBAUWCQoLDA7/Dw4MCwoJFgUEAgHAAQMEBQYJCgsMDq8ODAsKCQYFBAMB4AECAwQFBgkKCwwOzw4MCwoJFgUEAgGwAQIEBRYJCgsMDu8ODAsKCRYFBAIB8AEDBAUGCQoLDAsKCQYFBgkKCwwLCgkGBQQDAfAgAQMEBQYJCgsMDq8ODAsKCQYFBAMB4AEDBAUGGQoLDQ7PDg0MCwoJBgUEAwHAAQMEBQYJCgsMDu8ODAsKCQYFBAMBoAEDBAUGGQoLDQ7/Dw4NCwoZBgUEAwGwAQIDBAUGCQoLDA6vDgwLCgkGBQQDAgHQAQIEBRYJCgsMDs8ODQsKGQYFBAMBsAEDBAUGGQoLDQ7vDg0LChkGBQQDAfABAwQFBgkKCwwLCgkGBQYJCgsMCwoJBgUEAwHwIAEDBAUGCQoLDA6vDgwLCgkGBQQDAeABAwQFBgkKCwwNDt8ODAsKCQYFBAMBsAECAwQFBgkKCwwO7w4MCwoJBgUEAwIBkAEDBAUGCQoLDA0O/w8ODQwLCgkGBQQDAaABAgMEBRYJCgsMDq8ODAsKCRYFBAMCAcABAwQFBhkKCw0Ozw4NDAsKCQYFBAMBsAEDBAUGCQoLDA0O7w4NDAsKCQYFBAMB4BEDBAUGCQoLDAsKCQYFBgkKCwwLCgkGBQQDEfAQAQMEBQYJCgsMDq8ODAsKCQYFBAMB4AEDBAUGCQoLDA7vDgwLCgkGBQQDAaABAgMEBRYJCgsMDu8ODAsKCRYFBAMCAYABAwQFBgkKCwwO/y8ODAsKCQYFBAMBkAECAwQFFhkKCw0Orw4NCwoZFgUEAwIBsAEDBAUGCQoLDA0O3w4MCwoJBgUEAwGwAQMEBQYJCgsMDv8PDgwLCgkGBQQDAdABEgMEBQYJCgsMCwoJBgUGCQoLDAsKCQYFBAMSAfABAgMEBQYJCgsMDq8ODAsKCQYFBAMCAcABAgMEBQYJCgsMDu8ODAsKCQYFBAMCAZABAgQFFhkKCw0O7w4NCwoZFgUEAgGAAQMEBQYJCgsMDv8vDgwLCgkGBQQDAYABAgMEBRYZCgsMDQ6vDg0MCwoZFgUEAwIBoAEDBAUGCQoLDA7vDgwLCgkGBQQDAaABAgMEBQYJCgsMDv8PDgwLCgkGBQQDAgGwAQIDJAUGCQoLDAsKCQYFBgkKCwwLCgkGBSQDAgHgAQIEBRYJCgsMDq8ODAsKCRYFBAMCAaABAgMEBRYJCgsMDu8ODAsKCRYFBAMCAYABAwQFBhkKCwwNDu8ODQwLChkGBQQDAYABAwQFBgkKCwwO/y8ODAsKCQYFBAMBgAECBAUWGQoLDA0Ozw4NDAsKGRYFBAIBoAEDBAUGCQoLDA7vDgwLCgkGBQQDAaABAgQFFgkKCwwO/w8ODAsKCRYFBAIBoAECAwQ1BgkKCwwLCgkGBQYJCgsMCwoJBjUEAwIBwAECAwQFBhkKCw0Orw4NCwoZFgUEAgGgAQIEBRYZCgsNDu8ODQsKGRYFBAIBgAEDBAUGCQoLDA0O/w8ODQwLCgkGBQQDAYABAwQFBgkKCwwO/y8ODAsKCQYFBAMBgAEDBAUGGQoLDA0O7w4NDAsKGQYFBAMBkAECAwQFBgkKCwwO7w4MCwoJBgUEAwIBkAEDBAUGGQoLDQ7/Dw4NCwoZBgUEAwGgAQIEBUYZChsKCQYFBgkKGwoZRgUEAgHAAQIEBRYJCgsMDQ6vDg0MCwoZBgUEAwGgAQMEBQYZCgsMDQ7vDg0MCwoZBgUEAwGAAQMEBQYJCgsMDv8vDgwLCgkGBQQDAYABAwQFBgkKCwwO/y8ODAsKCQYFBAMBcAECAwQFBgkKCwwNDv8PDg0MCwoJBgUEAwIBgAECBAUWCQoLDA7vDgwLCgkWBQQCAZABAwQFBgkKCwwNDv8PDg0MCwoJBgUEAwGQAQIDBAUGGSYJChsKCQYFBgkKGwoJJhkGBQQDAgGwAQMEBQYZCgsNDs8ODQwLCgkGBQQDAaABAwQFBgkKCwwNDv8PDg0MCwoJBgUEAwGAAQMEBQYJCgsMDv8vDgwLCgkGBQQDAYABAwQFBgkKCwwO/y8ODAsKCQYFBAMBcAECBAUWCQoLDA7/Lw4MCwoJFgUEAgGAAQMEBQYZCgsNDu8ODQsKGQYFBAMBkAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwGQAQIEBRYpFgkKCwoZBgUGGQoLCgkWKRYFBAIBsAEDBAUGCQoLDA0O3w4MCwoJBgUEAwGgAQMEBQYJCgsMDv8vDgwLCgkGBQQDAYABAwQFBgkKCwwO/y8ODAsKCQYFBAMBgAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwFwAQMEBQYZCgsNDv8vDg0LChkGBQQDAYABAwQFBgkKCwwNDu8ODQwLCgkGBQQDAZABAwQFBgkKCwwO/y8ODAsKCQYFBAMBkAEDBAUGGQoJFhkaCRYFFgkaGRYJChkGBQQDAbABAwQFBgkKCwwO7w4MCwoJBgUEAwGgAQMEBQYJCgsMDv8vDgwLCgkGBQQDAYABAwQFBgkKCwwO/y8ODAsKCQYFBAMBgAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwFwAQMEBQYJCgsMDQ7/Lw4NDAsKCQYFBAMBgAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGQAQMEBQYJCgsMDv8vDgwLCgkGBQQDAZABAwQFBgkaCSYJGgkGBQQFBgkaCSYJGgkGBQQDAbABAwQFBgkKCwwO7w4MCwoJBgUEAwGgAQMEBQYJCgsMDv8vDgwLCgkGBQQDAYABAwQFBgkKCwwO/y8ODAsKCQYFBAMBgAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwFwAQMEBQYJCgsMDv9PDgwLCgkGBQQDAYABAwQFBgkKCwwO/w8ODAsKCQYFBAMBkAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwGQAQMEBQYJGgkGBQY5BgUEBQY5BgUGCRoJBgUEAwGwAQMEBQYJCgsMDu8ODAsKCQYFBAMBoAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwGAAQMEBQYJCgsMDv8vDgwLCgkGBQQDAYABAwQFBgkKCwwO/y8ODAsKCQYFBAMBcAEDBAUGCQoLDA7/Tw4MCwoJBgUEAwGAAQMEBQYJCgsMDQ7vDg0MCwoJBgUEAwGQAQMEBQYJCgsMDv8vDgwLCgkGBQQDAZABAwQFBgkaCQYFVgUEBVYFBgkaCQYFBAMBsAEDBAUGCQoLDA7vDgwLCgkGBQQDAaABAwQFBgkKCwwO/y8ODAsKCQYFBAMBgAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwGAAQMEBQYJCgsMDv8vDgwLCgkGBQQDAXABAwQFBgkKCwwO/08ODAsKCQYFBAMBgAEDBAUGGQoLDQ7vDg0LChkGBQQDAZABAwQFBgkKCwwO/y8ODAsKCQYFBAMBkAEDBAUGGQoJBmUEAwRlBgkKGQYFBAMBsAEDBAUGCQoLDA7vDgwLCgkGBQQDAaABAwQFBgkKCwwO/y8ODAsKCQYFBAMBgAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwGAAQMEBQYJCgsMDv8vDgwLCgkGBQQDAXABAwQFBgkKCwwO/08ODAsKCQYFBAMBgAECBAUWCQoLDC6vLgwLCgkWBQQCAZABAwQFBgkKCwwO/y8ODAsKCQYFBAMBkAECBAUWKQYFVAMCA1QFBikWBQQCAbABAwQFBgkKCwwO7w4MCwoJBgUEAwGgAQMEBQYJCgsMDv8vDgwLCgkGBQQDAYABAwQFBgkKCwwNDv8PDg0MCwoJBgUEAwGAAQMEBQYJCgsMDv8vDgwLCgkGBQQDAXABAwQFBgkKCwwNDv8vDg0MCwoJBgUEAwGAAQIDBAUGCQoLHB2uHRwLCgkGBQQDAgGQAQMEBQYJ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AwIB0AEDBAUGCQoLDA6vDgwLCgkGBQQDAcABAgQFFikKCw0Ozw4NCwopFgUEAgGgAQMEBQYZCgsNDs8ODQsKGQYFBAMB8BABAwQFBgkKCwwOTw4MCwoJBgUEAwHwQAEDBAUGCQoLDA6PDgwLCgkGBQQDAeABEgMEBQYJCgsMDs8ODAsKCQYFBAMSAaABAgQFFikKCywdXh0cCwo5BgUEAwGwARIDBAUGCQoLDA6vDgwLCgkGBQQDEgHgAQMEBQYJCgsMDq8ODAsKCQYFBAMBwAECAwQFJgkKCwwOzw4MCwoJJgUEAwIBoAEDBAUGCQoLDA0Ozw4NDAsKCQYFBAMB8BABAwQFBgkKCwwOTw4MCwoJBgUEAwHwQAEDBAUGCQoLDA6PDgwLCgkGBQQDAfARAwQFBgkKCwwOzw4MCwoJBgUEAxGwAQMEBQZJCgsNLl8eDQsKKQoJBgUEAwHAEQMEBQYJCgsMDq8ODAsKCQYFBAMR8AEDBAUGCQoLDA6vDgwLCgkGBQQDAdABAgMEFQYJCgsMDs8ODAsKCQYVBAMCAbABAwQFBgkKCwwO7w4MCwoJBgUEAwHwEAEDBAUGCQoLDA5PDgwLCgkGBQQDAfBAAQMEBQYJCgsMDo8ODAsKCQYFBAMB8AABAwQFBgkKCwwOzw4MCwoJBgUEAwHAAQMEBQYpBgkKCwwOjw4MCwoJBikGBQQDAdABAwQFBgkKCwwOrw4MCwoJBgUEAwHwAAEDBAUGCQoLDA6vDgwLCgkGBQQDAeABAgMEBQYJCgsMDs8ODAsKCQYFBAMCAcABAwQFBgkKCwwO7w4MCwoJBgUEAwHwEAEDBAUGCQoLDA5PDgwLCgkGBQQDAfBAAQMEBQYJCgsMDo8ODAsKCQYFBAMB8AABAwQFBgkKCwwOzw4MCwoJBgUEAwHAAQIEBUYJCgsMDQ5/DgwLCglGBQQCAdABAwQFBgkKCwwOrw4MCwoJBgUEAwHwAAEDBAUGCQoLDA6vDgwLCgkGBQQDAfABAwQFBgkKCwwOzw4MCwoJBgUEAwHQAQMEBQYJCgsMDu8ODAsKCQYFBAMB8BABAwQFBgkKCwwOTw4MCwoJBgUEAwHwQAEDBAUGCQoLDA6PDgwLCgkGBQQDAfABAgMEBQYJCgsMDs8ODAsKCQYFBAMCAbABAgMENQYJGgsMDQ5fDg0MCwoJBjUEAwIB0AEDBAUGCQoLDA6vDgwLCgkGBQQDAfABAgMEBQYJCgsMDq8ODAsKCQYFBAMCAeABAwQFBgkKCwwOzw4MCwoJBgUEAwHQAQMEBQYJCgsMDu8ODAsKCQYFBAMB8BABAwQFBgkKCwwOTw4MCwoJBgUEAwHwQAEDBAUGCQoLDA6PDgwLCgkGBQQDAfABAgQFFgkKCwwOzw4MCwoJFgUEAgHAAQIDJAUGKQoLDQ5fDg0LChkGBSQDAgHgAQMEBQYJCgsMDq8ODAsKCQYFBAMB8AECBAUWCQoLDA6vDgwLCgkWBQQCAeABAwQFBgkKCwwOzw4MCwoJBgUEAwHQAQMEBQYJCgsMDu8ODAsKCQYFBAMB8BABAwQFBgkKCwwOTw4MCwoJBgUEAwHwQAEDBAUGCQoLDA6PDgwLCgkGBQQDAfABAwQFBhkKCw0Ozw4NCwoZBgUEAwHQARIDBAUmCQoLDA5PDg0MCwoJFgUEAxIB8AEDBAUGCQoLDA6vDgwLCgkGBQQDAfABAwQFBhkKCw0Orw4NCwoZBgUEAwHgAQMEBQYJCgsMDs8ODAsKCQYFBAMB0AEDBAUGCQoLDA7vDgwLCgkGBQQDAfAQAQMEBQYJCgsMDk8ODAsKCQYFBAMB8EABAwQFBgkKCwwOjw4MCwoJBgUEAwHwAQMEBQYJCgsMDQ7PDg0MCwoJBgUEAwHgEQIDBAUGGQoLDQ5PDg0LChkGBQQDAhHwAAEDBAUGCQoLDA6vDgwLCgkGBQQDAfABAwQFBgkKCwwNDq8ODQwLCgkGBQQDAeABAwQFBgkKCwwOzw4MCwoJBgUEAwHQAQMEBQYJCgsMDu8ODAsKCQYFBAMB8BABAwQFBgkKCwwNDi8ODQwLCgkGBQQDAfBAAQMEBQYJCgsMDo8ODAsKCQYFBAMB8AEDBAUGCQoLDA7vDgwLCgkGBQQDAeABAgMEFRYJCgsMDk8ODAsKCRYVBAMCAfAAAQMEBQYJCgsMDq8ODAsKCQYFBAMB8AEDBAUGCQoLDA7PDgwLCgkGBQQDAeABAwQFBgkKCwwOzw4MCwoJBgUEAwIBwAEDBAUGCQoLDA7vDgwLCgkGBQQDAfAQAQMEBQYZCgsNDi8ODQsKGQYFBAMB8DABAgMEBQYJCgsMDo8ODAsKCQYFBAMCAeABAwQFBgkKCwwO7w4MCwoJBgUEAwHgAQIEBTYJCgsMDk8ODAsKCTYFBAIB8AABAwQFBgkKCwwOrw4MCwoJBgUEAwHgAQIDBAUGCQoLDA7PDgwLCgkGBQQDAgHAAQIDBAUGCQoLDA7PDgwLCgkWBQQCAcABAwQFBgkKCwwO7w4MCwoJBgUEAwHwEAECBAUWCQoLDA4vDgwLCgkWBQQCAfAgAQIDFAUGCQoLDA6PDgwLCgkGBRQDAgHQAQMEBQYJCgsMDu8ODAsKCQYFBAMB4AEDBAUGOQoLDQ5PDg0LCjkGBQQDAfABAgMEBQYJCgsMDq8ODAsKCQYFBAMCAdABAgQFFgkKCwwOzw4MCwoJFgUEAgHAAQIEBRYJCgsMDs8ODQsKGQYFBAMBwAEDBAUGCQoLDA7vDgwLCgkGBQQDAfAQAQIDBAUGCQoLDA4vDgwLCgkGBQQDAgHwEAECAwQlBgkKCwwOjw4MCwoJBiUEAwIBwAEDBAUGCQoLDA7vDgwLCgkGBQQDAeABAwQFBgkqCwwNDk8ODQwLKgkGBQQDAfABAgQFFgkKCwwOrw4MCwoJFgUEAgHQAQMEBQYZCgsNDs8ODQsKGQYFBAMBwAEDBAUGGQoLDQ7PDg0MCwoJBgUEAwHAAQMEBQYJCgsMDu8ODAsKCQYFBAMB8CABAwQFBgkKCwwNDg8ODQwLCgkGBQQDAfAQAQIDBAU2CQoLDA6PDgwLCgk2BQQDAgGwAQMEBQYJCgsMDu8ODAsKCQYFBAMB0AECAwQFBgkKGwwNDm8ODQwbCgkGBQQDAgHgAQMEBQYZCgsNDq8ODQsKGQYFBAMB0AEDBAUGCQoLDA0Ozw4NDAsKCQYFBAMBwAEDBAUGCQoLDA0O3w4MCwoJBgUEAwHAAQMEBQYJCgsMDu8ODAsKCQYFBAMB8CABAwQFBhkKCw0ODw4NCwoZBgUEAwHwAAECAwQFFgkWCQoLDA6PDgwLCgkWCRYFBAMCAaABAwQFBgkKCwwO7w4MCwoJBgUEAwHQAQIEBRYJCgsMDQ6PDg0MCwoJFgUEAgHQAQIDBAUGCQoLDA0Orw4NDAsKCQYFBAMCAcABAwQFBgkKCwwO7w4MCwoJBgUEAwHAAQMEBQYJCgsMDu8ODAsKCQYFBAMBwAEDBAUGCQoLDA7vDgwLCgkGBQQDAfAgAQIEBRYJCgsMDQ4NDAsKCRYFBAIB8AABAgQFFkkKCw0Ojw4NCwpJFgUEAgGgAQMEBQYJCgsMDu8ODAsKCQYFBAMB0AEDBAUGGQoLDQ6vDg0LChkGBQQDAdABAgQFFgkKCwwOzw4MCwoJFgUEAgHAAQMEBQYJCgsMPo8+DAsKCQYFBAMBwAEDBAUGCQoLDA7vDgwLCgkGBQQDAcABAwQFBgkKCwwO7w4MCwoJBgUEAwHgQQIDBAUGGQoLDQ4NCwoZBgUEAwJBsAECAwQFBhk6CwwNDo8ODQwLOhkGBQQDAgGQAQMEBQYJCgsMDu8ODAsKCQYFBAMB0AEDBAUGCQoLDA0Orw4NDAsKCQYFBAMB0AEDBAUGGQoLDQ7PDg0LChkGBQQDAcABAwQFBgkKCywdHk8eHSwLCgkGBQQDAcABAwQFBgkKCwwO7w4MCwoJBgUEAwHAAQMEBQYJCgsMDu8ODAsKCQYFBAMB0AESIxIEBRYJCgsMDQwLCgkWBQQSIxIBoAECBAUWCQo7DA0Orw4NDDsKCRYFBAIBkAEDBAUGCQoLDA7vDgwLCgkGBQQDAdABAwQFBgkKCwwOzw4MCwoJBgUEAwHQAQMEBQYJCgsMDQ7PDg0MCwoJBgUEAwHAAQMEBQYJCksMHQ4vDh0MSwoJBgUEAwHAAQMEBQYJCgsMDu8ODAsKCQYFBAMBwAEDBAUGCQoLDA7vDgwLCgkGBQQDAcABAgNEEwQFBhkKKwoZBgUEE0QDAgGQAQMEBQYZCgscHQ7PDh0cCwoZBgUEAwGQAQMEBQYJCgsMDu8ODAsKCQYFBAMB0AEDBAUGCQoLDA7PDgwLCgkGBQQDAdABAwQFBgkKCwwO7w4MCwoJBgUEAwHAAQMEBQYJCgs6GwwNDg8ODQwbOgsKCQYFBAMBwAEDBAUGCQoLDA7vDgwLCgkGBQQDAcABAwQFBgkKCwwO7w4MCwoJBgUEAwGwAQIDBEUEAwQFFhkqGRYFBAMERQQDAgGAAQMEBQYJCgsMDS7vLg0MCwoJBgUEAwGQAQMEBQYJCgsMDu8ODAsKCQYFBAMB0AEDBAUGCQoLDA7PDgwLCgkGBQQDAdABAwQFBgkKCwwO7w4MCwoJBgUEAwHAAQMEBQYJGjkaCwwNDg0MCxo5GgkGBQQDAcABAwQFBgkKCwwO7w4MCwoJBgUEAwHAAQMEBQYJCgsMDu8ODAsKCQYFBAMBoAECAwQFRgUEAwQFFkkWBQQDBAVGBQQDAgFwAQMEBQYJCgsMDv9PDgwLCgkGBQQDAZABAwQFBgkKCwwO7w4MCwoJBgUEAwHQAQMEBQYJCgsMDs8ODAsKCQYFBAMB0AEDBAUGCQoLDA7vDgwLCgkGBQQDAcABAwQFBgkaCRYpCgsNDg0LCikWCRoJBgUEAwHAAQMEBQYJCgsMDu8ODAsKCQYFBAMBwAEDBAUGCQoLDA7vDgwLCgkGBQQDAaABAgQFFikGBQQTBAUmCSYFBBMEBQYpFgUEAgFwAQMEBQYJCgsMDv9PDgwLCgkGBQQDAZABAwQFBgkKCwwO7w4MCwoJBgUEAwHQAQMEBQYJCgsMDs8ODAsKCQYFBAMB0AEDBAUGCQoLDA7vDgwLCgkGBQQDAcABAwQFBgkaCTYJCgsMDgwLCgk2CRoJBgUEAwHAAQMEBQYJCgsMDu8ODAsKCQYFBAMBwAEDBAUGCQoLDA7vDgwLCgkGBQQDAaABAwQFBhkKCQYFBAMCAwQVBgkGFQQDAgMEBQYJChkGBQQDAXABAwQFBgkKCwwO/08ODAsKCQYFBAMBkAEDBAUGCQoLDA7vDgwLCgkGBQQDAdABAwQFBgkKCwwOzw4MCwoJBgUEAwHQAQMEBQYJCgsMDu8ODAsKCQYFBAMBwAEDBAUGCRoJBjkKCw0ODQsKOQYJGgkGBQQDAcABAwQFBgkKCwwO7w4MCwoJBgUEAwHAAQMEBQYJCgsMDu8ODAsKCQYFBAMBoAEDBAUGCRoJBgUEAwECAwQFBgkGBQQDAgEDBAUGCRoJBgUEAwFwAQMEBQYJCgsMDv9PDgwLCgkGBQQDAZABAwQFBgkKCwwO7w4MCwoJBgUEAwHQAQMEBQYJCgsMDR6PHg0MCwoJBgUEAwHQAQMEBQYJCgsMDu8ODAsKCQYFBAMBwAEDBAUGOQYJKgsMDQ4NDAsqCQY5BgUEAwHAAQMEBQYJCgsMDu8ODAsKCQYFBAMBwAEDBAUGCQoLDA7vDgwLCgkGBQQDAaABAwQFBhkKCQYFBAMRAwQFBgkGBQQDEQMEBQYJChkGBQQDAXABAwQFBgkKCwwO/08ODAsKCQYFBAMBkAEDBAUGCQoLDA7vDgwLCgkGBQQDAdABAwQFBhkKCwwdjh0MCwoZBgUEAwHQAQMEBQYJCgsMDu8ODAsKCQYFBAMBwAECBAUWGRYJChsMDQ4PDg0MGwoJFhkWBQQCAcABAwQFBgkKCwwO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AgMUBQYJCgsMDu8ODAsKCQYFFAMCAfAQAQIDNAMSARIDNAMCAfBAAQMEBQYJCgsMDs8ODAsKCQYFBAMB8AEDBAUGCQoLDA6vDgwLCgkGBQQDAfAAAQMEBQYJCgsMDq8ODAsKCQYFBAMB8AESAwQFBgkKCwwOjw4MCwoJBgUEAxIBwBEDBAUGCQoLDA7vDgwLCgkGBQQDEYABAgMUBRYJCgsMDu8ODAsKCRYFFAMCAYABAgMEBQYJCgsMDu8ODAsKCQYFBAMCAfAwARIjEgEAARIjEgHwUAEDBAUGCQoLDA7PDgwLCgkGBQQDAfABAwQFBgkKCwwOrw4MCwoJBgUEAwHwAAEDBAUGCQoLDA6vDgwLCgkGBQQDAfAAAQIEBRYJCgsMDo8ODAsKCRYFBAIB4AEDBAUGCQoLDA7vDgwLCgkGBQQDAaABAgMEBQYZCgsNDu8ODQsKGQYFBAMCAaABAwQFBgkKCwwO7w4MCwoJBgUEAwHwQAECAzQDAgECA0QDAgHwQAEDBAUGCQoLDA7PDgwLCgkGBQQDAfABAwQFBgkKCwwOrw4MCwoJBgUEAwHwAAEDBAUGCQoLDA6vDgwLCgkGBQQDAfAAAQMEBQYZCgsNDo8ODQsKGQYFBAMB4AEDBAUGCQoLDA7vDgwLCgkGBQQDAbABAwQFBgkKCwwNDu8ODQwLCgkGBQQDAbABAwQFBgkKCwwO7w4MCwoJBgUEAwHwMAECAwQ1BAMCAwRFBAMCAfAwAQMEBQYJCgsMDs8ODAsKCQYFBAMB4AECAwQFBgkKCwwOrw4MCwoJBgUEAwIB8AEDBAUGCQoLDA6vDgwLCgkGBQQDAfAAAQMEBQYJCgsMDQ6PDg0MCwoJBgUEAwHgAQMEBQYJCgsMDu8ODAsKCQYFBAMBsAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGwAQMEBQYJCgsMDu8ODAsKCQYFBAMB8CABAgMEBTYFBAMEBUYFBAMCAfAgAQMEBQYJCgsMDs8ODAsKCQYFBAMB4AECBAUWCQoLDA6vDgwLCgkWBQQCAfABAwQFBgkKCwwOrw4MCwoJBgUEAwHwAQIDBAUGCQoLDA6vDgwLCgkGBQQDAgHQAQMEBQYJCgsMDu8ODAsKCQYFBAMBsAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGwAQMEBQYJCgsMDu8ODAsKCQYFBAMB8BABAgMEBRYZFgUEBRYpFgUEAgHwEAECAwQFBgkKCwwOzw4MCwoJBgUEAwIB0AEDBAUGGQoLDQ6vDg0LChkGBQQDAfABAwQFBgkKCwwOrw4MCwoJBgUEAwIB4AECBAUWCQoLDA6vDgwLCgkWBQQCAcABAgMEBQYJCgsMDu8ODAsKCQYFBAMCAZABAgMEBQYJCgsMDv8PDgwLCgkGBQQDAgGgAQMEBQYJCgsMDu8ODAsKCQYFBAMB8AABAgMEFQY5BgUEBQYZChkGBQQDAgHwAAECBAUWCQoLDA7PDgwLCgkWBQQCAdABAwQFBgkKCwwNDq8ODQwLCgkGBQQDAeABAgMEBQYJCgsMDq8ODAsKCQYVBAMCAdABAwQFBhkKCw0Orw4NCwoZBgUEAwHAAQIEBRYJCgsMDu8ODAsKCRYFBAIBkAECBAUWCQoLDA7/Dw4MCwoJFgUEAgGgAQMEBQYJCgsMDu8ODAsKCQYFBAMB8AABAgQFJgkaCRYFFgkKCwoJFgUEAgHwAAEDBAUGGQoLDQ7PDg0LChkGBQQDAcABAgMEBQYJCgsMDs8ODAsKCQYFBAMCAcABAgMEBRYJCgsMDq8ODAsKCSYFBAIB0AEDBAUGCQoLDA0Orw4NDAsKCQYFBAMBwAEDBAUGGQoLDQ7vDg0LChkGBQQDAZABAwQFBhkKCw0O/w8ODQsKGQYFBAMBkAECAwQFBgkKCwwO7w4MCwoJBgUEAwIB8AEDBAUGKRoZBgUGGQoLChkGBQQDAfAAAQIEBRYJCgsMDs8ODAsKCRYFBAIBwAECBAUWCQoLDA7PDgwLCgkWBQQCAcABAgQFFhkKCw0Orw4NCwopBgUEAwHQAQMEBQYJCgsMDs8ODAsKCQYFBAMCAbABAgQFFgkKCwwO7w4MCwoJFgUEAgGQAQMEBQYJCgsMDQ7/Dw4NDAsKCQYFBAMBkAECBAUWCQoLDA7vDgwLCgkWBQQCAeABAgMEBQYJGhsKCQYFBgkKCwwLCgkGBQQDAgHwAQIDBAUGCQoLDA7PDgwLCgkGBQQDAgHAAQMEBQYZCgsNDs8ODQsKGQYFBAMBwAEDBAUGGQoLDA0Orw4NDAsaCQYFBAMCAbABAgMEBQYJCgsMDs8ODAsKCRYFBAIBsAECAwQFBgkKCwwO7w4MCwoJBgUEAwIBkAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwGQAQMEBQYZCgsNDu8ODQsKGQYFBAMB4AECBAUWCQoLDAsKCQYFBgkKCwwLCgkWBQQCAfAAAQMEBQYJCgsMDs8ODAsKCQYFBAMB0AEDBAUGCQoLDA0Ozw4NDAsKCQYFBAMBsAECAwQFBgkKCwwNDs8ODQwLCgkWBQQCAbABAgQFFgkKCwwOzw4NCwoZBgUEAwHAAQMEBQYJCgsMDu8ODAsKCQYFBAMBoAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwGQAQMEBQYJCgsMDQ7vDg0MCwoJBgUEAwHgAQMEBQYZCgsMCwoJBgUGCQoLDAsKGQYFBAMB8AABAwQFBgkKCwwOzw4MCwoJBgUEAwHAAQIDBAUGCQoLDA7vDgwLCgkGBQQDAgGgAQIEBRYJCgsMDu8ODQsKGQYFBAMBsAEDBAUGGQoLDQ7PDg0MCwoJBgUEAwHAAQMEBQYJCgsMDu8ODAsKCQYFBAMBoAEDBAUGCQoLDA7/Lw4MCwoJBgUEAwGQAQMEBQYJCgsMDv8PDgwLCgkGBQQDAeABAwQFBgkKCxwLCgkGBQYJCgscCwoJBgUEAwIB8AEDBAUGCQoLDA7PDgwLCgkGBQQDAcABAgQFFgkKCwwO7w4MCwoJFgUEAgGgAQMEBQYZCgsNDu8ODQwLCgkGBQQDAbABAwQFBgkKCwwNDt8ODAsKCQYFBAMBwAEDBAUGCQoLDA7vDgwLCgkGBQQDAZABAgMEBQYJCgsMDv8vDgwLCgkGBQQDAgGAAQMEBQYJCgsMDv8PDgwLCgkGBQQDAeABAwQFBgkKCxwLCgkmCQoLHAsKCRYFBAIB4AECAwQFBgkKCwwOzw4MCwoJBgUEAwIBsAEDBAUGGQoLDQ7vDg0LChkGBQQDAaABAwQFBgkKCwwNDv8ODAsKCQYFBAMBsAEDBAUGCQoLDA7vDgwLCgkGBQQDAbABAgMEBQYJCgsMDu8ODAsKCQYFBAMCAYABAgQFFgkKCwwO/y8ODAsKCRYFBAIBgAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwHgAQMEBQYJCgscCwoJFhkKCw0MCwoZBgUEAwHgAQIEBRYJCgsMDs8ODAsKCRYFBAIBsAEDBAUGCQoLDA0O7w4NDAsKCQYFBAMBoAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGwAQMEBQYJCgsMDu8ODAsKCQYFBAMBsAECBAUWCQoLDA7vDgwLCgkWBQQCAYABAwQFBhkKCw0O/y8ODQsKGQYFBAMBgAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwHgAQMEBQYZCgsMCwoJJgkKCwwLChkWBQQCAeABAwQFBhkKCw0Ozw4NCwoZBgUEAwGwAQMEBQYJCgsMDv8PDgwLCgkGBQQDAaABAwQFBgkKCwwO/w8ODAsKCQYFBAMCAaABAwQFBgkKCwwury4MCwoJBgUEAwGgAQIDBAUGGQoLDQ7vDg0LChkGBQQDAgFwAQMEBQYJCgsMDQ7/Lw4NDAsKCQYFBAMBcAECAwQFBgkKCwwO/w8ODAsKCQYFBAMCAdABAgQFFgkKCwwLCgkGBQYJCgsMCwoJFgUEAwIB4AECBAUWCQoLDA7PDgwLCgkWBQQCAbABAwQFBgkKCwwO/w8ODAsKCQYFBAMBkAECAwQFBgkKCwwO/w8ODAsKCRYFBAIBoAEDBAUGCQoLHB0ebx4dHAsKCQYFBAMBoAECBAUWCQoLDA0O7w4NDAsKCRYFBAIBcAEDBAUGCQoLDA7/Tw4MCwoJBgUEAwFwAQIEBRYJCgsMDv8PDgwLCgkWBQQCAdABAgMEBQYJChsKGQYFBhkKGwoJBgUEAwIB8AECAwQFBgkKCwwOzw4MCwoJBgUEAwIBsAEDBAUGCQoLDA7/Dw4MCwoJBgUEAwGQAQIEBRYJCgsMDv8PDg0LChkGBQQDAaABAwQFBgkKOwwdHi8eHQw7CgkGBQQDAaABAwQFBhkKCw0O/w8ODQsKGQYFBAMBcAEDBAUGCQoLDA7/Tw4MCwoJBgUEAwFwAQMEBQYZCgsNDv8PDg0LChkGBQQDAcABEgMEBQYJChsKCRYFFgkKGwoJBgUEAxIB8AEDBAUGCQoLDA7PDgwLCgkGBQQDAcABAwQFBgkKCwwO/w8ODAsKCQYFBAMBkAEDBAUGGQoLDQ7/Dw4NDAsKCQYFBAMBoAEDBAUGCQoLKhsMHS4dDBsqCwoJBgUEAwGgAQMEBQYJCgsMDf4uDQwLCgkGBQQDAXABAwQFBgkKCwwO/08ODAsKCQYFBAMBcAEDBAUGCQoLDA0O/w8ODQwLCgkGBQQDAbABAgMkBQYJChsKCRYVBgkKGwoJBgUkAwIB4AEDBAUGCQoLDA7PDgwLCgkGBQQDAcABAwQFBgkKCwwO/w8ODAsKCQYFBAMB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8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDwofDw8PDw8PDw8PDw8PDw8PDw8PDw8PDwADESYxIx8PDw8PDw8PDw8PDw8PDw8PDw8PDw8KAREiOEIxIR8PDw8PDw8PDw8PDw8PDw8PDw8PDw8HABEgM0hTQDEgHw8PDw8PDw8PDw8PDw8PDw0KHw8PDwwAECAxQ1hjUUAwIB8PDw8PDw8PDw8PDw8PDw8IAxEmMSMfDw8PBwAQIDBBVGaUYVBAMCAfDw8PDw8PDw8PDw8PDw8PBgARIjhCMSAfDw8PBgAQIEBSZJSkkmBQQCAfDw8PDw8PDw8PDw8PDw8PBQAQIDNIU0AwIB8PDw8FABAwQFBik6SzopBgUEAwHw8PDw8PDw8PDw8PDw8PDwQAECAwQ1hjUEAwIB8PDw8EABAwQFBgkaO0w7GgkGBQQDAfDw8PDw8PDw8PDw8PDw8PAwAQIDBAVGaUYFBAMCAfDw8PAwAQMEBQYJCgssHS4dLAsKCQYFBAMB8PDw8PDw8PDw8PDw8PDw8DABAgQFFklKSRYFBAIB8PDw8DABAwQFBgkKCww+Lz4MCwoJBgUEAwHwwIHw8PDw8PDw8PDw8PDw0AEDBAUGGTpLOhkGBQQDAfDw8PAwAQMEBQYJCgsMDo8ODAsKCQYFBAMB8JAhEkMSIfDw8PDw8PDw8PDw8PCgAQMEBQYJCjtMOwoJBgUEAwHw8PDwMAEDBAUGCQoLDA6PDgwLCgkGBQQDAfCAARITZBMSAfDw8PDw8PDw8PDw8PCAAQIDBAUGCQoLHB0uHRwLCgkGBQQDAgHw8PDwIAEDBAUGCQoLDA6PDgwLCgkGBQQDAfBwAQIDJGUkAwIB8PDw8PDw8PDw8PDw8HABAgQFFgkKCwwuLy4MCwoJFgUEAgHw8PDwIAEDBAUGCQoLDA6PDgwLCgkGBQQDAfBgAQIDBCVmJQQDAgHw8PDw8PDw8PDw8PDwYAEDBAUGGQoLDQ5vDg0LChkGBQQDAfDw8PAgAQMEBQYJCgsMDo8ODAsKCQYFBAMB8FABAgMEBTZJNgUEAwIB8PDw8PDw8PDw8PDw8FABAwQFBgkKCwwNDm8ODQwLCgkGBQQDAfDw8PAgAQMEBQYJCgsMDo8ODAsKCQYFBAMB8EABAgMEBRY5KjkWBQQDAgHw8PDw8PDw8PDw8PDwQAEDBAUGCQoLDA6PDgwLCgkGBQQDAfDw8PAgAQMEBQYJCgsMDo8ODAsKCQYFBAMB8DABAgMEBRYZKisqGRYFBAMCAfDw8PDw8PDw8PDw8PAwAQMEBQYJCgsMDQ5vDg0MCwoJBgUEAwHw8PDwIAEDBAUGCQoLDA6PDgwLCgkGBQQDAfAwAQIEBRYZCissKwoZFgUEAgHw8PDw8PDw8PDw8PDwMAEDBAUGGQoLDQ5vDg0LChkGBQQDAfDw8PAgAQMEBQYJCgsMDo8ODAsKCQYFBAMB8DABAwQFBhkKCxwdDh0cCwoZBgUEAwHw8PDw8PDw8PDw8PDwMAECBAUWCQoLDA5vDgwLCgkWBQQCAfDw8PAgAQMEBQYJCgsMDo8ODAsKCQYFBAMB8DABAwQFBhkKCxwdDh0cCwoZBgUEAwHw8PDw8PDw8PDw8PDwMAECAwQFBgkKCwwNLg8uDQwLCgkGBQQDAgHw8PDwIAEDBAUGCQoLDA6PDgwLCgkGBQQDAfAwAQIEBRYZCissKwoZFgUEAgHw8PDw8PDw8PDw8PDwQAEDBAUGCQobHB0OHRwbCgkGBQQDAfDw8PAwAQMEBQYJCgsMDo8ODAsKCQYFBAMB8DABAgMEBRYZKisqGRYFBAMCAfDw8PDw8PDw8PDw8PBAAQMEBQYJKissKyoJBgUEAwHw8PDwMAEDBAUGCQoLDA6PDgwLCgkGBQQDAfBAAQIDBAUWOSo5FgUEAwIB8PDw8PDw8PDw8PDw8FABAwQFBjkqKyo5BgUEAwHw8PDwIAECAwQFBgkKCwwOjw4MCwoJBgUEAwIB8EABAgMEBTZJNgUEAwIB8PDw8PDw8PDw8PDw8GABAgQFNjkqOTYFBAIB8PDw8CABAgQFFgkKCwwOjw4MCwoJFgUEAgHwUAECAwQlZiUEAwIB8PDw8PDw8PDw8PDw8HABAgMEJTZJNiUEAwIB8PDw8CABAwQFBhkKCw0Ojw4NCwoZBgUEAwHwYAECAyRlJAMCAfDw8PDw8PDw8PDw8PCQAQIDJCVmJSQDAgHw8PDwMAECBAUWCQoLDA6PDgwLCgkWBQQCAfBwARITZBMSAfDw8PDw8PDw8PDw8PCwARITJGUkExIB8PDw8EABAgQFFgkKCwwOjw4MCwoJFgUEAgHwgCESQxIh8PDw8PDw8PDw8PDw8NAhEhNkExIh8PDw8FABAwQFBhkKCw2uDQsKGQYFBAMB8LCB8PDw8PDw8PDw8PDw8PAwIRJDEiHw8PDwgAEDBAUGCQoL7AsKCQYFBAMB8PDw8PDw8PDw8PDw8PDw8LCB8PDw8LABAwQFBgkK+wsKCQYFBAMB8PDw8PDw8PDw8PDw8PDw8PDw8PDw8AECAwQFBgn6KgkGBQQDAgHw8PDw8PDw8PDw8PDw8PDw8PDw8PDgAQIEBRb5SRYFBAIB8PDw8PDw8PDw8PDw8PDw8PDw8PDw4AEDBAUGGfYmGQYFBAMB8PDw8PDw8PDw8PDw8PDw8PDw8PDw4AECBAU29QU2BQQCAfDw8PDw8PDw8PDw8PDw8PDw8PDw8OABAgMENfQENQQDAgHw8PDw8PDw8PDw8PDw8PDw8PDw8PDwAQIDNPMDNAMCAfDw8PDw8PDw8PDw8PDw8PDw8PDw8PAQARITEuESExIB8PDw8PDw8PDw8PDw8PDw8PDw8PDw8DBR4FHw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw0JHw8PDw8PDw8PDw8PDw8FCB8PDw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BAUGSTYFBAIBIAECBAU2SQYFBAMB8PDw8PDw8PDw8PDw8PDw8PDw8PDwgAECBAVGOQYFBAMBIAEDBAUGOUYFBAIB8PDw8PDw8PDw8PDw8PDw8PDw8PDwgAECAwQ1VgUEAgEgAQIEBVY1BAMCAfDw8PDw8PDw8PDw8PDw8PDw8PDw8JABAgM0VQQDAgEgAQIDBFU0AwIB8PDw8PDw8PDw8PDw8PDw8PDw8PDwsAESI1QDAgFAAQIDVCMSAfDw8PDw8PDw8PDw8PDw8PDw8PDw8NAxEjMSAWABEjMSMfDw8PDw8PDw8PDw8PDw8PDw8PDw8PAgcYBx8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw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AwQFBgkGBZSFdAUGCQYFBAMB8PDwoAESAxLxIRIDEgHw8PDw8PDw8PDw8PDw8PCgAQMEBQYJBqWGhQYJBgUEAwHw8PCwQfAgQfDw8PDw8PDw8PDw8PDw8LABAwQFBgnGaaYJBgUEAwHw8PDw8PDw8PDw8PDw8PDw8PDw8PBAAQMEBQYJBslKqQYJBgUEAwHw8PDw8PDw8PDw8PDw8PDw8PDw8PBAAQMEBQYpiomKKQYFBAMB8PDw8PDw8PDw8PDw8PDw8PDw8PDwQAEDBAUGyWbJBgUEAwHw8PDw8PDw8PDw8PDw8PDw8PDw8PBAAQIEBeZF5gUEAgHw8PDw8PDw8PDw8PDw8PDw8PDw8PBAAQIDBOVE5QQDAgHw8PDw8PDw8PDw8PDw8PDw8PDw8PBQAQID5EPkAwIB8PDw8PDw8PDw8PDw8PDw8PDw8PDwcAESwxIhEsMSAfDw8PDw8PDw8PDw8PDw8PDw8PDw8JDxASDxAfDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PCAgfDw8PDw8PDw8PDw8PDw8PDw8PDw8PDwEEESQxIx8PDw8PDw8PDw8PDw8PDw8PDw8PDw8KAhEjNkIxIx8PDw8PDw8PDw8PDw8PDw8PDw8PDw8FABEhNEZTQjEhHw8PDw8PDw8PDw8PDw8PDw8PDw8PDwACECAyRFZjU0AxIR8PDw8PDw8PDw8PDw8PDw8PDw8MBB8LABEhMEJVZJRjUUAxIB8PDw8PDw8PDw8PDw8PDw8PDw8KABEgMSAfCQAQIDJAU2WSpJRhUUAwIB8FDR8PDw8PDw8PDw8PDw8PDw8PBAAQIDJAMCAfBwAQIDBCUWOUorOkkmFQQDAgHwIBESkxIh8PDw8PDw8PDw8PDw8PDw8PAAAQIDBCUEAwIB8GABAgQFNhkqSyw7OikmBQQCAfAQARIDtBMSAfDw8PDw8PDw8PDw8PDw8PDwAQIEBSYFBAIB8GABAwQFBjkKKzwdDh0sOxopBgUEAwHwAAECAxS1JAMCAfDw8PDw8PDw8PDw8PDw8PDgAQMEBQYJBgUEAwHwYAEDBAUGOQoLDB1ODz4dHAsKOQYFBAMB8AECAwQVtiUEAwIB8PDw8PDw8PDw8PDw8PDw8NABAgQFJgUEAgHwYAEDBAUGCRYJCgsMHp8uDAsKCRYJBgUEAwHwAQIEBSaZNgUEAgHw8PDw8PDw8PDw8PDw8PDw0AECAwQlBAMCAfBgAQIEBTYJCgsMDs8ODAsKCTYFBAIB8AEDBAUGKXo5BgUEAwHw8PDw8PDw8PDw8PDw8PDw4AECAyQDAgHwcAECAwQlBgkKCwwOzw4MCwoJBiUEAwIB8AEDBAUGCRp7KgkGBQQDAfDw8PDw8PDw8PDw8PDw8PDwARIDEgHwkAECAxQFBgkKCwwOzw4MCwoJBgUUAwIB8AABAwQFBgkKC3wbCgkGBQQDAfDw8PDw8PDw8PDw8PDw8PDwAEHwsAECBAUWCQoLDA7PDgwLCgkWBQQCAfAQAQMEBQYJCgsMXg0MCwoJBgUEAwHw8PDw8PDw8PDw8PDw8PDw8PDwEAEDBAUGGQoLDQ7PDg0LChkGBQQDAfAQAQMEBQYJCgsMDk8ODAsKCQYFBAMB8PDw8PDw8PDw8PDw8PDw8PDw8BABAgQFFgkKCwwOzw4MCwoJFgUEAgHwEAEDBAUGCQoLDA5PDgwLCgkGBQQDAfDw8PDw8PDw8PDw8PDw8PDw8PAQAQIDBAUGCQoLDA7PDgwLCgkGBQQDAgHwEAEDBAUGCQoLDA5PDgwLCgkGBQQDAfDw8PDw8PDw8PDw8PDw8PDw8PAgAQMEBQYJCgsMDs8ODAsKCQYFBAMB8CABAwQFBgkKCwwOTw4MCwoJBgUEAwHw8PDw8PDw8PDw8PDw8PDw8PDwIAEDBAUGCQoLDA7PDgwLCgkGBQQDAgHwEAEDBAUGCQoLDA5PDgwLCgkGBQQDAfDw8PDw8PDw8PDw8PDw8PDw8PAgAQMEBQYJCgsMDs8ODAsKCRYFBAIB8BABAwQFBgkKCwwOTw4MCwoJBgUEAwHw8PDw8PDw8PDw8PDw8PDw8PDwIAEDBAUGCQoLDA7PDg0LChkGBQQDAfAQAQMEBQYJCgsMDk8ODAsKCQYFBAMB8PDw8PDw8PDw8PDw8PDw8PDw8CABAwQFBgkKCwwOzw4MCwoJFgUEAgHwEAEDBAUGCQoLDA5PDgwLCgkGBQQDAfDw8PDw8PDw8PDw8PDw8PDw8PAgAQMEBQYJCgsMDs8ODAsKCQYFBAMCAfAQAQMEBQYJCgsMDk8ODAsKCQYFBAMB8PDw8PDw8PDw8PDw8PDw8PDw8CABAwQFBgkKCwwOzw4MCwoJBgUEAwHwIAEDBAUGCQoLDA5PDgwLCgkGBQQDAfDw8PDw8PDw8PDw8PDw8PDw8PAgAQMEBQYJCgsMDs8ODAsKCQYFBAMB8CABAwQFBgkKCwwOTw4MCwoJBgUEAwHw8PDw8PDw8PDw8PDw8PDw8PDwIAEDBAUGCQoLDA7PDgwLCgkGBQQDAfAgAQMEBQYJCgsMDk8ODAsKCQYFBAMB8PDw8PDw8PDw8PDw8PDw8PDw8CABAwQFBgkKCwwOzw4MCwoJBgUEAwHwIAEDBAUGCQoLDG4MCwoJBgUEAwHw8PDw8PDw8PDw8PDw8PDw8PDwIAEDBAUGCQoLDA7PDgwLCgkGBQQDAfAgAQMEBQYJCguMCwoJBgUEAwHw8PDw8PDw8PDw8PDw8PDw8PDwIAEDBAUGCQoLDA7PDgwLCgkGBQQDAfAgAQMEBQYJCqsKCQYFBAMB8PDw8PDw8PDw8PDw8PDw8PDw8CABAwQFBgkKCwwOzw4MCwoJBgUEAwHwIAEDBAUGCcoJBgUEAwHw8PDw8PDw8PDw8PDw8PDw8PDwIAEDBAUGCQoLDA7PDgwLCgkGBQQDAfAgAQMEBQbpBgUEAwHw8PDw8PDw8PDw8PDw8PDw8PDwIAEDBAUGCQoLDA7PDgwLCgkGBQQDAfAgAQIEBfYGBQQCAfDw8PDw8PDw8PDw8PDw8PDw8PAgAQMEBQYJCgsMDs8ODAsKCQYFBAMB8CABAgME9QUEAwIB8PDw8PDw8PDw8PDw8PDw8PDw8CABAwQFBgkKCwwNDq8ODQwLCgkGBQQDAfAwAQID9AQDAgHw8PDw8PDw8PDw8PDw8PDw8PDwMAEDBAUGGQoLDQ6vDg0LChkGBQQDAfBAARLjEgHw8PDw8PDw8PDw8PDw8PDw8PDwQAECBAUWCQoLDA6vDgwLCgkWBQQCAfBQ8SHw8PDw8PDw8PDw8PDw8PDw8PDwUAECAwQFBgkKCwwOrw4MCwoJFgUEAgHw8PDw8PDw8PDw8PDw8PDw8PDw8PDwAQMEBQYJCgsMDq8ODQsKGQYFBAMB8PDw8PDw8PDw8PDw8PDw8PDw8PDw8AEDBAUGCQoLDA6vDgwLCgkWBQQCAfDw8PDw8PDw8PDw8PDw8PDw8PDw8PABAwQFBgkKCwwOrw4NCwoZBgUEAwHw8PDw8PDw8PDw8PDw8PDw8PDw8PDwAQMEBQYJCgsMDq8ODQsKGQYFBAMB8PDw8PDw8PDw8PDw8PDw8PDw8PDw8AEDBAUGCQoLDA6vDgwLCgkWBQQCAfDw8PDw8PDw8PDw8PDw8PDw8PDw8PABAwQFBgkKCwwuby4MCwoJBgUEAwIB8PDw8PDw8PDw8PDw8PDw8PDw8PDw8AEDBAUGCQoLHB1uHRwLCgkGBQQDAfDw8PDw8PDw8PDw8PDw8PDw8PDw8PAAAQMEBQYZCiuMKwoZBgUEAwHw8PDw8PDw8PDw8PDw8PDw8PDw8PDwAAECBAUWGSqLKhkWBQQCAfDw8PDw8PDw8PDw8PDw8PDw8PDw8PAAAQIDBAUWOYo5FgUEAwIB8PDw8PDw8PDw8PDw8PDw8PDw8PDw8BABAgMEBTapNgUEAwIB8PDw8PDw8PDw8PDw8PDw8PDw8PDw8DABAgMEJcYlBAMCAfDw8PDw8PDw8PDw8PDw8PDw8PDw8PBQAQIDJMUkAwIB8PDw8PDw8PDw8PDw8PDw8PDw8PDw8HABEhPEExIB8PDw8PDw8PDw8PDw8PDw8PDw8PDw8JAhEqMSIfDw8PDw8PDw8PDw8PDw8PDw8PDw8PDQ4fDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PDw8PAA";
let vehicleShadowCache=null;
function vehicleShadowTexture(){
 if(vehicleShadowCache?.generation===glGeneration&&vehicleShadowCache.context===gl)return vehicleShadowCache.texture;
 const data=new Uint8Array(384*320*4),plane=384*320,bytes=atob(vehicleShadowRLE);let offset=0;
 for(let i=0;i<bytes.length;i++){const b=bytes.charCodeAt(i),run=(b>>4)+1,value=(b&15)*17;
  for(let j=0;j<run;j++,offset++)data[(offset%plane)*4+Math.floor(offset/plane)]=value;
 }
 if(offset!==data.length)throw Error('Invalid vehicle shadow atlas');
 const texture=gl.createTexture();gl.activeTexture(gl.TEXTURE3);gl.bindTexture(gl.TEXTURE_2D,texture);
 gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,384,320,0,gl.RGBA,gl.UNSIGNED_BYTE,data);
 gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);
 gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);
 gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);
 gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
 vehicleShadowCache={generation:glGeneration,context:gl,texture};return texture;
}
function vehicleShadowPose(w,t,car,cam,i){
 const p=carPose(t,car,cam);
 let axes,center;
 if(car.phys){axes=car.phys.basis;center=[p.a.x,p.a.y,p.a.z];}
 else{
  const base=bodyMount(t,car,0,0,0),basis=[[1,0,0],[0,1,0],[0,0,1]].map(axis=>p.mat(axis));
  const toWorld=v=>basis.map(axis=>dot(v,axis));
  const b=toWorld(base);center=[p.a.x+b[0],p.a.y+b[1],p.a.z+b[2]];
  axes=[[1,0,0],[0,1,0],[0,0,1]].map(axis=>toWorld(bodyMount(t,car,...axis).map((v,j)=>v-base[j])));
 }
 for(let j=0;j<3;j++){const axis=axes[j];w.u('shadow'+['X','Y','Z'][j]+'['+i+']',...axis,-dot(axis,center))}
}
function drawWorld(s,cam,drivers=s.cars){
 const profile=qualityProfile();
 if(scene.probe.res!==profile.streetProbe){
  for(const tex of scene.probe.maps)gl.deleteTexture(tex);gl.deleteFramebuffer(scene.probe.fbo);gl.deleteRenderbuffer(scene.probe.depth);
  scene.probe=makeStreetProbe()
 }
 const t=s.track,w=WP,n=t.N,{first,vbo,tile,signs,sun,illumination,probe}=scene;
 w.use();if(rtHybrid.active&&w===rtHybrid.programs?.world)w.u('rtEnabled',0);gl.bindBuffer(gl.ARRAY_BUFFER,vbo);
 for(let i=0;i<3;i++)w.a(['pos','shade','uv'][i],3,gl.FLOAT,false,36,12*i);
 for(const [unit,texture] of [[0,tile],[1,illumination.tex],[2,signs],[4,scene.sky],[7,scene.district||signs]]){
  gl.activeTexture(gl.TEXTURE0+unit);gl.bindTexture(gl.TEXTURE_2D,texture)
 }
 w.unit('vehicleShadowAtlas',3);gl.activeTexture(gl.TEXTURE3);gl.bindTexture(gl.TEXTURE_2D,vehicleShadowTexture());
 gl.activeTexture(gl.TEXTURE0);
 const sceneD=Number.isFinite(cam.sceneD)?cam.sceneD:s.me.d;
 const frame=t.view(sceneD);
 gl.activeTexture(gl.TEXTURE5);gl.bindTexture(gl.TEXTURE_CUBE_MAP,probe.maps[probe.read]);
 gl.activeTexture(gl.TEXTURE0);w.u('useStreet',0);
 w.u('sun',...sun);w.u('sunRoad',(sun[0]*frame.c-sun[2]*frame.s)/sun[1],(sun[0]*frame.s+sun[2]*frame.c)/sun[1]);
 w.u('realism',globalThis.worldRealismCandidate===false?0:1);w.u('worldDetail',pref.quality>=3?1:0);w.u('routeOpen',t.sprint?1:0);
 const rail=scene.railLight;
 w.u('railLight',rail[0],rail[1],pref.quality>=3&&!light&&railMobile?.matches===false?rail[2]:0);
 w.u('roadFrame',frame.c,frame.s,ang(t.view(sceneD+40).h-frame.h)/40,t.sprint?limit(sceneD,0,t.L):mod(sceneD,t.L));
 const visual=scene.visual||raceVisualProfile(s);w.u('state',visual.night,+(t.index===2),s.elapsed,s.me.turbo);w.u('hasSky',scene.sky?.available?1:0);
 w.u('raceWeather',visual.legacy?0:1,visual.cloud,visual.haze,visual.rain);w.u('raceSkyLow',...visual.low);w.u('raceSkyHigh',...visual.high);
 w.u('raceSkySeed',(visual.seed%100003)/997);w.u('raceExposure',visual.exposure);
 w.u('halfRoad',t.width);w.u('size',t.L);w.u('mirrorInfo',0,scene.seaLevel,0,0);
 gl.activeTexture(gl.TEXTURE6);gl.bindTexture(gl.TEXTURE_2D,signs);gl.activeTexture(gl.TEXTURE0);
 function camera(p,r,u,f,lens){
  w.u('origin',p.x,p.y,p.z);w.u('rt',...r);w.u('up',...u);w.u('fw',...f);w.u('lens',...lens)
 }
 function range(rows,start,len){
  if(t.sprint){const a=limit(start,0,n),b=limit(start+len,0,n);if(b>a)gl.drawArrays(gl.TRIANGLES,rows[a],rows[b]-rows[a]);return}
  const a=mod(start,n),b=a+min(n,len);
  gl.drawArrays(gl.TRIANGLES,rows[a],rows[min(n,b)]-rows[a]);
  if(b>n)gl.drawArrays(gl.TRIANGLES,rows[0],rows[b-n]-rows[0])
 }
 function scenery(start,len,showDetail=false){
  const bind=buffer=>{gl.bindBuffer(gl.ARRAY_BUFFER,buffer);
   for(let i=0;i<3;i++)w.a(['pos','shade','uv'][i],3,gl.FLOAT,false,36,12*i)};
  bind(vbo);gl.drawArrays(gl.TRIANGLES,0,scene.distantEnd);range(first,start,len);
  // Fine geometry only in the camera's near window; reflection/probe and Low use silhouettes.
  if(showDetail&&scene.geoVbo&&pref.quality>0&&!light){
   const at=floor(sceneD/4),lo=max(start,at-8),hi=min(start+len,at+(pref.quality>1?29:16));
   if(hi>lo){bind(scene.geoVbo);range(scene.geoFirst,lo,hi-lo)}
  }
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
   for(let i=0;i<8;i++)w.u('shadowCars['+i+']',9999,0,0,0);
   w.u('lightPower',0,0,0,0);w.u('rivalLampCount',0);camera(probe.p,...cubeViews[probe.face],[1,1,0,0]);
   scenery(floor(probe.at/4)-28,56);
   if(++probe.face===6){
    probe.face=0;probe.read=1-probe.read;gl.bindTexture(gl.TEXTURE_CUBE_MAP,probe.maps[probe.read]);
    gl.generateMipmap(gl.TEXTURE_CUBE_MAP);probe.available=true
   }
  }
  gl.bindFramebuffer(gl.FRAMEBUFFER,null);gl.viewport(0,0,screenEl.width,screenEl.height)
 }
 gl.activeTexture(gl.TEXTURE5);gl.bindTexture(gl.TEXTURE_CUBE_MAP,probe.maps[probe.read]);
 gl.activeTexture(gl.TEXTURE0);
 const distance=t.sprint?limit(sceneD,0,t.L):mod(sceneD,t.L),stretch=distance/t.L;
 const waterside=t.field?false:t.longRoute?['harbor','coast','bridge','river'].includes(t.sector(distance)):elevatedRoad(t,distance)||t.index!==1&&(stretch<.13||stretch>.91||stretch>.41&&stretch<.51);
 if(waterside&&!cam.grid&&!light&&pref.quality>0){
  const scale=profile.water/max(screenEl.width,screenEl.height);
  const mirror=mirrorTarget(scene,max(1,round(screenEl.width*scale)),max(1,round(screenEl.height*scale)));
  if(mirror.complete){
   // The camera and basis are reflected across the real water plane. Points
   // on that plane share screen coordinates in both views, including in bends.
   gl.activeTexture(gl.TEXTURE6);gl.bindTexture(gl.TEXTURE_2D,signs);gl.activeTexture(gl.TEXTURE0);
   gl.bindFramebuffer(gl.FRAMEBUFFER,mirror.fbo);gl.viewport(0,0,mirror.width,mirror.height);
   gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
   w.u('mirrorInfo',-1,scene.seaLevel,0,0);w.u('lightPower',0,0,0,0);w.u('rivalLampCount',0);
   for(let i=0;i<8;i++)w.u('shadowCars['+i+']',9999,0,0,0);
   const flip=axis=>[axis[0],-axis[1],axis[2]];
   camera({x:cam.p.x,y:2*scene.seaLevel-cam.p.y,z:cam.p.z},flip(cam.r),flip(cam.u),flip(cam.f),cam.lens);
   scenery(floor(distance/4)-(Number.isFinite(cam.sceneD)||cam.grid?floor(profile.waterScene/2):18),profile.waterScene+12);
   gl.bindFramebuffer(gl.FRAMEBUFFER,null);gl.viewport(0,0,screenEl.width,screenEl.height);
   gl.activeTexture(gl.TEXTURE6);gl.bindTexture(gl.TEXTURE_2D,mirror.tex);gl.activeTexture(gl.TEXTURE0);
   w.u('mirrorInfo',1,scene.seaLevel,1/screenEl.width,1/screenEl.height)
  }
 }
 // Level 2 is main-view asphalt only. Each draw starts at 0/1 for probes and water.
 if(pref.quality>=3&&!light&&railMobile?.matches===false&&!t.speedTrial)w.u('worldDetail',2);
 w.u('useStreet',probe.available&&pref.quality>0&&!light?1:0);
 vehicleLamps(w,s,cam);rivalVehicleLamps(w,s,cam,drivers);camera(cam.p,cam.r,cam.u,cam.f,cam.lens);
 // Keep the existing eight-shadow budget, but choose nearest visible cars
 // instead of permanently omitting the later roster slots. The player has priority.
 const casting=[s.me,...drivers.filter(c=>c!==s.me&&!c.offline).map(c=>({c,p:carPose(t,c,cam)}))
  .sort((a,b)=>Math.hypot(...a.p.v)-Math.hypot(...b.p.v)).map(v=>v.c)].slice(0,8);
 for(let i=0;i<8;i++){
  const car=casting[i],fade=cam.fades?.get(car);
  const y=car?car.y+car.ramp:0,height=fade?((1+y*1.4)/fade-1)/1.4:y;
  w.u('shadowCars['+i+']',car?car.x:9999,car?(t.sprint?limit(car.d,0,t.L):mod(car.d,t.L)):0,height,car?.model.i||0);
  if(car)vehicleShadowPose(w,t,car,cam,i);
 }
 // World geometry uses camera-space visibility instead of a moving arc window.
 // Larger distance envelopes preserve the original quality hierarchy. Merge
 // contiguous selected chunks to avoid issuing a draw per 32m section.
 const q=pref.quality,far=[365,500,675,860,1080][q]||500;
 const detailFar=[0,100,145,188,230][q]||0;
 const speed=max(0,s.me.v||0),pad=18+min(30,speed*.30);
 const cullPlanes=sceneCullPlanes(cam,pad);
 const bind=buffer=>{gl.bindBuffer(gl.ARRAY_BUFFER,buffer);
  for(let i=0;i<3;i++)w.a(['pos','shade','uv'][i],3,gl.FLOAT,false,36,12*i)};
 const drawChunks=(chunks,distance)=>{
  let start=-1,end=0;
  const flush=()=>{if(start>=0){gl.drawArrays(gl.TRIANGLES,start,end-start);start=-1}};
  for(const chunk of chunks){
   if(!sceneChunkVisible(chunk,cam,distance,pad,cullPlanes)){flush();continue}
   if(start<0)start=chunk.start;
   else if(chunk.start!==end){flush();start=chunk.start}
   end=chunk.start+chunk.count
  }
  flush()
 };
 if(rtHybrid.active&&w===rtHybrid.programs?.world)rtBind(w,cam,null);
 bind(vbo);gl.drawArrays(gl.TRIANGLES,0,scene.distantEnd);
 drawChunks(scene.chunks,far+pad);
 if(scene.geoVbo&&detailFar&&!light){bind(scene.geoVbo);drawChunks(scene.detailChunks,detailFar+pad)}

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
// A race can outlive both the GPU context and the network. Draw a temporary
// rear view from the small mesh already resident in RAM, using the same lens
// and plate mounts as the normal compatibility photographs.
const rescueTails=(()=>{
 let race=null,entries=new Map(),queue=Promise.resolve();
 const key=car=>car.model.i+'/'+car.livery.paint.toUpperCase();
 function clear(){race=null;entries=new Map();queue=Promise.resolve()}
 screenEl.addEventListener('webglcontextrestored',clear);
 function shade(colors,j,id,pigment,nx,ny,nz,z){
  const light=.48+.32*Math.max(0,.36*nx+.66*ny+.65*nz)+.21*Math.max(0,nz);
  const horizon=Math.max(0,1-Math.abs(2*nz*ny-.22)*5);
  if(id===1||id===12){
   const base=id===1?pigment:caliper,glint=8+20*horizon+12*Math.max(0,nz);
   const shadow=.74+.26*Math.min(1,z*1.8);
   for(let n=0;n<3;n++)colors[j+n]=Math.min(255,base[n]*light+glint)*shadow;
  }else if(id===8||id===9||id===13){
   colors[j]=id===8?216:id===9?224:252;colors[j+1]=id===8?236:id===9?28+15*light:132;
   colors[j+2]=id===8?255:id===9?32:34
  }else{
   const tone=id===10?20:id===28?15:id===2||id===15||id===22?26+24*horizon:
    id===6||id===7||id===27?72+80*horizon:id===20||id===26?172:31;
   colors[j]=tone*light;colors[j+1]=tone*light+2;colors[j+2]=tone*light+(id===2?11:5)
  }
 }
 const caliper=[219,38,21];
 async function draw(buf,entry,needed){
  const w=entry.own?320:192,h=Math.round(w*488/640),screen=plates.projection('tail',w,h,entry.id);
  const [vertices,indexCount]=new Uint32Array(buf,0,2),v=new DataView(buf,20,vertices*12);
  const indices=new Uint16Array(buf,20+vertices*12,indexCount);
  const pos=new Float32Array(vertices*3),colors=new Uint8ClampedArray(vertices*3);
  const rgb=parseInt(entry.paint.slice(1),16),pigment=[rgb>>>16,(rgb>>>8)&255,rgb&255];
  const pixels=new ImageData(w,h),out=new Uint32Array(pixels.data.buffer),depth=new Float32Array(w*h);
  // Recheck the clock only between batches. One active bake yields to input,
  // animation and decoding, even when several drivers lose their sprites.
  let deadline=performance.now()+3;
  async function breathe(){
   if(globalThis.scheduler?.yield)await globalThis.scheduler.yield();
   else await new Promise(done=>setTimeout(done,0));
   deadline=performance.now()+3
  }
  for(let i=0;i<vertices;i++){
   if(!(i%256)&&performance.now()>=deadline){await breathe();if(!needed())return}
   const at=i*12,x=v.getInt16(at,true)*.0001,y=v.getInt16(at+2,true)*.0001,z=v.getInt16(at+4,true)*.0001;
   const xy=screen(x,y,z),j=i*3;pos[j]=xy[0];pos[j+1]=xy[1];
   // At the tail lens the horizontal scale is proportional to inverse depth.
   // Interpolate it in screen space so large triangles cannot pierce the body.
   pos[j+2]=abs(x)>.0001?(w*.5-xy[0])/x:w*.5-screen(1,y,z)[0];
   let nx=v.getInt8(at+6)/127,ny=v.getInt8(at+7)/127,nz=v.getInt8(at+8)/127;
   if(ny*.9842+nz*.1771<0){nx=-nx;ny=-ny;nz=-nz}
   shade(colors,j,v.getUint8(at+9),pigment,nx,ny,nz,z)
  }
  for(let i=0;i<indexCount;i+=3){
   if(!(i%384)&&performance.now()>=deadline){await breathe();if(!needed())return}
   const a=indices[i]*3,b=indices[i+1]*3,c=indices[i+2]*3;
   const x=pos[a],y=pos[a+1],bx=pos[b]-x,by=pos[b+1]-y,cx=pos[c]-x,cy=pos[c+1]-y;
   const det=bx*cy-by*cx;if(Math.abs(det)<.006)continue;
   const x0=Math.max(0,Math.ceil(Math.min(x,pos[b],pos[c])-.5)),x1=Math.min(w-1,Math.floor(Math.max(x,pos[b],pos[c])-.5));
   const y0=Math.max(0,Math.ceil(Math.min(y,pos[b+1],pos[c+1])-.5)),y1=Math.min(h-1,Math.floor(Math.max(y,pos[b+1],pos[c+1])-.5));
   const zb=pos[b+2]-pos[a+2],zc=pos[c+2]-pos[a+2];
   for(let row=y0;row<=y1;row++){
    let u=((x0+.5-x)*cy-(row+.5-y)*cx)/det,vv=((row+.5-y)*bx-(x0+.5-x)*by)/det;
    for(let col=x0;col<=x1;col++,u+=cy/det,vv-=by/det){
     if(u<0||vv<0||u+vv>1)continue;
     const at=row*w+col,z=pos[a+2]+u*zb+vv*zc;if(z<depth[at])continue;
     const r=colors[a]+(colors[b]-colors[a])*u+(colors[c]-colors[a])*vv;
     const g=colors[a+1]+(colors[b+1]-colors[a+1])*u+(colors[c+1]-colors[a+1])*vv;
     const blue=colors[a+2]+(colors[b+2]-colors[a+2])*u+(colors[c+2]-colors[a+2])*vv;
     depth[at]=z;out[at]=0xff000000|((blue+.5)<<16)|((g+.5)<<8)|(r+.5)
    }
   }
  }
  if(!needed())return;
  const canvas=document.createElement('canvas');canvas.width=w;canvas.height=h;
  canvas.getContext('2d').putImageData(pixels,0,0);entry.image=canvas
 }
 function warm(cars){
  if(!sim)return;
  if(race!==sim){clear();race=sim}
  if(!meshData.size)return;
  const batch=entries;
  for(const car of [sim.me,...cars.filter(c=>c!==sim.me&&!c.dnf)]){
   const id=car.model.i,k=key(car),mesh=meshData.get('media/far'+id+'.bin');
   if(!mesh||entries.has(k))continue;
   const entry={id,paint:car.livery.paint,own:car===sim.me,image:null};entries.set(k,entry);
   const needed=()=>!ready&&entries===batch&&sim===race&&!(tails[id].naturalWidth&&
    (carlist[id].color.toLowerCase()===entry.paint.toLowerCase()||lacquer2D.frame(id,2,entry.paint)));
   queue=queue.then(async()=>{if(needed())await draw(await mesh,entry,needed)}).catch(()=>{})
  }
 }
 return {warm,frame:car=>entries.get(key(car))?.image,ensure:s=>{if(race!==s)warm(s.cars)}}
})();

function warmPlayers(cars){
 if(ready)return;
 rescueTails.warm(cars);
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
 // Longitudinal wear is constant within a texel column. Evaluate its
 // periodic terms once per column on a cold switch to the 2D renderer.
 const shade=new Float64Array(512*3);
 for(let x=0;x<512;x++){
  const u=abs(x/128-floor(x/128)-.5),wear=sin(x*.437)*.64+sin(x*2.816)*.32+(u>.136&&u<.268?-1.8:.9);
  const l=4*cos(x*.036)+2*cos(x*.137)+9;
  shade[x*3]=wear+(night?27+l*.3:52+.84*l);
  shade[x*3+1]=wear+(night?32+l*.3:54+.66*l);shade[x*3+2]=wear+(night?49+l*.5:61+.48*l)
 }
 for(let i=0;i<d.length;i+=4){
  const grain=(rnd(i+3)-.5)*8,x=((i>>>2)&511)*3;
  d[i]=grain+shade[x];d[i+1]=grain+shade[x+1];d[i+2]=grain+shade[x+2];d[i+3]=255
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
 const tinted=lacquer2D.frame(car.model.i,which,car.livery.paint);
 const standard=car.livery.paint.toLowerCase()===car.model.color.toLowerCase();
 let frame=tinted||(img.naturalWidth&&standard?img:null);
 if(!frame){
  // While another camera angle is loading, prefer the correct paint/model
  // tail photograph to the wrong stock colour. The full tint replaces it.
  const spare=s.mixedAI&&lacquer2D.frame(car.model.i,2,car.livery.paint)||rescueTails.frame(car);
  if(spare){frame=spare;which=2;img=tails[car.model.i]}
  else if(img.naturalWidth&&(!s.mixedAI||standard))frame=img
 }
 const w=q.k*(s.online&&car!==s.me?.83:1)*(which===2?3.72:abs(which-2)===2?5.01:4.65);
 const h=w*(img.naturalHeight||488)/(img.naturalWidth||640);
 return {a,q,which,frame,w,h}
}
// Place only the original sky and distant shore at the camera horizon. A
// changing chase pitch must never reveal the garage deck below the source crop.
function compatibilitySky(index,c,horizon){
 if(horizon<=0)return;
 if(!aux.bayImage){
  const img=aux.bayImage=new Image,source=getComputedStyle(bay).backgroundImage;
  img.src=source.slice(source.indexOf('(')+1,-1).replace(/^["']|["']$/g,'')
 }
 const img=aux.bayImage,night=index===1;
 if(!img.naturalWidth){
  const ramp=ctx.createLinearGradient(0,0,0,horizon);
  ramp.addColorStop(0,night?'#191932':'#24293e');ramp.addColorStop(1,night?'#604260':'#dc9177');
  ctx.fillStyle=ramp;ctx.fillRect(0,0,W,horizon+1);return
 }
 let sky=aux.baySky?.index===index?aux.baySky.image:null;
 if(!sky){
  sky=document.createElement('canvas');sky.width=1200;sky.height=410;
  const g=sky.getContext('2d');
  g.fillStyle=night?'#161d31':'#4a3a4b';g.fillRect(0,0,sky.width,sky.height);
  if(night)g.filter='brightness(.47) hue-rotate(248deg) saturate(1.35)';
  else if(index===2)g.filter='hue-rotate(-12deg) brightness(1.04)';
  g.drawImage(img,img.naturalWidth*.075,0,img.naturalWidth*.85,img.naturalHeight*.484,0,0,sky.width,376);
  // Reflect the distant waterfront for the first few metres before it blends
  // into the procedural sea. The garage portion of the photograph is unused.
  g.filter='none';g.save();g.translate(0,752);g.scale(1,-1);
  g.drawImage(sky,0,342,sky.width,34,0,342,sky.width,34);g.restore();
  const fade=g.createLinearGradient(0,376,0,410);fade.addColorStop(0,'transparent');fade.addColorStop(1,'black');
  g.globalCompositeOperation='destination-out';g.fillStyle=fade;g.fillRect(0,376,sky.width,34);
  aux.baySky={index,image:sky}
 }
 const scale=max((W+2)/sky.width,(horizon+2)/376,c.focus*2.5/sky.width);
 const width=sky.width*scale,height=sky.height*scale;
 ctx.drawImage(sky,-1+(W+2-width)*(.5+.23*sin(c.y)),horizon-376*scale,width,height+1)
}

// Cables reach both sides of a tower. Draw this distant structure before the
// road, including stays whose tower is behind the camera but whose anchor is
// ahead. Clip line endpoints against the camera plane prior to projection.
function compatibilityBridges(t,c,metres){
 const point=(d,x,h)=>c.view(t.view(d,x,h)),w=t.width,paint=t.index===2?'#a76752':'#918285';
 const project=v=>({x:c.origin+c.focus*v[0]/v[2],y:c.horiz-c.focus*v[1]/v[2],k:c.focus/v[2]});
 function member(a,b,diameter,color){
  const near=.8;
  if(a[2]<near&&b[2]<near)return;
  if(a[2]<near||b[2]<near){
   const u=(near-a[2])/(b[2]-a[2]),cut=[mix(a[0],b[0],u),mix(a[1],b[1],u),near];
   if(a[2]<near)a=cut;else b=cut
  }
  const A=project(a),B=project(b),dx=B.x-A.x,dy=B.y-A.y,length=hypot(dx,dy);if(length<.1)return;
  const nx=-dy/length,ny=dx/length,wa=max(.38,diameter*A.k*.5),wb=max(.38,diameter*B.k*.5);
  poly([{x:A.x+nx*wa,y:A.y+ny*wa},{x:B.x+nx*wb,y:B.y+ny*wb},
   {x:B.x-nx*wb,y:B.y-ny*wb},{x:A.x-nx*wa,y:A.y-ny*wa}],color)
 }
 const end=floor((metres+(light?190:260))/4),begin=floor((metres-70)/4);
 for(let i=end;i>=begin;i--){
  if(t.sprint&&(i<0||i>=t.N))continue;const id=mod(i,t.N),d=i*4;if(id%46!==20||!elevatedRoad(t,d+.01))continue;
  for(const q of [-1,1]){
   const at=o=>(w+o)*q,base=point(d,at(1.6),.5),elbow=point(d,at(3),13.5);
   member(base,elbow,1.80,paint);member(elbow,point(d,at(-4.6),40.5),1.24,paint);
   for(let j=1;j<=7;j++)for(const dir of [-1,1]){
    member(point(d,at(-1.8-j*.38),30.4+j*1.24),point(d+dir*(10+8*j),at(.22),1),.11,'#d1bcad')
   }
  }
  member(point(d,-7,35.4),point(d,7,35.4),1.17,paint)
 }
}
function fallbackRoad(s,c,group){
 const t=s.track,w=t.width,m=s.me,visual=raceVisualProfile(s),night=visual.night>.5,themeNight=t.index===1;
 rescueTails.ensure(s);
 const p=(d,x,h)=>c.project(t.view(d,x,h));
 const fixed=Number.isFinite(c.sceneD),sceneD=fixed?c.sceneD:m.d,base=light?40:qualityProfile().compat,extent=base+20;
 const tangent=t.view(sceneD),forward=c.f[0]*tangent.s+c.f[2]*tangent.c;
 const behind=fixed||c.grid?floor(extent/2):round(extent*(.50-.38*forward));
 let start=floor(sceneD/4)-behind;
 let cloud=c.horiz+c.focus*c.pitch,sky=max(0,cloud-3);
 let water=ctx.createLinearGradient(0,sky,0,H);
 water.addColorStop(0,night?'#482659':'#d58471');water.addColorStop(.07,night?'#252043':'#67506a');water.addColorStop(1,'#192132');
 ctx.fillStyle=water;ctx.fillRect(0,sky,W,H);
 if(visual.legacy)compatibilitySky(t.index,c,sky);else raceCompatibilitySky(s,c,sky,visual);
 for(let i=0;i<58;i++){ctx.fillStyle='#ffca8333';ctx.fillRect((i*137.11)%W,sky+rnd(i)*.26*H,W*.035,1)}
 const line=(a,b,weight,color)=>{if(!a||!b)return;ctx.beginPath();ctx.moveTo(a.x,a.y);ctx.lineTo(b.x,b.y);ctx.lineWidth=weight;ctx.strokeStyle=color;ctx.stroke()};
 compatibilityBridges(t,c,sceneD);
 let surf=slabTexture(night);
 const segments=Array.from({length:extent+1},(_,j)=>start+extent-j);
 if(fixed||c.grid||forward<.8)segments.sort((a,b)=>c.view(t.view(b*4+2))[2]-c.view(t.view(a*4+2))[2]);
 for(const i of segments){
  if(t.sprint&&(i<0||i>=t.N))continue;let a=i*4,b=a+4,ia=mod(i,t.N),f=ia/t.N,P=p(a,0,0);
  // The closest four-metre slab frequently crosses the camera. Clip its near
  // edge before projection instead of exposing the background below the HUD.
  if(!P||P.z<.65||!p(a,-w,0)||!p(a,w,0)){
   const visible=d=>{const m=p(d,0,0);return m&&m.z>=.65&&p(d,-w,0)&&p(d,w,0)};
   if(!visible(b))continue;
   let lo=a,hi=b;
   for(let j=0;j<8;j++){const mid=(lo+hi)*.5;if(visible(mid))hi=mid;else lo=mid}
   a=hi;P=p(a,0,0)
  }
  const segment=i*4+.01,bridge=elevatedRoad(t,segment);
  let city=t.longRoute?!bridge&&['city','harbor','village','river'].includes(t.sector(segment)):!bridge&&(f<.176||f>.895||themeNight||f>.51&&f<.71);
  const tunnel=isTunnel(t,segment);
  ctx.globalAlpha=limit(1.34-P.z*.0042,.29,1);
  function slab(x,X,y,Y,col){poly([p(a,x,y),p(a,X,Y),p(b,X,Y),p(b,x,y)],col)}
  for(let q of [-1,1]){
   const promenade=!t.longRoute&&t.index!==2&&(q<0&&ia<60||q>0&&abs(ia-t.N*.63)<41);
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
   if(!bridge&&!tunnel&&!city&&!night&&(t.longRoute?(['ridge','forest'].includes(t.sector(segment))||t.sector(segment)==='coast'&&q<0):q>0&&(f<.315||f>.41&&f<.51))){
    // Both edges use the height at their own distance. Adjacent four-metre
    // sections then meet, including when viewed from above on a jump.
    const side=t.longRoute?q:1,ridge=d=>[p(d,(w+.04)*side,-.65),p(d,16*side,.3+.42*sin(d*.035)),
     p(d,29*side,7.1+1.4*sin(d*.026)+.64*cos(d*.064)),p(d,47*side,19+3.2*sin(d*.024)+1.6*cos(d*.047))];
    const near=ridge(a),far=ridge(b),opacity=ctx.globalAlpha;
    ctx.globalAlpha=1;
    const haze=limit((P.z-50)/185,0,1),light=3.5*sin(a*.034);
    for(let k=0;k<3;k++){
     const l=light+10*haze+3*k;
     const earth='rgb('+round(63+l+12*haze)+','+round(68+l)+','+round(64+l+7*haze)+')';
     poly([near[k],near[k+1],far[k+1],far[k]],earth);
     if(near[k]&&near[k+1])line(near[k],near[k+1],2.8,earth)
    }
    ctx.globalAlpha=opacity;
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
  slab(-w,w,0,0,visual.rain?(night?'#1a2431':'#333d43'):night?'#252b3c':'#44454c');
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
   // Retain readably grounded silhouettes in the Canvas fallback, no close detail.
   if(bridge){
    slab((w+.57)*q,(w+.57)*q,.02,-1.32,'#716c65');
    slab((w+.55)*q,(w-2.76)*q,-1.32,-2.12,'#56544e');
    if(ia%14===0){
     const y=min(-10,-16.5-t.view(a).y);
     poly([p(a+.10,(w-2.44)*q,-1.35),p(a+1.35,(w-2.44)*q,-1.35),p(a+1.35,(w-2.44)*q,y),p(a+.10,(w-2.44)*q,y)],'#65625d');
    }
   }else if(tunnel){
    if(!isTunnel(t,segment-4)||!isTunnel(t,segment+4)){
     slab((w+.27)*q,(w+1.62)*q,8.98,8.98,'#74736a');
     slab((w+1.32)*q,(w+1.32)*q,-.10,9.23,'#66645d');
    }
   }else{
    slab((w+.41)*q,(w+.77)*q,.08,-.07,night?'#5f5d64':'#908372');
    slab((w+.78)*q,(w+1.32)*q,-.07,.06,night?'#32343c':'#6b6556');
   }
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
 ctx.globalAlpha=1;tyreContactFX.draw(s,c);
 for(let car of group){
  const view=compatibilityCar(s,c,car);if(!view)continue;
  const {a,q,which,frame,w,h}=view;
  ctx.save();ctx.translate(q.x,q.y);
  ctx.globalAlpha=c.fades?.get(car)??1;
  let ground=q.k*(.7+car.y),grad=ctx.createRadialGradient(0,0,0,0,0,1);
  grad.addColorStop(0,'#070911fa');grad.addColorStop(.69,'#090914e6');grad.addColorStop(1,'#08081900');
  ctx.save();ctx.translate(0,ground);ctx.scale(q.k*(1.6+abs(a)*.22),q.k*.46);ctx.fillStyle=grad;ctx.fillRect(-1,-1,2,2);ctx.restore();
  ctx.rotate(car.lean*.66);if(frame)ctx.drawImage(frame,-w*.5,-h*.566,w,h);
  else if(s.mixedAI){ // Loading placeholder: do not show a mismatched stock paint/plate.
   ctx.fillStyle=car.livery.paint;ctx.beginPath();ctx.moveTo(-w*.44,-h*.03);ctx.lineTo(-w*.34,-h*.32);ctx.lineTo(-w*.18,-h*.48);ctx.lineTo(w*.18,-h*.48);ctx.lineTo(w*.34,-h*.32);ctx.lineTo(w*.44,-h*.03);ctx.closePath();ctx.fill();
   if(w>65){ctx.fillStyle='#111b';ctx.fillRect(-w*.23,-h*.20,w*.46,h*.12);ctx.fillStyle='#fff';ctx.textAlign='center';ctx.font=Math.max(8,w*.09)+'px sans-serif';ctx.fillText(car.livery.plate,0,-h*.105)}
  }
  if(frame&&w>58){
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
 [.798,.58,2.374,.793,[-.172,.172],2.18],[.67,.728,2.22,.619,[0]],
 // The sixth value locates the light plane independently of the tailpipes.
 [.644,.651,2.2623,.227,[-.7038,.7038],2.276],[.749,.688,2.3925,.224,[-.8689,-.6558,.6558,.8689],2.352],
 [.795,.697,1.9932,.278,[-.113,.113],1.922],[.553,.689,2.3155,.354,[-.312,.312],2.229],
 [.61,.722,2.7538,.522,[-.4755,.4755],2.679]
,[1.082496503555641,0.8104622647732038,2.2143506880677433,0,[],2.2143506880677433],[0.6627388796233099,0.5434187620835788,2.12385,0.22559999999999997,[-0.47045,-0.39349999999999996],2.0508940444060793]];
const tagObstacles=new Map();
function messageBounds(){
 const boxes=[];
 for(const id of ['feat','centerMsg']){
  const el=$(id),message=el.textContent;
  if(!message)continue;
  let item=tagObstacles.get(id);
  if(!item||item.message!==message||item.width!==W||item.height!==H||item.left!==gameViewportLeft||item.top!==gameViewportTop){
   const r=el.getBoundingClientRect(),box={left:r.left-gameViewportLeft,right:r.right-gameViewportLeft,top:r.top-gameViewportTop,bottom:r.bottom-gameViewportTop};
   item={message,width:W,height:H,left:gameViewportLeft,top:gameViewportTop,box};tagObstacles.set(id,item)
  }
  boxes.push(item.box)
 }
 return boxes
}
function coversMessage(boxes,x,y,w,h){
 return boxes.some(rect=>x<rect.right+5&&x+w>rect.left-5&&y<rect.bottom+4&&y+h>rect.top-4)
}
// Loaded rear axle offset, half track and tread width (m), measured from the
// rear tyre groups in each car*.bin. These also serve the sprite renderer.
const rearContactRig=[
 [1.405,.897,.285],[1.305,.858,.269],[1.389,.904,.293],[1.385,.971,.279],[1.265,.832,.267],
 [1.315,.889,.289],[1.290,.842,.272],[1.278,.874,.271],[1.475,.902,.282],[1.436,.965,.291],
 [1.390,.797,.259],[1.155,.752,.205],[1.229,.773,.258],[1.310,.807,.266],[1.235,.792,.226],
 [1.429,.800,.234],[1.225,.803,.332],[1.325,.821,.247],[1.390,.847,.286],[1.335,.799,.274],
 [1.305,.986,.269],[1.389,1.065,.293],[1.265,.940,.267],[1.290,.923,.272],[1.475,.982,.282]
];
const tyreContactFX=(()=>{
 const capacity=64,points=Array.from({length:capacity},()=>({born:-100})),last=[null,null];
 const data=new Float32Array(capacity*12*8),quad=[0,1,2,2,1,3];
 const uploads=Array.from({length:capacity*2+1},(_,n)=>data.subarray(0,n*48));
 let owner,previousTime=-1,previousD=0,previousX=0,previousSlip=0,wasAir=false,landUntil=0;
 let tick=0,head=0,count=0,generation=-1,material,stream,tiles=[];
 function update(s){
  const m=s.me,now=s.elapsed,air=m.air>0||m.y>.02;
  const span=now-previousTime,delta=m.d-previousD,cheap=!ready||light||pref.quality===0;
  if(owner!==s||span<0||span>.20||abs(delta)>max(2,m.v*span*2+1)){
   for(const p of points)p.born=-100;
   last.fill(null);landUntil=0;head=0;tick=now;wasAir=air;
   previousTime=now;previousD=m.d;previousX=m.x;previousSlip=m.slip;owner=s
  }
  if(now===previousTime)return;
  if(wasAir&&!air&&m.v>8)landUntil=now+.10;
  const contact=!air&&!m.ramp;
  const slipSpeed=abs(sin(m.slip)*m.v-m.lateral*cos(m.slip));
  const slide=limit((slipSpeed-1.25)/10,0,1)*m.sliding;
  const landing=limit((landUntil-now)*10,0,1)*limit(-m.damper+.22,0,1);
  const level=max(slide,landing*.8);
  if(!contact||level<.045||m.v<6){last.fill(null);tick=now}
  else{
   const [axle,track,width]=rearContactRig[m.model.i],period=cheap?1/18:1/36;
   if(wasAir)tick=now;
   for(;tick<=now+1e-8;tick+=period){
    const k=limit((tick-previousTime)/span,0,1),yaw=mix(previousSlip,m.slip,k);
    const d=mix(previousD,m.d,k),x=mix(previousX,m.x,k);
    for(let i=0;i<2;i++){
     const off=(2*i-1)*track,at=d-axle*cos(yaw)-off*sin(yaw),lane=x-axle*sin(yaw)+off*cos(yaw);
     const road=s.track.view(at,lane),p=points[head];head=(head+1)%capacity;
     const old=last[i];
     p.mark=!!old&&!cheap&&slide>.10&&tick-old.born<period*1.6;
     if(p.mark){p.ax=old.x;p.ay=old.y;p.az=old.z}
     p.x=road.x;p.y=road.y+.018;p.z=road.z;p.at=at;p.lane=lane;
     p.vx=road.s*m.v*.64+road.c*(m.lateral*.46+off*1.5);
     p.vz=road.c*m.v*.64-road.s*(m.lateral*.46+off*1.5);
     p.vy=m.v*.64*road.g;p.width=width;p.power=level;p.born=tick;
     last[i]=p
    }
   }
  }
  previousTime=now;previousD=m.d;previousX=m.x;previousSlip=m.slip;wasAir=air
 }
 function prepare(){
  if(generation===glGeneration)return;
  generation=glGeneration;stream=null;material=null;
  try{
  material=program(`precision highp float;attribute vec4 point,shape;uniform vec4 lens;
   uniform vec3 origin,rt,up,fw,lampL,lampR;uniform float lampPower;
   varying mediump vec4 st;varying mediump float intensity,lit;
   void main(){vec3 v=point.xyz-origin;float z=dot(v,fw);st=shape;intensity=point.w;
   vec3 dl=point.xyz-lampL,dr=point.xyz-lampR;lit=lampPower/(1.+min(dot(dl,dl),dot(dr,dr)));
   gl_Position=vec4(vec2(dot(v,rt),dot(v,up))*lens.xy+z*lens.zw,z*.99993-.18,z);}`,
   `precision mediump float;varying mediump vec4 st;varying mediump float intensity,lit;uniform float night;uniform sampler2D asphalt;
   void main(){float wet=smoothstep(.27,.73,texture2D(asphalt,st.zw*vec2(.095,.037)).g);
   if(intensity<0.){gl_FragColor=vec4(.044,.039,.044,-intensity*(1.-smoothstep(.32,1.,abs(st.x)))*(.48+.44*texture2D(asphalt,st.zw*.87).g)*(1.-.68*wet));}
   else{vec2 p=st.xy; p.y+=.15*sin(p.x*4.+st.z*2.);
   float a=1.-smoothstep(.08,1.,dot(p,p));
   vec3 tint=mix(vec3(.70,.69,.66),vec3(.68,.72,.78),wet);
   tint=mix(tint,vec3(.78,.45,.46),night*lit*.8);
   gl_FragColor=vec4(tint,intensity*a*(.75+.25*sin(p.x*3.+p.y*2.+st.z))*(1.-.27*wet));}}`);
   stream=gl.createBuffer();if(!stream)throw Error("tyre buffer unavailable");
   gl.bindBuffer(gl.ARRAY_BUFFER,stream);gl.bufferData(gl.ARRAY_BUFFER,data.byteLength,gl.DYNAMIC_DRAW)
  }catch(error){material=null;console.warn("Tyre effects unavailable",error)}
 }
 function vertex(x,y,z,p,u,v,alpha){
  data[count++]=x;data[count++]=y;data[count++]=z;data[count++]=alpha;
  data[count++]=u;data[count++]=v;data[count++]=p.lane;data[count++]=p.at
 }
 function tile(night){
  if(tiles[+night])return tiles[+night];
  const tile=document.createElement('canvas');tile.width=tile.height=64;
  const g=tile.getContext('2d'),grad=g.createRadialGradient(30,35,2,32,32,31);
  const rgb=night?'161,141,148':'180,182,184';
  grad.addColorStop(0,'rgba('+rgb+',.95)');grad.addColorStop(.48,'rgba('+rgb+',.55)');grad.addColorStop(1,'rgba('+rgb+',0)');
  g.fillStyle=grad;g.fillRect(0,0,64,64);tiles[+night]=tile;return tile
 }
 function draw(s,cam){
  if(cam.grid||s.count>0||ready&&!material)return;
  update(s);count=0;
  const now=s.elapsed,night=raceVisualProfile(s).night>.5,cheap=!ready||light||pref.quality===0;
  for(let i=0;i<capacity;i++){
   const p=points[(head+i)%capacity],age=now-p.born;
   if(age<0||age>.62)continue;
   if(p.mark&&!cheap){
    const dx=p.x-p.ax,dz=p.z-p.az,w=p.width*.5/max(.02,hypot(dx,dz));
    for(const j of quad){
     const u=j%2?1:-1,end=j>1;
     vertex((end?p.x:p.ax)+dz*w*u,end?p.y:p.ay,(end?p.z:p.az)-dx*w*u,p,u,end?1:-1,-.36*p.power*(1-age/.62))
    }
   }
   if(age>.36)continue;
   const drift=age/(1+age*2),x=p.x+p.vx*drift,y=p.y+.13+p.vy*drift+age*1.8,z=p.z+p.vz*drift;
   const radius=.25+age*(2.9+p.power*.9),alpha=(cheap?.43:.34)*p.power*(1-age/.36);
   if(ready){
    for(const j of quad){
     const u=j%2?1:-1,v=j>1?1:-1,side=u*radius*1.23,h=v*radius*.72;
     vertex(x+cam.r[0]*side+cam.u[0]*h,y+cam.u[1]*h,z+cam.r[2]*side+cam.u[2]*h,p,u,v,alpha)
    }
   }else{
    const q=cam.project({x,y,z});if(!q||q.z<1.2)continue;
    const w=q.k*radius*1.23,h=q.k*radius*.72;
    ctx.globalAlpha=alpha;ctx.drawImage(tile(night),q.x-w,q.y-h,w*2,h*2)
   }
  }
  if(!ready){ctx.globalAlpha=1;return}
  if(!count)return;
  const g=material;g.use();gl.bindBuffer(gl.ARRAY_BUFFER,stream);
  gl.bufferSubData(gl.ARRAY_BUFFER,0,uploads[count/48]);
  g.a('point',4,gl.FLOAT,false,32,0);g.a('shape',4,gl.FLOAT,false,32,16);
  g.u('origin',cam.p.x,cam.p.y,cam.p.z);g.u('rt',...cam.r);g.u('up',...cam.u);g.u('fw',...cam.f);g.u('lens',...cam.lens);
  const car=s.me,road=s.track.view(car.d,car.x),mark=rearAnchors[car.model.i],heading=road.h+car.slip;
  const sn=sin(heading),cs=cos(heading),rear=mark[5]??mark[2]-.082;
  const lx=road.x-sn*rear,lz=road.z-cs*rear,ly=road.y-road.g*rear+car.y+car.ramp+mark[0];
  g.u('lampL',lx-cs*mark[1],ly,lz+sn*mark[1]);g.u('lampR',lx+cs*mark[1],ly,lz-sn*mark[1]);
  g.u('lampPower',car.braking||car.drift?.86:.26);
  g.u('night',+night);g.unit('asphalt',0);gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,scene.tile);
  gl.enable(gl.BLEND);gl.blendFuncSeparate(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA,gl.ZERO,gl.ONE);gl.depthMask(false);
  gl.drawArrays(gl.TRIANGLES,0,count/8);gl.depthMask(true);gl.disable(gl.BLEND)
 }
 return {draw,prepare}
})();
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
   const tail=mark[4],palette=nitroColors(car),length=1+.12*(nitroVisual(car)-1);
   for(const x of tail){
    const at=loc(x,mark[3],-mark[2]),tip=loc(x,mark[3]-.054,-mark[2]-.14-1.41*car.turbo*length);
    if(!at||!tip||at.z<1.7)continue;
    const w=at.k*(tail.length>2?.075:tail.length===1?.164:.106);
    glow(at.x,at.y,w*5.36,palette.glow,car.turbo*.86);
    ctx.fillStyle='rgba('+palette.jet+','+car.turbo+')';ctx.beginPath();ctx.moveTo(at.x-w,at.y);ctx.lineTo(at.x+w,at.y);
    ctx.lineTo(tip.x,tip.y+w*.57*sin(now*61));ctx.fill();
    glow(at.x,at.y,w*1.53,palette.core,car.turbo)
   }
  }
  for(let side of [-1,1]){
   let p=loc(side*mark[1],mark[0],-(mark[5]??(mark[2]-.082)));
   if(!p||p.z<2.4)continue;
   if(ready||car.drift||car.braking)glow(p.x,p.y,p.k*(car.drift||car.braking?.63:.378),'255,19,18',car.drift||car.braking?.68:.237);
  }
 }
 if(m.turbo>.04||m.v>72){
  ctx.save();ctx.translate(W/2,H*.42);ctx.scale(W,H);
  for(let i=0;i<44;i++){
   let f=mod(now*(1.5+rnd(i)*.75)+rnd(-i),1),ang=rnd(i+451)*TAU,r=.325+.298*f;
   let d=(.033+.119*m.turbo)*f;ctx.strokeStyle='rgba('+nitroColors(m).lines+','+(.086+.77*m.turbo)*f+')';ctx.lineWidth=.0006+rnd(i)*.0018;ctx.beginPath();ctx.moveTo(cos(ang)*r,sin(ang)*r);ctx.lineTo(cos(ang)*(r+d),sin(ang)*(r+d));ctx.stroke()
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
  if(car===s.me||car.dnf||(s.lapsTarget>1&&!s.track.sprint?mod(car.d-s.me.d+s.track.L/2,s.track.L)-s.track.L/2:car.d-s.me.d)>78||cam.fades?.has(car))continue;
  const p=cam.project(s.track.view(car.d,car.x,car.y+car.ramp+1.8));
  if(!p||p.x<0||p.x>W||p.y>H*.74)continue;
  const text=car.livery.plate+(car.offline?'  '+I18N.translate('離線'):'');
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
