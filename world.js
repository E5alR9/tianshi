"use strict";
const envV=`precision highp float;
attribute vec3 pos,shade,uv;
uniform vec3 origin,rt,up,fw;
uniform vec4 lens;
varying vec3 color,info;
varying float depth;
void main(){
 vec3 v=pos-origin;depth=dot(v,fw);
 gl_Position=vec4(vec2(dot(v,rt),dot(v,up))*lens.xy+depth*lens.zw,depth*.99993-.18,depth);
 color=shade;info=uv;
}`;
const envF=`precision highp float;
varying vec3 color,info;
varying float depth;
uniform vec4 state;
uniform vec3 car0,car1,car2,car3,car4,car5,car6,car7;
uniform float size,halfRoad;
float hash(vec2 p){vec3 p3=fract(vec3(p.xyx)*.1031);p3+=dot(p3,p3.yzx+33.33);return fract((p3.x+p3.y)*p3.z);}
float shadow(vec3 c){
 float d=abs(info.y-c.y);
 vec2 r=vec2(abs(info.x-c.x),min(d,abs(d-size)));
 float dx=abs(r.x),dz=abs(r.y);
 vec2 q=max(vec2(0.),r-vec2(.70,1.61));
 float occlusion=(1.-smoothstep(.06,.563,length(q)))*.89;
 float tyre=(1.-smoothstep(.08,.325,length(vec2(dx-.807,dz-1.361))))*.995;
 float soft=.338*(1.-smoothstep(.46,1.27,length(r*vec2(.748,.39))));
 return max(tyre,occlusion+soft*(1.-occlusion))/(1.+c.z*.83);
}
void main(){
 float fog=smoothstep(65.,454.,depth);
 float night=state.x;
 vec3 c=color;float m=info.z;
 if(m<.5){
  float x=info.x,z=info.y;
  float grain=hash(floor(info.xy*vec2(58.,29.)));
  float fine=hash(floor(info.xy*vec2(103.,97.)));
  grain=mix(grain*.69+fine*.31,.51,smoothstep(11.,51.,depth));
  float tunnel=step(color.r,.10)*step(.085,color.r);
  float y=abs(x)/halfRoad;
  float u=abs(fract(x/4.6+.5)-.5);
  float worn=smoothstep(.03,.17,abs(u-.185));
  float wet=.041*sin(x*13.)+.17*hash(floor(vec2(x*4.,z*.14)))+.12*hash(floor(vec2(x*31.,z*.28)));
  float spec=(.41+.34*sin(x*1.1+state.z*2.))*.058+.07*exp(-abs(x-1.)*.36);
  c*=.87+.18*worn+grain*.12;c+=vec3(.066,.059,.08)*wet;
  c+=mix(vec3(1.,.57,.29),vec3(.26,.24,.77),night)*spec*(.28+grain*.94);
  c+=mix(vec3(1.,.16,.036),vec3(.03,.44,.93),night)*pow(y,12.)*.28;
  float edge=pow(y,4.);
  float patchy=smoothstep(.32,.85,.5+.36*sin(.82*x+.04*z)+.19*sin(3.9*x+.25*z)+.1*grain);
  float railshine=sin(x*1.68+z*.037+state.z*2.8);
  float azimuth=state.z+atan(x,depth);
  float gleam=pow(max(0.,cos(azimuth-.44)),8.)*pow(1.-abs(.52-y),3.);
  float head=pow(max(0.,1.-abs(abs(x)-7.3)*.43),2.)*(.6+.39*railshine);
  float joint=step(.984,fract((z+sin(x*4.)*.062)*.05));
  float tyre=1.-smoothstep(.039,.082,abs(u-.207));
  c*=1.-.11*tyre-.29*joint-.16*edge;
  c+=vec3(1.,.71,.45)*gleam*(1.-night)*(.172+patchy*.237)*(.31+grain*.89);
  c+=mix(vec3(.972,.632,.474),mix(vec3(.156,.429,1.),vec3(1.,.093,.424),.5+.5*railshine),night)*head*(.23+.46*night)*(.42+grain)*(.33+patchy);
  float beam=abs(fract((z-x*.46)/36.)-.5);
  c*=.84+.16*smoothstep(.02,.046,beam);
  c+=tunnel*vec3(.035,.095,.178)*(.6+.35*cos(z*.51));
  float dash=step(.057,fract(z*.071428))*step(fract(z*.071428),.48);
  if((u<.018&&dash>.5&&y<.75&&depth<168.)||abs(y-.944)<.011)c=vec3(.835,.865,.896)*(.82+grain*.16);
  if(y>.972)c=mix(vec3(.984,.268,.08),vec3(.85,.871,.874),step(.5,fract(z*.125)));
  if(z<2.5)c=mix(vec3(.075,.08,.11),vec3(.93),mod(floor((x+14.)/.625)+floor(z/.625),2.));
  float sh=max(max(shadow(car0),shadow(car1)),max(shadow(car2),max(shadow(car3),shadow(car4))));
  if(car5.x<50.)sh=max(sh,max(shadow(car5),max(shadow(car6),shadow(car7))));
  c*=1.-sh;
  vec2 D=info.xy-car0.xy;
  float brake=max(0.,1.-abs(abs(D.x)-.65)*2.24)*max(0.,1.-abs(D.y+2.42)*.41);
  c+=vec3(.26,.011,.014)*brake*(.3+.76*night)*(.5+grain)/(1.+car0.z);
  c+=vec3(.16,.21,.285)*smoothstep(4.,9.,D.y)*(1.-smoothstep(10.,35.,D.y))*(1.-smoothstep(.24,2.7,abs(abs(D.x)-1.4)))*max(night,tunnel);

  c+=vec3(.023,.4,.89)*state.w*(1.-smoothstep(.03,.86,abs(abs(D.x)-.577)))*(1.-smoothstep(1.,6.,abs(D.y+2.)))/(1.+car0.z);
 }else if(m>1.5&&m<2.5){
  vec2 uv=info.xy;
  vec2 f=fract(uv);float cell=hash(floor(uv));
  float pane=step(.15,f.x)*step(.28,f.y)*step(f.y,.83);
  c+=vec3(.066,.069,.086)*pane*cell;
  if(cell>.793-.17*night&&pane>.5)c+=mix(vec3(.94,.46,.15),vec3(.3,.71,.96),step(.921,cell))*(.49+night*.49)*(.78+.21*hash(floor(uv*4.)));
  c*=mix(.76,1.,fract(uv.x*.05));
  float glint=step(.946,f.x)+step(.946,f.y);
  c+=mix(vec3(.186,.123,.089),vec3(.038,.085,.158),night)*glint*.53;
  c+=vec3(.16,.12,.17)*smoothstep(.36,.53,f.x)*pane*(1.-night)*smoothstep(.5,1.,cell);
  c*=.86+.14*step(.05,f.x);
 }else if(m>2.5&&m<3.5){
  float q=fract(info.x*.56-abs(info.y-.5)*.68);
  c=mix(vec3(.04,.041,.089),c,step(q,.47));
 }else if(m>3.5&&m<4.5){
  if(depth<4.18)discard;
  float q=fract(info.y*.3+abs(info.x-.5)*.94);
  c=mix(vec3(.06,.096,.18),c,step(.44,q));
  if(abs(info.x-.5)>.437)c=vec3(.949);
 }else if(m>4.5&&m<5.5){
  float a=hash(floor(info.xy*vec2(.5,3.6)));
  c+=vec3(.35,.217,.145)*a*pow(max(0.,sin(info.x*.06)),6.);
  c+=vec3(.135,.136,.159)*a;
  c+=vec3(.96,.55,.25)*pow(max(0.,sin(info.x*.037+state.z*.24)),8.)*a*a*.41;
  c*=.77+.23*hash(floor(info.xy*vec2(.46,12.)));
 }else if(m>5.5&&m<6.5){
  float h=info.x,z=info.y;
  float tile=fract(z*.414),row=fract(h*1.12);
  float seam=smoothstep(.928,.979,tile)+smoothstep(.914,.959,row);
  c=mix(vec3(.073,.082,.137),vec3(.2,.232,.317),smoothstep(.15,3.8,h));
  c+=.025*hash(floor(vec2(h*111.,z*119.)));
  c+=vec3(.053,.126,.226)*exp(-abs(h-6.94)*.82);
  c+=mix(vec3(.04,.24,.46),vec3(.35,.028,.136),step(.5,fract(z/24.)))*pow(max(0.,cos(z*.5236)),5.)*min(1.,.34+h*.13);
  c-=.059*seam;
  if(h<1.52&&h>1.3)c=mix(vec3(.03),vec3(.86,.54,.128),step(.52,fract(z*1.5+h)));
 }else if(m>6.5&&m<7.5){
  float h=info.y,u=info.x;
  float grain=hash(floor(vec2(u,h)*vec2(23.,25.)));
  float twig=sin(35.*h-9.*u)+.66*sin(h*61.+u*4.2)+.49*sin(h*106.);
  if(abs(u-.5)*2.>1.-.109*(1.5+twig)-grain*.14 && depth<138.) discard;
  c*=.81+grain*.27+.15*twig;
  c+=vec3(.063,.046,.033)*smoothstep(.61,1.,h);
 }else if(m>7.5){
  float stripe=step(.85,fract(info.y*.247));
  c+=.049*stripe+.026*hash(floor(info.xy*24.));
  c+=vec3(.022,.055,.115)*(.65+.35*sin(info.y*.512));
 }
 vec3 amb=mix(mix(vec3(.986,.611,.478),vec3(.109,.127,.282),night),vec3(.86,.672,.726),state.y);
 gl_FragColor=vec4(mix(c,amb,fog*.94),1.);
}`;
function buildWorld(t){
 if(!ready||scene?.track===t)return;
 if(scene)gl.deleteBuffer(scene.vbo);
 const Wd=t.width,night=t.index===1,bridge=t.index===2;
 let verts=new Float32Array(t.N*9*(night?437:512)),ptr=0,first=[],road=night?0x12162a:bridge?0x363849:0x303042,steel=night?0x242345:0x464263;
 let line=night?0x23eafa:0xff6942,accent=night?0xff2f99:0xffd247;
 let ci=0;
 const V=(p,c,u=0,v=0,m=1)=>{
  if(ptr+9>verts.length){let bigger=new Float32Array(verts.length*1.5);bigger.set(verts);verts=bigger}
  verts[ptr++]=p[0];verts[ptr++]=p[1];verts[ptr++]=p[2];
  verts[ptr++]=(c>>16)/255;verts[ptr++]=((c>>8)&255)/255;verts[ptr++]=(c&255)/255;
  verts[ptr++]=u;verts[ptr++]=v;verts[ptr++]=m
 };
 function face(a,b,c,d,col,m=1,x=1,y=1,u=0,v=0){
  V(a,col,u,v,m);V(b,col,x,v,m);V(c,col,x,y,m);V(a,col,u,v,m);V(c,col,x,y,m);V(d,col,u,y,m)
 }
 function P(s,x,y=0){let a=t.view(s,x,y);return [a.x,a.y,a.z]}
 function span(a,b,x1,x2,y1,y2,clr,m=1){
  face(P(a,x1,y1),P(a,x2,y2),P(b,x2,y2),P(b,x1,y1),clr,m,x2,b,x1,a)
 }
 function block(at,x,y,w,h,len,col,shade,mode=1,top=0){
  let [X,Y,Z]=P(at,x,y),p=t.view(at),a=w*.5,b=len*.5;
  const Q=(f,g,l)=>[X+a*f*p.c+b*g*p.s,Y+l,Z-a*f*p.s+b*g*p.c];
  let A=Q(-1,-1,0),B=Q(1,-1,0),C=Q(1,1,0),D=Q(-1,1,0),E=Q(-1,-1,h),F=Q(1,-1,h),G=Q(1,1,h),J=Q(-1,1,h);
  face(A,B,F,E,col,mode,w*.49,h*.37);face(B,C,G,F,shade,mode,len*.53,h*.37);face(D,A,E,J,shade,mode,len*.53,h*.37);
  if(!mode||mode!==2)face(C,D,J,G,col);
  face(E,F,G,J,top||col)
 }
 function rail(a,b,width,color){
  let u=[a[0]-width,a[1],a[2]],v=[b[0]-width,b[1],b[2]],q=[a[0]+width,a[1],a[2]],r=[b[0]+width,b[1],b[2]];
  face(u,q,r,v,color);face(a,b,[b[0],b[1]+width*1.95,b[2]],[a[0],a[1]+width*1.95,a[2]],color)
 }
 function tube(u,v,width,c,shade=c){
  const len=hypot(u[0]-v[0],u[2]-v[2])||1;
  const dx=(u[2]-v[2])*width/len,dz=(v[0]-u[0])*width/len;
  const move=(p,x,y,z)=>[p[0]+x,p[1]+y,p[2]+z];
  if(!dx&&!dz){
   face(move(u,width,0,0),move(v,width,0,0),move(v,-width,0,0),move(u,-width,0,0),c);
   face(move(u,0,0,width),move(v,0,0,width),move(v,0,0,-width),move(u,0,0,-width),shade)
  }else{
   face(move(u,dx,0,dz),move(v,dx,0,dz),move(v,-dx,0,-dz),move(u,-dx,0,-dz),c);
   face(move(u,0,width,0),move(v,0,width,0),move(v,0,-width,0),move(u,0,-width,0),shade)
  }
 }
 function palm(d,x,h){
  let z=P(d,x+.76,h),a=P(d,x,-3),b=P(d,x+.126,h*.56);
  tube(a,b,.145,0x472c30,0x281d29);tube(b,z,.105,0x58393c,0x392431);
  for(let j=0;j<12;j++){
   const v=j*2.4+ci,l=3.28+sin(j)*.89,st=sin(v),ct=cos(v);
   function point(k,g){
    let p=l*k,w=sin(k*PI)*.42*g;
    return [z[0]+ct*p-st*w,z[1]+k*(3.19+.84*sin(j)-k*(3.94+sin(j*2.3)))-abs(w)*.578,z[2]+st*p+ct*w]
   }
   for(let k=0;k<3;k++){
    let a=k/3,b=(k+1)/3;
    face(point(a,-1),point(a,0),point(b,0),point(b,-1),j%2?0x1a2c31:0x162731);
    face(point(a,0),point(a,1),point(b,1),point(b,0),j%3?0x293638:0x47422e)
   }
  }
 }
 function cedar(d,x,h,y){
  let a=P(d,x,y+h),b=P(d,x,y);
  tube(a,b,.15,0x302127,0x483023);
  for(let i=0;i<3;i++){
   let z=h*(.11+.231*i)+y,r=h*(.243-i*.044)*(1+sin(d+i*13)*.19);
   let top=P(d,x,z+h*.423);
   for(let k=0;k<6;k++){
    let t1=k*TAU/6+d+i*.62,t2=t1+TAU/6;
    const leaf=u=>[b[0]+r*cos(u),b[1]+z-y+.66*sin(u*5.),b[2]+r*sin(u)];
    const tri=[leaf(t1),top,leaf(t2)];let c=(k%2?[0x122e36,0x20373c,0x354339]:[0x243838,0x34433a,0x465643])[i];
    V(tri[0],c,0,0,7);V(top,c,.5,1,7);V(tri[2],c,1,0,7)
   }
  }
 }
 function observation(d,s){
  let ctr=P(d,48*s,25.5),r=24,guide=t.view(d),c=night?0x61dbff:0xfbe6b0,b=night?0xf63692:0x985360;
  let point=(a,l=0,z=0)=>[ctr[0]+guide.c*cos(a)*(r+z)+guide.s*l,ctr[1]+sin(a)*(r+z),ctr[2]-guide.s*cos(a)*(r+z)+guide.c*l];
  for(let k=0;k<48;k++){
   let a=k*TAU/48,beta=a+TAU/48;
   tube(point(a),point(beta),.214,c,b);tube(point(a,1.72,-1),point(beta,1.72,-1),.12,b,c);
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
 function yacht(d,x){
  const s=x>0?1:-1;
  let base=P(d,x,-4.6),top=P(d,x,8.78);
  block(d,x,-5.2,2.22,1,7,0xeacccb,0xa48589);
  block(d,x,-4.31,1.83,.72,3.84,0xf5e6c1,0x645164);
  tube(base,top,.061,0xf6cfaa,0xd7bc9f);
  face(P(d,x,-2.9),P(d+4.11,x+3*s,-2.79),P(d,x+.48*s,7.6),top,0xffe8c1);
  face(P(d,x-.21*s,7.2),P(d-4,x-1.82*s,-3),P(d,x,-2.83),P(d,x,6),0xd56241)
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
   V(p,colors[dark]);V(q,colors[dark]);V(v,colors[0]);
   V(p,colors[dark]);V(u,colors[1]);V(v,colors[0])
  }
  if(ci%2===0)cedar(a,(w+6.6+rnd(ci)*3)*side,5+8*rnd(ci-3),.01);
  if(ci%3===0)cedar(a,(w+16+5*rnd(ci-8))*side,9+10*rnd(ci),3.41);
  if(ci%2)cedar(a+1,(w+11+4*rnd(ci))*side,3.9+6*rnd(-ci),.51);
  if(ci%2===0)cedar(a+1.8,(w+31+rnd(ci)*11)*side,8+10*rnd(411-ci),11.2)
 }
 function street(i,d,x,side,h,w){
  const f=night?0x323049:0x493b47,wall=night?0x182440:0x333340;
  // podium, canopy, luminous storefront glazing, roof parapet and antennas
  block(d,x,-2,w+2,7.84,16.37,wall,f,2);
  block(d,x,5.42,w+2.35,.44,16.84,steel,f);
  block(d,x,5.69,w+2.46,.118,16.98,i%3?line:accent,accent);
  block(d,x,h-.48,w+.35,.26,15.44,steel,f);
  if(i%3!==2){
   let a=x-side*(w*.5+.04);
   for(let k=-1;k<=1;k++){
    block(d+k*6,a,5.4,.28,h-5.5,.33,side===1?0x755c61:0x343048,f)
   }
   for(let z=12;z<h;z+=10)block(d,x,z,w+.412,.42,15.39,steel,f)
  }
  if(i%4===0){
   block(d,x,h,w*.33,3.7,7,steel,wall);
   block(d,x,h+2,.184,8,.184,steel,f);
   block(d,x,h+10,.36,.52,.36,0xff3442,line)
  }
  if(i%3===1){
   const back=x+side*(w*.5+13);
   block(d+7,back,-7,w*1.24,h*1.42,22.6,night?0x112044:0x47475d,night?0x212041:0x70505c,2)
  }
 }

 const district=i=>i<t.N*.176||i>t.N*.895||(i>t.N*.51&&i<t.N*.71);
 for(let i=0;i<t.N;i++){
  first[i]=ptr/9;ci=i;let a=i*4,b=a+4;
  let urb=district(i),tunnel=(i/t.N>.318&&i/t.N<.396)||(night&&i/t.N>.695&&i/t.N<.766);
  let over=bridge?!urb&&!tunnel:!tunnel&&i/t.N>.714&&i/t.N<.868;
  span(a,b,-Wd,Wd,0,0,tunnel?0x181b2d:road,0);
  if(!bridge&&(i===43||i===floor(t.N*.63)))observation(a,i===43?-1:1);
  for(let side of [-1,1]){
   const coast=!tunnel&&side===1&&((i/t.N>.183&&i/t.N<.311)||(i/t.N>.413&&i/t.N<.499));
   let x=Wd*side;
   if(coast&&!night)hillside(a,b,side,Wd);
   if(!urb&&!tunnel&&!night&&side===-1&&i%27===0)yacht(a,-38-rnd(i)*44);
   if(!tunnel&&i%7===0){
    let g=x-side*.034;
    span(a,a+.23,g,g,.29,.75,0xdddade);
    span(a+.02,a+.21,g-side*.028,g-side*.028,.35,.62,side===1?0xe94126:0xffd661)
   }
   span(a,b,x,x,.0,1,steel);
   span(a,b,x,x+side*.48,1,1,0x89859a);
   span(a,b,x-side*.014,x-side*.014,.44,.56,i%3===0?0xe8ecff:line);
   if(!tunnel){
    span(a,b,x+side*.22,x+side*.22,1.43,1.54,0x181c2a);
    if(i%2===0)block(a,x+.27*side,1,.13,.55,.14,steel,steel)
    span(a,b,x,x+side*188,-4,-8,night?0x0a1236:0x273550,5);
    if(i%9===0){
     block(a,x+.64*side,.66,.147,7.96,.15,0x272137,steel);
     rail(P(a,x+.64*side,8.62),P(a,x-2.69*side,8.6),.082,steel);
     block(a,x-2.64*side,8.42,.884,.16,.43,night?0xa7f6ff:0xffedbe,0xffeda9)
    }
    if(i%5===1&&(bridge||!(side===-1&&i<60||side===1&&abs(i-t.N*.63)<41))&&(urb||night&&!over||side===1&&i%3===0)&&!over&&!coast){
     let h=13+rnd(i*side+3)*68,y=side*(Wd+18+rnd(i+1)*21),w=10+rnd(i*side-11)*12;
     let g=night?[0x121631,0x201836,0x14213a]:[0x313246,0x383f59,0x433c58];
     block(a,y,-7,w,h+7,15,g[i%3],night?0x0e1226:(side<0?0x2d2d48:0x62485c),2);
     street(i,a,y,side,h,w);
     if(i%4===1){
      block(a,y,h-1,w+.19,.29,15.1,accent,accent);
      block(a,y,h,w*.48,4,7,0x1a1f3a,steel)
     }
     if(i%3!==1)block(a,y-side*w*.5,-1,.29,h,1.33,i%2?accent:line,i%2?accent:line)
    }
    if(i%6===3&&!over&&!coast&&(!night||!urb))palm(a,x+side*(3.9+rnd(i+side)),5.6+rnd(i)*5.2);
    if(over){
     let p=i%28;
     if(p===0){
      block(a,x+side*1.01,-4,2.23,35,3.8,bridge?0xcf402b:0x89748a,bridge?0x772336:0x563f54);
      block(a,x-.18*side,2,.074,28,1.8,accent,line);
      if(side<0){block(a,0,24,25,2,2.77,steel,0x514960);block(a,0,24.05,21,.136,2.84,line,line)}
     }
     if(p===0&&bridge){
      tube(P(a,x,16.77),P(a,x*.62,24.31),.68,0xfc5634,0x84222c);
      block(a,x+side,.18,2.41,4.11,4.29,0x5e4148,steel);
      block(a,x+side,31,1.2,.33,2.79,0xff8066,0xdf221b)
     }
     if(p%2===0&&p!==0){
      let pole=(i+(p>14?28-p:-p))*4;
      tube(P(pole,x+.84*side,28),P(a,x+.38*side,1),.079,0xdbc4b4,0x997a66);
     }
    }
   }else{
    face(P(a,x+side*.57,.66),P(a,x+side*.57,10),P(b,x+side*.57,10),P(b,x+side*.57,.66),0x1d223c,6,10,b,.66,a);
    if(i%6===3){
     block(a,x+side*.477,2.9,.19,1.8,3.44,0x354462,0x43526a);
     block(a,x+side*.354,3.03,.14,1.49,3.14,0x036758,0x126668);
     for(let h of [3.42,3.72,4.06])block(a,x+side*.25,h,.117,.113,1.83,0xabebdb,0xb7fae3)
    }
    span(a,b,x+side*.48,x+side*.48,2,2.21,line);
    span(a,b,x,0,10,10,0x101325,8);
    span(a,b,x*.75,x*.77,9.94,9.94,0xe0eaff);
    span(a,b,x+side*.33,x*.75,7.46,9.92,0x2b324b);
    span(a,b,x+.3*side,x+.3*side,6.9,7.12,i%5===2?0x0a1520:0xd7f2ff);
    if(i%2===0)block(a,x*.93,7.31,.268,.18,5,0x32bafd,0xe2e6ff);
    if(i%3===0){
     block(a,x,1,.5,9,.34,i%2?0x36e9fc:0xfa488e,0xdedaf3);
     block(a,x*.5,9.5,Wd,.27,.33,i%2?0x36e9fc:0xfa488e,0x40479c)
    }
   }
   if(i%4===0&&((t.view(a+19).k*side<-.0035)||i%39===0)){
    let l=x+side*.15;
    face(P(a,l,1.61),P(a+10,l,1.61),P(a+10,l,3.72),P(a,l,3.72),accent,3,10,1);
    span(a,a+10,l,l,3.74,3.83,line);
   }
   if(i%18===1&&urb){
    block(a,x+.91*side,1,.135,5.41,.11,0x49425c,steel);
    face(P(a,x+.8*side,2.37),P(a,x-.44*side,2.84),P(a,x-.44*side,6.21),P(a,x+.8*side,6.38),i%2?line:accent,3,3,1)
   }
  }
  if(i===0||i===11||i===floor(t.N*.5)){
   for(let s of [-1,1])block(a,s*(Wd-.15),0,.65,8.1,1.44,0x292237,0x15192b);
   block(a,0,6.9,2*Wd,1.77,1.48,0x14192a,steel);
   for(let q of [-1,1]){
    for(let k=1;k<8;k++)block(a-.84,q*(Wd-.14),k*.82,.4,.14,.18,k%2?0xffffff:accent,steel);
    block(a,q*(Wd-.23),.15,.99,1.56,2.09,steel,0x343549);
    block(a,q*(Wd-.16),8.5,.12,3.47,.13,steel,steel);
    face(P(a,q*(Wd-.2),10.16),P(a,q*(Wd-.2),12.0),P(a+1,q*(Wd-3.9),11.46),P(a+1,q*(Wd-3.9),9.61),q<0?line:accent,3,4,1)
   }
   block(a,0,6.93,2*Wd,.14,1.65,accent,line);
   if(i===0)for(let k=-8;k<8;k++)for(let j=0;j<2;j++)block(a-.79,k+.5,7.16+j*.644,1,.65,.13,(k+j)%2===0?0x0d1626:0xf4f2ec,steel);
   else for(let k=-2;k<=2;k++)block(a-.81,k*2.5,7.56,1.29,.44,.14,0x7affed,line)
  }
  let it=t.items.find(it=>it.d===a);
  if(it&&it.typ!=='cell'){
   let w=it.typ==='ramp'?2.94:2.61,h=it.typ==='ramp'?1.75:.048,k=it.typ==='ramp'?0xff7151:0x1bdaff;
   face(P(a-16,it.x-w,.04),P(a-16,it.x+w,.04),P(a-4,it.x+w,h),P(a-4,it.x-w,h),k,4,1,12);
   for(let sign of [-1,1]){let x=it.x+w*sign;face(P(a-16,x,.028),P(a-4,x,.028),P(a-4,x,h),P(a-16,x,.059),0x24203a)}
  }
 }
 first[t.N]=ptr/9;
 let vbo=gl.createBuffer();
 gl.bindBuffer(gl.ARRAY_BUFFER,vbo);gl.bufferData(gl.ARRAY_BUFFER,verts.subarray(0,ptr),gl.STATIC_DRAW);
 scene={first,vbo,track:t}
}
function drawWorld(s,cam,drivers=s.cars){
 const t=s.track,w=WP,n=t.N,{first,vbo}=scene;
 w.use();gl.bindBuffer(gl.ARRAY_BUFFER,vbo);
 for(let i=0;i<3;i++)w.a(['pos','shade','uv'][i],3,gl.FLOAT,false,36,12*i);
 w.u('origin',cam.p.x,cam.p.y,cam.p.z);w.u('rt',...cam.r);w.u('up',...cam.u);w.u('fw',...cam.f);w.u('lens',...cam.lens);
 w.u('state',+(t.index===1),+(t.index===2),cam.y,s.me.turbo);
 w.u('halfRoad',t.width);w.u('size',t.L);
 for(let i=0;i<8;i++){
  const car=drivers[i],fade=cam.fades?.get(car);
  // The road shader attenuates each contact shadow by 1 / (1 + .83 * y).
  const height=car?(fade?((1+car.y*.83)/fade-1)/.83:car.y):0;
  w.u('car'+i,car?car.x:100,car?mod(car.d,t.L):0,height)
 }
 const len=[69,95,122][pref.quality];
 const behind=!cam.grid?7:s.count>2?len-10:s.count>1?floor(len*.5):7;
 let a=mod(floor(s.me.d/4)-behind,n),b=a+len;
 const group=(l,r)=>gl.drawArrays(gl.TRIANGLES,first[l],first[r]-first[l]);group(a,min(n,b));if(b>n)group(0,b-n)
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
 packed.image(img,'media/'+viewNames[k]+id+'.webp');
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
  let a=(Math.random()-.5)*22+sin(x*.437)*1.66+sin(x*2.816)*1.12+(u>.136&&u<.268?-3.8:1.8);
  let l=9*cos(x*.036)+4*cos(x*.137)+10;
  d[i]=a+(night?19+l*.3:45+.87*l);d[i+1]=a+(night?23+l*.3:48+.66*l);d[i+2]=a+(night?45+l*.82:61+.493*l);d[i+3]=255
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
  let a=i*4,b=a+4,ia=mod(i,t.N),f=ia/t.N,P=p(a,0,0);if(!P||P.z<.65)continue;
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
  if(P.z<(light?37:79)&&r.x-l.x>1&&P.y>0){
   let y0=min(L.y,R.y),y1=max(l.y,r.y),width=max(r.x-l.x,R.x-L.x);
   ctx.save();ctx.beginPath();ctx.moveTo(l.x,l.y+.7);ctx.lineTo(r.x,r.y+.7);ctx.lineTo(R.x,R.y-.65);ctx.lineTo(L.x,L.y-.65);ctx.clip();
   ctx.drawImage(surf,0,mod(i,8)*64,512,64,l.x,y0-1,width,max(2,y1-y0+3));ctx.restore();
  }else slab(-w,w,0,0,night?'#1b2039':'#494655');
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
  let q=p(car.d,car.x,car.y+car.ramp+.58);if(!q)continue;
  if(q.z<3||q.x<-W*.35||q.x>W*1.35)continue;
  let a=limit(round((car.slip+ang(t.view(car.d).h-c.y)+atan2(q.x-c.origin,c.focus))/.218),-2,2);
  let which=2-a,img=angles[which][car.model.i];if(!img.naturalWidth){img=tails[car.model.i];which=2}
  let w=q.k*(s.online&&car!==s.me?.83:1)*(which===2?3.72:abs(which-2)===2?5.01:4.65),h=w*(img.naturalHeight||488)/(img.naturalWidth||640);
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
 [.708,.699,2.435,.719,[-.192,.192]],[.67,.728,2.22,.619,[0]]
];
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
  const pose=carPose(t,car,c),loc=(x,h,d)=>{
   if(!ready)return c.project(t.view(car.d+d,car.x+x,h+car.y+car.ramp));
   const q=pose.mat([1,0,0]),r=pose.mat([0,1,0]),z=pose.mat([0,0,1]),v=[-x,-d,h+car.heave*(-d*.4-.14)-car.lean*x];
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
   let p=loc(side*mark[1],mark[0],-mark[2]+.082);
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
 for(let car of group){
  if(car===m||car.d<m.d+5||car.d>m.d+63||car.finish!==null)continue;
  let v=c.project(t.view(car.d,car.x,car.y+car.ramp+1.96));if(!v)continue;
  ctx.textAlign='center';ctx.font='italic 700 '+limit(12+v.k*.07,13,18)+'px Dash';ctx.fillStyle='#101226c9';ctx.fillRect(v.x-20,v.y-17,40,20);ctx.fillStyle='white';ctx.fillText((1+s.cars.filter(z=>z.d>car.d).length)+'  '+(car.model.id||car.model.name.slice(0,3)),v.x,v.y-2)
 }
}

// Plates identify real drivers in both racing and free roam. Give the nearest
// car the first row and suppress distant tags if they would obscure the road.
function drawDriverTags(s,cam,group){
 if(s.count>0||s.over)return;
 const rows=[],size=limit(round(min(W,H)*.032),13,17),h=size+7;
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
  while(y>=floorY&&rows.some(r=>x<r.x+r.w+4&&x+w+4>r.x&&abs(y-r.y)<h+3))y-=h+3;
  if(y<floorY)continue;
  rows.push({x,y,w});
  ctx.fillStyle='#080f1fe8';ctx.fillRect(x,y,w,h);
  ctx.fillStyle=car.offline?'#ffa462':car.livery.paint;ctx.fillRect(x,y,4,h);
  ctx.fillStyle=car.offline?'#ffd4ad':'#fff';ctx.fillText(text,x+w/2+2,y+h/2)
 }
 ctx.restore()
}
