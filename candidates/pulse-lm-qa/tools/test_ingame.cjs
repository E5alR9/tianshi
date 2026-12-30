// Isolated local garage test. Serves the current checkout without changing it.
const fs=require('fs'),path=require('path'),http=require('http'),os=require('os');
const BASE=path.resolve(__dirname,'..'),REPO=path.resolve(BASE,'../..');
const puppeteer=require(process.env.PUPPETEER_PATH||'/workspace/tianshi/tools/node_modules/puppeteer-core');
const out=path.resolve(process.argv[2]||BASE);
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const MIME={'.html':'text/html; charset=utf-8','.js':'application/javascript; charset=utf-8','.css':'text/css','.webp':'image/webp','.png':'image/png','.svg':'image/svg+xml','.bin':'application/octet-stream','.ttf':'font/ttf','.json':'application/json','.m4a':'audio/mp4','.ogg':'audio/ogg','.mp4':'video/mp4'};

const server=http.createServer((req,res)=>{
 try{
  const rel=decodeURIComponent(new URL(req.url,'http://127.0.0.1').pathname).replace(/^\/+/,'')||'index.html';
  const full=path.resolve(REPO,rel);
  if(!full.startsWith(REPO+path.sep)||rel.split('/').includes('.git')||!fs.existsSync(full)||!fs.statSync(full).isFile()){
   res.writeHead(404);res.end('Not found');return;
  }
  const size=fs.statSync(full).size,headers={'Content-Type':MIME[path.extname(full)]||'application/octet-stream','Accept-Ranges':'bytes'};
  const range=req.headers.range&&/^bytes=(\d+)-(\d*)$/.exec(req.headers.range);
  if(range){
   const start=Number(range[1]),end=range[2]?Math.min(Number(range[2]),size-1):size-1;
   if(start>=size||end<start){res.writeHead(416);res.end();return;}
   res.writeHead(206,{...headers,'Content-Range':'bytes '+start+'-'+end+'/'+size,'Content-Length':end-start+1});
   fs.createReadStream(full,{start,end}).pipe(res);
  }else{
   res.writeHead(200,{...headers,'Content-Length':size});fs.createReadStream(full).pipe(res);
  }
 }catch(e){res.writeHead(500);res.end(String(e));}
});

(async()=>{
 fs.mkdirSync(path.join(out,'renders'),{recursive:true});fs.mkdirSync(path.join(out,'data'),{recursive:true});
 await new Promise(r=>server.listen(0,'127.0.0.1',r));
 const origin='http://127.0.0.1:'+server.address().port;
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),'pulse-lm-browser-'));
 let browser;
 const result={startedAt:new Date().toISOString(),passed:false,errors:[],blocked:[],failedLocal:[],assets:[],screenshots:[],selected:null,nearLoaded:false};
 try{
  browser=await puppeteer.launch({
   executablePath:process.env.CHROME||'/usr/bin/google-chrome',headless:'new',userDataDir:profile,
   args:['--no-sandbox','--disable-extensions','--disable-gpu-vsync','--disable-dev-shm-usage','--use-angle=swiftshader','--enable-unsafe-swiftshader',
    '--renderer-process-limit=2','--disable-background-networking','--mute-audio',
    '--proxy-server=http://127.0.0.1:9','--proxy-bypass-list=127.0.0.1;localhost',
    '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1, EXCLUDE localhost']
  });
  const page=await browser.newPage();
  await page.setViewport({width:960,height:600,deviceScaleFactor:1});
  const allowed=u=>{try{const x=new URL(u);return ['127.0.0.1','localhost'].includes(x.hostname)||u.startsWith('data:')||u.startsWith('blob:');}catch{return false;}};
  page.on('pageerror',e=>result.errors.push('PAGEERROR: '+e.message));
  page.on('console',m=>{if(m.type()==='error')result.errors.push('CONSOLE: '+m.text());});
  page.on('response',r=>{
   const u=r.url();
   if(allowed(u)&&/\/(Start-08|Mesh-1)\.bin(?:\?|$)/.test(u))result.assets.push({url:u.slice(origin.length),status:r.status()});
   if(allowed(u)&&r.status()>=400)result.failedLocal.push({url:u,status:r.status()});
  });
  await page.evaluateOnNewDocument(()=>{
   window.__blockedWS=[];
   window.WebSocket=class extends window.WebSocket{
    constructor(u,p){
     const h=new URL(String(u),location.href).hostname;
     if(h!=='127.0.0.1'&&h!=='localhost'){window.__blockedWS.push(String(u).split('?')[0]);throw new DOMException('Blocked by isolated QA','SecurityError');}
     if(p===undefined)super(u);else super(u,p);
    }
   };
  });
  await page.setRequestInterception(true);
  page.on('request',req=>{if(allowed(req.url()))req.continue();else{result.blocked.push(req.url().split('?')[0]);req.abort();}});
  await page.goto(origin+'/',{waitUntil:'load',timeout:120000});
  await page.waitForFunction(()=>document.getElementById('enter')&&!document.getElementById('enter').disabled,{timeout:120000});
  await page.click('#enter');
  const deadline=Date.now()+180000;
  while(Date.now()<deadline){
   const st=await page.evaluate(()=>{
    const skip=document.getElementById('filmSkip');
    if(skip&&!skip.hidden)skip.click();
    else if(/略過/.test(document.getElementById('loadTip')?.textContent||''))document.getElementById('loadTip').click();
    return {ready:typeof ready!=='undefined'&&ready,state:typeof state!=='undefined'?state:null,garage:!!document.getElementById('garage')&&!document.getElementById('garage').hidden};
   });
   if(st.ready&&st.state==='garage'&&st.garage){
    await sleep(3000);
    if(await page.evaluate(()=>ready&&state==='garage'&&!document.getElementById('garage').hidden))break;
   }else if(st.ready&&st.state!=='garage'){
    await page.mouse.click(640,700);
   }
   await sleep(1000);
  }
  console.error('garage ready',new Date().toISOString());
  await page.evaluate(()=>{select(8,false);});
  await page.waitForFunction(()=>ready&&pref.car===8&&buffers[8]&&buffers[8].near,{timeout:120000,polling:300});
  await sleep(2500);
  result.selected=await page.evaluate(()=>({index:pref.car,name:carlist[pref.car].full,model:document.getElementById('model')?.textContent,ready,state}));
  result.nearLoaded=await page.evaluate(()=>!!buffers[8].near);

  // pi shows the rear, matching the plate editor in game.js.
  for(const [name,angle] of [['front',0],['rear',Math.PI],['side',Math.PI/2]]){
   for(let k=0;k<2;k++){
    await page.evaluate(a=>{yaw=a;gyro=0;dirty=true;},angle);
    await sleep(k===0?1800:500);
   }
   const file='renders/ingame_'+name+'.png';
   console.error('screenshot',name,new Date().toISOString());
   await page.screenshot({path:path.join(out,file),captureBeyondViewport:false,optimizeForSpeed:true});
   result.screenshots.push({view:name,file,yaw:await page.evaluate(()=>yaw)});
  }
  result.blockedWebSockets=await page.evaluate(()=>window.__blockedWS||[]);
  result.passed=result.errors.length===0&&result.failedLocal.length===0&&result.nearLoaded&&result.selected.index===8&&result.screenshots.length===3&&await page.evaluate(()=>ready);
 }catch(e){
  result.errors.push('TEST: '+(e.stack||String(e)));
 }finally{
  if(browser)await browser.close().catch(()=>{});
  server.close();
  fs.rmSync(profile,{recursive:true,force:true});
  result.finishedAt=new Date().toISOString();
  fs.writeFileSync(path.join(out,'data','ingame.json'),JSON.stringify(result,null,2)+'\n');
  console.log(JSON.stringify(result,null,2));
  process.exit(result.passed?0:1);
 }
})().catch(e=>{console.error(e);process.exit(1);});
