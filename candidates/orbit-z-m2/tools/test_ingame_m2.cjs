#!/usr/bin/env node
const fs = require("fs");
const path = require("path");
const http = require("http");
const puppeteer = require("/workspace/tianshi/tools/node_modules/puppeteer-core");

const SRC_SITE = "/workspace/tianshi/gh-main";
const NEW_CAR9 = process.argv[2] || "/workspace/tianshi/orbit-z/wt-v10/candidates/orbit-z-m2/car9_m2_near.bin";
const NEW_FAR9 = process.argv[3] || "/workspace/tianshi/orbit-z/wt-v10/candidates/orbit-z-m2/far9_m2_far.bin";
const OUT_DIR  = process.argv[4] || "/workspace/tianshi/orbit-z/wt-v10/candidates/orbit-z-m2/ingame";
fs.mkdirSync(OUT_DIR, { recursive: true });

const MIME = {
  ".html": "text/html; charset=utf-8", ".js": "application/javascript; charset=utf-8",
  ".css": "text/css", ".webp": "image/webp", ".png": "image/png",
  ".bin": "application/octet-stream", ".ttf": "font/ttf", ".json": "application/json",
};

async function runPass(mode, nearBinPath, farBinPath) {
  const LOCAL_SITE = "/tmp/orbitz_m2_local_site_" + mode;
  fs.rmSync(LOCAL_SITE, { recursive: true, force: true });
  fs.mkdirSync(LOCAL_SITE, { recursive: true });
  for (const entry of fs.readdirSync(SRC_SITE)) {
    if (entry === ".git") continue;
    const s = path.join(SRC_SITE, entry), d = path.join(LOCAL_SITE, entry);
    if (entry === "Start-09.bin" || entry === "Mesh-1.bin" || entry === "packages.js") fs.copyFileSync(s, d);
    else fs.symlinkSync(s, d);
  }

  let pkgTxt = fs.readFileSync(path.join(LOCAL_SITE, "packages.js"), "utf8");
  const startIdx = pkgTxt.indexOf("const manifest={");
  const braceStart = pkgTxt.indexOf("{", startIdx);
  let depth = 0, braceEnd = -1;
  for (let i = braceStart; i < pkgTxt.length; i++) {
    if (pkgTxt[i] === "{") depth++;
    else if (pkgTxt[i] === "}") { depth--; if (depth === 0) { braceEnd = i; break; } }
  }
  const manifest = JSON.parse(pkgTxt.slice(braceStart, braceEnd + 1));
  function patchPack(key, newFilePath) {
    const [packName, off, origLen] = manifest[key];
    const packPath = path.join(LOCAL_SITE, packName);
    const origBundle = fs.readFileSync(packPath);
    const newBuf = fs.readFileSync(newFilePath);
    const delta = newBuf.length - origLen;
    fs.writeFileSync(packPath, Buffer.concat([origBundle.subarray(0, off), newBuf, origBundle.subarray(off + origLen)]));
    manifest[key][2] = newBuf.length;
    for (const [k, v] of Object.entries(manifest)) {
      if (k !== key && v[0] === packName && v[1] >= off + origLen) v[1] += delta;
    }
  }
  patchPack("media/car9.bin", mode === "far" ? farBinPath : nearBinPath);
  patchPack("media/far9.bin", farBinPath);
  pkgTxt = pkgTxt.slice(0, braceStart) + JSON.stringify(manifest) + pkgTxt.slice(braceEnd + 1);
  const mrIdx = pkgTxt.indexOf("const meshRecords={");
  if (mrIdx >= 0) {
    const mrStart = pkgTxt.indexOf("{", mrIdx);
    let d2 = 0, mrEnd = -1;
    for (let i = mrStart; i < pkgTxt.length; i++) {
      if (pkgTxt[i] === "{") d2++;
      else if (pkgTxt[i] === "}") { d2--; if (d2 === 0) { mrEnd = i; break; } }
    }
    const mr = JSON.parse(pkgTxt.slice(mrStart, mrEnd + 1));
    delete mr["media/car9.bin"];
    delete mr["media/far9.bin"];
    pkgTxt = pkgTxt.slice(0, mrStart) + JSON.stringify(mr) + pkgTxt.slice(mrEnd + 1);
  }
  fs.writeFileSync(path.join(LOCAL_SITE, "packages.js"), pkgTxt);

  const server = http.createServer((req, res) => {
    const rel = ((req.url || "/").split("?")[0] === "/") ? "index.html" : (req.url || "/").split("?")[0].replace(/^\/+/, "");
    const full = path.join(LOCAL_SITE, rel);
    if (!full.startsWith(LOCAL_SITE) || !fs.existsSync(full) || fs.statSync(full).isDirectory()) { res.writeHead(404); res.end(); return; }
    res.writeHead(200, { "Content-Type": MIME[path.extname(full)] || "application/octet-stream" });
    fs.createReadStream(full).pipe(res);
  });
  await new Promise(r => server.listen(0, "127.0.0.1", r));
  const url = `http://127.0.0.1:${server.address().port}/`;

  const browser = await puppeteer.launch({
    executablePath: "/usr/bin/google-chrome",
    headless: "new",
    args: [
      "--no-sandbox", "--disable-dev-shm-usage",
      "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--enable-webgl", "--ignore-gpu-blocklist"
    ]
  });
  const page = await browser.newPage();
  await page.setViewport({ width: 1280, height: 800 });

  const errors = [], warns = [];
  const blockedUrls = [];
  page.on("pageerror", e => errors.push("PAGEERROR: " + e.message));
  page.on("console", msg => {
    if (msg.type() === "error") errors.push("CONSOLE_ERR: " + msg.text());
    else if (msg.type() === "warning") warns.push(msg.text());
  });

  await page.evaluateOnNewDocument(() => {
    window.__wsBlocked = [];
    const RealWS = window.WebSocket;
    function GuardedWS(u, p) {
      let local = false;
      try { const h = new URL(String(u), location.href).hostname; local = (h === "127.0.0.1" || h === "localhost"); } catch {}
      if (!local) { window.__wsBlocked.push(String(u).split("?")[0]); throw new DOMException("Blocked external WS", "SecurityError"); }
      return p === undefined ? new RealWS(u) : new RealWS(u, p);
    }
    GuardedWS.prototype = RealWS.prototype;
    for (const k of ["CONNECTING","OPEN","CLOSING","CLOSED"]) GuardedWS[k] = RealWS[k];
    window.WebSocket = GuardedWS;
  });
  await page.setRequestInterception(true);
  page.on("request", req => {
    const u = req.url();
    try {
      const h = new URL(u).hostname;
      if (h !== "127.0.0.1" && h !== "localhost" && !u.startsWith("data:") && !u.startsWith("blob:")) {
        blockedUrls.push(u); return req.abort();
      }
    } catch {}
    req.continue();
  });

  let start09Loaded = null, mesh1Loaded = null;
  page.on("response", res => {
    if (res.url().includes("Start-09.bin")) start09Loaded = { status: res.status() };
    if (res.url().includes("Mesh-1.bin")) mesh1Loaded = { status: res.status() };
  });

  await page.goto(url, { waitUntil: "load", timeout: 60000 });
  await page.waitForFunction(() => document.getElementById("enter") && !document.getElementById("enter").disabled, { timeout: 60000 });
  await page.click("#enter");
  await page.waitForFunction(() => /略過/.test(document.getElementById("loadTip")?.textContent || ""), { timeout: 180000, polling: 200 });
  await page.mouse.click(640, 700);
  // Wait up to 60s for WebGL 3D initGL to finish (#turnArea loses .fixed)
  await page.waitForFunction(() => {
    const ta = document.getElementById("turnArea");
    return ta && !ta.classList.contains("fixed");
  }, { timeout: 60000, polling: 300 }).catch(() => {});
  await new Promise(r => setTimeout(r, 1500));

  await page.evaluate(() => {
    const tab = [...document.querySelectorAll("button")].find(b => /06.10/.test(b.textContent || ""));
    if (tab) tab.click();
  });
  await new Promise(r => setTimeout(r, 800));
  await page.evaluate(() => {
    const hit = [...document.querySelectorAll("button")].find(b => /^ORBIT\s*Z$/i.test((b.textContent || "").trim()));
    if (hit) hit.click();
  });
  await new Promise(r => setTimeout(r, 8000));

  const webglReady = await page.evaluate(() => {
    const ta = document.getElementById("turnArea");
    return ta ? !ta.classList.contains("fixed") : false;
  });
  // 1. Front 3/4 view
  const shotFront = path.join(OUT_DIR, `ingame_${mode}_front.png`);
  await page.screenshot({ path: shotFront });

  // 2. Side view (drag right +105px from front 3/4 -> true side profile)
  await page.mouse.move(640, 380);
  await page.mouse.down();
  await page.mouse.move(745, 380, { steps: 12 });
  await page.mouse.up();
  await new Promise(r => setTimeout(r, 2500));
  const shotSide = path.join(OUT_DIR, `ingame_${mode}_side.png`);
  await page.screenshot({ path: shotSide });

  // 3. Rear 3/4 view (drag right another +135px -> rear 3/4)
  await page.mouse.move(640, 380);
  await page.mouse.down();
  await page.mouse.move(775, 380, { steps: 14 });
  await page.mouse.up();
  await new Promise(r => setTimeout(r, 2500));
  const shotRear = path.join(OUT_DIR, `ingame_${mode}_rear.png`);
  await page.screenshot({ path: shotRear });

  const wsBlocked = await page.evaluate(() => window.__wsBlocked || []);
  await browser.close();
  server.close();
  fs.rmSync(LOCAL_SITE, { recursive: true, force: true });

  return {
    mode, webglReady, start09Loaded, mesh1Loaded, wsBlocked,
    blockedHttpCount: blockedUrls.length,
    consoleErrors: errors, consoleWarns: warns.slice(0, 10),
    screenshots: { front: shotFront, side: shotSide, rear: shotRear },
    pass: errors.length === 0 && webglReady && !!start09Loaded && !!mesh1Loaded,
  };
}

(async () => {
  const nearRep = await runPass("near", NEW_CAR9, NEW_FAR9);
  const farRep  = await runPass("far",  NEW_CAR9, NEW_FAR9);
  const full = { near: nearRep, far: farRep, allPass: nearRep.pass && farRep.pass };
  fs.writeFileSync(path.join(OUT_DIR, "ingame_report.json"), JSON.stringify(full, null, 2));
  console.log("INGAME FULL REPORT:", JSON.stringify(full, null, 2));
  if (!full.allPass) process.exit(1);
})().catch(e => { console.error(e); process.exit(1); });
