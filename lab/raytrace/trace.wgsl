struct Node { a:vec4f,b:vec4f }
struct Tri { a:vec4f,b:vec4f,c:vec4f,na:vec4f,nb:vec4f,nc:vec4f }
struct Params { size:vec2u, frame:u32, reflection:u32, eye:vec4f, aim:vec4f }
struct Hit { t:f32, n:vec3f, mat:u32, light:vec3f }
struct Mat { base:vec3f, metal:f32, rough:f32, emit:vec3f }
struct Light { p:vec3f, u:vec3f, v:vec3f, color:vec3f }
@group(0) @binding(0) var<storage,read> nodes:array<Node>;
@group(0) @binding(1) var<storage,read> triangles:array<Tri>;
@group(0) @binding(2) var<storage,read_write> pixels:array<vec4f>;
@group(0) @binding(3) var<uniform> params:Params;
var<private> seed:u32;
fn random()->f32 { seed=seed*747796405u+2891336453u; let w=((seed>>((seed>>28u)+4u))^seed)*277803737u; return f32((w>>22u)^w)/4294967296.0; }
fn box(n:Node,o:vec3f,iv:vec3f,t:f32)->f32 { let mn=(n.a.xyz-o)*iv;let mx=(n.b.xyz-o)*iv;let l=min(mn,mx);let h=max(mn,mx);let a=max(max(l.x,l.y),max(l.z,0.0));let b=min(min(h.x,h.y),min(h.z,t));return select(1e30,a,b>=a); }
fn mesh(o:vec3f,d:vec3f,limit:f32,shadow:bool)->Hit {
 var hit=Hit(limit,vec3f(0),0u,vec3f(0));var stack:array<u32,48>;var sp=1u;stack[0]=0u;
 let iv=1.0/select(d,vec3f(1e-8),abs(d)<vec3f(1e-8));
 loop {if sp==0u {break;} sp--;let nd=nodes[stack[sp]];if box(nd,o,iv,hit.t)>hit.t {continue;}
 if nd.b.w<0.0 {let end=u32(nd.a.w-nd.b.w);for(var i=u32(nd.a.w);i<end;i++){
 let tr=triangles[i];let a=tr.b.xyz-tr.a.xyz;let b=tr.c.xyz-tr.a.xyz;let p=cross(d,b);let det=dot(a,p);if abs(det)<1e-9 {continue;}
 let div=1.0/det;let s=o-tr.a.xyz;let u=dot(s,p)*div;if u<0.0||u>1.0{continue;}
 let q=cross(s,a);let v=dot(q,d)*div;if v<0.0||u+v>1.0{continue;}let t=dot(b,q)*div;
 if t>0.0006&&t<hit.t {let n=normalize(tr.na.xyz*(1.0-u-v)+tr.nb.xyz*u+tr.nc.xyz*v);hit=Hit(t,faceForward(n,d,n),u32(tr.a.w),vec3f(0));if shadow{return hit;}}
 }}
 else {let a=u32(nd.a.w);let b=u32(nd.b.w);let ta=box(nodes[a],o,iv,hit.t);let tb=box(nodes[b],o,iv,hit.t);
 if ta<tb{if tb<hit.t{stack[sp]=b;sp++;}if ta<hit.t{stack[sp]=a;sp++;}}
 else {if ta<hit.t{stack[sp]=a;sp++;}if tb<hit.t{stack[sp]=b;sp++;}}}
 }return hit;
}
fn lights(i:u32)->Light {
 switch i {
 case 0u: {return Light(vec3f(-2.7,-1.0,4.6),vec3f(0,2.8,0),vec3f(1.2,0,-.7),vec3f(8.5,9.3,11.0));}
 case 1u: {return Light(vec3f(3.4,0.5,2.7),vec3f(0,2.3,0),vec3f(.1,0,.6),vec3f(7,8.2,11.0));}
 case 2u: {return Light(vec3f(0,-4.6,2.2),vec3f(2.5,0,0),vec3f(0,.2,.3),vec3f(11,10.7,9.5));}
 default: {return Light(vec3f(.4,4.2,2.7),vec3f(3,0,0),vec3f(0,-.3,1),vec3f(3.5,6.5,12.0));}
 }
}
fn scene(o:vec3f,d:vec3f,showLights:bool)->Hit {
 var hit=mesh(o,d,100.0,false);
 if d.z<-.0001 {let t=-o.z/d.z;if t>0.001&&t<hit.t{hit=Hit(t,vec3f(0,0,1),101u,vec3f(0));}}
 for(var i=0u;i<4u;i++){if !showLights{break;}let l=lights(i);let n=normalize(cross(l.u,l.v));let v=dot(d,n);if abs(v)<1e-5{continue;}let t=dot(l.p-o,n)/v;
 if t>.0006&&t<hit.t{let p=o+t*d-l.p;if abs(dot(p,l.u)/dot(l.u,l.u))<=1&&abs(dot(p,l.v)/dot(l.v,l.v))<=1 {hit=Hit(t,n,102u,l.color);}}}
 return hit;
}
fn material(id:u32)->Mat {
 var m=Mat(vec3f(.13,.18,.25),.72,.2,vec3f(0));
 switch id {
 case 1u:{m.base=vec3f(.20,.29,.40);m.metal=.67;m.rough=.20;}
 case 2u:{m.base=vec3f(.005,.01,.021);m.rough=.10;m.metal=.28;}
 case 3u,4u,5u,14u,16u,19u:{m.base=vec3f(.018,.024,.032);m.rough=.32;m.metal=.35;}
 case 6u:{m.base=vec3f(.72,.79,.87);m.metal=.99;m.rough=.13;}
 case 7u:{m.base=vec3f(.32,.34,.38);m.metal=.93;m.rough=.22;}
 case 8u:{m.base=vec3f(.6,.8,1);m.emit=vec3f(2.1,3.1,4.0);}
 case 9u,12u:{m.base=vec3f(.48,.012,.016);m.metal=.45;m.rough=.22;m.emit=vec3f(.8,.01,.015);}
 case 10u,17u:{m.base=vec3f(.015,.018,.021);m.rough=.59;m.metal=.0;}
 case 11u:{m.base=vec3f(.19,.20,.20);m.rough=.39;m.metal=.78;}
 case 22u:{m.base=vec3f(.08,.25,.65);m.rough=.12;}
 case 25u,27u,28u:{m.base=vec3f(.16,.17,.18);m.rough=.4;}
 case 101u:{m.base=vec3f(.045,.052,.065);m.rough=.14;m.metal=.45;}
 default:{}
 }return m;
}
fn sky(d:vec3f)->vec3f{return mix(vec3f(.016,.020,.031),vec3f(.035,.06,.10),smoothstep(-.15,.65,d.z));}
fn fresnel(f:vec3f,c:f32)->vec3f{return f+(1.0-f)*pow(1.0-clamp(c,0,1),5.0);}
fn direct(p:vec3f,n:vec3f,v:vec3f,m:Mat)->vec3f {
 let f0=mix(vec3f(.04),m.base,m.metal);var col=m.emit+m.base*(1.0-m.metal)*.08;
 for(var i=0u;i<4u;i++){let s=lights(i);let lp=s.p+(random()*2-1)*s.u+(random()*2-1)*s.v;let d=lp-p;let r2=dot(d,d);let l=normalize(d);let ndl=max(dot(n,l),0);let ln=normalize(cross(s.u,s.v));let coslight=abs(dot(ln,l));if ndl<.0001{continue;}
 let shadow=mesh(p+n*.002,l,sqrt(r2)-.006,true);if shadow.mat!=0u{continue;}
 let h=normalize(v+l);let nh=max(dot(n,h),0);let nv=max(dot(n,v),.001);let a=m.rough*m.rough;let a2=a*a;let D=a2/(3.14159*pow(nh*nh*(a2-1)+1,2));let k=pow(m.rough+1,2)/8;let G=nv/(nv*(1-k)+k)*ndl/(ndl*(1-k)+k);let F=fresnel(f0,dot(h,v));let spec=D*G*F/max(.001,4*nv*ndl);let diff=(1-F)*(1-m.metal)*m.base/3.14159;
 col+=(diff+spec)*ndl*s.color*(4*length(cross(s.u,s.v))*coslight/r2);
 }
 return col;
}
fn sample(o:vec3f,d:vec3f)->vec3f {
 let h=scene(o,d,false);if h.mat==0u{return sky(d);}if h.mat==102u{return h.light;}
 let p=o+h.t*d;let n=h.n;let m=material(h.mat);let v=-d;var c=direct(p,n,v,m);
 if params.reflection!=0u {
 let refl=reflect(d,n);let tangent=normalize(cross(refl,select(vec3f(0,0,1),vec3f(0,1,0),abs(refl.z)>.99)));let bitangent=cross(refl,tangent);
 let radius=m.rough*m.rough*sqrt(random())*1.5;let angle=random()*6.28318;var rd=normalize(refl+radius*(cos(angle)*tangent+sin(angle)*bitangent));
 if dot(rd,n)<.001{rd=refl;}
 let rh=scene(p+n*.002,rd,true);var indirect=sky(rd);if rh.mat==102u{indirect=rh.light*.8;}else if rh.mat!=0u{let rp=p+n*.002+rh.t*rd;indirect=direct(rp,rh.n,-rd,material(rh.mat));}
 let f=fresnel(mix(vec3f(.04),m.base,m.metal),dot(n,v));
 c+=indirect*f*.65;
 }
 return c;
}
@compute @workgroup_size(8,8)
fn main(@builtin(global_invocation_id) g:vec3u){
 if any(g.xy>=params.size){return;}
 let i=g.y*params.size.x+g.x;seed=(i+1u)*1123651u+params.frame*3274427u;
 let eye=params.eye.xyz;let forward=normalize(params.aim.xyz-eye);let right=normalize(cross(forward,vec3f(0,0,1)));let up=cross(right,forward);
 let uv=(vec2f(g.xy)+vec2f(random(),random()))/vec2f(params.size)*2-1;
 let d=normalize(forward+right*uv.x*.66+up*(-uv.y)*.66*f32(params.size.y)/f32(params.size.x));
 // Sample only finite values; moderate firefly clamp for progressive preview.
 let c=clamp(sample(eye,d),vec3f(0),vec3f(20));let old=pixels[i].rgb;
 pixels[i]=vec4f(select((old*f32(params.frame)+c)/f32(params.frame+1u),c,params.frame==0u),1);
}
