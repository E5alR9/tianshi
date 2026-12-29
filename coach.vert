precision highp float;
attribute vec3 aPos,aNor;
attribute vec2 aMat;
uniform vec3 uRight,uUp,uLook,uCenter,uAxle;
uniform vec4 uLens,uWheel;
varying vec3 eye,nrm,p;
varying float mat;
uniform vec4 uDynamics;
varying vec3 local;
void main(){
 p=aPos*.0001;
 vec3 n=aNor;
 mat=aMat.x;local=p;
 // Plate corners carry signed texture coordinates in the two spare normal components.
 if(aMat.x==28.){
   local.xz=aNor.xz*.5+.5;
   n=vec3(0.,sign(aNor.y),0.);
 }
 if(aMat.y>.5){
   float y=aMat.y<2.5?-uAxle.x:uAxle.y;
   vec2 sc=vec2(sin(uWheel.x),cos(uWheel.x));
   mat2 w=mat2(sc.y,sc.x,-sc.x,sc.y);
   p.yz=w*(p.yz-vec2(y,uAxle.z))+vec2(y,uAxle.z);
   n.yz=w*n.yz;
   local.yz-=vec2(y,uAxle.z);
   float track=sign(p.x)*uDynamics.w;
   if(aMat.y<2.5){
     float c=cos(uDynamics.x),s=sin(uDynamics.x);
     mat2 steer=mat2(c,s,-s,c);
     vec2 pivot=vec2(track,y);p.xy=steer*(p.xy-pivot)+pivot;
     n.xy=steer*n.xy;
   }
 }else{
   float spring=uDynamics.z,roll=uDynamics.y;
   p.z+=roll*p.x+spring*(p.y*.40-.14);
   p.x-=roll*(p.z-.24);
   n.z+=roll*n.x+spring*.40*n.y;
   n.x-=roll*n.z;
 }
 vec3 v=p;
 v.z*=uWheel.w; n.z*=uWheel.w;
 eye=vec3(dot(uRight,v),dot(uUp,v),dot(uLook,v))+uCenter;
 nrm=vec3(dot(uRight,n),dot(uUp,n),dot(uLook,n));
 gl_Position=vec4(eye.xy*uLens.xy+eye.z*uLens.zw,.99993*eye.z-.18,eye.z);
}
