// Isolated local garage test. All non-local network access is blocked.
const fs=require('fs'),path=require('path'),http=require('http'),crypto=require('crypto');
const ROOT=path.resolve(__dirname,'..'),REPO=path.resolve(ROOT,'../..');
const puppeteer=require(process.env.PUPPETEER_CORE||'/workspace/tianshi/tools/node_modules/puppeteer-core');
const MIME={'.html':'text/html; charset=utf-8','.js':'application/javascript','.css':'text/css','.webp':'image/webp','.png':'image/png','.svg':'image/svg+xml','.json':'application/json','.ttf':'font/ttf','.ogg':'audio/ogg','.m4a':'audio/mp4','.mp4':'video/mp4','.bin':'application/octet-stream','.frag':'text/plain','.vert':'text/plain'};
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const server=http.createServer((req,res)=>{
 let u;
 try{u=decodeURIComponent(new URL(req.url,'http://127.0.0.1').pathname)}catch{res.writeHead(400);res.end();return}
 if(u==='/favicon.ico'){res.writeHead(204);res.end();return}
 const rel=u==='/'?'index.html':u.replace(/^\/+/,'');
 // 可選擇由 repo 外的整合暫存目錄提供封裝，不改 repo 內的共用檔。
 const staged=process.env.F40_STAGED;
 const full=staged&&['Mesh-3.bin','packages.js','index.html'].includes(rel)?
   path.resolve(staged,rel):path.resolve(REPO,rel);
 if(staged&&['Mesh-3.bin','packages.js','index.html'].includes(rel)){
   fs.readFile(full,(err,data)=>{if(err){res.writeHead(404);res.end();return}
    res.writeHead(200,{'Content-Type':MIME[path.extname(full)]||'application/octet-stream','Content-Length':data.length});res.end(data);});
   return;
 }
 if(!full.startsWith(REPO+path.sep)||rel.split('/').includes('.git')){res.writeHead(403);res.end();return}
 fs.stat(full,(err,st)=>{
  if(err||!st.isFile()){res.writeHead(404);res.end();return}
  res.writeHead(200,{'Content-Type':MIME[path.extname(full)]||'application/octet-stream','Content-Length':st.size});
  fs.createReadStream(full).pipe(res);
 });
});
let activeBrowser=null;
process.on('SIGTERM',()=>{if(activeBrowser){try{activeBrowser.process()?.kill('SIGTERM');}catch(e){}} process.exit(143);});
(async()=>{
 let browser;
 const log={errors:[],warnings:[],blocked:[],websockets:[],httpErrors:[],loaded:[],draws:{},screenshots:[]};
 try{
  await new Promise(r=>server.listen(0,'127.0.0.1',r));
  const port=server.address().port;
  browser=await puppeteer.launch({
   protocolTimeout:120000,executablePath:process.env.CHROME||'/usr/bin/google-chrome',headless:true,
   args:['--no-sandbox','--disable-dev-shm-usage','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader',
    '--disable-background-networking','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1',
    '--proxy-server=http://127.0.0.1:9','--proxy-bypass-list=127.0.0.1;localhost','--renderer-process-limit=2']
  });
  activeBrowser=browser;
  const page=await browser.newPage();
  await page.emulateMediaFeatures([{name:'prefers-reduced-motion',value:'reduce'}]);
  await page.setViewport({width:900,height:620,deviceScaleFactor:1});
  page.on('pageerror',e=>log.errors.push('PAGEERROR: '+e.message));
  page.on('console',m=>{
   if(m.type()==='error'){
     const loc=m.location()||{};
     if((loc.url||'').split('?')[0].endsWith('.mp4')){log.warnings.push('測試略過影片：'+loc.url.split('?')[0].replace(/^http:\/\/127\.0\.0\.1:\d+/,''));}
     else log.errors.push('CONSOLE: '+m.text()+(loc.url?' ('+loc.url+')':''));
   }
   else if(['warn','warning'].includes(m.type())&&log.warnings.length<30)log.warnings.push(m.text().slice(0,300));
  });
  page.on('response',r=>{
   const u=r.url().replace('http://127.0.0.1:'+port,'');
   if(r.status()>=400)log.httpErrors.push({url:u,status:r.status()});
   if(/Start-16\.bin|Mesh-3\.bin/.test(u))log.loaded.push({url:u,status:r.status()});
  });
  const cdp=await page.createCDPSession();
  await cdp.send('Network.enable');
  cdp.on('Network.webSocketCreated',e=>log.websockets.push(e.url));
  await page.evaluateOnNewDocument(()=>{
   window.__qa={blocked:[],draws:0,spinWrites:0,wheelUniforms:[]};
   // 降低軟體渲染的幀率，仍由遊戲本身繪製每個畫面。
   const raf=window.requestAnimationFrame.bind(window);
   const caf=window.cancelAnimationFrame.bind(window),timers=new Map();let seq=1000000;
   window.requestAnimationFrame=cb=>{const id=++seq;const t={timer:0,frame:0};timers.set(id,t);
     t.timer=window.setTimeout(()=>{t.frame=raf(ts=>{timers.delete(id);cb(ts)});},200);return id;};
   window.cancelAnimationFrame=id=>{const t=timers.get(id);if(t){clearTimeout(t.timer);caf(t.frame);timers.delete(id);}else caf(id);};
   
   try{localStorage.setItem("tianshi.v1",JSON.stringify({car:16,quality:0,sound:false}));}catch(e){}
   const RealWS=window.WebSocket;
   function Guard(u,p){
    window.__qa.blocked.push(String(u).split('?')[0]);
    throw new DOMException('Blocked by isolated F40 test','SecurityError');
   }
   Guard.prototype=RealWS.prototype;
   for(const k of ['CONNECTING','OPEN','CLOSING','CLOSED'])Guard[k]=RealWS[k];
   window.WebSocket=Guard;
   for(const cls of [window.WebGLRenderingContext,window.WebGL2RenderingContext]){
    if(!cls)continue;
    const get=cls.prototype.getUniformLocation;
    cls.prototype.getUniformLocation=function(program,name){
      const l=get.call(this,program,name);
      if(l)l.__qaName=name;
      return l;
    };
    const u4=cls.prototype.uniform4f;
    cls.prototype.uniform4f=function(l,x,y,z,w){
      if(l&&l.__qaName==='uWheel'&&window.__qa.spin!==null&&window.__qa.spin!==undefined){
        x=window.__qa.spin;
        window.__qa.spinWrites++;
        window.__qa.lastWheel=x;
      }
      return u4.call(this,l,x,y,z,w);
    };
    const orig=cls.prototype.drawElements;
    cls.prototype.drawElements=function(mode,count,...rest){
     if(count===283644||count===61026){
       window.__qa.draws++;
       window.__qa['n'+count]=(window.__qa['n'+count]||0)+1;
     }
     return orig.call(this,mode,count,...rest);
    };
   }
  });
  await page.setRequestInterception(true);
  page.on('request',req=>{
   const u=req.url();
   let local=u.startsWith('data:')||u.startsWith('blob:');
   try{const x=new URL(u);local=local||(x.hostname==='127.0.0.1'&&Number(x.port)===port)}catch{}
   if(local&&u.split('?')[0].endsWith('.mp4'))req.abort();else if(local)req.continue();else{log.blocked.push(u.split('?')[0]);req.abort()}
  });
  await page.goto('http://127.0.0.1:'+port+'/',{waitUntil:'load',timeout:60000});
  await page.waitForFunction(()=>document.getElementById('enter')&&!document.getElementById('enter').disabled,{timeout:60000});
  await page.click('#enter');
  await page.waitForFunction(()=>{const b=document.getElementById('filmSkip');if(b&&!b.hidden){b.click();return true}return false},{timeout:10000,polling:250}).catch(()=>null);
  await page.waitForFunction(()=>typeof ready!=='undefined'&&ready,{timeout:45000,polling:250}).catch(()=>null);
  await page.waitForFunction(()=>{const b=document.getElementById('filmSkip');if(b&&!b.hidden)b.click();const f=document.getElementById('film');return !f||f.hidden;},{timeout:120000,polling:1000});
  console.error('stage garage');
  const id=16;
  await page.evaluate(id=>{select(id,false)},id);
  await page.waitForFunction(()=>typeof buffers!=='undefined'&&buffers[pref.car]&&buffers[pref.car].near,{timeout:45000,polling:250});
  await page.evaluate(()=>{const b=document.getElementById('filmSkip');if(b&&!b.hidden)b.click()});
  await page.waitForFunction(()=>{
   const b=document.getElementById('filmSkip');if(b&&!b.hidden)b.click();
   const f=document.getElementById('film');
   return !f||f.hidden||getComputedStyle(f).display==='none'||getComputedStyle(f).visibility==='hidden';
  },{timeout:60000,polling:1000});
  await sleep(1800);

  await page.evaluate(()=>{window.__originalPaint=paint[16];});
  const angle=1.30;
  await page.evaluate(()=>{window.__savedNear=buffers[16].near;});
  for(const lod of ['near','far']){
   await page.evaluate(lod=>{
     const e=buffers[16];
     e.near=lod==='near'?window.__savedNear:e.far;
     dirty=true;
   },lod);
   for(const state of [
      {name:'original',paint:null,spin:0},
      {name:'blue_rotated',paint:'#0878ff',spin:0.85}]){
    const before=await page.evaluate(()=>({near:window.__qa.n283644||0,far:window.__qa.n61026||0}));
    await page.evaluate(({angle,state})=>{
      yaw=angle;gyro=0;garageAnim=0;
      paint[16]=state.paint===null?window.__originalPaint:state.paint;
      if(window.__originalPaint===undefined)throw Error('original paint missing');
      window.__qa.spin=state.spin;dirty=true;
    },{angle,state});
    await sleep(1500);
    const file='renders/garage_'+lod+'_'+state.name+'.png';
    await page.waitForFunction(({lod,before})=>lod==='near'?(window.__qa.n283644||0)>before.near:(window.__qa.n61026||0)>before.far,
      {timeout:60000,polling:300},{lod,before});
    const shot=await cdp.send('Page.captureScreenshot',{format:'png',fromSurface:true,captureBeyondViewport:false});
    fs.writeFileSync(path.join(ROOT,file),Buffer.from(shot.data,'base64'));
    console.error('captured',lod,state.name);
    const st=await page.evaluate(before=>({
      car:pref.car,name:carlist[pref.car].full,ready,
      yaw,garageZoom,paint:paint[16],spin:window.__qa.spin,spinWrites:window.__qa.spinWrites||0,actualWheel:window.__qa.lastWheel,
      introHidden:!document.getElementById('film')||document.getElementById('film').hidden,
      nearDraws:(window.__qa.n283644||0)-before.near,
      farDraws:(window.__qa.n61026||0)-before.far
    }),before);
    log.screenshots.push({lod,state:state.name,file:'candidates/f40/'+file,...st});
    fs.writeFileSync(path.join(ROOT,'fix','garage_role12.json'),JSON.stringify({...log,pass:false},null,2)+'\n');
   }
  }
  await page.evaluate(()=>{buffers[16].near=window.__savedNear;paint[16]=window.__originalPaint;});

  log.loadedAssets=await page.evaluate(async()=>{
    const out={};
    for(const [lod,key] of [['near','media/car16.bin'],['far','media/far16.bin']]){
      const data=await (await assets.read(key)).arrayBuffer();
      const hash=await crypto.subtle.digest('SHA-256',data);
      const v=new DataView(data),n=v.getUint32(0,true);
      const counts={};
      for(let j=0;j<n;j++)if(v.getUint8(20+j*12+9)===12){
        const g=v.getUint8(20+j*12+10);counts[g]=(counts[g]||0)+1;
      }
      out[lod]={sha256:[...new Uint8Array(hash)].map(x=>x.toString(16).padStart(2,'0')).join(''),vertices:n,role12VerticesByGroup:counts};
    }
    return out;
  });
  for(const [lod,name] of [['near','car16.bin'],['far','far16.bin']]){
    const expected=crypto.createHash('sha256').update(fs.readFileSync(path.join(ROOT,'media',name))).digest('hex');
    log.loadedAssets[lod].matchesCandidate=log.loadedAssets[lod].sha256===expected;
    if(!log.loadedAssets[lod].matchesCandidate)log.errors.push('GAME ASSET MISMATCH '+lod);
  }
  log.browserBlocked=await page.evaluate(()=>[...new Set(window.__qa.blocked)]);
  log.blockSelfTest=await page.evaluate(()=>{
   try{new WebSocket('wss://tianshi-race-service.qiwai.chatgpt.site/ws');return false}
   catch(e){return e.name==='SecurityError'}
  });
 }catch(e){
  log.errors.push('TEST: '+String(e.stack||e));
  if(browser){
   try{const pages=await browser.pages();if(pages[0]){
    await pages[0].screenshot({path:path.join(ROOT,'renders','ingame_failure.png')});
    log.pageText=await pages[0].evaluate(()=>document.body.innerText.slice(0,1500));
   }}catch{}
  }
 }finally{
  log.blocked=[...new Set(log.blocked)];
  log.pass=log.errors.length===0&&log.httpErrors.length===0&&log.screenshots.length===4&&
   log.screenshots.every(s=>s.ready&&s.car===16&&s.introHidden&&s[s.lod+'Draws']>0&&s.spinWrites>0&&Math.abs(s.yaw-1.30)<1e-9&&Math.abs(s.actualWheel-s.spin)<1e-6)
   &&log.websockets.length===0&&
   log.blockSelfTest===true;
  fs.writeFileSync(path.join(ROOT,'fix','garage_role12.json'),JSON.stringify(log,null,2)+'\n');
  console.log(JSON.stringify(log,null,2));
  if(browser)await browser.close();
  server.close();
 }
})().catch(e=>{console.error(e);process.exit(1)});
