// 遊戲時在背景繼續學：另一條執行緒，不碰畫面。用同一份物理和訓練場（physics-next.js 的 TianshiNext.school），一直小步變化、一直試跑，學到什麼就送回去用。
self.window=self;let N,K,w,n,m,v,e,d,g=0,on=true,lessons=[],total=0;
const gauss=(seed,o)=>{const u=K.rng(seed);for(let i=0;i<8;i++)u();for(let i=0;i<o.length;i+=2){const r=Math.sqrt(-2*Math.log(u()+1e-12)),t=6.283185307*u();o[i]=r*Math.cos(t);if(i+1<o.length)o[i+1]=r*Math.sin(t)}return o};
const envs={},env=k=>envs[k]??=K.makeEnv(N,k,1),TR=['0','0','p1','p2','p3'];
function start(x){importScripts(x.src);N=TianshiNext;K=N.school;N.setTuning(x.tune||{});for(let i=1;i<=3;i++)N.routes['p'+i]=K.makeRoute(x.seed+i*17);w=Float64Array.from(x.w);n=w.length;m=new Float64Array(n);v=new Float64Array(n);e=new Float64Array(n);d=new Float64Array(n);g=x.g||0;setTimeout(turn,50)}
function turn(){if(!on)return setTimeout(turn,300);const P=12,sigma=.02,t0=performance.now(),F=[],seed=(g*7919+13)|0,jobs=[{k:TR[g%5],park:g%3===0},{k:TR[(g+2)%5],rain:g%4===1}],u=new Float64Array(n);
 const go=x=>{let f=0;for(const j of jobs)try{self.TianshiRain=!!j.rain;f+=K.rollout(env(j.k),[x],seed+(j.rain?5:0),32,undefined,!!j.park)[0].fit}catch{delete envs[j.k];f-=2000}return f};
 for(let i=0;i<P;i++){gauss(seed+i*31,e);for(const s of[1,-1]){for(let k=0;k<n;k++)u[k]=w[k]+s*sigma*e[k];F.push(go(u))}}
 const o=F.map((_,i)=>i).sort((a,b)=>F[a]-F[b]),R=[];o.forEach((k,i)=>R[k]=i/(F.length-1)-.5);d.fill(0);for(let i=0;i<P;i++){gauss(seed+i*31,e);const a=R[2*i]-R[2*i+1];for(let k=0;k<n;k++)d[k]+=a*e[k]}
 g++;for(let k=0;k<n;k++){const x=d[k]/P;m[k]=.95*m[k]+.05*x;v[k]=.995*v[k]+.005*x*x;w[k]+=.0012*m[k]/(Math.sqrt(v[k]/(1-Math.pow(.995,Math.min(g,4000))))+1e-6)}
 if(lessons.length>200){K.imitate(w,lessons,.004);total+=lessons.length;lessons=[]} // 主人開得比較快的路段
 postMessage({w:Array.from(w,x=>+x.toFixed(5)),g,ms:performance.now()-t0,fit:F.reduce((a,b)=>a+b)/F.length/jobs.length/32*3.6,lessons:total});setTimeout(turn,30)}
onmessage=({data:x})=>{if(x.start)start(x.start);if('on'in x)on=x.on;if(x.lessons)lessons.push(...x.lessons)};
