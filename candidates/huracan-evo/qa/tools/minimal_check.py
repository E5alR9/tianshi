#!/usr/bin/env python3
"""Minimal milestone check for the corrected Huracan EVO meshes. No sweeps, no rendering."""
import argparse, base64, hashlib, json, re, struct, subprocess, sys
from pathlib import Path
import numpy as np
sys.dont_write_bytecode = True
QA = Path(__file__).resolve().parent.parent
REPO = QA.parent.parent.parent
sys.path.insert(0, str(QA / 'tools'))
sys.path.insert(0, str(QA.parent / 'mesh'))
from format_qa import parse, check
import fix_hub_normals as fix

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

def export_glb(path, dst):
    """Export by group and role to GLB (glTF Y-up), then reopen and verify it."""
    M = parse(path)
    I = M['idx'].reshape(-1, 3)
    buf = bytearray()
    views, accs, meshes, nodes = [], [], [], []
    def add(arr, kind, target, ctype, minmax=False):
        while len(buf) % 4:
            buf.append(0)
        data = arr.tobytes()
        views.append(dict(buffer=0, byteOffset=len(buf), byteLength=len(data), target=target))
        buf.extend(data)
        a = dict(bufferView=len(views)-1, componentType=ctype, count=int(len(arr)), type=kind)
        if minmax:
            a['min'] = arr.min(0).tolist(); a['max'] = arr.max(0).tolist()
        accs.append(a)
        return len(accs)-1
    conv = lambda v: np.stack([v[:, 0], v[:, 2], -v[:, 1]], axis=1).astype('<f4')
    tg, tm = M['g'][I[:, 0]], M['m'][I[:, 0]]
    names = ['body', 'wheel_FL', 'wheel_FR', 'wheel_RL', 'wheel_RR', 'caliper_FL', 'caliper_FR', 'caliper_RL', 'caliper_RR']
    total = 0
    for g in sorted(set(tg.tolist())):
        prims = []
        for m in sorted(set(tm[tg == g].tolist())):
            tris = I[(tg == g) & (tm == m)]
            used, inv = np.unique(tris, return_inverse=True)
            pos = add(conv(M['p'][used]), 'VEC3', 34962, 5126, True)
            nor = add(conv(M['nrm'][used]), 'VEC3', 34962, 5126)
            ind = add(inv.reshape(-1).astype('<u4'), 'SCALAR', 34963, 5125)
            prims.append(dict(attributes=dict(POSITION=pos, NORMAL=nor), indices=ind, extras=dict(group=int(g), role=int(m))))
            total += len(tris)
        meshes.append(dict(name=names[g] if g < len(names) else f'group_{g}', primitives=prims))
        nodes.append(dict(name=meshes[-1]['name'], mesh=len(meshes)-1))
    js = json.dumps(dict(asset=dict(version='2.0', generator='huracan minimal check'), scene=0,
                         scenes=[dict(nodes=list(range(len(nodes))))], nodes=nodes, meshes=meshes,
                         buffers=[dict(byteLength=len(buf))], bufferViews=views, accessors=accs),
                    separators=(',', ':')).encode()
    js += b' ' * ((4 - len(js) % 4) % 4)
    buf += b'\0' * ((4 - len(buf) % 4) % 4)
    glb = struct.pack('<III', 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(buf))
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
    results = {}
    def record(name, ok, detail):
        results[name] = bool(ok)
        print(f"{'PASS' if ok else 'FAIL'} {name}: {detail}")
    engine = (REPO / 'engine.js').read_text()
    m = re.search(r'const replace=new Set\(id<20&&id!==16\?\[([0-9,]+)\]:\[([0-9,]+)\]\)', engine)
    if not m:
        raise RuntimeError('cannot read custom rim replacement list')
    replace = set(int(x) for x in m.group(1).split(','))
    rot = rotor_keys()
    frag = (REPO / 'coach.frag').read_text()

    opened = fmt_ok = role_ok = True
    report = json.loads((QA.parent / 'mesh' / 'fix-report.json').read_text())
    for lod, name in (('near', 'car13-near.bin'), ('far', 'far13-far.bin')):
        path = QA.parent / 'mesh' / name
        try:
            C = parse(path); B = parse(QA / 'meshes' / name)
            glb = export_glb(path, out / f'{lod}.glb')
            # Also verify that the checker can serialise and reopen the same engine binary.
            n, c, raw, idx, _ = fix.load(path.read_bytes())
            exported = path.read_bytes()[:20] + raw.tobytes() + path.read_bytes()[20 + n*12:]
            (out / f'roundtrip-{name}').write_bytes(exported)
            same = (out / f'roundtrip-{name}').read_bytes() == path.read_bytes()
            opened &= bool(glb and same)
            print(f'{lod}: opened {path.name}; GLB export {"ok" if glb else "failed"}; binary round-trip {"same" if same else "DIFF"}')
        except Exception as e:
            opened = fmt_ok = role_ok = False
            print(f'{lod}: ERROR {e}')
            continue

        q = check(path); b = check(QA / 'meshes' / name)
        I = C['idx'].reshape(-1, 3)
        idx_same = C['b'][20+C['n']*12:] == B['b'][20+B['n']*12:]
        bbox_delta = float(max(np.abs(C['p'].min(0)-B['p'].min(0)).max(), np.abs(C['p'].max(0)-B['p'].max(0)).max()))
        plates_same = sorted(bytes(x) for x in C['raw'][C['m'] == 28]) == sorted(bytes(x) for x in B['raw'][B['m'] == 28])
        problems = []
        if not np.allclose(C['ax'], B['ax']) or abs(C['ax'][0]-1.31) > 1e-5 or abs(C['ax'][1]-1.31) > 1e-5 or abs(C['ax'][2]-.34) > 1e-5:
            problems.append('header')
        if q['groups'] != list(range(9)): problems.append('groups')
        if q['plate28'] != {'vertices': 8, 'triangles': 4} or not plates_same: problems.append('plate')
        if bbox_delta > 0: problems.append('bbox changed')
        if q['zeroNormals'] or q['degenerateTris'] or q['badIndices']: problems.append('normals/degenerate/index')
        if lod == 'far' and (C['wide'] or C['n'] > 65535): problems.append('far index type')
        if lod == 'near' and C['n'] > 65535 and not C['wide']: problems.append('near index type')
        if (C['n'], C['c']) != (B['n'], B['c']) or not idx_same: problems.append('topology changed')
        if hashlib.sha256(path.read_bytes()).hexdigest() != report['meshes'][lod]['sha256']: problems.append('fix-report hash')
        fmt_ok &= not problems
        print(f"{lod}: verts {C['n']} unique {q['uniqueVertexRecords']} tris {C['c']//3} {q['indexType']} ax {q['headerAx']} "
              f"groups {q['groups']} plate {q['plate28']} bbox change {bbox_delta:g} m; "
              f"zero-normal {q['zeroNormals']} degenerate {q['degenerateTris']} bad-index {q['badIndices']}; problems {problems or 'none'}")

        caps = (B['m'] == 12) & np.isin(B['g'], [1, 2, 3, 4])
        rotating = int(((C['m'] == 12) & np.isin(C['g'], [1, 2, 3, 4])).sum())
        cal_same = np.array_equal(C['raw'][np.isin(B['g'], [5, 6, 7, 8])], B['raw'][np.isin(B['g'], [5, 6, 7, 8])])
        cal_count = int(((C['m'] == 12) & np.isin(C['g'], [5, 6, 7, 8])).sum())
        newroles = sorted(set(C['m'][caps].tolist()))
        main = {}
        for g in (1, 2, 3, 4):
            counts = {}
            for t in B['idx'].reshape(-1, 3)[B['g'][B['idx'].reshape(-1, 3)[:, 0]] == g]:
                v = int(t[0]); role = int(B['m'][v])
                if role in (6, 7, 4):  # rim material roles; 4 is carbon trim
                    if role == 7 and bytes(B['raw'][v]) in rot:
                        continue
                    counts[role] = counts.get(role, 0) + 1
            main[f'g{g}'] = max(counts, key=counts.get) if counts else None
        existing = all(f'm=={r}.' in frag for r in newroles)
        ok = (rotating == 0 and cal_same and cal_count > 0 and newroles == [7]
              and all(r in replace and r not in (9, 12, 13) for r in newroles)
              and existing and set(main.values()) == set(newroles))
        role_ok &= bool(ok)
        print(f'{lod}: rotating role12 {rotating}; caliper role12 {cal_count} vertices unchanged={cal_same}; '
              f'caps now {newroles}; main rim role per wheel (triangles) {main}; custom-rim replacement {sorted(replace)}')

    record('1_rebuild_open_export', opened, 'opened delivered files and exported GLB')
    record('2_format', fmt_ok, 'format of candidates/huracan-evo/mesh')
    record('role12', role_ok, 'rotating caps use main rim role; calipers unchanged')

    branch = git('rev-parse', '--abbrev-ref', 'HEAD').strip()
    base = git('merge-base', 'HEAD', 'origin/main').strip()
    changed = set(git('diff', '--name-only', '-z', base, 'HEAD').split('\0'))
    changed |= set(git('diff', '--name-only', '-z', 'HEAD').split('\0'))
    changed |= set(git('ls-files', '--others', '--exclude-standard', '-z').split('\0'))
    changed.discard('')
    outside = sorted(f for f in changed if not f.startswith('candidates/huracan-evo/'))
    record('8_scope', branch == 'candidate/huracan-evo-grok' and not outside,
           f'branch {branch}; {len(changed)} changed files; outside candidates/huracan-evo/: {outside or "none"}')
    (out / 'minimal-check.json').write_text(json.dumps(results, indent=1) + '\n')
    sys.exit(0 if all(results.values()) else 1)

if __name__ == '__main__':
    main()
