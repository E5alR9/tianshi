precision highp float;
varying vec3 eye,nrm,p,local;
varying float mat;varying vec2 extUV;varying vec3 vDmg;uniform vec4 uCrack[2];uniform float uTorn; // 板金（TianshiDamage）
uniform sampler2D uExtTex;uniform vec4 uExtColor,uExtPBR;uniform vec3 uExtEmission;
uniform float uExternal,uExtSample,uExtPaint,uExtBlend,uExtFast;
float externalAlpha(){return uExternal>.5&&uExtBlend>.5?uExtColor.a*(uExtSample>.5?texture2D(uExtTex,extUV).a:1.):1.;}
uniform vec3 uPaint,uMotion,uSun;
uniform sampler2D uBadge;uniform vec4 uBadgeC[2],uBadgeU[2];uniform float uBadgeSoft;
uniform vec3 uRight,uUp,uLook,uAxle;
uniform vec4 uWheel,uProbe,uCamera,uCabinDisplay;
uniform vec2 uMood;
uniform vec4 uRaceVisual; // active, outdoor exposure, auto headlamp, distance fog
uniform vec3 uRaceHaze;
uniform float uRoadTrim,uDrlOff,uPane,uLined;
uniform sampler2D uStreet,uPlate,uGarageSky;
uniform samplerCube uLocalEnv,uStudioDiffuse,uStudioDoorEnv,uStudioRimEnv;
uniform float uStudioLocal;
uniform float uStudioShadow,uStudioShadowStep;
uniform float uHasLocal,uPhoto,uStudioHDR,uCinema,uDetailMesh,uPhysical,uGarageEnvHDR,uStudioSource;
float sat(float x){return clamp(x,0.,1.);}
float sq(float x){return x*x;}
float fresnel(float v){float a=1.-v;return a*a*a*a*a;}
// Two dielectric interfaces, IOR ~1.5. Glass reflects more at a grazing angle.
float paneFresnel(float v){float f=.04+.96*fresnel(v);return f*(2.-f);}
float glazingAlpha(float m,float v){
 if(m==2.&&uPane>.5)return uPane>1.5?.05+.55*paneFresnel(v):.42+.58*paneFresnel(v); // 看得到座艙的玻璃；2＝從車內往外看
 float a=externalAlpha();
 // Only validated source blend ranges already render the modeled cabin.
 // No geometric translucency is enabled on legacy vehicles.
 if(m==2.&&uExternal>.5&&uExtBlend>.5)a+=(1.-a)*paneFresnel(v);
 return a;
}
vec3 worldRay(vec3 r){
 float z=r.z*uCamera.w-r.y*uCamera.z;
 return vec3(r.x*uCamera.y+z*uCamera.x,r.y*uCamera.w+r.z*uCamera.z,-r.x*uCamera.x+z*uCamera.y);
}
// The eight original route probes are available while a new local capture fills,
// and throughout a race on the low quality setting.
vec3 streetSample(vec3 r,float phase){
 vec3 a=abs(r);float side;vec2 q;
 if(a.y>max(a.x,a.z)){
  side=r.y>0.?4.:5.;q=vec2(r.x,r.z*sign(r.y))/a.y;
 }else if(a.x>a.z){
  side=r.x>0.?1.:3.;q=vec2(-r.z*sign(r.x),-r.y)/a.x;
 }else{
  side=r.z>0.?0.:2.;q=vec2(r.x*sign(r.z),-r.y)/a.z;
 }
 vec2 uv=(vec2(side,0.)+.5+.488*q)*vec2(1./6.,.125);
 vec3 a0=texture2D(uStreet,uv+vec2(0.,floor(phase)*.125)).rgb;
 vec3 a1=texture2D(uStreet,uv+vec2(0.,mod(floor(phase)+1.,8.)*.125)).rgb;
 return mix(a0,a1,smoothstep(.05,.95,fract(phase)));
}
vec3 showroom(vec3 r,bool glass){
 float sky=smoothstep(-.08,.095,r.y),haze=exp(-max(r.y,0.)*2.9);
 vec3 floorLight=mix(vec3(.11,.13,.16),vec3(.33,.26,.22),smoothstep(-.9,.03,r.y));
 vec3 blue=mix(vec3(.36,.47,.65),vec3(.76,.58,.49),haze);
 vec3 env=mix(floorLight,blue,sky);
 float sill=smoothstep(-.06,.01,r.y)* (1.-smoothstep(.09,.18,r.y));
 env=mix(env,vec3(.091,.103,.143),sill*(.67+.24*r.x));
 // Broad canopy panels, ground and sky give each shoulder a continuous reflected edge.
 float upper=smoothstep(.27,.37,r.y)*(1.-smoothstep(.73,.90,r.y))*smoothstep(-.65,.10,r.x);
 float side=smoothstep(-.05,.035,r.y)*(1.-smoothstep(.08,.21,r.y))*smoothstep(.12,.90,-r.x);
 env+=vec3(.29,.31,.35)*upper+vec3(.34,.28,.21)*side;
 float window=exp(-sq((r.y+.095*r.x-.21)/.065))*(.5+.44*r.x);
 env+=vec3(.43,.41,.38)*window;
 if(uPhoto>.5){
  float angle=atan(r.x,r.z),elevation=atan(r.y,length(r.xz));
  vec2 uv=vec2(.51+.37*sin(angle+.31),2.*clamp(.471-elevation*.60,.018,.48));
  if(glass)uv.y=clamp(.86-.64*r.y,.08,.89);
  vec3 realSky=texture2D(uGarageSky,uv,1.05).rgb;
  if(glass)realSky=mix(realSky,vec3(dot(realSky,vec3(.25,.58,.17))),.36);
  env=mix(env,realSky*(.84+.25*upper),(glass?.76:.34)*sky);
 }
 return env;
}
// The garage retains the broad horizon and overhead strip lights of the V4
// set. Their reflection directions follow the panel normal as the player orbits.
float strip(float x,float center,float width){return max(0.,1.-abs(x-center)/width);}
vec3 studioLacquer(vec3 n,vec3 r,float facing,vec3 pigment,vec3 surroundings){
 float h=r.y+.115*r.x+.02,sky=smoothstep(-.02,.032,h);
 float falloff=strip(h,.07,.195),sill=strip(h-.032*sin(r.x*24.),.012,.093);
 float ceiling=strip(h-.102*r.x,.56,.044);
 float window=strip(r.x,-.68,.09)*smoothstep(.1,.7,h);
 vec3 reflected=mix(vec3(.09,.105,.14)+.09*strip(h,-.46,.08),
  mix(vec3(1.,.63,.43),vec3(.36,.49,.72),smoothstep(.02,.56,h)),sky);
 reflected+=vec3(.33,.32,.34)*falloff-vec3(.36,.34,.33)*sill;
 reflected+=vec3(.77,.84,.97)*(ceiling*.46+window*.46+strip(h,.20,.020)*.31);
 reflected=mix(reflected,surroundings,.26);
 vec3 light=normalize(vec3(-.55,.71,-.49));
 float key=.47+.49*dot(n,light),edge=pow(1.-facing,3.);
 vec3 hue=mix(pigment,pigment*pigment,.64);
 vec3 lacquer=mix(hue,pigment,key)*(.14+.76*key+.16*smoothstep(-.08,.07,h));
 lacquer*=1.-.20*strip(h,-.056,.11);
 lacquer+=pigment*(.14*strip(h,.166,.242)+.29*pow(max(key,0.),4.));
 lacquer+=reflected*(.18+.43*edge+.041*max(pigment.b,pigment.g));
 lacquer+=vec3(.80,.87,.98)*(.14*strip(h,.167,.058)+.064*strip(h,-.124,.053));
 lacquer+=vec3(1.,.96,.84)*(.15*ceiling+.36*pow(max(dot(r,light),0.),116.));
 return lacquer*(.60+.40*smoothstep(.08,.68,p.z));
}

// Film stage: finite area lights, directional fill, material-specific roughness,
// metal response and thin clearcoat. No uniform hemisphere wash over the car.
float hashStudio(vec3 x){return fract(sin(dot(x,vec3(127.1,311.7,74.7)))*43758.5453);}
float studioGrain(vec3 x){
 vec3 a=floor(x),f=fract(x);f=f*f*(3.-2.*f);
 return mix(mix(mix(hashStudio(a),hashStudio(a+vec3(1,0,0)),f.x),
   mix(hashStudio(a+vec3(0,1,0)),hashStudio(a+vec3(1,1,0)),f.x),f.y),
   mix(mix(hashStudio(a+vec3(0,0,1)),hashStudio(a+vec3(1,0,1)),f.x),
   mix(hashStudio(a+vec3(0,1,1)),hashStudio(a+vec3(1,1,1)),f.x),f.y),f.z);
}
vec3 studioWorld(vec3 v){
 vec3 r=v.x*uRight+v.y*uUp+v.z*uLook;r.z*=uWheel.w;return normalize(r);
}
// Unpolarized dielectric Fresnel for the source-authored opaque pane (IOR 1.5).
// At its real grazing angles Schlick underestimates the reflected energy.
float studioSourceDielectricF(float v){
 v=clamp(v,0.,1.);float g=sqrt(1.25+v*v);
 float rs=(g-v)/(g+v),rp=(v*(g+v)-1.)/(v*(g-v)+1.);
 return .5*rs*rs*(1.+rp*rp);
}
vec3 studioF(vec3 f0,float v){return f0+(1.-f0)*pow(1.-clamp(v,0.,1.),5.);}
float studioD(float nh,float r){float a=r*r,a2=a*a,d=nh*nh*(a2-1.)+1.;return a2/max(.0001,3.14159*d*d);}
float studioG(float nv,float nl,float r){float k=(r+1.)*(r+1.)*.125;return nv/(nv*(1.-k)+k)*nl/(nl*(1.-k)+k);}
// Karis analytic split-sum DFG: roughness-aware Fresnel for prefiltered env.
vec3 envSpec(vec3 f0,float nv,float r){vec4 q=r*vec4(-1.,-.0275,-.572,.022)+vec4(1.,.0425,1.04,-.04);float x=min(q.x*q.x,exp2(-9.28*nv))*q.x+q.y;vec2 ab=vec2(-1.04,1.04)*x+q.zw;return f0*ab.x+ab.y;}
float specOcc(float nv,float ao,float r){return clamp(pow(nv+ao,exp2(-16.*r-1.))-1.+ao,0.,1.);}
// Calibrated material properties from the original VANTA Blender project.
// Colour overrides remain selectable paint; the material itself stays metallic.
// Only the actual customizable paint role/source material, never glass, wheels or fixed stripes.
uniform float uPaintFinish;
bool customPaint(float m){return uExternal>.5?uExtPaint>.5:m==1.;}
void finishProps(float m,inout float metal,inout float rough,inout float coat){
 if(!customPaint(m)||uPaintFinish<.5)return;
 if(uPaintFinish<1.5){metal=.08;rough=.66;coat=.04;}
 else if(uPaintFinish<2.5){metal=.67;rough=.25;coat=.43;}
 else{metal=.25;rough=.29;coat=.76;}
}
vec3 finishPearl(float m,vec3 f0,float nv){
 if(!customPaint(m)||uPaintFinish<2.5)return f0;
 // Angle-dependent restrained dielectric interference reflection, never a stored-pigment change.
 float edge=pow(1.-clamp(nv,0.,1.),2.);
 return clamp(f0+mix(vec3(.017,.012,.005),vec3(.035,.012,.058),edge)*(.45+.55*edge),0.,1.);
}
// Revuelto 內裝和車尾的顏色（31～45），數字取自 v36 的 Blender 材質
void cabinProps(float m,out vec3 base,out float metal,out float rough,out float coat,out vec3 emission){
 metal=0.;rough=.45;coat=0.;emission=vec3(0.);
 if(m<31.5){base=vec3(.355,.142,.071);rough=.42;}
 else if(m<32.5)base=mix(vec3(.72,.52,.32),vec3(.05,.045,.042),smoothstep(1.2,4.,eye.z)); // 縫線不到 1 公釐，遠看會變成一顆顆白點，跟著距離淡掉
 else if(m<33.5){base=vec3(.56,.008,.013);metal=.43;rough=.23;}
 else if(m<34.5){base=vec3(.016,.075,.137);metal=.18;rough=.32;emission=base*.7;}
 else if(m<35.5){base=vec3(.62,.66,.70);metal=1.;rough=.17;} // 反射圖解析度低，太利會看到方格
 else if(m<36.5){base=vec3(.023,.027,.036);rough=.41;}
 else if(m<37.5){base=vec3(.025,.029,.038);rough=.68;}
 else if(m<38.5){base=vec3(.50,.012,.008);rough=.34;coat=.3;}
 else if(m<39.5){base=vec3(.30,.006,.008);metal=.35;rough=.25;coat=.3;emission=base*(.12+1.1*uWheel.y);}
 else if(m<40.5){base=vec3(.48,.78,.90);metal=.15;rough=.29;emission=base*1.1;}
 else if(m<41.5){base=vec3(.45,.49,.53);metal=.84;rough=.27;}
 else if(m<42.5){base=vec3(.085,.096,.115);metal=.74;rough=.31;}
 else if(m<43.5){base=vec3(.80,.25,.01);rough=.5;}
 else if(m<44.5){base=vec3(.61,.65,.71);metal=.94;rough=.17;}
 else{base=vec3(.185,.195,.215);rough=.38;}
}
float cabinShade(float m){return uLined>.5&&m!=1.&&m!=2.&&m!=35.&&abs(local.x)<(local.y<.35&&local.z>.45?.925:.80)&&local.y>-1.22&&local.y<.66&&local.z>.18&&local.z<1.12?1.:0.;}
void filmProps(float m,out vec3 base,out float metal,out float rough,out float coat,out vec3 emission){
 if(uExternal>.5){
  vec3 factor=uExtPaint>.5?pow(max(uPaint,vec3(.001)),vec3(2.2)):uExtColor.rgb;
  base=factor*(uExtSample>.5?pow(max(texture2D(uExtTex,extUV).rgb,vec3(0.)),vec3(2.2)):vec3(1.));
  metal=clamp(uExtPBR.x,0.,1.);rough=clamp(uExtPBR.y,.045,1.);coat=clamp(uExtPBR.z,0.,1.);emission=uExtEmission;
  if(uExtPaint>.5&&(uMotion.z<.5||uExtFast<.5)){metal=min(metal,.35);rough=max(rough,.32);coat=max(coat,.9);}
  if(m==9.)emission*=1.+1.65*uWheel.y;
  finishProps(m,metal,rough,coat);
  return;
 }
 if(m>30.5){cabinProps(m,base,metal,rough,coat,emission);return;}
 base=vec3(.012,.016,.023);metal=.46;rough=.24;coat=.21;emission=vec3(0.);
 if(m==1.){base=pow(max(uPaint,vec3(.001)),vec3(2.2));metal=.68;rough=.21;coat=.48;finishProps(m,metal,rough,coat);}
 else if(m==2.){base=vec3(.004,.008,.018);metal=.21;rough=.115;coat=.52;}
 else if(m==4.){base=vec3(.021,.024,.036);metal=.50;rough=.26;coat=.36;}
 else if(m==5.){base=vec3(.003,.003,.005);metal=0.;rough=.56;coat=0.;}
 else if(m==6.){base=vec3(.718,.79,.87);metal=.99;rough=.138;coat=0.;}
 else if(m==7.){base=vec3(.332,.345,.37);metal=.93;rough=.235;coat=.33;}
 else if(m==8.){base=vec3(.68,.88,1.);metal=.14;rough=.112;coat=0.;emission=base*3.51*(uMotion.z>.5&&uRaceVisual.x>.5?mix(.17,1.,uRaceVisual.z):1.);}
 else if(m==9.){base=vec3(1.,.012,.002);metal=.23;rough=.18;coat=.4;emission=base*(.72+1.6*uWheel.y);}
 else if(m==10.){base=vec3(.014,.015,.018);metal=0.;rough=.517;coat=0.;}
 else if(m==11.){base=vec3(.194,.197,.205);metal=.78;rough=.39;coat=0.;}
 else if(m==12.){base=vec3(1.,.056,.005);metal=.4;rough=.19;coat=.54;}
 else if(m==13.){base=vec3(1.,.18,.014);metal=.15;rough=.26;coat=0.;emission=base*1.5;}
 else if(m==14.){base=vec3(.01,.015,.02);metal=.43;rough=.113;coat=.32;}
 else if(m==15.){base=vec3(.033,.08,.15);metal=.67;rough=.09;coat=.53;}
 else if(m==16.){base=vec3(.002,.003,.005);metal=.18;rough=.58;coat=0.;}
 else if(m==17.){base=vec3(.236,.237,.24);metal=.14;rough=.46;coat=0.;}
 else if(m==18.){base=vec3(.007,.007,.009);metal=0.;rough=.58;coat=0.;}
 else if(m==19.){base=vec3(.023,.024,.027);metal=.12;rough=.56;coat=0.;}
 else if(m==20.){base=vec3(.88,.87,.86);metal=.12;rough=.32;coat=0.;}
 else if(m==22.){base=vec3(.037,.053,.086);metal=.7;rough=.125;coat=.48;}
 else if(m==25.){base=vec3(.008,.01,.014);metal=.28;rough=.44;coat=0.;}
 else if(m==26.){base=vec3(.84,.86,.875);metal=.08;rough=.35;coat=0.;emission=base*.31;}
 else if(m==27.){base=vec3(.38,.405,.438);metal=.76;rough=.265;coat=0.;}
}
// Local weathering: accumulation depends on the material and its physical
// position, not a screen-space noise overlay. Clearcoat stays clean above the sills.
vec2 livedSurface(float m){
 vec3 q=local;
 float grain=studioGrain(q*vec3(52.,74.,63.));
 float broad=studioGrain(q*vec3(7.8,14.,19.));
 if(m==1.||m==12.){
  float side=smoothstep(.45,.92,abs(q.x));
  float below=1.-smoothstep(.16,.48,q.z);
  float nearAxle=exp(-min(sq((q.y+uAxle.x)/.48),sq((q.y-uAxle.y)/.55)));
  float sill=side*below;
  // Wheel spray on lower rocker panels, light discontinuous film near axles;
  // painted upper panels remain glossy and largely clean.
  return vec2(sill*(.015+.068*broad+.045*nearAxle*grain),.025*(grain-.5)+.022*broad);
 }
 if(m==10.)return vec2(.05+.17*broad,.045*(grain-.5)+.045*broad);
 if(m==6.||m==7.||m==11.||m==27.){
  float lathe=.5+.5*sin(length(q.yz)*360.+broad*4.);
  return vec2(.02+.045*lathe*broad,.035*(grain-.5)+.045*lathe);
 }
 if(m==4.||m==16.||m==19.)return vec2(.018+.035*broad,.03*(grain-.5)+.075*broad);
 if(m==2.||m==15.||m==22.)return vec2(0.,.011*(grain-.5));
 return vec2(0.);
}
void applyLivedSurface(float m,vec2 cond,inout vec3 base,inout float rough,inout float coat){
 if(m==1.||m==12.){base=mix(base,vec3(.064,.050,.040),cond.x);coat*=1.-.7*cond.x;}
 else if(m==10.)base*=1.+cond.x*.45;
 else if(m==6.||m==7.||m==11.||m==27.)base*=1.-cond.x;
 else if(m==4.||m==16.||m==19.)base*=1.+cond.x;
 rough=clamp(rough+cond.y,.085,.95);
}
// Existing garage key-light depth map. World-space axes match shadowPass;
// physically transformed vehicle positions are unchanged in showroom.
float studioShadowTap(vec2 uv,float z,float bias){
 vec2 d=texture2D(uStreet,uv).rg;return step(d.x+d.y/255.+bias,z);
}
float studioKeyVisibility(vec3 pos,float cosLight){
 if(uStudioShadow<.5)return 1.;
 vec3 d=pos-vec3(-3.,-1.6,5.9);
 vec2 uv=.5+vec2(dot(d,vec3(0.470588235,-0.882352941,0.000000000)),dot(d,vec3(0.764497028,0.407731748,0.499298624)))*.109;
 float z=dot(d,vec3(0.440557609,0.234964058,-0.866429965))/20.;
 if(any(lessThan(uv,vec2(.005)))||any(greaterThan(uv,vec2(.995))))return 1.;
 // 12–33 mm depth bias: protect grazing and low-resolution quantized faces.
 float bias=.0006+.00105*(1.-cosLight);
 // A broad key emitter creates a soft edge. This central shadow map cannot
 // represent its entire penumbra, so preserve partially incident radiance.
 float radius=max(uStudioShadowStep*2.,.0028);
 float occ=studioShadowTap(uv,z,bias)*.32;
 occ+=studioShadowTap(uv+vec2(radius,0.),z,bias)*.17;
 occ+=studioShadowTap(uv-vec2(radius,0.),z,bias)*.17;
 occ+=studioShadowTap(uv+vec2(0.,radius),z,bias)*.17;
 occ+=studioShadowTap(uv-vec2(0.,radius),z,bias)*.17;
 return 1.-.63*occ;
}
// Actual authored VANTA frame-59 rectangular emitters, in the same local metres.
float studioRectCDF(float x){return x*inversesqrt(1.+x*x);}
float studioRectCoverage(vec2 q,vec2 halfSize,float width){
 vec2 a=(halfSize-q)/max(.015,width),b=(halfSize+q)/max(.015,width);
 return clamp(.25*(studioRectCDF(a.x)+studioRectCDF(b.x))*(studioRectCDF(a.y)+studioRectCDF(b.y)),0.,1.);
}
void studioSourceLamp(int i,out vec3 pos,out vec3 axisU,out vec3 axisV,out vec3 radiance,out float area){
 if(i==0){pos=vec3(-3.,-1.6,5.9);axisU=vec3(.47059,-.88235,0.)*2.55;axisV=vec3(.76450,.40773,.49930)*.65;radiance=vec3(.84,.915,1.)*(700./485.);}
 else if(i==1){pos=vec3(4.4,.2,3.8);axisU=vec3(-.04541,.99897,0.)*2.4;axisV=vec3(-.58717,-.02669,.80902)*.31;radiance=vec3(.8,.91,1.)*(510./485.);}
 else if(i==2){pos=vec3(.1,-5.9,1.76);axisU=vec3(.99986,.01695,0.)*3.;axisV=vec3(-.00354,.20879,.97795)*.125;radiance=vec3(.62,.86,1.)*(208./485.);}
 else{pos=vec3(-1.,5.,2.);axisU=vec3(-.98058,-.19612,0.)*3.;axisV=vec3(.05872,-.29358,.95413)*.65;radiance=vec3(.072,.351,.99)*(910./485.);}
 area=4.*length(axisU)*length(axisV);
}
// Four Gauss points of a uniformly luminous rectangular area emitter.
 // rgb already carries the actual source total watts /485. Lambert emission
 // and Lambert BRDF each divide by pi; use the common exposure calibration
 // derived from native diffuse-direct passes (~.96-.99 measured/analytic).
 vec3 studioSourceDiffuse(vec3 P,vec3 n,vec3 pos,vec3 U,vec3 W,vec3 rgb){
  vec3 face=normalize(cross(U,W));if(dot(face,-pos)<0.)face=-face;
  float integral=0.;
  for(int k=0;k<4;k++){
   vec3 q=pos+U*(k==0||k==2?-.57735:.57735)+W*(k<2?-.57735:.57735);
   vec3 delta=q-P;float d2=max(.10,dot(delta,delta));vec3 l=delta*inversesqrt(d2);
   integral+=max(0.,dot(n,l))*max(0.,dot(face,-l))/d2;
  }
  return rgb*integral*(485.*.25/(3.14159265*3.14159265));
 }
 vec3 studioSourceAreaSpec(vec3 P,vec3 ray,vec3 pos,vec3 U,vec3 W,vec3 radiance,float area,vec3 F,float Fc,float rough){
 vec2 halfSize=vec2(length(U),length(W));vec3 u=U/halfSize.x,w=W/halfSize.y,normal=normalize(cross(u,w));
 if(dot(normal,-pos)<0.)normal=-normal;
 float denom=dot(ray,normal);
 if(denom>=-.0001)return vec3(0.);
 float t=dot(pos-P,normal)/denom;if(t<=0.)return vec3(0.);
 vec3 x=P+ray*t-pos;vec2 xy=vec2(dot(x,u),dot(x,w));
 float base=studioRectCoverage(xy,halfSize,t*rough*rough);
 float coat=studioRectCoverage(xy,halfSize,t*.01);
 return radiance/max(.02,area)*(base*F*(1.-Fc)+coat*Fc);
}

// 4x4 Gauss-Legendre rectangular source integral of the GGX base lobe.
// Integrates P/(pi*A), physical emitter/surface cosine and inverse square.
// Narrow smooth lobes use the analytic area projection instead of point alias.
float sourceGLNode(int i){return i==0?-.8611363116:i==1?-.3399810436:i==2?.3399810436:.8611363116;}
float sourceGLWeight(int i){return i==0||i==3?.1739274226:.3260725774;}
vec3 studioSourceBaseGGX(vec3 P,vec3 n,vec3 v,vec3 pos,vec3 U,vec3 W,vec3 power,vec3 f0,float rough){
 vec3 face=normalize(cross(U,W));if(dot(face,-pos)<0.)face=-face;
 float nv=max(.015,dot(n,v));
 vec3 result=vec3(0.);
 for(int i=0;i<4;i++)for(int j=0;j<4;j++){
  vec3 q=pos+U*sourceGLNode(i)+W*sourceGLNode(j);
  vec3 dl=q-P;float d2=max(.10,dot(dl,dl));vec3 l=dl*inversesqrt(d2);
  float nl=max(0.,dot(n,l)),emit=max(0.,dot(face,-l));
  if(nl>0.&&emit>0.){
   vec3 h=normalize(l+v);float nh=max(0.,dot(n,h)),vh=max(0.,dot(v,h));
   vec3 F=studioF(f0,vh);float G=studioG(nv,nl,rough);
   float D=studioD(nh,rough);
   result+=F*(D*G/(4.*nv))*emit/d2*sourceGLWeight(i)*sourceGLWeight(j);
  }
 }
 return result*power*(485./3.14159265);
}
#ifdef TIANSHI_NATIVE_GLASS_AA
// 64 deterministic Hammersley GGX half vectors per lobe.
// Integrates actual finite area source radiance, Smith height-correlated
// masking and authored dielectric Fresnel. No view/screen gain.
float studioRadical64(float x){
 float r=0.,f=.5;
 for(int b=0;b<6;b++){r+=mod(x,2.)*f;x=floor(x*.5);f*=.5;}
 return r+.5/64.;
}
// The uniform unit-disk marginal integral. Each NDF importance sample owns
// a finite solid-angle footprint; project its two local derivatives onto
// the actual area emitter axes, avoiding staircase highlights from hard hits.
float studioDiskCDF(float x){
 x=clamp(x,-1.,1.);return .5+(asin(x)+x*sqrt(max(0.,1.-x*x)))/3.14159265359;
}
float studioSourceSampleCoverage(vec3 l,vec3 face,float den,vec3 h,vec3 v,float vh,float dis,vec3 x,vec3 axis,float halfSize,float angularRadius){
 vec3 A=axis-face*(dot(l,axis)/den);
 vec3 grad=2.*dis*(dot(A,h)*v+vh*A);grad-=dot(grad,h)*h;
 float radius=max(.0000001,angularRadius*length(grad)),coord=dot(x,axis);
 return studioDiskCDF((halfSize-coord)/radius)-studioDiskCDF((-halfSize-coord)/radius);
}
vec3 studioSourceGlassGGX(vec3 P,vec3 n,vec3 v,vec3 pos,vec3 U,vec3 W,vec3 power,vec3 base,float metal,float rough){
 vec3 face=normalize(cross(U,W));if(dot(face,-pos)<0.)face=-face;
 vec2 hs=vec2(length(U),length(W));vec3 axisU=U/hs.x,axisV=W/hs.y;
 vec3 tangent=normalize(cross(abs(n.z)<.99?vec3(0.,0.,1.):vec3(0.,1.,0.),n)),bitangent=cross(n,tangent);
 float nv=max(.0001,dot(n,v)),alpha=rough*rough,a2=alpha*alpha;
 vec3 result=vec3(0.);
 for(int k=0;k<64;k++){
  float phi=6.28318530718*(float(k)+.5)/64.,xi=studioRadical64(float(k));
  float t=alpha*sqrt(xi/(1.-xi)),nh=inversesqrt(1.+t*t),sinH=t*nh;
  vec3 h=nh*n+sinH*(cos(phi)*tangent+sin(phi)*bitangent);float vh=dot(v,h);
  vec3 l=2.*vh*h-v;float nl=dot(n,l),den=dot(l,face);
  if(vh>0.&&nl>0.&&den<-.00001){
   float dis=dot(pos-P,face)/den;
   if(dis>0.){
    vec3 x=P+l*dis-pos;
    // GGX NDF density D(h)*n.h. One of 64 equal-probability samples
    // represents 1/(64*pdf) steradians in half-vector space.
    float dd=nh*nh*(a2-1.)+1.;
    float angularRadius=inversesqrt(64.*a2*nh/(dd*dd));
    float coverage=studioSourceSampleCoverage(l,face,den,h,v,vh,dis,x,axisU,hs.x,angularRadius)*studioSourceSampleCoverage(l,face,den,h,v,vh,dis,x,axisV,hs.y,angularRadius);
    if(coverage>0.){
     float G=2.*nv*nl/(nl*sqrt(a2+(1.-a2)*nv*nv)+nv*sqrt(a2+(1.-a2)*nl*nl));
     vec3 F=mix(vec3(studioSourceDielectricF(vh)),studioF(base,vh),metal);
     result+=F*(G*vh/(nv*nh))*coverage;
    }
   }
  }
 }
 return result*(power*(485./3.14159265)/(64.*4.*hs.x*hs.y));
}
#endif
vec3 studioDecode(vec4 tex){return uGarageEnvHDR>1.5?tex.rgb:uGarageEnvHDR>.5?tex.rgb*tex.a*8.:pow(tex.rgb,vec3(2.2))*1.7;}

float studioProbeWeight(vec3 point,vec3 origin,float radius){
 float d=length(point-origin),t=max(0.,1.-d/radius);
 return t*t/max(.0001,d*d);
}
vec3 studioProbeRadiance(vec3 ray,float lod){
 vec3 value=studioDecode(textureCube(uLocalEnv,ray,lod));
 if(uStudioSource>.5&&uStudioLocal>.5){
  float wd=studioProbeWeight(p,vec3(0.90963035,-0.25648538,0.55610406),0.98974084);
  float wr=studioProbeWeight(p,vec3(0.97553840,-1.49325667,0.38120441),1.25081453);
  float wc=1./max(.0001,dot(p-vec3(0.,0.,.85),p-vec3(0.,0.,.85)));
  // Source has asymmetrical light colors. Never mirror an unmeasured probe.
  // Compact support naturally vanishes before reaching opposite side.
  if(wd>0.||wr>0.)value=(value*wc+textureCube(uStudioDoorEnv,ray,lod).rgb*wd+textureCube(uStudioRimEnv,ray,lod).rgb*wr)/(wc+wd+wr);
 }
 return value;
}
vec3 studioFinish(vec3 N,vec3 V,vec3 R,float m,vec3 existing){
 vec3 n=studioWorld(N),v=studioWorld(V),r=studioWorld(R);
 float nv=max(.035,dot(n,v)),fine=studioGrain(p*105.),macro=studioGrain(p*8.);
 float rough=.32,metal=0.;vec3 base=vec3(.023,.028,.033),f0=vec3(.04);
 bool painted=m==1.||m==12.,glass=m==2.||m==15.||m==22.,rubber=m==10.,metallic=m==6.||m==7.||m==27.;
 float coat=0.;vec3 sourceEmission=vec3(0.);
 if(uExternal>.5||m>30.5){filmProps(m,base,metal,rough,coat,sourceEmission);f0=mix(vec3(.04),base,metal);}
 else if(painted){
  vec3 pigment=m==12.?vec3(.93,.092,.039):uPaint;
  base=pow(pigment,vec3(2.2))*.80+.008;
  // A low-frequency orange-peel roughness field and a restrained, clean lower-sill dust film.
  float lower=(1.-smoothstep(.13,.48,p.z))*smoothstep(.40,.82,abs(p.x));
  base=mix(base,vec3(.075,.064,.057),lower*(.025+.085*macro));
  rough=.22+.13*macro+.035*(fine-.5);metal=.58;coat=.70;
  f0=mix(vec3(.04),base,metal);
 }else if(glass){
  base=vec3(.005,.008,.012);rough=.105+.045*macro;metal=0.;coat=.63;
  f0=vec3(.045,.055,.065);
 }else if(rubber){
  float radial=length(local.yz)/max(.05,uAxle.z);
  float shoulder=smoothstep(.87,.98,radial);
  float circum=atan(local.z,local.y);
  float tread=smoothstep(.20,.55,abs(sin(circum*47.+local.x*95.)));
  base=vec3(.015,.017,.019)*(1.+.22*macro+.09*fine-.18*tread*shoulder);
  rough=.78+.10*macro;f0=vec3(.021);
 }else if(metallic){
  float milling=sin(length(local.yz)*540.+local.x*110.)*.034;
  base=vec3(.27,.29,.32)*(.70+.39*macro+milling);
  if(m==7.)base*=.77;
  rough=.25+.16*macro;metal=.88;f0=mix(vec3(.04),base,metal);
 }else if(m==11.){
  base=vec3(.13,.14,.15);rough=.43;metal=.77;f0=mix(vec3(.04),base,metal);
 }else if(m==8.||m==9.||m==13.){
  vec3 e=m==8.?vec3(.70,.87,1.):m==13.?vec3(1.,.27,.015):vec3(1.,.035,.019);
  if(uCinema>.5){vec3 eb,ee;float em,er,ec;filmProps(m,eb,em,er,ec,ee);return ee*(.80+.20*nv);}
  return e*(m==8.?3.2:m==9.?1.25:1.8)*(.62+.38*nv);
 }else if(m==20.||m==26.){
  base=vec3(.55,.58,.63);rough=.27;metal=.8;f0=mix(vec3(.04),base,metal);
 }else{
  base=vec3(.018,.022,.028)*(.82+.27*macro+.07*fine);
  rough=.55+.19*macro;f0=vec3(.04);
 }
 if((uCinema>.5||uStudioSource>.5)&&uExternal<.5){vec3 emission;filmProps(m,base,metal,rough,coat,emission);f0=mix(vec3(.04),base,metal);if(m==1.)rough+=.018*(fine-.5);}
 // A light solid pigment is not polished silver. Use the authored Snow
 // dielectric-like base (.12 metal/.32 rough) and Vermilion pigment
 // (.40 metal/.19 rough/.54 coat) as finish bounds, while keeping the
 // chosen RGB unchanged in hue and retaining the actual liquid-silver finish.
 if(uStudioSource>.5&&m==1.&&uExternal<.5){
  float hi=max(max(uPaint.r,uPaint.g),uPaint.b),lo=min(min(uPaint.r,uPaint.g),uPaint.b);
  float chroma=hi-lo;
  float white=smoothstep(.93,.985,lo)*(1.-smoothstep(.025,.08,chroma));
  float pigment=smoothstep(.12,.55,chroma);
  base*=mix(1.,.88,white);
  metal=mix(mix(metal,.12,white),.40,pigment);
  rough=mix(mix(rough,.32,white),.19,pigment);
  coat=mix(coat,.54,pigment);
 }
 finishProps(m,metal,rough,coat);
 applyLivedSurface(m,livedSurface(m),base,rough,coat);
 if(painted||metallic||m>30.5||uCinema>.5||uExternal>.5||uStudioSource>.5)f0=mix(vec3(.04),base,metal);
 f0=finishPearl(m,f0,nv);
 vec3 c=base*(.15+.12*max(n.z,0.))*(rubber?.86:1.);
 vec3 coatF=studioF(vec3(.04),nv);
 if(uStudioSource>.5&&m==2.&&uExternal<.5)coatF=vec3(studioSourceDielectricF(nv));
 vec4 envTex=textureCube(uLocalEnv,r,uStudioSource>.5?rough*7.:rough*6.);
 vec4 sharpTex=textureCube(uLocalEnv,r,uStudioSource>.5?.7:.45+1.2*macro);
 vec3 env=uStudioSource>.5?studioProbeRadiance(r,rough*7.):studioDecode(envTex);
 vec3 sharp=uStudioSource>.5?studioProbeRadiance(r,.7):uGarageEnvHDR>1.5?sharpTex.rgb:uGarageEnvHDR>.5?sharpTex.rgb*sharpTex.a*8.:pow(sharpTex.rgb,vec3(2.2))*2.;
 vec3 F=studioF(f0,nv);
 if(uStudioSource>.5&&m==2.&&uExternal<.5)F=mix(vec3(studioSourceDielectricF(nv)),studioF(base,nv),metal);
 // Real geometry is present in the captured environment. Stronger reflected
 // area-light shapes occur only where the normal reflects those lights.
 float Fc=coatF.x*coat;
 // Source PBR: metallic surfaces have no diffuse blanket. Normal-facing broad
 // room radiance provides approximate irradiance, and the split-sum reflection
 // supplies the remaining metal/clearcoat energy. No fixed texture/pigment.
 float nativeKd=m==1.?(1.-(.04+.96/21.))*(1.-(.04+.96/21.)):(1.-Fc);
 if(uStudioSource>.5)c=base*(1.-metal)*nativeKd*textureCube(uStudioDiffuse,n).rgb;
 c=c*(uStudioSource>.5?1.:(1.-Fc))+env*envSpec(f0,nv,rough)*(1.-Fc)+sharp*Fc;
 if(glass&&uStudioSource<.5)c+=sharp*(.09+.23*pow(1.-nv,3.));
 if(m==2.&&uExternal<.5&&uStudioSource<.5){
  // Legacy tinted glazing remains an opaque shell until a real cabin is
  // verified. Retain finite-area lighting; a laminated pane returns a
  // small second-interface reflection and a low-luminance tinted backing.
  float pane=paneFresnel(nv);
  c+=(env*(.105+.21*pane)+sharp*(.058+.105*pane))*vec3(.90,.97,1.);
  c+=vec3(.014,.024,.036)*(1.-pane)*(.80+.20*macro);
 }
 for(int i=0;i<4;i++){
  if(uStudioSource>.5){
   vec3 lp,U,W,rgb;float area;studioSourceLamp(i,lp,U,W,rgb,area);
   vec3 delta=lp-p,l=normalize(delta);float nl=max(dot(n,l),0.);
   float visibility=i==0&&uStudioShadow>.5&&nl>.035?studioKeyVisibility(p,nl):1.;
   // Integrate actual rectangular source diffuse energy and reflected
   // angular coverage. No duplicate broadened point specular.
   c+=studioSourceDiffuse(p,n,lp,U,W,rgb)*base*(1.-metal)*nativeKd*visibility;
   vec3 sourceBase=studioSourceAreaSpec(p,r,lp,U,W,rgb,area,F,0.,rough)*(485./3.14159265);
   float broader=smoothstep(.16,.30,rough);
   if(broader>.001)sourceBase=mix(sourceBase,studioSourceBaseGGX(p,n,v,lp,U,W,rgb,f0,rough),broader);
   vec3 sourceCoat=studioSourceAreaSpec(p,r,lp,U,W,rgb,area,vec3(0.),Fc,rough)*(485./3.14159265);
#ifdef TIANSHI_NATIVE_GLASS_AA
   if(m==2.&&uExternal<.5){
    sourceBase=studioSourceGlassGGX(p,n,v,lp,U,W,rgb,base,metal,rough);
    sourceCoat=studioSourceGlassGGX(p,n,v,lp,U,W,rgb,vec3(.04),0.,.10)*coat;
   }
#endif
   c+=(sourceBase*(1.-Fc)+sourceCoat)*visibility;
   continue;
  }
  vec3 lp;vec3 rgb;float power,area;
  if(i==0){lp=vec3(-3.,-1.6,5.9);rgb=vec3(.84,.915,1.);power=2.3;area=6.63;}
  else if(i==1){lp=vec3(4.4,.2,3.8);rgb=vec3(.8,.91,1.);power=1.9;area=2.98;}
  else if(i==2){lp=vec3(.1,-5.9,1.76);rgb=vec3(.62,.86,1.);power=1.25;area=1.5;}
  else{lp=vec3(-1.,5.,2.);rgb=vec3(.20,.46,1.);power=2.8;area=7.8;}
  vec3 delta=lp-p,l=normalize(delta),h=normalize(v+l);
  float nl=max(dot(n,l),0.),nh=max(dot(n,h),0.),vh=max(dot(v,h),0.);
  float att=power*area/(dot(delta,delta)+area);
  // Finite-source broadening avoids tiny synthetic pinpoint highlights.
  float ar=max(rough,.18+sqrt(area)*.025);
  vec3 spec=studioD(nh,ar)*studioG(nv,nl,ar)*studioF(f0,vh)/max(.1,4.*nv*nl);
  vec3 clear=studioD(nh,max(.16,ar*.72))*studioG(nv,nl,.24)*studioF(vec3(.04),vh)*coat/max(.1,4.*nv*nl);
  vec3 diffuse=base*(1.-metal)*(.9-.5*coat);
  float visibility=i==0&&uStudioShadow>.5&&nl>.035?studioKeyVisibility(p,nl):1.;
  c+=rgb*att*nl*(diffuse+spec+clear)*1.3*visibility;
 }
 if(painted)c*=.985+.036*(fine-.5);
 if(rubber)c*=.76+.24*smoothstep(.06,.35,p.z);
 return max(c+sourceEmission,vec3(0.));
}
vec3 studioTone(vec3 x){
 x=max(x,vec3(0.))*.88;
 vec3 y=clamp((x*(2.51*x+.03))/(x*(2.43*x+.59)+.14),0.,1.);
 return mix(y*12.92,1.055*pow(y,vec3(.416667))-.055,step(vec3(.0031308),y));
}

// Live instrument digits on the actual modeled STEER screen, not a HUD PNG.
float cabinBox(vec2 q,vec2 pos,vec2 size){return 1.-smoothstep(.0,.035,max(abs(q.x-pos.x)-size.x,abs(q.y-pos.y)-size.y));}
float cabinBit(float bits,float bit){return mod(floor(bits/bit),2.);}
float cabinDigit(vec2 q,float d){
 float b=d<.5?63.:d<1.5?6.:d<2.5?91.:d<3.5?79.:d<4.5?102.:d<5.5?109.:d<6.5?125.:d<7.5?7.:d<8.5?127.:111.;
 return max(max(max(cabinBit(b,1.)*cabinBox(q,vec2(.5,.9),vec2(.31,.05)),cabinBit(b,2.)*cabinBox(q,vec2(.85,.70),vec2(.05,.17))),max(cabinBit(b,4.)*cabinBox(q,vec2(.85,.29),vec2(.05,.17)),cabinBit(b,8.)*cabinBox(q,vec2(.5,.09),vec2(.31,.05)))),max(max(cabinBit(b,16.)*cabinBox(q,vec2(.15,.29),vec2(.05,.17)),cabinBit(b,32.)*cabinBox(q,vec2(.15,.70),vec2(.05,.17))),cabinBit(b,64.)*cabinBox(q,vec2(.5,.50),vec2(.31,.05))));
}
vec3 cabinScreen(){
 vec2 uv=(local.xz-vec2(-.2238,.6699))/vec2(.1016,.066);
 // Source container x is model-left; driver looks toward negative model Y.
 uv.x=1.-uv.x;
 float speed=uCabinDisplay.y,cell=floor(uv.x*4.),digit=cell<.5?floor(speed/100.):cell<1.5?mod(floor(speed/10.),10.):cell<2.5?mod(speed,10.):uCabinDisplay.z;
 vec2 q=vec2(fract(uv.x*4.),(uv.y-.15)/.76);
 float glyph=cell>2.5&&uCabinDisplay.z>7.5?max(cabinBox(q,vec2(.15,.29),vec2(.05,.17)),cabinBox(q,vec2(.5,.5),vec2(.31,.05))):cabinDigit(q,digit);
 float lit=glyph*step(0.,q.y)*step(q.y,1.)*step(0.,uv.x)*step(uv.x,1.);
 vec3 color=vec3(.013,.024,.030)+lit*mix(vec3(.40,.97,1.),vec3(1.,.75,.30),step(2.5,cell));
 if(uCabinDisplay.w>.5)color+=vec3(.9,.08,.025)*step(.025,uv.y)*step(uv.y,.115);
 return min(color,vec3(1.));
}

uniform float uVan;uniform sampler2D uMid;uniform vec4 uDash,uDashT; // 時速 km/h、轉速（千轉）、檔位（10＝R、11＝N）、氮氣 0~1；四輪 左前 右前 左後 右後：磨掉多少，2＝壞了
float dLine(vec2 p,vec2 a,vec2 b,float w,float s){vec2 d=b-a;float h=clamp(dot(p-a,d)/dot(d,d),0.,1.);return 1.-smoothstep(w-s,w+s,length(p-a-d*h));}
float dBit(float n,float mask){return step(.5,mod(floor(mask/exp2(n)+.001),2.));}
float dNum(vec2 p,float n,float h,float s){ // 七段數字，h＝高；10＝r、11＝n
  float w=h*.27,t=h*.065,k=h*.5;if(abs(p.x)>h*.5||abs(p.y)>h*.68)return 0.;
  float a=dBit(n,1005.)*dLine(p,vec2(-w,k),vec2(w,k),t,s);a=max(a,dBit(n,927.)*dLine(p,vec2(w,k),vec2(w,0.),t,s));a=max(a,dBit(n,3067.)*dLine(p,vec2(w,0.),vec2(w,-k),t,s));a=max(a,dBit(n,877.)*dLine(p,vec2(-w,-k),vec2(w,-k),t,s));
  a=max(a,dBit(n,3397.)*dLine(p,vec2(-w,0.),vec2(-w,-k),t,s));a=max(a,dBit(n,881.)*dLine(p,vec2(-w,k),vec2(-w,0.),t,s));return max(a,dBit(n,3964.)*dLine(p,vec2(-w,0.),vec2(w,0.),t,s));}
vec3 dDial(vec2 p,float r,float val,float top,float red,float marks,float s){ // 從左下轉到右下，共 270 度
  vec3 c=vec3(0.);float d=length(p),a=atan(p.x,p.y),f=(a+2.3562)/4.7124,v=clamp(val/top,0.,1.),rf=red/top;
  if(f>=0.&&f<=1.){float ring=smoothstep(r-.0030-s,r-.0030+s,d)*(1.-smoothstep(r-s,r+s,d));c+=ring*(f>rf?vec3(.85,.05,.03):vec3(.30,.34,.40))*(f<v?vec3(2.4,2.1,1.6):vec3(1.));
   float g=f*marks,e=abs(g-floor(g+.5))/marks*4.7124*d;c+=(1.-smoothstep(.00045-s,.00045+s,e))*step(r-.0085,d)*step(d,r-.0035)*vec3(.9);float q=f*marks*5.,z=abs(q-floor(q+.5))/marks/5.*4.7124*d;c+=(1.-smoothstep(.0002-s,.0002+s,z))*step(r-.0060,d)*step(d,r-.0035)*vec3(.42);}
  float n=v*4.7124-2.3562;vec2 t=vec2(sin(n),cos(n));float side=abs(p.x*t.y-p.y*t.x),along=dot(p,t),w=mix(.0013,.0004,clamp(along/r,0.,1.));float needle=(1.-smoothstep(w-s,w+s,side))*step(.0125,along)*step(along,r-.0045);return mix(c,vec3(1.,.42,.02)*1.5,needle);}
vec3 dashScreen(vec3 at){
  vec3 o=at-vec3(0.38500,-0.66813,0.75750);vec2 q=vec2(-o.x,dot(o,vec3(0.,-0.24061,0.97062)));float s=clamp(eye.z*.00055,.00012,.0012);vec3 c=vec3(.004,.006,.010)+vec3(.006,.010,.018)*(1.-smoothstep(0.,.06,abs(q.y)));
  vec2 p=q-vec2(0.,-.001);c+=dDial(p,.0440,uDash.y,9.,7.8,9.,s);for(int i=0;i<10;i++){float a=float(i)/9.*4.7124-2.3562;c+=dNum(p-vec2(sin(a),cos(a))*.0315,float(i),.0050,s)*vec3(.72);}c+=dNum(p,uDash.z,.0150,s)*(uDash.y>7.3?vec3(1.3,.12,.05):vec3(1.25));
  p=q-vec2(-.1020,-.003);c+=dDial(p,.0400,uDash.x,400.,400.,8.,s);for(int i=0;i<5;i++){float a=float(i)/4.*4.7124-2.3562;vec2 b=p-vec2(sin(a),cos(a))*.0270;if(i==0)c+=dNum(b,0.,.0042,s)*.62;else{c+=dNum(b+vec2(.0031,0.),float(i),.0042,s)*.62;c+=dNum(b,0.,.0042,s)*.62;c+=dNum(b-vec2(.0031,0.),0.,.0042,s)*.62;}}
  float v=floor(uDash.x+.5),h=floor(v/100.),t=floor(mod(v,100.)/10.);vec2 b=p;if(h>.5)c+=dNum(b+vec2(.0066,0.),h,.0092,s)*1.25;if(v>9.5)c+=dNum(b,t,.0092,s)*1.25;c+=dNum(b-vec2(.0066,0.),mod(v,10.),.0092,s)*1.25;
  p=q-vec2(.1020,.0235);float half_=.0330;if(abs(p.x)<half_&&abs(p.y)<.0042){float x=(p.x+half_)/(2.*half_);c+=(x<uDash.w?vec3(.05,.62,1.15):vec3(.03,.05,.08))*(.55+.45*step(.12,fract(x*10.)));}
  p=q-vec2(.1020,-.0125);for(int i=0;i<4;i++){float w=i==0?uDashT.x:i==1?uDashT.y:i==2?uDashT.z:uDashT.w;vec2 e=abs(p-vec2(mod(float(i),2.)<.5?-.0140:.0140,i<2?.0125:-.0125))-vec2(.0038,.0078);float in_=1.-smoothstep(-s,s,max(e.x,e.y));c+=in_*(w>1.5?vec3(1.2,.03,.02):mix(vec3(.10,.75,.28),vec3(1.2,.42,.02),clamp(w*1.3,0.,1.)));}
  float car=max(abs(p.x)-.0062,abs(p.y)-.0185);c+=(1.-smoothstep(.0003-s,.0003+s,abs(car)))*vec3(.28,.32,.38);return c;}
void main(){
 if(uCabinDisplay.x>.5){gl_FragColor=vec4(cabinScreen(),1.);return;}
 if(mat>48.5&&mat<49.5){vec2 mq=vec2(.5-local.x*6.8493,(1.-(dot(local,vec3(0.,-0.529101,0.848559))-(0.774118))*5.0146));if(uVan>.5){vec3 o=local-vec3(0.00000,-0.42717,0.73522);mq=vec2(.5-o.x*5.6180,.5-dot(o,vec3(0.00000,-0.21820,0.97590))*9.4385);}vec3 dc=texture2D(uMid,mq).rgb*1.05;if(uStudioHDR>.5)dc=pow(dc,vec3(2.2));gl_FragColor=vec4(dc,1.);return;}
 if(mat>47.5&&mat<48.5){vec3 at=local;if(uVan>.5){vec3 o=local-vec3(0.36000,-0.45117,0.85821);at=vec3(0.38500,-0.66813,0.75750)+vec3(o.x,0.,0.)/0.87+vec3(0.,-0.24061,0.97062)*(dot(o,vec3(0.00000,-0.25710,0.96639))/0.87);}vec3 dc=dashScreen(at);if(uStudioHDR>.5)dc=pow(dc,vec3(2.2));gl_FragColor=vec4(dc,1.);return;}
 if(mat>46.5&&mat<47.5){ // 方向盤中間的車標：位置固定在方向盤上，跟著轉
  vec3 bq=local-vec3(0.38500,-0.41284,0.71821);vec2 bw=vec2(.5-bq.x*22.513,.5-dot(bq,vec3(0.,-.406737,.913545))*20.000);if(uVan>.5){bq=local-vec3(0.36000,-0.33745,0.79372);bw=vec2(.5-bq.x*20.380,.5-dot(bq,vec3(0.00000,-0.36102,0.93256))*19.006);}vec4 bt=texture2D(uBadge,bw);if(bt.a<.4){if(uVan<.5)discard;bt.rgb=vec3(.02);}
  vec3 bn=normalize(nrm),bv=-normalize(eye);float bf=abs(dot(bn,bv));vec3 bk=bt.rgb*(.62+.30*bf)*(1.-.45*uMood.x);if(uStudioHDR>.5)bk=pow(bk,vec3(2.2));gl_FragColor=vec4(bk,1.);return;
 }
 if(mat>49.5&&mat<50.5){float wy=local.y<0.?-1.405:1.405;vec2 wq=vec2((local.y-wy)*(local.x<0.?-1.:1.),local.z-.364);vec4 bt=texture2D(uBadge,vec2(.5+wq.x*22.222,.5-wq.y*20.833));vec3 bk=mix(vec3(.02),bt.rgb,bt.a)*(.62+.30*abs(dot(normalize(nrm),normalize(eye))))*(1.-.45*uMood.x);if(uStudioHDR>.5)bk=pow(bk,vec3(2.2));gl_FragColor=vec4(bk,1.);return;}
 if(mat>45.5&&mat<46.5){ // 主人自製的車標：貼圖位置由每台車的 uBadgeC（中心、左右比例）和 uBadgeU（朝上、上下比例）決定
  vec4 bc=local.y<0.?uBadgeC[0]:uBadgeC[1],bu=local.y<0.?uBadgeU[0]:uBadgeU[1];vec3 bq=local-bc.xyz;vec4 bt=texture2D(uBadge,vec2(.5+bq.x*bc.w,.5-dot(bq,bu.xyz)*bu.w));if(bt.a<(uBadgeSoft>.5?.03:.5))discard;
  vec3 bn=normalize(nrm),bv=-normalize(eye);float bf=abs(dot(bn,bv));vec3 bk=bt.rgb*(.80+.26*bf)*(1.-.35*uMood.x)+.05*pow(1.-bf,4.);if(uStudioHDR>.5)bk=pow(bk,vec3(2.2));gl_FragColor=vec4(bk,uWheel.w<0.?.145:uBadgeSoft>.5?bt.a:1.);return;
 }
 float m=floor(mat+.5);if(m>50.5&&m<54.5)m=7.;if(m==30.)m=2.;if(uDrlOff>.5&&m==8.)m=15.;
 vec3 N=normalize(nrm),V=-normalize(eye);
 // A pressed door and a laminated pane both have a shallow crown between
 // perimeter vertices. Bend the optical normal only; seams keep their shape.
 vec3 vertical=vec3(uRight.z,uUp.z,uLook.z)*uWheel.w;
 vec3 transverse=vec3(uRight.x,uUp.x,uLook.x);
 // High-detail geometry determines the reflection normal; retain only a
 // small correction on the legacy meshes and none on cinematic topology.
 float opticalCorrection=uDetailMesh>.5?0.:uPhysical>.5?.35:1.;
 if(m==1.){
  float side=smoothstep(.64,.94,abs(dot(N,transverse)));
  float skin=side*(1.-smoothstep(.68,1.51,abs(local.y)))*smoothstep(.16,.32,local.z);
  float crown=smoothstep(.25,.88,local.z)-.43;
  float bonnet=smoothstep(.6,.93,abs(dot(N,vertical)))*smoothstep(.46,1.,-local.y);
  N=normalize(N+opticalCorrection*(vertical*(skin*.51*crown)+transverse*(.085*local.x*bonnet)));
 }else if(m==2.){
  N=normalize(N+opticalCorrection*(transverse*(local.x*.12)+vertical*(local.z-1.)*.22));
 }
 if(uLined>.5&&m==1.&&(uTorn>.5?!gl_FrontFacing:dot(N,V)<-.12))m=5.; // 車殼內側是黑的，從座艙看不到車漆
 if(dot(N,V)<0.)N=-N;
 if(vDmg.x>.004&&uMotion.z>.5){ // 凹痕裡的皺褶：只動法線
  vec3 q=local*vec3(9.,8.,10.),e=vec3(studioGrain(q),studioGrain(q.yzx+17.),studioGrain(q.zxy+41.))*2.-1.;e*=.45+abs(e);
  e*=.55*smoothstep(.004,.13,vDmg.x);N=normalize(N+vec3(dot(uRight,e),dot(uUp,e),dot(uLook,e)));if(dot(N,V)<0.)N=-N;
 }
 float facing=max(0.,dot(V,N)),edge=fresnel(facing);
 if(m==28.){
  vec3 plate=texture2D(uPlate,local.xz).rgb;
  vec3 label=plate*(.85+.12*facing)*(1.-.12*uMood.x)+.012;
  if(uStudioHDR>.5)label=pow(label,vec3(2.2));
  gl_FragColor=vec4(label,uWheel.w<0.?.145:1.);
  return;
 }
 vec3 R=reflect(-V,N);
 bool onRoad=uMotion.z>.5;
 vec3 n=onRoad?worldRay(N):N,ray=onRoad?worldRay(R):R;
 vec3 sun=onRoad?uSun:normalize(vec3(-.63,.67,-.39));
 float night=uMood.x,tunnel=clamp(uMotion.z-1.,0.,1.),lit=1.-uMood.y;
 float rough=(m==10.||m==16.||m==19.)?3.3:(m==3.||m==4.||m==7.)?1.65:.36;
 // Road cars share the same nonuniform finish, with a cheaper stable field
 // instead of the studio's per-pixel four-area-light integration.
 float worn=(.5+.5*sin(p.x*13.7+sin(p.y*8.1))*sin(p.z*21.3-p.y*11.7));
 float fine=(.5+.5*sin(p.x*92.+p.y*43.)*sin(p.z*58.-p.y*67.));
 vec2 condition=vec2(0.);
 if(onRoad&&(uPhysical>.5||(uExternal>.5&&uExtFast<.5))){vec3 fb,fe;float fm,fr,fc;filmProps(m,fb,fm,fr,fc,fe);condition=livedSurface(m);rough=clamp(fr+condition.y,.085,.95)*6.3;}
  else if(onRoad)rough+=m==1.||m==12.?.14+.70*worn:m==10.?1.2:.28*worn;
 // 新材質只查一次表，下面簡化路徑共用（多展開一次 D3D 編譯器會當掉）
 vec3 tb=vec3(0.),te=vec3(0.);float tm=0.,tr=.5,tc=0.;if(m>30.5){cabinProps(m,tb,tm,tr,tc,te);if(onRoad&&uPhysical<.5)rough=clamp(tr,.085,.95)*6.3;}
 // Blur the existing probe sample on satin and rubber seals.
 if(uRoadTrim>.5)rough+=m==5.?2.94:m==3.?.62:0.;
 if(customPaint(m)&&uPaintFinish>.5&&uPhysical<.5)rough=max(rough,uPaintFinish<1.5?4.2:uPaintFinish<2.5?1.25:1.8);
 vec3 env=vec3(.23,.26,.33);
 if(!onRoad){
  env=showroom(R,m==2.);
  if(uHasLocal>.5){
   vec3 studioRay=normalize(R.x*uRight+R.y*uUp+R.z*uLook);
   studioRay.z*=uWheel.w;
   vec3 room=textureCube(uLocalEnv,studioRay,rough+1.1).rgb;
   env=mix(env,room,.82);
  }
 }
 if(onRoad&&uHasLocal>.5&&m==10.)env=mix(textureCube(uLocalEnv,vec3(.01,-1.,.01),9.).rgb,textureCube(uLocalEnv,vec3(.01,1.,.01),9.).rgb,smoothstep(-.45,.55,ray.y)); // tyreSky
 else if(onRoad&&uHasLocal>.5)env=textureCube(uLocalEnv,ray,rough).rgb;
 else if(onRoad&&uProbe.w>.5){
  vec3 r=vec3(R.x*uProbe.x+R.z*uProbe.y,R.y,R.z*uProbe.x-R.x*uProbe.y);
  if(m==10.)env=mix(streetSample(vec3(.01,-1.,.01),mix(uProbe.z,3.,tunnel)),streetSample(vec3(.01,1.,.01),mix(uProbe.z,3.,tunnel)),smoothstep(-.45,.55,ray.y)); // tyreSky
  else env=streetSample(r,mix(uProbe.z,3.,tunnel));
  if(uRaceVisual.x>.5)env=mix(env,uRaceHaze*.78,.63);
 }
 float hemi=smoothstep(-.8,.88,n.y),direct=max(dot(n,sun),0.)*lit;
 float ao=.66+.34*smoothstep(.08,.78,p.z);
 vec3 warm=mix(vec3(1.,.87,.71),vec3(.68,.77,.99),night);
 vec3 fill=mix(vec3(.22,.265,.34),vec3(.16,.20,.31),night);
 vec3 irradiance=fill*(1.00+.73*hemi)+warm*direct*mix(.80,.30,night);
 if(onRoad){
  fill=mix(vec3(.135,.17,.225),vec3(.095,.13,.20),night);
  irradiance=fill*(.66+.94*hemi)+warm*direct*mix(.96,.32,night);
 }
 if(onRoad){if(uRaceVisual.x>.5)irradiance*=uRaceVisual.y;irradiance=mix(irradiance,vec3(.145,.185,.23)*(.67+.76*hemi),tunnel);}
 float alignment=max(0.,dot(ray,sun));
 vec3 specSun=warm*lit*(1.-tunnel)*mix(1.,.14,night)*(uRaceVisual.x>.5?min(1.,uRaceVisual.y):1.);
 vec3 envLinear=env*env*(onRoad?1.-.72*cabinShade(m):1.),linearColor;
 if(m==1.||m==12.){
  vec3 pigment=m==12.?vec3(.93,.092,.039):uPaint;
  vec3 base=pigment*pigment;
  if(onRoad){
   float dust=(1.-smoothstep(.10,.46,p.z))*smoothstep(.45,.92,abs(p.x));
   base=mix(base,vec3(.083,.067,.052),dust*(.025+.075*worn));
   base*=.96+.056*worn+.010*(fine-.5);
  }
  float coat=.085+.80*pow(1.-facing,3.6);
  vec3 metallic=mix(vec3(.25),pigment,.52);
  if(customPaint(m)&&uPaintFinish>.5){coat*=uPaintFinish<1.5?.12:uPaintFinish<2.5?.72:1.18;metallic*=uPaintFinish<1.5?.10:uPaintFinish<2.5?1.05:.64;metallic=finishPearl(m,metallic,facing);}

  linearColor=base*irradiance*ao*(1.-.50*coat);
  float luminous=smoothstep(.31,.79,dot(env,vec3(.28,.57,.15)));
  linearColor+=envLinear*(metallic*(.55+.28*hemi)+coat)*(.92+.49*luminous);
  // A broad secondary coat lobe softens the transition between the reflected
  // bright sky and the darker water or road on a compound curved panel.
  float horizon=exp(-sq((ray.y+.06*ray.x-.19)/.115));
  vec3 glow=mix(vec3(1.,.77,.55),vec3(.53,.69,.98),night);
  linearColor+=glow*horizon*(.040+.080*edge)*(.41+.55*lit);
  linearColor+=base*(.061+.08*hemi)*(1.-.48*night);
  if(!onRoad){
   float bounce=.75+.24*hemi+.09*direct;
   linearColor*=bounce;
  }
  linearColor+=specSun*(pow(alignment,customPaint(m)&&uPaintFinish>.5&&uPaintFinish<1.5?12.:44.)*(base*.26+.030)+pow(alignment,340.)*.50)*(customPaint(m)&&uPaintFinish>.5&&uPaintFinish<1.5?.16:1.);
  // The lower doors receive warm ground bounce without painting a stripe on the body.
  linearColor+=base*vec3(.069,.046,.033)*(1.-hemi)*lit*(1.-night);
 }else if(m==2.||m==15.||m==22.){
  float glass=onRoad?.24+.68*pow(1.-facing,3.):.14+.48*pow(1.-facing,3.);
  linearColor=vec3(.0037,.009,.013)*(.55+.64*hemi)+envLinear*glass;
  if(!onRoad && m==2.){
   // Finite studio opening: the warm lower pane fades into cool skylight.
   float height=ray.y+.21*ray.x+.075*local.z;
   float canopy=smoothstep(.20,.43,height)*(1.-smoothstep(.49,.74,height));
   linearColor+=vec3(.037,.052,.063)*canopy*(.72+.24*ray.x);
  }
  linearColor+=specSun*pow(alignment,220.)*.39;
  if(m==2.&&uExternal<.5){
   float pane=paneFresnel(facing);
   linearColor+=envLinear*(.080+.20*pane)*vec3(.90,.97,1.);
   linearColor+=vec3(.009,.017,.027)*(1.-pane)*(.46+.54*hemi)*(onRoad?mix(1.,.22,night):1.);
  }
 }else if(m==6.||m==7.||m==27.){
  float metal=m==7.?.52:.79;
  float radial=length(local.yz)/uAxle.z;
  float face=smoothstep(.40,.93,abs(dot(N,transverse)));
  float lathed=face*(1.-smoothstep(.72,.85,radial));
  float sweep=.5+.5*clamp((p.z/uAxle.z-1.)/max(.16,radial),-1.,1.);
  linearColor=envLinear*metal+vec3(.063,.069,.078)*irradiance*ao+specSun*pow(alignment,95.)*.44;
  linearColor+=vec3(.11,.125,.14)*lathed*(.075+.69*sweep*sweep)*(.37+.63*lit)*(1.-.57*night);
  if(onRoad)linearColor*=.91+.12*worn+.026*sin(length(local.yz)*405.+local.x*69.);
 }else if(m==10.){
  float radius=length(local.yz)/uAxle.z;
  float side=smoothstep(.35,.86,abs(dot(N,transverse)));
  float shoulder=smoothstep(.88,.97,radius)*(1.-smoothstep(.98,1.015,radius));
  float bead=1.-smoothstep(.010,.030,abs(radius-.791));
  float rubber=(.014+.009*side+.010*shoulder+.004*bead)*(.48+.78*hemi)*ao;
  if(onRoad){float tread=abs(sin(atan(local.z,local.y)*46.+local.x*93.));rubber*=.92+.12*fine+.09*worn-.12*shoulder*tread;}
  linearColor=vec3(.94,.97,1.)*rubber+envLinear*(.012+.058*edge+.025*shoulder);
 }else if(m==8.||m==9.||m==13.){
  vec3 lamp=m==8.?vec3(.84,.94,1.):m==13.?vec3(1.,.40,.045):mix(vec3(.79,.058,.052),vec3(1.,.19,.095),uWheel.y);
  linearColor=lamp*lamp*(.83+.16*facing+uWheel.y*.15)*(m==8.&&onRoad&&uRaceVisual.x>.5?mix(.36,1.,uRaceVisual.z):1.);
 }else if(m==20.||m==26.){
  linearColor=vec3(.73,.76,.78)*(.56+.39*hemi);
 }else if(m==11.){
  float offset=local.y+(local.y<0.?uAxle.x:-uAxle.y);
  vec2 radial=vec2(offset,local.z-uAxle.z)/uAxle.z;
  float burnish=.5+.5*radial.y/max(.10,length(radial));
  linearColor=vec3(.105,.108,.112)*irradiance+envLinear*.15;
  linearColor+=vec3(.088,.087,.084)*burnish*burnish*(.39+.61*lit)*(1.-.58*night);
 }else if(uRoadTrim>.5&&(m==3.||m==4.||m==5.||m==19.)){
  float rim=sq(1.-facing),weight;
  vec3 albedo;
  if(m==4.){
   // Coated carbon retains a directional shoulder along the body.
   albedo=vec3(.019,.022,.027);
   weight=.098+.21*edge+(.050+.065*abs(dot(N,transverse)))*hemi;
  }else if(m==3.){
   albedo=vec3(.016,.019,.022);
   weight=.056+.075*rim+.10*edge;
  }else if(m==5.){
   albedo=vec3(.015,.017,.019);
   weight=.016+.038*rim+.030*edge;
  }else{
   albedo=vec3(.020,.023,.026);
   weight=.032+.046*rim+.030*hemi;
  }
  // Only down-facing trim close to the road loses reflected sky.
  float visibility=1.-1.45*(1.-ao)*sat(-n.y);
  linearColor=albedo*irradiance*ao+envLinear*(weight*visibility);
 }else{
  float satin=m==3.||m==4.||m==14.?.16:.061;
  linearColor=vec3(.016,.020,.024)*irradiance*ao+envLinear*satin*(.53+.55*edge);
  if(m==4.)linearColor+=envLinear*(.040+.042*abs(dot(N,transverse)))*hemi;
  if(m==16.)linearColor*=.58;
 }
  // Higher tiers use metallic/roughness GGX and separate coating instead of
  // the low-tier baked colour/specular approximation. The world itself remains
  // real-time WebGL; this is not a path-traced Cycles renderer.
  if(onRoad&&(uPhysical>.5||(uExternal>.5&&uExtFast<.5))){
   vec3 base,emission;float metal,perceptual,coat;
   filmProps(m,base,metal,perceptual,coat,emission);
   applyLivedSurface(m,condition,base,perceptual,coat);
   if(m==1.)perceptual+=.015*worn;
   vec3 f0=finishPearl(m,mix(vec3(.04),base,metal),facing);
   vec3 view=worldRay(V),light=normalize(sun),halfway=normalize(view+light);
   float nv=max(.035,facing),nl=max(dot(n,light),0.),nh=max(dot(n,halfway),0.),vh=max(dot(view,halfway),0.);
   // Ground contact: down-facing panels near the road lose sky and bounce.
   float occ=ao*mix(1.,mix(.28,1.,smoothstep(.02,.42,p.z)),sat(-n.y));
   float inCabin=cabinShade(m);occ*=1.-.25*inCabin;
   float sOcc=specOcc(nv,occ,perceptual)*(1.-(.74+.10*smoothstep(.3,.6,perceptual))*inCabin);
   vec3 Fenv=envSpec(f0,nv,perceptual);
   float coatR=clamp(uExternal>.5?uExtPBR.w:.04,.02,.3);
   float Fc=(.04+.96*pow(1.-nv,5.))*coat;
   vec3 diffuse=(1.-Fenv)*base*(1.-metal)*irradiance*occ;
   vec3 reflection=pow(max(env,vec3(0.)),vec3(2.2));
   vec3 clearEnv=reflection;
   if(uHasLocal>.5)clearEnv=pow(max(textureCube(uLocalEnv,ray,.55).rgb,vec3(0.)),vec3(2.2));
   vec3 directSpec=studioD(nh,perceptual)*studioG(nv,nl,perceptual)*studioF(f0,vh)/max(.12,4.*nv*nl);
   vec3 directCoat=studioD(nh,max(coatR,.06))*studioG(nv,nl,max(coatR,.06))*studioF(vec3(.04),vh)*coat/max(.12,4.*nv*nl);
   // Base layer is attenuated by what the clearcoat already reflected.
   // Calibrate legacy road radiance (garage already has finite area-light intensities).
   linearColor=(diffuse*1.25+reflection*Fenv*sOcc*1.25+specSun*nl*directSpec*(1.-.7*inCabin))*(1.-Fc)+clearEnv*Fc*sOcc*1.10+specSun*nl*directCoat+emission;
   if(m==2.&&uExternal<.5){
    float pane=paneFresnel(facing);
    linearColor+=reflection*(.105+.22*pane)*vec3(.90,.97,1.);
    linearColor+=vec3(.009,.017,.027)*(1.-pane)*(.45+.55*hemi)*mix(1.,.22,night)*(uRaceVisual.x>.5?uRaceVisual.y:1.);
   }
   if(m==10.)linearColor*=.88+.12*worn;
  }
 if(!onRoad&&uHasLocal>.5){
  vec3 material=studioFinish(N,V,R,m,linearColor);
  if(mat>50.5&&mat<51.5)material*=vec3(1.971,0.929,0.231);if(mat>51.5&&mat<52.5)material*=vec3(1.743,1.814,1.934);if(mat>52.5&&mat<53.5)material*=vec3(1.857,1.943,2.171);if(mat>53.5&&mat<54.5)material*=vec3(2.237,0.874,0.189);
  if(uWheel.w<0.)material*=.76;
  gl_FragColor=vec4(uStudioHDR>.5?material:studioTone(material),glazingAlpha(m,facing));
  return;
 }
  if(uExternal>.5&&(!onRoad||uExtFast>.5)){vec3 b,e;float mt,rr,cc;filmProps(m,b,mt,rr,cc,e);linearColor=b*(1.-mt)*irradiance*ao+envLinear*studioF(finishPearl(m,mix(vec3(.04),b,mt),facing),facing)*(1.1-.4*rr)+e;}
 if(m>30.5&&uPhysical<.5)linearColor=tb*(1.-tm)*irradiance*ao*(1.-.25*cabinShade(m))+envLinear*envSpec(mix(vec3(.04),tb,tm),max(.035,facing),tr)+te;
 if(vDmg.y>.02&&onRoad&&(m==1.||m==4.||m==3.)){ // 刮到露出金屬；遠了就只剩平均亮度
  float far=smoothstep(3.,11.,eye.z),h=local.z+local.x*.7,line=.5+.5*sin(h*390.+sin(local.y*7.)*3.)*sin(h*151.+local.y*4.),blot=.5+.5*sin(local.y*13.+sin(local.z*21.)*2.)*sin(local.z*17.+local.x*11.);
  float k=vDmg.y*.95,mark=smoothstep(1.-k,1.25-k,mix(line*.6+blot*.5,blot*.7+.25,far));
  linearColor=mix(linearColor,m==1.?vec3(.17,.175,.185)*irradiance*ao+envLinear*.20:vec3(.05)*irradiance*ao,mark*.85);
 }
 float crack=0.;
 if(m==2.&&uPane>.5)for(int i=0;i<2;i++)if(uCrack[i].w>0.){ // 玻璃蛛網裂
  vec3 d=local-uCrack[i].xyz;vec2 q=i==0?d.xy:d.yz;float r=length(d),R=.12+.75*uCrack[i].w,a=atan(q.y,q.x)*3.342+sin(r*31.)*.07+.13*sin(atan(q.y,q.x)*5.),w=.0022+.0006*eye.z;
  float ray=1.-smoothstep(w*.5,w*1.6,abs(fract(a)-.5)*r*.30),ring=(1.-smoothstep(w*.5,w*1.6,abs(fract(r*8.+.22*sin(a*6.283))-.5)*.125))*.55;
  crack=max(crack,max(ray,ring)*(1.-smoothstep(R*.55,R,r)));crack=max(crack,.7*(1.-smoothstep(.0,.035,r)));
 }
 if(crack>0.)linearColor=mix(linearColor,vec3(.42,.46,.48)*(.35+hemi),crack*.8);
 vec3 c=onRoad&&(uPhysical>.5||(uExternal>.5&&uExtFast<.5))?studioTone(linearColor):sqrt(max(linearColor,vec3(0.)));
 if(!onRoad){
  // Roll off the top of the clearcoat response by luminance while retaining
  // the selected pigment's channel ratios in bright panels.
  if(uExternal<.5&&(m==1.||m==12.)&&!(m==1.&&uPaintFinish>.5)){
   vec3 base=m==12.?vec3(.93,.092,.039):uPaint;
   c=mix(c,studioLacquer(N,R,facing,base,env),.86);
  }
  float peak=max(c.r,max(c.g,c.b));
  if(peak>.84){
   float neutral=(m==1.)?min(uPaint.r,min(uPaint.g,uPaint.b)):0.;
   float headroom=.16-.045*smoothstep(.57,.91,neutral);
   c*=(.84+headroom*(1.-exp(-((peak-.84)/headroom))))/peak;
  }
 }else if(m==1.||m==12.){
  float peak=max(c.r,max(c.g,c.b));
  if(peak>.87)c*=(.87+.13*(1.-exp(-(peak-.87)/.13)))/peak;
 }
 c+=vec3(.13,.32,.58)*uWheel.z*(1.-smoothstep(.10,.47,p.z))*.39;
 if(onRoad&&uRaceVisual.x>.5)c=mix(c,uRaceHaze,clamp(uRaceVisual.w,0.,.92));
 if(mat>50.5&&mat<51.5)c*=vec3(1.971,0.929,0.231);if(mat>51.5&&mat<52.5)c*=vec3(1.743,1.814,1.934);if(mat>52.5&&mat<53.5)c*=vec3(1.857,1.943,2.171);if(mat>53.5&&mat<54.5)c*=vec3(2.237,0.874,0.189);
 if(uWheel.w<0.)gl_FragColor=vec4(c*.75,.23*max(0.,1.-1.8*p.z)*glazingAlpha(m,facing));
 else gl_FragColor=vec4(c,max(glazingAlpha(m,facing),crack*.85));
}
