// Local isolated garage check for BMW M2 G87 v5.
// Copies the game site into v5/ingame/site, replaces media/car9.bin (ORBIT Z slot) locally only,
// blocks every non-local request and WebSocket, renders with swiftshader.
const fs = require('fs'), path = require('path'), http = require('http');
const puppeteer = require('/workspace/tianshi/tools/node_modules/puppeteer-core');
const SRC = '/workspace/tianshi/gh-main';
const SITE = '/workspace/tianshi/bmw-m2/v5/ingame/site';
const CAR = process.argv[2] || '/workspace/tianshi/bmw-m2/v5/out/BMW-M2-G87-near.bin';
const OUT = '/workspace/tianshi/bmw-m2/v5/ingame';

fs.rmSync(SITE, {recursive: true, force: true});
fs.mkdirSync(SITE, {recursive: true});
for (const e of fs.readdirSync(SRC)) {
  if (e === '.git') continue;
  const s = path.join(SRC, e), d = path.join(SITE, e);
  if (e === 'Start-09.bin' || e === 'packages.js') fs.copyFileSync(s, d);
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
const ent = manifest['media/car9.bin'];
if (!ent || ent[0] !== 'Start-09.bin' || ent[1] !== 0) throw new Error('unexpected car9 ' + JSON.stringify(ent));
const origLen = ent[2];
const bundle = fs.readFileSync(path.join(SITE, 'Start-09.bin'));
const car = fs.readFileSync(CAR);
const delta = car.length - origLen;
fs.writeFileSync(path.join(SITE, 'Start-09.bin'), Buffer.concat([car, bundle.subarray(origLen)]));
manifest['media/car9.bin'][2] = car.length;
let shifted = 0;
for (const [k, v] of Object.entries(manifest)) {
  if (k !== 'media/car9.bin' && v[0] === 'Start-09.bin' && v[1] >= origLen) { v[1] += delta; shifted++; }
}
pkg = pkg.slice(0, bs) + JSON.stringify(manifest) + pkg.slice(be + 1);
fs.writeFileSync(path.join(SITE, 'packages.js'), pkg);
console.log('patched car9', origLen, '->', car.length, 'shifted', shifted);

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
  page.on('response', r => { if (/Start-09\.bin/.test(r.url())) loaded['Start-09.bin'] = r.status(); });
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
    try { const h = new URL(u).hostname;
      if (h !== '127.0.0.1' && h !== 'localhost' && !u.startsWith('data:') && !u.startsWith('blob:')) { blocked.push(u.split('?')[0]); return req.abort(); }
    } catch {}
    req.continue();
  });
  const log = [];
  await page.goto(url, {waitUntil: 'load', timeout: 60000});
  await page.waitForFunction(() => document.getElementById('enter') && !document.getElementById('enter').disabled, {timeout: 90000});
  await page.click('#enter');
  await sleep(3000);
  await page.mouse.click(640, 700);
  await sleep(5000);
  const tab = await page.evaluate(() => {
    const b = [...document.querySelectorAll('button')].find(b => /06.10/.test(b.textContent || ''));
    if (b) { b.click(); return b.textContent.trim(); }
    return null;
  });
  log.push('tab ' + tab);
  await sleep(800);
  const pick = await page.evaluate(() => {
    const b = [...document.querySelectorAll('button')].find(b => /ORBIT\s*Z/i.test(b.textContent || '') && (b.textContent || '').length < 40);
    if (b) { b.click(); return b.textContent.trim(); }
    return null;
  });
  log.push('pick ' + pick);
  await sleep(9000);
  await page.screenshot({path: path.join(OUT, 'garage_front.png')});
  // drag to side
  await page.mouse.move(760, 400); await page.mouse.down(); await page.mouse.move(520, 400, {steps: 12}); await page.mouse.up();
  await sleep(2500);
  await page.screenshot({path: path.join(OUT, 'garage_side.png')});
  await page.mouse.move(760, 400); await page.mouse.down(); await page.mouse.move(480, 400, {steps: 12}); await page.mouse.up();
  await sleep(2500);
  await page.screenshot({path: path.join(OUT, 'garage_rear.png')});
  const label = await page.evaluate(() => (document.body.innerText || '').split('\n').map(s => s.trim()).filter(Boolean).slice(0, 25));
  const ws = await page.evaluate(() => window.__wsBlocked || []);
  const result = {url, pick, loaded, errors, blockedNonLocal: [...new Set(blocked)], wsBlocked: [...new Set(ws)], label, log};
  fs.writeFileSync(path.join(OUT, 'garage_result.json'), JSON.stringify(result, null, 1));
  console.log(JSON.stringify(result, null, 1));
  await browser.close(); server.close();
})().catch(e => { console.error(e); server.close(); process.exit(1); });
