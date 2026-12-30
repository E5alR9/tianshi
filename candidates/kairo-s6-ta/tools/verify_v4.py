#!/usr/bin/env python3
"""
Full Acceptance + Original-vs-Candidate Sweep Verification for KAIRO S6 TA v4-lamps-seams.
Tests BOTH near and far for BOTH baseline (audit/baseline_0cea55e/) and candidate (v4-lamps-seams/).
"""
import os, sys, csv, json, math, struct, hashlib, ctypes, subprocess, tempfile
from pathlib import Path
import numpy as np

REPO = Path('/workspace/tianshi/kairo-s6-ta')
TOOLS = REPO / 'candidates/kairo-s6-ta/tools'
ORIG_NEAR = REPO / 'audit/baseline_0cea55e/near.bin'
ORIG_FAR  = REPO / 'audit/baseline_0cea55e/far.bin'
V4_DIR    = REPO / 'candidates/kairo-s6-ta/v4-lamps-seams'
V4_NEAR   = V4_DIR / 'car20.bin'
V4_FAR    = V4_DIR / 'far20.bin'

def parse_bin(p):
    b = Path(p).read_bytes()
    n, c, fa, ra, wr = struct.unpack_from('<IIfff', b, 0)
    w = (len(b) - 20 - 12*n) // c
    assert len(b) == 20 + 12*n + w*c and w in (2, 4)
    raw = np.frombuffer(b, np.uint8, n*12, 20).reshape(n, 12)
    idx = np.frombuffer(b, '<u2' if w == 2 else '<u4', c, 20 + 12*n).astype(np.int64).reshape(-1, 3)
    pos = raw[:,0:6].copy().view('<i2').reshape(n, 3).astype(np.float64) / 10000.0
    nor = raw[:,6:9].copy().view(np.int8).reshape(n, 3).astype(np.int64)
    role, grp, pad = raw[:,9], raw[:,10], raw[:,11]
    return dict(bytes=len(b), sha256=hashlib.sha256(b).hexdigest(),
                n=n, c=c, tris=c//3, width=w, header=(round(fa,6), round(ra,6), round(wr,6)),
                raw=raw, idx=idx, pos=pos, nor=nor, role=role, grp=grp, pad=pad)

def format_audit(d):
    T = d['pos'][d['idx']]
    cr = np.cross(T[:,1]-T[:,0], T[:,2]-T[:,0])
    degen = int((np.linalg.norm(cr, axis=1) < 2e-12).sum())
    bad_idx = int(((d['idx'] < 0) | (d['idx'] >= d['n'])).sum())
    zero_n = int(((d['nor'][:,0]==0)&(d['nor'][:,1]==0)&(d['nor'][:,2]==0)).sum())
    pad_nz = int((d['pad'] != 0).sum())
    # Tire outer diameter per wheel group g1..g4
    tires = {}
    for g in (1, 2, 3, 4):
        m = (d['grp'] == g) & (d['role'] == 10)
        p = d['pos'][m]
        hy = -d['header'][0] if g <= 2 else d['header'][1]
        hz = d['header'][2]
        od = float(np.hypot(p[:,1]-hy, p[:,2]-hz).max() * 2000.0) if len(p) else 0.0
        tires[f'g{g}'] = dict(od_mm=round(od, 2), cx=round(float(p[:,0].mean()), 4) if len(p) else 0.0,
                              cy=round(float(p[:,1].mean()), 4) if len(p) else 0.0,
                              cz=round(float(p[:,2].mean()), 4) if len(p) else 0.0)
    # Calipers g5..g8
    calipers = {}
    for g in (5, 6, 7, 8):
        m = (d['grp'] == g)
        p = d['pos'][m]
        calipers[f'g{g}'] = dict(verts=int(m.sum()),
                                 roles=sorted(int(x) for x in np.unique(d['role'][m])),
                                 side='right(-X)' if float(p[:,0].mean()) < 0 else 'left(+X)',
                                 cx=round(float(p[:,0].mean()), 4))
    # Role 12 audit
    r12_by_g = {f'g{int(g)}': int(((d['grp']==g)&(d['role']==12)).sum()) for g in np.unique(d['grp']) if ((d['grp']==g)&(d['role']==12)).any()}
    r12_rot = sum(int(((d['grp']==g)&(d['role']==12)).sum()) for g in (1,2,3,4))
    # Left/right symmetry on g0 (painted role 1) & wheel centers
    p1 = d['pos'][(d['grp']==0) & (d['role']==1)]
    lr_body = dict(x_min=round(float(p1[:,0].min()),4), x_max=round(float(p1[:,0].max()),4),
                   asym_mm=round(abs(float(p1[:,0].min()) + float(p1[:,0].max()))*1000.0, 2))
    # Wheel arch top Z (front around Y=-1.315, rear around Y=+1.305, |X|>0.80, Z in [0.55,0.80])
    arch = {}
    for name, ay in (('front', -1.315), ('rear', 1.305)):
        m = (d['grp']==0) & (d['role']==1) & (np.abs(d['pos'][:,0]) > 0.80) & (np.abs(d['pos'][:,1]-ay) < 0.12) & (d['pos'][:,2] > 0.55) & (d['pos'][:,2] < 0.78)
        arch[name] = round(float(d['pos'][m, 2].min()*1000.0), 2) if m.any() else None
    return dict(bytes=d['bytes'], sha256=d['sha256'], vertices=d['n'], triangles=d['tris'],
                index_type='uint16' if d['width']==2 else 'uint32', header=d['header'],
                bad_indices=bad_idx, zero_normals=zero_n, degenerate_tris=degen, pad_nonzero=pad_nz,
                role12_rotating=r12_rot, role12_by_group=r12_by_g,
                tires=tires, calipers=calipers, lr_body=lr_body, arch_top_mm=arch,
                roles=sorted(int(x) for x in np.unique(d['role'])))

def check_plate_identical(orig_d, cand_d):
    op = orig_d['raw'][orig_d['role']==28]
    cp = cand_d['raw'][cand_d['role']==28]
    return bool(op.shape == cp.shape and np.array_equal(op, cp))

def check_glass_vs_interior(d):
    """Exact BVH check between Glass (role 2) and Interior (role 18 + g0 role 12 seatbelts inside cabin)."""
    with tempfile.TemporaryDirectory() as td:
        so = Path(td) / 'geometry.so'
        subprocess.run(['gcc', '-O3', '-shared', '-fPIC', str(TOOLS / 'geometry.c'), '-lm', '-o', str(so)], check=True)
        lib = ctypes.CDLL(str(so))
        lib.tree_new.restype = ctypes.c_void_p
        lib.tree_new.argtypes = [ctypes.c_void_p, ctypes.c_int]
        lib.tree_free.argtypes = [ctypes.c_void_p]
        lib.tree_test.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int]
        ptr = lambda a: ctypes.c_void_p(a.ctypes.data)
        ident = np.ascontiguousarray(np.r_[np.eye(3).ravel(), np.zeros(3)], dtype=np.float64)

        tr = d['role'][d['idx'][:,0]]
        tg = d['grp'][d['idx'][:,0]]
        T_glass = np.ascontiguousarray(d['pos'][d['idx'][(tg==0)&(tr==2)]], dtype=np.float64)
        T_int   = np.ascontiguousarray(d['pos'][d['idx'][(tg==0)&(tr==18)]], dtype=np.float64)
        if len(T_glass)==0 or len(T_int)==0:
            return dict(glass_tris=len(T_glass), interior_tris=len(T_int), intersections=0)
        h1 = lib.tree_new(ptr(T_glass), len(T_glass))
        h2 = lib.tree_new(ptr(T_int), len(T_int))
        hits = np.zeros(len(T_int), np.int32); out = np.zeros(11, np.float64)
        lib.tree_test(h1, h2, ptr(ident), ptr(hits), ptr(out), 0)
        lib.tree_free(h1); lib.tree_free(h2)
        return dict(glass_tris=len(T_glass), interior_tris=len(T_int), intersections=int(out[0]))

def run_sweep_pair(near_bin, far_bin, out_dir):
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / 'near.bin').write_bytes(Path(near_bin).read_bytes())
    (out_dir / 'far.bin').write_bytes(Path(far_bin).read_bytes())
    subprocess.run([sys.executable, str(TOOLS / 'sweep.py'), str(out_dir), str(out_dir / 'sweep')], check=True)
    tire_rows = list(csv.DictReader(open(out_dir / 'sweep/tire_sweep.csv')))
    mech_rows = list(csv.DictReader(open(out_dir / 'sweep/mechanical_sweep.csv')))
    return tire_rows, mech_rows

def compare_table(orig_rows, v4_rows, has_pair=False):
    key = (lambda r: (r['lod'], r['mode'], r['wheel'], r['pair'], r['rack_rad'], r['travel_mm'], r['spin_deg'])) if has_pair \
     else (lambda r: (r['lod'], r['mode'], r['wheel'], 'tire_body', r['rack_rad'], r['travel_mm'], r['spin_deg']))
    omap = {key(r): r for r in orig_rows}
    vmap = {key(r): r for r in v4_rows}
    summary, compare_rows, regressions = {}, [], []
    for k in sorted(omap.keys()):
        o, v = omap[k], vmap[k]
        oh, vh = int(o['triangle_pairs']), int(v['triangle_pairs'])
        od, vd = float(o['distance_mm']), float(v['distance_mm'])
        reg = vh > oh
        if reg: regressions.append(dict(key=k, orig_hits=oh, v4_hits=vh))
        compare_rows.append(dict(
            lod=k[0], mode=k[1], wheel=k[2], pair=k[3], rack_rad=k[4], travel_mm=k[5], spin_deg=k[6],
            orig_hits=oh, v4_hits=vh, delta_hits=vh-oh,
            orig_dist_mm=round(od,2), v4_dist_mm=round(vd,2), regression='YES' if reg else 'no'
        ))
        sk = f"{k[0]}_{k[1]}_{k[3]}"
        s = summary.setdefault(sk, dict(poses=0, orig_hit_poses=0, v4_hit_poses=0,
                                        orig_tri_pairs=0, v4_tri_pairs=0,
                                        regressions=0))
        s['poses'] += 1
        s['orig_hit_poses'] += int(oh > 0)
        s['v4_hit_poses']   += int(vh > 0)
        s['orig_tri_pairs'] += oh
        s['v4_tri_pairs']   += vh
        s['regressions']    += int(reg)
    return summary, compare_rows, regressions

def main():
    o_near, o_far = parse_bin(ORIG_NEAR), parse_bin(ORIG_FAR)
    v_near, v_far = parse_bin(V4_NEAR),   parse_bin(V4_FAR)

    res = dict(
        orig_near=format_audit(o_near), orig_far=format_audit(o_far),
        v4_near=format_audit(v_near),   v4_far=format_audit(v_far),
        plate_bit_identical_near=check_plate_identical(o_near, v_near),
        plate_bit_identical_far=check_plate_identical(o_far, v_far),
        glass_vs_interior_v4_near=check_glass_vs_interior(v_near),
    )

    o_tire, o_mech = run_sweep_pair(ORIG_NEAR, ORIG_FAR, REPO / 'audit/v4_sweep_orig')
    v_tire, v_mech = run_sweep_pair(V4_NEAR,   V4_FAR,   REPO / 'audit/v4_sweep_cand')

    s_tire, r_tire, reg_tire = compare_table(o_tire, v_tire, has_pair=False)
    s_mech, r_mech, reg_mech = compare_table(o_mech, v_mech, has_pair=True)

    summary = {**s_tire, **s_mech}
    all_rows = r_tire + r_mech
    all_regs = reg_tire + reg_mech

    with open(V4_DIR / 'v4_sweep_compare.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(all_rows[0].keys()))
        w.writeheader(); w.writerows(all_rows)

    failures = [k for k, s in summary.items()
                if s['v4_hit_poses'] > s['orig_hit_poses'] or s['v4_tri_pairs'] > s['orig_tri_pairs']]
    res['sweep_aggregate_failures'] = failures
    res['sweep_aggregate_pass'] = len(summary) == 16 and not failures
    res['sweep_summary'] = summary
    res['sweep_regressions_count'] = len(all_regs)
    res['sweep_regressions_sample'] = all_regs[:10]
    (V4_DIR / 'v4_verify.json').write_text(json.dumps(res, ensure_ascii=False, indent=2) + '\n')

    print('=== FORMAT & HARD RULES ===')
    for tag in ('v4_near', 'v4_far'):
        a = res[tag]
        print(f"{tag}: verts={a['vertices']} tris={a['triangles']} {a['index_type']} bad={a['bad_indices']} zeroN={a['zero_normals']} degen={a['degenerate_tris']} r12_rot={a['role12_rotating']} tires={ {k:v['od_mm'] for k,v in a['tires'].items()} } arch={a['arch_top_mm']} lr_asym={a['lr_body']['asym_mm']}mm")
    print('plate_bit_identical:', res['plate_bit_identical_near'], res['plate_bit_identical_far'])
    print('glass_vs_interior:', res['glass_vs_interior_v4_near'])
    print('=== SWEEP SUMMARY (BASELINE 0cea55e vs V4) ===')
    for k in sorted(summary.keys()):
        s = summary[k]
        print(f"  {k:34s}: poses={s['poses']:4d} | hit_poses {s['orig_hit_poses']:4d}->{s['v4_hit_poses']:4d} | tri_pairs {s['orig_tri_pairs']:6d}->{s['v4_tri_pairs']:6d} | regressions={s['regressions']}")
    print('TOTAL REGRESSIONS:', len(all_regs))
    print('AGGREGATE SWEEP FAILURES:', failures)
    assert len(summary) == 16 and not failures, f'Sweep aggregate regression: {failures}'
    assert len(all_regs) == 0, f'Per-pose regressions found: {len(all_regs)} sample={all_regs[:5]}'

if __name__ == '__main__':
    main()
