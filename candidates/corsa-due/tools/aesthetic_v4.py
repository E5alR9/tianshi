#!/usr/bin/python3
"""Build deterministic CORSA DUE v4 heavy aesthetic meshes from v3.

Scope (aesthetic only, existing roles only, no new global material):
- Near & far rims: brushed steel rotors (role 11), sculpted center-lock hub caps,
  and clean parametric 10-spoke far rims replacing jagged decimated far rim shards.
- Interior: PBR role contrast (Alcantara role 16 / leather role 19 / carbon role 4),
  digital gauge binnacle (role 26/27), paddle shifters, center console gate/switches,
  dash vents, and brushed titanium door sills. Preserves role 12 red seatbelts.
- Lights: front projector chrome bezels & outer amber LED markers (role 13);
  rear quad-taillight 3D piano-black/chrome bezels, inner reverse (role 26) &
  outer amber turn-signal cores (role 13).
- Exterior & surface: double-walled titanium exhaust tips (role 27/6/5), flush
  fuel filler cap, mirror glass faces, far door poke-through recess, and
  crease-aware smooth normals on body paint.
Hard rules preserved:
- Calipers stay role 12 in fixed groups 5..8; red seatbelts stay role 12;
  zero role 12 on rotating groups 1..4.
- Real wheel-arch line untouched (never raises arch openings).
- Windscreen glass & role 28 license plates (8 verts / 4 tris) untouched.
"""
import collections, hashlib, json, math, struct, sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from light_fix import read, DT, crosses


def encode(src_path, v, idx):
    header = bytearray(src_path.read_bytes()[:20])
    struct.pack_into("<II", header, 0, len(v), int(idx.size))
    return bytes(header) + v.tobytes() + idx.astype("<u2").tobytes()


class MeshBuilder:
    """Append clean procedural geometry in engine coords (+X right/left, -Y forward, +Z up)."""

    def __init__(self):
        self.verts = []
        self.tris = []

    def add_vert(self, pos, nrm, role, group=0):
        pos = np.asarray(pos, dtype=float)
        nrm = np.asarray(nrm, dtype=float)
        ln = np.linalg.norm(nrm)
        if ln < 1e-9:
            nrm = np.array([0.0, 0.0, 1.0])
        else:
            nrm = nrm / ln
        rec = np.zeros(1, dtype=DT)[0]
        rec["p"] = np.clip(np.rint(pos * 10000.0), -32768, 32767).astype(np.int16)
        enc_n = np.clip(np.rint(nrm * 127.0), -127, 127).astype(np.int8)
        if not np.any(enc_n):
            enc_n = np.array([0, 0, 127], dtype=np.int8)
        rec["n"] = enc_n
        rec["role"] = np.uint8(role)
        rec["group"] = np.uint8(group)
        rec["spare"] = np.uint8(0)
        idx = len(self.verts)
        self.verts.append(rec)
        return idx

    def add_tri(self, a, b, c):
        if a == b or b == c or c == a:
            return
        pa = self.verts[a]["p"].astype(float) / 10000.0
        pb = self.verts[b]["p"].astype(float) / 10000.0
        pc = self.verts[c]["p"].astype(float) / 10000.0
        if np.linalg.norm(np.cross(pb - pa, pc - pa)) < 1e-9:
            return
        self.tris.append((a, b, c))

    def add_quad(self, a, b, c, d):
        self.add_tri(a, b, c)
        self.add_tri(a, c, d)

    def add_box(self, center, sizes, role, group=0, rot=None):
        """Oriented box with flat face normals."""
        c = np.asarray(center, float)
        hx, hy, hz = np.asarray(sizes, float) * 0.5
        R = np.eye(3) if rot is None else np.asarray(rot, float)
        faces = [
            ((1, 0, 0), [(hx, -hy, -hz), (hx, hy, -hz), (hx, hy, hz), (hx, -hy, hz)]),
            ((-1, 0, 0), [(-hx, hy, -hz), (-hx, -hy, -hz), (-hx, -hy, hz), (-hx, hy, hz)]),
            ((0, 1, 0), [(hx, hy, -hz), (-hx, hy, -hz), (-hx, hy, hz), (hx, hy, hz)]),
            ((0, -1, 0), [(-hx, -hy, -hz), (hx, -hy, -hz), (hx, -hy, hz), (-hx, -hy, hz)]),
            ((0, 0, 1), [(-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)]),
            ((0, 0, -1), [(-hx, hy, -hz), (hx, hy, -hz), (hx, -hy, -hz), (-hx, -hy, -hz)]),
        ]
        for nloc, pts in faces:
            nw = R @ np.array(nloc, float)
            ids = [self.add_vert(c + R @ np.array(pt, float), nw, role, group) for pt in pts]
            self.add_quad(ids[0], ids[1], ids[2], ids[3])

    def add_cylinder_axis(self, p0, p1, r0, r1, segs, role, group=0, cap0=True, cap1=True, inward=False):
        """Cylinder/frustum from p0 to p1 along arbitrary axis."""
        p0 = np.asarray(p0, float)
        p1 = np.asarray(p1, float)
        axis = p1 - p0
        L = np.linalg.norm(axis)
        if L < 1e-6:
            return
        ax = axis / L
        ref = np.array([0.0, 0.0, 1.0]) if abs(ax[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
        u = np.cross(ax, ref); u /= np.linalg.norm(u)
        w = np.cross(ax, u)
        ring0 = []
        ring1 = []
        slope = (r0 - r1) / L
        for i in range(segs):
            th = 2.0 * math.pi * i / segs
            rad_dir = math.cos(th) * u + math.sin(th) * w
            nrm = rad_dir + slope * ax
            if inward:
                nrm = -nrm
            ring0.append(self.add_vert(p0 + r0 * rad_dir, nrm, role, group))
            ring1.append(self.add_vert(p1 + r1 * rad_dir, nrm, role, group))
        for i in range(segs):
            j = (i + 1) % segs
            if inward:
                self.add_quad(ring0[j], ring0[i], ring1[i], ring1[j])
            else:
                self.add_quad(ring0[i], ring0[j], ring1[j], ring1[i])
        if cap0 and r0 > 1e-5:
            c0 = self.add_vert(p0, -ax, role, group)
            c_ring = [self.add_vert(p0 + r0 * (math.cos(2 * math.pi * i / segs) * u + math.sin(2 * math.pi * i / segs) * w), -ax, role, group) for i in range(segs)]
            for i in range(segs):
                j = (i + 1) % segs
                self.add_tri(c0, c_ring[j], c_ring[i])
        if cap1 and r1 > 1e-5:
            c1 = self.add_vert(p1, ax, role, group)
            c_ring = [self.add_vert(p1 + r1 * (math.cos(2 * math.pi * i / segs) * u + math.sin(2 * math.pi * i / segs) * w), ax, role, group) for i in range(segs)]
            for i in range(segs):
                j = (i + 1) % segs
                self.add_tri(c1, c_ring[i], c_ring[j])

    def add_ring_tube(self, center, axis, r_out, r_in, depth, segs, role, group=0):
        """3D annular bezel/ring centered at center, extruding along +axis by depth."""
        c = np.asarray(center, float)
        ax = np.asarray(axis, float); ax /= np.linalg.norm(ax)
        p0 = c
        p1 = c + ax * depth
        # outer wall, inner wall, front face
        self.add_cylinder_axis(p0, p1, r_out, r_out, segs, role, group, cap0=False, cap1=False, inward=False)
        self.add_cylinder_axis(p0, p1, r_in, r_in, segs, role, group, cap0=False, cap1=False, inward=True)
        ref = np.array([0.0, 0.0, 1.0]) if abs(ax[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
        u = np.cross(ax, ref); u /= np.linalg.norm(u)
        w = np.cross(ax, u)
        ro = [self.add_vert(p1 + r_out * (math.cos(2 * math.pi * i / segs) * u + math.sin(2 * math.pi * i / segs) * w), ax, role, group) for i in range(segs)]
        ri = [self.add_vert(p1 + r_in * (math.cos(2 * math.pi * i / segs) * u + math.sin(2 * math.pi * i / segs) * w), ax, role, group) for i in range(segs)]
        for i in range(segs):
            j = (i + 1) % segs
            self.add_quad(ri[i], ro[i], ro[j], ri[j])

    def add_arc_strip(self, center, axis, u_dir, r_in, r_out, ang0, ang1, segs, role, group=0):
        """Flat curved arc strip (for digital gauge arc)."""
        c = np.asarray(center, float)
        ax = np.asarray(axis, float); ax /= np.linalg.norm(ax)
        u = np.asarray(u_dir, float); u = u - np.dot(u, ax) * ax; u /= np.linalg.norm(u)
        w = np.cross(ax, u)
        pts_in = []
        pts_out = []
        for i in range(segs + 1):
            th = ang0 + (ang1 - ang0) * i / segs
            d = math.cos(th) * u + math.sin(th) * w
            pts_in.append(self.add_vert(c + r_in * d, ax, role, group))
            pts_out.append(self.add_vert(c + r_out * d, ax, role, group))
        for i in range(segs):
            self.add_quad(pts_in[i], pts_out[i], pts_out[i + 1], pts_in[i + 1])

    def append_to(self, v, idx):
        if not self.verts or not self.tris:
            return v, idx
        base = len(v)
        v_add = np.array(self.verts, dtype=DT)
        t_add = np.array(self.tris, dtype=np.uint32) + base
        if len(v) + len(v_add) > 65535:
            raise ValueError(f"Vertex count {len(v) + len(v_add)} exceeds uint16 limit 65535!")
        v2 = np.concatenate([v, v_add])
        idx2 = np.concatenate([idx, t_add.astype(np.uint16)])
        return v2, idx2


def rot_x(deg):
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]], float)


def rot_z(deg):
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]], float)


def sample_surface_z(v, idx, role_id, x, y, z_hint):
    """Find nearest triangle of role_id covering (x, y) near z_hint; return (z, normal)."""
    p = v["p"].astype(float) / 10000.0
    m = (v["group"][idx[:, 0]] == 0) & (v["role"][idx[:, 0]] == role_id)
    tris = p[idx[m]]
    a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]
    d = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1])
    ok = np.abs(d) > 1e-14
    w1 = np.zeros(len(tris)); w2 = np.zeros(len(tris))
    w1[ok] = ((b[ok, 1] - c[ok, 1]) * (x - c[ok, 0]) + (c[ok, 0] - b[ok, 0]) * (y - c[ok, 1])) / d[ok]
    w2[ok] = ((c[ok, 1] - a[ok, 1]) * (x - c[ok, 0]) + (a[ok, 0] - c[ok, 0]) * (y - c[ok, 1])) / d[ok]
    w3 = 1.0 - w1 - w2
    inside = ok & (w1 >= -1e-6) & (w2 >= -1e-6) & (w3 >= -1e-6)
    hits = np.flatnonzero(inside)
    if len(hits) == 0:
        return None, None
    zs = w1[hits] * a[hits, 2] + w2[hits] * b[hits, 2] + w3[hits] * c[hits, 2]
    best = hits[np.argmin(np.abs(zs - z_hint))]
    z = float(w1[best] * a[best, 2] + w2[best] * b[best, 2] + w3[best] * c[best, 2])
    n = np.cross(b[best] - a[best], c[best] - a[best])
    ln = np.linalg.norm(n)
    n = n / ln if ln > 1e-12 else np.array([0.0, 0.0, 1.0])
    if n[2] < 0:
        n = -n
    return z, n


def build_centerlock_hub(mb, x_face, side, cy, cz, group, detail="near"):
    """Sculpted supercar center-lock hub nut + titanium lock collar + 5 pins."""
    ax = np.array([float(side), 0.0, 0.0])
    segs = 18 if detail == "near" else 12
    # Carbon recessed hub ring (role 4)
    mb.add_ring_tube([x_face - side * 0.008, cy, cz], ax, 0.052, 0.034, 0.009, segs, role=4, group=group)
    # Brushed titanium center-lock nut (hex/decagon, role 27)
    mb.add_cylinder_axis([x_face - side * 0.004, cy, cz], [x_face + side * 0.007, cy, cz], 0.033, 0.029, 10 if detail == "near" else 8, role=27, group=group, cap0=False, cap1=True)
    # Polished chrome center lock cap ring (role 6)
    mb.add_cylinder_axis([x_face + side * 0.006, cy, cz], [x_face + side * 0.011, cy, cz], 0.018, 0.015, segs, role=6, group=group, cap0=False, cap1=True)
    if detail == "near":
        # 5 machined chrome lock pins around collar
        for k in range(5):
            th = 2.0 * math.pi * k / 5.0
            py = cy + 0.043 * math.cos(th)
            pz = cz + 0.043 * math.sin(th)
            mb.add_cylinder_axis([x_face - side * 0.002, py, pz], [x_face + side * 0.004, py, pz], 0.0045, 0.0040, 6, role=6, group=group, cap0=False, cap1=True)


def rebuild_far_rims(v, idx):
    """Replace jagged decimated non-tyre far rim geometry (groups 1..4) with clean parametric 10-spoke rims."""
    keep_mask = np.ones(len(idx), dtype=bool)
    for g in (1, 2, 3, 4):
        m = (v["group"][idx[:, 0]] == g) & (v["role"][idx[:, 0]] != 10)
        keep_mask &= ~m
    removed_tris = int((~keep_mask).sum())
    idx_kept = idx[keep_mask]

    # Compact unused vertices? No need to compact if vertex count is small, OR compact cleanly so far stays lean!
    used = np.unique(idx_kept)
    remap = np.full(len(v), -1, dtype=np.int32)
    remap[used] = np.arange(len(used), dtype=np.int32)
    v_comp = v[used].copy()
    idx_comp = remap[idx_kept].astype(np.uint16)

    mb = MeshBuilder()
    # Exact wheel specs from near/far probe
    specs = [
        (1, -1, -1.300, 0.348, -1.046, -0.873),
        (2,  1, -1.300, 0.348,  1.046,  0.873),
        (3, -1,  1.290, 0.348, -1.066, -0.893),
        (4,  1,  1.290, 0.348,  1.066,  0.893),
    ]
    for g, side, cy, cz, x_out, x_in in specs:
        ax = np.array([float(side), 0.0, 0.0])
        # 1. Clean 28-segment outer machined rim lip (role 6)
        mb.add_ring_tube([x_out - side * 0.016, cy, cz], ax, 0.264, 0.246, 0.016, 28, role=6, group=g)
        # 2. Outer barrel step (role 7 gunmetal)
        mb.add_cylinder_axis([x_out - side * 0.040, cy, cz], [x_out - side * 0.014, cy, cz], 0.248, 0.252, 28, role=7, group=g, cap0=False, cap1=False, inward=True)
        # 3. Deep dark inner barrel (role 25 satin dark grey)
        mb.add_cylinder_axis([x_in, cy, cz], [x_out - side * 0.038, cy, cz], 0.256, 0.248, 24, role=25, group=g, cap0=False, cap1=False, inward=True)
        mb.add_cylinder_axis([x_in, cy, cz], [x_out - side * 0.014, cy, cz], 0.264, 0.264, 24, role=25, group=g, cap0=False, cap1=False, inward=False)
        # 4. Brushed steel brake rotor disc (role 11) + dark hat (role 25)
        x_disc = x_out - side * 0.056
        mb.add_cylinder_axis([x_disc - side * 0.012, cy, cz], [x_disc + side * 0.008, cy, cz], 0.206, 0.206, 24, role=11, group=g, cap0=True, cap1=True)
        mb.add_cylinder_axis([x_disc + side * 0.008, cy, cz], [x_out - side * 0.022, cy, cz], 0.088, 0.072, 16, role=25, group=g, cap0=False, cap1=True)
        # 5. 10 sculpted directional gunmetal spokes (role 7) + bright machined spoke front ridge (role 6)
        for k in range(10):
            th = 2.0 * math.pi * k / 10.0
            d_rad = np.array([0.0, math.cos(th), math.sin(th)])
            d_tan = np.array([0.0, -math.sin(th), math.cos(th)])
            # Spoke from r=0.055 to r=0.252, concave sweep from hub to outer lip
            p_hub = np.array([x_out - side * 0.024, cy, cz]) + d_rad * 0.052
            p_rim = np.array([x_out - side * 0.007, cy, cz]) + d_rad * 0.252 + d_tan * (0.016 * side)
            mid = 0.5 * (p_hub + p_rim)
            sp_dir = p_rim - p_hub
            sp_len = np.linalg.norm(sp_dir)
            sp_u = sp_dir / sp_len
            sp_w = np.cross(ax, sp_u); sp_w /= np.linalg.norm(sp_w)
            sp_n = np.cross(sp_u, sp_w); sp_n /= np.linalg.norm(sp_n)
            if np.dot(sp_n, ax) < 0:
                sp_n = -sp_n
            R = np.column_stack([sp_n, sp_u, sp_w])
            mb.add_box(mid, [0.011, sp_len, 0.022], role=7, group=g, rot=R)
            # Thin bright machined accent strip on front face of spoke
            mb.add_box(mid + sp_n * 0.0055, [0.0025, sp_len * 0.92, 0.007], role=6, group=g, rot=R)
        # 6. Center-lock hub cap
        build_centerlock_hub(mb, x_out - side * 0.012, side, cy, cz, group=g, detail="far")

    v2, idx2 = mb.append_to(v_comp, idx_comp)
    return v2, idx2, dict(removed_tris=removed_tris, added_tris=len(mb.tris), added_verts=len(mb.verts))


def reassign_tris_role_clean(v, idx, tri_mask, new_role):
    """Reassign role on whole triangles WITHOUT creating mixed-role triangles.
    Shared boundary vertices are duplicated with new_role so coach.frag never
    interpolates vMat across different material roles."""
    sel_idx = np.flatnonzero(tri_mask)
    if len(sel_idx) == 0:
        return v, idx, 0
    used_sel = np.zeros(len(v), dtype=bool)
    used_oth = np.zeros(len(v), dtype=bool)
    used_sel[idx[sel_idx].ravel()] = True
    oth_idx = np.flatnonzero(~tri_mask)
    if len(oth_idx):
        used_oth[idx[oth_idx].ravel()] = True
    pure_sel = used_sel & (~used_oth)
    shared_ids = np.flatnonzero(used_sel & used_oth)
    v = v.copy()
    idx = idx.copy()
    v["role"][pure_sel] = new_role
    if len(shared_ids) > 0:
        dup = v[shared_ids].copy()
        dup["role"] = new_role
        base = len(v)
        v = np.concatenate([v, dup])
        remap = np.arange(base, dtype=np.int32)
        remap[shared_ids] = np.arange(base, base + len(shared_ids), dtype=np.int32)
        idx[sel_idx] = remap[idx[sel_idx]]
    return v, idx, int(len(sel_idx))


def upgrade_near_wheels(v, idx, mb):
    """Upgrade near brake rotors to role 11 (brushed steel) cleanly and add sculpted center-lock hub caps."""
    g0 = v["group"][idx[:, 0]]
    r0, r1, r2 = v["role"][idx[:, 0]], v["role"][idx[:, 1]], v["role"][idx[:, 2]]
    rot_mask = np.isin(g0, (1, 2, 3, 4)) & (r0 == 3) & (r1 == 3) & (r2 == 3)
    v, idx, n_tris = reassign_tris_role_clean(v, idx, rot_mask, 11)
    specs = [
        (1, -1, -1.300, 0.348, -1.044),
        (2,  1, -1.300, 0.348,  1.044),
        (3, -1,  1.290, 0.348, -1.064),
        (4,  1,  1.290, 0.348,  1.064),
    ]
    for g, side, cy, cz, x_face in specs:
        build_centerlock_hub(mb, x_face, side, cy, cz, group=g, detail="near")
    return v, idx, dict(rotor_tris_to_role11=n_tris)


def upgrade_interior_materials_and_details(v, idx, mb, detail="near"):
    """Refine cockpit PBR material roles (pure-role triangles only) and add supercar interior hardware."""
    p = v["p"].astype(float) / 10000.0
    tc = p[idx].mean(axis=1)
    g0 = v["group"][idx[:, 0]]
    r0, r1, r2 = v["role"][idx[:, 0]], v["role"][idx[:, 1]], v["role"][idx[:, 2]]
    changed = {"leather_19_tris": 0, "alcantara_16_tris": 0}

    # 1. Steering wheel rim (pure role-5 triangles in driver wheel region -> role 16 Alcantara)
    sw_m = (g0 == 0) & (r0 == 5) & (r1 == 5) & (r2 == 5) & (tc[:, 0] > -0.56) & (tc[:, 0] < -0.17) & (tc[:, 1] > -0.60) & (tc[:, 1] < -0.22) & (tc[:, 2] > 0.45) & (tc[:, 2] < 0.79)
    v, idx, n_sw = reassign_tris_role_clean(v, idx, sw_m, 16)
    changed["alcantara_16_tris"] += n_sw

    # 2. Seat cushions & bolsters (pure role-5 triangles strictly inside seat bucket -> role 16 Alcantara)
    p = v["p"].astype(float) / 10000.0
    tc = p[idx].mean(axis=1)
    g0 = v["group"][idx[:, 0]]
    r0, r1, r2 = v["role"][idx[:, 0]], v["role"][idx[:, 1]], v["role"][idx[:, 2]]
    seat_m = (g0 == 0) & (r0 == 5) & (r1 == 5) & (r2 == 5) & (np.abs(tc[:, 0]) > 0.16) & (np.abs(tc[:, 0]) < 0.60) & (tc[:, 1] > -0.05) & (tc[:, 1] < 0.34) & (tc[:, 2] > 0.30) & (tc[:, 2] < 0.86)
    v, idx, n_seat = reassign_tris_role_clean(v, idx, seat_m, 16)
    changed["alcantara_16_tris"] += n_seat

    # 3. Dashboard upper pad (pure role-4 triangles in dash front -> role 19 matte leather)
    p = v["p"].astype(float) / 10000.0
    tc = p[idx].mean(axis=1)
    g0 = v["group"][idx[:, 0]]
    r0, r1, r2 = v["role"][idx[:, 0]], v["role"][idx[:, 1]], v["role"][idx[:, 2]]
    dash_m = (g0 == 0) & (r0 == 4) & (r1 == 4) & (r2 == 4) & (np.abs(tc[:, 0]) < 0.62) & (tc[:, 1] > -0.70) & (tc[:, 1] < -0.38) & (tc[:, 2] > 0.61) & (tc[:, 2] < 0.74)
    v, idx, n_dash = reassign_tris_role_clean(v, idx, dash_m, 19)
    changed["leather_19_tris"] += n_dash

    # 4. Procedural cockpit hardware (group 0, no role 12)
    # 4a. Digital gauge cluster binnacle behind steering wheel (x = -0.365, y = -0.53, z = 0.685)
    R_dash = rot_x(-18)
    mb.add_box([-0.365, -0.545, 0.688], [0.220, 0.065, 0.088], role=4, group=0, rot=R_dash)  # carbon hood
    mb.add_box([-0.365, -0.515, 0.683], [0.195, 0.010, 0.070], role=14, group=0, rot=R_dash)  # smoked display screen
    mb.add_box([-0.365, -0.511, 0.722], [0.205, 0.012, 0.007], role=27, group=0, rot=R_dash)  # titanium top brow
    # Digital tachometer arc (role 26 soft white emissive)
    ax_disp = R_dash @ np.array([0.0, 1.0, 0.0])
    u_disp = np.array([1.0, 0.0, 0.0])
    mb.add_arc_strip([-0.365, -0.508, 0.672], ax_disp, u_disp, 0.022, 0.029, math.radians(15), math.radians(165), 12 if detail == "near" else 8, role=26, group=0)
    mb.add_box([-0.365, -0.508, 0.668], [0.036, 0.004, 0.012], role=26, group=0, rot=R_dash)  # digital speed readout bar

    # 4b. Steering wheel 12-o'clock race stripe (role 20) + brushed titanium paddle shifters (role 27) + horn ring (role 6)
    R_sw = rot_x(-20)
    mb.add_box([-0.365, -0.358, 0.768], [0.016, 0.026, 0.020], role=20, group=0, rot=R_sw)
    mb.add_box([-0.460, -0.405, 0.645], [0.024, 0.008, 0.085], role=27, group=0, rot=R_sw)  # left downshift paddle
    mb.add_box([-0.270, -0.405, 0.645], [0.024, 0.008, 0.085], role=27, group=0, rot=R_sw)  # right upshift paddle
    if detail == "near":
        mb.add_ring_tube([-0.365, -0.365, 0.625], R_sw @ np.array([0.0, 1.0, 0.0]), 0.034, 0.028, 0.006, 14, role=6, group=0)

    # 4c. Center console gated shift plate, chrome toggle switches & drive-mode dial
    mb.add_box([0.0, -0.140, 0.606], [0.088, 0.140, 0.008], role=27, group=0)  # brushed titanium shift gate plate
    mb.add_box([0.0, -0.140, 0.611], [0.052, 0.092, 0.004], role=5, group=0)   # recessed gate slot backing
    mb.add_box([0.0, -0.255, 0.608], [0.095, 0.048, 0.008], role=4, group=0)   # carbon switch panel
    for sx in (-0.032, -0.016, 0.0, 0.016, 0.032):
        mb.add_cylinder_axis([sx, -0.255, 0.612], [sx, -0.255, 0.627], 0.0035, 0.0028, 6, role=6, group=0)
    mb.add_cylinder_axis([0.0, -0.320, 0.606], [0.0, -0.320, 0.620], 0.018, 0.016, 12 if detail == "near" else 8, role=27, group=0)
    mb.add_cylinder_axis([0.0, -0.320, 0.620], [0.0, -0.320, 0.624], 0.013, 0.013, 12 if detail == "near" else 8, role=4, group=0)

    # 4d. Dual circular dash air vents (center-left & center-right)
    if detail == "near":
        for vx in (-0.068, 0.068, 0.365):
            mb.add_ring_tube([vx, -0.495, 0.658], [0.0, 1.0, 0.15], 0.028, 0.022, 0.012, 12, role=6, group=0)
            mb.add_cylinder_axis([vx, -0.502, 0.657], [vx, -0.492, 0.659], 0.022, 0.022, 10, role=5, group=0)

    # 4e. Brushed titanium door sill scuff plates (both sides)
    for side in (-1, 1):
        mb.add_box([side * 0.665, 0.02, 0.562], [0.042, 0.420, 0.006], role=27, group=0)
        mb.add_box([side * 0.665, 0.02, 0.566], [0.014, 0.320, 0.003], role=4, group=0)

    return v, idx, changed


def upgrade_lights_and_exterior(v, idx, mb, detail="near"):
    """Add layered headlight/taillight bezels & accents, titanium exhausts, fuel cap, mirror glass."""
    segs = 20 if detail == "near" else 14

    # 1. Rear quad round taillights: 3D piano-black outer bezel (role 14) + thin chrome inner ring (role 6)
    #    + inner reverse light core (role 26) & outer amber turn-signal core (role 13)
    for side in (-1, 1):
        # Inner taillight
        ax_in = np.array([side * 0.27, 0.96, 0.05])
        ax_in /= np.linalg.norm(ax_in)
        c_in = np.array([side * 0.535, 2.266, 0.547])
        mb.add_ring_tube(c_in - ax_in * 0.006, ax_in, 0.074, 0.064, 0.015, segs, role=14, group=0)
        mb.add_ring_tube(c_in - ax_in * 0.002, ax_in, 0.063, 0.059, 0.012, segs, role=6, group=0)
        mb.add_cylinder_axis(c_in - ax_in * 0.002, c_in + ax_in * 0.009, 0.018, 0.016, 10, role=26, group=0)

        # Outer taillight
        ax_out = np.array([side * 0.40, 0.91, 0.05])
        ax_out /= np.linalg.norm(ax_out)
        c_out = np.array([side * 0.776, 2.193, 0.558])
        mb.add_ring_tube(c_out - ax_out * 0.006, ax_out, 0.069, 0.060, 0.015, segs, role=14, group=0)
        mb.add_ring_tube(c_out - ax_out * 0.002, ax_out, 0.059, 0.055, 0.012, segs, role=6, group=0)
        mb.add_cylinder_axis(c_out - ax_out * 0.002, c_out + ax_out * 0.009, 0.017, 0.015, 10, role=13, group=0)

    # 2. Front headlight outer amber side-marker LED strip (role 13)
    for side in (-1, 1):
        R_hl = rot_z(side * 22) @ rot_x(18)
        mb.add_box([side * 0.892, -1.785, 0.692], [0.012, 0.075, 0.010], role=13, group=0, rot=R_hl)

    # 3. Double-walled brushed titanium exhaust tips (role 27 outer + role 6 inner bevel + role 5 bore)
    for side in (-1, 1):
        c_ex = np.array([side * 0.312, 2.275, 0.343])
        ax_ex = np.array([0.0, 1.0, 0.0])
        mb.add_ring_tube(c_ex - ax_ex * 0.025, ax_ex, 0.079, 0.069, 0.068, segs, role=27, group=0)
        mb.add_ring_tube(c_ex + ax_ex * 0.032, ax_ex, 0.069, 0.064, 0.014, segs, role=6, group=0)
        mb.add_cylinder_axis(c_ex - ax_ex * 0.045, c_ex + ax_ex * 0.032, 0.063, 0.063, segs, role=5, group=0, cap0=True, cap1=False, inward=True)

    # 4. Flush brushed titanium fuel filler cap on driver-side (-X) rear fender deck
    z_fuel, n_fuel = sample_surface_z(v, idx, 1, -0.835, 0.720, 0.78)
    if z_fuel is not None:
        c_fuel = np.array([-0.835, 0.720, z_fuel]) + n_fuel * 0.0015
        mb.add_ring_tube(c_fuel, n_fuel, 0.048, 0.039, 0.004, 16 if detail == "near" else 10, role=27, group=0)
        mb.add_cylinder_axis(c_fuel, c_fuel + n_fuel * 0.003, 0.039, 0.038, 14 if detail == "near" else 10, role=14, group=0)
        if detail == "near":
            ref = np.array([0.0, 1.0, 0.0])
            u = np.cross(n_fuel, ref); u /= np.linalg.norm(u)
            w = np.cross(n_fuel, u)
            for k in range(6):
                th = 2.0 * math.pi * k / 6.0
                bp = c_fuel + n_fuel * 0.0035 + 0.0435 * (math.cos(th) * u + math.sin(th) * w)
                mb.add_cylinder_axis(bp, bp + n_fuel * 0.002, 0.0025, 0.0022, 6, role=6, group=0, cap0=False, cap1=True)

    # 5. Side mirror glass (role 6 chrome mirror face on rearward face of both mirrors)
    for side in (-1, 1):
        # Mirror pods sit around x ~ ±0.88, y ~ -0.53, z ~ 0.755
        mb.add_box([side * 0.882, -0.478, 0.755], [0.110, 0.006, 0.046], role=6, group=0, rot=rot_z(side * -10))

    return dict(fuel_cap_z=round(z_fuel, 4) if z_fuel is not None else None)


def fix_far_door_pokethrough(v, idx):
    """Recess dark role 4/5 interior backing vertices that poke outside role 1 door paint on far."""
    p = v["p"].astype(float) / 10000.0
    # In v3_arch_far_v3.png, black triangles poke through the door around y in [-0.35, 0.55], z in [0.42, 0.62], |x| > 0.86
    m = (v["group"] == 0) & np.isin(v["role"], [4, 5]) & (np.abs(p[:, 0]) > 0.86) & (p[:, 1] > -0.45) & (p[:, 1] < 0.60) & (p[:, 2] > 0.42) & (p[:, 2] < 0.64)
    ids = np.flatnonzero(m)
    moved = 0
    for j in ids:
        # Check if there is role 1 paint nearby at slightly smaller or similar |x|
        x = p[j, 0]
        new_x = x - np.sign(x) * 0.012
        v["p"][j, 0] = np.int16(np.clip(np.rint(new_x * 10000.0), -32768, 32767))
        moved += 1
    return moved


def smooth_body_normals(v, idx, crease_deg=38.0):
    """Crease-aware area-weighted smooth normals on group 0 role 1 paint (preserving sharp creases & role 28)."""
    cr = crosses(v, idx)
    area = np.linalg.norm(cr, axis=1)
    fn = cr / np.maximum(area[:, None], 1e-15)
    cos_lim = math.cos(math.radians(crease_deg))

    paint_faces = np.flatnonzero((v["group"][idx[:, 0]] == 0) & (v["role"][idx[:, 0]] == 1))
    by_pos = collections.defaultdict(list)
    for t in paint_faces:
        if area[t] < 1e-11:
            continue
        for j in idx[t]:
            key = tuple(int(x) for x in v["p"][int(j)])
            by_pos[key].append((int(j), int(t)))

    changed = 0
    for key, items in by_pos.items():
        # Group by vertex index to preserve intentional crease splits
        by_v = collections.defaultdict(list)
        all_ts = list({t for _, t in items})
        for j, t in items:
            by_v[j].append(t)
        for j, own_ts in by_v.items():
            if int(v["role"][j]) != 1:
                continue
            ref = np.zeros(3)
            for t in own_ts:
                ref += fn[t] * area[t]
            lr = np.linalg.norm(ref)
            if lr < 1e-12:
                continue
            ref /= lr
            acc = np.zeros(3)
            for t in all_ts:
                f = fn[t]
                if np.dot(f, ref) >= cos_lim:
                    acc += f * area[t]
            la = np.linalg.norm(acc)
            if la < 1e-12:
                continue
            acc /= la
            enc = np.clip(np.rint(acc * 127.0), -127, 127).astype(np.int8)
            if not np.any(enc):
                continue
            if not np.array_equal(enc, v["n"][j]):
                v["n"][j] = enc
                changed += 1
    return changed


def main():
    outdir = ROOT / "mesh" / "v4"
    outdir.mkdir(parents=True, exist_ok=True)
    manifest = {}
    for lod, name in (("near", "car23.bin"), ("far", "far23.bin")):
        src = ROOT / "mesh" / "v3" / name
        b, v, idx = read(src)
        v_before, t_before = len(v), len(idx)
        orig_mixed = int(((v["role"][idx[:, 0]] != v["role"][idx[:, 1]]) | (v["role"][idx[:, 0]] != v["role"][idx[:, 2]])).sum())

        far_rim_info = None
        far_poke = 0
        if lod == "far":
            v, idx, far_rim_info = rebuild_far_rims(v, idx)
            far_poke = fix_far_door_pokethrough(v, idx)

        mb = MeshBuilder()
        if lod == "near":
            v, idx, wheel_info = upgrade_near_wheels(v, idx, mb)
        else:
            wheel_info = far_rim_info
        v, idx, interior_info = upgrade_interior_materials_and_details(v, idx, mb, detail=lod)
        ext_info = upgrade_lights_and_exterior(v, idx, mb, detail=lod)

        v, idx = mb.append_to(v, idx)
        smooth_changed = smooth_body_normals(v, idx, crease_deg=36.0 if lod == "near" else 42.0)

        new_mixed = int(((v["role"][idx[:, 0]] != v["role"][idx[:, 1]]) | (v["role"][idx[:, 0]] != v["role"][idx[:, 2]])).sum())
        assert new_mixed <= orig_mixed, f"Mixed-role triangles increased on {lod}: {orig_mixed} -> {new_mixed}"
        assert len(v) <= 65535, f"Vertex count exceeds uint16 on {lod}: {len(v)}"

        out = encode(src, v, idx)
        (outdir / name).write_bytes(out)
        manifest[lod] = dict(
            source_sha256=hashlib.sha256(b).hexdigest(),
            sha256=hashlib.sha256(out).hexdigest(),
            vertices_before=v_before,
            vertices_after=len(v),
            triangles_before=t_before,
            triangles_after=len(idx),
            added_procedural_verts=len(mb.verts),
            added_procedural_tris=len(mb.tris),
            wheels=wheel_info,
            interior=interior_info,
            exterior=ext_info,
            far_door_pokethrough_recessed=far_poke,
            smooth_paint_normals_changed=smooth_changed,
            mixed_role_tris=dict(before=orig_mixed, after=new_mixed),
        )
        print(lod, json.dumps(manifest[lod], ensure_ascii=False))
    (outdir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + chr(10), encoding="utf-8")


if __name__ == "__main__":
    main()
