// ORBIT Z m2 verification (ACCEPTANCE item 2 + role 12 + GPT 5 pitfalls).
// Usage: node check_m2.mjs <m1_near.bin> <m2_near.bin> <m1_far.bin> <m2_far.bin>
import fs from 'node:fs';

function parse(path) {
  const b = fs.readFileSync(path);
  const n = b.readUInt32LE(0), count = b.readUInt32LE(4);
  const ax = [8, 12, 16].map(o => +b.readFloatLE(o).toFixed(5));
  const wide = b.length === 20 + n * 12 + count * 4;
  if (!wide && b.length !== 20 + n * 12 + count * 2) throw new Error('bad size ' + path);
  const V = [];
  for (let i = 0; i < n; i++) {
    const o = 20 + i * 12;
    V.push({
      raw: b.subarray(o, o + 12),
      p: [0, 2, 4].map(k => b.readInt16LE(o + k) / 10000),
      nrm: [6, 7, 8].map(k => b.readInt8(o + k)),
      m: b[o + 9],
      g: b[o + 10],
    });
  }
  const idx = new Uint32Array(count);
  const io = 20 + n * 12;
  for (let i = 0; i < count; i++) idx[i] = wide ? b.readUInt32LE(io + i * 4) : b.readUInt16LE(io + i * 2);
  return { b, n, count, ax, wide, V, idx };
}

function bbox(M) {
  const lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9];
  for (const v of M.V) for (let k = 0; k < 3; k++) { lo[k] = Math.min(lo[k], v.p[k]); hi[k] = Math.max(hi[k], v.p[k]); }
  return { lo: lo.map(x => +x.toFixed(4)), hi: hi.map(x => +x.toFixed(4)), size: hi.map((h, k) => +(h - lo[k]).toFixed(4)) };
}

function wheelMetrics(M) {
  const res = {};
  for (let g = 1; g <= 4; g++) {
    const pts = M.V.filter(v => v.g === g && v.m === 10);
    if (!pts.length) continue;
    const xs = pts.map(v => v.p[0]), ys = pts.map(v => v.p[1]), zs = pts.map(v => v.p[2]);
    const cy = (Math.min(...ys) + Math.max(...ys)) / 2;
    const cz = (Math.min(...zs) + Math.max(...zs)) / 2;
    const cx = (Math.min(...xs) + Math.max(...xs)) / 2;
    let rmax = 0;
    for (const v of pts) rmax = Math.max(rmax, Math.hypot(v.p[1] - cy, v.p[2] - cz));
    res['g' + g] = { center: [+cx.toFixed(4), +cy.toFixed(4), +cz.toFixed(4)], outerRadius: +rmax.toFixed(4), outerDiam: +(rmax * 2).toFixed(4) };
  }
  return res;
}

function audit(beforePath, afterPath, isNear) {
  const A = parse(beforePath), C = parse(afterPath);
  const out = {};
  out.headerAx = { before: A.ax, after: C.ax, equal: JSON.stringify(A.ax) === JSON.stringify(C.ax) };
  const groups = [...new Set(C.V.map(v => v.g))].sort((a, b) => a - b);
  out.groups = { present: groups, ok: JSON.stringify(groups) === JSON.stringify([0, 1, 2, 3, 4, 5, 6, 7, 8]) };

  const plate = C.V.filter(v => v.m === 28);
  let plateFaces = 0;
  for (let i = 0; i < C.count; i += 3) if (C.V[C.idx[i]].m === 28) plateFaces++;
  const plateA = A.V.filter(v => v.m === 28).map(v => v.raw.toString('hex')).sort().join();
  const plateC = plate.map(v => v.raw.toString('hex')).sort().join();
  out.plate28 = { verts: plate.length, faces: plateFaces, identicalToBefore: plateA === plateC, ok: plate.length === 8 && plateFaces === 4 && plateA === plateC };

  const bbA = bbox(A), bbC = bbox(C);
  out.bbox = { before: bbA, after: bbC, sizeDeltaPct: bbA.size.map((s, k) => +(Math.abs(bbC.size[k] - s) / s * 100).toFixed(4)) };

  const uniqPos = new Set(C.V.map(v => v.raw.subarray(0, 6).toString('hex'))).size;
  const maxIdx = C.idx.reduce((a, b) => (b > a ? b : a), 0);
  const headroom = 65535 - (C.n - 1);
  out.vertices = {
    beforeStored: A.n,
    beforeTris: A.count / 3,
    stored: C.n,
    uniquePositions: uniqPos,
    triangles: C.count / 3,
    indexWidth: C.wide ? 'uint32' : 'uint16',
    maxIndex: maxIdx,
    uint16Headroom: headroom,
    budgetOk: isNear ? (C.n <= 62535 && !C.wide) : (C.n <= 65535 && !C.wide),
  };

  let zeroN = 0, degen = 0, bad = 0, mixed = 0;
  for (const v of C.V) if (Math.hypot(...v.nrm) / 127 < 0.5) zeroN++;
  for (let i = 0; i < C.count; i += 3) {
    const [a, b, c] = [C.idx[i], C.idx[i + 1], C.idx[i + 2]];
    if (a >= C.n || b >= C.n || c >= C.n) { bad++; continue; }
    if (a === b || b === c || a === c) { degen++; continue; }
    const pa = C.V[a].p, pb = C.V[b].p, pc = C.V[c].p;
    const ab = pb.map((x, k) => x - pa[k]), ac = pc.map((x, k) => x - pa[k]);
    const cr = [ab[1]*ac[2]-ab[2]*ac[1], ab[2]*ac[0]-ab[0]*ac[2], ab[0]*ac[1]-ab[1]*ac[0]];
    if (Math.hypot(...cr) < 1e-10) degen++;
    if (C.V[a].m !== C.V[b].m || C.V[a].m !== C.V[c].m || C.V[a].g !== C.V[b].g || C.V[a].g !== C.V[c].g) mixed++;
  }
  out.meshIntegrity = { zeroNormals: zeroN, degenerateTris: degen, badIndices: bad, mixedMaterialOrGroupTris: mixed, ok: zeroN === 0 && degen === 0 && bad === 0 && mixed === 0 };

  const r12 = {};
  for (const v of C.V) if (v.m === 12) { const k = 'g' + v.g; r12[k] = (r12[k] || 0) + 1; }
  const r12Ok = Object.keys(r12).every(k => ['g5', 'g6', 'g7', 'g8'].includes(k)) && ['g5', 'g6', 'g7', 'g8'].every(k => (r12[k] || 0) > 0);
  out.role12 = { byGroup: r12, ok: r12Ok };

  out.wheels = { before: wheelMetrics(A), after: wheelMetrics(C), headerRadius: C.ax[2], headerDiam: +(C.ax[2] * 2).toFixed(4) };
  out.pass = out.headerAx.equal && out.groups.ok && out.plate28.ok && out.vertices.budgetOk && out.meshIntegrity.ok && out.role12.ok;
  return out;
}

const nearRes = audit(process.argv[2], process.argv[3], true);
const farRes = audit(process.argv[4], process.argv[5], false);
console.log(JSON.stringify({ near: nearRes, far: farRes, allPass: nearRes.pass && farRes.pass }, null, 2));
if (!nearRes.pass || !farRes.pass) process.exit(1);
