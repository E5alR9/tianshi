precision highp float;
attribute vec3 aPos,aNor;
attribute vec2 aMat;
attribute vec2 aExtUV;varying vec2 extUV;
uniform float uExternalRig;uniform vec3 uExtHub[4];
uniform vec3 uRight,uUp,uLook,uCenter,uAxle;
uniform vec4 uLens,uWheel;
varying vec3 eye,nrm,p;
varying float mat;
uniform vec4 uDynamics;
uniform float uPitch,uRigid,uCabinSteer,uSteerTurn,uVanSteer;
uniform vec4 uTire;uniform float uLoose;
uniform vec3 uRigidCenter[4],uRigidRest[4];
uniform vec4 uRigidRotation[4],uRigidKnuckle[4];
attribute float aPart;uniform float uPartOn;uniform vec4 uPartQ[32],uPartT[32];varying vec3 vDmg; // 板金（TianshiDamage）：x 凹多深、y 刮漆、z 玻璃
vec3 qrot(vec4 q,vec3 x){return x+2.*cross(q.xyz,cross(q.xyz,x)+q.w*x);}
varying vec3 local;
// Eight bounded, plastic contact dents, supplied independently for each car.
// Centers/radii/depths are meters in original mesh coordinates (x lateral,y
// longitudinal,z up). Directions point outward. No time animation/pose lock.
uniform float uDentCount;
uniform vec4 uDentCenterRadius[8];
uniform vec4 uDentNormalDepth[8];
// 板金版：中心在外皮上，平底（法線長度－1）＋往外漸淡，越往車裡推得越少，所以裡外一起動、不會翻面。
// 中心半徑那格的整數部分／2＝刮漆 0～9。CPU 版在 next-src/damage.ts 的 push。
void plasticDent(inout vec3 v,inout vec3 n){
 vec3 o=v;
 for(int j=0;j<8;j++){
  if(float(j)<uDentCount){
   vec4 cr=uDentCenterRadius[j],nd=uDentNormalDepth[j];
   float code=floor(cr.w*.5),R=cr.w-2.*code,len=length(nd.xyz);vec3 a=nd.xyz/len,d=v-cr.xyz;
   float s=-dot(d,a);vec3 t=d+a*s;float r=length(t),L=max(.3,2.4*nd.w),u=clamp((r-len+1.)/R,0.,1.),w=clamp(s/L,0.,1.);
   float A=1.-u*u*(3.-2.*u),B=1.-w*w*(3.-2.*w),dep=nd.w*(1.+.17*smoothstep(.02,.08,nd.w)*sin(dot(o,vec3(13.,9.,16.)))*sin(dot(o,vec3(-9.,12.,7.))));
   vec3 g=dep*(-6.*u*(1.-u)*B/(R*max(r,.001))*t+6.*w*(1.-w)*A/L*a);
   n=normalize(n+g*(dot(a,n)/max(.25,1.-dot(a,g))));
   v-=a*dep*A*B;vDmg.x+=dep*A*B;vDmg.y=max(vDmg.y,code/9.*A*(1.-clamp(s/.22,0.,1.)));
  }
 }
 // 輪胎不動：凹進來的板子停在胎面外（前輪會打方向，多留一點）
 if(uRigid>.5)for(int j=0;j<4;j++){
  vec3 c=uRigidCenter[j];float keep=.395,half_=j<2?.17:.205;
  vec2 q=v.yz-c.yz;float e=length(q),f=length(o.yz-c.yz);
  if(abs(v.x-c.x)<half_&&e<keep&&e<f)v.yz=c.yz+q/max(e,.001)*min(f,keep);
 }
}

void main(){
 p=aPos*.0001;
 vec3 n=aNor;
 mat=aMat.x;local=p;extUV=aExtUV;
 // Plate corners carry signed texture coordinates in the two spare normal components.
 if(aMat.x==28.){
   local.xz=aNor.xz*.5+.5;
   n=vec3(0.,sign(aNor.y),0.);
 }
 // The verified source separate STEER range rotates rigidly about its
 // licensed node origin and column axis; UV/local remain in source space.
 if(abs(uCabinSteer)>.000001){
  vec3 pivot=vec3(-.172989264,-.727010190,.678496957);
  vec3 axis=normalize(vec3(.006727,-.999662,.025098));
  float h=uCabinSteer*.5;vec4 q=vec4(axis*sin(h),cos(h));
  p=qrot(q,p-pivot)+pivot;n=qrot(q,n);
 }
 // 9 號組＝方向盤：繞轉向柱轉，其餘姿勢跟車身走
 bool steerPart=aMat.y>8.5;
 if(steerPart){
  vec3 pivot=vec3(.385,-.455,.698),axis=vec3(0.,-.913545,-.406737);if(uVanSteer>.5){pivot=vec3(.36,-.335,.80);axis=vec3(0.,-.932546,-.361028);}
  float h=uSteerTurn*.5;vec4 q=vec4(axis*sin(h),cos(h));
  p=qrot(q,p-pivot)+pivot;n=qrot(q,n);
 }
 // Only body group zero; UVs/local preserve the original plate/paint mapping.
 vDmg=vec3(0.);float pid=mod(aPart,64.);
 if(aMat.y<.5&&uDentCount>.5&&aMat.x!=30.&&aMat.x!=28.&&(pid<20.5||pid>30.5))plasticDent(p,n); // 玻璃、燈、車牌不彎
 if(uPartOn>.5&&aPart>.5){int k=int(mod(aPart,64.)+.5);p=qrot(uPartQ[k],p*uPartT[k].w)+uPartT[k].xyz;n=qrot(uPartQ[k],n);} // 車門、車蓋、尾翼
 if(uRigid>.5){
   if(aMat.y>.5&&!steerPart&&uLoose<.5){
    bool caliper=aMat.y>4.5;float group=caliper?aMat.y-4.:aMat.y;
    for(int j=0;j<4;j++)if(abs(group-float(j+1))<.1){
     vec3 d=p-uRigidRest[j],phys=vec3(-d.y,d.z,-d.x);
     vec4 rotation=caliper?uRigidKnuckle[j]:uRigidRotation[j];
     vec3 r=qrot(rotation,phys),nn=qrot(rotation,vec3(-n.y,n.z,-n.x));
     p=uRigidCenter[j]+vec3(-r.z,-r.x,r.y);n=vec3(-nn.z,-nn.x,nn.y);local.yz-=uRigidRest[j].yz;
     if(!caliper&&(uTire[j]>1.5||uTire[j]>.5&&aMat.x==10.))p=vec3(0.,0.,-40.); // 掉了、爆胎
    }
   }
 }else if(aMat.y>.5&&!steerPart&&uLoose<.5){
   // Groups 5–8 are fixed calipers on the same hubs as wheel groups 1–4.
   bool caliper=aMat.y>4.5;
   float group=caliper?aMat.y-4.:aMat.y;
   float y=group<2.5?-uAxle.x:uAxle.y;
   vec3 hub=vec3(sign(p.x)*uDynamics.w,y,uAxle.z);
   if(uExternalRig>.5)for(int j=0;j<4;j++)if(abs(group-float(j+1))<.1)hub=uExtHub[j];
   y=hub.y;
   float spin=caliper?0.:uWheel.x;
   vec2 sc=vec2(sin(spin),cos(spin));
   mat2 w=mat2(sc.y,sc.x,-sc.x,sc.y);
   p.yz=w*(p.yz-hub.yz)+hub.yz;
   n.yz=w*n.yz;
   local.yz-=hub.yz;
   float track=hub.x;
   if(group<2.5){
     float tangent=tan(uDynamics.x);
     float angle=atan(tangent/(1.-track*tangent/(uAxle.x+uAxle.y)));
     float c=cos(angle),s=sin(angle);
     mat2 steer=mat2(c,s,-s,c);
     vec2 pivot=vec2(track,y);p.xy=steer*(p.xy-pivot)+pivot;
     n.xy=steer*n.xy;
   }
 }else{
   float roll=uDynamics.y;
   mat2 pitch=mat2(cos(uPitch),-sin(uPitch),sin(uPitch),cos(uPitch));
   mat2 bank=mat2(cos(roll),sin(roll),-sin(roll),cos(roll));
   p.z-=.48;p.yz=pitch*p.yz;p.xz=bank*p.xz;p.z+=.48+uDynamics.z;
   n.yz=pitch*n.yz;n.xz=bank*n.xz;
 }
 vec3 v=p;
 v.z*=uWheel.w; n.z*=uWheel.w;
 eye=vec3(dot(uRight,v),dot(uUp,v),dot(uLook,v))+uCenter;
 nrm=vec3(dot(uRight,n),dot(uUp,n),dot(uLook,n));
 gl_Position=vec4(eye.xy*uLens.xy+eye.z*uLens.zw,.99993*eye.z-.18,eye.z);
}
