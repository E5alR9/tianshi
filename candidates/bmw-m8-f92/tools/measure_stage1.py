#!/usr/bin/env python3
"""BMW M8 F92 stage-1 measurement. Reads source originals, writes candidate data and plate-fixed bins.
Does not modify source/. Geometry of arches is not changed except an analysis-only restored-crown copy in memory.
"""
import csv, hashlib, json, math, struct, sys
from pathlib import Path
import numpy as np

ROOT = Path('/workspace/tianshi/bmw-m8')
SRC = ROOT / 'source/extracted'
OUT = ROOT / 'candidates/bmw-m8-f92'
DATA = OUT / 'data'
MODELS = OUT / 'models'
DATA.mkdir(parents=True, exist_ok=True)
MODELS.mkdir(parents=True, exist_ok=True)

YF = -1.4835
YR = YF + 2.827
RF = 0.254 + 0.275 * 0.35
RR = 0.254 + 0.285 * 0.35
FRONT_RY, FRONT_RZ = 0.466, 0.461
MARGIN_MM = 7.0
TRAVEL_LIMIT_M = 0.22  # Generic sweep range only; not real suspension travel.
STEER_LIMIT_RAD = 0.52
WHEELBASE = 2.827
TRACK_HALF_FRONT = 0.8135

LABEL = {
    1: dict(sourceLabel='FL', sourceX=-0.8135, axle='front'),
    2: dict(sourceLabel='FR', sourceX=+0.8135, axle='front'),
    3: dict(sourceLabel='RL', sourceX=-0.8160, axle='rear'),
    4: dict(sourceLabel='RR', sourceX=+0.8160, axle='rear'),
}

def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def parse(path):
    b = Path(path).read_bytes()
    n, c = struct.unpack_from('<II', b, 0)
    ax = struct.unpack_from('<fff', b, 8)
    wide = len(b) == 20 + n * 12 + c * 4
    raw = np.frombuffer(b, dtype=np.uint8, count=n * 12, offset=20).reshape(n, 12).copy()
    p = np.frombuffer(b, dtype='<i2', count=n * 6, offset=20).reshape(n, 6)[:, :3].astype(np.float64) / 10000.0
    nrm = raw[:, 6:9].view(np.int8).astype(np.float64) / 127.0
    role = raw[:, 9].astype(int)
    grp = raw[:, 10].astype(int)
    idx = np.frombuffer(b, dtype='<u4' if wide else '<u2', count=c, offset=20 + n * 12).astype(np.int64).reshape(-1, 3)
    return dict(ax=ax, p=p, nrm=nrm, role=role, grp=grp, idx=idx, wide=wide, raw=raw, bytes=b, n=n, c=c)

def arch_z(y, front=True):
    yc, r, ry, rz = (YF, RF, FRONT_RY, FRONT_RZ) if front else (YR, RR, 0.458, 0.442)
    d = (y - yc) / ry
    z = np.full(np.shape(y), 0.160, dtype=np.float64)
    ok = np.abs(d) < 1
    z = np.where(ok, np.maximum(0.160, r + rz * np.sqrt(np.maximum(0.0, 1 - d * d))), z)
    return z

def restored_positions(M):
    """Analysis only: undo R2 front arch crown +18 mm, tapering with the ellipse."""
    p = M['p'].copy()
    y = p[:, 1]
    d = (y - YF) / FRONT_RY
    in_span = (M['grp'] == 0) & (np.abs(d) < 1.0)
    za = arch_z(y, True)
    near_lip = np.abs(p[:, 2] - za) <= 0.025
    outer = np.abs(p[:, 0]) >= 0.60
    sel = in_span & near_lip & outer
    taper = np.sqrt(np.maximum(0.0, 1 - d * d))
    p[sel, 2] -= 0.018 * taper[sel]
    return p, sel

# ---------- cylinder clearance (M2 arch_sweep method) ----------
def _clip(poly, x, sign):
    res = []
    n = len(poly)
    for i in range(n):
        a = poly[i]
        b = poly[(i + 1) % n]
        ina = sign * (a[0] - x) >= -1e-12
        inb = sign * (b[0] - x) >= -1e-12
        if ina:
            res.append(a)
        if ina != inb:
            t = (x - a[0]) / (b[0] - a[0])
            res.append(a + t * (b - a))
    return res

def _radial(poly):
    n = len(poly)
    dist = 1e9
    pos = neg = False
    area = 0.0
    for i in range(n):
        y = poly[i][1]; z = poly[i][2]
        yy = poly[(i + 1) % n][1]; zz = poly[(i + 1) % n][2]
        dy = yy - y; dz = zz - z
        cross = dy * (-z) - dz * (-y)
        if cross > 1e-10:
            pos = True
        if cross < -1e-10:
            neg = True
        t = min(1.0, max(0.0, -(y * dy + z * dz) / max(dy * dy + dz * dz, 1e-30)))
        dist = min(dist, math.hypot(y + t * dy, z + t * dz))
        area += y * zz - z * yy
    return 0.0 if (not (pos and neg) and abs(area) > 1e-12) else dist

def clearance(T, N, hx, hy, hz, yaw, halfw, R):
    c = math.cos(yaw); s = math.sin(yaw)
    dx = T[:, :, 0] - hx; dy = T[:, :, 1] - hy; dz = T[:, :, 2] - hz
    X = c * dx + s * dy
    Y = -s * dx + c * dy
    slab = (X.min(1) <= halfw) & (X.max(1) >= -halfw)
    if not slab.any():
        return 1e9, None, None
    idxs = np.flatnonzero(slab)
    Xs, Ys, Zs = X[idxs], Y[idxs], dz[idxs]
    yl = np.maximum(0.0, np.maximum(Ys.min(1), -Ys.max(1)))
    zl = np.maximum(0.0, np.maximum(Zs.min(1), -Zs.max(1)))
    bounds = np.hypot(yl, zl) - R
    best = 1e9
    bi = -1
    for oi in np.argsort(bounds):
        if bounds[oi] > best and bounds[oi] >= 0.0:
            break
        poly = [np.array([Xs[oi, k], Ys[oi, k], Zs[oi, k]]) for k in range(3)]
        p1 = _clip(poly, -halfw, 1.0)
        if len(p1) < 3:
            continue
        p2 = _clip(p1, halfw, -1.0)
        if len(p2) < 3:
            continue
        d = _radial(p2) - R
        if d < best:
            best = d
            bi = int(idxs[oi])
    if bi < 0:
        return 1e9, None, None
    return best, str(N[bi]), T[bi].mean(0)

def ackermann(rack, track, L):
    t = math.tan(rack)
    return math.atan(t / (1.0 - track * t / L))

def sample_tri(Tr, n=8):
    pts = []
    for i in range(n + 1):
        for j in range(n + 1 - i):
            a = i / n; b = j / n; c = 1 - a - b
            pts.append(a * Tr[0] + b * Tr[1] + c * Tr[2])
    return np.array(pts)

def body_tris(M, p):
    I = M['idx']
    g = M['grp'][I[:, 0]]
    sel = g == 0
    T = p[I[sel]]
    N = np.array(['role%d' % int(x) for x in M['role'][I[sel, 0]]])
    return T, N

def wheel_cyl(M, g, p):
    I = M['idx']
    vg = M['grp']
    tyre_ids = np.unique(I[(vg[I[:, 0]] == g) & (M['role'][I[:, 0]] == 10)])
    tv = p[tyre_ids]
    # centers from rig
    centers = {
        1: (-0.8135, -1.4835, 0.35025),
        2: (0.8135, -1.4835, 0.35025),
        3: (-0.8160, 1.3435, 0.35375),
        4: (0.8160, 1.3435, 0.35375),
    }
    hx, hy, hz = centers[g]
    # use mesh extents for cylinder, hub from rig
    xlo, xhi = float(tv[:, 0].min()), float(tv[:, 0].max())
    R = float(np.hypot(tv[:, 1] - hy, tv[:, 2] - hz).max())
    return dict(hx=(xlo + xhi) / 2, hy=hy, hz=hz, xlo=xlo, xhi=xhi, halfw=(xhi - xlo) / 2, R=R, rigHx=hx)

def candidates(T, cyl):
    cen = T.mean(1)
    m = (np.abs(cen[:, 1] - cyl['hy']) < cyl['R'] + 0.45) & (cen[:, 2] < cyl['hz'] + cyl['R'] + 0.45) &         (T[:, :, 0].max(1) > cyl['xlo'] - 0.35) & (T[:, :, 0].min(1) < cyl['xhi'] + 0.35)
    return m

def static_top(T, N, cyl):
    P = []
    PN = []
    for j in range(len(T)):
        S = sample_tri(T[j], 8)
        P.append(S)
        PN.extend([N[j]] * len(S))
    if not P:
        return None
    P = np.concatenate(P)
    PN = np.array(PN)
    outer_edge = cyl['xlo'] if cyl['hx'] < 0 else cyl['xhi']
    sgn = -1 if cyl['hx'] < 0 else 1
    outb = (sgn * (P[:, 0] - outer_edge) > -0.45 * 2 * cyl['halfw'])
    inslab = (P[:, 0] >= cyl['xlo'] - 0.002) & (P[:, 0] <= cyl['xhi'] + 0.002)
    ang = np.degrees(np.arctan2(P[:, 2] - cyl['hz'], P[:, 1] - cyl['hy']))
    r = np.hypot(P[:, 1] - cyl['hy'], P[:, 2] - cyl['hz'])
    sel = inslab & outb & (np.abs(((ang - 90 + 180) % 360) - 180) <= 5.0) & (r < cyl['R'] + 0.35)
    if not sel.any():
        return None
    k = np.flatnonzero(sel)[np.argmin(r[sel])]
    return dict(
        radiusMm=round(float(r[k]) * 1000, 1),
        gapMm=round(float(r[k] - cyl['R']) * 1000, 1),
        heightAboveCentreMm=round(float(P[k, 2] - cyl['hz']) * 1000, 1),
        part=str(PN[k]),
        x=round(float(P[k, 0]), 3),
        y=round(float(P[k, 1]), 3),
        z=round(float(P[k, 2]), 3),
    )

def loc_of(cen, cyl, bump):
    if cen is None:
        return None
    ang = math.degrees(math.atan2(cen[2] - (cyl['hz'] + bump), cen[1] - cyl['hy']))
    return dict(angleDeg=round(ang, 1), x=round(float(cen[0]), 3), y=round(float(cen[1]), 3), z=round(float(cen[2]), 3))

def envelope_row(T, N, cyl, yaw):
    bumps = np.round(np.arange(-TRAVEL_LIMIT_M, TRAVEL_LIMIT_M + 1e-9, 0.001), 4)
    cl = np.empty(len(bumps))
    parts = [None] * len(bumps)
    cens = [None] * len(bumps)
    for i, b in enumerate(bumps):
        d, part, cen = clearance(T, N, cyl['hx'], cyl['hy'], cyl['hz'] + b, yaw, cyl['halfw'], cyl['R'])
        cl[i] = d
        parts[i] = part
        cens[i] = cen
    i0 = int(np.argmin(np.abs(bumps)))
    rest = float(cl[i0])
    # compression: walk upward while clear
    j = i0
    while j + 1 < len(bumps) and cl[j + 1] >= 0:
        j += 1
    if rest < 0:
        max_comp = None
        comp_contact_i = i0
    elif j + 1 < len(bumps) and cl[j + 1] < 0:
        max_comp = float(bumps[j])
        comp_contact_i = j + 1
    else:
        max_comp = float(bumps[j])  # no contact within +220
        comp_contact_i = None
    # droop: walk downward while clear. report positive droop distance
    k = i0
    while k - 1 >= 0 and cl[k - 1] >= 0:
        k -= 1
    if rest < 0:
        max_droop = None
        droop_contact_i = i0
    elif k - 1 >= 0 and cl[k - 1] < 0:
        max_droop = float(-bumps[k])
        droop_contact_i = k - 1
    else:
        max_droop = float(-bumps[k])
        droop_contact_i = None
    def pack(i, kind):
        if i is None:
            return dict(contact=False, withinLimit=True, note='掃掠範圍內沒有接觸；真實下跳行程待定，要等 GPT/Dot 提供')
        cen = cens[i]
        return dict(
            contact=True,
            bumpMm=round(float(bumps[i]) * 1000, 1),
            clearanceMm=round(float(cl[i]) * 1000, 2),
            part=parts[i],
            location=loc_of(cen, cyl, float(bumps[i])),
            kind=kind,
        )
    return dict(
        restClearMm=round(rest * 1000, 2),
        maxCompressionMm=None if max_comp is None else round(max_comp * 1000, 1),
        compressionLimited=comp_contact_i is not None,
        maxDroopMm=None if max_droop is None else round(max_droop * 1000, 1),
        droopLimited=droop_contact_i is not None,
        firstCompressionContact=pack(comp_contact_i, 'compression'),
        firstDroopContact=pack(droop_contact_i, 'droop'),
    )

def steer_angles_deg():
    inner = math.degrees(abs(ackermann(STEER_LIMIT_RAD, +TRACK_HALF_FRONT, WHEELBASE)))
    outer = math.degrees(abs(ackermann(STEER_LIMIT_RAD, -TRACK_HALF_FRONT, WHEELBASE)))
    vals = [0.0, 5.0, 10.0, 15.0, 20.0, 25.0, round(outer, 2), 30.0, round(inner, 2)]
    vals = sorted(set(round(v, 2) for v in vals))
    return vals, round(inner, 2), round(outer, 2)

def add_front_plate(src_path, dst_path):
    M = parse(src_path)
    b = M['bytes']
    n, c = M['n'], M['c']
    wide = M['wide']
    # front plate, same size as existing rear plate, facing -Y, 2 mm ahead of frontmost body
    y = -2.4399
    verts = [
        # x, y, z, nx, ny, nz   UV: nx=u*2-1, ny=facing, nz=1-v*2
        (-0.2580, y, 0.4680, -1.0, -1.0, 1.0),
        (-0.2580, y, 0.5820, -1.0, -1.0, -1.0),
        (0.2580, y, 0.4680, 1.0, -1.0, 1.0),
        (0.2580, y, 0.5820, 1.0, -1.0, -1.0),
    ]
    base = n
    # winding so geometric normal points toward -Y (front)
    # order: bottom-left, bottom-right, top-right and bottom-left, top-right, top-left
    faces = [(base + 0, base + 2, base + 3), (base + 0, base + 3, base + 1)]
    recs = []
    for x, yy, z, nx, ny, nz in verts:
        rec = np.zeros(12, dtype=np.uint8)
        pos = np.rint(np.array([x, yy, z]) * 10000).astype('<i2')
        rec[:6] = np.ascontiguousarray(pos).view(np.uint8)
        nn = np.rint(np.array([nx, ny, nz]) * 127).astype(np.int8)
        rec[6:9] = nn.view(np.uint8)
        rec[9] = 28
        rec[10] = 0
        recs.append(rec.tobytes())
    header = struct.pack('<IIfff', n + 4, c + 6, *M['ax'])
    vert_bytes = b[20:20 + n * 12] + b''.join(recs)
    idx_dtype = '<u4' if wide else '<u2'
    old_idx = b[20 + n * 12:]
    new_idx = np.array(faces, dtype=idx_dtype).tobytes()
    out = header + vert_bytes + old_idx + new_idx
    Path(dst_path).write_bytes(out)
    return dict(source=str(src_path), dest=str(dst_path), addedVertices=4, addedTriangles=2, frontPlateY=y,
                sha256=hashlib.sha256(out).hexdigest(), bytes=len(out))

def normals_report(M, lod):
    lens = np.linalg.norm(M['nrm'], axis=1)
    zero = lens < 1e-6
    short = (lens < 0.5) & (~zero)
    rows = []
    for i in np.flatnonzero(lens < 0.5):
        rows.append(dict(
            lod=lod, index=int(i),
            x=round(float(M['p'][i, 0]), 4), y=round(float(M['p'][i, 1]), 4), z=round(float(M['p'][i, 2]), 4),
            length=round(float(lens[i]), 4), role=int(M['role'][i]), group=int(M['grp'][i]),
            zero=bool(lens[i] < 1e-6),
        ))
    by_role = {}
    for r in rows:
        by_role[str(r['role'])] = by_role.get(str(r['role']), 0) + 1
    return dict(lod=lod, zeroLength=int(zero.sum()), shorterThan0_5=int((lens < 0.5).sum()),
                shortNonZero=int(short.sum()), byRole=by_role, samples=rows)

def photo_arch_gap():
    """Estimate real-car outer arch-lip gap from BMW press side photo p4.jpg."""
    import subprocess
    path = ROOT / 'inventory/refs/p4.jpg'
    raw = subprocess.check_output(['ffmpeg', '-loglevel', 'error', '-i', str(path), '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'])
    im = np.frombuffer(raw, np.uint8).reshape(3002, 4500, 3)
    lum = im.astype(np.float32).mean(2)
    R = im[:, :, 0].astype(int)
    B = im[:, :, 2].astype(int)

    def blue(y, x):
        return B[y, x] > R[y, x] + 18 and B[y, x] > 45

    def lip_y(x):
        for y in range(1700, 2200):
            if blue(y, x) and not blue(y + 3, x) and lum[y + 6, x] < 55:
                return y
        return None

    def tire_top(x, lip):
        for y in range(lip + 2, lip + 120):
            if np.median(lum[y:y + 6, x]) > 18 and lum[y, x] > 14:
                return y
        return None

    def tire_bottom(x):
        last = None
        for y in range(2250, 2550):
            if lum[y, x] < 30:
                last = y
        return last

    def collect(xs):
        rows = []
        for x in xs:
            lip = lip_y(x)
            if lip is None:
                continue
            tt = tire_top(x, lip)
            tb = tire_bottom(x)
            if tt is None or tb is None:
                continue
            rows.append(dict(x=int(x), lip=int(lip), tyreTop=int(tt), tyreBottom=int(tb), gapPx=int(tt - lip), diaPx=int(tb - tt)))
        return rows

    front = collect(range(1550, 1651, 10))
    rear = collect(range(3400, 3521, 10))
    # scale from wheelbase: outer edges estimated earlier
    # front outer x 1336..1845 centre 1590.5; rear outer 3200..3724 centre 3462
    wb_px = 3462.0 - 1590.5
    mm_per_px = 2827.0 / wb_px

    def summarize(rows, nominal_dia):
        gaps = np.array([r['gapPx'] for r in rows], dtype=float)
        dias = np.array([r['diaPx'] for r in rows], dtype=float)
        gap_wb = float(np.median(gaps) * mm_per_px)
        gap_dia = float(np.median(gaps) / np.median(dias) * nominal_dia)
        return dict(
            samples=len(rows),
            medianGapPx=round(float(np.median(gaps)), 1),
            medianDiaPx=round(float(np.median(dias)), 1),
            gapMmByWheelbase=round(gap_wb, 1),
            gapMmByTyreDiameter=round(gap_dia, 1),
            rows=rows,
        )

    return dict(
        source='BMW Group PressClub photo compilation T0296150EN, local inventory/refs/p4.jpg (blue M8 Competition Coupé, near-side profile)',
        sourcePage='https://www.press.bmwgroup.com/global/photo/compilation/T0296150EN/',
        method='近側面照。輪拱外唇取車身藍色下緣；輪胎頂取唇下暗縫之後亮度回升處；輪胎底取接地前最後暗像素。比例一：前後輪外緣中心距對應軸距 2827 mm。比例二：垂直輪胎像素直徑對應名目外徑 275/35R20=700.5 mm、285/35R20=707.5 mm。照片非完全正交，兩種比例並列作為工程估計。',
        wheelbasePx=round(wb_px, 1),
        mmPerPxByWheelbase=round(mm_per_px, 4),
        front=summarize(front, 700.5),
        rear=summarize(rear, 707.5),
    )

def main():
    rig = json.loads((SRC / 'rig-m8.json').read_text())
    angles, inner, outer = steer_angles_deg()
    plate_info = {}
    for lod in ('near', 'far', 'cinema'):
        plate_info[lod] = add_front_plate(SRC / f'{lod}-m8.bin', MODELS / f'{lod}-m8-plate.bin')

    normals = {}
    for lod in ('near', 'far', 'cinema'):
        normals[lod] = normals_report(parse(SRC / f'{lod}-m8.bin'), lod)

    photo = photo_arch_gap()

    results = {}
    csv_rows = []
    for lod in ('near', 'far'):
        M = parse(SRC / f'{lod}-m8.bin')
        prest, sel = restored_positions(M)
        variants = {
            'R2': M['p'],
            'restored18': prest,
        }
        results[lod] = {'restoredVertexCount': int(sel.sum()), 'variants': {}}
        for vname, p in variants.items():
            T0, N0 = body_tris(M, p)
            vout = {'static': {}, 'dynamic': {}}
            for g in (1, 2, 3, 4):
                cyl = wheel_cyl(M, g, p)
                m = candidates(T0, cyl)
                T, N = T0[m], N0[m]
                top = static_top(T, N, cyl)
                vout['static'][f'g{g}'] = dict(
                    sourceLabel=LABEL[g]['sourceLabel'],
                    tyreRadiusMm=round(cyl['R'] * 1000, 2),
                    widthMm=round(2 * cyl['halfw'] * 1000, 1),
                    hx=round(cyl['hx'], 4),
                    hy=round(cyl['hy'], 4),
                    hz=round(cyl['hz'], 4),
                    topLip=top,
                )
                if g <= 2:
                    cases = []
                    for sd in angles:
                        if sd == 0:
                            cases.append((0.0, 0))
                        else:
                            cases.append((sd, +1))
                            cases.append((sd, -1))
                else:
                    cases = [(0.0, 0)]
                rows = []
                for sd, direction in cases:
                    yaw = math.radians(sd * direction)
                    row = envelope_row(T, N, cyl, yaw)
                    row.update(steerDeg=sd, yawSign=direction, sourceLabel=LABEL[g]['sourceLabel'], group=g)
                    rows.append(row)
                    csv_rows.append(dict(
                        lod=lod, variant=vname, group=g, sourceLabel=LABEL[g]['sourceLabel'],
                        steerDeg=sd, yawSign=direction,
                        restClearMm=row['restClearMm'],
                        maxCompressionMm=row['maxCompressionMm'],
                        compressionLimited=row['compressionLimited'],
                        maxDroopMm=row['maxDroopMm'],
                        droopLimited=row['droopLimited'],
                        compressionContactPart=(row['firstCompressionContact'] or {}).get('part'),
                        compressionContactBumpMm=(row['firstCompressionContact'] or {}).get('bumpMm'),
                        compressionContactAngleDeg=((row['firstCompressionContact'] or {}).get('location') or {}).get('angleDeg'),
                        droopContactPart=(row['firstDroopContact'] or {}).get('part'),
                        droopContactBumpMm=(row['firstDroopContact'] or {}).get('bumpMm'),
                    ))
                    print(lod, vname, LABEL[g]['sourceLabel'], sd, direction, 'comp', row['maxCompressionMm'], 'droop', row['maxDroopMm'], flush=True)
                vout['dynamic'][f'g{g}'] = rows
            results[lod]['variants'][vname] = vout

    # suggestions from R2 near, engineering
    def collect_limits(lod, variant):
        comps = []
        droops = []
        for g in (1, 2, 3, 4):
            for row in results[lod]['variants'][variant]['dynamic'][f'g{g}']:
                if row['maxCompressionMm'] is not None:
                    comps.append((row['maxCompressionMm'], lod, variant, LABEL[g]['sourceLabel'], row['steerDeg'], row['yawSign']))
                if row['maxDroopMm'] is not None:
                    droops.append((row['maxDroopMm'], lod, variant, LABEL[g]['sourceLabel'], row['steerDeg'], row['yawSign']))
        return comps, droops

    suggestions = {}
    for variant in ('R2', 'restored18'):
        comps, droops = collect_limits('near', variant)
        cmin = min(comps, key=lambda t: t[0])
        dmin = min(droops, key=lambda t: t[0])
        suggestions[variant] = dict(
            minMaxCompressionMm=cmin[0],
            compressionCase=dict(lod=cmin[1], wheel=cmin[3], steerDeg=cmin[4], yawSign=cmin[5]),
            suggestedCompressionMm=round(min(TRAVEL_LIMIT_M * 1000, cmin[0] - MARGIN_MM), 1),
            minMaxDroopMm=dmin[0],
            droopCase=dict(lod=dmin[1], wheel=dmin[3], steerDeg=dmin[4], yawSign=dmin[5]),
            suggestedDroopMm=None,
            marginMm=MARGIN_MM,
            genericSweepRangeMm=[-220, 220],
            physics0SteerLimitRad=STEER_LIMIT_RAD,
        )

    # progressive bump-stop proposal, engineering estimate
    sug = suggestions['R2']['suggestedCompressionMm']
    progressive = dict(
        note='工程估計，非官方。緩衝塊在建議行程前開始漸進介入，到建議行程時限制繼續壓縮。',
        engageStartMm=round(max(0.0, sug - 25.0), 1),
        fullMm=sug,
        curve=[
            dict(compressionMm=round(max(0.0, sug - 25.0), 1), relativeRate=0.0),
            dict(compressionMm=round(max(0.0, sug - 15.0), 1), relativeRate=0.35),
            dict(compressionMm=round(max(0.0, sug - 7.0), 1), relativeRate=0.70),
            dict(compressionMm=sug, relativeRate=1.0),
        ],
    )

    labels = []
    for g, info in LABEL.items():
        engine_side = 'engine -X（若 +X 為駕駛左側，則此側是駕駛右側）' if info['sourceX'] < 0 else 'engine +X（駕駛左側）'
        labels.append(dict(
            group=g,
            sourceLabel=info['sourceLabel'],
            sourceCenterX=info['sourceX'],
            engineSide=engine_side,
            note='只做標籤對照，不鏡像幾何。',
        ))

    summary = dict(
        year='2019 pre-facelift',
        innerAckermannDeg=inner,
        outerAckermannDeg=outer,
        steerAnglesDeg=angles,
        stepMm=1,
        bumpRangeMm=[-220, 220],
        marginMm=MARGIN_MM,
        steeringWheel=dict(sourceX=-0.37, side='-X', required='+X 為左駕', action='第二階段修正，本階段不移動'),
        labels=labels,
        plate=plate_info,
        normals={k: {kk: vv for kk, vv in v.items() if kk != 'samples'} for k, v in normals.items()},
        photo=photo,
        suggestions=suggestions,
        progressiveBumpStop=progressive,
        restoredVertexCount={lod: results[lod]['restoredVertexCount'] for lod in results},
        sourceSha256={lod: sha256(SRC / f'{lod}-m8.bin') for lod in ('near', 'far', 'cinema')},
    )
    (DATA / 'stage1-summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2))
    (DATA / 'stage1-envelope.json').write_text(json.dumps(results, ensure_ascii=False, indent=2))
    (DATA / 'normals-short.json').write_text(json.dumps(normals, ensure_ascii=False, indent=2))
    with (DATA / 'stage1-envelope.csv').open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(csv_rows[0].keys()))
        w.writeheader()
        w.writerows(csv_rows)
    with (DATA / 'normals-short.csv').open('w', newline='') as f:
        fields = ['lod', 'index', 'x', 'y', 'z', 'length', 'role', 'group', 'zero']
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for lod in normals:
            for row in normals[lod]['samples']:
                w.writerow(row)
    import sys as _sys
    _sys.dont_write_bytecode = True
    import importlib.util
    _spec = importlib.util.spec_from_file_location('label_data', Path(__file__).with_name('label_data.py'))
    _mod = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(_mod)
    _mod.apply()
    print('DONE', json.dumps(suggestions, ensure_ascii=False))

if __name__ == '__main__':
    main()
