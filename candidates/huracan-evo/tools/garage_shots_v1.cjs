// Minimal isolated in-game garage check for Huracan EVO (car 13), baseline from main.
// Adapted from /workspace/tianshi/orbit-z/v9/tools/test_local_game.cjs (read-only reference).
// Serves the candidate checkout read-only on 127.0.0.1, blocks all non-local requests and non-local WebSockets
// (including wss://tianshi-race-service.qiwai.chatgpt.site/ws), selects car 13 and saves screenshots.
const fs = require('fs'), path = require('path'), http = require('http');
const puppeteer = require('/workspace/tianshi/tools/node_modules/puppeteer-core');
const SITE = process.argv[2] || '/workspace/tianshi/huracan-evo/repo';
const OUT = process.argv[3] || __dirname; fs.mkdirSync(OUT, {recursive: true});
const MIME = {'.html':'text/html; charset=utf-8','.js':'application/javascript; charset=utf-8','.css':'text/css','.webp':'image/webp','.png':'image/png','.bin':'application/octet-stream','.ttf':'font/ttf','.json':'application/json','.svg':'image/svg+xml','.m4a':'audio/mp4','.ogg':'audio/ogg','.mp4':'video/mp4'};

const V1_NEAR = path.join(SITE, 'candidates/huracan-evo/mesh/car13-near.bin');
const v1Buf = fs.readFileSync(V1_NEAR);
const origStart = fs.readFileSync(path.join(SITE, 'Start-13.bin'));
const origPkg = fs.readFileSync(path.join(SITE, 'packages.js'), 'utf8');
const origLen = 924998;
const delta = v1Buf.length - origLen;
const newStart = Buffer.concat([v1Buf, origStart.subarray(origLen)]);
const patchedPkg = origPkg.replace(/"([^"]+)":\["Start-13\.bin",(\d+),(\d+)\]/g, (full, key, offStr, lenStr) => {
  const off = parseInt(offStr, 10);
  if (key === 'media/car13.bin') return '"' + key + '":["Start-13.bin",0,' + v1Buf.length + ']';
  if (off > 0) return '"' + key + '":["Start-13.bin",' + (off + delta) + ',' + lenStr + ']';
  return full;
});

const server = http.createServer((req, res) => {
  const urlP = (req.url || '/').split('?')[0];
  if (urlP === '/Start-13.bin') { res.writeHead(200, {'Content-Type':'application/octet-stream','Content-Length':newStart.length}); res.end(newStart); return; }
  if (urlP === '/packages.js') { const b = Buffer.from(patchedPkg, 'utf8'); res.writeHead(200, {'Content-Type':'application/javascript; charset=utf-8','Content-Length':b.length}); res.end(b); return; }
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
  page.on('response', r => { const u = r.url(); if (/Start-13\.bin|Mesh-2\.bin/.test(u)) loaded[u.split('/').pop()] = r.status(); });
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
  const tip = await page.evaluate(() => document.getElementById('loadTip')?.textContent || '');
  log.push('loadTip: ' + tip.trim().slice(0, 80));
  await page.mouse.click(640, 700);
  await sleep(5000);
  await page.screenshot({path: path.join(OUT, 'ingame_after_enter.png')});
  const buttons = await page.evaluate(() => [...document.querySelectorAll('button')].map(b => (b.textContent || '').trim().replace(/\s+/g, ' ')).filter(Boolean).slice(0, 80));
  log.push('buttons: ' + JSON.stringify(buttons));
  // Try to select Huracan EVO by save state first (local only), then UI.
  let picked = await page.evaluate(() => {
    const btns = [...document.querySelectorAll('button')];
    const hit = btns.find(b => /HURAC/i.test(b.textContent || '') && (b.textContent || '').length < 60);
    if (hit) { hit.click(); return hit.textContent.trim(); }
    return null;
  });
  log.push('direct pick: ' + picked);
  if (!picked) {
    await page.evaluate(() => { try { const k = 'tianshi.v1'; const s = JSON.parse(localStorage.getItem(k) || '{}'); s.car = 13; localStorage.setItem(k, JSON.stringify(s)); } catch (e) {} });
    await page.reload({waitUntil: 'load'});
    await page.waitForFunction(() => document.getElementById('enter') && !document.getElementById('enter').disabled, {timeout: 90000});
    await page.click('#enter');
    await sleep(3000); await page.mouse.click(640, 700); await sleep(6000);
    const b2 = await page.evaluate(() => [...document.querySelectorAll('button')].map(b => (b.textContent || '').trim().replace(/\s+/g, ' ')).filter(Boolean).slice(0, 80));
    log.push('buttons after reload: ' + JSON.stringify(b2));
    picked = await page.evaluate(() => {
      const btns = [...document.querySelectorAll('button')];
      const hit = btns.find(b => /HURAC/i.test(b.textContent || '') && (b.textContent || '').length < 60);
      if (hit) { hit.click(); return hit.textContent.trim(); }
      return null;
    });
    log.push('pick after reload: ' + picked);
  }
  await sleep(8000);
  await page.screenshot({path: path.join(OUT, 'ingame_v1_garage_1.png')});
  // rotate by dragging on the car, saving frames to pick front / rear / side views
  for (let k = 1; k <= 8; k++) {
    await page.mouse.move(900, 380); await page.mouse.down();
    await page.mouse.move(780, 380, {steps: 12}); await page.mouse.up();
    await sleep(2500);
    await page.screenshot({path: path.join(OUT, `ingame_v1_rot${k}.png`)});
  }
  const label = await page.evaluate(() => (document.body.innerText || '').split('\n').filter(t => /HURAC|EVO/i.test(t)).slice(0, 5));
  log.push('labels: ' + JSON.stringify(label));
  const ws = await page.evaluate(() => window.__wsBlocked || []);
  const result = {url, picked, loaded, errors, blockedNonLocal: [...new Set(blocked)], wsBlocked: [...new Set(ws)], log};
  fs.writeFileSync(path.join(OUT, 'garage_v1_log.json'), JSON.stringify(result, null, 1));
  console.log(JSON.stringify(result, null, 1));
  await browser.close(); server.close();
})().catch(e => { console.error(e); server.close(); process.exit(1); });
