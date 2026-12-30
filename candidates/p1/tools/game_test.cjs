// Isolated local garage test. All non-local network access is blocked.
const fs=require('fs'),path=require('path'),http=require('http');
const ROOT=path.resolve(__dirname,'..'),REPO=path.resolve(ROOT,'../..');
const puppeteer=require(process.env.PUPPETEER_CORE||'/workspace/tianshi/tools/node_modules/puppeteer-core');
const MIME={'.html':'text/html; charset=utf-8','.js':'application/javascript','.css':'text/css','.webp':'image/webp','.png':'image/png','.svg':'image/svg+xml','.json':'application/json','.ttf':'font/ttf','.ogg':'audio/ogg','.m4a':'audio/mp4','.mp4':'video/mp4'};
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const server=http.createServer((req,res)=>{
 let u;
 try{u=decodeURIComponent(new URL(req.url,'http://127.0.0.1').pathname)}catch{res.writeHead(400);res.end();return}
 if(u==='/favicon.ico'){res.writeHead(204);res.end();return}
 const rel=u==='/'?'index.html':u.replace(/^\/+/,'');
 if(rel==='packages.js'){
  const src=fs.readFileSync(path.join(REPO,'packages.js'),'utf8');
  const marker='async function read(key,partial=false){';
  if(src.split(marker).length!==2){res.writeHead(500);res.end('P1 loader override failed');return}
  const hook=marker+"if(key==='media/car19.bin'||key==='media/far19.bin'){const name=key==='media/car19.bin'?'p1_near.bin':'p1_far.bin';const r=await fetch('/__p1_candidate__/'+name,{cache:'no-store'});if(!r.ok)throw Error('P1 candidate load failed');return await r.blob();}";
  const body=Buffer.from(src.replace(marker,hook));
  res.writeHead(200,{'Content-Type':MIME['.js'],'Content-Length':body.length,'Cache-Control':'no-store'});
  res.end(body);return;
 }
 if(rel==='__p1_candidate__/p1_near.bin'||rel==='__p1_candidate__/p1_far.bin'){
  const name=path.basename(rel),body=fs.readFileSync(path.join(ROOT,'output',name));
  res.writeHead(200,{'Content-Type':'application/octet-stream','Content-Length':body.length});
  res.end(body);return;
 }
 const full=path.resolve(REPO,rel);
 if(!full.startsWith(REPO+path.sep)||rel.split('/').includes('.git')){res.writeHead(403);res.end();return}
 fs.stat(full,(err,st)=>{
  if(err||!st.isFile()){res.writeHead(404);res.end();return}
  res.writeHead(200,{'Content-Type':MIME[path.extname(full)]||'application/octet-stream','Content-Length':st.size});
  fs.createReadStream(full).pipe(res);
 });
});
(async()=>{
 let browser,page;
 for(const n of ['front','side','rear','failure'])fs.rmSync(path.join(ROOT,'renders','ingame_'+n+'.png'),{force:true});

 const log={stages:[],errors:[],warnings:[],blocked:[],websockets:[],httpErrors:[],loaded:[],draws:{},screenshots:[]};
 try{
  await new Promise(r=>server.listen(0,'127.0.0.1',r));
  const port=server.address().port;
  browser=await puppeteer.launch({
   executablePath:process.env.CHROME||'/usr/bin/google-chrome',headless:true,
   args:['--no-sandbox','--disable-dev-shm-usage','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader',
    '--disable-background-networking','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1',
    '--proxy-server=http://127.0.0.1:9','--proxy-bypass-list=127.0.0.1;localhost','--renderer-process-limit=2']
  });
  page=await browser.newPage();
  await page.setViewport({width:1100,height:760,deviceScaleFactor:1});
  // Stop automatic garage rotation so each view only renders on demand.
  await page.emulateMediaFeatures([{name:'prefers-reduced-motion',value:'reduce'}]);
  page.on('pageerror',e=>log.errors.push('PAGEERROR: '+e.message));
  page.on('console',m=>{
   if(m.type()==='error')log.errors.push('CONSOLE: '+m.text());
   else if(['warn','warning'].includes(m.type())&&log.warnings.length<30)log.warnings.push(m.text().slice(0,300));
  });
  page.on('response',r=>{
   const u=r.url().replace('http://127.0.0.1:'+port,'');
   if(r.status()>=400)log.httpErrors.push({url:u,status:r.status()});
   if(/Start-19\.bin|Mesh-3\.bin|__p1_candidate__/.test(u))log.loaded.push({url:u,status:r.status()});
  });
  const cdp=await page.createCDPSession();
  await cdp.send('Network.enable');
  cdp.on('Network.webSocketCreated',e=>log.websockets.push(e.url));
  await page.evaluateOnNewDocument(()=>{
   window.__qa={blocked:[],draws:0};
   try{Object.defineProperty(navigator,'connection',{value:{saveData:true,effectiveType:'4g'}})}catch{}
   const RealWS=window.WebSocket;
   function Guard(u,p){
    window.__qa.blocked.push(String(u).split('?')[0]);
    throw new DOMException('Blocked by isolated P1 test','SecurityError');
   }
   Guard.prototype=RealWS.prototype;
   for(const k of ['CONNECTING','OPEN','CLOSING','CLOSED'])Guard[k]=RealWS[k];
   window.WebSocket=Guard;
   for(const cls of [window.WebGLRenderingContext,window.WebGL2RenderingContext]){
    if(!cls)continue;
    const orig=cls.prototype.drawElements;
    cls.prototype.drawElements=function(mode,count,...rest){
     if(count===180873||count===47214){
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
   if(local)req.continue();else{log.blocked.push(u.split('?')[0]);req.abort()}
  });
  await page.goto('http://127.0.0.1:'+port+'/',{waitUntil:'load',timeout:60000});
  await page.waitForFunction(()=>document.getElementById('enter')&&!document.getElementById('enter').disabled,{timeout:60000});
  await page.click('#enter');
  await page.waitForFunction(()=>{const b=document.getElementById('filmSkip');if(b&&!b.hidden){b.click();return true}return false},{timeout:10000,polling:250}).catch(()=>null);
  await page.waitForFunction(()=>typeof ready!=='undefined'&&ready,{timeout:45000,polling:250}).catch(()=>null);

  const stage=n=>{log.stages.push({stage:n,at:new Date().toISOString()});console.error('stage',n)};
  const id=JSON.parse(fs.readFileSync(path.join(ROOT,'data','qa.json'),'utf8')).extract.car;
  await page.waitForFunction(()=>{
   const b=document.getElementById('filmSkip'),f=document.getElementById('film');
   if(b&&!b.hidden)b.click();
   return !f||f.hidden;
  },{timeout:120000,polling:1000});
  stage('garage');
  await page.evaluate(id=>{select(id,false)},id);
  await page.waitForFunction(()=>typeof buffers!=='undefined'&&buffers[pref.car]&&buffers[pref.car].near,{timeout:60000,polling:1000});
  stage('p1 loaded');
  await sleep(1000);

  const views=[['front',0],['side',Math.PI/2],['rear',Math.PI]];
  for(const [name,angle] of views){
   const before=await page.evaluate(angle=>{
    const b=window.__qa.draws;
    yaw=angle;gyro=0;dirty=true;garageRender();
    return b;
   },angle);
   await sleep(400);
   const file='renders/ingame_'+name+'.png';
   await page.screenshot({path:path.join(ROOT,file),captureBeyondViewport:false});
   const st=await page.evaluate(before=>({
    car:pref.car,name:carlist[pref.car].full,make:carlist[pref.car].style,
    ready:typeof ready!=='undefined'&&ready,
    near:!!buffers[pref.car].near,far:!!buffers[pref.car].far,
    introHidden:!document.getElementById('film')||document.getElementById('film').hidden,
    newDraws:window.__qa.draws-before,state:typeof state!=='undefined'?state:null
   }),before);
   log.screenshots.push({view:name,file:'candidates/p1/'+file,...st});
   stage(name);
  }
  log.browserBlocked=await page.evaluate(()=>[...new Set(window.__qa.blocked)]);
  log.draws=await page.evaluate(()=>({near:window.__qa.n180873||0,far:window.__qa.n47214||0}));
  log.blockSelfTest=await page.evaluate(()=>{
   try{new WebSocket('wss://tianshi-race-service.qiwai.chatgpt.site/ws');return false}
   catch(e){return e.name==='SecurityError'}
  });
 }catch(e){
  log.errors.push('TEST: '+String(e.stack||e));
  if(browser){
   try{if(page){
    await page.screenshot({path:path.join(ROOT,'renders','ingame_failure.png'),captureBeyondViewport:false});
    log.pageText=await page.evaluate(()=>document.body.innerText.slice(0,1500));
   }}catch{}
  }
 }finally{
  log.blocked=[...new Set(log.blocked)];
  log.pass=log.errors.length===0&&log.httpErrors.length===0&&log.screenshots.length===3&&
   log.screenshots.every(s=>s.ready&&s.near&&s.introHidden&&s.newDraws>0)&&log.blockSelfTest===true;
  fs.writeFileSync(path.join(ROOT,'data','game_test.json'),JSON.stringify(log,null,2)+'\n');
  console.log(JSON.stringify(log,null,2));
  if(browser)await browser.close();
  server.close();
 }
})().catch(e=>{console.error(e);process.exit(1)});
