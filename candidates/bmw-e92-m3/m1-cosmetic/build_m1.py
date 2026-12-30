#!/usr/bin/env python3
"""Re-runnable Blender CLI build for E92 M3 Cosmetic Milestone 1.

Reads the private handoff near/far .blend files and writes synced
.blend, .glb, .bin, and -components.json into the local-only output folder.
"""
import argparse, json, math, struct, sys
from pathlib import Path
import bpy, bmesh
from mathutils import Vector

FRONT_Y = -1.3805
REAR_Y = 1.3805
FRONT_R = 0.3266
REAR_R = 0.3346

def get_mat(role, fallback_name=None):
    role_names = {
        3: "black trim",
        5: "rubber seals",
        6: "polished chrome",
        7: "forged alloy",
        11: "cast brake caliper",
        22: "leather",
        28: "plate",
    }
    name = fallback_name or role_names.get(role)
    if name and name in bpy.data.materials:
        return bpy.data.materials[name]
    for o in bpy.data.objects:
        if o.type == "MESH" and o.get("role") == role and o.data.materials:
            return o.data.materials[0]
    m = bpy.data.materials.new(name or f"role_{role}")
    m.use_nodes = True
    return m

def make_mesh(name, verts, faces, role, group, smooth=True, mat=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    me.update()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    o.data.materials.append(mat or get_mat(role))
    o["role"] = int(role)
    o["group"] = int(group)
    for p in me.polygons:
        p.use_smooth = smooth
    return o

def remove_obj(o):
    me = o.data
    bpy.data.objects.remove(o, do_unlink=True)
    if me and me.users == 0:
        bpy.data.meshes.remove(me)

def fix_lr_names():
    """Rename body side panels and wheel/caliper components to match +X = driver's left."""
    # Exact side-prefix mapping by group for wheels & calipers (groups unchanged).
    g_prefix = {1: "RF", 2: "LF", 3: "RR", 4: "LR", 5: "RF", 6: "LF", 7: "RR", 8: "LR"}
    body_renames = {
        "front fender-1": "RF front fender",
        "front fender1": "LF front fender",
        "rear quarter-1": "RR rear quarter",
        "rear quarter1": "LR rear quarter",
        "long door-1": "R door",
        "long door1": "L door",
        "rocker-1": "R rocker",
        "rocker1": "L rocker",
        "door glass-1": "R door glass",
        "door glass1": "L door glass",
        "quarter glass-1": "R quarter glass",
        "quarter glass1": "L quarter glass",
        "A pillar-1": "R A pillar",
        "A pillar1": "L A pillar",
        "B pillar-1": "R B pillar",
        "B pillar1": "L B pillar",
        "C pillar-1": "R C pillar",
        "C pillar1": "L C pillar",
        "rolled arch lip": "RF rolled arch lip",
        "rolled arch lip.001": "RR rolled arch lip",
        "rolled arch lip.002": "LF rolled arch lip",
        "rolled arch lip.003": "LR rolled arch lip",
    }
    for o in list(bpy.data.objects):
        if o.type != "MESH":
            continue
        if o.name in body_renames:
            o.name = body_renames[o.name]
            continue
        g = int(o.get("group", 0))
        if g in g_prefix:
            pref = g_prefix[g]
            base = o.name.split(".")[0]
            if base.startswith("tyre carcass"):
                o.name = f"{pref} tyre carcass G{g}"
            elif not o.name.startswith(pref + " "):
                o.name = f"{pref} {o.name}"

def move_steering_to_plus_x():
    """Move steering wheel to +X (+370 mm, LHD driver side in engine coords) and add column/binnacle."""
    dx = 0.740  # -0.370 -> +0.370 m
    dy = 0.280  # -0.360 -> -0.080 m (clear of dash rear face at -0.160 m)
    moved = 0
    for o in list(bpy.data.objects):
        if o.type != "MESH":
            continue
        if o.name.startswith("steering rim") or o.name.startswith("steering spoke"):
            o.location.x += dx
            o.location.y += dy
            moved += 1
    assert moved == 4, f"Expected 4 steering objects, found {moved}"

    # Steering hub (gloss black, role 3) & column shaft into dash
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=20,
        radius1=0.056, radius2=0.048, depth=0.036
    )
    rot_x = Vector((1, 0, 0))
    from mathutils import Matrix
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi / 2, 3, "X"))
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0.370, -0.085, 0.910))
    me = bpy.data.meshes.new("steering hub")
    bm.to_mesh(me); bm.free(); me.update()
    o = bpy.data.objects.new("steering hub", me)
    bpy.context.collection.objects.link(o)
    o.data.materials.append(get_mat(3))
    o["role"] = 3; o["group"] = 0
    for p in me.polygons: p.use_smooth = True

    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=16,
        radius1=0.036, radius2=0.042, depth=0.140
    )
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi / 2 + 0.22, 3, "X"))
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0.370, -0.165, 0.896))
    me = bpy.data.meshes.new("steering column")
    bm.to_mesh(me); bm.free(); me.update()
    o = bpy.data.objects.new("steering column", me)
    bpy.context.collection.objects.link(o)
    o.data.materials.append(get_mat(3))
    o["role"] = 3; o["group"] = 0
    for p in me.polygons: p.use_smooth = True

    # Driver instrument binnacle hood on +X side of dash (role 22 leather)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(0.34, 0.22, 0.08), verts=bm.verts)
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=0.025, segments=2, affect="EDGES", clamp_overlap=True)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0.370, -0.310, 0.975))
    me = bpy.data.meshes.new("LHD instrument binnacle")
    bm.to_mesh(me); bm.free(); me.update()
    o = bpy.data.objects.new("LHD instrument binnacle", me)
    bpy.context.collection.objects.link(o)
    o.data.materials.append(get_mat(22))
    o["role"] = 22; o["group"] = 0
    for p in me.polygons: p.use_smooth = True

def build_curved_caliper(name_prefix, center, sign, group, a_start_deg, a_end_deg, segs):
    """Build E92 M3 factory gloss-black floating caliper (role 3) + cast-grey carrier (role 11)."""
    cx, cy, cz = center
    # U-shaped cross-section in (u, r), where u = sign * (x - cx) (positive = outboard):
    # Inner cheek: r=0.145..0.184, u=-0.044..-0.020
    # Radial bridge: r=0.184..0.206, u=-0.044..+0.035 (well inside 0.216 barrel)
    # Outer cheek: r=0.148..0.184, u=+0.020..+0.035
    # Closed 2D polygon (CCW in u,r):
    profile = [
        (-0.044, 0.145),
        (-0.020, 0.145),
        (-0.020, 0.184),
        ( 0.020, 0.184),
        ( 0.020, 0.148),
        ( 0.035, 0.148),
        ( 0.035, 0.194),
        ( 0.026, 0.206),
        (-0.036, 0.206),
        (-0.044, 0.196),
    ]
    n_p = len(profile)
    verts = []
    faces = []
    for k in range(segs + 1):
        t = k / segs
        ang = math.radians(a_start_deg + (a_end_deg - a_start_deg) * t)
        # Slight end taper for floating-caliper look
        r_taper = -0.004 * (2.0 * t - 1.0) ** 4
        ca, sa = math.cos(ang), math.sin(ang)
        for u, r in profile:
            rr = r + (r_taper if r > 0.185 else 0.0)
            verts.append((cx + sign * u, cy + rr * ca, cz + rr * sa))
    for k in range(segs):
        b0 = k * n_p
        b1 = (k + 1) * n_p
        for j in range(n_p):
            j1 = (j + 1) % n_p
            faces.append((b0 + j, b0 + j1, b1 + j1, b1 + j))
    # End caps (triangulated fan / polygon)
    faces.append(tuple(range(n_p - 1, -1, -1)))
    last = segs * n_p
    faces.append(tuple(last + j for j in range(n_p)))
    make_mesh(f"{name_prefix} brake caliper", verts, faces, role=3, group=group, smooth=False)

    # Outer carrier bracket / retaining clip accent (role 11, cast metallic grey)
    c_prof = [
        (0.034, 0.156),
        (0.039, 0.156),
        (0.039, 0.186),
        (0.034, 0.186),
    ]
    cn = len(c_prof)
    c_verts, c_faces = [], []
    c_segs = max(4, segs // 2)
    a0 = a_start_deg + 10.0
    a1 = a_end_deg - 10.0
    for k in range(c_segs + 1):
        ang = math.radians(a0 + (a1 - a0) * (k / c_segs))
        ca, sa = math.cos(ang), math.sin(ang)
        for u, r in c_prof:
            c_verts.append((cx + sign * u, cy + r * ca, cz + r * sa))
    for k in range(c_segs):
        b0, b1 = k * cn, (k + 1) * cn
        for j in range(cn):
            j1 = (j + 1) % cn
            c_faces.append((b0 + j, b0 + j1, b1 + j1, b1 + j))
    c_faces.append((3, 2, 1, 0))
    last = c_segs * cn
    c_faces.append((last, last + 1, last + 2, last + 3))
    make_mesh(f"{name_prefix} caliper carrier", c_verts, c_faces, role=11, group=group, smooth=False)

def replace_calipers(lod):
    for o in list(bpy.data.objects):
        if o.type == "MESH" and int(o.get("group", 0)) in (5, 6, 7, 8):
            remove_obj(o)
    segs = 12 if lod == "near" else 6
    # Match BMW UK Presskit P0039864.JPG:
    # Front calipers on rear side of front rotor (+Y side, centered near +8 deg)
    # Rear calipers on front side of rear rotor (-Y side, centered near 172 deg)
    specs = [
        ("RF", (-0.7690, FRONT_Y, FRONT_R), -1, 5, -22.0, 38.0),
        ("LF", ( 0.7690, FRONT_Y, FRONT_R),  1, 6, -22.0, 38.0),
        ("RR", (-0.7695, REAR_Y,  REAR_R),  -1, 7, 142.0, 202.0),
        ("LR", ( 0.7695, REAR_Y,  REAR_R),   1, 8, 142.0, 202.0),
    ]
    for pref, c, s, g, a0, a1 in specs:
        build_curved_caliper(pref, c, s, g, a0, a1, segs)

def mirror_plus_x_barrels():
    """Replace +X alloy barrels (groups 2 & 4) with exact X-mirrors of -X barrels (groups 1 & 3)."""
    by_group = {}
    for o in bpy.data.objects:
        if o.type == "MESH" and "alloy barrel" in o.name:
            by_group[int(o.get("group", 0))] = o
    for src_g, dst_g, dst_name in [(1, 2, "LF alloy barrel"), (3, 4, "LR alloy barrel")]:
        src = by_group[src_g]
        dst = by_group[dst_g]
        remove_obj(dst)
        verts = [(-v.co.x, v.co.y, v.co.z) for v in src.data.vertices]
        faces = [tuple(reversed(p.vertices)) for p in src.data.polygons]
        make_mesh(dst_name, verts, faces, role=7, group=dst_g, smooth=True, mat=src.data.materials[0])

def rebuild_rear_floor_and_liners(lod):
    """Trim rear corners of fixed floor to remove wheel overlap and add cosmetic wheel arch liners."""
    for o in list(bpy.data.objects):
        if o.type == "MESH" and o.name == "fixed floor":
            remove_obj(o)

    # Closed extruded floor polygon in XY with symmetric rear cutouts:
    # Full width |X|<=0.710 for Y=-0.905..1.000, taper 1.000..1.025 to |X|=0.605, narrowed 1.025..1.145
    poly = [
        (-0.710, -0.905),
        ( 0.710, -0.905),
        ( 0.710,  1.000),
        ( 0.605,  1.025),
        ( 0.605,  1.145),
        (-0.605,  1.145),
        (-0.605,  1.025),
        (-0.710,  1.000),
    ]
    z0, z1 = 0.2425, 0.3275
    n = len(poly)
    verts = [(x, y, z0) for x, y in poly] + [(x, y, z1) for x, y in poly]
    faces = [
        tuple(range(n - 1, -1, -1)),
        tuple(n + i for i in range(n)),
    ]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    make_mesh("fixed floor", verts, faces, role=3, group=0, smooth=False)

    # Cosmetic wheel arch liners (role 5 rubber, group 0), strictly tucked inside existing outer arches.
    segs = 32 if lod == "near" else 16
    # Rear liners: cy=REAR_Y, cz=0.340, inner wall |X|=0.615, dome R=0.408 (|X|=0.615..0.775) tapering to R=0.400 at |X|=0.794
    # Front liners: cy=FRONT_Y, cz=0.340, inner wall |X|=0.560, dome R=0.395 (|X|=0.560..0.770) tapering to R=0.390 at |X|=0.790
    liner_specs = [
        ("RR wheel arch liner", -1, REAR_Y,  0.340, 0.615, 0.775, 0.794, 0.408, 0.400, 0.245),
        ("LR wheel arch liner",  1, REAR_Y,  0.340, 0.615, 0.775, 0.794, 0.408, 0.400, 0.245),
        ("RF wheel arch liner", -1, FRONT_Y, 0.340, 0.560, 0.770, 0.790, 0.395, 0.390, 0.245),
        ("LF wheel arch liner",  1, FRONT_Y, 0.340, 0.560, 0.770, 0.790, 0.395, 0.390, 0.245),
    ]
    for name, s, cy, cz, x_in, x_mid, x_out, r_main, r_out, z_bot in liner_specs:
        # 3 cross-section rings along X (inboard wall edge, mid dome, outboard lip backing)
        # plus inboard vertical wall cap closing the wheelhouse.
        t_thick = 0.003
        # Inner (wheel-facing) surface + outer (backing) surface for closed thin shell
        rings_x = [x_in, x_mid, x_out]
        rings_r = [r_main, r_main, r_out]
        verts = []
        faces = []
        # Angles from -12 deg to +192 deg (clamped at z >= z_bot)
        pts_ang = []
        for k in range(segs + 1):
            a = math.radians(-10.0 + 200.0 * (k / segs))
            pts_ang.append((math.cos(a), math.sin(a)))
        n_a = len(pts_ang)
        # Build inner skin (3 rings * n_a) and outer skin (3 rings * n_a)
        for skin in (0, 1):
            for rx, rr in zip(rings_x, rings_r):
                r_eff = rr + (t_thick if skin == 1 else 0.0)
                x_eff = rx - (t_thick if skin == 1 and rx == x_in else 0.0)
                for ca, sa in pts_ang:
                    y = cy + r_eff * ca
                    z = max(z_bot, cz + r_eff * sa)
                    verts.append((s * x_eff, y, z))
        # Quads on inner skin and outer skin
        for skin in (0, 1):
            off = skin * 3 * n_a
            for ri in range(2):
                for k in range(n_a - 1):
                    a = off + ri * n_a + k
                    b = off + ri * n_a + k + 1
                    c = off + (ri + 1) * n_a + k + 1
                    d = off + (ri + 1) * n_a + k
                    faces.append((a, b, c, d) if skin == 0 else (a, d, c, b))
        # Stitch outer edge (ri=2) and ends (k=0, k=n_a-1)
        o0 = 0
        o1 = 3 * n_a
        for k in range(n_a - 1):
            a, b = o0 + 2 * n_a + k, o0 + 2 * n_a + k + 1
            c, d = o1 + 2 * n_a + k + 1, o1 + 2 * n_a + k
            faces.append((a, b, c, d))
        for ri in range(2):
            for k in (0, n_a - 1):
                a, b = o0 + ri * n_a + k, o0 + (ri + 1) * n_a + k
                c, d = o1 + (ri + 1) * n_a + k, o1 + ri * n_a + k
                faces.append((a, b, c, d))
        # Inboard vertical closing wall (fan from center on x_in & x_in - t_thick)
        c0 = len(verts); verts.append((s * x_in, cy, z_bot))
        c1 = len(verts); verts.append((s * (x_in - t_thick), cy, z_bot))
        for k in range(n_a - 1):
            faces.append((c0, o0 + k, o0 + k + 1))
            faces.append((c1, o1 + k + 1, o1 + k))
        faces.append((c0, o0 + n_a - 1, o1 + n_a - 1, c1))
        faces.append((c1, o1, o0, c0))
        make_mesh(name, verts, faces, role=5, group=0, smooth=True)

def replace_plates_role28():
    """Replace front & rear role-25 plates with clean 4-vert, 2-tri role-28 quads (8v/4t total)."""
    for o in list(bpy.data.objects):
        if o.type == "MESH" and (o.name in ("front plate", "rear plate") or int(o.get("role", 0)) == 25):
            remove_obj(o)

    specs = [
        ("front plate", -0.150, 0.150, -2.241, 0.549, 0.651, True),
        ("rear plate",  -0.150, 0.150,  2.461, 0.629, 0.731, False),
    ]
    for name, x0, x1, y, z0, z1, front in specs:
        verts = [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)]
        faces = [(0, 1, 2), (0, 2, 3)] if front else [(2, 1, 0), (3, 2, 0)]
        me = bpy.data.meshes.new(name)
        me.from_pydata(verts, [], faces)
        uv_layer = me.uv_layers.new(name="UVMap")
        uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)] if front else [(1.0, 0.0), (0.0, 0.0), (0.0, 1.0), (1.0, 1.0)]
        for poly in me.polygons:
            poly.use_smooth = False
            for li in poly.loop_indices:
                vi = me.loops[li].vertex_index
                uv_layer.data[li].uv = uvs[vi]
        me.update()
        o = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(o)
        o.data.materials.append(get_mat(28, "plate"))
        o["role"] = 28
        o["group"] = 0

def clean_degenerate_in_scene():
    """Bake & strip zero-area triangles on any mesh object that evaluates with degenerate triangles."""
    deps = bpy.context.evaluated_depsgraph_get()
    cleaned = []
    for o in list(bpy.data.objects):
        if o.type != "MESH" or int(o.get("role", 0)) == 28:
            continue
        eo = o.evaluated_get(deps)
        me = eo.to_mesh()
        me.calc_loop_triangles()
        deg = 0
        for t in me.loop_triangles:
            p0 = me.vertices[t.vertices[0]].co
            p1 = me.vertices[t.vertices[1]].co
            p2 = me.vertices[t.vertices[2]].co
            if (p1 - p0).cross(p2 - p0).length < 1e-8:
                deg += 1
        if deg > 0:
            # Rebuild clean triangle mesh without degenerate faces and drop modifiers
            keep_tris = []
            used = set()
            for t in me.loop_triangles:
                vi = tuple(t.vertices)
                if len(set(vi)) < 3:
                    continue
                p0, p1, p2 = (me.vertices[i].co for i in vi)
                # Also check 0.1 mm quantized degeneracy so packed .bin has 0 degenerate tris
                q = [tuple(round(c * 10000) for c in (o.matrix_world @ p)) for p in (p0, p1, p2)]
                u = (q[1][0]-q[0][0], q[1][1]-q[0][1], q[1][2]-q[0][2])
                v = (q[2][0]-q[0][0], q[2][1]-q[0][1], q[2][2]-q[0][2])
                cross = (u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2], u[0]*v[1]-u[1]*v[0])
                if cross == (0, 0, 0):
                    continue
                keep_tris.append(vi)
                used.update(vi)
            keep_v = sorted(used)
            remap = {old: new for new, old in enumerate(keep_v)}
            new_verts = [tuple(me.vertices[i].co) for i in keep_v]
            new_faces = [tuple(remap[i] for i in t) for t in keep_tris]
            mats = list(o.data.materials)
            old_me = o.data
            new_me = bpy.data.meshes.new(o.name)
            new_me.from_pydata(new_verts, [], new_faces)
            for m in mats:
                new_me.materials.append(m)
            for p in new_me.polygons:
                p.use_smooth = True
            new_me.update()
            o.modifiers.clear()
            o.data = new_me
            if old_me.users == 0:
                bpy.data.meshes.remove(old_me)
            cleaned.append((o.name, deg))
        eo.to_mesh_clear()
    print("Cleaned degenerate objects:", cleaned)

def export_all(lod, out_dir):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    # Save .blend
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / f"{lod}.blend"))
    # Export .glb
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.export_scene.gltf(filepath=str(out_dir / f"{lod}.glb"), export_format="GLB")

    # Pack .bin and -components.json (matching handoff & coach.vert role 28 encoding)
    deps = bpy.context.evaluated_depsgraph_get()
    vv = []
    ii = []
    rows = []
    for ob in list(bpy.context.scene.objects):
        if ob.type != "MESH":
            continue
        role = int(ob["role"])
        group = int(ob["group"])
        first = len(ii)
        firstv = len(vv)
        if role == 28:
            front = ob.name == "front plate"
            pts = [ob.matrix_world @ v.co for v in ob.data.vertices]
            x0, x1 = round(min(p.x for p in pts) * 10000), round(max(p.x for p in pts) * 10000)
            z0, z1 = round(min(p.z for p in pts) * 10000), round(max(p.z for p in pts) * 10000)
            y = round((min(p.y for p in pts) if front else max(p.y for p in pts)) * 10000)
            ny = -127 if front else 127
            corners = [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]
            uv = [(0, 0), (1, 0), (1, 1), (0, 1)] if front else [(1, 0), (0, 0), (0, 1), (1, 1)]
            for (x, z), (u, v) in zip(corners, uv):
                vv.append((x, y, z, 127 if u else -127, ny, 127 if v else -127, 28, 0, 0))
            tris = [(0, 1, 2), (0, 2, 3)] if front else [(2, 1, 0), (3, 2, 0)]
            for t in tris:
                ii.extend(firstv + idx for idx in t)
        else:
            eo = ob.evaluated_get(deps)
            me = eo.to_mesh()
            me.calc_loop_triangles()
            mp = {}
            nmat = ob.matrix_world.to_3x3().inverted().transposed()
            for t in me.loop_triangles:
                # Skip any quantized zero-area triangle defensively
                qpts = [tuple(round(a * 10000) for a in (ob.matrix_world @ me.vertices[me.loops[li].vertex_index].co)) for li in t.loops]
                u = (qpts[1][0]-qpts[0][0], qpts[1][1]-qpts[0][1], qpts[1][2]-qpts[0][2])
                v = (qpts[2][0]-qpts[0][0], qpts[2][1]-qpts[0][1], qpts[2][2]-qpts[0][2])
                if (u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2], u[0]*v[1]-u[1]*v[0]) == (0, 0, 0):
                    continue
                for li in t.loops:
                    l = me.loops[li]
                    vtx = me.vertices[l.vertex_index]
                    p = ob.matrix_world @ vtx.co
                    n = (nmat @ l.normal)
                    if n.length < 1e-8:
                        n = Vector((0, 0, 1))
                    else:
                        n.normalize()
                    key = (
                        tuple(round(a * 10000) for a in p)
                        + tuple(max(-127, min(127, round(a * 127))) for a in n)
                        + (role, group, 0)
                    )
                    if key[3:6] == (0, 0, 0):
                        key = key[:3] + (0, 0, 127) + key[6:]
                    if key not in mp:
                        mp[key] = len(vv)
                        vv.append(key)
                    ii.append(mp[key])
            eo.to_mesh_clear()
        rows.append(dict(
            name=ob.name, role=role, group=group,
            firstIndex=first, indexCount=len(ii) - first,
            firstVertex=firstv, vertexCount=len(vv) - firstv,
        ))
    assert len(vv) <= 65535, f"{lod} exceeds uint16: {len(vv)}"
    with open(out_dir / f"{lod}.bin", "wb") as f:
        f.write(struct.pack("<IIfff", len(vv), len(ii), FRONT_Y, REAR_Y, FRONT_R))
        for v in vv:
            f.write(struct.pack("<hhhbbbBBB", *v))
        f.write(struct.pack("<" + "H" * len(ii), *ii))
    (out_dir / f"{lod}-components.json").write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    print(f"EXPORTED {lod}: verts={len(vv)} tris={len(ii)//3} objects={len(rows)}")

def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--lod", choices=("near", "far", "both"), default="both")
    a = ap.parse_args(argv)
    lods = ("near", "far") if a.lod == "both" else (a.lod,)
    for lod in lods:
        bpy.ops.wm.open_mainfile(filepath=str(a.input / f"{lod}.blend"))
        fix_lr_names()
        move_steering_to_plus_x()
        replace_calipers(lod)
        mirror_plus_x_barrels()
        rebuild_rear_floor_and_liners(lod)
        replace_plates_role28()
        clean_degenerate_in_scene()
        export_all(lod, a.output)

if __name__ == "__main__":
    main()
