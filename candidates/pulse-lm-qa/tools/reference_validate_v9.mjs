import fs from "node:fs";

const [origPath, candPath] = process.argv.slice(2);
function parse(path) {
  const b = fs.readFileSync(path);
  const n = b.readUInt32LE(0), count = b.readUInt32LE(4);
  const ax = [b.readFloatLE(8), b.readFloatLE(12), b.readFloatLE(16)];
  const wide = b.length === 20 + n * 12 + count * 4;
  if (!wide && b.length !== 20 + n * 12 + count * 2) throw new Error("Bad size: " + path);
  const v = [];
  for (let i = 0; i < n; i++) {
    const o = 20 + i * 12;
    v.push({
      p: [b.readInt16LE(o) / 10000, b.readInt16LE(o + 2) / 10000, b.readInt16LE(o + 4) / 10000],
      n: [b.readInt8(o + 6) / 127, b.readInt8(o + 7) / 127, b.readInt8(o + 8) / 127],
      m: b[o + 9], g: b[o + 10], b11: b[o + 11],
      raw: b.subarray(o, o + 12)
    });
  }
  const idx = new Uint32Array(count);
  const io = 20 + n * 12;
  for (let i = 0; i < count; i++) idx[i] = wide ? b.readUInt32LE(io + i * 4) : b.readUInt16LE(io + i * 2);
  return { n, count, tris: count / 3, ax, wide, bytes: b.length, v, idx };
}

const O = parse(origPath), C = parse(candPath);
function bbox(M) {
  const lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9];
  for (const x of M.v) for (let k = 0; k < 3; k++) { lo[k] = Math.min(lo[k], x.p[k]); hi[k] = Math.max(hi[k], x.p[k]); }
  return { lo: lo.map(x => +x.toFixed(4)), hi: hi.map(x => +x.toFixed(4)), size: hi.map((h, k) => +(h - lo[k]).toFixed(4)) };
}
function wheels(M) {
  const res = {};
  for (const g of [1, 2, 3, 4]) {
    const t = M.v.filter(v => v.g === g && v.m === 10);
    const ys = t.map(v => v.p[1]), zs = t.map(v => v.p[2]);
    const cy = (Math.min(...ys) + Math.max(...ys)) / 2, cz = (Math.min(...zs) + Math.max(...zs)) / 2;
    let rmax = 0; for (const v of t) rmax = Math.max(rmax, Math.hypot(v.p[1] - cy, v.p[2] - cz));
    const all = M.v.filter(v => v.g === g);
    res[g] = { cy: +cy.toFixed(4), cz: +cz.toFixed(4), rmax: +rmax.toFixed(4), xlo: +Math.min(...all.map(v => v.p[0])).toFixed(4), xhi: +Math.max(...all.map(v => v.p[0])).toFixed(4), n: all.length };
  }
  return res;
}
function plateSet(M) {
  return M.v.filter(x => x.m === 28).map(x => x.raw.toString("hex")).sort();
}
const origMats = new Set(O.v.map(x => x.m));
const candMats = new Set(C.v.map(x => x.m));
const unknownMats = [...candMats].filter(m => !origMats.has(m));

// Check NaNs, zero normals, degenerate triangles
let zeroNormals = 0, degenTris = 0, badIdx = 0;
for (const x of C.v) {
  const nl = Math.hypot(x.n[0], x.n[1], x.n[2]);
  if (!Number.isFinite(nl) || nl < 0.5) zeroNormals++;
}
for (let i = 0; i < C.count; i += 3) {
  const a = C.idx[i], b = C.idx[i + 1], c = C.idx[i + 2];
  if (a >= C.n || b >= C.n || c >= C.n) { badIdx++; continue; }
  if (a === b || b === c || a === c) { degenTris++; continue; }
  const pa = C.v[a].p, pb = C.v[b].p, pc = C.v[c].p;
  const ab = [pb[0]-pa[0], pb[1]-pa[1], pb[2]-pa[2]], ac = [pc[0]-pa[0], pc[1]-pa[1], pc[2]-pa[2]];
  const cx = ab[1]*ac[2]-ab[2]*ac[1], cy = ab[2]*ac[0]-ab[0]*ac[2], cz = ab[0]*ac[1]-ab[1]*ac[0];
  if (Math.hypot(cx, cy, cz) < 1e-10) degenTris++;
}

const bbO = bbox(O), bbC = bbox(C);
const sizeDeltaPct = bbO.size.map((s, k) => +((Math.abs(bbC.size[k] - s) / s) * 100).toFixed(3));
const wO = wheels(O), wC = wheels(C);
const pO = plateSet(O), pC = plateSet(C);

const out = {
  orig: { verts: O.n, tris: O.tris, wide: O.wide, bytes: O.bytes },
  cand: { verts: C.n, tris: C.tris, wide: C.wide, bytes: C.bytes },
  headerAxEqual: JSON.stringify(O.ax) === JSON.stringify(C.ax),
  bboxOrig: bbO,
  bboxCand: bbC,
  bboxSizeDeltaPct: sizeDeltaPct,
  wheelsIdentical: JSON.stringify(wO) === JSON.stringify(wC),
  plate28Identical: JSON.stringify(pO) === JSON.stringify(pC) && pO.length > 0,
  unknownMats,
  zeroNormals,
  degenTris,
  badIdx,
  pass: JSON.stringify(O.ax) === JSON.stringify(C.ax)
    && sizeDeltaPct.every(p => p <= 0.6)
    && JSON.stringify(wO) === JSON.stringify(wC)
    && JSON.stringify(pO) === JSON.stringify(pC)
    && unknownMats.length === 0
    && zeroNormals === 0
    && badIdx === 0
};
console.log(JSON.stringify(out, null, 2));
