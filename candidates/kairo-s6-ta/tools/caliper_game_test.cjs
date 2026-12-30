// Isolated local garage test. All non-local network access is blocked.
const fs=require('fs'),path=require('path'),http=require('http');
const ROOT=path.resolve(__dirname,'..'),REPO=path.resolve(ROOT,'../..');
const SHOTS=path.join(REPO,'audit');
fs.mkdirSync(SHOTS,{recursive:true});
const puppeteer=require(process.env.PUPPETEER_CORE||'/workspace/tianshi/tools/node_modules/puppeteer-core');
const MIME={'.html':'text/html; charset=utf-8','.js':'application/javascript','.css':'text/css','.webp':'image/webp','.png':'image/png','.svg':'image/svg+xml','.json':'application/json','.ttf':'font/ttf','.ogg':'audio/ogg','.m4a':'audio/mp4','.mp4':'video/mp4'};
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const server=http.createServer((req,res)=>{
 let u;
 try{u=decodeURIComponent(new URL(req.url,'http://127.0.0.1').pathname)}catch{res.writeHead(400);res.end();return}
 if(u==='/favicon.ico'){res.writeHead(204);res.end();return}
 const rel=u==='/'?'index.html':u.replace(/^\/+/,'');
 const full=path.resolve(REPO,rel);
 if(!full.startsWith(REPO+path.sep)||rel.split('/').includes('.git')){res.writeHead(403);res.end();return}
 fs.stat(full,(err,st)=>{
  if(err||!st.isFile()){res.writeHead(404);res.end();return}
  res.writeHead(200,{'Content-Type':MIME[path.extname(full)]||'application/octet-stream','Content-Length':st.size});
  fs.createReadStream(full).pipe(res);
 });
});
(async()=>{
 let browser;
 const log={errors:[],warnings:[],blocked:[],websockets:[],httpErrors:[],loaded:[],draws:{},screenshots:[]};
 try{
  await new Promise(r=>server.listen(0,'127.0.0.1',r));
  const port=server.address().port;
  browser=await puppeteer.launch({
   executablePath:process.env.CHROME||'/usr/bin/google-chrome',headless:true,
   args:['--no-sandbox','--disable-dev-shm-usage','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader',
    '--disable-background-networking','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1',
    '--proxy-server=http://127.0.0.1:9','--proxy-bypass-list=127.0.0.1;localhost','--renderer-process-limit=2']
  });
  const page=await browser.newPage();
  await page.setViewport({width:1100,height:760,deviceScaleFactor:1});
  page.on('pageerror',e=>log.errors.push('PAGEERROR: '+e.message));
  page.on('console',m=>{
   if(m.type()==='error')log.errors.push('CONSOLE: '+m.text());
   else if(['warn','warning'].includes(m.type())&&log.warnings.length<30)log.warnings.push(m.text().slice(0,300));
  });
  page.on('response',r=>{
   const u=r.url().replace('http://127.0.0.1:'+port,'');
   if(r.status()>=400)log.httpErrors.push({url:u,status:r.status()});
   if(/Start-20\.bin|Mesh-4\.bin/.test(u))log.loaded.push({url:u,status:r.status()});
  });
  const cdp=await page.createCDPSession();
  await cdp.send('Network.enable');
  cdp.on('Network.webSocketCreated',e=>log.websockets.push(e.url));
  await page.evaluateOnNewDocument(()=>{
   window.__qa={blocked:[],draws:0};
   const RealWS=window.WebSocket;
   function Guard(u,p){
    window.__qa.blocked.push(String(u).split('?')[0]);
    throw new DOMException('Blocked by isolated KAIRO S6 TA test','SecurityError');
   }
   Guard.prototype=RealWS.prototype;
   for(const k of ['CONNECTING','OPEN','CLOSING','CLOSED'])Guard[k]=RealWS[k];
   window.WebSocket=Guard;
   for(const cls of [window.WebGLRenderingContext,window.WebGL2RenderingContext]){
    if(!cls)continue;
    const orig=cls.prototype.drawElements;
    cls.prototype.drawElements=function(mode,count,...rest){
     if(count===127362||count===37275){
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
  const id=await page.evaluate(()=>carlist.findIndex(c=>c.name==='KAIRO'&&c.id==='S6 TA'));
  await page.evaluate(id=>{select(id,false)},id);
  await page.waitForFunction(()=>typeof buffers!=='undefined'&&buffers[pref.car]&&buffers[pref.car].near,{timeout:45000,polling:250});
  await page.evaluate(()=>{const b=document.getElementById('filmSkip');if(b&&!b.hidden)b.click()});
  await page.waitForFunction(()=>{
   const f=document.getElementById('film');
   return !f||f.hidden||getComputedStyle(f).display==='none'||getComputedStyle(f).visibility==='hidden';
  },{timeout:20000,polling:250});
  await sleep(1800);

  await page.evaluate(()=>{
   const originalRender=renderCar,originalVehicle=vehicleMesh;
   window.caliperTest={lod:'near',spin:0,calls:0};
   vehicleMesh=function(id,ai=false){
    if(id!==20)return originalVehicle(id,ai);
    return buffers[id][window.caliperTest.lod];
   };
   renderCar=function(...args){
    if(args[0]===20){args[6]=window.caliperTest.spin;window.caliperTest.calls++;}
    return originalRender(...args);
   };
  });
  const cases=[
   {name:'original',paint:'#39d7aa',spin:0},
   {name:'blue',paint:'#3050e0',spin:0},
   {name:'blue_spin90',paint:'#3050e0',spin:Math.PI/2}
  ];
  for(const lod of ['near','far'])for(const c of cases){
   const info=await page.evaluate((lod,c)=>{
    window.caliperTest={lod,spin:c.spin,calls:0};
    buffers[20].far.halfWidth=buffers[20].near.halfWidth;
    paint[20]=c.paint;yaw=Math.PI/2;gyro=0;garageZoom=1.35;dirty=true;
    const q=window.__qa;
    return {before:q[lod==='near'?'n127362':'n37275']||0};
   },lod,c);
   await page.evaluate(()=>{dirty=true;if(typeof garageRender==='function')garageRender();});
   await sleep(500);
   const after=await page.evaluate(lod=>({
    draws:window.__qa[lod==='near'?'n127362':'n37275']||0,
    calls:window.caliperTest.calls,car:pref.car,paint:paint[20],spin:window.caliperTest.spin
   }),lod);
   const file='ingame_calipers_'+lod+'_'+c.name+'.png';
   await page.screenshot({path:path.join(SHOTS,file)});
   log.screenshots.push({lod,...c,file:'candidates/kairo-s6-ta/renders/'+file,...after,newDraws:after.draws-info.before});
  }
  log.browserBlocked=await page.evaluate(()=>[...new Set(window.__qa.blocked)]);
  log.draws=await page.evaluate(()=>({near:window.__qa.n127362||0,far:window.__qa.n37275||0}));
  log.blockSelfTest=await page.evaluate(()=>{
   try{new WebSocket('wss://tianshi-race-service.qiwai.chatgpt.site/ws');return false}
   catch(e){return e.name==='SecurityError'}
  });
 }catch(e){
  log.errors.push('TEST: '+String(e.stack||e));
  if(browser){
   try{const pages=await browser.pages();if(pages[0]){
    await pages[0].screenshot({path:path.join(SHOTS,'ingame_calipers_failure.png')});
    log.pageText=await pages[0].evaluate(()=>document.body.innerText.slice(0,1500));
   }}catch{}
  }
 }finally{
  log.blocked=[...new Set(log.blocked)];
  log.pass=log.errors.length===0&&log.httpErrors.length===0&&log.screenshots.length===6&&
   log.screenshots.every(s=>s.car===20&&s.newDraws>0)&&log.blockSelfTest===true;
  fs.writeFileSync(path.join(ROOT,'data','caliper_game_test.json'),JSON.stringify(log,null,2)+'\n');
  console.log(JSON.stringify(log,null,2));
  if(browser)await browser.close();
  server.close();
 }
})().catch(e=>{console.error(e);process.exit(1)});
