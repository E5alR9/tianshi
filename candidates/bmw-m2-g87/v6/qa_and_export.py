"""Export game .bin (near+far) + run GPT's exact mechanical-qa and vectorized wheel-sweep QA."""
import numpy as np, json, struct, hashlib, math, sys
from pathlib import Path
from collections import Counter

work = Path(sys.argv[sys.argv.index('--') + 1]) if '--' in sys.argv else Path('/workspace/tianshi/bmw-m2/work')

# --- 1. EXPORT GAME .BIN (identical format to export-game-bin.py) ---
def corner_normals(V, F, smooth):
    T = V[F]
    C = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    U = C / np.maximum(np.linalg.norm(C, axis=1, keepdims=True), 1e-12)
    if not smooth:
        return np.repeat(U, 3, axis=0)
    inc = [[] for _ in V]
    for j, t in enumerate(F):
        for k in t:
            inc[int(k)].append(j)
    out = []
    for j, t in enumerate(F):
        n = U[j]
        for k in t:
            a = np.array(inc[int(k)])
            good = (U[a] @ n) > 0.68
            v = C[a[good]].sum(0)
            v /= max(1e-12, np.linalg.norm(v))
            out.append(v)
    return np.asarray(out)

D = np.dtype([('p', '<i2', (3,)), ('n', 'i1', (3,)), ('role', 'u1'), ('group', 'u1'), ('pad', 'u1')])
bin_res = {}
for lod in ['near', 'far']:
    parts = json.loads((work / lod / 'parts.json').read_text())
    blocks = []
    for q in parts:
        V = np.array(q['vertices'])
        F = np.array(q['faces'])
        a = np.zeros(F.size, dtype=D)
        a['p'] = np.rint(V[F.ravel()] * 10000)
        a['role'] = q['role']
        a['group'] = q['group']
        if q['role'] == 28:
            uv = np.array(q['uv'])[F.ravel()]
            sign = np.sign(V[:, 1].mean())
            N = np.column_stack([2 * uv[:, 0] - 1, np.full(len(uv), sign), 1 - 2 * uv[:, 1]])
        else:
            N = corner_normals(V, F, q['smooth'])
        a['n'] = np.rint(np.clip(N, -1, 1) * 127).astype('i1')
        blocks.append(a)
    A = np.concatenate(blocks)
    U, I = np.unique(A, return_inverse=True)
    print(f'[BIN {lod}] unique_verts={len(U)} (limit 65535), tris={len(I)//3}', flush=True)
    assert len(U) <= 65535, f'{lod} exceeded uint16: {len(U)}'
    assert len(I) % 3 == 0
    ind = I.ravel().astype('<u2')
    B_bytes = struct.pack('<IIfff', len(U), len(ind), 1.3735, 1.3735, 0.338525) + U.tobytes() + ind.tobytes()
    out_file = work / f'BMW-M2-G87-{lod}.bin'
    out_file.write_bytes(B_bytes)
    assert set(U['group']) == set(range(9))
    assert int(np.sum(U['role'] == 28)) == 8
    assert int(np.sum(np.all(U['role'][ind.reshape(-1, 3)] == 28, axis=1))) == 4
    # Validate no zero normals or degenerate tris in packed .bin
    nl = np.linalg.norm(U['n'].astype(float) / 127.0, axis=1)
    zero_n = int(np.sum(nl < 0.5))
    P_bin = U['p'].astype(float) / 10000.0
    T_bin = P_bin[ind.reshape(-1, 3)]
    areas = np.linalg.norm(np.cross(T_bin[:, 1] - T_bin[:, 0], T_bin[:, 2] - T_bin[:, 0]), axis=1)
    degen = int(np.sum(areas < 1e-10))
    bin_res[lod] = {
        'vertices': int(len(U)),
        'triangles': int(len(ind) // 3),
        'bytes': int(len(B_bytes)),
        'sha256': hashlib.sha256(B_bytes).hexdigest(),
        'header_axles_m': [1.3735, 1.3735],
        'header_radius_m': 0.338525,
        'physical_radii_m': [0.33755, 0.33950],
        'groups': sorted(set(map(int, U['group']))),
        'roles': sorted(set(map(int, U['role']))),
        'registration_vertices': 8,
        'registration_triangles': 4,
        'zero_normals': zero_n,
        'degenerate_tris': degen,
    }
(work / 'binary-qa.json').write_text(json.dumps(bin_res, indent=2))
print('[BIN QA]', json.dumps(bin_res, indent=2), flush=True)

# --- 2. MECHANICAL QA (exact GPT checks, updated N=48/24) ---
mech_res = {}
for lod in ['near', 'far']:
    p = json.loads((work / lod / 'parts.json').read_text())
    r = []
    N = 44 if lod == 'near' else 20
    for g in range(1, 5):
        group = [x for x in p if x['group'] == g]
        fixed = [x for x in p if x['group'] == g + 4]
        h = np.array(group[0]['pivot'])
        w_obj = next(x for x in group if 'tyre' in x['name'])
        t = np.array(w_obj['vertices']) - h
        roto = [x for x in group if 'braking ring' in x['name']]
        pa = [x for x in fixed if 'friction pad' in x['name']]
        ranges = sorted([((np.array(x['vertices'])[:, 0] - h[0]).min(), (np.array(x['vertices'])[:, 0] - h[0]).max()) for x in roto])
        pads = sorted([((np.array(x['vertices'])[:, 0] - h[0]).min(), (np.array(x['vertices'])[:, 0] - h[0]).max()) for x in pa])
        gap = min(ranges[0][0] - pads[0][1], pads[1][0] - ranges[1][1])
        rad = lambda objs: np.concatenate([np.linalg.norm(np.array(o['vertices'])[:, 1:] - h[1:], axis=1) for o in objs])
        caliper = rad([x for x in fixed if x['category'] == 'caliper'])
        rotor = rad(roto)
        barrel = rad([x for x in group if 'barrel' in x['name']])
        radialGap = barrel.min() * math.cos(math.pi / N) - caliper.max()
        bridge = rad([x for x in fixed if 'bridge' in x['name']])
        bridgeGap = bridge.min() * math.cos((0.85 - 0.06) / (9 if lod == 'near' else 5) / 2.0) - rotor.max()
        spindle = rad([x for x in group if 'hub spindle' == x['name'][3:]])
        housing = rad([x for x in fixed if 'knuckle housing' in x['name']])
        bearingGap = housing.min() * math.cos(math.pi / (N // 2)) - spindle.max()
        assert min(gap, radialGap, bridgeGap, bearingGap) > 0, (lod, g, gap, radialGap, bridgeGap, bearingGap)
        r.append({
            'group': g, 'pivot': h.tolist(),
            'tyre_radius_m': float(np.linalg.norm(t[:, 1:], axis=1).max()),
            'tyre_width_m': float(np.ptp(t[:, 0])),
            'rotor_pad_gap_mm': float(gap * 1000),
            'barrel_caliper_gap_lower_bound_mm': float(radialGap * 1000),
            'bridge_rotor_gap_lower_bound_mm': float(bridgeGap * 1000),
            'bearing_spindle_gap_lower_bound_mm': float(bearingGap * 1000),
        })
    mech_res[lod] = r
(work / 'mechanical-qa.json').write_text(json.dumps(mech_res, indent=2))
print('[MECH QA] PASS for near & far! Front near gaps (mm):',
      {k: round(v, 2) for k, v in mech_res['near'][0].items() if 'mm' in k}, flush=True)

# --- 3. VECTORIZED WHEEL-SWEEP QA (exact triangle-vs-solid-cylinder math from GPT's wheel-sweep.py) ---
def clip_plane_one(poly, x, sign):
    out = []
    n = len(poly)
    for i in range(n):
        a = poly[i]; b = poly[(i + 1) % n]
        di = sign * (a[0] - x); dj = sign * (b[0] - x)
        ina = di >= -1e-12; inb = dj >= -1e-12
        if ina:
            out.append(a)
        if ina != inb:
            t = (x - a[0]) / (b[0] - a[0])
            out.append(a + t * (b - a))
    return out

def radialdist_one(poly):
    n = len(poly)
    dist = 1e9; pos = False; neg = False; area = 0.0
    for i in range(n):
        y = poly[i][1]; z = poly[i][2]
        yy = poly[(i + 1) % n][1]; zz = poly[(i + 1) % n][2]
        dy = yy - y; dz = zz - z
        cross = dy * (-z) - dz * (-y)
        if cross > 1e-10: pos = True
        if cross < -1e-10: neg = True
        t = min(1.0, max(0.0, -(y * dy + z * dz) / max(dy * dy + dz * dz, 1e-30)))
        a = y + t * dy; b = z + t * dz
        d = math.sqrt(a * a + b * b)
        if d < dist: dist = d
        area += y * zz - z * yy
    return 0.0 if (not (pos and neg) and abs(area) > 1e-12) else dist

def evaluate_vec(T, hx, hy, hz, yaw, halfwidth, radius):
    c = math.cos(yaw); s = math.sin(yaw)
    dx = T[:, :, 0] - hx
    dy = T[:, :, 1] - hy
    dz = T[:, :, 2] - hz
    X = c * dx + s * dy
    Y = -s * dx + c * dy
    lo = X.min(axis=1); hi = X.max(axis=1)
    slab = (lo <= halfwidth) & (hi >= -halfwidth)
    if not np.any(slab):
        return 1e9, -1, 0, 0.0
    idxs = np.flatnonzero(slab)
    Xs = X[idxs]; Ys = Y[idxs]; Zs = dz[idxs]
    ylo = Ys.min(axis=1); yhi = Ys.max(axis=1)
    zlo = Zs.min(axis=1); zhi = Zs.max(axis=1)
    yl = np.maximum(0.0, np.maximum(ylo, -yhi))
    zl = np.maximum(0.0, np.maximum(zlo, -zhi))
    bounds = np.sqrt(yl * yl + zl * zl) - radius
    # Sort candidates by lower bound so we only do exact clip on close triangles!
    order = np.argsort(bounds)
    best = 1e9; best_idx = -1; hits = 0; worst = 0.0
    for oi in order:
        if bounds[oi] > best and bounds[oi] >= 0.0:
            break
        poly = [np.array([Xs[oi, k], Ys[oi, k], Zs[oi, k]]) for k in range(3)]
        p1 = clip_plane_one(poly, -halfwidth, 1.0)
        if len(p1) < 3: continue
        p2 = clip_plane_one(p1, halfwidth, -1.0)
        if len(p2) < 3: continue
        d = radialdist_one(p2) - radius
        if d < best:
            best = d; best_idx = int(idxs[oi])
        if d < 0.0:
            hits += 1
            if d < worst: worst = d
    return best, best_idx, hits, worst

CATS = {'panel','trim','bumper','light','intake','glass','louver','mirror','registration','wheelhouse','underbody','chassis','interior','engine'}
sweep_res = []
for lod in ['near', 'far']:
    parts = json.loads((work / lod / 'parts.json').read_text())
    tri = []; names = []
    for o in parts:
        if o['group'] or o['category'] not in CATS or 'axle shaft' in o['name']:
            continue
        p_arr = np.array(o['vertices']); f_arr = np.array(o['faces'])
        t_arr = p_arr[f_arr]
        tri.append(t_arr); names.extend([o['name']] * len(t_arr))
    T = np.concatenate(tri); names = np.array(names)
    rr = []
    for group, (hx, hy, R, W) in enumerate([(-0.8085,-1.3735,0.33755,0.275),(0.8085,-1.3735,0.33755,0.275),(-0.8025,1.3735,0.3395,0.285),(0.8025,1.3735,0.3395,0.285)], 1):
        center = np.array([hx, hy, R])
        lo = T.min(1); hi = T.max(1)
        mask = (np.maximum(np.maximum(lo - center, center - hi), 0) <= 0.50).all(1)
        U = T[mask]; N_names = names[mask]
        yaw = np.arange(-30, 30.01, 2) if group <= 2 else [0.0]
        bump = np.arange(-0.04, 0.0551, 0.005)
        worst = 1e9; hitposes = 0; hitfaces = Counter(); worstpose = None
        for deg in yaw:
            for dz in bump:
                d, idx, hits, pen = evaluate_vec(U, hx, hy, R + dz, math.radians(deg), W / 2.0, R)
                if d < worst:
                    worst = float(d)
                    worstpose = {'yawDeg': float(deg), 'bumpM': float(dz), 'part': str(N_names[idx]) if idx >= 0 else None, 'minRadialClearanceM': worst, 'hitTriCount': int(hits)}
                if hits:
                    hitposes += 1; hitfaces[str(N_names[idx])] += 1
        # Also test extreme compression (+0.075m bump, full steer) as extra diagnostic
        ext_worst = 1e9; ext_hits = 0
        for deg in ([-30, -15, 0, 15, 30] if group <= 2 else [0]):
            d, idx, hits, pen = evaluate_vec(U, hx, hy, R + 0.075, math.radians(deg), W / 2.0, R)
            if d < ext_worst: ext_worst = float(d)
            if hits: ext_hits += 1
        rec = {
            'group': group, 'sampleCount': len(yaw) * len(bump),
            'worstPose': worstpose, 'collisionPoseCount': hitposes,
            'worstParts': hitfaces.most_common(6),
            'extreme_75mm_minClearanceM': ext_worst, 'extreme_75mm_hitPoses': ext_hits,
        }
        rr.append(rec)
        print(f'[SWEEP {lod} g{group}] min_clear={worst*1000:.2f}mm hits={hitposes} part={worstpose["part"]} | ext75mm={ext_worst*1000:.2f}mm (hits={ext_hits})', flush=True)
    sweep_res.append({'lod': lod, 'exteriorTrianglesTested': len(T), 'samples': rr})
(work / 'wheel-sweep.json').write_text(json.dumps(sweep_res, indent=2))
print('ALL QA COMPLETE!', flush=True)
