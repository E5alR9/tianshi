// Isolated local garage test; serves repository files without modifying them.
const fs=require('fs'),path=require('path'),http=require('http');
const ROOT=path.resolve(__dirname,'..'),REPO=path.resolve(ROOT,'../..');
const puppeteer=require(process.env.PUPPETEER_PATH||'/workspace/tianshi/tools/node_modules/puppeteer-core');
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
let browser;
const result={passed:false,car:23,errors:[],blocked:[],responses:[],screenshots:[],httpErrors:[]};
const save=()=>fs.writeFileSync(path.join(ROOT,'data/game_test.json'),JSON.stringify(result,null,2)+'\n');
// 3. Local static HTTP server on 127.0.0.1:0
const MIME = {
  ".html": "text/html; charset=utf-8", ".js": "application/javascript; charset=utf-8",
  ".css": "text/css", ".webp": "image/webp", ".png": "image/png",
  ".bin": "application/octet-stream", ".mp4":"video/mp4", ".svg":"image/svg+xml", ".ogg":"audio/ogg", ".ttf": "font/ttf", ".json": "application/json",
};
const server = http.createServer((req, res) => {
  const urlPath = (req.url || "/").split("?")[0];
  const rel = urlPath === "/" ? "index.html" : urlPath.replace(/^\/+/, "");
  const full = path.join(REPO, rel);
  if (!full.startsWith(REPO) || !fs.existsSync(full) || fs.statSync(full).isDirectory()) {
    res.writeHead(404); res.end("Not found"); return;
  }
  const ext = path.extname(full);
  res.writeHead(200, { "Content-Type": MIME[ext] || "application/octet-stream" });
  fs.createReadStream(full).pipe(res);
});

(async () => {
  await new Promise(r => server.listen(0, "127.0.0.1", r));
  const port = server.address().port;
  const url = `http://127.0.0.1:${port}/`;
  console.log("Serving local test site at", url);

 try {
 browser = await puppeteer.launch({
    executablePath: "/usr/bin/google-chrome",
    headless: true,
    args: ["--no-sandbox", "--disable-dev-shm-usage", "--disable-background-networking", "--proxy-server=http://127.0.0.1:9", "--proxy-bypass-list=127.0.0.1;localhost", "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1, EXCLUDE localhost"]
  });
  const page = await browser.newPage();
  await page.setViewport({ width: 1024, height: 640, deviceScaleFactor: 1 });

  const errors = result.errors;
  page.on("pageerror", e => errors.push("PAGEERROR: " + e.message));
  page.on("console", msg => {
    if (msg.type() === "error") errors.push("CONSOLE_ERR: " + msg.text());
  });

  // Block ALL non-local WebSocket & HTTP requests
  await page.evaluateOnNewDocument(() => {
    window.__wsBlocked = [];
    const RealWS = window.WebSocket;
    function GuardedWS(u, p) {
      let local = false;
      try { const h = new URL(String(u), location.href).hostname; local = (h === "127.0.0.1" || h === "localhost"); } catch {}
      if (!local) { window.__wsBlocked.push(String(u).split("?")[0]); throw new DOMException("Blocked", "SecurityError"); }
      return p === undefined ? new RealWS(u) : new RealWS(u, p);
    }
    GuardedWS.prototype = RealWS.prototype;
    for (const k of ["CONNECTING","OPEN","CLOSING","CLOSED"]) GuardedWS[k] = RealWS[k];
    window.WebSocket = GuardedWS;
  });

  await page.emulateMediaFeatures([{name:'prefers-reduced-motion',value:'reduce'}]);
  const cdp=await page.target().createCDPSession();
  await cdp.send('Network.enable');
  await cdp.send('Network.setBlockedURLs',{urls:['wss://tianshi-race-service.qiwai.chatgpt.site/*']});
  await cdp.send('Network.setBypassServiceWorker',{bypass:true});
  await page.setRequestInterception(true);
  page.on('request',req=>{
   const u=req.url();
   try{
    const h=new URL(u).hostname;
    if(u.startsWith('data:')||u.startsWith('blob:')||h==='127.0.0.1'||h==='localhost')return req.continue();
    result.blocked.push(u.split('?')[0]);return req.abort();
   }catch{return req.abort();}
  });
  page.on('response',r=>{
   const u=new URL(r.url());
   if(/Start-23\.bin|Mesh-4\.bin/.test(u.pathname))result.responses.push({path:u.pathname,status:r.status()});
   if(r.status()>=400)result.httpErrors.push({path:u.pathname,status:r.status()});
  });
  await page.goto(url,{waitUntil:'load',timeout:60000});
  await page.waitForFunction(()=>document.getElementById('enter')&&!document.getElementById('enter').disabled,{timeout:60000});
  await page.click('#enter');
  const start=Date.now();
  while(Date.now()-start<150000){
   const ok=await page.evaluate(()=>{
    const skip=document.getElementById('filmSkip'),film=document.getElementById('film');
    if(skip&&film&&!film.hidden&&!skip.disabled)skip.click();
    return typeof ready!=='undefined'&&ready&&typeof state!=='undefined'&&state==='garage';
   });
   if(ok)break;
   await sleep(1000);
  }
  await page.evaluate(()=>{garage();select(23,false);yaw=Math.PI/2;gyro=0;dirty=true;});
  await page.waitForFunction(()=>buffers[23]&&buffers[23].near&&pref.car===23,{timeout:60000});
  await sleep(2500);
  for(const [name,angle] of [['front',0],['rear',Math.PI],['side',Math.PI/2]]){
   await page.evaluate(a=>{yaw=a;gyro=0;dirty=true;garageRender();},angle);
   await sleep(2000);
   await page.evaluate(a=>{yaw=a;gyro=0;dirty=true;garageRender();},angle);
   const file='renders/ingame_'+name+'.png';
   await page.screenshot({path:path.join(ROOT,file)});
   result.screenshots.push(file);save();
  }
  result.state=await page.evaluate(()=>({
   state,car:pref.car,name:carlist[pref.car].full,near:!!buffers[23]?.near,far:!!buffers[23]?.far,
   nearVertices:buffers[23]?.near?.vertexCount,farVertices:buffers[23]?.far?.vertexCount,
   quality:pref.quality,filmHidden:document.getElementById('film').hidden,
   blockedWebSockets:window.__wsBlocked
  }));
  result.passed=result.errors.length===0&&result.state.car===23&&result.state.near&&result.state.state==='garage'&&result.screenshots.length===3;
 }catch(e){result.failure=String(e.stack||e);}
 finally{
  save();
  if(browser)await browser.close();
  server.close();
 }
 console.log(JSON.stringify(result,null,2));
 process.exit(result.passed?0:1);
})();
