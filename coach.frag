precision highp float;
varying vec3 eye,nrm,p;
varying float mat;
varying vec3 local;
uniform vec3 uMotion;
float hash21(vec2 p){return fract(52.982*fract(dot(p,vec2(.06711,.005837))));}
uniform vec3 uPaint;
uniform vec4 uWheel;
uniform vec2 uMood;
float sat(float a){return clamp(a,0.,1.);}
float energy(float x,float a,float w){return sat(1.-abs(x-a)/w);}
float sp(float a){float b=sat(a);b*=b;b*=b;b*=b;return b*b;}
// Eight cube probes per course, baked in road axes. Each row contains
// forward, right, back, left, ceiling and ground (128x128 per face).
uniform sampler2D uStreet,uPlate;
uniform vec4 uProbe;
vec3 streetSample(vec3 r,float phase){
 vec3 a=abs(r);float side;vec2 q;
 if(a.y>max(a.x,a.z)){
  side=r.y>0.?4.:5.;q=vec2(r.x,r.z*sign(r.y))/a.y;
 }else if(a.x>a.z){
  side=r.x>0.?1.:3.;q=vec2(-r.z*sign(r.x),-r.y)/a.x;
 }else{
  side=r.z>0.?0.:2.;q=vec2(r.x*sign(r.z),-r.y)/a.z;
 }
 vec2 uv=vec2(side,.0)+.5+q*.492;
 float fr=smoothstep(.12,.88,fract(phase));
 vec2 s=vec2(.16666667,.125);
 vec3 a0=texture2D(uStreet,uv*s+vec2(0.,floor(phase)*.125)).rgb;
 vec3 a1=texture2D(uStreet,uv*s+vec2(0.,mod(floor(phase)+1.,8.)*.125)).rgb;
 return mix(a0,a1,fr);
}
void main(){
 if(mat>27.5){
   vec3 albedo=texture2D(uPlate,local.xz).rgb;
   float l=.81+.17*abs(dot(normalize(nrm),normalize(eye)));
   gl_FragColor=vec4((vec3(.018,.024,.035)+albedo*l)*(1.-.11*uMood.x),uWheel.w<0.?.145:1.);
   return;
 }
 vec3 V=-normalize(eye), n=normalize(nrm);
 if(dot(V,n)<0.)n=-n;
 vec3 R=reflect(-V,n);
 float d=clamp(dot(V,n),0.,1.);
 float F=pow(1.-d,3.);
 vec3 light=normalize(vec3(-.55,.71,-.49));
 float l=.47+.49*dot(n,light);
 float ao=.52+.48*smoothstep(.08,.68,p.z);
 float k=R.y+.115*R.x+.02;
 float sky=smoothstep(-.02,.032,k);
 float glare=energy(k,.07,.195);
 float bands=energy(k-.032*sin(R.x*24.),.012,.093);
 float band2=energy(k-.102*R.x,.56,.035);
 float halo=sp(dot(R,normalize(vec3(-.53,.21,.84))));
 float w=energy(R.x,-.68,.076)*smoothstep(.1,.7,k);
 vec3 skytop=mix(vec3(.37,.54,.843),vec3(.136,.125,.282),uMood.x);
 vec3 sun=mix(vec3(1.,.564,.32),vec3(1.,.14,.39),uMood.x);
 vec3 env=mix(vec3(.094,.114,.177)+.10*energy(k,-.46,.07),mix(sun*1.25,skytop,smoothstep(.0,.52,k)),sky);
 env+=vec3(.35,.34,.36)*glare-vec3(.416,.39,.4)*bands;
 env+=vec3(.92,.952,1.)*(smoothstep(.928,.956,R.y)*.236+band2*.388+w*.644+energy(k,.197,.009)*.61);
 env+=sun*(halo*1.31+sp(dot(R,normalize(vec3(.92,.368,-.4))))*1.42);
 env+=vec3(.62,.81,1.)*sp(dot(R,normalize(vec3(-.61,.57,-.54))))*.723;
 // Reflected street lights, high rises and tunnel ceilings move in the paint.
 float run=uMotion.z,angle=atan(R.x,R.z)+uMotion.y;
 float street=angle*5.6+uMotion.x*.041+p.x*.18;
 float tiles=abs(fract(street)-.5);
 float building=smoothstep(.41,.48,tiles);
 float roof=.12+.41*hash21(vec2(floor(street),1.));
 float glass=(1.-smoothstep(roof-.024,roof+.04,k))*smoothstep(-.02,.06,k);
 vec3 lightBar=mix(vec3(1.,.68,.41),vec3(.42,.73,1.),uMood.x);
 env=mix(env,vec3(.117,.131,.201)+env*.16+building*lightBar*.51,glass*(.47+uMood.x*.33)*run);
 float pass=energy(fract(.023*uMotion.x+R.z*.61+p.y*.036),.5,.086);
 env+=lightBar*pass*run*(.28+.44*uMood.x)*smoothstep(.18,.4,k);
 if(uMotion.z>1.5){
  env=env*.39+vec3(.41,.78,1.)*pass*.9+lightBar*energy(abs(R.x),.63,.068)*.64;
 }
 float m=floor(mat+.5);
 vec3 c;
 if(m<1.5||m==12.){
  vec3 base=m==12.?vec3(.95,.086,.033):uPaint;
  vec3 hue=mix(base,base*base,.64);
  float diffuse=.121+.728*l+.17*smoothstep(-.08,.07,k);
  c=mix(hue,base,l)*diffuse;
  float stripe=energy(k,.167,.058);
  float roll=energy(k,-.124,.053);
  c+=vec3(.81,.844,.957)*(.141*stripe+.073*roll);
  c*=1.-.214*energy(k,-.056,.114);
  c+=base*(.14*energy(k,.166,.242)+.293*pow(l,4.));
  c+=env*(.177+.458*F+.049*max(base.b,base.g));
  c+=vec3(1.,.96,.841)*(.14*band2+.46*pow(max(0.,dot(R,light)),124.));
  c+=vec3(.38,.49,.77)*F*.29;
  c=mix(c,c*vec3(.78,.815,.905),uMood.x);
 }else if(m==2.||m==15.||m==22.){
   c=vec3(.012,.026,.048)+env*(.091+.323*F+sky*.102);
   c+=vec3(.18,.20,.29)*(.27*energy(k,.54,.17)+energy(k,.18,.009)*.29);
   c+=vec3(.169,.198,.22)*energy(k,.146,.061);
   if(p.y>.56&&p.z>.78)c+=vec3(.24,.13,.05)*step(.94,fract((.86*p.y-.51*p.z)*14.))*.36;
 }else if(m==8.||m==9.){
  c=m==8.?vec3(.87,1.,1.):vec3(1.,.042,.085)*vec3(1.,1.+uWheel.y*4.,1.+uWheel.y*.75);
  c*=.96+.12*step(.2,fract(abs(p.x)*91.));
  if(m==9.) c+=vec3(.3,.156,.092)*uWheel.y;
 }else if(m==6.||m==7.||m==27.||m==11.){
  c=(m==11.?vec3(.17,.169,.177)*l+.043:env*(m==6.?.71:.49)+vec3(.12,.117,.14)*l);
  if(m==7.)c=mix(c,vec3(.078,.09,.124),.13);
 }else if(m==26.||m==20.)c=vec3(.98,.977,1.)*(.86+l*.16);
 else if(m==10.||m==16.||m==25.||m==5.){
  c=vec3(.012,.015,.024)+vec3(.061,.061,.072)*l*l;
  if(m==10.){
   float a=atan(local.y,local.z);
   float groove=step(.76,fract(11.*abs(local.x)+a*16.+abs(local.x)*2.));
   c+=env*(.024+.025*F);c*=1.-groove*.3*step(.2,abs(n.z)+abs(n.y)*.55);
   c+=.012*hash21(floor(vec2(a*150.,local.x*266.)));
  }
  else c*=.52;
 }else if(m==13.)c=vec3(1.,.44,.05);
 else {
  c=(vec3(.032,.039,.059)+.102*l*l+env*(.084+.156*F))*(m==4.||m==14.?1.:.55);
 }
 // Layer a clear dielectric coat over pigment and filtered local reflections.
 if(uProbe.w>.5){
  vec3 ray=vec3(R.x*uProbe.x+R.z*uProbe.y,R.y,R.z*uProbe.x-R.x*uProbe.y);
  float tun=step(1.5,run);
  float follow=uMotion.x*.041;
  vec3 offset=vec3(.27*p.x,.09*p.z-.036,.054*p.y);
  vec3 ref=streetSample(normalize(ray+offset+vec3(0.,0.,.09*sin(follow))),mix(uProbe.z,3.,tun));
  float above=smoothstep(-.16,.43,ray.y);
  vec3 zenith=mix(vec3(.393,.53,.777),vec3(.127,.192,.40),uMood.x);
  vec3 city=mix(vec3(.99,.462,.18),vec3(.54,.37,1.),uMood.x);
  vec3 over=mix(zenith,vec3(.15,.204,.306),tun);
  ref=mix(ref,over,smoothstep(.763,1.,ray.y)*(.66-.39*tun));
  float lane=1.-smoothstep(.018,.089,abs(fract(follow*.32+ray.z*.65+p.x*.035+p.y*.118)-.5));
  float sweep=1.-smoothstep(.018,.086,abs(fract(follow*.68+ray.z*.83+p.y*.09)-.5));
  vec3 edgeLight=mix(city*1.25,vec3(.314,.715,1.),tun);
  ref+=edgeLight*above*(.036+.168*lane+.57*tun*sweep);
  ref+=vec3(.70,.82,1.)*max(0.,ray.y)*.094;
  float f0=.058+.89*pow(1.-d,4.);
  float posLight=clamp(.55+.385*n.y+.117*n.x,.181,1.);
  float hemi=smoothstep(-.5,.85,n.y);
  float key=pow(max(0.,dot(R,normalize(vec3(-.46,.39,.81)))),56.);
  vec3 source=mix(vec3(1.,.922,.847),vec3(.76,.799,1.),uMood.x);
  vec3 sumLight=mix(source,vec3(.486,.639,.953),tun);
  if(m==1.||m==12.){
   vec3 base=m==12.?vec3(.92,.061,.014):uPaint;
   vec3 solid=base*base*(.115+.563*posLight+.17*hemi)*sumLight;
   solid*=1.-.247*uMood.x-.137*tun;
   solid*=.62+.38*smoothstep(.24,.873,p.z);
   float br=dot(ref,vec3(.28,.58,.14));
   float fleck=hash21(floor(p.xy*407.));
   float metal=.217+.62*f0+.136*hemi;
   vec3 coat=ref*ref*mix(vec3(1.),base*.62+.38,.385);
   vec3 result=solid*(1.-.56*f0)+coat*(metal+.176*br);
   result+=vec3(1.,.987,.941)*key*(.538-.32*tun);
   result+=sumLight*(sp(dot(R,normalize(vec3(.54,.63,-.53))))*.108);
   c=sqrt(max(vec3(0.),result))*(1.006+.022*(fleck-.5));
   c*=.939+.107*br+.035*lane;
   c+=vec3(.862,.896,1.)*pow(abs(dot(R,normalize(vec3(-.87,.47,.156)))),190.)*.21;
   c+=vec3(.26,.37,.56)*max(0.,f0-.26)*.37;
   float grazing=abs(ray.x+.17*p.x);
   float strip=energy(ray.y+.078*p.z-.035*p.x,.257,.068);
   float door=energy(ray.y+.11*p.z,.054,.071);
   float curve=energy(grazing+.077*ray.z,.675,.138);
   float directional=.615+.286*sin(follow+.816*p.y);
   float rim=step(.015,abs(n.x))*energy(abs(n.x)+.17*n.y,.883,.149);
   vec3 cool=mix(vec3(.81,.884,1.),vec3(.146,.622,1.),uMood.x);
   vec3 warm=mix(vec3(1.,.705,.448),vec3(.994,.136,.516),uMood.x);
   vec3 wall=mix(cool,warm,smoothstep(-.15,.15,p.x));
   c+=wall*(curve*(.093+.25*lane)+.125*rim+.267*strip)*directional;
   c*=1.-.238*door;
   c+=cool*.093*energy(ray.y,.58,.158);
   c+=wall*.185*energy(p.z-.064*abs(p.x),.746,.055)*max(0.,1.-abs(n.y))*directional;
   c+=wall*.074*energy(p.z-.043*abs(p.x),.39,.038);
   c+=vec3(.87,.029,.021)*energy(p.z,.629,.152)*smoothstep(.41,.69,abs(p.x))*smoothstep(1.69,2.13,p.y)*(.048+.167*uWheel.y);
   c*=mix(1.,.774,smoothstep(.75,.95,p.z)*smoothstep(.89,.99,abs(n.y))*uMood.x);
  }else if(m==2.||m==15.||m==22.){
   float grazing=.274+.493*F;
   c=mix(vec3(.016,.033,.057),vec3(.047,.064,.108),hemi);
   c+=ref*(grazing+.32*above);
   c+=vec3(.833,.918,1.)*energy(abs(ray.x),.5,.017)*.119*above;
   c+=sumLight*(.17*key+.106*lane*above);
   c*=mix(1.,.81,tun);
   if(p.y>.68&&p.z>.812)c*=1.-.072*step(.932,fract((.86*p.y-.51*p.z)*14.));
  }else if(m==4.||m==3.||m==19.||m==14.){
   c=mix(c,vec3(.032,.04,.056)+ref*(.108+.18*f0)+vec3(.067,.069,.091)*posLight,.646);
  }else if(m==6.||m==7.||m==27.){
   c=mix(c,ref*(m==7.?.713:.921)+vec3(.097,.099,.113)*hemi,.693);
   c+=vec3(1.)*key*.34;
  }else if(m==10.){
   c=c*.68+vec3(.043,.044,.052)*posLight+ref*.077*f0;
  }
 }
 if(m==4.||m==19.){
  vec2 f=vec2(local.x+local.y,local.y+local.z)*111.;
  c*=.90+.135*mod(floor(f.x)+floor(f.y),2.);
 }
 if(m==16.&&abs(p.y)>1.8){
  vec2 cell=vec2(p.x*55.,p.z*62.);
  cell.x+=.5*mod(floor(cell.y),2.);
  c+=vec3(.067,.071,.089)*step(.417,length(fract(cell)-.5));
 }
 if(m!=8.&&m!=9.&&m!=26.)c*=ao;
 if(m!=8.&&m!=9.&&m!=26.&&uMotion.z>1.5&&uProbe.w<.5)c=c*vec3(.49,.68,.83)+vec3(.032,.081,.163)*l;
 if(m==1.)c+=vec3(.168,.25,.47)*energy(k,.344,.024)*.35;
 if(m==12.||m==1.)c*=.985+.03*hash21(floor((p.xy+vec2(0.,p.z))*395.));
 c+=vec3(.35,.65,1.)*uWheel.z*energy(p.z,.194,.28)*.356;
 if(uWheel.w<0.)gl_FragColor=vec4(c*.81,.26*max(0.,1.-1.8*p.z));
 else gl_FragColor=vec4(c,1.);
}
