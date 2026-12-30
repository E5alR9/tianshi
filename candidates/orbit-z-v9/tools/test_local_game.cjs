
const fs = require("fs");
const path = require("path");
const http = require("http");
const puppeteer = require("/workspace/tianshi/tools/node_modules/puppeteer-core");

const SRC_SITE = "/workspace/tianshi/gh-main";
const LOCAL_SITE = "/workspace/tianshi/orbit-z/v9/local-site";
const NEW_CAR9 = "/workspace/tianshi/orbit-z/v9/car9_v9_near.bin";
const OUT_SHOT = "/workspace/tianshi/orbit-z/v9/ingame_orbitz_garage.png";

// 1. Prepare local-site with symlinks + patched Start-09.bin & packages.js
fs.rmSync(LOCAL_SITE, { recursive: true, force: true });
fs.mkdirSync(LOCAL_SITE, { recursive: true });
for (const entry of fs.readdirSync(SRC_SITE)) {
  if (entry === ".git") continue;
  const s = path.join(SRC_SITE, entry);
  const d = path.join(LOCAL_SITE, entry);
  if (entry === "Start-09.bin" || entry === "packages.js") {
    fs.copyFileSync(s, d);
  } else {
    fs.symlinkSync(s, d);
  }
}

// 2. Patch Start-09.bin & packages.js for media/car9.bin
let pkgTxt = fs.readFileSync(path.join(LOCAL_SITE, "packages.js"), "utf8");
const startIdx = pkgTxt.indexOf("const manifest={");
if (startIdx < 0) throw new Error("manifest not found");
const braceStart = pkgTxt.indexOf("{", startIdx);
let depth = 0, braceEnd = -1;
for (let i = braceStart; i < pkgTxt.length; i++) {
  if (pkgTxt[i] === "{") depth++;
  else if (pkgTxt[i] === "}") { depth--; if (depth === 0) { braceEnd = i; break; } }
}
const manifestRaw = pkgTxt.slice(braceStart, braceEnd + 1);
const manifest = JSON.parse(manifestRaw);
const car9Entry = manifest["media/car9.bin"];
console.log("Original manifest[media/car9.bin]:", car9Entry);
if (!car9Entry || car9Entry[0] !== "Start-09.bin" || car9Entry[1] !== 0) {
  throw new Error("Unexpected car9.bin manifest entry: " + JSON.stringify(car9Entry));
}
const origLen = car9Entry[2];
const origBundle = fs.readFileSync(path.join(LOCAL_SITE, "Start-09.bin"));
const newCar9Buf = fs.readFileSync(NEW_CAR9);
const delta = newCar9Buf.length - origLen;
const newBundle = Buffer.concat([newCar9Buf, origBundle.subarray(origLen)]);
fs.writeFileSync(path.join(LOCAL_SITE, "Start-09.bin"), newBundle);

// Update manifest entry for car9.bin AND shift all subsequent entries in Start-09.bin!
manifest["media/car9.bin"][2] = newCar9Buf.length;
let shifted = 0;
for (const [k, v] of Object.entries(manifest)) {
  if (k !== "media/car9.bin" && v[0] === "Start-09.bin" && v[1] >= origLen) {
    v[1] += delta;
    shifted++;
  }
}
console.log("Patched Start-09.bin: origCar9=", origLen, "newCar9=", newCar9Buf.length, "delta=", delta, "shiftedEntries=", shifted);
pkgTxt = pkgTxt.slice(0, braceStart) + JSON.stringify(manifest) + pkgTxt.slice(braceEnd + 1);
fs.writeFileSync(path.join(LOCAL_SITE, "packages.js"), pkgTxt);

// 3. Local static HTTP server on 127.0.0.1:0
const MIME = {
  ".html": "text/html; charset=utf-8", ".js": "application/javascript; charset=utf-8",
  ".css": "text/css", ".webp": "image/webp", ".png": "image/png",
  ".bin": "application/octet-stream", ".ttf": "font/ttf", ".json": "application/json",
};
const server = http.createServer((req, res) => {
  const urlPath = (req.url || "/").split("?")[0];
  const rel = urlPath === "/" ? "index.html" : urlPath.replace(/^\/+/, "");
  const full = path.join(LOCAL_SITE, rel);
  if (!full.startsWith(LOCAL_SITE) || !fs.existsSync(full) || fs.statSync(full).isDirectory()) {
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

  const browser = await puppeteer.launch({
    executablePath: "/usr/bin/google-chrome",
    headless: "new",
    args: ["--no-sandbox", "--disable-dev-shm-usage"]
  });
  const page = await browser.newPage();
  await page.setViewport({ width: 1280, height: 800 });

  const errors = [];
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
  await page.setRequestInterception(true);
  page.on("request", req => {
    const u = req.url();
    try {
      const h = new URL(u).hostname;
      if (h !== "127.0.0.1" && h !== "localhost" && !u.startsWith("data:") && !u.startsWith("blob:")) {
        return req.abort();
      }
    } catch {}
    req.continue();
  });

  await page.goto(url, { waitUntil: "load", timeout: 60000 });
  await page.waitForFunction(() => document.getElementById("enter") && !document.getElementById("enter").disabled, { timeout: 60000 });
  await page.click("#enter");
  await page.waitForFunction(() => /略過/.test(document.getElementById("loadTip")?.textContent || ""), { timeout: 180000, polling: 200 });
  await page.mouse.click(640, 700);
  await new Promise(r => setTimeout(r, 4000));

  let start09Loaded = false;
  page.on("response", res => {
    if (res.url().includes("Start-09.bin")) start09Loaded = { status: res.status(), bytes: res.headers()["content-length"] };
  });

  // Click tab "06–10" first
  const tabInfo = await page.evaluate(() => {
    const btns = [...document.querySelectorAll("button")];
    const tab = btns.find(b => /06.10/.test(b.textContent || ""));
    if (tab) { tab.click(); return tab.textContent.trim(); }
    return null;
  });
  console.log("Clicked tab:", tabInfo);
  await new Promise(r => setTimeout(r, 800));

  // Click the exact ORBIT Z button/card
  const pickInfo = await page.evaluate(() => {
    const btns = [...document.querySelectorAll("button")];
    const hit = btns.find(b => /^ORBIT\s*Z$/i.test((b.textContent || "").trim()) || (b.textContent || "").trim() === "ORBIT Z");
    if (hit) { hit.click(); return { clicked: true, text: hit.textContent.trim() }; }
    const anyHit = btns.find(b => /ORBIT\s*Z/i.test(b.textContent || "") && (b.textContent || "").length < 30);
    if (anyHit) { anyHit.click(); return { clicked: true, text: anyHit.textContent.trim() }; }
    return { clicked: false, sample: btns.map(b => b.textContent.trim()).filter(Boolean).slice(0, 20) };
  });
  console.log("Pick ORBIT Z:", pickInfo);

  // Wait for Start-09.bin near mesh to load and render
  await new Promise(r => setTimeout(r, 10000));
  console.log("Start-09.bin loaded:", start09Loaded);
  await page.screenshot({ path: OUT_SHOT });

  // Also drag-rotate to rear 3/4 view in garage!
  await page.mouse.move(760, 400);
  await page.mouse.down();
  await page.mouse.move(360, 400, { steps: 15 });
  await page.mouse.up();
  await new Promise(r => setTimeout(r, 3000));
  await page.screenshot({ path: "/workspace/tianshi/orbit-z/v9/ingame_orbitz_garage_rear.png" });
  console.log("Saved screenshot:", OUT_SHOT);
  console.log("Errors count:", errors.length, errors.slice(0, 5));

  await browser.close();
  server.close();
})().catch(e => { console.error(e); server.close(); process.exit(1); });
