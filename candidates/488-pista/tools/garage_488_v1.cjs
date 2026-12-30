// Isolated in-game garage verification for Ferrari 488 Pista (car 17).
// Copies Start-17.bin and packages.js into a temporary directory under OUT/site (NEVER modifies repo!),
// patches ONLY media/car17.bin (and optionally media/far17.bin), blocks all external requests and
// non-local WebSockets (including wss://tianshi-race-service.qiwai.chatgpt.site/ws),
// selects car 17 (488 Pista), checks 0 load/console/page errors, and captures front/rear/side/3-4 shots.
// Usage: node garage_488_v1.cjs <near.bin> <out_dir> <repo_dir>
const fs = require('fs'), path = require('path'), http = require('http');
const puppeteer = require('/workspace/tianshi/tools/node_modules/puppeteer-core');

const CAR = process.argv[2];
const OUT = process.argv[3];
const SRC = process.argv[4];
if (!CAR || !OUT || !SRC) { console.error('usage: node garage_488_v1.cjs <near.bin> <out_dir> <repo_dir>'); process.exit(2); }
fs.mkdirSync(OUT, {recursive: true});
const SITE = path.join('/tmp', 'tianshi_488_isolated_' + process.pid);
fs.rmSync(SITE, {recursive: true, force: true});
fs.mkdirSync(SITE, {recursive: true});

for (const e of fs.readdirSync(SRC)) {
  if (e === '.git' || e === 'candidates') continue;
  const s = path.join(SRC, e), d = path.join(SITE, e);
  if (e === 'Start-17.bin' || e === 'packages.js') fs.copyFileSync(s, d);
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
const ent = manifest['media/car17.bin'];
if (!ent || ent[0] !== 'Start-17.bin' || ent[1] !== 0) throw new Error('unexpected car17 ' + JSON.stringify(ent));
const origLen = ent[2];
const bundle = fs.readFileSync(path.join(SITE, 'Start-17.bin'));
const car = fs.readFileSync(CAR);
const delta = car.length - origLen;
fs.writeFileSync(path.join(SITE, 'Start-17.bin'), Buffer.concat([car, bundle.subarray(origLen)]));
manifest['media/car17.bin'][2] = car.length;
for (const [k, v] of Object.entries(manifest)) {
  if (k !== 'media/car17.bin' && v[0] === 'Start-17.bin' && v[1] >= origLen) v[1] += delta;
}
pkg = pkg.slice(0, bs) + JSON.stringify(manifest) + pkg.slice(be + 1);
fs.writeFileSync(path.join(SITE, 'packages.js'), pkg);

const MIME = {'.html':'text/html; charset=utf-8','.js':'application/javascript; charset=utf-8','.css':'text/css','.webp':'image/webp','.png':'image/png','.bin':'application/octet-stream','.ttf':'font/ttf','.json':'application/json','.svg':'image/svg+xml','.m4a':'audio/mp4','.ogg':'audio/ogg','.mp4':'video/mp4'};
const server = http.createServer((req, res) => {
  const rel = ((req.url || '/').split('?')[0] === '/') ? 'index.html' : decodeURIComponent(req.url.split('?')[0]).replace(/^\/+/, '');
  const full = path.join(SITE, rel);
  if (!full.startsWith(SITE) || !fs.existsSync(full) || fs.statSync(full).isDirectory()) { res.writeHead(404); res.end('Not found'); return; }
  res.writeHead(200, {'Content-Type': MIME[path.extname(full)] || 'application/octet-stream'});
  fs.createReadStream(full).pipe(res);
});
const sleep = ms => new Promise(r => setTimeout(r, ms));

(async () => {
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  const url = `http://127.0.0.1:${server.address().port}/`;
  const browser = await puppeteer.launch({executablePath: '/usr/bin/google-chrome', headless: 'new',
    args: ['--no-sandbox', '--disable-dev-shm-usage', '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist']});
  const page = await browser.newPage();
  await page.setViewport({width: 1280, height: 800});
  const errors = [], blocked = [], loaded = {};
  page.on('pageerror', e => errors.push('PAGEERROR: ' + e.message));
  page.on('console', m => { if (m.type() === 'error') errors.push('CONSOLE_ERR: ' + m.text()); });
  page.on('response', r => { if (/Start-17\.bin/.test(r.url())) loaded['Start-17.bin'] = r.status(); });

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
    try {
      const k = 'tianshi.v1';
      const s = JSON.parse(localStorage.getItem(k) || '{}');
      s.car = 17;
      localStorage.setItem(k, JSON.stringify(s));
    } catch {}
  });

  await page.setRequestInterception(true);
  page.on('request', req => {
    const u = req.url();
    try { const h = new URL(u).hostname;
      if (h !== '127.0.0.1' && h !== 'localhost' && !u.startsWith('data:') && !u.startsWith('blob:')) {
        blocked.push(u.split('?')[0]); return req.abort();
      }
    } catch {}
    req.continue();
  });

  await page.goto(url, {waitUntil: 'load', timeout: 60000});
  await page.waitForFunction(() => document.getElementById('enter') && !document.getElementById('enter').disabled, {timeout: 90000});
  await page.click('#enter');
  await sleep(4000);
  await page.mouse.click(640, 700);
  await sleep(7000);

  // Ensure car 17 (488 PISTA) is selected
  const picked = await page.evaluate(() => {
    const btn = document.querySelector('button[data-car="17"]');
    if (btn) { btn.click(); return btn.textContent.trim(); }
    const btns = [...document.querySelectorAll('button')];
    const hit = btns.find(b => /488|PISTA/i.test(b.textContent || '') && (b.textContent || '').length < 60);
    if (hit) { hit.click(); return hit.textContent.trim(); }
    return 'localStorage-17';
  });
  await sleep(8000);

  // Shot 1: default 3/4 view
  await page.screenshot({path: path.join(OUT, 'ingame_34.png')});

  // Rotate around car in 6 steps to capture front, side, rear cleanly
  for (let k = 1; k <= 6; k++) {
    await page.mouse.move(880, 400); await page.mouse.down();
    await page.mouse.move(720, 400, {steps: 14}); await page.mouse.up();
    await sleep(2500);
    await page.screenshot({path: path.join(OUT, `ingame_rot${k}.png`)});
  }

  const ws = await page.evaluate(() => window.__wsBlocked || []);
  const labels = await page.evaluate(() => (document.body.innerText || '').split('\n').filter(t => /488|PISTA|FERRARI/i.test(t)).slice(0, 6));
  const result = {picked, loaded, errors, blockedNonLocal: [...new Set(blocked)], wsBlocked: [...new Set(ws)], labels};
  fs.writeFileSync(path.join(OUT, 'garage_result.json'), JSON.stringify(result, null, 2));
  console.log(JSON.stringify(result, null, 2));

  await browser.close();
  server.close();
  fs.rmSync(SITE, {recursive: true, force: true});
  if (errors.length > 0) process.exit(1);
})();
