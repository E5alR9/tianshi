#!/usr/bin/env python3
"""
Standalone per-panel validator for KAIRO S6 TA v4 (per ACCEPTANCE.md 2026-12-30 20:50 + qa-gate-v2).
Validates EACH separately exported panel GLB for:
  1. Vertex envelope (float32 vertices strictly within whole-car bbox, 0 spikes)
  2. Abnormally long edges (threshold <= 0.35 m, 0 abnormal edges)
  3. Non-adjacent triangle self-intersections (exact Moller-Trumbore / tri-tri test, must be 0)
  4. Closed manifold topology via qa-gate-v2 panel_check (0.1 mm weld: boundary=0, nonmanifold=0, same_direction_twice=0, degenerate=0)
"""
import sys, json, struct, hashlib
from pathlib import Path
import numpy as np

sys.path.insert(0, '/workspace/tianshi/qa-gate-v2')
import gate as qa_gate

WHOLE_CAR_BBOX_MIN = np.array([-1.2250, -2.5209, -0.0009], dtype=np.float64)
WHOLE_CAR_BBOX_MAX = np.array([ 1.2250,  2.4573,  1.3405], dtype=np.float64)
BBOX_MARGIN = 0.005  # 5 mm tolerance for float32 GLB roundtrip
MAX_EDGE_THRESHOLD_M = 0.35


def load_glb_triangles_engine(glb_path):
    """Load all triangles from a single-panel GLB and convert Y-up GLB coords back to engine coords (X, -Z, Y)."""
    b = Path(glb_path).read_bytes()
    d, acc, _ = qa_gate.glb_parse(b)
    all_v, all_t = [], []
    voff = 0
    for mesh in d.get('meshes', []):
        for prim in mesh.get('primitives', []):
            pos_yup = np.asarray(acc(prim['attributes']['POSITION']), dtype=np.float64).reshape(-1, 3)
            # Blender export_yup=True maps engine (X, Y, Z) -> glTF (X, Z, -Y)
            pos_eng = np.column_stack([pos_yup[:, 0], -pos_yup[:, 2], pos_yup[:, 1]])
            if 'indices' in prim:
                idx = np.asarray(acc(prim['indices']), dtype=np.int64).reshape(-1, 3)
            else:
                idx = np.arange(len(pos_eng), dtype=np.int64).reshape(-1, 3)
            all_v.append(pos_eng)
            all_t.append(idx + voff)
            voff += len(pos_eng)
    V = np.vstack(all_v) if all_v else np.zeros((0, 3))
    T = np.vstack(all_t) if all_t else np.zeros((0, 3), dtype=np.int64)
    return V, T


def seg_tri_intersect(p0, p1, v0, v1, v2, eps=1e-7):
    """Test whether closed segment [p0, p1] intersects triangle (v0, v1, v2)."""
    d = p1 - p0
    e1 = v1 - v0
    e2 = v2 - v0
    h = np.cross(d, e2)
    a = float(np.dot(e1, h))
    if abs(a) < 1e-12:
        return False
    f = 1.0 / a
    s = p0 - v0
    u = f * float(np.dot(s, h))
    if u < -eps or u > 1.0 + eps:
        return False
    q = np.cross(s, e1)
    v = f * float(np.dot(d, q))
    if v < -eps or u + v > 1.0 + eps:
        return False
    t = f * float(np.dot(e2, q))
    return -eps <= t <= 1.0 + eps


def tri_tri_intersect(A, B):
    """Exact triangle-triangle intersection test for two non-adjacent triangles (3x3 arrays)."""
    # Quick AABB reject
    if (A.max(0) < B.min(0) - 1e-7).any() or (B.max(0) < A.min(0) - 1e-7).any():
        return False
    # Check edges of A against B, and edges of B against A
    for i in range(3):
        if seg_tri_intersect(A[i], A[(i + 1) % 3], B[0], B[1], B[2]):
            return True
    for i in range(3):
        if seg_tri_intersect(B[i], B[(i + 1) % 3], A[0], A[1], A[2]):
            return True
    return False


def count_non_adjacent_self_intersections(V, T, weld_mm=0.1):
    """Count pairs of triangles that share NO welded vertex yet intersect in 3D."""
    # Weld vertices at 0.1 mm so shared-edge/shared-vertex triangles across split normals count as adjacent
    q = np.rint(V * (1000.0 / weld_mm)).astype(np.int64)
    _, inv = np.unique(q, axis=0, return_inverse=True)
    WT = inv[T]
    tris = V[T]
    bmin = tris.min(axis=1) - 1e-6
    bmax = tris.max(axis=1) + 1e-6

    n = len(T)
    hits = 0
    sample = []
    # Sweep-and-prune on X for speed
    order = np.argsort(bmin[:, 0])
    bmin_s = bmin[order]
    bmax_s = bmax[order]
    for ii in range(n):
        i = int(order[ii])
        xmax_i = bmax_s[ii, 0]
        wi = WT[i]
        for jj in range(ii + 1, n):
            if bmin_s[jj, 0] > xmax_i:
                break
            j = int(order[jj])
            if bmax[i, 1] < bmin[j, 1] or bmax[j, 1] < bmin[i, 1]:
                continue
            if bmax[i, 2] < bmin[j, 2] or bmax[j, 2] < bmin[i, 2]:
                continue
            wj = WT[j]
            if (wi[0] == wj[0] or wi[0] == wj[1] or wi[0] == wj[2] or
                wi[1] == wj[0] or wi[1] == wj[1] or wi[1] == wj[2] or
                wi[2] == wj[0] or wi[2] == wj[1] or wi[2] == wj[2]):
                continue
            if tri_tri_intersect(tris[i], tris[j]):
                hits += 1
                if len(sample) < 5:
                    sample.append([i, j])
    return hits, sample


def check_panel_glb(panel_name, glb_path):
    V, T = load_glb_triangles_engine(glb_path)
    pmin, pmax = V.min(axis=0), V.max(axis=0)
    out_low = np.any(V < (WHOLE_CAR_BBOX_MIN - BBOX_MARGIN), axis=1)
    out_high = np.any(V > (WHOLE_CAR_BBOX_MAX + BBOX_MARGIN), axis=1)
    oob_verts = int(np.sum(out_low | out_high))

    e01 = np.linalg.norm(V[T[:, 1]] - V[T[:, 0]], axis=1)
    e12 = np.linalg.norm(V[T[:, 2]] - V[T[:, 1]], axis=1)
    e20 = np.linalg.norm(V[T[:, 0]] - V[T[:, 2]], axis=1)
    edges = np.concatenate([e01, e12, e20])
    max_edge_m = float(edges.max()) if len(edges) else 0.0
    p99_edge_m = float(np.percentile(edges, 99)) if len(edges) else 0.0
    abnormal_edges = int(np.sum(edges > MAX_EDGE_THRESHOLD_M))

    self_hits, self_sample = count_non_adjacent_self_intersections(V, T)

    qa_res = qa_gate.panel_check(Path(glb_path).read_bytes(), [panel_name])
    comp = qa_res.get('components', {}).get(panel_name, {})

    passed = (
        oob_verts == 0 and
        abnormal_edges == 0 and
        self_hits == 0 and
        qa_res.get('status') == 'PASS' and
        comp.get('boundary', 1) == 0 and
        comp.get('nonmanifold', 1) == 0 and
        comp.get('same_direction_twice', 1) == 0 and
        comp.get('degenerate', 1) == 0
    )
    return {
        'panel': panel_name,
        'glb_path': str(glb_path),
        'glb_sha256': hashlib.sha256(Path(glb_path).read_bytes()).hexdigest(),
        'vertices': int(len(V)),
        'triangles': int(len(T)),
        'bbox_min': [round(float(x), 4) for x in pmin],
        'bbox_max': [round(float(x), 4) for x in pmax],
        'envelope_oob_verts': oob_verts,
        'max_edge_m': round(max_edge_m, 4),
        'p99_edge_m': round(p99_edge_m, 4),
        'abnormal_long_edges': abnormal_edges,
        'max_edge_threshold_m': MAX_EDGE_THRESHOLD_M,
        'non_adjacent_self_intersections': self_hits,
        'self_intersection_sample': self_sample,
        'qa_gate_panel_check': comp,
        'qa_gate_status': qa_res.get('status'),
        'pass': passed,
    }


if __name__ == '__main__':
    panels_dir = Path(sys.argv[1])
    out_json = Path(sys.argv[2])
    names = ['Panel_Hood', 'Panel_Door_L', 'Panel_Door_R', 'Panel_Trunk', 'Panel_Front_Bumper', 'Panel_Rear_Bumper']
    results = {}
    all_pass = True
    for name in names:
        r = check_panel_glb(name, panels_dir / f'{name}.glb')
        results[name] = r
        all_pass = all_pass and r['pass']
        print(f"  {name:18s}: v={r['vertices']:4d} t={r['triangles']:4d} oob={r['envelope_oob_verts']} maxE={r['max_edge_m']:.3f}m abnE={r['abnormal_long_edges']} selfInt={r['non_adjacent_self_intersections']} bnd={r['qa_gate_panel_check'].get('boundary')} nm={r['qa_gate_panel_check'].get('nonmanifold')} -> {'PASS' if r['pass'] else 'FAIL'}")
    out_json.write_text(json.dumps({'all_pass': all_pass, 'panels': results}, ensure_ascii=False, indent=2) + '\n')
    assert all_pass, "One or more panels FAILED per-panel check!"
    print("ALL 6 PANELS PASSED INDEPENDENT PER-PANEL CHECK!")
