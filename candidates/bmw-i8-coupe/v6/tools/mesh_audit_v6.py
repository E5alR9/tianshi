#!/usr/bin/env python3
"""Mesh audit for BMW i8 v6: non-manifold edges, open boundaries, overlapping faces, flipped normals.

Run inside Blender:
  blender -b --disable-autoexec --factory-startup file.blend --python mesh_audit_v6.py -- out.json

Counts are per mesh object, after welding vertices closer than 0.1 mm within that object.
- non_manifold_edges: edges shared by more than 2 faces
- open_boundary_edges: edges shared by exactly 1 face (panel borders are included)
- overlapping_faces: pairs of faces in the same object whose vertex sets coincide after welding,
  plus coplanar triangle pairs whose interiors overlap by more than 1 mm^2 and are not merely adjacent
- flipped_normals: manifold edges whose two faces wind the same direction (inconsistent orientation)
"""
import json, sys
from collections import defaultdict
import bpy
import bmesh
from mathutils import Vector

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
out = args[0] if args else '/tmp/mesh_audit_v6.json'
# Optional second argument: a .glb to import. Without it, audit the already opened .blend.
if len(args) > 1 and args[1].lower().endswith('.glb'):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=args[1])

def tri_overlap_area(a, b):
    # Separating-axis overlap test in the shared plane is expensive; use sampled containment
    # of centroids plus edge intersection as a conservative detector.
    return None


def intersection_area(subject, clip):
    def orient(poly):
        a = 0.0
        for i in range(len(poly)):
            x1, y1 = poly[i].x, poly[i].y
            x2, y2 = poly[(i + 1) % len(poly)].x, poly[(i + 1) % len(poly)].y
            a += x1 * y2 - x2 * y1
        return a
    def inside(p, a, b, ccw):
        cross = (b.x - a.x) * (p.y - a.y) - (b.y - a.y) * (p.x - a.x)
        return cross >= -1e-12 if ccw else cross <= 1e-12
    def intersect(p1, p2, a, b):
        dx, dy = p2.x - p1.x, p2.y - p1.y
        ex, ey = b.x - a.x, b.y - a.y
        den = dx * ey - dy * ex
        if abs(den) < 1e-16:
            return p2
        t = ((a.x - p1.x) * ey - (a.y - p1.y) * ex) / den
        return Vector((p1.x + t * dx, p1.y + t * dy, 0.0))
    out = list(subject)
    ccw = orient(clip) >= 0
    for i in range(len(clip)):
        if not out:
            return 0.0
        a = clip[i]
        b = clip[(i + 1) % len(clip)]
        inp = out
        out = []
        prev = inp[-1]
        for cur in inp:
            cin = inside(cur, a, b, ccw)
            pin = inside(prev, a, b, ccw)
            if cin:
                if not pin:
                    out.append(intersect(prev, cur, a, b))
                out.append(cur)
            elif pin:
                out.append(intersect(prev, cur, a, b))
            prev = cur
    if len(out) < 3:
        return 0.0
    return abs(orient(out)) * 0.5

def point_in_tri(p, t, eps=1e-8):
    a, b, c = t
    v0, v1, v2 = c - a, b - a, p - a
    dot00 = v0.dot(v0); dot01 = v0.dot(v1); dot02 = v0.dot(v2)
    dot11 = v1.dot(v1); dot12 = v1.dot(v2)
    den = dot00 * dot11 - dot01 * dot01
    if abs(den) < 1e-18:
        return False
    u = (dot11 * dot02 - dot01 * dot12) / den
    v = (dot00 * dot12 - dot01 * dot02) / den
    return u >= -eps and v >= -eps and (u + v) <= 1.0 + eps

def seg_intersect(p1, p2, p3, p4):
    def cross(o, a, b):
        return (a.x - o.x) * (b.y - o.y) - (a.y - o.y) * (b.x - o.x)
    d1 = cross(p3, p4, p1); d2 = cross(p3, p4, p2)
    d3 = cross(p1, p2, p3); d4 = cross(p1, p2, p4)
    return ((d1 > 0 and d2 < 0) or (d1 < 0 and d2 > 0)) and ((d3 > 0 and d4 < 0) or (d3 < 0 and d4 > 0))

rows = []
tot = dict(non_manifold_edges=0, open_boundary_edges=0, overlapping_faces=0, flipped_normals=0,
           wire_edges=0, objects=0, faces=0)
for ob in sorted(bpy.data.objects, key=lambda o: o.name):
    if ob.type != 'MESH':
        continue
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.transform(ob.matrix_world)
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-4)
    bm.edges.ensure_lookup_table(); bm.faces.ensure_lookup_table()
    nonman = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    boundary = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    wire = sum(1 for e in bm.edges if len(e.link_faces) == 0)
    flipped = 0
    for e in bm.edges:
        if len(e.link_faces) != 2:
            continue
        f1, f2 = e.link_faces
        # Consistent winding: the shared edge is traversed in opposite directions.
        def dir_on(face, edge):
            vs = list(face.verts)
            for i, v in enumerate(vs):
                if v == edge.verts[0] and vs[(i + 1) % len(vs)] == edge.verts[1]:
                    return 1
                if v == edge.verts[1] and vs[(i + 1) % len(vs)] == edge.verts[0]:
                    return -1
            return 0
        if dir_on(f1, e) == dir_on(f2, e) and dir_on(f1, e) != 0:
            flipped += 1

    # Duplicate faces: same welded vertex index set.
    groups = defaultdict(list)
    for f in bm.faces:
        key = tuple(sorted(v.index for v in f.verts))
        groups[key].append(f.index)
    dup_pairs = sum(len(v) * (len(v) - 1) // 2 for v in groups.values() if len(v) > 1)

    # Coplanar overlapping triangles that are not duplicates and do not share an edge.
    bm.faces.ensure_lookup_table()
    tris = []
    for f in bm.faces:
        f.normal_update()
        vs = [v.co.copy() for v in f.verts]
        if len(vs) < 3:
            continue
        for k in range(1, len(vs) - 1):
            tris.append((f.index, vs[0], vs[k], vs[k + 1], f.normal.copy(), set(v.index for v in f.verts)))
    # spatial hash
    cell = 0.08
    buckets = defaultdict(list)
    for i, (fi, a, b, c, n, ids) in enumerate(tris):
        cx = (a.x + b.x + c.x) / 3; cy = (a.y + b.y + c.y) / 3; cz = (a.z + b.z + c.z) / 3
        buckets[(int(cx / cell), int(cy / cell), int(cz / cell))].append(i)
    overlap = 0
    seen = set()
    for key, ids in buckets.items():
        neigh = []
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    neigh.extend(buckets.get((key[0] + dx, key[1] + dy, key[2] + dz), []))
        for i in ids:
            fi, a, b, c, n, idset = tris[i]
            for j in neigh:
                if j <= i:
                    continue
                pair = (i, j)
                if pair in seen:
                    continue
                seen.add(pair)
                fj, d, e, fpt, n2, idset2 = tris[j]
                if fi == fj:
                    continue
                if idset == idset2:
                    continue
                if len(idset & idset2) >= 2:
                    continue  # adjacent
                if n.length < 1e-8 or n2.length < 1e-8:
                    continue
                if n.normalized().dot(n2.normalized()) < 0.995:  # same facing only; opposite sides of a thin solid are not overlaps
                    continue
                # coplanar?
                if abs((d - a).dot(n.normalized())) > 0.0008:
                    continue
                # project to dominant plane
                nn = n.normalized()
                ax = max(range(3), key=lambda k: abs(nn[k]))
                def proj(p):
                    q = [p.x, p.y, p.z]
                    q.pop(ax)
                    return Vector((q[0], q[1], 0.0))
                ta = [proj(a), proj(b), proj(c)]
                tb = [proj(d), proj(e), proj(fpt)]
                # Positive-area intersection only. Shared vertices and touching edges are not overlaps.
                area = intersection_area(ta, tb)
                if area > 1.0e-6:
                    overlap += 1
    overlap_total = dup_pairs + overlap
    rec = dict(object=ob.name, faces=len(bm.faces), non_manifold_edges=nonman,
               open_boundary_edges=boundary, wire_edges=wire,
               duplicate_face_pairs=dup_pairs, coplanar_overlap_pairs=overlap,
               overlapping_faces=overlap_total, flipped_normals=flipped)
    rows.append(rec)
    tot['objects'] += 1
    tot['faces'] += len(bm.faces)
    tot['non_manifold_edges'] += nonman
    tot['open_boundary_edges'] += boundary
    tot['wire_edges'] += wire
    tot['overlapping_faces'] += overlap_total
    tot['flipped_normals'] += flipped
    bm.free()

flagged = [r for r in rows if r['non_manifold_edges'] or r['overlapping_faces'] or r['flipped_normals'] or r['wire_edges']]
report = dict(totals=tot, objects_with_defects=flagged, per_object=rows)
open(out, 'w').write(json.dumps(report, indent=2, ensure_ascii=False) + '\n')
print('[mesh_audit]', json.dumps(tot, ensure_ascii=False))
print('[mesh_audit] defect objects', len(flagged))
for r in flagged:
    print(' ', json.dumps(r, ensure_ascii=False))
# boundary leaders
lead = sorted(rows, key=lambda r: -r['open_boundary_edges'])[:12]
print('[mesh_audit] largest open boundaries')
for r in lead:
    print(f"  {r['object']}: boundary={r['open_boundary_edges']} faces={r['faces']}")
