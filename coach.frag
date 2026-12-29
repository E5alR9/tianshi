precision highp float;
varying vec3 eye,nrm,p,local;
varying float mat;
uniform vec3 uPaint,uMotion,uSun;
uniform vec3 uRight,uUp,uLook,uAxle;
uniform vec4 uWheel,uProbe,uCamera;
uniform vec2 uMood;
uniform sampler2D uStreet,uPlate,uGarageSky;
uniform samplerCube uLocalEnv;
uniform float uHasLocal,uPhoto;
float sat(float x){return clamp(x,0.,1.);}
float sq(float x){return x*x;}
float fresnel(float v){float a=1.-v;return a*a*a*a*a;}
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
void main(){
 float m=floor(mat+.5);
 vec3 N=normalize(nrm),V=-normalize(eye);
 // A pressed door and a laminated pane both have a shallow crown between
 // perimeter vertices. Bend the optical normal only; seams keep their shape.
 vec3 vertical=vec3(uRight.z,uUp.z,uLook.z)*uWheel.w;
 vec3 transverse=vec3(uRight.x,uUp.x,uLook.x);
 if(m==1.){
  float side=smoothstep(.64,.94,abs(dot(N,transverse)));
  float skin=side*(1.-smoothstep(.68,1.51,abs(local.y)))*smoothstep(.16,.32,local.z);
  float crown=smoothstep(.25,.88,local.z)-.43;
  float bonnet=smoothstep(.6,.93,abs(dot(N,vertical)))*smoothstep(.46,1.,-local.y);
  N=normalize(N+vertical*(skin*.51*crown)+transverse*(.085*local.x*bonnet));
 }else if(m==2.){
  N=normalize(N+transverse*(local.x*.12)+vertical*(local.z-1.)*.22);
 }
 if(dot(N,V)<0.)N=-N;
 float facing=max(0.,dot(V,N)),edge=fresnel(facing);
 if(m==28.){
  vec3 plate=texture2D(uPlate,local.xz).rgb;
  gl_FragColor=vec4(plate*(.85+.12*facing)*(1.-.12*uMood.x)+.012,uWheel.w<0.?.145:1.);
  return;
 }
 vec3 R=reflect(-V,N);
 bool onRoad=uMotion.z>.5;
 vec3 n=onRoad?worldRay(N):N,ray=onRoad?worldRay(R):R;
 vec3 sun=onRoad?uSun:normalize(vec3(-.63,.67,-.39));
 float night=uMood.x,tunnel=step(1.5,uMotion.z),lit=1.-uMood.y;
 float rough=(m==10.||m==16.||m==19.)?3.3:(m==3.||m==4.||m==7.)?1.65:.36;
 vec3 env=vec3(.23,.26,.33);
 if(!onRoad)env=showroom(R,m==2.);
 if(onRoad&&uHasLocal>.5)env=textureCube(uLocalEnv,ray,rough).rgb;
 else if(onRoad&&uProbe.w>.5){
  vec3 r=vec3(R.x*uProbe.x+R.z*uProbe.y,R.y,R.z*uProbe.x-R.x*uProbe.y);
  env=streetSample(r,mix(uProbe.z,3.,tunnel));
 }
 float hemi=smoothstep(-.8,.88,n.y),direct=max(dot(n,sun),0.)*lit;
 float ao=.66+.34*smoothstep(.08,.78,p.z);
 vec3 warm=mix(vec3(1.,.87,.71),vec3(.68,.77,.99),night);
 vec3 fill=mix(vec3(.22,.265,.34),vec3(.16,.20,.31),night);
 vec3 irradiance=fill*(1.00+.73*hemi)+warm*direct*mix(.80,.30,night);
 if(tunnel>.5)irradiance=vec3(.22,.29,.34)*(.88+.70*hemi);
 float alignment=max(0.,dot(ray,sun));
 vec3 specSun=warm*lit*(1.-tunnel)*mix(1.,.14,night);
 vec3 envLinear=env*env,linearColor;
 if(m==1.||m==12.){
  vec3 pigment=m==12.?vec3(.93,.092,.039):uPaint;
  vec3 base=pigment*pigment;
  float coat=.085+.80*pow(1.-facing,3.6);
  vec3 metallic=mix(vec3(.25),pigment,.52);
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
  linearColor+=specSun*(pow(alignment,44.)*(base*.26+.030)+pow(alignment,340.)*.50);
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
 }else if(m==6.||m==7.||m==27.){
  float metal=m==7.?.52:.79;
  float radial=length(local.yz)/uAxle.z;
  float face=smoothstep(.40,.93,abs(dot(N,transverse)));
  float lathed=face*(1.-smoothstep(.72,.85,radial));
  float sweep=.5+.5*clamp((p.z/uAxle.z-1.)/max(.16,radial),-1.,1.);
  linearColor=envLinear*metal+vec3(.063,.069,.078)*irradiance*ao+specSun*pow(alignment,95.)*.44;
  linearColor+=vec3(.11,.125,.14)*lathed*(.075+.69*sweep*sweep)*(.37+.63*lit)*(1.-.57*night);
 }else if(m==10.){
  float radius=length(local.yz)/uAxle.z;
  float side=smoothstep(.35,.86,abs(dot(N,transverse)));
  float shoulder=smoothstep(.88,.97,radius)*(1.-smoothstep(.98,1.015,radius));
  float bead=1.-smoothstep(.010,.030,abs(radius-.791));
  float rubber=(.018+.010*side+.011*shoulder+.006*bead)*(.46+.82*hemi)*ao;
  linearColor=vec3(.94,.97,1.)*rubber+envLinear*(.012+.058*edge+.025*shoulder);
 }else if(m==8.||m==9.||m==13.){
  vec3 lamp=m==8.?vec3(.84,.94,1.):m==13.?vec3(1.,.40,.045):mix(vec3(.79,.058,.052),vec3(1.,.19,.095),uWheel.y);
  linearColor=lamp*lamp*(.83+.16*facing+uWheel.y*.15);
 }else if(m==20.||m==26.){
  linearColor=vec3(.73,.76,.78)*(.56+.39*hemi);
 }else if(m==11.){
  float offset=local.y+(local.y<0.?uAxle.x:-uAxle.y);
  vec2 radial=vec2(offset,local.z-uAxle.z)/uAxle.z;
  float burnish=.5+.5*radial.y/max(.10,length(radial));
  linearColor=vec3(.105,.108,.112)*irradiance+envLinear*.15;
  linearColor+=vec3(.088,.087,.084)*burnish*burnish*(.39+.61*lit)*(1.-.58*night);
 }else{
  float satin=m==3.||m==4.||m==14.?.16:.061;
  linearColor=vec3(.016,.020,.024)*irradiance*ao+envLinear*satin*(.53+.55*edge);
  if(m==4.)linearColor+=envLinear*(.040+.042*abs(dot(N,transverse)))*hemi;
  if(m==16.)linearColor*=.58;
 }
 vec3 c=sqrt(max(linearColor,vec3(0.)));
 if(!onRoad){
  // Roll off the top of the clearcoat response by luminance while retaining
  // the selected pigment's channel ratios in bright panels.
  if(m==1.||m==12.){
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
 if(uWheel.w<0.)gl_FragColor=vec4(c*.75,.23*max(0.,1.-1.8*p.z));
 else gl_FragColor=vec4(c,1.);
}
