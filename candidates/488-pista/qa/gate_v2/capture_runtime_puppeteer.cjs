// Local Puppeteer equivalent of /workspace/tianshi/qa-gate/capture_runtime.py.
// Same camera angles, paint, quality and proof schema; adds explicit WebSocket blocking.
// Usage: node capture_runtime_puppeteer.cjs <baseline-dist> <candidate-dist> <out>
const fs=require('fs'),path=require('path'),http=require('http'),crypto=require('crypto');
const puppeteer=require('/workspace/tianshi/tools/node_modules/puppeteer-core');
const [baseline,candidate,OUTARG]=process.argv.slice(2);
const OUT=path.resolve(OUTARG), vehicle=17, quality=1, paint='#E8E8E8';
const C='/workspace/tianshi/488-pista/repo/candidates/488-pista';
const roots={baseline:path.resolve(baseline),candidate:path.resolve(candidate)};
const raws={
 baseline:{near:fs.readFileSync(C+'/qa/meshes/car17-near.bin'),far:fs.readFileSync(C+'/qa/meshes/far17-far.bin')},
 candidate:{near:fs.readFileSync(C+'/mesh/car17-near.bin'),far:fs.readFileSync(C+'/mesh/far17.bin')}
};
fs.mkdirSync(OUT,{recursive:true});
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const ref=p=>({path:path.relative(path.dirname(OUT),p),sha256:sha(fs.readFileSync(p))});
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const MIME={'.html':'text/html; charset=utf-8','.js':'application/javascript','.css':'text/css','.wasm':'application/wasm','.webp':'image/webp','.svg':'image/svg+xml','.png':'image/png','.json':'application/json'};
const entries={};
for(const k of Object.keys(roots)){
 const s=fs.readFileSync(path.join(roots[k],'packages.js'),'utf8');
 const m=JSON.parse(fs.readFileSync('/tmp/tianshi_488_gate_v2/'+k+'-manifest.json','utf8'));
 const [f,off,n]=m['media/car17.bin'];
 const pkg=fs.readFileSync(path.join(roots[k],f));
 if(!pkg.subarray(off,off+n).equals(raws[k].near))throw Error(k+': served package near differs');
 entries[k]={f,off,n,package_sha:sha(pkg),far:m['media/far17.bin']};
}
const served=[];
const server=http.createServer((req,res)=>{
 try{
  const u=decodeURIComponent((req.url||'/').split('?')[0]).replace(/^\/+/,'').split('/');
  const kind=u.shift();
  if(!roots[kind]){res.writeHead(404);return res.end();}
  const root=roots[kind],p=path.resolve(root,u.join('/')||'index.html');
  if(!p.startsWith(root+path.sep)||!fs.existsSync(p)||!fs.statSync(p).isFile()){res.writeHead(404);return res.end();}
  const total=fs.statSync(p).size;
  let start=0,end=total-1;
  const m=/^bytes=(\d+)-(\d+)$/.exec(req.headers.range||'');
  if(m){start=Number(m[1]);end=Math.min(end,Number(m[2]));}
  if(start>end){res.writeHead(416);return res.end();}
  const h={'Content-Type':MIME[path.extname(p)]||'application/octet-stream','Content-Length':end-start+1,'Accept-Ranges':'bytes'};
  if(m)h['Content-Range']='bytes '+start+'-'+end+'/'+total;
  res.writeHead(m?206:200,h);
  if(path.basename(p)==='Start-17.bin'){
   const data=fs.readFileSync(p).subarray(start,end+1);
   served.push({kind,url:req.url,status:m?206:200,start,end,data});
   res.end(data);return;
  }
  fs.createReadStream(p,{start,end}).pipe(res);
 }catch(e){res.writeHead(500);res.end(String(e));}
});
async function unpack(block){
 // The game itself decodes far mesh; compare GPU-side uploaded counts and hashes in page.
 return null;
}
(async()=>{
 await new Promise(r=>server.listen(0,'127.0.0.1',r));
 const url='http://127.0.0.1:'+server.address().port+'/';
 const browser=await puppeteer.launch({executablePath:'/usr/bin/google-chrome',headless:true,
 args:['--no-sandbox','--disable-dev-shm-usage','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--mute-audio','--disable-background-networking','--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1 , EXCLUDE localhost']});
 const proof={},farProof={},perf={},isolation={};
 try{
 for(const kind of ['baseline','candidate']){
  const ctx=await browser.createBrowserContext();
  const p=await ctx.newPage();
  await p.setViewport({width:800,height:450,deviceScaleFactor:1});
  await p.setCacheEnabled(false);
  const errors=[],glErrors=[],requests=[],pending=[],blocked=[],consoleErrors=[];
  let capture=null;
  p.on('pageerror',e=>errors.push(String(e.message||e)));
  p.on('console',m=>{if(m.type()==='error')consoleErrors.push(m.text());});
  await p.evaluateOnNewDocument((vehicle,quality)=>{
   pref();
   function pref(){localStorage.setItem('tianshi.v1',JSON.stringify({car:vehicle,quality,sound:false,bgm:false,rayTrace:false,plate:'QA'}));}
   window.__wsBlocked=[];
   const RealWS=window.WebSocket;
   function GuardedWS(u,protocols){
    let local=false;
    try{const h=new URL(String(u),location.href).hostname;local=h==='127.0.0.1'||h==='localhost';}catch{}
    if(!local){window.__wsBlocked.push(String(u).split('?')[0]);throw new DOMException('Blocked','SecurityError');}
    return protocols===undefined?new RealWS(u):new RealWS(u,protocols);
   }
   GuardedWS.prototype=RealWS.prototype;
   for(const k of ['CONNECTING','OPEN','CLOSED','CLOSING'])GuardedWS[k]=RealWS[k];
   window.WebSocket=GuardedWS;
  },vehicle,quality);
  await p.setRequestInterception(true);
  p.on('request',r=>{
   const u=r.url();
   if(u.startsWith(url))return r.continue();
   blocked.push(u.split('?')[0]);return r.abort();
  });
  const e=entries[kind];
  p.on('response',r=>{
   if(!r.url().includes('/'+kind+'/'+e.f))return;
   pending.push((async()=>{
    requests.push({url:r.url(),status:r.status()});
    let payload=Buffer.from(await r.buffer());
    let c=null;
    if(r.status()===206){
     const m=/^bytes (\d+)-(\d+)\/(\d+)$/.exec(r.headers()['content-range']||'');
     if(m){const s=+m[1],en=+m[2];if(s<=e.off&&en>=e.off+e.n-1)c=payload.subarray(e.off-s,e.off-s+e.n);}
    }else if(r.status()===200&&sha(payload)===e.package_sha)c=payload.subarray(e.off,e.off+e.n);
    if(c&&c.equals(raws[kind].near))capture=Buffer.from(c);
   })().catch(err=>errors.push('response capture: '+err.message)));
  });
  const resp=await p.goto(url+kind+'/',{waitUntil:'domcontentloaded',timeout:90000});
  if(resp.status()!==200)throw Error('HTTP '+resp.status());
  await p.waitForSelector('#enter:not([disabled])',{timeout:90000});
  await p.click('#enter');
  await p.keyboard.press('Escape');
  await sleep(1500);
  // Original previous garage flow also clicked the first garage card.
  let selected=await p.evaluate(v=>typeof pref!=='undefined'?pref.car:null,vehicle);
  await p.waitForFunction(v=>{
   try{if(ready&&buffers[v]&&!buffers[v].near)wantNear(v);return filmHidden()&&ready&&buffers[v]&&buffers[v].near&&buffers[v].far;}catch(e){return false;}
   function filmHidden(){const f=document.getElementById('film');return f&&f.hidden;}
  },{timeout:120000},vehicle).catch(async err=>{
   const state=await p.evaluate(()=>({text:document.body.innerText.slice(0,1500),ready:typeof ready!=='undefined'?ready:null,film:document.getElementById('film')?.hidden}));
   throw new Error('wait failed '+JSON.stringify(state)+' errors='+JSON.stringify(errors)+' '+err.message);
  });
  await sleep(2000);
  const info=await p.evaluate(async v=>{
   const hash=async buf=>{if(!buf)return null;const d=await crypto.subtle.digest('SHA-256',buf);return [...new Uint8Array(d)].map(x=>x.toString(16).padStart(2,'0')).join('');};
   const farName='media/far'+v+'.bin';
   const unpacked=meshData.has(farName)?await meshData.get(farName):null;
   return {vertices:buffers[v].near.vertexCount,index_count:buffers[v].near.count,far_vertices:buffers[v].far.vertexCount,far_index_count:buffers[v].far.count,gl:gl.getError(),pref_car:pref.car,near_loaded_sha256:await hash(buffers[v].near.source),far_loaded_sha256:await hash(unpacked)};
  },vehicle);
  if(info.gl)glErrors.push('initial GL error');
  delete info.gl;
  if(info.pref_car!==vehicle)throw Error('wrong vehicle selected '+info.pref_car);
  const views={};
  for(const [name,y] of [['front',.785],['side',1.57],['rear',3.9]]){
   const g=await p.evaluate((v,y,pt)=>{paint[v]=pt;yaw=y;gyro=0;dirty=true;garageRender();return gl.getError();},vehicle,y,paint);
   await sleep(500);
   const img=path.join(OUT,kind+'-'+name+'.png');
   await p.screenshot({path:img});
   const g2=await p.evaluate(()=>gl.getError());
   if(g)glErrors.push(g);if(g2)glErrors.push(g2);
   views[name]={image:ref(img),camera:y,light:'same garage quality'+quality+' paint'+paint};
  }
  await Promise.all(pending);
  let captureSource='browser response buffer';
  if(!capture){
   console.log(kind,'browser requests',JSON.stringify(requests),'errors',JSON.stringify(errors));
   for(const q of served.filter(q=>q.kind===kind)){
    if(q.start<=e.off&&q.end>=e.off+e.n-1){
     const c=q.data.subarray(e.off-q.start,e.off-q.start+e.n);
     if(c.equals(raws[kind].near)){
      capture=Buffer.from(c);captureSource='local server bytes transmitted to browser';
      requests.push({url:url.slice(0,-1)+q.url,status:q.status,capture_source:captureSource});
      break;
     }
    }
   }
  }
  if(!capture)throw Error(kind+': no exact near response payload captured');
  console.log(kind,'capture source:',captureSource);
  const rawout=path.join(OUT,kind+'-captured-near.bin');fs.writeFileSync(rawout,capture);
  proof[kind]={...info,raw_sha256:sha(raws[kind].near),gl_errors:glErrors,js_errors:errors,binding:'captured_response',capture_source:captureSource,response_sha256:sha(capture),response_payload:ref(rawout),views,response_requests:requests};

  perf[kind]=await p.evaluate(v=>{
   const ext=gl.getExtension('WEBGL_debug_renderer_info');
   paint[v]='#E8E8E8';yaw=.785;gyro=0;
   for(let i=0;i<5;i++){dirty=true;garageRender();gl.finish();}
   const samples=[];
   const px=new Uint8Array(4);
   for(let i=0;i<120;i++){
    const t=performance.now();
    dirty=true;garageRender();
    gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,px);
    samples.push(performance.now()-t);
   }
   return {samples,renderer:ext?gl.getParameter(ext.UNMASKED_RENDERER_WEBGL):String(gl.getParameter(gl.RENDERER)),canvas:[gl.drawingBufferWidth,gl.drawingBufferHeight]};
  },vehicle);

  // Supplementary forced-far views. Temporarily display the far buffer as the near buffer, then restore.
  farProof[kind]={loaded_sha256:info.far_loaded_sha256,expected_sha256:sha(raws[kind].far),vertices:info.far_vertices,index_count:info.far_index_count,views:{},gl_errors:[]};
  for(const [name,y] of [['front',.785],['side',1.57],['rear',3.9]]){
   const g=await p.evaluate((v,y,pt)=>{
    const entry=buffers[v];
    if(!window.__savedNear)window.__savedNear=entry.near;
    entry.near=entry.far;
    paint[v]=pt;yaw=y;gyro=0;dirty=true;garageRender();return gl.getError();
   },vehicle,y,paint);
   await sleep(500);
   const img=path.join(OUT,kind+'-far-'+name+'.png');
   await p.screenshot({path:img});
   if(g)farProof[kind].gl_errors.push(g);
   farProof[kind].views[name]={image:ref(img),camera:y};
  }
  await p.evaluate(v=>{if(window.__savedNear){buffers[v].near=window.__savedNear;window.__savedNear=null;}},vehicle);
  isolation[kind]={blocked_http:[...new Set(blocked)],blocked_websockets:await p.evaluate(()=>window.__wsBlocked),console_errors:[...new Set(consoleErrors)],js_errors:errors,selected_at_start:selected};
  console.log(kind,JSON.stringify({vertices:info.vertices,far_vertices:info.far_vertices,far_match:farProof[kind].loaded_sha256===farProof[kind].expected_sha256,glErrors,errors}));
  await ctx.close();
 }
 fs.writeFileSync(path.join(OUT,'runtime-proof.json'),JSON.stringify(proof,null,2));
 fs.writeFileSync(path.join(OUT,'far-runtime-proof.json'),JSON.stringify(farProof,null,2));
 fs.writeFileSync(path.join(OUT,'isolation.json'),JSON.stringify(isolation,null,2));
 const lod={mesh_sha256s:[sha(raws.baseline.near),sha(raws.candidate.near),sha(raws.baseline.far),sha(raws.candidate.far)],
 device:'Linux box, headless Google Chrome, no dedicated GPU',renderer:perf.baseline.renderer+' | '+perf.candidate.renderer,
 resolution:'800x450 viewport; drawing buffer '+perf.baseline.canvas.join('x')+' | '+perf.candidate.canvas.join('x'),
 scene:'Isolated garage, near LOD, yaw .785, quality 1, paint #E8E8E8; 5 warmup + 120 garageRender calls synchronized by 1-pixel gl.readPixels',
 baseline_ms:perf.baseline.samples,candidate_ms:perf.candidate.samples};
 fs.writeFileSync(path.join(path.dirname(OUT),'lod-performance.json'),JSON.stringify(lod,null,2));
 }finally{
  await browser.close();server.close();
 }
})().catch(e=>{console.error(e);process.exit(1);});
