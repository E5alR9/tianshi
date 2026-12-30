// Isolated local garage before/after & caliper verification for KAIRO S6 TA v4-lamps-seams.
const fs = require('fs'), path = require('path'), http = require('http'), crypto = require('crypto');
const ROOT = path.resolve(__dirname, '..'), REPO = path.resolve(ROOT, '../..');
const SHOTS = path.join(REPO, 'audit', 'v4_shots');
fs.mkdirSync(SHOTS, { recursive: true });
const puppeteer = require(process.env.PUPPETEER_CORE || '/workspace/tianshi/tools/node_modules/puppeteer-core');
const MIME = { '.html':'text/html; charset=utf-8','.js':'application/javascript','.css':'text/css','.webp':'image/webp','.png':'image/png','.svg':'image/svg+xml','.json':'application/json','.ttf':'font/ttf','.ogg':'audio/ogg','.m4a':'audio/mp4','.mp4':'video/mp4' };
const sleep = ms => new Promise(r => setTimeout(r, ms));

const server = http.createServer((req, res) => {
  let u;
  try { u = decodeURIComponent(new URL(req.url, 'http://127.0.0.1').pathname); } catch { res.writeHead(400); res.end(); return; }
  if (u === '/favicon.ico') { res.writeHead(204); res.end(); return; }
  const rel = u === '/' ? 'index.html' : u.replace(/^\/+/, '');
  const full = path.resolve(REPO, rel);
  if (!full.startsWith(REPO + path.sep) || rel.split('/').includes('.git')) { res.writeHead(403); res.end(); return; }
  fs.stat(full, (err, st) => {
    if (err || !st.isFile()) { res.writeHead(404); res.end(); return; }
    res.writeHead(200, { 'Content-Type': MIME[path.extname(full)] || 'application/octet-stream', 'Content-Length': st.size });
    fs.createReadStream(full).pipe(res);
  });
});

(async () => {
  let browser;
  const log = { errors: [], warnings: [], blocked: [], websockets: [], httpErrors: [], screenshots: [], pass: false };
  try {
    await new Promise(r => server.listen(0, '127.0.0.1', r));
    const port = server.address().port;
    browser = await puppeteer.launch({
      executablePath: process.env.CHROME || '/usr/bin/google-chrome', headless: true,
      args: ['--no-sandbox','--disable-dev-shm-usage','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader',
        '--disable-background-networking','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1',
        '--proxy-server=http://127.0.0.1:9','--proxy-bypass-list=127.0.0.1;localhost','--renderer-process-limit=2']
    });
    const page = await browser.newPage();
    await page.setViewport({ width: 1100, height: 760, deviceScaleFactor: 1 });
    page.on('pageerror', e => log.errors.push('PAGEERROR: ' + e.message));
    page.on('console', m => {
      if (m.type() === 'error') log.errors.push('CONSOLE: ' + m.text());
      else if (['warn', 'warning'].includes(m.type()) && log.warnings.length < 30) log.warnings.push(m.text().slice(0, 300));
    });
    page.on('response', r => {
      const u = r.url().replace('http://127.0.0.1:' + port, '');
      if (r.status() >= 400) log.httpErrors.push({ url: u, status: r.status() });
    });
    const cdp = await page.createCDPSession();
    await cdp.send('Network.enable');
    cdp.on('Network.webSocketCreated', e => log.websockets.push(e.url));
    await page.evaluateOnNewDocument(() => {
      window.__qa = { blocked: [] };
      const RealWS = window.WebSocket;
      function Guard(u) {
        window.__qa.blocked.push(String(u).split('?')[0]);
        throw new DOMException('Blocked by isolated KAIRO S6 TA v3 test', 'SecurityError');
      }
      Guard.prototype = RealWS.prototype;
      for (const k of ['CONNECTING', 'OPEN', 'CLOSING', 'CLOSED']) Guard[k] = RealWS[k];
      window.WebSocket = Guard;
    });
    await page.setRequestInterception(true);
    page.on('request', req => {
      const u = req.url();
      let local = u.startsWith('data:') || u.startsWith('blob:');
      try { const x = new URL(u); local = local || (x.hostname === '127.0.0.1' && Number(x.port) === port); } catch {}
      if (local) req.continue(); else { log.blocked.push(u.split('?')[0]); req.abort(); }
    });

    await page.goto('http://127.0.0.1:' + port + '/', { waitUntil: 'load', timeout: 60000 });
    await page.waitForFunction(() => document.getElementById('enter') && !document.getElementById('enter').disabled, { timeout: 60000 });
    await page.click('#enter');
    await page.waitForFunction(() => { const b = document.getElementById('filmSkip'); if (b && !b.hidden) { b.click(); return true; } return false; }, { timeout: 10000, polling: 250 }).catch(() => null);
    await page.waitForFunction(() => typeof ready !== 'undefined' && ready, { timeout: 45000, polling: 250 });
    await page.evaluate(() => { select(20, false); });
    await page.waitForFunction(() => typeof buffers !== 'undefined' && buffers[20] && buffers[20].near && buffers[20].far, { timeout: 45000, polling: 250 });
    await page.evaluate(() => { const b = document.getElementById('filmSkip'); if (b && !b.hidden) b.click(); });
    await page.waitForFunction(() => {
      const f = document.getElementById('film');
      return !f || f.hidden || getComputedStyle(f).display === 'none' || getComputedStyle(f).visibility === 'hidden';
    }, { timeout: 20000, polling: 250 });
    await sleep(1000);

    const nearBuf = fs.readFileSync(path.join(ROOT, 'v4-lamps-seams', 'car20.bin'));
    const farBuf  = fs.readFileSync(path.join(ROOT, 'v4-lamps-seams', 'far20.bin'));
    const origNearBuf = fs.readFileSync(path.join(REPO, 'audit', 'baseline_0cea55e', 'near.bin'));
    const origFarBuf  = fs.readFileSync(path.join(REPO, 'audit', 'baseline_0cea55e', 'far.bin'));
    const sha256 = b => crypto.createHash('sha256').update(b).digest('hex');
    log.loadedSha256 = {
      baseline_0cea55e_near: sha256(origNearBuf),
      baseline_0cea55e_far:  sha256(origFarBuf),
      candidate_v4_near:     sha256(nearBuf),
      candidate_v4_far:      sha256(farBuf),
    };
    const v1NearB64 = nearBuf.toString('base64');
    const v1FarB64  = farBuf.toString('base64');
    const oNearB64  = origNearBuf.toString('base64');
    const oFarB64   = origFarBuf.toString('base64');

    const loadedCounts = await page.evaluate((nb64, fb64, onb64, ofb64) => {
      function toBuf(b64) {
        const s = atob(b64), a = new Uint8Array(s.length);
        for (let i = 0; i < s.length; i++) a[i] = s.charCodeAt(i);
        return a.buffer;
      }
      window.__meshes = {
        orig_near: upload(toBuf(onb64), true),
        orig_far:  upload(toBuf(ofb64), false),
        v4_near:   upload(toBuf(nb64), true),
        v4_far:    upload(toBuf(fb64), false),
      };
      window.__meshes.orig_far.halfWidth = window.__meshes.orig_near.halfWidth;
      window.__meshes.v4_far.halfWidth   = window.__meshes.v4_near.halfWidth;
      window.__testCfg = { key: 'v4_near', spin: 0 };
      const origVehicle = vehicleMesh, origRender = renderCar;
      vehicleMesh = function(id, ai = false) {
        if (id === 20) return window.__meshes[window.__testCfg.key];
        return origVehicle(id, ai);
      };
      renderCar = function(...args) {
        if (args[0] === 20) args[6] = window.__testCfg.spin;
        return origRender(...args);
      };
      return {
        v4_near: { verts: window.__meshes.v4_near.vertexCount, idx: window.__meshes.v4_near.count },
        v4_far:  { verts: window.__meshes.v4_far.vertexCount,  idx: window.__meshes.v4_far.count },
      };
    }, v1NearB64, v1FarB64, oNearB64, oFarB64);
    log.loadedCounts = loadedCounts;

    // Capture exact same-camera same-light shots for before/after comparison + caliper test
    const shots = [
      { name: 'orig_near_front', key: 'orig_near', yaw: 0.65, zoom: 1.0, paint: '#39d7aa', spin: 0 },
      { name: 'v4_near_front',   key: 'v4_near',   yaw: 0.65, zoom: 1.0, paint: '#39d7aa', spin: 0 },
      { name: 'orig_near_side',  key: 'orig_near', yaw: Math.PI / 2, zoom: 1.15, paint: '#39d7aa', spin: 0 },
      { name: 'v4_near_side',    key: 'v4_near',   yaw: Math.PI / 2, zoom: 1.15, paint: '#39d7aa', spin: 0 },
      { name: 'orig_near_rear',  key: 'orig_near', yaw: 2.50, zoom: 1.0, paint: '#39d7aa', spin: 0 },
      { name: 'v4_near_rear',    key: 'v4_near',   yaw: 2.50, zoom: 1.0, paint: '#39d7aa', spin: 0 },
      { name: 'orig_far_front',  key: 'orig_far',  yaw: 0.65, zoom: 1.0, paint: '#39d7aa', spin: 0 },
      { name: 'v4_far_front',    key: 'v4_far',    yaw: 0.65, zoom: 1.0, paint: '#39d7aa', spin: 0 },
      { name: 'orig_far_side',   key: 'orig_far',  yaw: Math.PI / 2, zoom: 1.15, paint: '#39d7aa', spin: 0 },
      { name: 'v4_far_side',     key: 'v4_far',    yaw: Math.PI / 2, zoom: 1.15, paint: '#39d7aa', spin: 0 },
      { name: 'v4_near_blue_spin90', key: 'v4_near', yaw: Math.PI / 2, zoom: 1.35, paint: '#3050e0', spin: Math.PI / 2 },
      { name: 'v4_far_blue_spin90',  key: 'v4_far',  yaw: Math.PI / 2, zoom: 1.35, paint: '#3050e0', spin: Math.PI / 2 },
    ];

    const resume = process.argv.includes('--resume');
    for (const s of shots) {
      const outPath = path.join(SHOTS, s.name + '.png');
      if (resume && fs.existsSync(outPath)) { log.screenshots.push({ ...s, file: outPath, reused: true }); continue; }
      await page.evaluate(s => {
        window.__testCfg = { key: s.key, spin: s.spin };
        paint[20] = s.paint;
        yaw = s.yaw; gyro = 0; garageZoom = s.zoom; dirty = true;
        if (typeof garageRender === 'function') garageRender();
      }, s);
      await sleep(350);
      await page.screenshot({ path: outPath });
      log.screenshots.push({ ...s, file: outPath });
    }

    log.blockSelfTest = await page.evaluate(() => {
      try { new WebSocket('wss://tianshi-race-service.qiwai.chatgpt.site/ws'); return false; }
      catch (e) { return e.name === 'SecurityError'; }
    });
    log.pass = log.errors.length === 0 && log.httpErrors.length === 0 && log.screenshots.length === shots.length && log.blockSelfTest === true;
  } catch (e) {
    log.errors.push('TEST: ' + String(e.stack || e));
  } finally {
    fs.writeFileSync(path.join(ROOT, 'v4-lamps-seams', 'v4_game_test.json'), JSON.stringify(log, null, 2) + '\n');
    console.log(JSON.stringify({ pass: log.pass, errors: log.errors, httpErrors: log.httpErrors, loadedCounts: log.loadedCounts, count: log.screenshots.length }, null, 2));
    if (browser) await browser.close();
    server.close();
  }
  process.exit(log.pass ? 0 : 1);
})();
