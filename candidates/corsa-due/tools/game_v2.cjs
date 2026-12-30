// Isolated garage comparison of v1 and v2 on release 6f4e82f.
// Extracts the release into a temporary directory; does not change the working branch.
const fs=require('fs'),path=require('path'),http=require('http'),os=require('os'),crypto=require('crypto');
const {execFileSync,spawnSync}=require('child_process');
const ROOT=path.resolve(__dirname,'..'),REPO=path.resolve(ROOT,'../..');
const puppeteer=require(process.env.PUPPETEER_PATH||'/workspace/tianshi/tools/node_modules/puppeteer-core');
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
let browser;
const result={passed:false,car:23,errors:[],blocked:[],responses:[],screenshots:[],httpErrors:[]};
const RELEASE='6f4e82f';
result.release=execFileSync('git',['-C',REPO,'rev-parse',RELEASE+'^{commit}'],{encoding:'utf8'}).trim();
const GAME=fs.mkdtempSync(path.join(os.tmpdir(),'corsa-release-'));
const unpacked=spawnSync('bash',['-c','git -C "$1" archive "$2" | tar -x -C "$3"','extract',REPO,result.release,GAME],{encoding:'utf8'});
if(unpacked.status!==0)throw new Error('Cannot extract release: '+unpacked.stderr);
if(process.env.REFLECT_OFF==='1'){
 const frag=path.join(GAME,'coach.frag');
 let src=fs.readFileSync(frag,'utf8');
 const needle=' return max(c+sourceEmission,vec3(0.));';
 if(!src.includes(needle)) throw new Error('studioFinish return not found');
 src=src.replace(needle,' if(m==2.) c=base*(.22+.18*max(n.z,0.));\n'+needle);
 fs.writeFileSync(frag,src);
 result.reflectionsOff=true;
}
const save=()=>fs.writeFileSync(path.join(ROOT,process.env.REFLECT_OFF==='1'?'data/v2_garage_noreflect.json':'data/v2_garage.json'),JSON.stringify(result,null,2)+'\n');
// 3. Local static HTTP server on 127.0.0.1:0
const MIME = {
  ".html": "text/html; charset=utf-8", ".js": "application/javascript; charset=utf-8",
  ".css": "text/css", ".webp": "image/webp", ".png": "image/png",
  ".bin": "application/octet-stream", ".mp4":"video/mp4", ".svg":"image/svg+xml", ".ogg":"audio/ogg", ".ttf": "font/ttf", ".json": "application/json",
};
const server = http.createServer((req, res) => {
  const urlPath = (req.url || "/").split("?")[0];
  const rel = urlPath === "/" ? "index.html" : urlPath.replace(/^\/+/, "");
  const full = path.join(GAME, rel);
  if (!full.startsWith(GAME) || !fs.existsSync(full) || fs.statSync(full).isDirectory()) {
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
  browser=await puppeteer.launch({
   executablePath:process.env.CHROME_PATH||"/usr/bin/google-chrome",
   headless:true,
   args:["--no-sandbox","--disable-dev-shm-usage","--disable-background-networking","--proxy-server=http://127.0.0.1:9","--proxy-bypass-list=127.0.0.1;localhost","--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1, EXCLUDE localhost"]
  });
  const page=await browser.newPage();
  await page.setViewport({width:1280,height:800,deviceScaleFactor:1});
  page.on("pageerror",e=>result.errors.push("PAGEERROR: "+e.message));
  page.on("console",msg=>{if(msg.type()==="error")result.errors.push("CONSOLE_ERR: "+msg.text());});
  await page.evaluateOnNewDocument(()=>{
   window.__wsBlocked=[];
   const RealWS=window.WebSocket;
   function GuardedWS(u,p){
    const h=new URL(String(u),location.href).hostname;
    if(h!=="127.0.0.1"&&h!=="localhost"){window.__wsBlocked.push(String(u).split("?")[0]);throw new DOMException("Blocked", "SecurityError");}
    return arguments.length>1?new RealWS(u,p):new RealWS(u);
   }
   GuardedWS.prototype=RealWS.prototype;
   for(const k of ["CONNECTING","OPEN","CLOSING","CLOSED"])GuardedWS[k]=RealWS[k];
   window.WebSocket=GuardedWS;
  });
  await page.emulateMediaFeatures([{name:"prefers-reduced-motion",value:"reduce"}]);
  const cdp=await page.target().createCDPSession();
  await cdp.send("Network.enable");
  await cdp.send("Network.setBlockedURLs",{urls:["wss://tianshi-race-service.qiwai.chatgpt.site/*"]});
  await cdp.send("Network.setBypassServiceWorker",{bypass:true});
  await page.setRequestInterception(true);
  page.on("request",req=>{
   const u=new URL(req.url());
   if(u.protocol==="data:"||u.protocol==="blob:"||u.hostname==="127.0.0.1"||u.hostname==="localhost")return req.continue();
   result.blocked.push(u.href.split("?")[0]);return req.abort();
  });
  page.on("response",r=>{if(r.status()>=400)result.httpErrors.push({path:new URL(r.url()).pathname,status:r.status()});});
  await page.goto(url,{waitUntil:"load",timeout:60000});
  await page.waitForFunction(()=>document.getElementById("enter")&&!document.getElementById("enter").disabled,{timeout:60000});
  await page.click("#enter");
  const start=Date.now();
  while(Date.now()-start<150000){
   const ok=await page.evaluate(()=>{
    const skip=document.getElementById("filmSkip"),film=document.getElementById("film");
    if(skip&&film&&!film.hidden&&!skip.disabled)skip.click();
    return typeof ready!=="undefined"&&ready&&typeof state!=="undefined"&&state==="garage";
   });
   if(ok)break;
   await sleep(1000);
  }
  await page.evaluate(()=>{garage();select(23,false);yaw=Math.PI/2;gyro=0;dirty=true;});
  await page.waitForFunction(()=>buffers[23]&&buffers[23].near&&buffers[23].far&&pref.car===23,{timeout:60000});
  await sleep(1500);

  const versions={};
  for(const ver of ["v1","v2"]){
   versions[ver]={};
   for(const [lod,name] of [["near","car23.bin"],["far","far23.bin"]]){
    const b=fs.readFileSync(path.join(ROOT,"mesh",ver,name));
    versions[ver][lod]={b64:b.toString("base64"),sha256:crypto.createHash("sha256").update(b).digest("hex"),bytes:b.length};
   }
  }
  result.sha256={v1:{near:versions.v1.near.sha256,far:versions.v1.far.sha256},v2:{near:versions.v2.near.sha256,far:versions.v2.far.sha256}};
  await page.evaluate(versions=>{
   const decode=b64=>{const raw=atob(b64),arr=new Uint8Array(raw.length);for(let i=0;i<raw.length;i++)arr[i]=raw.charCodeAt(i);return arr.buffer;};
   const loaded={};
   for(const ver of ["v1","v2"]){
    loaded[ver]={near:upload(decode(versions[ver].near.b64),true),far:upload(decode(versions[ver].far.b64),false)};
   }
   const originalRender=renderCar, originalVehicle=vehicleMesh;
   window.v2test={ver:"v1",lod:"near",log:null};
   vehicleMesh=function(id,ai=false){
    const t=window.v2test;
    if(id!==23) return originalVehicle(id,ai);
    const m=loaded[t.ver][t.lod];
    m.halfWidth=loaded[t.ver].near.halfWidth;
    return m;
   };
   renderCar=function(...args){
    const t=window.v2test;
    if(args[0]===23){
     t.log={ver:t.ver,lod:t.lod,vertices:vehicleMesh(23).vertexCount,indices:vehicleMesh(23).count,camera:args.slice(1,6)};
    }
    return originalRender(...args);
   };
  },versions);

  const shots=[
   {area:"hood",yaw:0.35,pitch:0,zoom:2.4},
   {area:"windscreen",yaw:0.15,pitch:0,zoom:2.2},
   {area:"arch",yaw:Math.PI/2,pitch:0,zoom:2.6}
  ];
  for(const lod of ["near","far"]) for(const ver of ["v1","v2"]) for(const shot of shots){
   const info=await page.evaluate((lod,ver,shot)=>{
    Object.assign(window.v2test,{lod,ver,log:null});
    yaw=shot.yaw; gyro=shot.pitch; garageZoom=shot.zoom; dirty=true;
    garageRender();
    return window.v2test.log;
   },lod,ver,shot);
   await new Promise(r=>setTimeout(r,400));
   const finalInfo=await page.evaluate(()=>{dirty=true;garageRender();return window.v2test.log;});
   if(!finalInfo) throw new Error("Garage did not render");
   const file="renders/v2_"+shot.area+"_"+lod+"_"+ver+".png";
   await page.screenshot({path:path.join(ROOT,file)});
   result.screenshots.push({file,area:shot.area,...finalInfo});
   save();
  }
  result.state=await page.evaluate(()=>({state,car:pref.car,quality:pref.quality,blockedWebSockets:window.__wsBlocked}));
  result.passed=result.errors.length===0&&result.screenshots.length===12&&result.state.state==="garage";
 }catch(e){result.failure=String(e.stack||e);}
 finally{
  save();
  if(browser)await browser.close();
  server.close();
  fs.rmSync(GAME,{recursive:true,force:true});
 }
 console.log(JSON.stringify({passed:result.passed,failure:result.failure,errors:result.errors,screenshots:result.screenshots.map(s=>({file:s.file,lod:s.lod,ver:s.ver,vertices:s.vertices,indices:s.indices}))},null,2));
 process.exit(result.passed?0:1);
})();
