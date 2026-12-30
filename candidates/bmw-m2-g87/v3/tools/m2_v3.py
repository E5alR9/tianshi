"""Refined BMW M2 G87 (2023 road spec) - Forza Horizon / Asphalt quality pass.
Original procedural geometry built on the GPT handoff specification & OEM dimensions.
Coordinate system: metres, -Y forward, Z up, X left(-)/right(+), axle midpoint origin.
Exact OEM bounds: 4.580 x 1.882 x 1.403 m, wheelbase 2.747 m, tracks 1.617 / 1.605 m.
"""
from pathlib import Path
import numpy as np, json, math, sys

TAU = 2.0 * np.pi
AXLES = [-1.3735, 1.3735]
CX = [0.8085, 0.8025]
TIRE_R = [0.33755, 0.33950]
TW = [0.275, 0.285]
Z_FLOOR = 0.123
L = 4.580
HALF = 0.9435
NOSE = -2.2225
TAIL = 2.3575

def pchip_eval(xk, yk, x):
    """Pure-NumPy Fritsch-Carlson monotone PCHIP interpolator (matches scipy PchipInterpolator)."""
    xk = np.asarray(xk, float)
    yk = np.asarray(yk, float)
    scalar = np.ndim(x) == 0
    xv = np.atleast_1d(np.asarray(x, float))
    xv = np.clip(xv, xk[0], xk[-1])
    h = np.diff(xk)
    delta = np.diff(yk, axis=0) / h[:, None]
    n = len(xk)
    m = yk.shape[1]
    d = np.zeros((n, m), float)
    # Interior slopes
    for k in range(1, n - 1):
        d0, d1 = delta[k - 1], delta[k]
        same = (d0 * d1) > 0
        w1 = 2.0 * h[k] + h[k - 1]
        w2 = h[k] + 2.0 * h[k - 1]
        d[k] = np.where(same, (w1 + w2) / np.where(same, w1 / np.where(same, d0, 1.0) + w2 / np.where(same, d1, 1.0), 1.0), 0.0)
    # Endpoint slopes (non-centered three-point formula)
    def end_slope(h0, h1, del0, del1):
        s = ((2.0 * h0 + h1) * del0 - h0 * del1) / (h0 + h1)
        s = np.where(np.sign(s) != np.sign(del0), 0.0, s)
        cond = (np.sign(del0) != np.sign(del1)) & (np.abs(s) > 3.0 * np.abs(del0))
        return np.where(cond, 3.0 * del0, s)
    d[0] = end_slope(h[0], h[1], delta[0], delta[1])
    d[-1] = end_slope(h[-1], h[-2], delta[-1], delta[-2])
    idx = np.clip(np.searchsorted(xk, xv, side='right') - 1, 0, n - 2)
    t = (xv - xk[idx]) / h[idx]
    t2 = t * t
    t3 = t2 * t
    h00 = 2 * t3 - 3 * t2 + 1
    h10 = t3 - 2 * t2 + t
    h01 = -2 * t3 + 3 * t2
    h11 = t3 - t2
    out = (h00[:, None] * yk[idx] + h10[:, None] * h[idx, None] * d[idx] +
           h01[:, None] * yk[idx + 1] + h11[:, None] * h[idx, None] * d[idx + 1])
    return out[0] if scalar else out

def unit(a):
    a = np.asarray(a, float)
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-14)

def smoothstep(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)

def smootherstep(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)

def triangulate_grid(n, m):
    i = np.arange(n - 1)[:, None]
    j = np.arange(m - 1)[None, :]
    a = (i * m + j).ravel()
    b = a + 1
    c = a + m
    d = c + 1
    return np.column_stack([a, b, d, a, d, c]).reshape(-1, 3)

def outline(n, m):
    return np.array(
        list(range(m))
        + [r * m + m - 1 for r in range(1, n)]
        + list(range(n * m - 2, (n - 1) * m - 1, -1))
        + [r * m for r in range(n - 2, 0, -1)],
        int,
    )

def face_normal(V, F):
    t = V[F]
    return np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])

def closed_normalize(V, F, closed=True):
    if not closed:
        return F
    t = V[F]
    signed = np.einsum('ij,ij->i', t[:, 0], np.cross(t[:, 1], t[:, 2])).sum() / 6.0
    if signed < 0:
        return F[:, ::-1]
    assert signed > 1e-11, f"Zero/negative volume {signed}"
    return F

def sampler(a, b, step, fix=()):
    q = np.unique(np.r_[np.linspace(a, b, max(2, int(np.ceil(abs(b - a) / step)) + 1)), [x for x in fix if a < x < b]])
    keep = [q[0]]
    for x in q[1:]:
        if x - keep[-1] > 0.00028:
            keep.append(x)
        elif x == q[-1]:
            keep[-1] = x
    return np.array(keep)

class Builder:
    def __init__(self, lod):
        self.lod = lod
        self.objects = []
        self.step = 0.066 if lod == 'near' else 0.25

    def add(self, name, role, group, V, F, category='detail', pivot=None, smooth=True, closed=True, uv=None):
        V = np.asarray(V, float)
        F = np.asarray(F, np.int64).reshape(-1, 3)
        assert len(V) > 2 and len(F) > 0 and np.isfinite(V).all(), name
        F = closed_normalize(V, F, closed)
        Q = np.rint(V * 10000.0) / 10000.0
        A = face_normal(Q, F)
        good = np.linalg.norm(A, axis=1) > 1e-12
        if not np.all(good):
            for fi in np.where(~good)[0]:
                print('DEGEN', name, int(fi), F[fi].tolist(), [Q[i].tolist() for i in F[fi]], [V[i].tolist() for i in F[fi]])
        assert np.all(good), f'{name} quantized degenerate {int(np.sum(~good))}'
        if closed:
            edge = np.vstack((F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]))
            _, iv, c = np.unique(np.sort(edge, axis=1), axis=0, return_inverse=True, return_counts=True)
            bal = np.bincount(iv.ravel(), weights=np.where(edge[:, 0] < edge[:, 1], 1, -1))
            if '--dump' in sys.argv and 'continuous' in name:
                import json as _j
                _j.dump({'V': np.asarray(V).tolist(), 'F': np.asarray(F).tolist(), 'E': edge.tolist(), 'c': c.tolist(), 'bal': bal.tolist()}, open('/tmp/mesh.json','w'))
            if not ((c == 2).all() and (bal == 0).all()):
                print('NONMANIFOLD', name, 'edges', len(c), 'bad', int(((c != 2) | (bal != 0)).sum()), 'c counts', dict(zip(*[x.tolist() for x in np.unique(c, return_counts=True)])), 'bal counts', dict(zip(*[x.tolist() for x in np.unique(bal, return_counts=True)])))
            assert (c == 2).all() and (bal == 0).all(), f'{name} non-manifold/open'
        self.objects.append(dict(
            name=name, role=int(role), group=int(group), category=category,
            pivot=pivot or [0, 0, 0], vertices=Q.tolist(), faces=F.tolist(),
            smooth=bool(smooth), closed=bool(closed), uv=uv
        ))

    def sheet(self, name, role, group, U, V, fn, thickness, expected, category='panel', pivot=None, smooth=True):
        P = np.array([[fn(a, b) for b in V] for a in U], float)
        n, m, _ = P.shape
        top = P.reshape(-1, 3)
        F = triangulate_grid(n, m)
        flipped = np.dot(face_normal(top, F).sum(0), expected) < 0
        if flipped:
            F = F[:, ::-1]
        if callable(thickness):
            B = np.array([[np.asarray(fn(a, b)) + np.asarray(thickness(a, b)) for b in V] for a in U], float).reshape(-1, 3)
        else:
            B = top + np.asarray(thickness)
        k = n * m
        loop = outline(n, m)
        if flipped:
            loop = loop[::-1]
        sides = []
        for i in range(len(loop)):
            a = loop[i]; b = loop[(i + 1) % len(loop)]
            sides.extend([(b, a, a + k), (b, a + k, b + k)])
        allF = np.vstack((F, F[:, ::-1] + k, sides))
        self.add(name, role, group, np.vstack((top, B)), allF, category, pivot, smooth, True)

    def box(self, name, role, group, center, dimensions, category='detail', pivot=None):
        c = np.asarray(center, float)
        d = np.asarray(dimensions, float) / 2.0
        assert np.all(d > 0)
        V = np.array([[x, y, z] for x, y, z in [(-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)]]) * d + c
        F = np.array([[0,2,1],[0,3,2],[4,5,6],[4,6,7],[0,1,5],[0,5,4],[1,2,6],[1,6,5],[2,3,7],[2,7,6],[3,0,4],[3,4,7]])
        self.add(name, role, group, V, F, category, pivot, False)

    def rounded_rect(self, name, role, group, center, dimensions, axis='y', bevel=0.004, category='detail', pivot=None):
        c = np.asarray(center, float)
        sz = np.asarray(dimensions, float) / 2.0
        A = {'x': 0, 'y': 1, 'z': 2}[axis]
        B_ax, C_ax = [i for i in range(3) if i != A]
        rad = min(bevel, sz[B_ax] * 0.45, sz[C_ax] * 0.45, sz[A] * 0.75)
        n = 2 if self.lod == 'near' else 1
        def rect(b, h, rr):
            rr = max(0.0003, min(rr, b * 0.8, h * 0.8))
            pts = []
            for u, v, ang in [(b - rr, h - rr, 0), (-b + rr, h - rr, 90), (-b + rr, -h + rr, 180), (b - rr, -h + rr, 270)]:
                for t in np.linspace(np.deg2rad(ang), np.deg2rad(ang + 90), n + 1):
                    pts.append((u + rr * np.cos(t), v + rr * np.sin(t)))
            return pts
        profile = [(-sz[A], sz[B_ax] - rad * 0.6, sz[C_ax] - rad * 0.6),
                   (-sz[A] + rad, sz[B_ax], sz[C_ax]),
                   (sz[A] - rad, sz[B_ax], sz[C_ax]),
                   (sz[A], sz[B_ax] - rad * 0.6, sz[C_ax] - rad * 0.6)]
        if self.lod == 'far' or profile[1][0] >= profile[2][0]:
            profile = [profile[0], profile[-1]]
        V = []
        for a, b, h in profile:
            for x, y in rect(b, h, rad):
                q = np.zeros(3); q[A] = a; q[B_ax] = x; q[C_ax] = y
                V.append((c + q).tolist())
        N = len(rect(sz[B_ax], sz[C_ax], rad))
        F = []
        for i in range(len(profile) - 1):
            for j in range(N):
                k = (j + 1) % N
                a = i * N + j; b = i * N + k; d = (i + 1) * N + k; e = (i + 1) * N + j
                F.extend([[a, b, d], [a, d, e]])
        for i in range(1, N - 1):
            F.extend([[0, i + 1, i], [(len(profile) - 1) * N, (len(profile) - 1) * N + i, (len(profile) - 1) * N + i + 1]])
        self.add(name, role, group, V, F, category, pivot, True)

    def cylinder(self, name, role, group, start, end, radius, category='detail', pivot=None, N=None, r_end=None):
        a, b = np.asarray(start, float), np.asarray(end, float)
        r0 = radius
        r1 = radius if r_end is None else r_end
        d = unit(b - a)
        ref = np.array([0., 0, 1]) if abs(d[2]) < 0.9 else np.array([0., 1, 0])
        u = unit(np.cross(d, ref))
        w = np.cross(d, u)
        N = N or (16 if self.lod == 'near' else 8)
        angles = np.arange(N) * TAU / N
        ring = np.cos(angles)[:, None] * u + np.sin(angles)[:, None] * w
        V = np.vstack((a + r0 * ring, b + r1 * ring, a, b))
        F = []
        for j in range(N):
            k = (j + 1) % N
            F.extend([[j, k, N + k], [j, N + k, N + j], [2 * N, k, j], [2 * N + 1, N + j, N + k]])
        self.add(name, role, group, V, F, category, pivot, True)

    def loft_closed(self, name, role, group, rings, category='detail', pivot=None, smooth=True):
        """Loft a closed tube through a list of 3D point rings (each shape (N, 3)) with capped ends."""
        rings = [np.asarray(r, float) for r in rings]
        M = len(rings); N = len(rings[0])
        V = np.vstack(rings)
        c0 = rings[0].mean(0); c1 = rings[-1].mean(0)
        V = np.vstack((V, c0, c1))
        ic0 = M * N; ic1 = M * N + 1
        F = []
        for i in range(M - 1):
            for j in range(N):
                k = (j + 1) % N
                a = i * N + j; b = i * N + k; c = (i + 1) * N + k; d = (i + 1) * N + j
                F.extend([[a, b, c], [a, c, d]])
        for j in range(N):
            k = (j + 1) % N
            F.append([ic0, k, j])
            F.append([ic1, (M - 1) * N + j, (M - 1) * N + k])
        self.add(name, role, group, V, F, category, pivot, smooth, True)

    def lathe(self, name, role, group, pivot, profile, N, category='wheel'):
        cx, cy, cz = pivot
        V = []; F = []; s = len(profile)
        theta = np.arange(N) * TAU / N
        ct, st = np.cos(theta), np.sin(theta)
        for dx, r in profile:
            for k in range(N):
                V.append([cx + dx, cy + r * ct[k], cz + r * st[k]])
        for i in range(s):
            j = (i + 1) % s
            for k in range(N):
                n = (k + 1) % N
                a = i * N + k; b = i * N + n; c = j * N + k; d = j * N + n
                F.extend([[a, b, d], [a, d, c]])
        self.add(name, role, group, V, F, category, pivot, True)

    def arc_sector(self, name, role, group, pivot, x0, x1, r0, r1, t0, t1, segments, category='wheel'):
        cx, cy, cz = pivot
        ts = np.linspace(t0, t1, segments + 1)
        V = []
        for x, r in [(x0, r0), (x0, r1), (x1, r1), (x1, r0)]:
            V.extend([[cx + x, cy + r * np.cos(t), cz + r * np.sin(t)] for t in ts])
        N = len(ts); F = []
        for i in range(4):
            q = (i + 1) % 4
            for k in range(N - 1):
                F.extend([[i * N + k, i * N + k + 1, q * N + k + 1], [i * N + k, q * N + k + 1, q * N + k]])
        F.extend([[0, N, 2 * N], [0, 2 * N, 3 * N], [N - 1, 3 * N - 1, 2 * N - 1], [N - 1, 4 * N - 1, 3 * N - 1]])
        self.add(name, role, group, V, F, category, pivot, True)

    def plate(self, name, center, normal):
        x, y, z = center
        w, h = 0.404, 0.115
        V = [[x - w / 2, y, z - h / 2], [x + w / 2, y, z - h / 2], [x + w / 2, y, z + h / 2], [x - w / 2, y, z + h / 2]]
        F = [[0, 1, 2], [0, 2, 3]]
        if normal > 0:
            F = [a[::-1] for a in F]
        uv = [[0, 0], [1, 0], [1, 1], [0, 1]] if normal < 0 else [[1, 0], [0, 0], [0, 1], [1, 1]]
        self.add(name, 28, 0, V, F, 'registration', None, False, False, uv)

    def write(self, folder):
        Path(folder).mkdir(exist_ok=True, parents=True)
        (Path(folder) / 'parts.json').write_text(json.dumps(self.objects, separators=(',', ':')), encoding='utf8')



# ---------------------------------------------------------------------------
# v3: continuous painted bumper skins (front & rear) with openings cut as holes.
# ---------------------------------------------------------------------------
def _pip(pt, poly):
    x, z = pt; inside = False; n = len(poly)
    for i in range(n):
        x0, z0 = poly[i]; x1, z1 = poly[(i + 1) % n]
        if (z0 > z) != (z1 > z):
            xi = x0 + (z - z0) * (x1 - x0) / (z1 - z0)
            if x < xi: inside = not inside
    return inside

def _seg_cross(p1, p2, p3, p4):
    def cr(o, a, b): return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    d1 = cr(p3, p4, p1); d2 = cr(p3, p4, p2); d3 = cr(p1, p2, p3); d4 = cr(p1, p2, p4)
    return ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0))

def _earclip(outer, holes):
    P = [tuple(map(float, q)) for q in outer]
    idx = list(range(len(P)))
    for h in holes:
        H = [tuple(map(float, q)) for q in h]
        area = sum(H[i][0] * H[(i + 1) % len(H)][1] - H[(i + 1) % len(H)][0] * H[i][1] for i in range(len(H)))
        if area > 0: H = H[::-1]
        base = len(P); P.extend(H)
        best = None
        for hi in range(len(H)):
            hp = H[hi]
            order = sorted(range(len(idx)), key=lambda k: (P[idx[k]][0] - hp[0]) ** 2 + (P[idx[k]][1] - hp[1]) ** 2)
            for k in order:
                vp = P[idx[k]]
                mx, mz = (hp[0] + vp[0]) / 2, (hp[1] + vp[1]) / 2
                ok = True
                edges = [(idx[j], idx[(j + 1) % len(idx)]) for j in range(len(idx))]
                for a, b in edges:
                    if a == idx[k] or b == idx[k]: continue
                    if P[a] == hp or P[b] == hp: continue
                    if _seg_cross(hp, vp, P[a], P[b]): ok = False; break
                if ok and not _pip((mx, mz), outer): ok = False
                if ok and any(_pip((mx, mz), hh) for hh in holes): ok = False
                if ok:
                    best = (hi, k); break
            if best: break
        if not best:
            raise RuntimeError('no bridge for hole')
        hi, k = best
        hidx = [base + (hi + j) % len(H) for j in range(len(H))]
        idx = idx[:k + 1] + hidx + [hidx[0]] + idx[k:]
    def cross(a, b, c): return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    tris = []; guard = 0
    while len(idx) > 3 and guard < 20000:
        guard += 1; clipped = False
        n = len(idx)
        for i in range(n):
            ia, ib, ic = idx[(i - 1) % n], idx[i], idx[(i + 1) % n]
            a, b, c = P[ia], P[ib], P[ic]
            if cross(a, b, c) <= 1e-12: continue
            bad = False
            for j in idx:
                if j in (ia, ib, ic): continue
                q = P[j]
                if q == a or q == b or q == c: continue
                if cross(a, b, q) >= -1e-14 and cross(b, c, q) >= -1e-14 and cross(c, a, q) >= -1e-14:
                    bad = True; break
            if bad: continue
            tris.append((ia, ib, ic)); del idx[i]; clipped = True; break
        if not clipped:
            raise RuntimeError('ear clip failed')
    tris.append(tuple(idx))
    return P, tris

def _subdiv(tris, P, max_edge):
    P = [list(q) for q in P]
    for _ in range(7):
        mids = {}; out = []; changed = False
        def mid(a, b):
            key = (min(a, b), max(a, b))
            if key not in mids:
                mids[key] = len(P); P.append([(P[a][0] + P[b][0]) / 2, (P[a][1] + P[b][1]) / 2])
            return mids[key]
        def L(a, b): return math.hypot(P[b][0] - P[a][0], P[b][1] - P[a][1])
        for a, b, c in tris:
            e = [L(a, b), L(b, c), L(c, a)]
            sp = [e[k] > max_edge for k in range(3)]
            if not any(sp): out.append((a, b, c)); continue
            changed = True
            if all(sp):
                ab, bc, ca = mid(a, b), mid(b, c), mid(c, a)
                out += [(a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca)]
                continue
            k = max(range(3), key=lambda q: e[q] if sp[q] else -1)
            a, b, c = [(a, b, c), (b, c, a), (c, a, b)][k]
            e2 = [L(a, b), L(b, c), L(c, a)]
            ab = mid(a, b)
            if e2[1] > max_edge:
                bc = mid(b, c); out += [(a, ab, c), (ab, b, bc), (ab, bc, c)]
            elif e2[2] > max_edge:
                ca = mid(c, a); out += [(a, ab, ca), (ab, b, c), (ab, c, ca)]
            else:
                out += [(a, ab, c), (ab, b, c)]
        tris = out
        if not changed: break
    return P, tris

def bumper_skin(B, name, outer, holes, fn, sign, depth=0.05, max_edge=0.075, role=1):
    outer = [tuple(q) for q in outer]
    area = sum(outer[i][0] * outer[(i + 1) % len(outer)][1] - outer[(i + 1) % len(outer)][0] * outer[i][1] for i in range(len(outer)))
    if area < 0: outer = outer[::-1]
    from mathutils.geometry import tessellate_polygon
    from mathutils import Vector
    P = [tuple(map(float, q)) for q in outer]
    loops = [[Vector((x, z, 0.0)) for x, z in outer]]
    for h in holes:
        P += [tuple(map(float, q)) for q in h]
        loops.append([Vector((float(x), float(z), 0.0)) for x, z in h])
    tris = [tuple(t) for t in tessellate_polygon(loops)]
    P, tris = _subdiv(tris, P, max_edge)
    Vf = [list(fn(x, z, 0.0)) for x, z in P]
    Vb = [list(fn(x, z, depth)) for x, z in P]
    n = len(P)
    a, b, c = tris[0]
    nrm = np.cross(np.subtract(Vf[b], Vf[a]), np.subtract(Vf[c], Vf[a]))
    flip = (sign > 0 and nrm[1] > 0) or (sign < 0 and nrm[1] < 0)
    ff = [(a, c, b) for a, b, c in tris] if flip else list(tris)
    F = list(ff) + [(a + n, c + n, b + n) for a, b, c in ff]
    cnt = set()
    for a, b, c in ff:
        for u, v in ((a, b), (b, c), (c, a)):
            cnt.add((u, v))
    for (u, v) in cnt:
        if (v, u) in cnt: continue
        F.append((u, v + n, v)); F.append((u, u + n, v + n))
    if '--dump' in sys.argv:
        from collections import Counter as _C
        _d=_C()
        for a,b,c in ff:
            for u,v in ((a,b),(b,c),(c,a)): _d[(min(u,v),max(u,v))]+=1
        print('SKIN2D', name, 'undirected counts', dict(_C(_d.values())), 'directed', len(cnt), 'sum', sum(_d.values()))
        _b=[e for e in cnt if (e[1],e[0]) not in cnt]
        print('SKIN2D boundary directed', len(_b), 'undirected boundary', sum(1 for k,v in _d.items() if v==1))
    if '--dump' in sys.argv:
        import json as _j; _j.dump({'P':[list(map(float,q)) for q in P],'tris':[list(map(int,t)) for t in tris],'outer':[list(map(float,q)) for q in outer],'holes':[[list(map(float,q)) for q in h] for h in holes]}, open('/tmp/skin_'+name.replace(' ','_')+'.json','w'))
    B.add(name, role, 0, Vf + Vb, F, 'bumper', smooth=True)
# =====================================================================
# G87 M2 CLASS-A SURFACE STATIONS & SCULPTED FUNCTIONS
# =====================================================================
# [y, half_width, shoulder_z, center_deck_z, canopy_ref_w]
# Sculpted coke-bottle waist (-0.4..+0.4 narrower by ~18mm) + muscular G87 front/rear box-flare haunches (0.9435m max)
STATIONS = np.array([
    [NOSE,    0.856, 0.752, 0.806, 0.76],
    [-2.13,   0.902, 0.796, 0.832, 0.79],
    [-1.95,   0.928, 0.858, 0.882, 0.82],
    [-1.70,   0.942, 0.894, 0.932, 0.84],
    [-1.3735, 0.9435, 0.924, 0.970, 0.855],
    [-1.02,   0.922, 0.940, 0.988, 0.84],
    [-0.72,   0.886, 0.952, 1.006, 0.820],
    [-0.58,   0.876, 0.960, 1.015, 0.802],
    [-0.35,   0.872, 0.967, 1.017, 0.796],
    [ 0.00,   0.878, 0.978, 1.024, 0.804],
    [ 0.42,   0.898, 0.985, 1.035, 0.816],
    [ 0.78,   0.932, 0.989, 1.045, 0.832],
    [ 1.06,   0.943, 0.989, 1.036, 0.842],
    [ 1.3735, 0.9435, 0.984, 1.030, 0.851],
    [ 1.65,   0.935, 0.964, 1.022, 0.836],
    [ 1.92,   0.912, 0.940, 1.008, 0.810],
    [ 2.16,   0.888, 0.905, 0.968, 0.786],
    [TAIL,    0.838, 0.860, 0.902, 0.745],
])

def sec(y):
    return pchip_eval(STATIONS[:, 0], STATIONS[:, 1:], y)

def width(y):
    return float(sec(y)[0])

def shoulder(y):
    return float(sec(y)[1])

def nose_sweep(abs_x):
    """Smooth G87 front plan-view corner wrap (upright center, gracefully rounded corners)."""
    a = min(1.0, abs_x / 0.90)
    return 0.022 * (a ** 2) + 0.078 * (a ** 5)

def tail_sweep(abs_x):
    """Smooth G87 rear plan-view corner wrap."""
    a = min(1.0, abs_x / 0.90)
    return 0.020 * (a ** 2) + 0.076 * (a ** 5)

def hood(y, u):
    w, z, h, _ = sec(y)
    a = abs(u)
    x = u * (w - 0.015)
    # Base crown across width
    zz = h + (z - h) * (a ** 2.15)
    # G87 central powerdome: sculpted raised center bulge with crisp V-creases
    dome_y = np.exp(-((y + 1.18) / 0.64) ** 2)
    dome_center = 0.027 * dome_y * np.exp(-(a / 0.42) ** 4) * (1.0 - 0.6 * a * a)
    # Subtle outer fender shoulder crest for muscular stance
    fender_crest = 0.009 * np.exp(-((y + 1.37) / 0.50) ** 2) * np.exp(-((a - 0.84) / 0.14) ** 2)
    # Gently rolled shark-nose leading edge drop at very front of hood
    nose_drop = -0.014 * smootherstep((NOSE + 0.18 - y) / 0.18) * (1.0 - 0.25 * a * a)
    zz = zz + dome_center + fender_crest + nose_drop
    yy = y + nose_sweep(abs(x)) * smoothstep((NOSE + 0.34 - y) / 0.34)
    return x, yy, zz

# v3: arch openings sized for the real rigid-physics suspension range.
# Max compression from the modelled pose = 0.22 - 9.81/(4*38*(f/1.55)**2) <= 0.22 m (physics0.bin
# setWheelMaxSuspensionTravel .22); fleet maximum is 0.1865 m. Front inner Ackermann steer 34.55 deg.
# Opening = ellipse centred on the axle: half-length RY, height RZ above the axle centre.
ARCH_RY = [0.515, 0.500]
ARCH_RZ = [0.584, 0.580]
ARCH_CLEAR_TOP = [TIRE_R[0] + ARCH_RZ[0], TIRE_R[1] + ARCH_RZ[1]]

def arch_curve(i, y):
    """Height of the arch opening edge of axle i at station y (None outside the opening)."""
    d = abs(y - AXLES[i])
    if d >= ARCH_RY[i]:
        return None
    return TIRE_R[i] + ARCH_RZ[i] * math.sqrt(max(0.0, 1.0 - (d / ARCH_RY[i]) ** 2))

def arch_lower(y):
    lo = 0.156 + 0.088 * smoothstep((NOSE + 0.25 - y) / 0.25) + 0.072 * smoothstep((y - TAIL + 0.25) / 0.25)
    for i in range(2):
        z = arch_curve(i, y)
        if z is not None:
            lo = max(lo, z)
    return lo

def side(s, y, t):
    w, z, _, _ = sec(y)
    z0 = arch_lower(y)
    zz = z0 + (z - z0) * t
    u = float(np.clip((zz - 0.156) / max(0.02, z - 0.156), 0.0, 1.0))

    # Prominent G87 box-flare blisters around front & rear wheel arches
    f_arch = np.exp(-((y - AXLES[0]) / 0.44) ** 4)
    r_arch = np.exp(-((y - AXLES[1]) / 0.50) ** 4)
    arch = np.minimum(1.0, 0.85 * f_arch + 1.0 * r_arch)

    # Upper crisp BMW shoulder character crease around u ~ 0.84
    shoulder_crease = 0.011 * np.exp(-((u - 0.84) / 0.085) ** 2) * (0.45 + 0.55 * arch)
    # Muscular box-flare outward blister (flattens slightly at top of flare like real G87)
    box_flare = (0.018 * f_arch + 0.024 * r_arch) * smoothstep((u - 0.15) / 0.45) * (1.0 - 0.35 * (u ** 4))
    # Lower body tumblehome + deep sculpted lower door undercut between the wheel arches
    tumble = (0.058 + 0.014 * smoothstep(abs(y) - 1.80)) * ((1.0 - u) ** 2.6)
    upper_roll = 0.016 * (u ** 6)
    door_undercut = 0.032 * np.exp(-((u - 0.33) / 0.14) ** 2) * (1.0 - 0.85 * arch)

    # Clamp outer X so overall car width never exceeds OEM 1.887m (half = 0.9435m)
    xx = min(HALF - 0.0025, w + box_flare + shoulder_crease - tumble - upper_roll - door_undercut)
    yy = (y
          + nose_sweep(abs(xx)) * smoothstep((NOSE + 0.34 - y) / 0.34)
          - tail_sweep(abs(xx)) * smoothstep((y - (TAIL - 0.36)) / 0.36))
    return s * xx, yy, zz

def front(x, z, d=0.0):
    a = min(1.0, abs(x) / 0.845)
    zt = 0.794 + (0.752 - 0.794) * (a ** 2.15)
    lift = smoothstep((z - 0.62) / 0.195)
    zz = z + (zt - 0.815) * lift
    # Subtle lower chin forward protrusion + sleek upper nose contour
    chin_pull = -0.014 * smoothstep((0.26 - z) / 0.12)
    yy = NOSE + nose_sweep(abs(x)) + 0.016 * (((z - 0.54) / 0.32) ** 2) * (1.0 - lift) + chin_pull + d
    return x, yy, zz

def rear(x, z, d=0.0):
    a = min(1.0, abs(x) / 0.830)
    zt = 0.902 - 0.044 * (a ** 2.55)
    lift = smoothstep((z - 0.73) / 0.185)
    zz = z + (zt - 0.916) * lift
    yy = TAIL - tail_sweep(abs(x)) - 0.024 * (((z - 0.60) / 0.34) ** 2) * (1.0 - lift) - d
    return x, yy, zz

def octrect(x0, x1, z0, z1, cx=0.016, cz=0.015):
    return [[x0+cx,z0],[x1-cx,z0],[x1,z0+cz],[x1,z1-cz],[x1-cx,z1],[x0+cx,z1],[x0,z1-cz],[x0,z0+cz]]

def surf(B, name, fn, y0, y1, u0, u1, role=1, cat='panel', th=0.012, step=None, nu_scale=18):
    ys = sampler(y0, y1, step or B.step)
    us = np.linspace(u0, u1, max(3, int(np.ceil(abs(u1 - u0) * (nu_scale if B.lod == 'near' else 8))) + 1))
    B.sheet(name, role, 0, ys, us, fn, (0, 0, -th), (0, 0, 1), cat)

def crosspoly(B, name, role, pts, fn, depth, cat='panel', smooth=False):
    pts = np.asarray(pts, float)
    V = np.array([fn(x, z, 0.0) for x, z in pts])
    V2 = np.array([fn(x, z, depth) for x, z in pts])
    n = len(V)
    cen = pts.mean(0)
    V = np.vstack((V, [fn(*cen, 0.0)]))
    V2 = np.vstack((V2, [fn(*cen, depth)]))
    k = n + 1; F = []
    for i in range(n):
        j = (i + 1) % n
        F.extend([(i, j, n), (i + k, n + k, j + k), (j, i, i + k), (j, i + k, j + k)])
    B.add(name, role, 0, np.vstack((V, V2)), F, cat, smooth=smooth)

def ring(B, name, role, O, I, fn, depth=0.018, cat='panel', inner_push=0.008):
    """Closed 3D beveled perimeter frame around an intake/light opening."""
    O = np.array(O, float); I = np.array(I, float)
    n = len(O); assert len(I) == n
    # Front outer at d=0, front inner slightly recessed by inner_push for crisp 3D bevel catchlight!
    V = np.array(
        [fn(x, z, 0.0) for x, z in O]
        + [fn(x, z, inner_push) for x, z in I]
        + [fn(x, z, depth) for x, z in O]
        + [fn(x, z, depth + inner_push) for x, z in I]
    )
    F = []
    for j in range(n):
        k = (j + 1) % n
        a, b = j, k
        c, d = j + n, k + n
        e, f = j + 2 * n, k + 2 * n
        g, h = j + 3 * n, k + 3 * n
        F.extend([(a,b,d),(a,d,c),(e,h,f),(e,g,h),(b,a,e),(b,e,f),(c,d,h),(c,h,g)])
    B.add(name, role, 0, V, F, cat, smooth=True)

def patch_face(B, name, role, fn, x0, x1, z0, z1, d=0.0, cat='panel', th=0.016):
    U = sampler(x0, x1, 0.048 if B.lod == 'near' else 0.11)
    V = sampler(z0, z1, 0.032 if B.lod == 'near' else 0.068)
    sign = 1 if fn == front else -1
    B.sheet(name, role, 0, U, V, lambda x, z: fn(x, z, d), (0, sign * th, 0), (0, -sign, 0), cat)


def build_m_mirror(B, s, tag):
    """Authentic BMW M twin-horn aerodynamic wing mirror (lofted closed housing + horn winglet)."""
    # Swept curved lower stalk from A-pillar corner to mirror housing
    B.cylinder(tag + ' M mirror stalk', 3, 0,
               (s * 0.875, -0.505, 0.962), (s * 0.968, -0.495, 1.040),
               0.015, 'mirror', N=12 if B.lod == 'near' else 6, r_end=0.012)
    # Upper iconic M aero horn bridge pointing inward toward A-pillar
    B.cylinder(tag + ' M mirror aero horn', 1, 0,
               (s * 0.892, -0.515, 1.080), (s * 0.968, -0.485, 1.092),
               0.012, 'mirror', N=10 if B.lod == 'near' else 6, r_end=0.018)
    # Sculpted aerodynamic teardrop mirror cap (lofted along X from inner to outer tip)
    n_ang = 16 if B.lod == 'near' else 8
    ang = np.arange(n_ang) * TAU / n_ang
    ca, sa = np.cos(ang), np.sin(ang)
    # Sections along local X: (dx_from_0.97, y_center, z_center, ry_depth, rz_height)
    secs = [
        (-0.048, -0.495, 1.076, 0.038, 0.036),
        (-0.020, -0.490, 1.074, 0.062, 0.056),
        ( 0.020, -0.476, 1.070, 0.064, 0.054),
        ( 0.054, -0.458, 1.064, 0.046, 0.040),
        ( 0.072, -0.445, 1.060, 0.022, 0.020),
    ]
    rings = []
    for dx, yc, zc, ry, rz in secs:
        x = s * (0.972 + dx)
        # Teardrop cross-section: rounded leading edge (-Y), flatter mirror face (+Y)
        pts = []
        for c, sn in zip(ca, sa):
            yy = yc + (ry * 1.15 if c < 0 else ry * 0.78) * c
            zz = zc + rz * sn
            pts.append([x, yy, zz])
        rings.append(pts)
    B.loft_closed(tag + ' M mirror aero cap', 1, 0, rings, 'mirror', smooth=True)
    # Recessed reflective mirror glass on rear face (+Y)
    B.rounded_rect(tag + ' mirror optic', 6, 0, (s * 0.985, -0.422, 1.070), (0.105, 0.008, 0.078), 'y', 0.009, 'mirror')


def body(B):
    e = 0.0018
    # --- 1. HOOD & UPPER FRONT FENDERS ---
    surf(B, 'Bonnet', hood, NOSE, -0.618, -0.804, 0.804, role=1, cat='panel', th=0.012,
         step=0.055 if B.lod == 'near' else 0.19, nu_scale=20)
    for s in [-1, 1]:
        a, b = sorted([s * 0.809, s])
        surf(B, ('L' if s < 0 else 'R') + ' front fender upper', hood, NOSE, -0.618, a, b,
             role=1, cat='panel', th=0.012, step=0.058 if B.lod == 'near' else 0.19, nu_scale=10)
        # Dark recessed hood shutline backing strip under the 3mm seam
        a2, b2 = sorted([s * 0.798, s * 0.815])
        surf(B, ('L' if s < 0 else 'R') + ' hood shutline backing',
             lambda y, u: (hood(y, u)[0], hood(y, u)[1], hood(y, u)[2] - 0.006),
             NOSE + 0.04, -0.625, a2, b2, role=14, cat='trim', th=0.004,
             step=0.14 if B.lod == 'near' else 0.35, nu_scale=4)

    # --- 2. SIDE SHEET METAL, BOX-FLARE FENDERS, ROLLED ARCH LIPS & SHUTLINES ---
    special = []
    for i, a in enumerate(AXLES):
        for k in range(-16 if B.lod == 'near' else -10, (17 if B.lod == 'near' else 11)):
            n = 16 if B.lod == 'near' else 10
            special.append(a + ARCH_RY[i] * k / n)
        for dd in (-ARCH_RY[i] - 0.03, ARCH_RY[i] + 0.03, -ARCH_RY[i] - 0.07, ARCH_RY[i] + 0.07):
            special.append(a + dd)
    nt_side = 14 if B.lod == 'near' else 4
    t_vals = np.linspace(0.0, 1.0, nt_side)
    for s in [-1, 1]:
        tag = 'L' if s < 0 else 'R'
        for name, a, b in [('front fender', NOSE, -0.578 - e), ('door', -0.578 + e, 0.91 - e), ('rear quarter', 0.91 + e, TAIL)]:
            B.sheet(tag + ' ' + name + ' closed side skin', 1, 0,
                    sampler(a, b, B.step, special), t_vals,
                    lambda y, t: side(s, y, t), (-s * 0.011, 0, 0), (s, 0, 0), 'panel')

        # Dark recessed vertical door shutline strips behind the panel gaps
        for y_gap, gname in [(-0.578, 'front door shutline'), (0.910, 'rear door shutline')]:
            B.sheet(tag + ' ' + gname, 14, 0,
                    np.array([y_gap - 0.007, y_gap + 0.007]), np.linspace(0.06, 0.98, 7 if B.lod == 'near' else 4),
                    lambda y, t: (side(s, y, t)[0] - s * 0.0085, side(s, y, t)[1], side(s, y, t)[2]),
                    (-s * 0.004, 0, 0), (s, 0, 0), 'trim')


        # Fuel filler door seam on right rear quarter
        if s > 0 and B.lod == 'near':
            B.rounded_rect('R fuel filler door', 1, 0, (width(1.58) - 0.006, 1.58, 0.955), (0.008, 0.145, 0.115), 'x', 0.018, 'trim')

        # ROLLED WHEEL ARCH LIPS + DARK WHEELHOUSE LINERS (strictly outside wheel-sweep envelope!)
        for i, Y in enumerate(AXLES):
            RY = ARCH_RY[i]; RZ = ARCH_RZ[i]
            n_arc = 40 if B.lod == 'near' else 16
            # parameter a: 0 at rear edge, pi at front edge of the opening
            ang_arc = np.linspace(0.03, np.pi - 0.03, n_arc)
            def edge(a, grow_y=0.0, grow_z=0.0):
                return (Y + (RY + grow_y) * math.cos(a), TIRE_R[i] + (RZ + grow_z) * math.sin(a))
            # Rolled body-coloured lip: starts on the outer skin edge and rolls inward.
            def arch_lip(a, v, i=i, Y=Y):
                yy, zz = edge(a, 0.002, 0.002)
                p_out = side(s, yy, 0.0)
                return (p_out[0] - s * (0.002 + 0.020 * v), yy, zz + 0.004 * v)
            B.sheet(tag + ' rolled arch lip ' + str(i), 1, 0, ang_arc, np.linspace(0.0, 1.0, 3),
                    arch_lip, (0, 0, 0.005), (0, 0, -1), 'panel')

            # Satin-dark wheel arch liner: from just behind the lip inward to the inner wall.
            def liner(a, t, i=i, Y=Y):
                yy, zz = edge(a, 0.006, 0.006)
                x_out = abs(side(s, yy, 0.0)[0]) - 0.020
                return s * (0.440 + (x_out - 0.440) * (1.0 - t)), yy, zz
            B.sheet(tag + ' wheel arch liner ' + str(i), 5, 0, ang_arc,
                    np.linspace(0, 1, 4 if B.lod == 'near' else 3),
                    liner, (0, 0, 0.005), (0, 0, -1), 'wheelhouse')

            def inner(a, t, i=i, Y=Y):
                yy, zz = edge(a, 0.006, 0.006)
                return s * 0.436, yy, 0.16 + (zz - 0.16) * t
            B.sheet(tag + ' wheelhouse inner ' + str(i), 19, 0, ang_arc,
                    np.linspace(0, 1, 3), inner, (-s * 0.008, 0, 0), (s, 0, 0), 'wheelhouse')
        # Sculpted M Performance gloss-black rocker skirt + rear aero winglet blade
        def rocker(y, t):
            a = side(s, y, 0.02 + 0.10 * t)
            flare = 0.008 + 0.006 * smoothstep((y - 0.55) / 0.35)
            return a[0] + s * flare * (1.0 - 0.4 * t), a[1], a[2]
        B.sheet(tag + ' M rocker skirt', 3, 0, sampler(-0.895, 0.925, B.step), np.linspace(0, 1, 4),
                rocker, (-s * 0.014, 0, 0), (s, 0, 0), 'trim')
        B.rounded_rect(tag + ' rocker aero blade', 3, 0, (s * (width(0.86) - 0.028), 0.86, 0.22), (0.014, 0.085, 0.085), 'x', 0.004, 'trim')

        # Flush sculpted door handle
        hx = side(s, 0.48, 0.84)[0]
        B.rounded_rect(tag + ' flush door handle base', 14, 0, (hx - s * 0.010, 0.48, 0.865), (0.016, 0.168, 0.036), 'x', 0.006, 'trim')
        B.rounded_rect(tag + ' door handle', 1, 0, (hx + s * 0.001, 0.48, 0.867), (0.014, 0.128, 0.025), 'x', 0.005, 'trim')

    # --- 3. GREENHOUSE, ROOF, CARBON CHANNELS, SHARK-FIN ANTENNA & M MIRRORS ---
    canopy_st = np.array([
        [-0.618, 0.786, 1.015], [-0.46, 0.756, 1.068], [-0.08, 0.684, 1.326],
        [ 0.12,  0.658, 1.388], [ 0.40, 0.658, 1.403], [ 0.68, 0.664, 1.389],
        [ 0.90,  0.678, 1.337], [ 1.16, 0.702, 1.224], [ 1.44, 0.738, 1.094],
        [ 1.64,  0.792, 1.015], [TAIL,  0.822, 0.902],
    ])
    def can(y):
        return pchip_eval(canopy_st[:, 0], canopy_st[:, 1:], y)
    def roof(y, u):
        w, z = can(y)
        x = u * w
        yy = y - tail_sweep(abs(x)) * smoothstep((y - (TAIL - 0.36)) / 0.36)
        # Subtle BMW M double-bubble roof contour on roof section
        roof_mask = smoothstep((y - 0.15) / 0.12) * smoothstep((0.86 - y) / 0.12)
        bubble = -0.005 * roof_mask * np.exp(-((abs(u)) / 0.22) ** 2)
        return x, yy, z - 0.043 * (abs(u) ** 2.55) + bubble

    def side_glass(s, y, v):
        w, z = can(y)
        outer = width(y) - 0.015
        return s * (outer * (1.0 - v) + w * v), y, shoulder(y) * (1.0 - v) + (z - 0.043) * v

    surf(B, 'Front windscreen', roof, -0.618, 0.12, -0.928, 0.928, 2, 'glass', 0.010, step=0.055 if B.lod == 'near' else 0.18)
    for sg in [-1, 1]:
        u0, u1 = sorted([sg * 0.930, sg])
        surf(B, 'Painted outer windshield rail', roof, -0.618, 0.12, u0, u1, 1, 'panel', 0.012, nu_scale=6)
    # Gloss-dark M Carbon Roof center panel + body-colored roof rails!
    surf(B, 'M Carbon roof center', roof, 0.122, 0.878, -0.84, 0.84, 3, 'panel', 0.010, step=0.060 if B.lod == 'near' else 0.19)
    for sg in [-1, 1]:
        u0, u1 = sorted([sg * 0.845, sg])
        surf(B, ('L' if sg < 0 else 'R') + ' roof painted rail', roof, 0.122, 0.878, u0, u1, 1, 'panel', 0.010, nu_scale=5)
    # BMW Shark-fin roof antenna
    if B.lod == 'near':
        B.loft_closed('Shark fin roof antenna', 3, 0, [
            [[0.0, 0.70, 1.375], [0.014, 0.78, 1.365], [0.0, 0.85, 1.352], [-0.014, 0.78, 1.365]],
            [[0.0, 0.74, 1.402], [0.008, 0.80, 1.400], [0.0, 0.845, 1.396], [-0.008, 0.80, 1.400]],
            [[0.0, 0.79, 1.418], [0.003, 0.82, 1.417], [0.0, 0.842, 1.414], [-0.003, 0.82, 1.417]],
        ], 'trim', smooth=True)

    surf(B, 'Rear window', roof, 0.880, 1.638, -0.828, 0.828, 2, 'glass', 0.010, step=0.060 if B.lod == 'near' else 0.19)
    for sg in [-1, 1]:
        u0, u1 = sorted([sg * 0.830, sg])
        surf(B, 'Painted C pillar upper buttress', roof, 0.880, 1.638, u0, u1, 1, 'panel', 0.012, nu_scale=6)
    surf(B, 'Trunk lid', roof, 1.64, TAIL, -1.0, 1.0, 1, 'panel', 0.014, step=0.055 if B.lod == 'near' else 0.18)

    # Gloss-black M Performance Trunk Lip Spoiler (ducktail)
    def spoiler_fn(y, u):
        x, yy, zz = roof(y, u * 0.90)
        t = smoothstep((y - 2.25) / 0.105)
        return x, yy + 0.006 * t, zz + 0.004 + 0.024 * t * (1.0 - 0.18 * (u ** 4))
    surf(B, 'M trunk lip spoiler', spoiler_fn, 2.245, TAIL - 0.003, -1.0, 1.0, 3, 'trim', 0.011,
         step=0.035 if B.lod == 'near' else 0.10, nu_scale=14)

    for s in [-1, 1]:
        tag = 'L' if s < 0 else 'R'
        for name, a, b, role, cat in [
            ('A pillar', -0.618, -0.52, 1, 'panel'),
            ('Door glass', -0.518, 0.67, 2, 'glass'),
            ('B pillar', 0.672, 0.744, 3, 'trim'),
            ('Rear quarter glass', 0.746, 1.09, 2, 'glass'),
            ('C pillar sail', 1.092, 1.638, 1, 'panel'),
            ('Rear shoulder deck', 1.64, TAIL, 1, 'panel'),
        ]:
            B.sheet(tag + ' ' + name, role, 0, sampler(a, b, B.step), np.linspace(0, 1, 9 if B.lod == 'near' else 5),
                    lambda y, v: side_glass(s, y, v), (-s * 0.010, 0, 0), (s, 0, 0), cat)
        # Shadowline gloss-black window surround trim
        for label, v0, v1 in [('lower', 0.0, 0.030), ('upper', 0.962, 1.0)]:
            B.sheet(tag + ' shadowline ' + label + ' trim', 3, 0, sampler(-0.52, 1.10, B.step), np.linspace(v0, v1, 3),
                    lambda y, v: np.array(side_glass(s, y, v)) + [s * 0.003, 0, 0.001], (-s * 0.006, 0, 0), (s, 0, 0), 'trim')
        build_m_mirror(B, s, tag)

    CONTINUOUS = True
    # --- 4. G87 FRONT FASCIA (FRAMELESS KIDNEYS, SCULPTED HEADLIGHTS, 3-BOX INTAKES, SPLITTER) ---
    for s in [-1, 1]:
        def xyz(x, z, d=0.0):
            return front(s * x, z, d)
        # Frameless G87 horizontal kidney grille (beveled outer paint + gloss-black inner frame + 4 aero slats)
        outer = octrect(0.007, 0.432, 0.606, 0.798, 0.006, 0.006)
        inner = [[0.036, 0.620], [0.398, 0.622], [0.416, 0.652], [0.412, 0.758], [0.382, 0.788], [0.056, 0.788], [0.032, 0.758], [0.030, 0.648]]
        if not CONTINUOUS: ring(B, 'Frameless angular kidney perimeter', 1, outer, inner, xyz, 0.020, 'panel', inner_push=0.010)
        # Gloss-black inner kidney bezel
        if CONTINUOUS and s < 0:
            inner = [[x, (z - 0.0015 if abs(z - 0.788) < 1e-9 else z)] for x, z in inner]
        inner2 = (np.array(inner) * 0.92 + np.mean(inner, axis=0) * 0.08).tolist()
        ring(B, 'Kidney gloss-black inner lip', 3, inner, inner2, lambda x, z, d: xyz(x, z, 0.010 + d), 0.018, 'intake', inner_push=0.006)
        crosspoly(B, 'Kidney recessed radiator back', 16, inner2, lambda x, z, d: xyz(x, z, 0.058 + d), 0.014, 'intake')
        for k in range(4):
            z = 0.648 + k * 0.032
            patch_face(B, 'Horizontal kidney slat', 3, front, *sorted([s * 0.058, s * 0.386]), z, z + 0.011, 0.024, 'intake', 0.022)

        # G87 Headlights: sculpted swept aperture, dark housing, twin projector optics, crisp DRL chevron, amber marker
        OUT = octrect(0.434, 0.862, 0.602, 0.798, 0.008, 0.008)
        IN = [[0.464, 0.646], [0.812, 0.626], [0.844, 0.652], [0.838, 0.742], [0.806, 0.774], [0.488, 0.762], [0.452, 0.736], [0.450, 0.672]]
        if not CONTINUOUS: ring(B, 'Front painted headlamp aperture', 1, OUT, IN, xyz, 0.018, 'panel', inner_push=0.010)
        crosspoly(B, 'Headlight dark housing', 14, IN, lambda x, z, d: xyz(x, z, 0.044 + d), 0.010, 'light')
        P_lens = np.array(IN) * 0.97 + np.mean(IN, axis=0) * 0.03
        crosspoly(B, 'Headlight outer tinted optic', 15, P_lens, lambda x, z, d: xyz(x, z, 0.016 + d), 0.006, 'light', smooth=True)
        # Crisp G87 single-chevron / L-bar LED DRL signature
        for p, q in [((0.476, 0.734), (0.506, 0.662)), ((0.506, 0.662), (0.642, 0.652)), ((0.642, 0.652), (0.692, 0.716))]:
            B.cylinder('LED DRL strip', 8, 0, xyz(*p, 0.010), xyz(*q, 0.010), 0.0085, 'light', N=8 if B.lod == 'near' else 5)
        # Main bi-LED projector with chrome bezel ring
        B.rounded_rect('LED projector shroud', 6, 0, xyz(0.748, 0.706, 0.024), (0.092, 0.016, 0.072), 'y', 0.016, 'light')
        B.rounded_rect('LED projector lens', 8, 0, xyz(0.748, 0.706, 0.014), (0.068, 0.012, 0.052), 'y', 0.014, 'light')
        # Outer amber turn/corner marker LED
        B.rounded_rect('Amber corner marker', 13, 0, xyz(0.822, 0.692, 0.014), (0.022, 0.012, 0.058), 'y', 0.005, 'light')

        # Lower squared G87 corner cooling intake + gloss-black inner duct frame
        x0, x1, z0, z1 = 0.437, 0.858, 0.232, 0.602
        outer_c = octrect(x0, x1, z0, z1, 0.006, 0.006)
        inner_c = octrect(x0 + 0.034, x1 - 0.038, z0 + 0.042, z1 - 0.038, 0.026, 0.020)
        if not CONTINUOUS: ring(B, 'Painted lower corner intake frame', 1, outer_c, inner_c, xyz, 0.026, 'panel', inner_push=0.012)
        inner_c2 = octrect(x0 + 0.048, x1 - 0.052, z0 + 0.054, z1 - 0.050, 0.020, 0.016)
        ring(B, 'Corner intake gloss-black duct', 3, inner_c, inner_c2, lambda x, z, d: xyz(x, z, 0.012 + d), 0.022, 'intake', inner_push=0.008)
        crosspoly(B, 'Inset corner cooling channel', 16, inner_c2, lambda x, z, d: xyz(x, z, 0.072 + d), 0.020, 'intake')
        for k in range(3):
            z = 0.315 + 0.075 * k
            patch_face(B, 'Lower intake blade', 3, front, *sorted([s * (x0 + 0.068), s * (x1 - 0.068)]), z, z + 0.012, 0.038, 'intake')

    # Broad central lower rectangular cooling intake
    O_mid = octrect(-0.435, 0.435, 0.232, 0.604, 0.007, 0.007)
    I_mid = octrect(-0.390, 0.390, 0.272, 0.564, 0.030, 0.024)
    if not CONTINUOUS:
        ring(B, 'True broad central lower intake surround', 1, O_mid, I_mid, front, 0.026, 'panel', inner_push=0.012)
    I_mid2 = octrect(-0.376, 0.376, 0.284, 0.552, 0.024, 0.018)
    ring(B, 'Central lower intake gloss-black duct', 3, I_mid, I_mid2, lambda x, z, d: front(x, z, 0.012 + d), 0.022, 'intake', inner_push=0.008)
    crosspoly(B, 'Deep central lower radiator', 16, I_mid2, lambda x, z, d: front(x, z, 0.082 + d), 0.020, 'intake')
    for k in range(4):
        z = 0.300 + 0.062 * k
        patch_face(B, 'Central lower horizontal grill blade', 3, front, -0.358, 0.358, z, z + 0.010, 0.040, 'intake')

    if not CONTINUOUS:
        patch_face(B, 'Front center narrow painted partition', 1, front, -0.012, 0.012, 0.606, 0.798, 0.0)
    if not CONTINUOUS:
        patch_face(B, 'Front nose bonnet lip', 1, front, -0.858, 0.858, 0.796, 0.816, 0.002)

    if CONTINUOUS:
        outer_f = [(-0.840, 0.232), (0.840, 0.232), (0.858, 0.250), (0.866, 0.420), (0.866, 0.600), (0.862, 0.760),
                   (0.850, 0.800), (0.820, 0.816), (-0.820, 0.816), (-0.850, 0.800), (-0.862, 0.760), (-0.866, 0.600),
                   (-0.866, 0.420), (-0.858, 0.250)]
        holes_f = []
        kin_in = [[0.036, 0.620], [0.398, 0.622], [0.416, 0.652], [0.412, 0.758], [0.382, 0.788], [0.056, 0.788], [0.032, 0.758], [0.030, 0.648]]
        # Left kidney top sits 1.5 mm lower so the two kidney tops are not collinear;
        # Blender tessellation otherwise emits a zero-area triangle across them.
        kin_in_L = [[x, (z - 0.0015 if abs(z - 0.788) < 1e-9 else z)] for x, z in kin_in]
        hl_in = [[0.464, 0.646], [0.812, 0.626], [0.844, 0.652], [0.838, 0.742], [0.806, 0.774], [0.488, 0.762], [0.452, 0.736], [0.450, 0.672]]
        cor_in = octrect(0.437 + 0.034, 0.858 - 0.038, 0.232 + 0.042, 0.602 - 0.038, 0.026, 0.020)
        for sx in (1, -1):
            kin = kin_in if sx > 0 else kin_in_L
            for poly in (kin, hl_in, cor_in):
                holes_f.append([(sx * x, z) for x, z in poly])
        holes_f.append([tuple(q) for q in octrect(-0.390, 0.390, 0.272, 0.564, 0.030, 0.024)])
        bumper_skin(B, 'Front bumper continuous painted skin', outer_f, holes_f, front, +1,
                    depth=0.05, max_edge=0.16 if B.lod == 'near' else 0.28)
    # Sculpted gloss-black M front chin splitter
    patch_face(B, 'Black lower front splitter', 3, front, -0.840, 0.840, 0.148, 0.232, 0.008, 'bumper', 0.026)
    # Exact Front License Plate (role=28, 4 verts, 2 tris)
    B.rounded_rect('Front registration frame', 27, 0, (0, NOSE - 0.013, 0.572), (0.424, 0.021, 0.134), 'y', 0.003, 'registration')
    B.plate('Front registration UV', (0, NOSE - 0.025, 0.572), -1)

    # --- 5. G87 REAR FASCIA (3D TAILLIGHTS, VERTICAL REFLECTORS, DEEP DIFFUSER, STAGGERED QUAD EXHAUST) ---
    if not CONTINUOUS:
        patch_face(B, 'Trunk back main upper', 1, rear, -0.822, 0.822, 0.832, 0.916, 0.001)
    if not CONTINUOUS:
        patch_face(B, 'Trunk back below plate', 1, rear, -0.400, 0.400, 0.588, 0.832, 0.014)
    if not CONTINUOUS:
        patch_face(B, 'Rear middle paint bumper', 1, rear, -0.850, 0.850, 0.428, 0.588, 0.0)
    patch_face(B, 'Rear plate recess dark', 14, rear, -0.228, 0.228, 0.636, 0.772, -0.002, 'registration')
    # Exact Rear License Plate (role=28, 4 verts, 2 tris)
    B.rounded_rect('Rear registration frame', 27, 0, (0, TAIL - 0.008, 0.702), (0.424, 0.024, 0.134), 'y', 0.004, 'registration')
    B.plate('Rear registration UV', (0, TAIL + 0.006, 0.702), 1)

    for s in [-1, 1]:
        def rr(x, z, d=0.0):
            return rear(s * x, z, d)
        O_tl = octrect(0.401, 0.849, 0.588, 0.832, 0.004, 0.004)
        I_tl = [[0.416, 0.652], [0.758, 0.616], [0.836, 0.642], [0.840, 0.738], [0.794, 0.804], [0.490, 0.788], [0.414, 0.745], [0.408, 0.678]]
        if not CONTINUOUS:         ring(B, 'Rear quarter lamp perimeter', 1, O_tl, I_tl, rr, 0.018, 'panel', inner_push=0.009)
        crosspoly(B, 'Rear lamp black housing', 14, I_tl, lambda x, z, d: rr(x, z, 0.028 + d), 0.012, 'light')
        P_tl = np.asarray(I_tl) * 0.96 + np.mean(I_tl, axis=0) * 0.04
        crosspoly(B, 'Rear smoke light glass', 14, P_tl, lambda x, z, d: rr(x, z, 0.015 + d), 0.006, 'light', smooth=True)
        # Signature G87 3D L-kink red LED light blades + white reverse bar
        for p, q in [((0.436, 0.704), (0.594, 0.712)), ((0.594, 0.712), (0.698, 0.772)), ((0.698, 0.772), (0.788, 0.744)), ((0.788, 0.744), (0.788, 0.668))]:
            B.cylinder('Red kink tail LED', 9, 0, rr(*p, 0.004), rr(*q, 0.004), 0.0095, 'light', N=8 if B.lod == 'near' else 5)
        B.cylinder('White reverse LED bar', 8, 0, rr(0.452, 0.674, 0.006), rr(0.562, 0.676, 0.006), 0.0065, 'light', N=6)
        # Iconic G87 VERTICAL rear bumper reflector pocket on outboard corner!
        B.rounded_rect('Rear vertical reflector pocket', 14, 0, rr(0.776, 0.496, 0.004), (0.042, 0.014, 0.128), 'y', 0.004, 'trim')
        B.rounded_rect('Rear vertical red reflector', 9, 0, rr(0.776, 0.496, -0.002), (0.022, 0.010, 0.106), 'y', 0.003, 'light')


    if CONTINUOUS:
        outer_r = [(-0.850, 0.428), (0.850, 0.428), (0.856, 0.600), (0.850, 0.800), (0.830, 0.900), (0.800, 0.916),
                   (-0.800, 0.916), (-0.830, 0.900), (-0.850, 0.800), (-0.856, 0.600)]
        tl_in = [[0.416, 0.652], [0.758, 0.616], [0.836, 0.642], [0.840, 0.738], [0.794, 0.804], [0.490, 0.788], [0.414, 0.745], [0.408, 0.678]]
        holes_r = [[(sx * x, z) for x, z in tl_in] for sx in (1, -1)]
        holes_r.append([(-0.228, 0.636), (0.228, 0.636), (0.228, 0.772), (-0.228, 0.772)])
        bumper_skin(B, 'Rear bumper continuous painted skin', outer_r, holes_r, rear, -1,
                    depth=0.05, max_edge=0.17 if B.lod == 'near' else 0.30)
    # Aggressive sculpted rear diffuser + 4 aero fins + 4 staggered beveled M quad exhaust tips
    patch_face(B, 'Rear diffuser base', 3, rear, -0.818, 0.818, 0.168, 0.428, 0.018, 'bumper', 0.020)
    for s in [-1, 1]:
        for x in [0.16, 0.34, 0.48]:
            B.box('Diffuser vertical fin', 19, 0, (s * x, 2.24, 0.235), (0.018, 0.185, 0.140), 'bumper')
        for idx_ex, (x_ex, y_tip) in enumerate([(0.568, 2.356), (0.678, 2.344)]):
            N_ex = 24 if B.lod == 'near' else 12
            th = np.arange(N_ex) * TAU / N_ex
            V_ex = []; F_ex = []
            # Beveled thicker M quad exhaust tip (r_out=0.050, r_in=0.042)
            for yy, r in [(2.230, 0.050), (y_tip - 0.006, 0.050), (y_tip, 0.046), (y_tip - 0.004, 0.041), (2.230, 0.041)]:
                V_ex.extend([[s * x_ex + r * math.cos(a), yy, 0.252 + r * math.sin(a)] for a in th])
            n_r = 5
            for k in range(n_r):
                j = (k + 1) % n_r
                for n in range(N_ex):
                    m = (n + 1) % N_ex
                    F_ex.extend([[k*N_ex+n, k*N_ex+m, j*N_ex+m], [k*N_ex+n, j*N_ex+m, j*N_ex+n]])
            B.add('Quad exhaust tip ' + str(idx_ex), 6, 0, V_ex, F_ex, 'exhaust')
            B.cylinder('Exhaust dark bore ' + str(idx_ex), 14, 0, (s * x_ex, 2.228, 0.252), (s * x_ex, 2.290, 0.252), 0.039, 'exhaust', N=10 if B.lod == 'near' else 6)

    # --- 6. UNDERBODY, CHASSIS, ENGINE & INTERIOR (lean & clean) ---
    B.box('Underfloor central', 19, 0, (0, 0.0, 0.137), (1.0, 4.0, 0.028), 'underbody')
    for s in [-1, 1]:
        B.box('Inner chassis rail', 3, 0, (s * 0.415, -0.03, 0.215), (0.045, 3.8, 0.119), 'chassis')
    B.box('Front inline six engine', 3, 0, (0, -1.25, 0.59), (0.48, 0.88, 0.46), 'engine')
    B.box('Transmission', 3, 0, (0, -0.10, 0.29), (0.38, 0.85, 0.26), 'engine')
    if B.lod == 'far': return
    B.rounded_rect('Dashboard', 3, 0, (0, -0.42, 0.865), (1.34, 0.30, 0.22), 'y', 0.030, 'interior')
    B.rounded_rect('Curved dual-display bezel', 14, 0, (-0.22, -0.27, 1.015), (0.72, 0.052, 0.14), 'y', 0.011, 'interior')
    B.rounded_rect('Curved dual display', 15, 0, (-0.22, -0.237, 1.015), (0.69, 0.009, 0.111), 'y', 0.006, 'interior')
    for s in [-1, 1]:
        B.rounded_rect('Front seat cushion', 5, 0, (s * 0.36, 0.255, 0.385), (0.44, 0.43, 0.164), 'z', 0.038, 'interior')
        B.rounded_rect('Front seat back', 5, 0, (s * 0.36, 0.49, 0.715), (0.435, 0.19, 0.594), 'y', 0.055, 'interior')
        B.rounded_rect('Headrest', 5, 0, (s * 0.36, 0.535, 1.045), (0.24, 0.115, 0.146), 'y', 0.034, 'interior')
    B.rounded_rect('Rear bench cushion', 5, 0, (0, 1.22, 0.45), (1.26, 0.42, 0.156), 'z', 0.038, 'interior')
    B.rounded_rect('Rear bench back', 5, 0, (0, 1.44, 0.71), (1.26, 0.16, 0.44), 'y', 0.04, 'interior')
    B.rounded_rect('Center tunnel console', 3, 0, (0, 0.10, 0.48), (0.26, 0.84, 0.22), 'y', 0.035, 'interior')
    B.rounded_rect('Gear selector', 3, 0, (0, -0.13, 0.64), (0.074, 0.089, 0.11), 'z', 0.015, 'interior')
    # Steering wheel
    pivot = np.array([-0.34, -0.20, 0.897])
    n_sw = 28 if B.lod == 'near' else 16; m_sw = 6 if B.lod == 'near' else 4
    V_sw = []; F_sw = []
    for t in np.arange(n_sw) * TAU / n_sw:
        rvec = np.array([math.cos(t), -0.30 * math.sin(t), 0.95394 * math.sin(t)])
        ax = np.array([0.0, 0.95394, 0.30])
        for a in np.arange(m_sw) * TAU / m_sw:
            V_sw.append((pivot + (0.168 + 0.014 * math.cos(a)) * rvec + 0.014 * math.sin(a) * ax).tolist())
    for i in range(n_sw):
        k = (i + 1) % n_sw
        for j in range(m_sw):
            l = (j + 1) % m_sw
            F_sw.extend([[i*m_sw+j, k*m_sw+j, k*m_sw+l], [i*m_sw+j, k*m_sw+l, i*m_sw+l]])
    B.add('Steering wheel leather ring', 3, 0, V_sw, F_sw, 'interior')
    for t in [0, np.pi, 1.5 * np.pi]:
        B.cylinder('Steering wheel spoke', 7, 0, pivot, pivot + 0.155 * np.array([math.cos(t), -0.30 * math.sin(t), 0.95394 * math.sin(t)]), 0.017, 'interior', N=6)
    B.rounded_rect('Steering wheel airbag', 3, 0, pivot, (0.128, 0.054, 0.118), 'y', 0.019, 'interior')


def wheels(B):
    """Forza-grade BMW Style 930M forged staggered 19/20-inch double-spoke wheels & M Compound brakes.
    Preserves exact OEM radii (0.33755/0.33950m), widths (0.275/0.285m), pivots, and all mechanical-qa clearances.
    """
    for axle in [0, 1]:
        R = TIRE_R[axle]
        w = TW[axle]
        rw = [0.2413, 0.2667][axle] / 2.0
        rim = [0.2413, 0.2540][axle]  # 19" front / 20" rear
        dr = [0.190, 0.185][axle]     # 380mm / 370mm M compound rotors
        th = [0.036, 0.028][axle]
        N = 44 if B.lod == 'near' else 20
        # Deeper concave dish on rear 20" wheel
        concavity = 0.038 if axle == 0 else 0.052

        for idx, s in enumerate([-1, 1]):
            g = 1 + axle * 2 + idx
            f = g + 4
            x = s * CX[axle]; Y = AXLES[axle]; Z = R
            p = [x, Y, Z]
            tag = ['FL', 'FR', 'RL', 'RR'][g - 1]

            # Smooth rounded Michelin PS4S tire profile (exact max radius R and width w)
            if B.lod == 'near':
                profile = [
                    (-w/2, rim + 0.020), (-w/2, R * 0.87), (-w * 0.485, R * 0.935),
                    (-w * 0.43, R * 0.974), (-w * 0.34, R * 0.994), (-w * 0.20, R),
                    (0.0, R), (w * 0.20, R), (w * 0.34, R * 0.994),
                    (w * 0.43, R * 0.974), (w * 0.485, R * 0.935), (w/2, R * 0.87),
                    (w/2, rim + 0.020), (w * 0.43, rim - 0.001), (-w * 0.43, rim - 0.001),
                ]
            else:
                profile = [
                    (-w/2, rim + 0.022), (-w/2, R * 0.90), (-w * 0.40, R * 0.972),
                    (-w * 0.25, R), (w * 0.25, R), (w * 0.40, R * 0.972),
                    (w/2, R * 0.90), (w/2, rim + 0.022), (w * 0.42, rim - 0.001), (-w * 0.42, rim - 0.001),
                ]
            B.lathe(tag + ' tyre', 10, g, p, profile, N, 'wheel')

            # Sculpted bi-color hollow rim barrel: dark gunmetal inner barrel (role=12) + polished outer machined lip (role=6)
            # Keep inner barrel min radius >= rim - 0.028 so barrel_caliper_gap stays safely > 5mm!
            barrel_prof = [
                (-rw, rim + 0.005), (-rw + 0.008, rim + 0.009), (-rw + 0.018, rim - 0.001),
                (rw - 0.018, rim - 0.001), (rw - 0.008, rim + 0.009), (rw, rim + 0.005),
                (rw, rim - 0.018), (rw - 0.014, rim - 0.026), (-rw + 0.014, rim - 0.026), (-rw, rim - 0.018),
            ]
            B.lathe(tag + ' hollow rim barrel', 3, g, p, barrel_prof, N, 'wheel')
            # Bright diamond-cut outer rim lip ring
            lip_prof = [
                (s * (rw - 0.012), rim - 0.012), (s * (rw + 0.002), rim - 0.006),
                (s * (rw + 0.002), rim + 0.005), (s * (rw - 0.009), rim + 0.009),
                (s * (rw - 0.015), rim - 0.004),
            ]
            B.lathe(tag + ' rim diamond-cut lip', 6, g, p, lip_prof, N, 'wheel')

            # 10 SCULPTED 3D BI-COLOR 930M Y-SPLIT TWIN SPOKES (5 V-pairs)
            # Lofted with crisp chamfered diamond-cut outer face (role=6) + recessed dark inner spoke web!
            r_steps = np.linspace(0.064, rim - 0.012, 7 if B.lod == 'near' else 3)
            for j in range(5):
                a_base = j * TAU / 5.0
                for side_sp in [-1, 1]:
                    rings = []
                    for r in r_steps:
                        t = (r - 0.064) / (rim - 0.076)
                        # Authentic 930M forged Y-split: bold muscular twin spokes splitting cleanly from hub to rim!
                        ang_c = a_base + side_sp * (0.062 + 0.148 * (t ** 1.55))
                        # Real-world 930M spoke half-width: ~8.5mm near hub tapering to ~6.2mm at rim
                        w_m = 0.0085 * (1.0 - 0.27 * t)
                        w_ang = w_m / max(r, 0.06)
                        # True concave dish curve from recessed hub out to rim lip
                        x_face = x + s * (rw - 0.013 - concavity * ((1.0 - t) ** 1.65))
                        depth = 0.020 + 0.007 * (1.0 - t)
                        # 6-point chamfered forged spoke cross-section (crisp diamond-cut flat outer face + tapered back)
                        sec_pts = []
                        for da, dx_off in [
                            (-w_ang * 0.78, 0.0),
                            ( w_ang * 0.78, 0.0),
                            ( w_ang * 1.05, -s * 0.005),
                            ( w_ang * 0.58, -s * depth),
                            (-w_ang * 0.58, -s * depth),
                            (-w_ang * 1.05, -s * 0.005),
                        ]:
                            aa = ang_c + da
                            sec_pts.append([x_face + dx_off, Y + r * math.cos(aa), Z + r * math.sin(aa)])
                        rings.append(sec_pts)
                    B.loft_closed(tag + f' 930M forged spoke {j}-{side_sp}', 6, g, rings, 'wheel', p, smooth=True)

            # Sculpted concave center hub bowl (dark inner pocket + machined outer collar + BMW cap + 5 recessed chrome lugs)
            hub_x_out = rw - 0.014 - concavity
            B.lathe(tag + ' hub flange', 3, g, p, [
                (s * (hub_x_out - 0.028), 0.032), (s * (hub_x_out - 0.028), 0.078),
                (s * (hub_x_out + 0.004), 0.074), (s * (hub_x_out - 0.004), 0.034),
            ], N // 2, 'hub')
            # Center cap + chrome ring
            B.cylinder(tag + ' central cap', 3, g, [x + s * (hub_x_out - 0.006), Y, Z], [x + s * (hub_x_out + 0.005), Y, Z], 0.033, 'wheel', p, N=N // 2)
            B.lathe(tag + ' central cap ring', 6, g, p, [
                (s * (hub_x_out + 0.001), 0.031), (s * (hub_x_out + 0.006), 0.033),
                (s * (hub_x_out + 0.006), 0.036), (s * (hub_x_out + 0.001), 0.036),
            ], N // 2, 'wheel')
            if B.lod == 'near':
              for j in range(5):
                a_lug = j * TAU / 5.0 + TAU / 10.0
                yy = Y + 0.052 * math.cos(a_lug)
                zz = Z + 0.052 * math.sin(a_lug)
                B.cylinder(tag + ' lug bolt', 6, g, [x + s * (hub_x_out - 0.008), yy, zz], [x + s * (hub_x_out + 0.003), yy, zz], 0.0065, 'wheel', p, N=6)

            # --- M COMPOUND VENTED BRAKE ROTORS & MULTI-PISTON CALIPERS (exact mechanical-qa clearances!) ---
            rx = -s * 0.042
            lo, hi = rx - th / 2.0, rx + th / 2.0
            wall = 0.007
            for a_r, b_r in [(lo, lo + wall), (hi - wall, hi)]:
                B.lathe(tag + ' vented disc braking ring', 7, g, p, [(a_r, 0.075), (a_r, dr), (b_r, dr), (b_r, 0.075)], N, 'rotor')
            B.lathe(tag + ' rotor hub hat', 3, g, p, [(lo, 0.038), (lo, 0.077), (hi, 0.077), (hi, 0.038)], N // 2, 'rotor')
            n_vanes = 8 if B.lod == 'near' else 0
            for j in range(n_vanes):
                t_v = j * TAU / n_vanes
                B.arc_sector(tag + ' rotor cooling vane', 7, g, p, lo + wall, hi - wall, 0.078, dr - 0.004, t_v, t_v + 0.038, 1, 'rotor')

            # Sculpted M 6-piston front / floating rear caliper (exact clearances to rotor & barrel!)
            t0, t1 = 0.06, 0.85
            nc = 9 if B.lod == 'near' else 5
            for a_c, b_c in [(lo - 0.014, lo - 0.0018), (hi + 0.0018, hi + 0.014)]:
                B.arc_sector(tag + ' fixed caliper pad carrier', 11, f, p, a_c, b_c, dr - 0.040, dr + 0.010, t0, t1, nc, 'caliper')
            for a_p, b_p in [(lo - 0.006, lo - 0.0012), (hi + 0.0012, hi + 0.006)]:
                B.arc_sector(tag + ' friction pad', 3, f, p, a_p, b_p, dr - 0.036, dr - 0.004, t0 + 0.02, t1 - 0.02, nc, 'caliper')
            B.arc_sector(tag + ' fixed bridge', 11, f, p, lo - 0.014, hi + 0.014, dr + 0.003, dr + 0.017, t0, t1, nc, 'caliper')

            # Knuckle, spindle & suspension links (leaner segment count since hidden inside wheelhouse)
            a_k, b_k = -s * 0.128, -s * 0.094
            B.lathe(tag + ' knuckle housing', 3, f, p, [(a_k, 0.037), (a_k, 0.066), (b_k, 0.066), (b_k, 0.037)], N // 2, 'knuckle')
            B.cylinder(tag + ' hub spindle', 6, g, [x - s * 0.130, Y, Z], [x + s * (hub_x_out - 0.010), Y, Z], 0.034, 'hub', p, N=N // 2)
            B.lathe(tag + ' hub spindle flange', 7, g, p, [(rx - 0.003, 0.034), (rx - 0.003, 0.045), (rx + 0.003, 0.045), (rx + 0.003, 0.034)], N // 2, 'hub')
            for label, zz in [('upper', Z + 0.109), ('lower', Z - 0.105)]:
                B.cylinder(tag + ' knuckle ' + label + ' mount', 7, f, [x - s * 0.121, Y, Z], [x - s * 0.151, Y, zz], 0.028, 'knuckle', p, N=10 if B.lod == 'near' else 6)
            for zz in [Z - 0.091, Z + 0.108]:
                for dy in [-0.148, 0.148]:
                    B.cylinder(tag + ' control arm', 3, 0, [s * 0.406, Y + dy, zz], [x - s * 0.154, Y, zz], 0.016, 'suspension', N=8 if B.lod == 'near' else 5)
            B.cylinder(tag + ' strut/damper visual', 7, 0, [s * 0.460, Y, 0.590], [x - s * 0.151, Y, Z - 0.08], 0.024, 'suspension', N=10 if B.lod == 'near' else 6)


def main():
    out_root = Path(sys.argv[sys.argv.index('--') + 1]) if '--' in sys.argv else Path('/workspace/tianshi/bmw-m2/work')
    for lod in ['near', 'far']:
        B = Builder(lod)
        body(B)
        wheels(B)
        B.write(out_root / lod)
        P = np.concatenate([np.asarray(o['vertices']) for o in B.objects if o['category'] == 'panel'])
        dims = P.max(0) - P.min(0)
        print(f'{lod}: {len(B.objects)} parts, {sum(len(o["faces"]) for o in B.objects)} tris, '
              f'raw V={sum(len(o["vertices"]) for o in B.objects)}, '
              f'panel dims={dims.round(4).tolist()} (min={P.min(0).round(4).tolist()}, max={P.max(0).round(4).tolist()})', flush=True)

if __name__ == '__main__':
    main()
