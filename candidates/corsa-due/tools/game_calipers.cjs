// Isolated garage test of revised v1 on release 6f4e82f.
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
const save=()=>fs.writeFileSync(path.join(ROOT,'data/v1_garage_calipers.json'),JSON.stringify(result,null,2)+'\n');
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

  const data={},hashes={};
  for(const [lod,name] of [["near","car23.bin"],["far","far23.bin"]]){
   const b=fs.readFileSync(path.join(ROOT,"mesh/v1",name));
   data[lod]=b.toString("base64");
   hashes[lod]=crypto.createHash("sha256").update(b).digest("hex");
  }
  result.sha256=hashes;
  await page.evaluate(data=>{
   const loaded={};
   for(const lod of ["near","far"]){
    const raw=atob(data[lod]),arr=new Uint8Array(raw.length);
    for(let i=0;i<raw.length;i++)arr[i]=raw.charCodeAt(i);
    loaded[lod]=upload(arr.buffer,lod==="near");
   }
   buffers[23].near=loaded.near;buffers[23].far=loaded.far;
   const originalRender=renderCar,originalVehicle=vehicleMesh;
   window.caliperTest={lod:"near",spin:0,active:true,log:null};
   vehicleMesh=function(id,ai=false){
    const t=window.caliperTest;
    if(id!==23||!t.active)return originalVehicle(id,ai);
    const m=loaded[t.lod];
    m.halfWidth=loaded.near.halfWidth;
    return m;
   };
   renderCar=function(...args){
    const t=window.caliperTest;
    if(args[0]===23&&t.active){
     args[6]=t.spin;
     if(!args[10]){
      const project=p=>{
       const v=p.map(x=>x);
       const dot=a=>a[0]*v[0]+a[1]*v[1]+a[2]*v[2];
       const r=args[1],u=args[2],d=args[3],c=args[4],l=args[5];
       const ex=dot(r)+c[0],ey=dot(u)+c[1],ez=dot(d)+c[2];
       const x=(ex*l[0]+ez*l[2])/ez,y=(ey*l[1]+ez*l[3])/ez;
       const rect=screenEl.getBoundingClientRect();
       const vp=document.getElementById("app").getBoundingClientRect();
       return [rect.left+(x+1)*rect.width/2,rect.top+(1-y)*rect.height/2];
      };
      t.log={lod:t.lod,vertices:vehicleMesh(23).vertexCount,indices:vehicleMesh(23).count,
       spin:t.spin,paint:paint[23],camera:args.slice(1,6),
       wheels:{FL:project([.90265,-1.3,.348]),RL:project([.92075,1.29,.348])}};
     }
    }
    return originalRender(...args);
   };
  },data);

  const cases=[
   {name:"blue_spin0",paint:"#6badd3",spin:0},
   {name:"green_spin0",paint:"#3fae62",spin:0},
   {name:"blue_spin90",paint:"#6badd3",spin:Math.PI/2}
  ];
  for(const lod of ["near","far"])for(const c of cases){
   const info=await page.evaluate((lod,c)=>{
    Object.assign(window.caliperTest,{lod,spin:c.spin,log:null});
    paint[23]=c.paint;yaw=Math.PI/2;gyro=0;garageZoom=1.35;dirty=true;
    garageRender();
    return window.caliperTest.log;
   },lod,c);
   await sleep(350);
   const finalInfo=await page.evaluate(()=>{dirty=true;garageRender();return window.caliperTest.log;});
   if(!finalInfo)throw new Error("Garage did not render");
   const file="renders/v1_calipers_"+lod+"_"+c.name+".png";
   await page.screenshot({path:path.join(ROOT,file)});
   result.screenshots.push({file,...finalInfo});
   save();
  }
  result.state=await page.evaluate(()=>({state,car:pref.car,quality:pref.quality,blockedWebSockets:window.__wsBlocked}));
  result.passed=result.errors.length===0&&result.screenshots.length===6&&result.state.state==="garage";
 }catch(e){result.failure=String(e.stack||e);}
 finally{
  save();
  if(browser)await browser.close();
  server.close();
  fs.rmSync(GAME,{recursive:true,force:true});
 }
 console.log(JSON.stringify({passed:result.passed,failure:result.failure,errors:result.errors,screenshots:result.screenshots},null,2));
 process.exit(result.passed?0:1);
})();
