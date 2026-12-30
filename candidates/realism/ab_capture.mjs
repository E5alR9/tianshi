import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const puppeteer = require("/workspace/tianshi/tools/node_modules/puppeteer-core");

const REPO_DIR = path.resolve(process.cwd());
const OUT_DIR = path.join(REPO_DIR, "candidates/realism/renders");
fs.mkdirSync(OUT_DIR, { recursive: true });

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".js": "application/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".frag": "text/plain; charset=utf-8",
  ".vert": "text/plain; charset=utf-8",
  ".bin": "application/octet-stream",
  ".webp": "image/webp",
  ".png": "image/png",
  ".ogg": "audio/ogg",
  ".ttf": "font/ttf",
  ".txt": "text/plain; charset=utf-8",
  ".json": "application/json",
};

let activeVariant = "A";
let fragServed = "";

const server = http.createServer((req, res) => {
  const urlPath = decodeURIComponent((req.url || "/").split("?")[0]);
  let rel = urlPath === "/" ? "index.html" : urlPath.replace(/^\/+/, "");
  if (rel === "coach.frag" && activeVariant === "B") {
    rel = "candidates/realism/coach.frag";
  }
  if (urlPath.endsWith("coach.frag")) fragServed = rel;
  const full = path.join(REPO_DIR, rel);
  if (!full.startsWith(REPO_DIR) || !fs.existsSync(full) || fs.statSync(full).isDirectory()) {
    res.writeHead(404);
    res.end("Not found");
    return;
  }
  const ext = path.extname(full).toLowerCase();
  res.writeHead(200, { "Content-Type": MIME[ext] || "application/octet-stream", "Cache-Control": "no-store" });
  fs.createReadStream(full).pipe(res);
});

await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
const port = server.address().port;
const baseUrl = `http://127.0.0.1:${port}/`;

const browser = await puppeteer.launch({
  executablePath: "/usr/bin/google-chrome",
  headless: "new",
  args: [
    "--no-sandbox",
    "--disable-setuid-sandbox",
    "--disable-dev-shm-usage",
    "--use-gl=angle",
    "--use-angle=swiftshader",
    "--enable-unsafe-swiftshader",
    "--ignore-gpu-blocklist",
    "--window-size=1280,720",
  ],
});

async function clickByText(page, targets, maxTries = 25) {
  for (let i = 0; i < maxTries; i++) {
    const clicked = await page.evaluate((list) => {
      const btns = Array.from(document.querySelectorAll("button, .btn, [role='button']"));
      for (const b of btns) {
        const t = (b.textContent || "").trim();
        if (b.offsetParent !== null && !b.disabled && list.some((k) => t.includes(k))) {
          b.click();
          return t;
        }
      }
      return null;
    }, targets);
    if (clicked) return clicked;
    await new Promise((r) => setTimeout(r, 400));
  }
  return null;
}

async function captureVariant(variant, quality) {
  activeVariant = variant;
  fragServed = "";
  const page = await browser.newPage();
  await page.setViewport({ width: 1280, height: 720, deviceScaleFactor: 1 });
  const errors = [];
  page.on("pageerror", (e) => errors.push("pageerror: " + e.message));
  page.on("console", (msg) => {
    if (msg.type() === "error" || msg.type() === "warning") {
      const t = msg.text();
      if (msg.type() === "error" || t.includes("shader") || t.includes("WebGL") || t.includes("fallback")) {
        errors.push(msg.type() + ": " + t);
      }
    }
  });

  await page.setRequestInterception(true);
  page.on("request", (req) => {
    const u = req.url();
    if (u.startsWith(baseUrl) || u.startsWith("data:") || u.startsWith("blob:")) {
      req.continue();
    } else {
      req.abort();
    }
  });

  await page.evaluateOnNewDocument((q) => {
    try {
      localStorage.setItem("tianshi.v1", JSON.stringify({ car: 9, track: 0, quality: q, sound: false, auto: true, plate: "ORBIT-Z" }));
    } catch {}
    const OrigWS = window.WebSocket;
    window.WebSocket = function(url, ...args) {
      if (String(url).includes("tianshi-race-service")) {
        throw new Error("Blocked multiplayer WS in local A/B test");
      }
      return new OrigWS(url, ...args);
    };
  }, quality);

  await page.goto(baseUrl, { waitUntil: "domcontentloaded", timeout: 30000 });

  // Step 1: click "進入遊戲"
  const c1 = await clickByText(page, ["進入遊戲", "進入", "PLAY"], 20);
  console.log(`[${variant}] Step 1 clicked:`, c1);

  // Step 2: click "略過影片" once intro shows
  await new Promise((r) => setTimeout(r, 1000));
  const c2 = await clickByText(page, ["略過影片", "車庫已準備完成", "進入車庫"], 25);
  console.log(`[${variant}] Step 2 clicked:`, c2);

  // Step 3: wait for ready === true and garage UI visible
  for (let i = 0; i < 40; i++) {
    const rdy = await page.evaluate(() => ({
      ready: typeof ready !== "undefined" ? ready : false,
      car: typeof pref !== "undefined" ? pref.car : -1,
      introHidden: !document.querySelector("#intro") || document.querySelector("#intro").hidden || getComputedStyle(document.querySelector("#intro")).display === "none",
    }));
    if (rdy.ready) break;
    await new Promise((r) => setTimeout(r, 500));
  }
  // Extra settle time for car 9 mesh & garage cubemap on swiftshader
  await new Promise((r) => setTimeout(r, 4500));

  async function snap(name, yawVal, zoomVal) {
    await page.evaluate((y, z) => {
      if (typeof yaw !== "undefined") yaw = y;
      if (typeof garageZoom !== "undefined") garageZoom = z;
      if (typeof garageAnim !== "undefined") garageAnim = 0;
      if (typeof dirty !== "undefined") dirty = true;
    }, yawVal, zoomVal);
    await new Promise((r) => setTimeout(r, 1800));
    const out = path.join(OUT_DIR, `orbitz_q${quality}_${name}_${variant}.png`);
    await page.screenshot({ path: out });
  }

  await snap("front34", 0.611, 1.0);
  await snap("rear34", 2.48, 1.0);
  await snap("closeup", 0.78, 1.38);

  const state = await page.evaluate(() => ({
    car: typeof pref !== "undefined" ? pref.car : -1,
    quality: typeof pref !== "undefined" ? pref.quality : -1,
    ready: typeof ready !== "undefined" ? ready : null,
  }));
  await page.close();
  console.log(`Captured ${variant} q${quality} (frag=${fragServed}):`, JSON.stringify(state), "errors:", errors.length, errors.slice(0, 4));
}

try {
  await captureVariant("A", 1);
  await captureVariant("B", 1);
} finally {
  await browser.close();
  server.close();
}
