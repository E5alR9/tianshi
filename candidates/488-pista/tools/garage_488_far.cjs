// Isolated in-game FAR LOD verification for Ferrari 488 Pista (car 17).
// Copies Mesh-3.bin, packages.js, and engine.js into /tmp (NEVER modifies repo!),
// packs & injects candidate far17.bin into temp Mesh-3.bin (updating manifest & meshRecords),
// forces FAR LOD rendering for car 17 in temp engine.js, blocks all external requests and
// non-local WebSockets (including wss://tianshi-race-service.qiwai.chatgpt.site/ws),
// checks 0 load/console/page errors, and captures front, rear, side, and 3/4 Far LOD screenshots.
// Usage: node garage_488_far.cjs <far17.bin> <out_dir> <repo_dir>
const fs = require('fs'), path = require('path'), http = require('http');
const puppeteer = require('/workspace/tianshi/tools/node_modules/puppeteer-core');

const FAR = process.argv[2];
const OUT = process.argv[3];
const SRC = process.argv[4];
if (!FAR || !OUT || !SRC) { console.error('usage: node garage_488_far.cjs <far17.bin> <out_dir> <repo_dir>'); process.exit(2); }
fs.mkdirSync(OUT, {recursive: true});
const SITE = path.join('/tmp', 'tianshi_488_far_isolated_' + process.pid);
fs.rmSync(SITE, {recursive: true, force: true});
fs.mkdirSync(SITE, {recursive: true});

for (const e of fs.readdirSync(SRC)) {
  if (e === '.git' || e === 'candidates') continue;
  const s = path.join(SRC, e), d = path.join(SITE, e);
  if (e === 'Mesh-3.bin' || e === 'packages.js' || e === 'engine.js') fs.copyFileSync(s, d);
  else fs.symlinkSync(s, d);
}

function packMesh(raw) {
  const size = raw.length;
  const view = new DataView(raw.buffer, raw.byteOffset, raw.byteLength);
  const n = view.getUint32(0, true), indices = view.getUint32(4, true);
  const indexStride = (size - 20 - 12 * n) / indices;
  if (indexStride !== 2 && indexStride !== 4) throw new Error('bad indexStride ' + indexStride);
  const lanes = new Uint8Array(size);
  lanes.set(raw.subarray(0, 20), 0);
  let dst = 20;
  for (const [start, count, stride] of [[20, n, 12], [20 + 12 * n, indices, indexStride]]) {
    for (let lane = 0; lane < stride; lane++) {
      let prev = 0;
      for (let j = start + lane; j < start + count * stride; j += stride) {
        const cur = raw[j];
        lanes[dst++] = (cur - prev) & 255;
        if (stride !== 12) prev = cur;
      }
    }
  }
  let hash = 2166136261;
  for (let j = 0; j < size; j++) hash = Math.imul(hash ^ raw[j], 16777619);
  const checksum = hash >>> 0;
  // Valid literal-only LZ4 block
  const extra = size - 15;
  const q = Math.floor(extra / 255), r = extra % 255;
  const block = Buffer.alloc(1 + q + 1 + size);
  block[0] = 0xF0;
  block.fill(0xFF, 1, 1 + q);
  block[1 + q] = r;
  Buffer.from(lanes).copy(block, 2 + q);
  return {block, size, checksum};
}

function replaceJsonConst(src, prefix, mutator) {
  const si = src.indexOf(prefix);
  if (si < 0) throw new Error('missing ' + prefix);
  const bs = src.indexOf('{', si);
  let depth = 0, be = -1;
  for (let i = bs; i < src.length; i++) {
    if (src[i] === '{') depth++;
    else if (src[i] === '}') { depth--; if (depth === 0) { be = i; break; } }
  }
  const obj = JSON.parse(src.slice(bs, be + 1));
  mutator(obj);
  return src.slice(0, bs) + JSON.stringify(obj) + src.slice(be + 1);
}

const rawFar = fs.readFileSync(FAR);
const packed = packMesh(rawFar);
const bundle = fs.readFileSync(path.join(SITE, 'Mesh-3.bin'));
let pkg = fs.readFileSync(path.join(SITE, 'packages.js'), 'utf8');

let oldOff = 0, oldLen = 0;
pkg = replaceJsonConst(pkg, 'const manifest={', manifest => {
  const ent = manifest['media/far17.bin'];
  if (!ent || ent[0] !== 'Mesh-3.bin') throw new Error('unexpected far17 manifest ' + JSON.stringify(ent));
  oldOff = ent[1]; oldLen = ent[2];
  const delta = packed.block.length - oldLen;
  manifest['media/far17.bin'][2] = packed.block.length;
  for (const [k, v] of Object.entries(manifest)) {
    if (k !== 'media/far17.bin' && v[0] === 'Mesh-3.bin' && v[1] > oldOff) v[1] += delta;
  }
});
pkg = replaceJsonConst(pkg, 'const meshRecords={', recs => {
  recs['media/far17.bin'] = [packed.size, packed.checksum];
});
fs.writeFileSync(path.join(SITE, 'Mesh-3.bin'), Buffer.concat([bundle.subarray(0, oldOff), packed.block, bundle.subarray(oldOff + oldLen)]));
fs.writeFileSync(path.join(SITE, 'packages.js'), pkg);

// Patch temp engine.js ONLY: force car 17 to render entry.far (and skip wantNear(17))
let eng = fs.readFileSync(path.join(SITE, 'engine.js'), 'utf8');
const targetLine = "const distant=ai&&center[2]>(light?15:qualityProfile().lod)&&(!extModel||projected<180);";
if (!eng.includes(targetLine)) throw new Error('engine.js distant line not found');
eng = eng.replace(targetLine, "const distant=(id===17)?true:(ai&&center[2]>(light?15:qualityProfile().lod)&&(!extModel||projected<180));window.__car17FarRendered=(window.__car17FarRendered||0)+(id===17?1:0);");
fs.writeFileSync(path.join(SITE, 'engine.js'), eng);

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
  page.on('response', r => { if (/Mesh-3\.bin|Start-17\.bin/.test(r.url())) loaded[path.basename(r.url().split('?')[0])] = r.status(); });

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

  const picked = await page.evaluate(() => {
    const btn = document.querySelector('button[data-car="17"]');
    if (btn) { btn.click(); return btn.textContent.trim(); }
    const hit = [...document.querySelectorAll('button')].find(b => /488|PISTA/i.test(b.textContent || '') && (b.textContent || '').length < 60);
    if (hit) { hit.click(); return hit.textContent.trim(); }
    return 'localStorage-17';
  });
  await sleep(8000);

  await page.screenshot({path: path.join(OUT, 'far_34.png')});
  const names = ['far_rot1_front34', 'far_rot2_rear34', 'far_rot3_rear', 'far_rot4_sideL', 'far_rot5_front', 'far_rot6_sideR'];
  for (let k = 0; k < names.length; k++) {
    await page.mouse.move(880, 400); await page.mouse.down();
    await page.mouse.move(720, 400, {steps: 14}); await page.mouse.up();
    await sleep(2500);
    await page.screenshot({path: path.join(OUT, names[k] + '.png')});
  }

  const ws = await page.evaluate(() => window.__wsBlocked || []);
  const farFrames = await page.evaluate(() => window.__car17FarRendered || 0);
  const labels = await page.evaluate(() => (document.body.innerText || '').split('\n').filter(t => /488|PISTA|FERRARI/i.test(t)).slice(0, 6));
  const result = {picked, forcedFarLod: true, farFramesRendered: farFrames, packedFarBytes: packed.block.length, rawFarBytes: packed.size, farFnv1a: packed.checksum, loaded, errors, blockedNonLocal: [...new Set(blocked)], wsBlocked: [...new Set(ws)], labels};
  fs.writeFileSync(path.join(OUT, 'far_garage_result.json'), JSON.stringify(result, null, 2));
  console.log(JSON.stringify(result, null, 2));

  await browser.close();
  server.close();
  fs.rmSync(SITE, {recursive: true, force: true});
  if (errors.length > 0 || farFrames === 0) process.exit(1);
})();
