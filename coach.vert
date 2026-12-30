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
uniform float uPitch,uRigid,uCabinSteer;
uniform vec3 uRigidCenter[4],uRigidRest[4];
uniform vec4 uRigidRotation[4],uRigidKnuckle[4];
vec3 qrot(vec4 q,vec3 x){return x+2.*cross(q.xyz,cross(q.xyz,x)+q.w*x);}
varying vec3 local;
// Eight bounded, plastic contact dents, supplied independently for each car.
// Centers/radii/depths are meters in original mesh coordinates (x lateral,y
// longitudinal,z up). Directions point outward. No time animation/pose lock.
uniform float uDentCount;
uniform vec4 uDentCenterRadius[8];
uniform vec4 uDentNormalDepth[8];
void plasticDent(inout vec3 v,inout vec3 n){
 vec3 original=v;
 for(int j=0;j<8;j++){
  if(float(j)<uDentCount){
   vec4 cr=uDentCenterRadius[j],nd=uDentNormalDepth[j];
   float radius=max(.10,cr.w),nr=max(.12,radius*.72);
   vec3 axis=normalize(nd.xyz),d=v-cr.xyz;
   float longitudinal=dot(d,axis);vec3 tangent=d-axis*longitudinal;
   float radial2=dot(tangent,tangent)/(radius*radius)+longitudinal*longitudinal/(nr*nr);
   if(radial2<1.){
    float t=1.-radial2,depth=min(max(nd.w,0.),radius*.28);
    vec3 displacement=-axis*depth;
    vec3 gradient=-4.*t*(tangent/(radius*radius)+axis*longitudinal/(nr*nr));
    // Jacobian rank-one inverse transpose for a smooth, displaced surface.
    // Depth bounded relative to radius prevents individual dent foldover.
    float denominator=max(.20,1.+dot(gradient,displacement));
    vec3 nn=n-gradient*(dot(displacement,n)/denominator);
    if(dot(nn,nn)>.00001)n=normalize(nn);
    v+=displacement*t*t;
   }
  }
 }
 vec3 total=v-original;
 if(dot(total,total)>.2025)v=original+normalize(total)*.45;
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
 // Only body group zero; UVs/local preserve the original plate/paint mapping.
 if(aMat.y<.5&&uDentCount>.5)plasticDent(p,n);
 if(uRigid>.5){
   if(aMat.y>.5){
    bool caliper=aMat.y>4.5;float group=caliper?aMat.y-4.:aMat.y;
    for(int j=0;j<4;j++)if(abs(group-float(j+1))<.1){
     vec3 d=p-uRigidRest[j],phys=vec3(-d.y,d.z,-d.x);
     vec4 rotation=caliper?uRigidKnuckle[j]:uRigidRotation[j];
     vec3 r=qrot(rotation,phys),nn=qrot(rotation,vec3(-n.y,n.z,-n.x));
     p=uRigidCenter[j]+vec3(-r.z,-r.x,r.y);n=vec3(-nn.z,-nn.x,nn.y);local.yz-=uRigidRest[j].yz;
    }
   }
 }else if(aMat.y>.5){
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
