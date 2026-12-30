#!/usr/bin/env python3
"""BMW E92 M3 wheel-envelope measurement. Read-only with respect to the model."""
import argparse, csv, ctypes, hashlib, json, math, shutil, subprocess, sys, tempfile, zipfile
from pathlib import Path
import numpy as np

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from arch_sweep import parse_bin, tyre_cyl, ackermann, clearance

REPO = ROOT.parents[2]
LO, HI = -284, 225
MARGIN = 7

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def writecsv(path, rows):
    rows = list(rows)
    if not rows:
        raise RuntimeError(f"No rows for {path}")
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()), lineterminator=chr(10))
        w.writeheader()
        w.writerows(rows)
    tmp.replace(path)

def mm(x):
    return None if x is None or not np.isfinite(x) or x > 1e8 else round(float(x) * 1000, 2)

def intervals(values, mask):
    out = []
    start = prev = None
    for v, ok in zip(values, mask):
        v = int(v)
        if ok and start is None:
            start = v
        if not ok and start is not None:
            out.append([start, prev]); start = None
        prev = v
    if start is not None:
        out.append([start, prev])
    return out

class Sweep:
    def __init__(self, temp):
        cc = shutil.which("cc") or shutil.which("gcc")
        if not cc:
            raise RuntimeError("A C compiler (cc or gcc) is required.")
        libpath = Path(temp) / "sweep.so"
        subprocess.run([cc, "-O2", "-shared", "-fPIC", str(ROOT/"tools/sweep.c"), "-lm", "-o", str(libpath)], check=True)
        self.lib = ctypes.CDLL(str(libpath))
        dp = ctypes.POINTER(ctypes.c_double)
        ip = ctypes.POINTER(ctypes.c_int)
        self.lib.sweep.argtypes = [dp, ctypes.c_int] + [ctypes.c_double]*6 + [dp, ctypes.c_int, dp, ip]
        self.lib.sweep.restype = None

    def __call__(self, T, q, yaw, bumps, hw=None, R=None):
        T = np.ascontiguousarray(T, dtype=np.float64)
        B = np.ascontiguousarray(bumps, dtype=np.float64)
        out = np.empty(len(B), dtype=np.float64)
        idx = np.empty(len(B), dtype=np.int32)
        dp = ctypes.POINTER(ctypes.c_double); ip = ctypes.POINTER(ctypes.c_int)
        self.lib.sweep(T.ctypes.data_as(dp), len(T), float(q["hx"]), float(q["hy"]), float(q["hz"]),
                       float(yaw), float(q["halfw"] if hw is None else hw), float(q["R"] if R is None else R),
                       B.ctypes.data_as(dp), len(B), out.ctypes.data_as(dp), idx.ctypes.data_as(ip))
        return out, idx

def load(P, lod):
    path = P / f"{lod}.bin"
    M = parse_bin(path)
    b = path.read_bytes()
    nv, ni = len(M["p"]), len(M["idx"])
    assert len(b) == 20 + nv*12 + ni*2, "Expected original uint16 packed format"
    I = M["idx"].reshape(-1, 3)
    assert I.min() >= 0 and I.max() < nv
    G = M["g"][I]
    assert np.all(G == G[:, :1])
    assert np.all(np.isfinite(M["p"]))
    names = np.empty(len(I), dtype=object)
    end = 0
    for o in json.loads((P/f"{lod}-components.json").read_text()):
        assert o["firstIndex"] == end
        a = end//3; end += o["indexCount"]; z = end//3
        names[a:z] = o["name"]
        if z > a:
            assert np.all(G[a:z, 0] == o["group"])
    assert end == ni
    return M, I, G[:, 0], names

def transform(T, center, yaw=0.0, bump=0.0, spin=0.0):
    Q = np.array(T, dtype=np.float64, copy=True) - center
    y, z = Q[..., 1].copy(), Q[..., 2].copy()
    cs, ss = math.cos(spin), math.sin(spin)
    Q[..., 1] = cs*y - ss*z
    Q[..., 2] = ss*y + cs*z
    x, y = Q[..., 0].copy(), Q[..., 1].copy()
    c, s = math.cos(yaw), math.sin(yaw)
    Q[..., 0] = c*x - s*y
    Q[..., 1] = s*x + c*y
    Q += center
    Q[..., 2] += bump
    return Q

def intersections(A, B, return_indices=False):
    """Separating-axis triangle/triangle test, including coplanar separation axes."""
    if not len(A) or not len(B):
        return (0, np.empty(0, dtype=int)) if return_indices else 0
    blo, bhi = B.min(1), B.max(1)
    alo, ahi = A.min(1), A.max(1)
    keep = np.all((bhi >= alo.min(0)-1e-10) & (blo <= ahi.max(0)+1e-10), axis=1)
    ids = np.flatnonzero(keep)
    if not len(ids):
        return (0, ids) if return_indices else 0
    BB = B[ids]; blo = blo[ids]; bhi = bhi[ids]
    count = 0
    hit = []
    for start in range(0, len(A), 48):
        aa = A[start:start+48]
        m = np.all((ahi[start:start+48, None, :] >= blo[None, :, :]-1e-10) &
                   (alo[start:start+48, None, :] <= bhi[None, :, :]+1e-10), axis=2)
        ai, bi = np.nonzero(m)
        if not len(ai):
            continue
        X, Y = aa[ai], BB[bi]
        ex = np.roll(X, -1, axis=1)-X
        ey = np.roll(Y, -1, axis=1)-Y
        nx = np.cross(ex[:, 0], ex[:, 1]); ny = np.cross(ey[:, 0], ey[:, 1])
        axes = [nx, ny]
        axes += [np.cross(ex[:, i], ey[:, j]) for i in range(3) for j in range(3)]
        axes += [np.cross(nx, ex[:, i]) for i in range(3)]
        axes += [np.cross(ny, ey[:, i]) for i in range(3)]
        ok = np.ones(len(X), dtype=bool)
        origin = X[:, 0, :]
        XX = X-origin[:, None, :]; YY = Y-origin[:, None, :]
        for ax in axes:
            norm = np.linalg.norm(ax, axis=1)
            valid = norm > 1e-18
            u = ax / np.where(valid, norm, 1)[:, None]
            px = np.einsum("nki,ni->nk", XX, u)
            py = np.einsum("nki,ni->nk", YY, u)
            sep = (px.max(1) < py.min(1)-1e-9) | (py.max(1) < px.min(1)-1e-9)
            ok &= ~(valid & sep)
            if not ok.any():
                break
        count += int(ok.sum())
        if return_indices:
            hit.extend(ids[bi[ok]].tolist())
    return (count, np.array(hit, dtype=int)) if return_indices else count

def ray_section(T, N, q, angle, fractions):
    th = math.radians(angle)
    D = np.array([0., math.cos(th), math.sin(th)])
    e1 = T[:, 1]-T[:, 0]; e2 = T[:, 2]-T[:, 0]
    h = np.cross(D, e2)
    det = np.einsum("ij,ij->i", e1, h)
    valid = np.abs(det) > 1e-14
    inv = np.divide(1., det, out=np.zeros_like(det), where=valid)
    best = None
    outward = 1 if q["hx"] > 0 else -1
    for fr in fractions:
        O = np.array([q["hx"] + outward*fr*q["halfw"], q["hy"], q["hz"]])
        s = O-T[:, 0]
        u = inv*np.einsum("ij,ij->i", s, h)
        vq = np.cross(s, e1)
        v = inv*(vq @ D)
        t = inv*np.einsum("ij,ij->i", e2, vq)
        ok = valid & (u >= -1e-9) & (v >= -1e-9) & (u+v <= 1+1e-9) & (t >= 0) & (t < q["R"]+.45)
        if ok.any():
            k = np.flatnonzero(ok)[np.argmin(t[ok])]
            if best is None or t[k] < best[0]:
                best = (float(t[k]), str(N[k]), O+t[k]*D)
    return best

def limit(cl, N, T, bumps):
    i0 = int(np.flatnonzero(bumps == 0)[0])
    if cl[i0] <= 0:
        return None, i0
    j = i0
    while j+1 < len(cl) and cl[j+1] > 0:
        j += 1
    return int(bumps[j]), (j+1 if j+1 < len(cl) else None)

def cylinder_bounds(q, yaw, zlo=0., zhi=0.):
    ex = q["halfw"]*abs(math.cos(yaw)) + q["R"]*abs(math.sin(yaw))
    ey = q["halfw"]*abs(math.sin(yaw)) + q["R"]*abs(math.cos(yaw))
    return [q["hx"]-ex, q["hx"]+ex, q["hy"]-ey, q["hy"]+ey,
            q["hz"]-q["R"]+zlo, q["hz"]+q["R"]+zhi]

def bound_dict(b):
    return {k: round(float(v)*1000, 2) for k, v in zip(
        ["xmin_mm","xmax_mm","ymin_mm","ymax_mm","zmin_mm","zmax_mm"], b)}

def steer_cases(q):
    L = 2.761
    inner = math.degrees(abs(ackermann(.52, abs(q["hx"]), L)))
    outer = math.degrees(abs(ackermann(.52, -abs(q["hx"]), L)))
    result = [0.]
    for sign in (1, -1):
        is_inner = (sign > 0) == (q["hx"] > 0)
        maximum = inner if is_inner else outer
        for a in list(range(5, 40, 5))+[maximum]:
            if a <= maximum+1e-9:
                value = sign*float(a)
                if not any(abs(value-v)<1e-8 for v in result):
                    result.append(value)
    return sorted(result), inner, outer

def base_name(n):
    return str(n).split(".")[0]

def run(P, D):
    D.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((ROOT/"input-manifest.json").read_text())
    for name, digest in manifest["sha256"].items():
        if sha(P/name) != digest:
            raise RuntimeError(f"Input checksum mismatch: {name}")
    spec = json.loads((P/"spec.json").read_text())
    original_qa = json.loads((P/"qa.json").read_text())
    static, profiles, dynamic, components, calipers, calbody = [], [], [], [], [], []
    summary = {"wheels": {}, "checks": [], "inventory": {}}
    bumps = np.arange(LO, HI+1, dtype=int)
    bm = bumps/1000
    i0 = int(np.flatnonzero(bumps == 0)[0])

    with tempfile.TemporaryDirectory(prefix="e92-sweep-") as temp:
        sw = Sweep(temp)
        for lod in ("near", "far"):
            M, I, G, names = load(P, lod)
            pts = M["p"]; tris = pts[I]
            body = G == 0
            bodyT = np.ascontiguousarray(tris[body]); bodyN = names[body]
            summary["inventory"][lod] = dict(
                vertices=len(pts), triangles=len(I), roles=sorted(set(M["m"].tolist())),
                role12_vertices=int(np.sum(M["m"] == 12)), groups=sorted(set(M["g"].tolist())),
                bounds_mm=bound_dict([pts[:,0].min(),pts[:,0].max(),pts[:,1].min(),pts[:,1].max(),
                                      pts[:,2].min(),pts[:,2].max()]),
                steering_wheel_x_mm=mm(float(np.mean(tris[np.array([str(n).startswith("steering rim") for n in names])][:,:,0]))),
                components=len(json.loads((P/f"{lod}-components.json").read_text())))
            for g in range(1, 5):
                front = g <= 2
                axle = "front" if front else "rear"
                hy = float(spec["wheel_geometry"][f"{axle}_axle_y"])
                hr = float(spec["wheel_geometry"][f"{axle}_radius_m"])
                assert abs(float(M["ax"][0 if front else 1])-hy) < 1e-6
                tyre = tris[(G == g) & (M["m"][I[:,0]] == 10)]
                tv = tyre.reshape(-1,3)
                q = tyre_cyl(tv, hy, hr); q.update(hy=hy, hz=hr)
                center = np.array([q["hx"],hy,hr])
                side = "L" if q["hx"] > 0 else "R"
                wheel = side + ("F" if front else "R")
                key = f"{lod}_{wheel}"
                original_label = ["LF","RF","LR","RR"][g-1]
                common = dict(lod=lod, wheel=wheel, group=g, handoff_label=original_label)
                freq = spec["estimated_not_oem"][f"suspension_frequency_{axle}"]
                stiff = 38*(freq/1.55)**2
                up = .22-9.81/(4*stiff); down = -.22-9.81/(4*stiff)

                # Conservative bounding-box selection; do not filter by triangle centre.
                reach = math.hypot(q["R"]+.01, q["halfw"]+.01)+.255  # retain nearby surfaces for positive clearance
                lo, hi = bodyT.min(1), bodyT.max(1)
                sel = ((hi[:,0] >= q["hx"]-reach) & (lo[:,0] <= q["hx"]+reach) &
                       (hi[:,1] >= hy-reach) & (lo[:,1] <= hy+reach) &
                       (hi[:,2] >= hr+bm[0]-reach) & (lo[:,2] <= hr+bm[-1]+reach))
                T = np.ascontiguousarray(bodyT[sel]); N = bodyN[sel]

                allwheel = tris[G == g].reshape(-1,3)
                tread = tris[(G == g) & np.array([base_name(n) == "tread groove" for n in names])]
                conservativeR = q["R"]
                if len(tread):
                    tp = tread.reshape(-1,3)
                    conservativeR = max(conservativeR, float(np.hypot(tp[:,1]-hy,tp[:,2]-hr).max()))
                cal = tris[G == g+4]
                static.append(dict(**common,
                    center_x_mm=mm(q["hx"]),center_y_mm=mm(hy),center_z_mm=mm(hr),
                    tyre_radius_mm=mm(q["R"]),tyre_width_mm=mm(2*q["halfw"]),
                    tyre_inner_radius_mm=mm(float(np.hypot(tv[:,1]-hy,tv[:,2]-hr).min())),
                    tread_max_radius_mm=mm(conservativeR),
                    **bound_dict(cylinder_bounds(q,0.)),
                    tyre_bottom_mm=mm(float(tv[:,2].min())),tyre_top_mm=mm(float(tv[:,2].max())),
                    body_candidate_triangles=len(T)))

                # 9 axial sections per band, inset 0.2% to avoid boundary ambiguity.
                profile_sel = ((hi[:,0]>=q["xlo"]-.001)&(lo[:,0]<=q["xhi"]+.001)&
                               (hi[:,1]>=hy-q["R"]-.45)&(lo[:,1]<=hy+q["R"]+.45)&
                               (hi[:,2]>=hr-q["R"]-.45)&(lo[:,2]<=hr+q["R"]+.45))
                PT, PN = bodyT[profile_sel],bodyN[profile_sel]
                for angle in range(0,181,10):
                    for band, fracs in (("inner",np.linspace(-.998,-.1,9)),
                                        ("outer",np.linspace(.1,.998,9))):
                        hit = ray_section(PT,PN,q,angle,fracs)
                        profiles.append(dict(**common,profile_angle_deg=angle,band=band,
                            body_radius_mm=mm(hit[0]) if hit else None,
                            radial_gap_mm=mm(hit[0]-q["R"]) if hit else None,
                            body_x_mm=mm(hit[2][0]) if hit else None,
                            body_y_mm=mm(hit[2][1]) if hit else None,
                            body_z_mm=mm(hit[2][2]) if hit else None,
                            component=hit[1] if hit else ""))

                # Side-view projection of the visible rolled lip, which can sit
                # outboard of the tyre and therefore be missed by axial sections.
                lipmask=(G==0)&np.array([base_name(n)=="rolled arch lip" for n in names])
                lipmask &= np.sign(tris[:,:,0].mean(1)) == np.sign(q["hx"])
                lipmask &= np.abs(tris[:,:,1].mean(1)-hy)<.6
                lv=tris[lipmask].reshape(-1,3)
                lr=np.hypot(lv[:,1]-hy,lv[:,2]-hr)
                la=np.degrees(np.arctan2(lv[:,2]-hr,lv[:,1]-hy))
                for angle in range(0,181,10):
                    lm=np.abs(la-angle)<=5
                    if lm.any():
                        k=int(np.flatnonzero(lm)[np.argmin(lr[lm])])
                        profiles.append(dict(**common,profile_angle_deg=angle,band="visible_lip_side_projection",
                            body_radius_mm=mm(lr[k]),radial_gap_mm=mm(lr[k]-q["R"]),
                            body_x_mm=mm(lv[k,0]),body_y_mm=mm(lv[k,1]),body_z_mm=mm(lv[k,2]),
                            component="rolled arch lip"))
                if front:
                    angles, inner, outer = steer_cases(q)
                else:
                    angles, inner, outer = [0.],0.,0.

                # Per-component diagnostic decomposition at every steering angle.
                # Only components reaching the wheel's swept neighbourhood matter.
                unique_names = sorted(set(str(n) for n in N))
                union = None
                wheel_rows = []
                for angle in angles:
                    yaw = math.radians(angle)
                    cl, idx = sw(T,q,yaw,bm)
                    crosscheck_angles = [0.] if not front else [0.,angles[0],angles[-1]]
                    if angle in crosscheck_angles:
                        for btest in (0.,.06):
                            ref = clearance(bodyT,bodyN,q["hx"],hy,hr+btest,yaw,q["halfw"],q["R"])[0]
                            got = float(sw(T,q,yaw,[btest])[0][0])
                            delta = abs(ref-got)
                            if delta > 1e-7:
                                raise RuntimeError(f"Reference mismatch {key} {angle} {btest}: {ref} {got}")
                            summary["checks"].append(delta)

                    maximum, hit = limit(cl,N,T,bumps)
                    tread_cl = sw(T,q,yaw,bm,R=conservativeR)[0] if len(tread) else cl
                    tread_max,_ = limit(tread_cl,N,T,bumps)
                    droop = None
                    if cl[i0] > 0:
                        j=i0
                        while j-1>=0 and cl[j-1]>0: j-=1
                        droop=int(bumps[j])
                    first_down_free = None
                    if cl[i0] <= 0:
                        for j in range(i0-1,-1,-1):
                            if cl[j]>0:
                                first_down_free=int(bumps[j]);break

                    # Exact reference endpoints and selected diagnostic positions.
                    extra = sw(T,q,yaw,[down,-.1,up])[0]
                    free = intervals(bumps,cl>0)
                    limN = str(N[idx[hit]]) if hit is not None and idx[hit]>=0 else ""
                    limC = T[idx[hit]].mean(0) if hit is not None and idx[hit]>=0 else None
                    allowed = math.floor(maximum-MARGIN) if maximum is not None and maximum>=MARGIN else None

                    # Diagnostic only: which components interfere, and what remains if
                    # the currently interfering rear floor is removed from the analysis.
                    comp_masks = {}
                    for name in unique_names:
                        mask = N == name
                        ct = T[mask]
                        if not len(ct): continue
                        cc, _ = sw(ct,q,yaw,np.array([down/1,0.,.06,.12,up]))
                        full,_=sw(ct,q,yaw,bm)
                        if np.min(full) <= 0 or np.min(cc) <= 0:
                            bad=full<=0
                            components.append(dict(**common,steer_deg=round(angle,3),component=name,
                                reference_droop_clearance_mm=mm(cc[0]),neutral_clearance_mm=mm(cc[1]),
                                at_60mm_clearance_mm=mm(cc[2]),at_120mm_clearance_mm=mm(cc[3]),
                                reference_bump_clearance_mm=mm(cc[4]),
                                minimum_clearance_mm=mm(float(full.min())),
                                collision_intervals_mm=json.dumps(intervals(bumps,bad))))
                    nofloor = ~np.array([base_name(n)=="fixed floor" for n in N])
                    cf = sw(np.ascontiguousarray(T[nofloor]),q,yaw,bm)[0] if not front else cl
                    diagnostic,_=limit(cf,N,T,bumps)

                    bounds=cylinder_bounds(q,yaw)
                    swept=cylinder_bounds(q,yaw,down,up)
                    if union is None: union=list(swept)
                    else:
                        for k in range(0,6,2):
                            union[k]=min(union[k],swept[k]);union[k+1]=max(union[k+1],swept[k+1])
                    turn="straight" if angle==0 else ("inner" if (angle>0)==(q["hx"]>0) else "outer")
                    row=dict(**common,steer_deg=round(angle,3),turn=turn,
                        neutral_clearance_mm=mm(cl[i0]),
                        reference_droop_clearance_mm=mm(extra[0]),
                        reference_bump_clearance_mm=mm(extra[2]),
                        max_compression_mm=maximum,
                        allowed_compression_with_7mm_margin=allowed,
                        max_compression_including_tread_mm=tread_max,
                        allowed_continuous_droop_mm=droop,
                        nearest_free_droop_if_neutral_collision_mm=first_down_free,
                        free_intervals_mm=json.dumps(free),
                        diagnostic_without_rear_floor_mm=diagnostic if not front else None,
                        limiting_component=limN,
                        limiting_bump_mm=int(bumps[hit]) if hit is not None else None,
                        limiting_triangle_center_x_mm=mm(limC[0]) if limC is not None else None,
                        limiting_triangle_center_y_mm=mm(limC[1]) if limC is not None else None,
                        limiting_triangle_center_z_mm=mm(limC[2]) if limC is not None else None,
                        **bound_dict(bounds))
                    dynamic.append(row);wheel_rows.append(row)

                # Denser angular check: conservative tyre envelope at every 1 degree.
                dense_angles=[0.] if not front else sorted(set(
                    [float(a) for a in range(-math.floor(outer if q["hx"]>0 else inner),
                                           math.floor(inner if q["hx"]>0 else outer)+1)] + angles))
                dense_values=[]
                for da in dense_angles:
                    dc,di=sw(T,q,math.radians(da),bm,R=conservativeR)
                    dm,dh=limit(dc,N,T,bumps)
                    dense_values.append((da,dm,float(dc[i0]),
                        str(N[di[dh]]) if dh is not None and di[dh]>=0 else ""))
                valid_dense=[v for v in dense_values if v[1] is not None]
                worst=min(valid_dense,key=lambda v:v[1]) if valid_dense else None
                dense_summary=dict(samples=len(dense_values),
                    neutral_collision_samples=sum(v[1] is None for v in dense_values),
                    minimum_compression_mm=worst[1] if worst else None,
                    worst_steer_deg=round(worst[0],3) if worst else None,
                    worst_component=worst[3] if worst else None,
                    rows=[dict(steer_deg=round(v[0],3),max_compression_mm=v[1],
                               neutral_clearance_mm=mm(v[2]),limiting_component=v[3]) for v in dense_values])
                summary.setdefault("dense_sweep",{})[key]=dense_summary

                # Caliper versus each spinning component class.
                c0=center
                cr=np.hypot(cal[:,:,1]-hy,cal[:,:,2]-hr)
                tire_inner=float(np.hypot(tv[:,1]-hy,tv[:,2]-hr).min())
                ro=tris[(G==g)&np.array([base_name(n)=="ventilated brake rotor" for n in names])]
                wheel_parts=np.array([base_name(n) for n in names])
                partclasses=sorted(set(wheel_parts[G==g].tolist()))
                for spin_deg in (0,9,18,27,36,45,54,63,72,90):
                    for part in partclasses:
                        B=tris[(G==g)&(wheel_parts==part)]
                        if spin_deg: B=transform(B,c0,spin=math.radians(spin_deg))
                        count=intersections(cal,B)
                        calipers.append(dict(**common,caliper_group=g+4,spin_deg=spin_deg,
                                             component=part,intersecting_triangle_pairs=count))

                # Cross-check neutral triangle results against the supplied historical QA.
                hist=next(x for x in original_qa[lod]["staticNeutralCollisions"] if x["wheel"]==g)
                tyre_cross=intersections(tyre,bodyT)
                cb, hitids=intersections(cal,bodyT,True)

                for name in sorted(set(partclasses)):
                    pass
                cal_angles=[0.] if not front else sorted(set(
                    [a for a in angles if a==0 or abs(a) in (15.,30.) or
                     abs(abs(a)-inner)<1e-8 or abs(abs(a)-outer)<1e-8]))
                cal_bumps=[down,-.2,-.1,0.,.02,.04,.06,.08,.10,.12,.14,up]
                # Body subset covering the caliper's full motion.
                cradius=float(np.linalg.norm(cal.reshape(-1,3)-center,axis=1).max())+.005
                cs=((hi[:,0]>=center[0]-cradius)&(lo[:,0]<=center[0]+cradius)&
                    (hi[:,1]>=center[1]-cradius)&(lo[:,1]<=center[1]+cradius)&
                    (hi[:,2]>=center[2]+down-cradius)&(lo[:,2]<=center[2]+up+cradius))
                CBT=bodyT[cs];CBN=bodyN[cs]
                for angle in cal_angles:
                    for b in cal_bumps:
                        CC=transform(cal,center,yaw=math.radians(angle),bump=b)
                        count,hi_ids=intersections(CC,CBT,True)
                        calbody.append(dict(**common,steer_deg=round(angle,3),compression_mm=mm(b),
                            intersecting_triangle_pairs=count,
                            components=";".join(sorted(set(str(CBN[k]) for k in hi_ids)))))

                outward=1 if q["hx"]>0 else -1
                cu=outward*(cal.reshape(-1,3)[:,0]-q["hx"])
                ru=outward*(ro.reshape(-1,3)[:,0]-q["hx"])
                summary["wheels"][key]=dict(**common,
                    center_m=center.tolist(),tyre_radius_m=q["R"],
                    inner_max_deg=round(inner,4),outer_max_deg=round(outer,4),
                    reference_compression_mm=mm(up),reference_droop_mm=mm(down),
                    dynamic_union_reference_travel_mm=bound_dict(union),
                    caliper=dict(group=g+4,triangles=len(cal),
                        outward_min_mm=mm(cu.min()),outward_max_mm=mm(cu.max()),
                        dy_min_mm=mm(cal[:,:,1].min()-hy),dy_max_mm=mm(cal[:,:,1].max()-hy),
                        dz_min_mm=mm(cal[:,:,2].min()-hr),dz_max_mm=mm(cal[:,:,2].max()-hr),
                        radial_min_mm=mm(cr.min()),radial_max_mm=mm(cr.max()),
                        tyre_inner_radius_mm=mm(tire_inner),
                        radial_excess_beyond_tyre_inner_mm=mm(cr.max()-tire_inner),
                        rotor_axial_half_width_mm=mm(np.max(np.abs(ru))),
                        rotor_outer_radius_mm=mm(float(np.hypot(ro[:,:,1]-hy,ro[:,:,2]-hr).max()))),
                    neutral_triangle_pairs=dict(body_tyre=tyre_cross,body_caliper=cb,
                        tyre_caliper=intersections(cal,tyre)),
                    historical_neutral_triangle_pairs=hist)
                print(lod,wheel,"group",g,"done",
                      [(r["steer_deg"],r["neutral_clearance_mm"],r["max_compression_mm"]) for r in wheel_rows],
                      flush=True)
                flush(D,static,profiles,dynamic,components,calipers,calbody,summary)
    checks=summary.pop("checks")
    summary["reference_crosscheck"]=dict(count=len(checks),max_difference_mm=round(max(checks)*1000,8))
    (D/"summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2)+chr(10))

def flush(D,*args):
    names=["static_envelope.csv","static_profile.csv","dynamic_envelope.csv",
           "component_interference.csv","caliper_wheel.csv","caliper_body.csv"]
    for n,rows in zip(names,args[:-1]):
        if rows: writecsv(D/n,rows)
    p=D/"summary.json"
    p.write_text(json.dumps(args[-1],ensure_ascii=False,indent=2)+chr(10))

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input",type=Path,default=REPO/".local-handoff/input",
                    help="Extracted handoff directory or original BMW-E92-original-Grok-handoff.zip")
    ap.add_argument("--data",type=Path,default=ROOT/"data")
    a=ap.parse_args()
    if a.input.is_file():
        with tempfile.TemporaryDirectory(prefix="e92-input-") as t:
            P=Path(t)
            manifest=json.loads((ROOT/"input-manifest.json").read_text())
            with zipfile.ZipFile(a.input) as z:
                for n in manifest["sha256"]:
                    (P/n).write_bytes(z.read(n))
            run(P,a.data)
    else:
        run(a.input,a.data)

if __name__=="__main__":
    main()
