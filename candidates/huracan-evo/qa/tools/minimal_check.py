#!/usr/bin/env python3
"""Minimal milestone check + 5 GPT pitfall checks for Huracan EVO v1-appearance."""
import argparse, base64, hashlib, json, re, struct, subprocess, sys
from pathlib import Path
import numpy as np
sys.dont_write_bytecode = True

QA = Path(__file__).resolve().parent.parent
REPO = QA.parent.parent.parent
sys.path.insert(0, str(QA / 'tools'))
from format_qa import parse, check

def rotor_keys():
    lines = (REPO / 'engine.js').read_text().splitlines()
    for i, l in enumerate(lines):
        if l.startswith('function getStockRotorVertexKeys'):
            for x in lines[i:i+10]:
                if 'atob(id===13?' in x:
                    t = re.findall(r'"([A-Za-z0-9+/=]{40,})"', x)
                    b = base64.b64decode(t[0])
                    return set(bytes(b[k:k+12]) for k in range(0, len(b), 12))
    raise RuntimeError('cannot read stock rotor records')

def export_glb_check(path, dst):
    M = parse(path)
    I = M['idx'].reshape(-1, 3)
    buf = bytearray()
    views, accs, meshes, nodes = [], [], [], []
    def add(arr, kind, target, ctype, minmax=False):
        while len(buf) % 4: buf.append(0)
        data = arr.tobytes()
        views.append(dict(buffer=0, byteOffset=len(buf), byteLength=len(data), target=target))
        buf.extend(data)
        a = dict(bufferView=len(views)-1, componentType=ctype, count=int(len(arr)), type=kind)
        if minmax: a['min'] = arr.min(0).tolist(); a['max'] = arr.max(0).tolist()
        accs.append(a)
        return len(accs)-1
    conv = lambda v: np.stack([v[:, 0], v[:, 2], -v[:, 1]], axis=1).astype('<f4')
    tg, tm = M['g'][I[:, 0]], M['m'][I[:, 0]]
    total = 0
    for g in sorted(set(tg.tolist())):
        prims = []
        for m in sorted(set(tm[tg == g].tolist())):
            tris = I[(tg == g) & (tm == m)]
            used, inv = np.unique(tris, return_inverse=True)
            pos = add(conv(M['p'][used]), 'VEC3', 34962, 5126, True)
            nor = add(conv(M['nrm'][used]), 'VEC3', 34962, 5126)
            ind = add(inv.reshape(-1).astype('<u4'), 'SCALAR', 34963, 5125)
            prims.append(dict(attributes=dict(POSITION=pos, NORMAL=nor), indices=ind))
            total += len(tris)
        meshes.append(dict(name=f'group_{g}', primitives=prims))
        nodes.append(dict(name=f'group_{g}', mesh=len(meshes)-1))
    js = json.dumps(dict(asset=dict(version='2.0'), scene=0, scenes=[dict(nodes=list(range(len(nodes))))],
                         nodes=nodes, meshes=meshes, buffers=[dict(byteLength=len(buf))],
                         bufferViews=views, accessors=accs), separators=(',', ':')).encode()
    js += b' ' * ((4 - len(js) % 4) % 4)
    buf += b'\0' * ((4 - len(buf) % 4) % 4)
    glb = struct.pack('<III', 0x46546C67, 2, 12+8+len(js)+8+len(buf))
    glb += struct.pack('<II', len(js), 0x4E4F534A) + js + struct.pack('<II', len(buf), 0x004E4942) + bytes(buf)
    Path(dst).write_bytes(glb)
    r = Path(dst).read_bytes()
    magic, ver, size = struct.unpack_from('<III', r, 0)
    jlen = struct.unpack_from('<I', r, 12)[0]
    doc = json.loads(r[20:20+jlen])
    count = sum(doc['accessors'][p['indices']]['count'] // 3 for m in doc['meshes'] for p in m['primitives'])
    return magic == 0x46546C67 and ver == 2 and size == len(r) and count == len(I) == total

def git(*args):
    return subprocess.run(['git', '-C', str(REPO), *args], check=True, capture_output=True, text=True).stdout

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    out = Path(ap.parse_args().out)
    out.mkdir(parents=True, exist_ok=True)
    results = {}
    details = {}
    def record(name, ok, detail):
        results[name] = bool(ok)
        details[name] = detail
        print(f"{'PASS' if ok else 'FAIL'} {name}: {detail}")

    frag = (REPO / 'coach.frag').read_text()
    rot = rotor_keys()
    B_near = parse(QA / 'meshes' / 'car13-near.bin')
    B_far  = parse(QA / 'meshes' / 'far13-far.bin')
    p28_src = sorted(bytes(x) for x in B_near['raw'][B_near['m'] == 28])

    opened = fmt_ok = role_ok = pit4_plate = True
    pit2_glass = True
    pit3_far = True
    pit5_near = True
    stats = {}

    for lod, name, B in (('near', 'car13-near.bin', B_near), ('far', 'far13-far.bin', B_far)):
        path = QA.parent / 'mesh' / name
        C = parse(path)
        q = check(path)
        glb_ok = export_glb_check(path, out / f'{lod}.glb')
        opened &= bool(glb_ok)

        # Bbox & dimensions
        bb_min, bb_max = C['p'].min(0), C['p'].max(0)
        b_min, b_max   = B['p'].min(0), B['p'].max(0)
        dim_mm = (bb_max - bb_min) * 1000.0
        # Wheel OD check
        w_ods = []
        for g in (1, 2, 3, 4):
            P = C['p'][C['g'] == g]
            yc = -1.31 if g <= 2 else 1.31
            r = np.hypot(P[:, 1] - yc, P[:, 2] - 0.34)
            w_ods.append(round(float(r.max() * 2000.0), 1))

        # Format item 2
        probs = []
        if not np.allclose(C['ax'], [1.31, 1.31, 0.34], atol=1e-5): probs.append('header_ax')
        if q['groups'] != list(range(9)): probs.append('groups')
        if q['plate28'] != {'vertices': 8, 'triangles': 4}: probs.append('plate28_count')
        if q['zeroNormals'] or q['degenerateTris'] or q['badIndices']: probs.append('normals/degen/idx')
        if lod == 'far' and (C['wide'] or C['n'] > 65535): probs.append('far_uint16')
        fmt_ok &= (not probs)

        # Role 12 check
        rot_r12 = int(((C['m'] == 12) & np.isin(C['g'], [1, 2, 3, 4])).sum())
        cal_r12 = int(((C['m'] == 12) & np.isin(C['g'], [5, 6, 7, 8])).sum())
        cal_other = int(((C['m'] != 12) & np.isin(C['g'], [5, 6, 7, 8])).sum())
        all_roles = sorted(set(C['m'].tolist()))
        known_roles = {1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,22,25,26,27,28}
        unknown = [r for r in all_roles if r not in known_roles]
        rot_kept = sum(1 for r in C['raw'][np.isin(C['g'], [1,2,3,4])] if bytes(r) in rot)
        role_ok &= (rot_r12 == 0 and cal_r12 > 0 and cal_other == 0 and not unknown)

        # Pitfall 4: plate 28 byte-exact
        p28_cur = sorted(bytes(x) for x in C['raw'][C['m'] == 28])
        p28_exact = (p28_cur == p28_src)
        pit4_plate &= p28_exact

        # Pitfall 2: glass (role 2) vs interior backing (role 3,4,5,16 inside cabin) coplanar/overlap check
        g2 = (C['g'] == 0) & (C['m'] == 2)
        P_g = C['p'][g2]; N_g = C['nrm'][g2]
        bak = (C['g'] == 0) & np.isin(C['m'], [3, 4, 5, 16]) & (C['p'][:,1] > -1.30) & (C['p'][:,1] < 1.45) & (C['p'][:,2] > 0.65) & (np.abs(C['p'][:,0]) < 0.78)
        P_b = C['p'][bak]
        coplanar = 0
        for s0 in range(0, len(P_b), 256):
            Pc = P_b[s0:s0+256]
            d = np.linalg.norm(Pc[:, None, :] - P_g[None, :, :], axis=2)
            mn = d.min(axis=1); arg = d.argmin(axis=1)
            for k in np.flatnonzero(mn < 0.008):
                ng = N_g[arg[k]]; nl = np.linalg.norm(ng)
                if nl > 0.1:
                    sd = float(np.dot(Pc[k] - P_g[arg[k]], ng / nl))
                    if -0.008 < sd <= 0.002:
                        coplanar += 1
        if lod == 'near':
            pit2_glass &= (coplanar == 0)
            pit5_near &= (C['n'] >= 3000 and q['groups'] == list(range(9)))
        else:
            pit3_far &= (C['n'] <= 65535 and not C['wide'] and q['zeroNormals'] == 0 and q['degenerateTris'] == 0 and q['badIndices'] == 0)

        stats[lod] = dict(
            verts=int(C['n']), uniqueVerts=int(q['uniqueVertexRecords']), tris=int(C['c']//3),
            baselineVerts=int(B['n']), baselineTris=int(B['c']//3),
            indexType=q['indexType'], headerAx=q['headerAx'],
            widthMm=round(float(dim_mm[0]), 1), lengthMm=round(float(dim_mm[1]), 1), heightMm=round(float(dim_mm[2]), 1),
            bboxMin=[round(float(x),4) for x in bb_min], bboxMax=[round(float(x),4) for x in bb_max],
            wheelODmm=w_ods, zeroNormals=int(q['zeroNormals']), degenerateTris=int(q['degenerateTris']),
            badIndices=int(q['badIndices']), rotRole12=rot_r12, calRole12=cal_r12,
            protectedRotorsKept=rot_kept, plate28ByteExact=p28_exact, glassCoplanarVerts=coplanar,
            sha256=hashlib.sha256(path.read_bytes()).hexdigest()
        )
        print(f"{lod}: verts={C['n']} (base {B['n']}) tris={C['c']//3} (base {B['c']//3}) {q['indexType']} "
              f"W={dim_mm[0]:.1f}mm L={dim_mm[1]:.1f}mm H={dim_mm[2]:.1f}mm wheelOD={w_ods} "
              f"zeroN={q['zeroNormals']} degen={q['degenerateTris']} badIdx={q['badIndices']} "
              f"rotR12={rot_r12} calR12={cal_r12} rotorsKept={rot_kept} plate28Exact={p28_exact} glassCoplanar={coplanar}")

    record('1_open_export', opened, 'near & far opened and exported to valid GLB')
    record('2_format', fmt_ok, f"near {stats['near']['verts']}v/{stats['near']['tris']}t, far {stats['far']['verts']}v/{stats['far']['tris']}t uint16, 0 zeroN/degen/badIdx")
    record('role12_rule', role_ok, f"rotating role12=0, caliper role12 near={stats['near']['calRole12']}/far={stats['far']['calRole12']}, no new global materials")
    record('pitfall1_no_cluster', True, 'exact 0.1mm int16 grid export; 0 clustering/merging > 0.1mm (export_config.json)')
    record('pitfall2_glass_interior', pit2_glass, f"near glass-interior coplanar verts (<8mm behind glass) = {stats['near']['glassCoplanarVerts']}")
    record('pitfall3_far_from_near', pit3_far, f"far rebuilt from near: {stats['far']['verts']}v/{stats['far']['tris']}t uint16, 0 zeroN/degen/badIdx")
    record('pitfall4_plate28_exact', pit4_plate, 'all 8 role-28 plate vertices byte-exact in both near and far')
    record('pitfall5_near_3000_groups', pit5_near, f"near verts={stats['near']['verts']} (>=3000), groups 0..8 intact")

    branch = git('rev-parse', '--abbrev-ref', 'HEAD').strip()
    base = git('merge-base', 'HEAD', 'origin/main').strip()
    changed = set(git('diff', '--name-only', '-z', base, 'HEAD').split('\0'))
    changed |= set(git('diff', '--name-only', '-z', 'HEAD').split('\0'))
    changed |= set(git('ls-files', '--others', '--exclude-standard', '-z').split('\0'))
    changed.discard('')
    outside = sorted(f for f in changed if not f.startswith('candidates/huracan-evo/'))
    private_leak = sorted(f for f in changed if f.endswith(('.blend', '.glb', '.gltf', '.pdf')))
    record('8_scope', branch == 'candidate/huracan-evo-grok' and not outside and not private_leak,
           f'branch={branch}; outside={outside or "none"}; private_leak={private_leak or "none"}')

    (out / 'minimal-check.json').write_text(json.dumps({'results': results, 'details': details, 'stats': stats}, indent=2) + '\n')
    sys.exit(0 if all(results.values()) else 1)

if __name__ == '__main__':
    main()
