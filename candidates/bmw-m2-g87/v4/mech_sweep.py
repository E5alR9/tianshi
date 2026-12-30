"""Moving-part interference sweep for BMW M2 G87 (Blender BVHTree.overlap, exact triangle overlap).
Moving sets per corner:
  spin  = groups 1..4 (tyre, rim, rotor, hub) : heave + steer (front) + spin
  fixed = groups 5..8 (caliper, knuckle)      : heave + steer (front), no spin
Stationary = group 0.
Poses: front heave -75..+75 mm, rear -70..+70 mm.
Front steer: rack -0.52..+0.52, wheel angle by coach.vert Ackermann (hub.x signed).
Usage: blender -b --python mech_sweep.py -- <parts_root> <out.json> [step_mm] [spin_step_deg] [rack_step]
"""
import json, sys, math
from pathlib import Path
import numpy as np
from mathutils.bvhtree import BVHTree

args = sys.argv[sys.argv.index('--') + 1:]
root = Path(args[0]); out = Path(args[1])
STEP = float(args[2]) / 1000 if len(args) > 2 else 0.005
SPINSTEP = float(args[3]) if len(args) > 3 else 10.0
RACKSTEP = float(args[4]) if len(args) > 4 else 0.13
AX = 1.3735
WB = 2 * AX

def ack(rack, track):
    t = math.tan(rack)
    return math.atan(t / (1 - track * t / WB))

def load(lod):
    parts = json.loads((root / lod / 'parts.json').read_text())
    res = []
    for i, o in enumerate(parts):
        V = np.array(o['vertices'], float); F = np.array(o['faces'], int)
        res.append(dict(idx=i, name=o['name'], role=o['role'], group=o['group'], cat=o['category'], V=V, F=F))
    return res

def tree(V, F):
    return BVHTree.FromPolygons([tuple(v) for v in V], [tuple(int(i) for i in f) for f in F], all_triangles=True, epsilon=0.0)

def xform(V, hub, heave, yaw, spin):
    P = V.copy()
    if spin:
        c, s = math.cos(spin), math.sin(spin)
        y = P[:, 1] - hub[1]; z = P[:, 2] - hub[2]
        P[:, 1] = hub[1] + c * y + s * z
        P[:, 2] = hub[2] - s * y + c * z
    if yaw:
        c, s = math.cos(yaw), math.sin(yaw)
        x = P[:, 0] - hub[0]; y = P[:, 1] - hub[1]
        P[:, 0] = hub[0] + c * x + s * y
        P[:, 1] = hub[1] - s * x + c * y
    P[:, 2] += heave
    return P

CORNERS = {1: 'FR', 2: 'FL', 3: 'RR', 4: 'RL'}  # +X = driver's left
report = {}
for lod in ('near', 'far'):
    P = load(lod)
    stat = [p for p in P if p['group'] == 0]
    for p in stat:
        p['tree'] = tree(p['V'], p['F'])
        p['lo'] = p['V'].min(0); p['hi'] = p['V'].max(0)
    lodres = {}
    for g in (1, 2, 3, 4):
        spin_parts = [p for p in P if p['group'] == g]
        fix_parts = [p for p in P if p['group'] == g + 4]
        ty = [p for p in spin_parts if p['name'].endswith('tyre')][0]['V']
        hub = np.array([(ty[:, 0].min() + ty[:, 0].max()) / 2, (ty[:, 1].min() + ty[:, 1].max()) / 2, (ty[:, 2].min() + ty[:, 2].max()) / 2])
        front = g <= 2
        lim = 0.075 if front else 0.070
        heaves = np.arange(-lim, lim + 1e-9, STEP)
        racks = np.arange(-0.52, 0.5201, RACKSTEP) if front else [0.0]
        spins = np.arange(0, 360, SPINSTEP)
        cand = [p for p in stat if p['hi'][1] > hub[1] - 0.8 and p['lo'][1] < hub[1] + 0.8 and p['hi'][0] > hub[0] - 0.6 and p['lo'][0] < hub[0] + 0.6]
        rec = dict(hub=[round(float(v), 4) for v in hub], poses=0, hits={})
        def note(kind, mover, target, heave, rack, yaw, spin, n):
            k = f'{kind} | {mover} -> {target}'
            h = rec['hits'].setdefault(k, dict(poses=0, maxPairs=0, example=None, heaveMinMm=1e9, heaveMaxMm=-1e9))
            h['poses'] += 1; h['maxPairs'] = max(h['maxPairs'], n)
            h['heaveMinMm'] = min(h['heaveMinMm'], round(float(heave) * 1000, 1))
            h['heaveMaxMm'] = max(h['heaveMaxMm'], round(float(heave) * 1000, 1))
            if h['example'] is None:
                h['example'] = dict(heaveMm=round(float(heave) * 1000, 1), rack=round(float(rack), 3), wheelDeg=round(math.degrees(yaw), 2), spinDeg=round(math.degrees(spin), 1))
        for rack in racks:
            yaw = ack(rack, hub[0]) if front else 0.0
            for hv in heaves:
                rec['poses'] += 1
                moved_fix = []
                for p in fix_parts:
                    V = xform(p['V'], hub, hv, yaw, 0)
                    moved_fix.append((p, V, tree(V, p['F']), V.min(0), V.max(0)))
                for p, V, tr, lo, hi in moved_fix:
                    for q in cand:
                        if np.any(q['hi'] < lo) or np.any(q['lo'] > hi):
                            continue
                        n = len(tr.overlap(q['tree']))
                        if n:
                            note('fixed', p['name'] + f" (r{p['role']})", q['name'] + f" (r{q['role']},{q['cat']})", hv, rack, yaw, 0, n)
                for sd in spins:
                    sp = math.radians(sd)
                    for p in spin_parts:
                        V = xform(p['V'], hub, hv, yaw, sp)
                        tr = tree(V, p['F']); lo = V.min(0); hi = V.max(0)
                        for q in cand:
                            if np.any(q['hi'] < lo) or np.any(q['lo'] > hi):
                                continue
                            n = len(tr.overlap(q['tree']))
                            if n:
                                note('spin', p['name'] + f" (r{p['role']})", q['name'] + f" (r{q['role']},{q['cat']})", hv, rack, yaw, sp, n)
                        for q, Q, qt, qlo, qhi in moved_fix:
                            if np.any(qhi < lo) or np.any(qlo > hi):
                                continue
                            n = len(tr.overlap(qt))
                            if n:
                                note('spin-vs-fixed', p['name'] + f" (r{p['role']})", q['name'] + f" (r{q['role']})", hv, rack, yaw, sp, n)
        lodres[CORNERS[g]] = rec
        print(lod, CORNERS[g], 'hub', rec['hub'], 'poses', rec['poses'], 'hit pairs', len(rec['hits']), flush=True)
        for k, v in sorted(rec['hits'].items()):
            print('   ', k, v, flush=True)
    report[lod] = lodres
out.write_text(json.dumps(report, indent=1))
