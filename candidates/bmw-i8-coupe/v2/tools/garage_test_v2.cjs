// Local isolated garage test for BMW i8 Coupe (2014) v2 (near & far).
// Copies the static site into /tmp/i8-garage-site (ZERO repo edits), swaps Start-09.bin car9 slot locally only,
// blocks every non-local request and WebSocket (including wss://tianshi-race-service.qiwai.chatgpt.site/ws),
// renders with SwiftShader headless Chrome, captures front/side/rear (near) + same-angle front (far).
const fs = require('fs'), path = require('path'), http = require('http');
const puppeteer = require('/workspace/tianshi/tools/node_modules/puppeteer-core');

const REPO = process.argv[2] || '/workspace/tianshi/bmw-i8';
const V2   = process.argv[3] || path.join(REPO, 'candidates/bmw-i8-coupe/v2');
const OUT_IMG = path.join(V2, 'images');
const OUT_DATA = path.join(V2, 'data');
const SITE = '/tmp/i8-garage-site';

fs.mkdirSync(OUT_IMG, {recursive: true});
fs.mkdirSync(OUT_DATA, {recursive: true});

function prepSite(carBinPath) {
  fs.rmSync(SITE, {recursive: true, force: true});
  fs.mkdirSync(SITE, {recursive: true});
  for (const e of fs.readdirSync(REPO)) {
    if (e === '.git' || e === 'candidates' || e === 'handoff') continue;
    const s = path.join(REPO, e), d = path.join(SITE, e);
    if (e === 'Start-00.bin' || e === 'packages.js') fs.copyFileSync(s, d);
    else fs.symlinkSync(s, d);
  }
  let pkg = fs.readFileSync(path.join(SITE, 'packages.js'), 'utf8');
  const si = pkg.indexOf('const manifest={');
  const bs = pkg.indexOf('{', si);
  let depth = 0, be = -1;
  for (let i = bs; i < pkg.length; i++) {
    if (pkg[i] === '{') depth++;
    else if (pkg[i] === '}') { depth--; if (depth === 0) { be = i; break; } }
  }
  const manifest = JSON.parse(pkg.slice(bs, be + 1));
  const ent = manifest['media/car0.bin'];
  if (!ent || ent[0] !== 'Start-00.bin' || ent[1] !== 0) throw new Error('unexpected car0 ' + JSON.stringify(ent));
  const origLen = ent[2];
  const bundle = fs.readFileSync(path.join(SITE, 'Start-00.bin'));
  const car = fs.readFileSync(carBinPath);
  const delta = car.length - origLen;
  fs.writeFileSync(path.join(SITE, 'Start-00.bin'), Buffer.concat([car, bundle.subarray(origLen)]));
  manifest['media/car0.bin'][2] = car.length;
  for (const [k, v] of Object.entries(manifest)) {
    if (k !== 'media/car0.bin' && v[0] === 'Start-00.bin' && v[1] >= origLen) v[1] += delta;
  }
  pkg = pkg.slice(0, bs) + JSON.stringify(manifest) + pkg.slice(be + 1);
  fs.writeFileSync(path.join(SITE, 'packages.js'), pkg);
  return {origLen, newLen: car.length};
}

const MIME = {'.html':'text/html; charset=utf-8','.js':'application/javascript; charset=utf-8','.css':'text/css','.webp':'image/webp','.png':'image/png','.bin':'application/octet-stream','.ttf':'font/ttf','.json':'application/json','.svg':'image/svg+xml','.m4a':'audio/mp4','.ogg':'audio/ogg','.mp4':'video/mp4'};
const sleep = ms => new Promise(r => setTimeout(r, ms));

async function runGarage(lod, captureAllAngles) {
  const carPath = path.join(V2, 'out', 'BMW-i8-v2-' + lod + '.bin');
  const patchInfo = prepSite(carPath);
  const server = http.createServer((req, res) => {
    const rel = ((req.url || '/').split('?')[0] === '/') ? 'index.html' : decodeURIComponent(req.url.split('?')[0]).replace(/^\/+/, '');
    const full = path.join(SITE, rel);
    if (!full.startsWith(SITE) || !fs.existsSync(full) || fs.statSync(full).isDirectory()) { res.writeHead(404); res.end('Not found'); return; }
    res.writeHead(200, {'Content-Type': MIME[path.extname(full)] || 'application/octet-stream'});
    fs.createReadStream(full).pipe(res);
  });
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  const url = 'http://127.0.0.1:' + server.address().port + '/';
  const browser = await puppeteer.launch({
    executablePath: '/usr/bin/google-chrome', headless: 'new',
    args: ['--no-sandbox', '--disable-dev-shm-usage', '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist']
  });
  try {
    const page = await browser.newPage();
    await page.setViewport({width: 1280, height: 800});
    const errors = [], blocked = [], loaded = {};
    page.on('pageerror', e => errors.push('PAGEERROR: ' + e.message));
    page.on('console', m => { if (m.type() === 'error') errors.push('CONSOLE_ERR: ' + m.text()); });
    page.on('response', r => { if (/Start-00\.bin/.test(r.url())) loaded['Start-00.bin'] = r.status(); });
    await page.evaluateOnNewDocument(() => {
      window.__wsBlocked = [];
      const RealWS = window.WebSocket;
      function GuardedWS(u, p) {
        let local = false;
        try { const h = new URL(String(u), location.href).hostname; local = (h === '127.0.0.1' || h === 'localhost'); } catch {}
        if (!local) { window.__wsBlocked.push(String(u).split('?')[0]); throw new DOMException('Blocked', 'SecurityError'); }
        return p === undefined ? new RealWS(u) : new RealWS(u, p);
      }
      GuardedWS.prototype = RealWS.prototype;
      for (const k of ['CONNECTING','OPEN','CLOSING','CLOSED']) GuardedWS[k] = RealWS[k];
      window.WebSocket = GuardedWS;
    });
    await page.setRequestInterception(true);
    page.on('request', req => {
      const u = req.url();
      try {
        const h = new URL(u).hostname;
        if (h !== '127.0.0.1' && h !== 'localhost' && !u.startsWith('data:') && !u.startsWith('blob:')) {
          blocked.push(u.split('?')[0]); return req.abort();
        }
      } catch {}
      req.continue();
    });
    await page.goto(url, {waitUntil: 'load', timeout: 60000});
    await page.waitForFunction(() => document.getElementById('enter') && !document.getElementById('enter').disabled, {timeout: 90000});
    await page.click('#enter');
    await sleep(3000);
    await page.mouse.click(640, 700);
    await sleep(4500);
    const pick = 'car0 (isolated local swap -> BMW-i8-v2-' + lod + '.bin)';
    await sleep(6000);
    const shots = [];
    const fpath = path.join(OUT_IMG, 'garage_' + lod + '_front.png');
    await page.screenshot({path: fpath});
    shots.push(path.basename(fpath));
    if (captureAllAngles) {
      await page.mouse.move(760, 400); await page.mouse.down(); await page.mouse.move(520, 400, {steps: 12}); await page.mouse.up();
      await sleep(2200);
      const spath = path.join(OUT_IMG, 'garage_' + lod + '_side.png');
      await page.screenshot({path: spath});
      shots.push(path.basename(spath));
      await page.mouse.move(760, 400); await page.mouse.down(); await page.mouse.move(480, 400, {steps: 12}); await page.mouse.up();
      await sleep(2200);
      const rpath = path.join(OUT_IMG, 'garage_' + lod + '_rear.png');
      await page.screenshot({path: rpath});
      shots.push(path.basename(rpath));
    }
    const ws = await page.evaluate(() => window.__wsBlocked || []);
    return {lod, patchInfo, pick, loaded, errors, blockedNonLocal: [...new Set(blocked)], wsBlocked: [...new Set(ws)], shots};
  } finally {
    await browser.close();
    server.close();
    fs.rmSync(SITE, {recursive: true, force: true});
  }
}

(async () => {
  const nearRes = await runGarage('near', true);
  const farRes  = await runGarage('far', false);
  const out = {near: nearRes, far: farRes, totalErrors: nearRes.errors.length + farRes.errors.length};
  fs.writeFileSync(path.join(OUT_DATA, 'garage_result.json'), JSON.stringify(out, null, 1) + '\n');
  console.log('[garage_test_v2] near errors:', nearRes.errors.length, 'far errors:', farRes.errors.length, 'shots:', nearRes.shots.concat(farRes.shots));
  if (out.totalErrors > 0) console.error('ERRORS:', nearRes.errors, farRes.errors);
})().catch(e => { console.error(e); process.exit(1); });
