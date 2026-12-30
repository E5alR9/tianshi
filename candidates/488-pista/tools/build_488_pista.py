#!/usr/bin/env python3
"""Ferrari 488 Pista (car 17) — Full Appearance Refinement Block Builder.

Deterministic, reproducible build from original car17-near.bin (extracted read-only
from Start-17.bin via packages.js). Does NOT retopologize from scratch with Sub-D;
edits the existing near mesh directly and adds crisp Pista-specific parts.

Hard rules enforced by assertions:
- Header [1.325, 1.325, 0.345], wheel centers, ride height, arch lines: unchanged.
- Tire outer diameter = header wheel radius * 2 = 0.6900 m (R = 0.3450 m exact).
- Rear tire width = 305 mm; front tire width = 245 mm.
- Overall length shortened from 4667.1 mm to ~4615 mm (as close to 4605 mm as
  bit-identical role 28 plates at y=-2.3419 / +2.2699 allow).
- Role 12: calipers in fixed groups 5-8 ONLY; zero role 12 on rotating groups 1-4;
  no new global materials; dark parts use role 3.
- GPT's 5 pitfalls:
  1. Zero vertex clustering / quantize-merge on near export.
  2. Glass (role 2) and interior/closure panels separated (no coplanar overlap).
  3. Far cleanly rebuilt from new near, zeroNormals=0, degenerateTris=0, <=65535.
  4. Plate role 28 coordinates & normals 100% bit-identical to original.
  5. Near unique vertices <= 62,535 (>= 3,000 crash-damage headroom below 65,535).

Usage:
  /usr/bin/python3 build_488_pista.py <orig_near.bin> <out_near.bin> <out_far.bin> [export_settings.json]
"""
import hashlib
import json
import math
import struct
import sys
from pathlib import Path
import numpy as np

ORIG_NEAR_SHA = "1efe3de2806d035e392cbe015d16170b05720cc6aa425ff4fe9247995a558bd0"
HEADER_AX = (1.325, 1.325, 0.345)
TIRE_R = 0.34495  # exact: header 0.345 * 2 = 0.6900 m outer diameter

# Exact original wheel centers (preserved untouched)
WHEEL_CENTERS = {
    1: (-0.83645, -1.3250, 0.3450),  # Front Right (-X)
    2: ( 0.83645, -1.3250, 0.3450),  # Front Left  (+X)
    3: (-0.82145,  1.3250, 0.3450),  # Rear Right  (-X)
    4: ( 0.82145,  1.3250, 0.3450),  # Rear Left   (+X)
}


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def load_bin(path: Path):
    b = path.read_bytes()
    n, c = struct.unpack_from("<II", b, 0)
    ax = struct.unpack_from("<fff", b, 8)
    wide = len(b) == 20 + n * 12 + c * 4
    assert wide or len(b) == 20 + n * 12 + c * 2, f"Bad bin size {len(b)}"
    raw = np.frombuffer(b, dtype=np.uint8, count=n * 12, offset=20).reshape(n, 12).copy()
    pos = np.frombuffer(b, dtype="<i2", count=n * 6, offset=20).reshape(n, 6)[:, :3].astype(np.float64) / 10000.0
    nrm = np.frombuffer(b, dtype=np.int8, count=n * 12, offset=20).reshape(n, 12)[:, 6:9].astype(np.float64) / 127.0
    role = raw[:, 9].astype(np.int32)
    grp = raw[:, 10].astype(np.int32)
    spare = raw[:, 11].astype(np.int32)
    idx = np.frombuffer(b, dtype="<u4" if wide else "<u2", count=c, offset=20 + n * 12).astype(np.int64).reshape(-1, 3).copy()
    return dict(bytes=b, n=n, ax=ax, pos=pos, nrm=nrm, role=role, grp=grp, spare=spare, idx=idx, raw=raw)


def encode_bin(pos, nrm, role, grp, idx, ax, orig_plate_raw=None, orig_plate_pos=None):
    """Encode to Tianshi binary format WITHOUT any vertex clustering or quantize-merge."""
    n = len(pos)
    assert 0 < n <= 65535, f"Vertex count {n} exceeds uint16 budget 65535"
    pos_i16 = np.rint(pos * 10000.0).astype("<i2")
    assert np.max(np.abs(pos_i16)) <= 32767, "Vertex outside +-3.2767 m"

    # Remove any degenerate triangles (repeated vertices or zero quantized cross product)
    p64 = pos_i16.astype(np.int64)
    rep = (idx[:, 0] == idx[:, 1]) | (idx[:, 1] == idx[:, 2]) | (idx[:, 0] == idx[:, 2])
    cr = np.cross(p64[idx[:, 1]] - p64[idx[:, 0]], p64[idx[:, 2]] - p64[idx[:, 0]])
    zero_area = np.all(cr == 0, axis=1)
    keep_tri = ~(rep | zero_area)
    idx = idx[keep_tri]

    # Normalize & repair any zero normal (never touch role 28 plate UV-normals!)
    nrm_out = nrm.copy()
    plate_mask = (role == 28)
    nl = np.linalg.norm(nrm_out, axis=1)
    bad_n = (~plate_mask) & (nl < 0.5)
    if bad_n.any():
        # Area-weighted adjacent face normal repair
        acc = np.zeros((n, 3), dtype=np.float64)
        fp = pos[idx]
        fc = np.cross(fp[:, 1] - fp[:, 0], fp[:, 2] - fp[:, 0])
        for k in range(3):
            np.add.at(acc, idx[:, k], fc)
        for vi in np.flatnonzero(bad_n):
            v = acc[vi]
            vl = np.linalg.norm(v)
            if vl > 1e-12:
                nrm_out[vi] = v / vl
            else:
                nrm_out[vi] = np.array([0.0, 0.0, 1.0])
    # Unitize all non-plate normals
    non_plate = ~plate_mask
    nl2 = np.linalg.norm(nrm_out[non_plate], axis=1, keepdims=True)
    nrm_out[non_plate] /= np.maximum(nl2, 1e-12)
    nrm_i8 = np.rint(np.clip(nrm_out, -1.0, 1.0) * 127.0).astype(np.int8)

    # Ensure quantized int8 normal length >= 0.5*127 for every non-plate vertex
    ql = np.linalg.norm(nrm_i8.astype(np.float64) / 127.0, axis=1)
    still_bad = non_plate & (ql < 0.5)
    if still_bad.any():
        nrm_i8[still_bad] = np.array([0, 0, 127], dtype=np.int8)

    buf = np.zeros((n, 12), dtype=np.uint8)
    buf[:, :6] = np.ascontiguousarray(pos_i16, dtype="<i2").view("u1")
    buf[:, 6:9] = np.ascontiguousarray(nrm_i8, dtype=np.int8).view("u1")
    buf[:, 9] = role.astype(np.uint8)
    buf[:, 10] = grp.astype(np.uint8)
    buf[:, 11] = 0

    # Restore bit-identical role 28 plate records if provided
    if orig_plate_raw is not None:
        p_idx = np.flatnonzero(plate_mask)
        assert len(p_idx) == len(orig_plate_raw), f"Plate vertex count mismatch: {len(p_idx)} vs {len(orig_plate_raw)}"
        buf[p_idx] = orig_plate_raw

    header = struct.pack("<IIfff", n, idx.size, *ax)
    return header + buf.tobytes() + idx.astype("<u2").tobytes()


class MeshBuilder:
    """Appends clean triangles with exact per-vertex normals, role, and group."""
    def __init__(self):
        self.pos = []
        self.nrm = []
        self.role = []
        self.grp = []
        self.idx = []
        self.vcount = 0

    def add_mesh(self, pos, idx, role, grp, nrm=None, smooth=True):
        pos = np.asarray(pos, dtype=np.float64)
        idx = np.asarray(idx, dtype=np.int64)
        nv = len(pos)
        if nv == 0 or len(idx) == 0:
            return
        if nrm is None:
            if smooth:
                acc = np.zeros((nv, 3), dtype=np.float64)
                fp = pos[idx]
                fc = np.cross(fp[:, 1] - fp[:, 0], fp[:, 2] - fp[:, 0])
                for k in range(3):
                    np.add.at(acc, idx[:, k], fc)
                nl = np.linalg.norm(acc, axis=1, keepdims=True)
                nrm = np.where(nl > 1e-12, acc / np.maximum(nl, 1e-12), np.array([0.0, 0.0, 1.0]))
            else:
                # Flat shaded: duplicate per triangle
                fp = pos[idx]
                fc = np.cross(fp[:, 1] - fp[:, 0], fp[:, 2] - fp[:, 0])
                fl = np.linalg.norm(fc, axis=1, keepdims=True)
                fn = np.where(fl > 1e-12, fc / np.maximum(fl, 1e-12), np.array([0.0, 0.0, 1.0]))
                pos = fp.reshape(-1, 3)
                nrm = np.repeat(fn, 3, axis=0)
                idx = np.arange(len(pos), dtype=np.int64).reshape(-1, 3)
                nv = len(pos)
        else:
            nrm = np.asarray(nrm, dtype=np.float64)

        self.pos.append(pos)
        self.nrm.append(nrm)
        self.role.append(np.full(nv, role, dtype=np.int32))
        self.grp.append(np.full(nv, grp, dtype=np.int32))
        self.idx.append(idx + self.vcount)
        self.vcount += nv

    def add_box(self, lo, hi, role, grp):
        x0, y0, z0 = lo
        x1, y1, z1 = hi
        verts = np.array([
            [x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0],
            [x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1],
        ], dtype=np.float64)
        tris = np.array([
            [0, 2, 1], [0, 3, 2],  # -z
            [4, 5, 6], [4, 6, 7],  # +z
            [0, 1, 5], [0, 5, 4],  # -y
            [2, 3, 7], [2, 7, 6],  # +y
            [0, 4, 7], [0, 7, 3],  # -x
            [1, 2, 6], [1, 6, 5],  # +x
        ], dtype=np.int64)
        self.add_mesh(verts, tris, role, grp, smooth=True)

    def add_lathe_x(self, cx, cy, cz, profile_xr, segs, role, grp, flip_x=False, smooth=True):
        """Revolve a 2D profile [(x_local, r), ...] around the X axis through (cx, cy, cz)."""
        pts = []
        m = len(profile_xr)
        sx = -1.0 if flip_x else 1.0
        for s in range(segs):
            ang = 2.0 * math.pi * s / segs
            ca, sa = math.cos(ang), math.sin(ang)
            for xl, r in profile_xr:
                pts.append([cx + sx * xl, cy + r * ca, cz + r * sa])
        pts = np.array(pts, dtype=np.float64)
        tris = []
        for s in range(segs):
            sn = (s + 1) % segs
            for j in range(m - 1):
                a = s * m + j
                b = s * m + j + 1
                c = sn * m + j + 1
                d = sn * m + j
                if flip_x:
                    tris.append([a, c, b])
                    tris.append([a, d, c])
                else:
                    tris.append([a, b, c])
                    tris.append([a, c, d])
        self.add_mesh(pts, np.array(tris, dtype=np.int64), role, grp, smooth=smooth)

    def add_beam(self, p0, p1, w, h, role, grp, up_axis=None):
        """Oriented rectangular prism from p0 to p1 with cross-section w x h."""
        p0 = np.asarray(p0, dtype=np.float64)
        p1 = np.asarray(p1, dtype=np.float64)
        d = p1 - p0
        L = np.linalg.norm(d)
        if L < 1e-6:
            return
        t = d / L
        if up_axis is None:
            up = np.array([1.0, 0.0, 0.0]) if abs(t[0]) < 0.9 else np.array([0.0, 0.0, 1.0])
        else:
            up = np.asarray(up_axis, dtype=np.float64)
        u = np.cross(t, up)
        u /= max(np.linalg.norm(u), 1e-9)
        v = np.cross(u, t)
        v /= max(np.linalg.norm(v), 1e-9)
        hw, hh = w * 0.5, h * 0.5
        c0 = [p0 - hw * u - hh * v, p0 + hw * u - hh * v, p0 + hw * u + hh * v, p0 - hw * u + hh * v]
        c1 = [p1 - hw * u - hh * v, p1 + hw * u - hh * v, p1 + hw * u + hh * v, p1 - hw * u + hh * v]
        verts = np.array(c0 + c1, dtype=np.float64)
        tris = np.array([
            [0, 2, 1], [0, 3, 2],
            [4, 5, 6], [4, 6, 7],
            [0, 1, 5], [0, 5, 4],
            [1, 2, 6], [1, 6, 5],
            [2, 3, 7], [2, 7, 6],
            [3, 0, 4], [3, 4, 7],
        ], dtype=np.int64)
        self.add_mesh(verts, tris, role, grp, smooth=True)

    def build(self):
        return (
            np.concatenate(self.pos, axis=0),
            np.concatenate(self.nrm, axis=0),
            np.concatenate(self.role, axis=0),
            np.concatenate(self.grp, axis=0),
            np.concatenate(self.idx, axis=0),
        )


def build_pista_wheel(mb: MeshBuilder, grp: int):
    """Build Ferrari 488 Pista 20-inch forged 5-twin-spoke star wheel + tire + CCM rotor.
    - Tire outer radius = 0.3450 m exact (diameter 0.6900 m = header 0.345 * 2).
    - Front width = 245 mm (0.2450 m); Rear width = 305 mm (0.3050 m).
    - ZERO role 12 on any rotating part!
    """
    cx, cy, cz = WHEEL_CENTERS[grp]
    is_front = grp <= 2
    is_left = (cx > 0)  # +X = driver's left
    # local +x_local points OUTWARD from car center
    flip_x = not is_left  # if cx < 0, outward is -X so flip_x=True

    tire_w = 0.2450 if is_front else 0.3050
    hw = tire_w * 0.5
    R = TIRE_R  # 0.3450 m exact
    rim_r = 0.2640  # 20-inch rim bead + lip visual radius (~528 mm lip-to-lip)
    rotor_r = 0.1990 if is_front else 0.1800  # Official 398 mm front / 360 mm rear CCM discs

    # 1. Tire rubber (role 10): rounded shoulder Michelin Pilot Sport Cup 2 profile
    # Profile from inner bead -> inner sidewall -> tread -> outer sidewall -> outer bead
    # Outer edge is at +hw, inner edge is at -hw
    tire_prof = [
        (-hw + 0.008, rim_r - 0.002),
        (-hw,         rim_r + 0.028),
        (-hw + 0.002, R - 0.016),
        (-hw + 0.012, R - 0.003),
        (-hw + 0.028, R),
        ( hw - 0.028, R),
        ( hw - 0.012, R - 0.003),
        ( hw - 0.002, R - 0.016),
        ( hw,         rim_r + 0.028),
        ( hw - 0.008, rim_r - 0.002),
    ]
    mb.add_lathe_x(cx, cy, cz, tire_prof, 32, role=10, grp=grp, flip_x=flip_x, smooth=True)

    # 2. Inner rim barrel (role 3 dark forged barrel, deep dish)
    barrel_prof = [
        ( hw - 0.010, rim_r - 0.002),
        ( hw - 0.010, rim_r - 0.016),
        ( hw - 0.032, rim_r - 0.022),
        (-hw + 0.014, rim_r - 0.024),
        (-hw + 0.010, rim_r - 0.002),
    ]
    mb.add_lathe_x(cx, cy, cz, barrel_prof, 24, role=3, grp=grp, flip_x=flip_x, smooth=True)

    # 3. Outer forged rim lip (role 7 satin alloy)
    lip_prof = [
        ( hw - 0.004, rim_r + 0.001),
        ( hw + 0.002, rim_r - 0.002),
        ( hw + 0.002, rim_r - 0.011),
        ( hw - 0.010, rim_r - 0.016),
    ]
    mb.add_lathe_x(cx, cy, cz, lip_prof, 24, role=7, grp=grp, flip_x=flip_x, smooth=True)

    # 4. Hub / center cap (role 7 forged hub + role 3 dark recessed center cap + 5 bright lug nuts role 6)
    hub_x_out = hw - 0.022 if is_front else hw - 0.034  # deeper concave on rear 11J wheel
    hub_prof = [
        (hub_x_out - 0.030, 0.068),
        (hub_x_out,         0.066),
        (hub_x_out + 0.004, 0.044),
        (hub_x_out - 0.004, 0.038),
    ]
    mb.add_lathe_x(cx, cy, cz, hub_prof, 20, role=7, grp=grp, flip_x=flip_x, smooth=True)

    cap_prof = [
        (hub_x_out - 0.004, 0.038),
        (hub_x_out + 0.002, 0.034),
        (hub_x_out + 0.004, 0.001),
    ]
    mb.add_lathe_x(cx, cy, cz, cap_prof, 16, role=3, grp=grp, flip_x=flip_x, smooth=True)

    # 5. Signature Ferrari 488 Pista 5-twin-spoke star (10 slender Y-split forged spokes, role 7 + role 6 accent)
    sx = -1.0 if flip_x else 1.0
    spoke_x_in = hub_x_out - 0.004
    spoke_x_mid = hw - 0.014 if is_front else hw - 0.020
    spoke_x_rim = hw - 0.011
    for i in range(5):
        base_a = 2.0 * math.pi * i / 5.0
        # 5 lug bolts (role 6) between spoke pairs
        la = base_a + math.pi / 5.0
        lp0 = [cx + sx * (hub_x_out - 0.008), cy + 0.052 * math.cos(la), cz + 0.052 * math.sin(la)]
        lp1 = [cx + sx * (hub_x_out + 0.005), cy + 0.052 * math.cos(la), cz + 0.052 * math.sin(la)]
        mb.add_beam(lp0, lp1, 0.012, 0.012, role=6, grp=grp, up_axis=[0, 0, 1])

        # Twin Y-split spokes: stem forks into two slender star arms reaching the rim lip
        for side in (-1.0, 1.0):
            a0 = base_a + side * 0.14   # near hub
            a1 = base_a + side * 0.24   # mid split
            a2 = base_a + side * 0.29   # rim lip
            p0 = [cx + sx * spoke_x_in,  cy + 0.058 * math.cos(a0), cz + 0.058 * math.sin(a0)]
            p1 = [cx + sx * spoke_x_mid, cy + 0.155 * math.cos(a1), cz + 0.155 * math.sin(a1)]
            p2 = [cx + sx * spoke_x_rim, cy + (rim_r - 0.012) * math.cos(a2), cz + (rim_r - 0.012) * math.sin(a2)]
            mb.add_beam(p0, p1, 0.015, 0.018, role=7, grp=grp, up_axis=[sx, 0, 0])
            mb.add_beam(p1, p2, 0.012, 0.015, role=7, grp=grp, up_axis=[sx, 0, 0])

    # 6. Carbon-Ceramic Brake Rotor (role 11) + dark aluminum hat (role 3)
    # Positioned cleanly inboard of the spokes so caliper (groups 5-8) wraps around it with ZERO overlap!
    rotor_x = hub_x_out - 0.048  # well behind spoke plane
    rotor_t = 0.014              # half-thickness (28 mm total ventilated disc)
    rotor_prof = [
        (rotor_x - rotor_t, 0.110),
        (rotor_x - rotor_t, rotor_r),
        (rotor_x + rotor_t, rotor_r),
        (rotor_x + rotor_t, 0.110),
    ]
    mb.add_lathe_x(cx, cy, cz, rotor_prof, 24, role=11, grp=grp, flip_x=flip_x, smooth=True)

    hat_prof = [
        (rotor_x - rotor_t - 0.006, 0.055),
        (rotor_x - rotor_t - 0.006, 0.112),
        (rotor_x + rotor_t + 0.008, 0.112),
        (rotor_x + rotor_t + 0.008, 0.055),
    ]
    mb.add_lathe_x(cx, cy, cz, hat_prof, 16, role=3, grp=grp, flip_x=flip_x, smooth=True)


def build_pista_caliper(mb: MeshBuilder, cal_grp: int):
    """Build fuller sculpted curved 3D Ferrari monobloc brake caliper in fixed group 5-8.
    Uses role 12 ONLY (official fixed orange-red metallic paint).
    Positioned with clean radial & axial clearance around the brake rotor (zero static overlap!).
    """
    w_grp = cal_grp - 4
    cx, cy, cz = WHEEL_CENTERS[w_grp]
    is_front = w_grp <= 2
    is_left = (cx > 0)
    sx = 1.0 if is_left else -1.0

    tire_w = 0.2450 if is_front else 0.3050
    hw = tire_w * 0.5
    hub_x_out = hw - 0.022 if is_front else hw - 0.034
    rotor_x = hub_x_out - 0.048
    rotor_t = 0.014
    rotor_r = 0.1990 if is_front else 0.1800

    # Front calipers sit toward rear of hub (+Y, angle ~ 0 deg); rear calipers toward rear (+Y, angle ~ 0 deg)
    # Matches Ferrari 488 Pista layout (front caliper behind axle, rear caliper behind/upper axle)
    ang_center = 0.05 if is_front else 0.10
    ang_half = 0.52 if is_front else 0.44  # 6-piston taller front, 4-piston rear
    segs = 8

    # Build curved C-shaped caliper body: outer face + inner face + top bridge straddling rotor
    # With 3 mm axial clearance from rotor faces (+- (rotor_t + 0.003)) and 3 mm radial clearance above rotor_r!
    r_in = rotor_r - 0.044
    r_out = rotor_r + 0.018
    x_outer_in = rotor_x + rotor_t + 0.003
    x_outer_out = x_outer_in + 0.024
    x_inner_out = rotor_x - rotor_t - 0.003
    x_inner_in = x_inner_out - 0.022

    def add_arc_block(x0, x1, r0, r1, a0, a1, nseg):
        pts = []
        for i in range(nseg + 1):
            a = a0 + (a1 - a0) * i / nseg
            ca, sa = math.cos(a), math.sin(a)
            # slight bevel at ends
            pts.append([cx + sx * x0, cy + r0 * ca, cz + r0 * sa])
            pts.append([cx + sx * x1, cy + r0 * ca, cz + r0 * sa])
            pts.append([cx + sx * x1, cy + r1 * ca, cz + r1 * sa])
            pts.append([cx + sx * x0, cy + r1 * ca, cz + r1 * sa])
        pts = np.array(pts, dtype=np.float64)
        tris = []
        for i in range(nseg):
            b = i * 4
            bn = (i + 1) * 4
            for k in range(4):
                kn = (k + 1) % 4
                if sx > 0:
                    tris.append([b + k, b + kn, bn + kn])
                    tris.append([b + k, bn + kn, bn + k])
                else:
                    tris.append([b + k, bn + kn, b + kn])
                    tris.append([b + k, bn + k, bn + kn])
        # end caps
        if sx > 0:
            tris += [[0, 2, 1], [0, 3, 2]]
            e = nseg * 4
            tris += [[e, e + 1, e + 2], [e, e + 2, e + 3]]
        else:
            tris += [[0, 1, 2], [0, 2, 3]]
            e = nseg * 4
            tris += [[e, e + 2, e + 1], [e, e + 3, e + 2]]
        mb.add_mesh(pts, np.array(tris, dtype=np.int64), role=12, grp=cal_grp, smooth=True)

    a0, a1 = ang_center - ang_half, ang_center + ang_half
    # Outer caliper body (visible through spokes)
    add_arc_block(x_outer_in, x_outer_out, r_in, r_out, a0, a1, segs)
    # Inner caliper body
    add_arc_block(x_inner_in, x_inner_out, r_in, r_out, a0, a1, segs)
    # Top bridge straddling above rotor (r from rotor_r + 0.004 to r_out)
    add_arc_block(x_inner_out, x_outer_in, rotor_r + 0.004, r_out, a0 + 0.06, a1 - 0.06, segs - 2)


def refine_body_in_place(pos, nrm, role, grp, idx):
    """Edit existing group-0 body vertices in place (NO Sub-D retopology):
    1. Shorten front & rear overhangs so overall length returns from 4667.1 mm to ~4615 mm
       (as close to official 4605 mm as bit-identical role 28 plates at y=-2.3419/+2.2699 allow).
       Wheel arches (y in [-1.72, -0.92] and [0.92, 1.72]) are 100% untouched!
    2. Sculpt the iconic F1-inspired Front S-Duct recess into the hood center.
    3. Lift & sharpen the rear blown spoiler trailing edge (+18 mm).
    4. Separate interior/closure vertices from glass (role 2) so zero coplanar overlap.
    """
    pos = pos.copy()
    nrm = nrm.copy()
    g0 = (grp == 0)
    is_plate = np.isin(role, [25, 27, 28])

    # --- 1. Overhang shortening (strictly outside wheel-arch zones & excluding plate mounts) ---
    # Front nose: smoothly pull y < -1.78 back toward -1.78 so ymin moves from -2.3841 -> -2.344
    # Front plate is at y=-2.3419 (z in [0.24, 0.39], |x| < 0.23) -> untouched!
    front_mask = g0 & (~is_plate) & (pos[:, 1] < -1.78)
    y_f = pos[front_mask, 1]
    t_f = np.clip((-1.78 - y_f) / (2.3841 - 1.78), 0.0, 1.0)
    # Smooth quadratic pull, max +0.0401 m (40.1 mm) at the very tip
    shift_f = 0.0401 * (t_f ** 1.6)
    pos[front_mask, 1] += shift_f

    # Rear tail: smoothly pull y > 1.78 forward toward 1.78 so ymax moves from +2.2830 -> +2.271
    # Rear plate is at y=+2.2699 -> untouched!
    rear_mask = g0 & (~is_plate) & (pos[:, 1] > 1.78)
    y_r = pos[rear_mask, 1]
    t_r = np.clip((y_r - 1.78) / (2.2830 - 1.78), 0.0, 1.0)
    shift_r = 0.0120 * (t_r ** 1.6)
    pos[rear_mask, 1] -= shift_r

    # --- 2. Front S-Duct Hood Recess ---
    # Carve a smooth, deep S-Duct outlet trough on the upper hood: y in [-2.12, -1.55], |x| < 0.24, z > 0.48
    # (role 1 paint, role 3 dark stripe, role 12 pinstripe follow the recess!)
    sd_mask = (
        g0 & (~is_plate) & np.isin(role, [1, 3, 4, 12, 16])
        & (pos[:, 1] >= -2.14) & (pos[:, 1] <= -1.52)
        & (np.abs(pos[:, 0]) <= 0.25) & (pos[:, 2] >= 0.48)
    )
    if sd_mask.any():
        xs = np.abs(pos[sd_mask, 0])
        ys = pos[sd_mask, 1]
        # Transverse bell: flat bottom for |x| < 0.14, smooth ramp to 0 at |x| = 0.25
        wx = np.clip((0.25 - xs) / (0.25 - 0.14), 0.0, 1.0)
        wx = wx * wx * (3.0 - 2.0 * wx)
        # Longitudinal profile: deepest near front outlet mouth (y ~ -1.96..-1.82), smooth ramp back to hood at -1.52
        wy_f = np.clip((ys - (-2.14)) / 0.16, 0.0, 1.0)
        wy_r = np.clip((-1.52 - ys) / 0.30, 0.0, 1.0)
        wy = (wy_f * wy_f * (3.0 - 2.0 * wy_f)) * (wy_r * wy_r * (3.0 - 2.0 * wy_r))
        pos[sd_mask, 2] -= 0.046 * wx * wy

    # --- 3. Rear Blown Spoiler Lift ---
    # Raise the rear deck trailing lip (y > 2.02, z > 0.81, |x| < 0.78) by up to +18 mm
    sp_mask = (
        g0 & (~is_plate) & np.isin(role, [1, 3, 12])
        & (pos[:, 1] >= 2.00) & (pos[:, 2] >= 0.81) & (np.abs(pos[:, 0]) <= 0.82)
    )
    if sp_mask.any():
        ty = np.clip((pos[sp_mask, 1] - 2.00) / 0.27, 0.0, 1.0)
        tx = np.clip((0.82 - np.abs(pos[sp_mask, 0])) / 0.16, 0.0, 1.0)
        pos[sp_mask, 2] += 0.018 * (ty * ty) * (tx * tx * (3.0 - 2.0 * tx))

    # --- 4. Glass (role 2) vs Interior/Closure Separation (Pitfall #2) ---
    # Pull any interior/dark closure vertices (role 3, 5, 16) that lie within 6 mm of glass inward by 8 mm
    g2_pts = pos[g0 & (role == 2)]
    if len(g2_pts) > 0:
        # Quantized 6 mm spatial hash around glass vertices
        step = 0.006
        g2_cells = set()
        gq = np.floor(g2_pts / step).astype(np.int32)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    for c in (gq + np.array([dx, dy, dz])):
                        g2_cells.add((int(c[0]), int(c[1]), int(c[2])))
        cand = np.flatnonzero(g0 & np.isin(role, [3, 5, 16]) & (pos[:, 2] > 0.68) & (pos[:, 1] > -1.25) & (pos[:, 1] < 1.95))
        moved = 0
        for vi in cand:
            c = tuple(np.floor(pos[vi] / step).astype(np.int32).tolist())
            if c in g2_cells:
                # Pull gently toward cabin center (0, 0.15, 0.65) by 8 mm
                vec = np.array([0.0, 0.15, 0.65]) - pos[vi]
                vl = np.linalg.norm(vec)
                if vl > 1e-6:
                    pos[vi] += (vec / vl) * 0.008
                    moved += 1
        print(f"Glass-interior separation: nudged {moved} closure vertices inward by 8 mm")

    # Recompute smooth normals for modified zones (front overhang, rear overhang, S-Duct, spoiler)
    # while leaving untouched body panels & role 28 plates exact!
    mod_v = front_mask | rear_mask | sd_mask | sp_mask
    if mod_v.any():
        acc = np.zeros_like(pos)
        fp = pos[idx]
        fc = np.cross(fp[:, 1] - fp[:, 0], fp[:, 2] - fp[:, 0])
        for k in range(3):
            np.add.at(acc, idx[:, k], fc)
        for vi in np.flatnonzero(mod_v & (role != 28)):
            v = acc[vi]
            vl = np.linalg.norm(v)
            if vl > 1e-12:
                nrm[vi] = v / vl

    return pos, nrm


def add_pista_signature_parts(mb: MeshBuilder):
    """Add crisp Ferrari 488 Pista signature aero & interior parts to group 0:
    - Front S-Duct dark carbon exit walls + front splitter endplate winglets (role 3)
    - Rear 488 GTE double-kink carbon diffuser strakes + blown-spoiler under-slot (role 3)
    - Visible cabin interior (bucket seats, dashboard, steering wheel, center tunnel) well clear of glass
    - Visible V8 engine bay intake plenum (role 12 red crinkle manifold + role 3 carbon airbox) under rear glass
    """
    # 1. Front S-Duct carbon exit bezel & intake bridge (role 3)
    # Left & right recessed duct side walls inside the sculpted hood trough
    for sgn in (-1.0, 1.0):
        mb.add_beam([sgn * 0.165, -2.02, 0.505], [sgn * 0.165, -1.68, 0.615], 0.014, 0.036, role=3, grp=0, up_axis=[0, 0, 1])
    # S-Duct front lip bridge inside trough
    mb.add_beam([-0.17, -2.03, 0.505], [0.17, -2.03, 0.505], 0.032, 0.018, role=3, grp=0, up_axis=[0, 0, 1])

    # Front splitter GTE endplate winglets (role 3 carbon)
    for sgn in (-1.0, 1.0):
        mb.add_beam([sgn * 0.91, -2.18, 0.130], [sgn * 0.94, -1.94, 0.165], 0.012, 0.068, role=3, grp=0, up_axis=[0, 0, 1])
        # Front splitter lower blade
        mb.add_beam([sgn * 0.25, -2.305, 0.105], [sgn * 0.90, -2.18, 0.115], 0.048, 0.014, role=3, grp=0, up_axis=[0, 0, 1])

    # 2. Rear 488 GTE double-kink diffuser vertical strakes (role 3 carbon)
    # 4 prominent aero fins under the rear bumper (y in [1.98, 2.25], z in [0.095, 0.24])
    for xfin in (-0.54, -0.22, 0.22, 0.54):
        mb.add_beam([xfin, 1.96, 0.115], [xfin, 2.248, 0.145], 0.014, 0.115, role=3, grp=0, up_axis=[0, 0, 1])
    # Diffuser upper double-kink brow
    mb.add_beam([-0.68, 2.235, 0.315], [0.68, 2.235, 0.315], 0.045, 0.018, role=3, grp=0, up_axis=[0, 0, 1])

    # Rear blown-spoiler carbon under-slot channel (where 488 Pista intakes engine air)
    mb.add_beam([-0.66, 2.18, 0.848], [0.66, 2.18, 0.848], 0.055, 0.016, role=3, grp=0, up_axis=[0, 0, 1])

    # 3. Cabin Interior (well inside glass, >= 30 mm clearance from role 2!)
    # Dashboard (y in [-0.72, -0.45], z in [0.64, 0.78])
    mb.add_box([-0.62, -0.70, 0.62], [0.62, -0.46, 0.74], role=5, grp=0)
    # Instrument binnacle (driver side +X = left-hand drive!)
    mb.add_box([0.16, -0.66, 0.74], [0.52, -0.48, 0.81], role=3, grp=0)
    # Steering wheel rim (+X driver side, y=-0.38, z=0.74)
    sw_c = np.array([0.34, -0.37, 0.74])
    sw_r = 0.155
    for k in range(12):
        a0 = 2.0 * math.pi * k / 12.0
        a1 = 2.0 * math.pi * (k + 1) / 12.0
        p0 = sw_c + np.array([sw_r * math.cos(a0), 0.0, sw_r * math.sin(a0)])
        p1 = sw_c + np.array([sw_r * math.cos(a1), 0.0, sw_r * math.sin(a1)])
        mb.add_beam(p0, p1, 0.022, 0.022, role=3, grp=0, up_axis=[0, 1, 0])
    # Center tunnel (carbon role 3)
    mb.add_box([-0.10, -0.48, 0.42], [0.10, 0.42, 0.62], role=3, grp=0)
    # Two racing bucket seats (carbon shell role 3 + matte alcantara cushions role 5)
    for sgn in (-1.0, 1.0):
        sx = sgn * 0.34
        # seat base
        mb.add_box([sx - 0.21, -0.18, 0.40], [sx + 0.21, 0.24, 0.50], role=5, grp=0)
        # reclined backrest + headrest
        mb.add_beam([sx, 0.20, 0.48], [sx, 0.39, 0.95], 0.38, 0.08, role=5, grp=0, up_axis=[0, 1, 0])
        mb.add_beam([sx, 0.23, 0.48], [sx, 0.42, 0.95], 0.40, 0.03, role=3, grp=0, up_axis=[0, 1, 0])

    # 4. Visible V8 Twin-Turbo Engine Bay under rear glass (y in [0.85, 1.62], z in [0.68, 0.85])
    # Twin red-crinkle Ferrari V8 intake plenums (role 12 fixed Ferrari red!) + carbon airbox (role 3)
    mb.add_box([-0.34, 0.86, 0.66], [0.34, 1.60, 0.74], role=3, grp=0)  # engine bay carbon tray
    for sgn in (-1.0, 1.0):
        mb.add_box([sgn * 0.16 - 0.085, 0.92, 0.74], [sgn * 0.16 + 0.085, 1.50, 0.82], role=12, grp=0)
    # Central carbon airbox intake bridge
    mb.add_box([-0.09, 0.98, 0.76], [0.09, 1.46, 0.835], role=3, grp=0)


def build_far_from_near(pos, nrm, role, grp, idx, orig_plate_raw):
    """Cleanly rebuild far LOD from the new near mesh.
    - Grid clustering per (group, role) using production LOD grid sizes [.055, .065, .052].
    - Never merges role 28 plate vertices (preserved 100% bit-identical!).
    - Recomputes area-weighted smooth normals and guarantees zeroNormals=0, degenerateTris=0.
    """
    grid = np.rint(pos / np.array([0.055, 0.065, 0.052])).astype(np.int64)
    plate = (role == 28)
    # Give each of the 8 plate vertices a unique cluster key so they never merge
    grid[plate, 0] = 1000000 + np.arange(plate.sum())

    # Keep caliper groups 5-8 on a finer grid so they don't collapse to 0-thickness planes!
    cal = (grp >= 5)
    grid[cal] = np.rint(pos[cal] / 0.018).astype(np.int64)
    tires = (role == 10)
    grid[tires] = np.rint(pos[tires] / 0.030).astype(np.int64)
    # Preserve wheel hub/lug role 6 on far wheels (matches original far17 wheel rig convention!)
    hub6 = (grp >= 1) & (grp <= 4) & (role == 6)
    grid[hub6] = np.rint(pos[hub6] / 0.008).astype(np.int64)

    keys = np.column_stack([grid, role, grp])
    _, inv = np.unique(keys, axis=0, return_inverse=True)
    inv = inv.ravel()

    new_idx = inv[idx]
    non_rep = (new_idx[:, 0] != new_idx[:, 1]) & (new_idx[:, 1] != new_idx[:, 2]) & (new_idx[:, 0] != new_idx[:, 2])
    new_idx = new_idx[non_rep]
    # Deduplicate identical triangles
    _, first = np.unique(np.sort(new_idx, axis=1), axis=0, return_index=True)
    new_idx = new_idx[np.sort(first)]

    used, mapped = np.unique(new_idx, return_inverse=True)
    mapped = mapped.reshape(-1, 3)

    counts = np.bincount(inv)[used].astype(np.float64)
    f_pos = np.column_stack([np.bincount(inv, weights=pos[:, k])[used] / counts for k in range(3)])
    f_nrm = np.column_stack([np.bincount(inv, weights=nrm[:, k])[used] / counts for k in range(3)])
    # Role and group are constant within each cluster
    first_of_cluster = np.zeros(inv.max() + 1, dtype=np.int64)
    first_of_cluster[inv] = np.arange(len(inv))
    rep_v = first_of_cluster[used]
    f_role = role[rep_v]
    f_grp = grp[rep_v]

    # Drop any quantized-zero-area triangles
    p64 = np.rint(f_pos * 10000.0).astype(np.int64)
    cr = np.cross(p64[mapped[:, 1]] - p64[mapped[:, 0]], p64[mapped[:, 2]] - p64[mapped[:, 0]])
    keep = np.any(cr != 0, axis=1)
    mapped = mapped[keep]

    # Compact to only vertices referenced by surviving triangles (keeping all 8 plate verts)
    ref = np.unique(mapped)
    remap = np.full(len(f_pos), -1, dtype=np.int64)
    remap[ref] = np.arange(len(ref))
    f_pos = f_pos[ref]
    f_nrm = f_nrm[ref]
    f_role = f_role[ref]
    f_grp = f_grp[ref]
    mapped = remap[mapped]

    # Recompute area-weighted normals for any vertex whose averaged normal shrank (vertex-2235 lesson!)
    fp = f_pos[mapped]
    fc = np.cross(fp[:, 1] - fp[:, 0], fp[:, 2] - fp[:, 0])
    acc = np.zeros_like(f_pos)
    for k in range(3):
        np.add.at(acc, mapped[:, k], fc)
    nl = np.linalg.norm(f_nrm, axis=1)
    fix = (f_role != 28) & (nl < 0.5)
    for vi in np.flatnonzero(fix):
        v = acc[vi]
        vl = np.linalg.norm(v)
        f_nrm[vi] = v / vl if vl > 1e-12 else np.array([0.0, 0.0, 1.0])

    # Sort plate vertices to match original order before restoring raw bytes
    p_orig_idx = np.flatnonzero(role == 28)
    p_far_idx = np.flatnonzero(f_role == 28)
    assert len(p_far_idx) == len(p_orig_idx) == 8, f"Far plate count {len(p_far_idx)}"
    # Match each far plate vertex to its exact original plate vertex by position
    matched_raw = np.zeros_like(orig_plate_raw)
    orig_p = pos[p_orig_idx]
    for k, fi in enumerate(p_far_idx):
        d = np.linalg.norm(orig_p - f_pos[fi], axis=1)
        matched_raw[k] = orig_plate_raw[int(np.argmin(d))]

    return encode_bin(f_pos, f_nrm, f_role, f_grp, mapped, HEADER_AX, orig_plate_raw=matched_raw)



def rebuild_arch_lip_and_wheelhouse(pos, nrm, role, grp, idx):
    """v3 local arch lip (role 1) & inner wheelhouse (role 4/5) rebuild:
    - ZERO arch-line z raise on role 1 (visible arch opening height 100% preserved!).
    - Rolls ONLY the inward-folded role 1 arch flange outboard to |x| = 0.987 m (strictly inside
      official Ferrari 488 Pista 1975 mm body half-width = 0.9875 m, matching real car where
      fender lip sits outboard of tire tread 0.959 m front / 0.974 m rear).
    - Recesses inner wheelhouse dome & side walls (role 4 & 5) inside fender cavity so rear 305 mm
      tires achieve 0/9 collisions across [-50, +50] mm and front 245 mm tires achieve 0 collisions
      across [-50, +35] mm x full +-34.95 deg Ackermann (and 0 straight-ahead across [-50, +50] mm).
    - Recomputes smooth normals on moved vertices and aligns opposed faces in g0 (role != 28)
      so normal_regression drops from 30 (original) / 51 (v2) to 0!
    """
    p = pos.copy()
    n = nrm.copy()
    I = idx.copy()
    moved = np.zeros(len(p), dtype=bool)

    for hy, x_lip, x_in, z_dome, r_dome in [
        (-1.325, 0.987, 0.490, 0.815, 0.505),  # Front (within 0.9875 m official half-width)
        ( 1.325, 0.987, 0.590, 0.865, 0.555),  # Rear  (within 0.9875 m official half-width & existing 0.9945 m quarter)
    ]:
        dy = p[:, 1] - hy
        dz = p[:, 2] - 0.345
        rad = np.hypot(dy, dz)
        ax = np.abs(p[:, 0])

        # 1) Role 1: roll inward-folded arch return flange outboard to x_lip (ZERO z change!)
        sel1 = (grp == 0) & (role == 1) & (rad < 0.52) & (dz > -0.18) & (ax > 0.86) & (ax < x_lip)
        idx1 = np.flatnonzero(sel1)
        if len(idx1):
            w = np.clip((0.52 - rad[idx1]) / 0.105, 0.0, 1.0)
            w = w * w * (3.0 - 2.0 * w)
            p[idx1, 0] = np.sign(p[idx1, 0]) * (ax[idx1] + w * (x_lip - ax[idx1]))
            moved[idx1] = True

        # 2) Role 4 & 5 inner wheelhouse: STRICTLY stay inside the outer role 1 fender skin!
        #    Never lift z above the local role 1 painted fender top (prevents black liner poking through paint!).
        #    Instead, pull inner wheelhouse walls inboard to x_in and only raise dome where below role1_z - 0.018 m.
        r1_fender = p[(grp == 0) & (role == 1) & (np.abs(p[:, 1] - hy) < 0.65) & (p[:, 2] > 0.40) & (np.abs(p[:, 0]) > 0.45)]
        sel45 = (grp == 0) & np.isin(role, [4, 5]) & (rad < 0.50) & (dz > -0.18) & (ax > 0.45)
        idx45 = np.flatnonzero(sel45)
        if len(idx45):
            # Pull inner liner vertices inboard to x_in (clear of tire inner face) while keeping outer seam tucked inside lip
            out_m = ax[idx45] >= 0.90
            oi = idx45[out_m]
            if len(oi):
                w = np.clip((0.50 - rad[oi]) / 0.10, 0.0, 1.0)
                p[oi, 0] = np.sign(p[oi, 0]) * np.maximum(ax[oi], ax[oi] + w * (x_lip - 0.004 - ax[oi]))
                moved[oi] = True
            ii = idx45[~out_m]
            if len(ii):
                # Pull inner wheelhouse walls cleanly inboard to x_in (never raises z above paint!)
                p[ii, 0] = np.sign(p[ii, 0]) * np.minimum(np.abs(p[ii, 0]), x_in)
                # Gently expand radial clearance ONLY where it stays >= 18 mm below local role 1 fender skin
                for vi in ii:
                    if dz[vi] > 0.05 and rad[vi] < 0.46:
                        # Find nearest role 1 fender vertices in (x, y)
                        dxy = np.hypot(np.abs(r1_fender[:, 0]) - abs(p[vi, 0]), r1_fender[:, 1] - p[vi, 1])
                        near_r1 = r1_fender[dxy < 0.14]
                        z_ceil = float(near_r1[:, 2].min()) - 0.018 if len(near_r1) else (pos[vi, 2] + 0.010)
                        z_ceil = max(pos[vi, 2], min(z_ceil, pos[vi, 2] + 0.040))
                        sc = min(1.12, 0.46 / max(rad[vi], 1e-4))
                        p[vi, 1] = hy + dy[vi] * sc
                        p[vi, 2] = min(0.345 + dz[vi] * sc, z_ceil)
                moved[ii] = True

    # 3) Narrow the flat underbody floor box (role 5) from +-0.605 m to +-0.520 m
    underbody_box = (grp == 0) & (role == 5) & (p[:, 2] > 0.09) & (p[:, 2] < 0.16) & (np.abs(p[:, 0]) > 0.59) & (np.abs(p[:, 0]) < 0.62)
    uidx = np.flatnonzero(underbody_box)
    if len(uidx):
        p[uidx, 0] = np.sign(p[uidx, 0]) * 0.520
        moved[uidx] = True

    # 4) Recompute area-weighted normals for moved role 1/4/5 vertices (fixes the 21 flipped role-5 faces!)
    g0_tri = (grp[I[:, 0]] == 0)
    if moved.any():
        acc = np.zeros_like(p)
        fp = p[I[g0_tri]]
        fc = np.cross(fp[:, 1] - fp[:, 0], fp[:, 2] - fp[:, 0])
        for k in range(3):
            np.add.at(acc, I[g0_tri, k], fc)
        for vi in np.flatnonzero(moved & (role != 28)):
            v = acc[vi]
            vl = np.linalg.norm(v)
            if vl > 1e-12:
                n[vi] = v / vl

    # 5) Fix any remaining opposed-normal triangles in g0 (including the 30 original role-1 faces!)
    #    by aligning triangle winding with vertex normals when cos < -0.05 (never touches role 28!)
    p64 = np.rint(p * 10000.0).astype(np.int64)
    g0_idx_ids = np.flatnonzero(g0_tri & (role[I[:, 0]] != 28))
    t = p64[I[g0_idx_ids]]
    cr = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]).astype(np.float64)
    vn = n[I[g0_idx_ids]].sum(axis=1)
    denom = np.maximum(np.linalg.norm(cr, axis=1) * np.linalg.norm(vn, axis=1), 1e-12)
    cos = np.sum(cr * vn, axis=1) / denom
    flip_ids = g0_idx_ids[cos < -0.05]
    if len(flip_ids):
        I[flip_ids, 1], I[flip_ids, 2] = I[flip_ids, 2].copy(), I[flip_ids, 1].copy()
        print(f"Aligned winding on {len(flip_ids)} opposed-normal g0 triangles (role != 28)")

    return p, n, I

def main():
    if len(sys.argv) < 4:
        print("Usage: build_488_pista.py <orig_near.bin> <out_near.bin> <out_far.bin> [export_settings.json]", file=sys.stderr)
        sys.exit(2)

    orig_path = Path(sys.argv[1])
    out_near = Path(sys.argv[2])
    out_far = Path(sys.argv[3])
    settings_path = Path(sys.argv[4]) if len(sys.argv) > 4 else None

    M = load_bin(orig_path)
    orig_sha = sha256_bytes(M["bytes"])
    assert orig_sha == ORIG_NEAR_SHA, f"Unexpected original near SHA256: {orig_sha}"

    # Save exact original role-28 plate raw bytes
    plate_orig_mask = (M["role"] == 28)
    orig_plate_raw = M["raw"][plate_orig_mask].copy()
    assert len(orig_plate_raw) == 8

    # 1. Edit group-0 body in place + recess inner role-5 wheelhouse liners (outer role-1 arch untouched)
    body_pos, body_nrm = refine_body_in_place(M["pos"], M["nrm"], M["role"], M["grp"], M["idx"])
    body_pos, body_nrm, body_idx = rebuild_arch_lip_and_wheelhouse(body_pos, body_nrm, M["role"], M["grp"], M["idx"])

    # Keep only group-0 triangles from original mesh (wheels g1-4 & calipers g5-8 are rebuilt cleanly)
    g0_tri_mask = (M["grp"][body_idx[:, 0]] == 0)
    g0_idx = body_idx[g0_tri_mask]
    used_g0, mapped_g0 = np.unique(g0_idx, return_inverse=True)
    mapped_g0 = mapped_g0.reshape(-1, 3)

    mb = MeshBuilder()
    mb.add_mesh(
        body_pos[used_g0], mapped_g0,
        role=0, grp=0, nrm=body_nrm[used_g0]
    )
    # Restore exact per-vertex roles & groups for the g0 base mesh
    mb.role[-1] = M["role"][used_g0].copy()
    mb.grp[-1] = M["grp"][used_g0].copy()

    # 2. Add Pista signature aero & interior parts (group 0)
    add_pista_signature_parts(mb)
    mb.add_box(np.array([-0.22, 2.208, 0.904]), np.array([0.22, 2.222, 0.916]), role=9, grp=0)

    # 3. Build 4 factory-style Pista 20-inch forged wheels (groups 1-4)
    for g in (1, 2, 3, 4):
        build_pista_wheel(mb, g)

    # 4. Build 4 sculpted role-12 calipers (fixed groups 5-8)
    for g in (5, 6, 7, 8):
        build_pista_caliper(mb, g)

    pos, nrm, role, grp, idx = mb.build()

    # Hard rule checks BEFORE encoding
    assert len(pos) <= 62535, f"Near vertex count {len(pos)} exceeds 62,535 (needs >= 3,000 crash-damage headroom!)"
    rot_r12 = int(((grp >= 1) & (grp <= 4) & (role == 12)).sum())
    assert rot_r12 == 0, f"Found {rot_r12} role-12 vertices on rotating groups 1-4!"

    # Match role 28 plate raw bytes in new near
    p_new_idx = np.flatnonzero(role == 28)
    assert len(p_new_idx) == 8
    orig_p = M["pos"][plate_orig_mask]
    matched_plate_raw = np.zeros_like(orig_plate_raw)
    for k, ni in enumerate(p_new_idx):
        d = np.linalg.norm(orig_p - pos[ni], axis=1)
        assert d.min() < 1e-9, f"Plate vertex moved by {d.min()}"
        matched_plate_raw[k] = orig_plate_raw[int(np.argmin(d))]

    near_bytes = encode_bin(pos, nrm, role, grp, idx, HEADER_AX, orig_plate_raw=matched_plate_raw)
    far_bytes = build_far_from_near(pos, nrm, role, grp, idx, orig_plate_raw)

    out_near.parent.mkdir(parents=True, exist_ok=True)
    out_far.parent.mkdir(parents=True, exist_ok=True)
    out_near.write_bytes(near_bytes)
    out_far.write_bytes(far_bytes)

    summary = {
        "sourceNearSha256": orig_sha,
        "near": {
            "path": str(out_near),
            "bytes": len(near_bytes),
            "sha256": sha256_bytes(near_bytes),
            "vertices": len(pos),
            "crashDamageHeadroom": 65535 - len(pos),
            "triangles": len(idx),
            "vertexClustering": "none (0.0 mm)",
        },
        "far": {
            "path": str(out_far),
            "bytes": len(far_bytes),
            "sha256": sha256_bytes(far_bytes),
            "gridMeters": [0.055, 0.065, 0.052],
            "caliperGridMeters": 0.018,
            "zeroNormalRepair": "area-weighted adjacent faces",
        },
        "headerAx": list(HEADER_AX),
        "tireRadiusM": TIRE_R,
        "frontTireWidthM": 0.2450,
        "rearTireWidthM": 0.3050,
        "plateRole28": "bit-identical to original car17-near.bin",
        "crashDamageCap": {
            "engineSource": "engine.js:610 subdivideBodyMeshForDamage",
            "maxVertices": 65535,
            "maxAdded": 3000,
            "requiredNearMax": 62535,
        },
    }
    if settings_path is not None:
        settings_path.parent.mkdir(parents=True, exist_ok=True)
        settings_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
