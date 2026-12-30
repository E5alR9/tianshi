#!/usr/bin/python3
"""Build deterministic CORSA DUE v3 aesthetic meshes from v2."""
import collections, hashlib, json, struct, sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
from light_fix import read, DT

def seg_tri(p0, p1, tri):
    d = p1 - p0
    e1 = tri[1] - tri[0]; e2 = tri[2] - tri[0]
    h = np.cross(d, e2)
    a = np.dot(e1, h)
    if abs(a) < 1e-14:
        return False
    f = 1 / a
    s = p0 - tri[0]
    u = f * np.dot(s, h)
    if u < -1e-8 or u > 1 + 1e-8:
        return False
    q = np.cross(s, e1)
    vv = f * np.dot(d, q)
    if vv < -1e-8 or u + vv > 1 + 1e-8:
        return False
    t = f * np.dot(e2, q)
    return 1e-6 < t < 1 - 1e-6

def tri_hits(A, B):
    for i in range(3):
        if seg_tri(A[i], A[(i + 1) % 3], B) or seg_tri(B[i], B[(i + 1) % 3], A):
            return True
    return False

def pair_count(v, idx):
    p = v['p'].astype(float) / 10000
    role = v['role'][idx[:, 0]]; grp = v['group'][idx[:, 0]]
    glass = np.flatnonzero(role == 2)
    paint = np.flatnonzero((role == 1) & (grp == 0))
    G = p[idx[glass]]; O = p[idx[paint]]
    n = 0
    for i in range(len(glass)):
        A = G[i]
        cand = np.flatnonzero(np.all(O.max(1) >= A.min(0) - 1e-6, axis=1) & np.all(O.min(1) <= A.max(0) + 1e-6, axis=1))
        for j in cand:
            if tri_hits(A, O[j]):
                n += 1
    return n

def posmap(v):
    m = collections.defaultdict(list)
    for j in range(len(v)):
        m[tuple(int(x) for x in v['p'][j])].append(j)
    return m

def adjust_seam(v, idx, clear, limit):
    moved = set()
    pm = posmap(v)
    for _ in range(6):
        # reuse pair scan via list
        p = v['p'].astype(float) / 10000
        role = v['role'][idx[:, 0]]; grp = v['group'][idx[:, 0]]
        glass = np.flatnonzero(role == 2)
        paint = np.flatnonzero((role == 1) & (grp == 0))
        G = p[idx[glass]]; O = p[idx[paint]]
        pl = []
        for i, gt in enumerate(glass):
            A = G[i]
            cand = np.flatnonzero(np.all(O.max(1) >= A.min(0) - 1e-6, axis=1) & np.all(O.min(1) <= A.max(0) + 1e-6, axis=1))
            for j in cand:
                if tri_hits(A, O[j]):
                    pl.append((int(gt), int(paint[j])))
        if not pl:
            break
        targets = collections.defaultdict(list)
        for gt, ot in pl:
            A = p[idx[gt]]
            n = np.cross(A[1] - A[0], A[2] - A[0]); ln = np.linalg.norm(n)
            if ln < 1e-12:
                continue
            n = n / ln
            if n[2] < 0:
                n = -n
            B = p[idx[ot]]
            sd = (B - A[0]) @ n
            side = -1.0
            for k in range(3):
                if abs(sd[k]) > limit:
                    continue
                if sd[k] * side >= clear:
                    continue
                delta = side * clear - sd[k]
                key = tuple(int(x) for x in v['p'][idx[ot, k]])
                targets[key].append(n * delta)
        if not targets:
            break
        for key, ds in targets.items():
            d = np.mean(ds, axis=0)
            ln = np.linalg.norm(d)
            if ln > limit + clear:
                d *= (limit + clear) / ln
            new = np.array(key, float) / 10000 + d
            enc = np.clip(np.rint(new * 10000), -32768, 32767).astype(np.int16)
            for j in pm[key]:
                v['p'][j] = enc
            moved.add(key)
        pm = posmap(v)
    return len(moved), pair_count(v, idx)

def pkey(v, j):
    return tuple(int(x) for x in v['p'][int(j)])

def angdiff(a, b):
    return abs((a - b + np.pi) % (2 * np.pi) - np.pi)

def select_edges(v, idx):
    p = v['p'].astype(float) / 10000
    faces_body = np.flatnonzero(v['group'][idx[:, 0]] == 0)
    edges = collections.defaultdict(list)
    for t in faces_body:
        ids = list(map(int, idx[t]))
        for a in range(3):
            e = tuple(sorted((pkey(v, ids[a]), pkey(v, ids[(a + 1) % 3]))))
            edges[e].append(int(t))
    arch = []
    centers = [(-1.30, -1), (-1.30, 1), (1.29, -1), (1.29, 1)]
    for e, ts in edges.items():
        if len(ts) != 1:
            continue
        a = np.array(e[0], float) / 10000
        c = np.array(e[1], float) / 10000
        m = (a + c) / 2
        for cy, side in centers:
            if m[0] * side < 0.95:
                continue
            ra = np.hypot(a[1] - cy, a[2] - 0.348)
            rc = np.hypot(c[1] - cy, c[2] - 0.348)
            if not (0.33 < ra < 0.42 and 0.33 < rc < 0.42):
                continue
            if min(a[2], c[2]) < 0.16:
                continue
            aa = np.arctan2(a[2] - 0.348, a[1] - cy)
            ac = np.arctan2(c[2] - 0.348, c[1] - cy)
            dang = angdiff(aa, ac)
            if dang < np.radians(4) or dang > np.radians(28):
                continue
            arch.append((e, cy, 0.348))
            break
    rim = []
    for g, cy in ((1, -1.311), (2, -1.311), (3, 1.306), (4, 1.306)):
        faces = np.flatnonzero((v['group'][idx[:, 0]] == g) & np.isin(v['role'][idx[:, 0]], [3, 6, 7]))
        redges = collections.defaultdict(list)
        for t in faces:
            ids = list(map(int, idx[t]))
            for a in range(3):
                e = tuple(sorted((pkey(v, ids[a]), pkey(v, ids[(a + 1) % 3]))))
                redges[e].append(int(t))
        xs = p[v['group'] == g][:, 0]
        outer = np.max(np.abs(xs))
        for e in redges:
            a = np.array(e[0], float) / 10000
            c = np.array(e[1], float) / 10000
            if min(abs(a[0]), abs(c[0])) < outer - 0.025:
                continue
            ra = np.hypot(a[1] - cy, a[2] - 0.348)
            rc = np.hypot(c[1] - cy, c[2] - 0.348)
            if min(ra, rc) < 0.252:
                continue
            if abs(a[0] - c[0]) > 0.03:
                continue
            aa = np.arctan2(a[2] - 0.348, a[1] - cy)
            ac = np.arctan2(c[2] - 0.348, c[1] - cy)
            dang = angdiff(aa, ac)
            if dang < np.radians(8) or dang > np.radians(40):
                continue
            rim.append((e, cy, 0.348))
    return arch, rim

def arc_point(a, c, cy, cz):
    aa = np.arctan2(a[2] - cz, a[1] - cy)
    ac = np.arctan2(c[2] - cz, c[1] - cy)
    d = (ac - aa + np.pi) % (2 * np.pi) - np.pi
    am = aa + d / 2
    ra = np.hypot(a[1] - cy, a[2] - cz)
    rc = np.hypot(c[1] - cy, c[2] - cz)
    rm = 0.5 * (ra + rc)
    y = cy + rm * np.cos(am)
    z = cz + rm * np.sin(am)
    x = 0.5 * (a[0] + c[0])
    chord = 0.5 * (a + c)
    out = np.array([x, y, z])
    # never move inward of the chord toward the wheel centre
    rc_ch = np.hypot(chord[1] - cy, chord[2] - cz)
    rc_out = np.hypot(out[1] - cy, out[2] - cz)
    if rc_out + 1e-9 < rc_ch:
        out = chord
    return out

def subdivide(v, idx, selected):
    # selected: list of (edgepos, cy, cz)
    want = {}
    for e, cy, cz in selected:
        want[e] = (cy, cz)
    tris = [tuple(map(int, t)) for t in idx]
    new_verts = []
    mid_index = {}

    def midpoint(ka, kb):
        e = tuple(sorted((ka, kb)))
        if e in mid_index:
            return mid_index[e]
        a = np.array(e[0], float) / 10000
        c = np.array(e[1], float) / 10000
        cy, cz = want[e]
        q = arc_point(a, c, cy, cz)
        # source vertex record: copy attributes from first matching index later
        mid_index[e] = ('new', len(new_verts), q, e)
        new_verts.append((q, e))
        return mid_index[e]

    # map position to a representative vertex index for attributes
    rep = {}
    for j in range(len(v)):
        rep.setdefault(pkey(v, j), j)

    out_tris = []
    split_edges = set()
    for t in tris:
        ids = list(t)
        keys = [pkey(v, j) for j in ids]
        marks = []
        for a in range(3):
            e = tuple(sorted((keys[a], keys[(a + 1) % 3])))
            marks.append(e in want)
        if not any(marks):
            out_tris.append(ids)
            continue
        # build polygon in winding order, inserting midpoints
        poly = []
        for a in range(3):
            poly.append(('old', ids[a]))
            if marks[a]:
                e = tuple(sorted((keys[a], keys[(a + 1) % 3])))
                split_edges.add(e)
                poly.append(midpoint(keys[a], keys[(a + 1) % 3]))
        # triangulate polygon fan from first vertex
        for k in range(1, len(poly) - 1):
            out_tris.append((poly[0], poly[k], poly[k + 1]))

    base = len(v)
    added = []
    resolved = {}
    for i, (q, e) in enumerate(new_verts):
        src = v[rep[e[0]]].copy()
        src['p'] = np.clip(np.rint(q * 10000), -32768, 32767).astype(np.int16)
        # average normals of endpoints if same role
        na = v['n'][rep[e[0]]].astype(float)
        nb = v['n'][rep[e[1]]].astype(float)
        nn = na + nb
        ln = np.linalg.norm(nn)
        if ln > 1e-6:
            src['n'] = np.rint(nn / ln * 127).astype(np.int8)
        added.append(src)
        resolved[('new', i)] = base + i
    if added:
        v2 = np.concatenate([v, np.array(added, dtype=DT)])
    else:
        v2 = v
    out = []
    for tri in out_tris:
        row = []
        for item in tri:
            if isinstance(item, tuple) and item and item[0] == 'new':
                row.append(resolved[(item[0], item[1])])
            elif isinstance(item, tuple) and item and item[0] == 'old':
                row.append(item[1])
            else:
                row.append(int(item))
        out.append(row)
    idx2 = np.array(out, dtype=np.uint16)
    return v2, idx2, len(split_edges), len(added)

def encode(path, v, idx):
    header = bytearray(path.read_bytes()[:20])
    struct.pack_into('<II', header, 0, len(v), int(idx.size))
    return bytes(header) + v.tobytes() + idx.astype('<u2').tobytes()

def main():
    outdir = ROOT / 'mesh' / 'v3'
    outdir.mkdir(parents=True, exist_ok=True)
    manifest = {}
    for lod, name, limit in (('near', 'car23.bin', 0.006), ('far', 'far23.bin', 0.006)):
        src = ROOT / 'mesh' / 'v2' / name
        b, v, idx = read(src)
        before_pairs = pair_count(v, idx)
        glass_before = v['p'][v['role'] == 2].copy()
        moved, left = adjust_seam(v, idx, 0.0004, limit)
        glass_after = v['p'][v['role'] == 2]
        glass_changed = int(np.any(glass_before != glass_after, axis=1).sum()) if len(glass_before) == len(glass_after) else -1
        seam = dict(limit_m=limit, clear_m=0.0004, moved_positions=moved, pairs_before=before_pairs, pairs_after=left, glass_vertices_changed=glass_changed)
        subdiv = None
        tri_before = len(idx)
        vert_before = len(v)
        if lod == 'far':
            arch, rim = select_edges(v, idx)
            v, idx, n_arch, added_a = subdivide(v, idx, arch)
            # rim selection after arch split is ok if rim edges unchanged; select before
            # arch split does not touch rim groups
            v, idx, n_rim, added_r = subdivide(v, idx, rim)
            subdiv = dict(arch_edges=n_arch, arch_new_vertices=added_a, rim_edges=n_rim, rim_new_vertices=added_r,
                          triangles_before=tri_before, triangles_after=len(idx), vertices_before=vert_before, vertices_after=len(v))
        out = encode(src, v, idx)
        (outdir / name).write_bytes(out)
        manifest[lod] = dict(source_sha256=hashlib.sha256(b).hexdigest(), sha256=hashlib.sha256(out).hexdigest(),
                             vertices=len(v), triangles=len(idx), seam=seam, subdiv=subdiv)
        print(lod, json.dumps(manifest[lod], ensure_ascii=False))
    (outdir / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + chr(10), encoding='utf-8')

if __name__ == '__main__':
    main()
