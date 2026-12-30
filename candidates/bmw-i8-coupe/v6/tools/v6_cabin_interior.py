"""BMW i8 Coupe (2014) v6 Stage 2 — Production Closed Cabin (V6_CABIN_*) & Full LHD Interior (INTERIOR_*).

Separate objects from V6_BODY_*. Uses ONLY the 14 existing PBR materials (zero new global materials).
Engine coordinates: +X driver left (LHD), -Y forward, +Z up.
"""
import math
import bpy
import bmesh
from v6_body_shell import (
    belt_z, roof_z, roof_half_w, cabin_base_half_w, side_x_profile,
    smoothstep, clamp, build_obj_from_grid, build_closed_tube_strip,
)


def build_production_cabin(mats, lod_name='near'):
    """Build full Stage 2 V6_CABIN_*:
       - Double-bubble roof panel + shark-fin antenna (Z_max <= 1.293 m)
       - Raked windshield + black perimeter seal + A-pillars + twin wipers
       - Separated front side window + angled B-pillar + Hofmeister-kink rear quarter window + black window trim
       - Fastback rear glass hatch + 5 stepped black-glass engine louvers + side cooling vents
    """
    lod_scale = {'near': 1.0, 'mid': 0.70, 'far': 0.45}[lod_name]
    obs = []
    ny = max(14, int(round(24 * lod_scale)))
    nx = max(8, int(round(12 * lod_scale)))

    # 1. Double-Bubble Roof Panel (雙氣泡車頂, Z_max strictly <= 1.293 m)
    roof_g = []
    for i in range(ny // 2 + 1):
        u = i / (ny // 2)
        y = -0.15 + (1.05 - (-0.15)) * u
        zr = roof_z(y)
        wr = roof_half_w(y)
        # Longitudinal envelope for double-bubble domes
        env_y = math.sin(u * math.pi)
        col = []
        for j in range(nx + 1):
            v = j / nx
            x = wr * v
            # Twin subtle aerodynamic domes peaking around v=0.52 (|X|~0.28 m), shallow center valley at v=0
            bubble = 0.007 * env_y * math.exp(-((v - 0.50) / 0.24) ** 2) - 0.004 * env_y * math.exp(-(v / 0.20) ** 2)
            z = min(1.2928, zr - 0.022 * (v * v) + bubble)
            # Rear glass starts at Y=1.02 and the roof ends at Y=1.05. Drop the
            # overlapped roof band so the two surfaces are not coplanar (<2 mm).
            z -= 0.0032 * smoothstep(1.005, 1.030, y)
            col.append((x, y, z))
        roof_g.append(col)
    obs.append(build_obj_from_grid("V6_CABIN_DoubleBubbleRoof", roof_g, mats['Satin exposed carbon'], smooth=True, mirror_x=True, flip=True))

    # 2. Shark-Fin Antenna (鯊魚鰭天線, X=0, Y in [0.68, 0.87], peak Z <= 1.293 m)
    fin_rings = []
    for k in range(6):
        u = k / 5.0
        y = 0.68 + 0.19 * u
        zb = roof_z(y) - 0.004
        # Swept aerodynamic fin height profile (peaks near rear at u=0.82, clamped <= 1.2928 m)
        h = 0.044 * (u ** 0.75) * (1.0 - 0.35 * smoothstep(0.80, 1.0, u))
        zt = min(1.2928, zb + h)
        hw_b = 0.014 * math.sin(u * math.pi * 0.92 + 0.1)
        hw_t = 0.003 * math.sin(u * math.pi * 0.92 + 0.1)
        fin_rings.append([(-hw_b, y, zb), (hw_b, y, zb), (hw_t, y, zt), (-hw_t, y, zt)])
    obs.append(build_closed_tube_strip("V6_CABIN_SharkFin", fin_rings, mats['Satin exposed carbon'], smooth=True, mirror_x=False, cap_ends=True))

    # 3. Raked Windshield Glass + A-Pillars + Black Upper/Lower Cowl Trim + Twin Wipers
    ws_g = []
    for i in range(ny // 2 + 1):
        u = i / (ny // 2)
        y = -1.04 + (-0.15 - (-1.04)) * u
        zr = roof_z(y)
        wr = cabin_base_half_w(y) * (1.0 - u) + roof_half_w(y) * u
        ws_g.append([(wr*(j/nx), y + 0.055*((j/nx)**2)*(1.0 - 0.4*u), zr - 0.024*(j/nx)**2) for j in range(nx + 1)])
    obs.append(build_obj_from_grid("V6_CABIN_WindshieldGlass", ws_g, mats['Dark laminated glass'], smooth=True, mirror_x=True, flip=True))

    # A-pillar flush structural frame
    ap_rings = []
    for i in range(10):
        u = i / 9.0
        y = -1.04 + (-0.12 - (-1.04)) * u
        z = roof_z(y) - 0.020
        x = (cabin_base_half_w(y)*(1-u) + roof_half_w(y)*u) + 0.004
        yc = y + 0.050*(1.0 - 0.4*u)
        ap_rings.append([(x+0.015, yc, z+0.010), (x-0.024, yc, z+0.014), (x-0.028, yc+0.024, z-0.014), (x+0.010, yc+0.024, z-0.016)])
    obs.append(build_closed_tube_strip("V6_CABIN_APillar", ap_rings, mats['Satin exposed carbon'], smooth=True, mirror_x=True, cap_ends=True))

    # Windshield cowl black trim + twin wipers (omit wipers in far LOD)
    cowl_g = [[(0.76*(j/8.0), -1.04 + 0.05*(j/8.0)**2, 0.875 - 0.015*(j/8.0)**2),
               (0.76*(j/8.0), -0.96 + 0.05*(j/8.0)**2, 0.908 - 0.015*(j/8.0)**2)] for j in range(9)]
    obs.append(build_obj_from_grid("V6_CABIN_WindshieldCowlTrim", cowl_g, mats['Satin exposed carbon'], smooth=True, mirror_x=True, flip=True))
    if lod_name != 'far':
        # The old flat strips crossed the curved windshield and sat nearly
        # parallel to it, which z-fights. Rebuild each blade on the glass and
        # offset it >= 2.5 mm along the outward normal.
        from mathutils import Vector
        from mathutils.bvhtree import BVHTree
        glass = next(o for o in obs if o.name == 'V6_CABIN_WindshieldGlass')
        mw = glass.matrix_world
        gverts = [mw @ v.co for v in glass.data.vertices]
        glass.data.calc_loop_triangles()
        gtris = []
        gidx = []
        for t in glass.data.loop_triangles:
            pts = [gverts[i] for i in t.vertices]
            n = (pts[1] - pts[0]).cross(pts[2] - pts[0])
            if n.length > 1e-12:
                n.normalize()
            if n.y > 0:
                n = -n
            gtris.append(n)
            gidx.append(tuple(t.vertices))
        gtree = BVHTree.FromPolygons([tuple(v) for v in gverts], gidx, all_triangles=True)

        def lift_off_glass(pt, gap=0.0028):
            loc, nor, idx, dist = gtree.find_nearest(Vector(pt))
            q = loc + gtris[idx] * gap
            return (q.x, q.y, q.z)

        for wi, (x0, x1) in enumerate([(0.02, 0.56), (-0.54, -0.02)]):
            # Subdivide along the blade so the chord cannot sag through the curved glass.
            nseg = 8
            w_g = []
            for k in range(nseg + 1):
                t = k / nseg
                x = x0 + (x1 - x0) * t
                ya = -0.975 + (-0.945 - (-0.975)) * t
                yb = -0.962 + (-0.932 - (-0.962)) * t
                za = 0.916 + (0.914 - 0.916) * t
                zb = 0.922 + (0.920 - 0.922) * t
                w_g.append([lift_off_glass((x, ya, za)), lift_off_glass((x, yb, zb))])
            obs.append(build_obj_from_grid(f"V6_CABIN_Wiper_{wi}", w_g, mats['Recessed intake'], smooth=False, mirror_x=False, flip=True))

    # 4. Separated Side Greenhouse: Front Door Glass + B-Pillar + Hofmeister-Kink Quarter Window + Black Window Trim!
    def side_glass_pt(y, v):
        z_bot = belt_z(y) - 0.012
        z_top = roof_z(y) - 0.022
        x_bot = min(cabin_base_half_w(y), side_x_profile(y, belt_z(y)) - 0.014)
        x_top = roof_half_w(y)
        z = z_bot + (z_top - z_bot) * v
        x = x_bot * (1.0 - v) + x_top * v + 0.022 * math.sin(v * math.pi)
        return (x, y, z)

    # 4A. Front door side window (Y from -0.98 to B-pillar at Y = +0.46)
    n_fw = max(8, int(round(14 * lod_scale)))
    fw_g = [[side_glass_pt(-0.98 + (0.46 - (-0.98))*(i/n_fw), j/4.0) for j in range(5)] for i in range(n_fw + 1)]
    obs.append(build_obj_from_grid("V6_CABIN_SideWindow_Front", fw_g, mats['Dark laminated glass'], smooth=True, mirror_x=True))

    # 4B. Angled B-Pillar Divider (Y from +0.44 at beltline, raked forward to +0.56 at roof)
    bp_g = []
    for i in range(3):
        u = i / 2.0
        col = []
        for j in range(5):
            v = j / 4.0
            y = (0.44 + 0.07 * u) + 0.09 * v  # raked B-pillar!
            x, _, z = side_glass_pt(y, v)
            col.append((x + 0.005, y, z))
        bp_g.append(col)
    obs.append(build_obj_from_grid("V6_CABIN_BPillar", bp_g, mats['Satin exposed carbon'], smooth=True, mirror_x=True))

    # 4C. Rear Quarter Window with Signature BMW Hofmeister Kink (Y from +0.51 to +1.08, kinking forward at lower rear!)
    n_qw = max(6, int(round(10 * lod_scale)))
    qw_g = []
    for i in range(n_qw + 1):
        u = i / n_qw
        col = []
        for j in range(5):
            v = j / 4.0
            y_start = 0.51 + 0.09 * v
            # Iconic Hofmeister kink: rear edge sweeps back to +1.10 at mid-height, then kinks cleanly forward at lower corner!
            y_end = 0.94 + 0.16 * math.sin(v * math.pi * 0.85) - 0.08 * ((1.0 - v) ** 2.2)
            y = y_start + (y_end - y_start) * u
            col.append(side_glass_pt(y, v))
        qw_g.append(col)
    obs.append(build_obj_from_grid("V6_CABIN_QuarterWindow_Hofmeister", qw_g, mats['Dark laminated glass'], smooth=True, mirror_x=True))

    # 4D. Black Window Frame Trim & Hofmeister Kink Surround Molding (黑色窗框飾條 + 後三角窗飾條!)
    # Upper roof-rail trim + lower beltline molding + Hofmeister kink rear C-trim
    trim_up = []
    trim_lo = []
    for i in range(16):
        u = i / 15.0
        y = -0.98 + (1.12 - (-0.98)) * u
        x_u, _, z_u = side_glass_pt(y, 0.98)
        x_u2, _, z_u2 = side_glass_pt(y, 0.92)
        trim_up.append([(x_u + 0.0085, y, z_u + 0.005), (x_u2 + 0.0085, y, z_u2)])
        x_l, _, z_l = side_glass_pt(y, 0.0)
        x_l2, _, z_l2 = side_glass_pt(y, 0.07)
        trim_lo.append([(x_l + 0.007, y, z_l - 0.004), (x_l2 + 0.007, y, z_l2)])
    obs.append(build_obj_from_grid("V6_CABIN_WindowTrim_Upper", trim_up, mats['Satin exposed carbon'], smooth=True, mirror_x=True))
    obs.append(build_obj_from_grid("V6_CABIN_WindowTrim_Lower", trim_lo, mats['Satin exposed carbon'], smooth=True, mirror_x=True))

    # Hofmeister kink sculpted rear quarter trim surround
    hk_rings = []
    for j in range(9):
        v = j / 8.0
        y = 0.94 + 0.16 * math.sin(v * math.pi * 0.85) - 0.08 * ((1.0 - v) ** 2.2)
        x, _, z = side_glass_pt(y, v)
        hk_rings.append([(x+0.009, y-0.014, z), (x+0.009, y+0.024, z), (x-0.006, y+0.024, z), (x-0.006, y-0.014, z)])
    obs.append(build_closed_tube_strip("V6_CABIN_HofmeisterTrim", hk_rings, mats['Satin exposed carbon'], smooth=True, mirror_x=True, cap_ends=True))

    # Rear C-pillar inner structural panel behind quarter window (closes greenhouse cleanly to Y=+1.85)
    # Same side-glass surface as the quarter window near Y=0.98. Inset the inner
    # panel so it sits >= 2 mm inboard and cannot z-fight the glass.
    c_fill = []
    for i in range(9):
        col = []
        for j in range(5):
            x, y, z = side_glass_pt(0.98 + (1.85 - 0.98)*(i/8.0), j/4.0)
            col.append((x - 0.0035, y, z))
        c_fill.append(col)
    obs.append(build_obj_from_grid("V6_CABIN_CPillarInnerPanel", c_fill, mats['Satin exposed carbon'], smooth=True, mirror_x=True))

    # 5. Fastback Rear Glass Hatch + Stepped Black-Glass Engine Louvers & Cooling Vents (階梯式黑玻璃百葉與散熱柵!)
    # Central fastback rear glass hatch (Y in [1.02, 1.98], |X| up to 0.78*roof_half_w)
    rg_g = []
    for i in range(ny // 2 + 1):
        u = i / (ny // 2)
        y = 1.02 + (1.98 - 1.02) * u
        zr, wr = roof_z(y), roof_half_w(y) * 1.01
        rg_g.append([(wr*(j/nx), y, zr - 0.018*(j/nx)**2) for j in range(nx + 1)])
    obs.append(build_obj_from_grid("V6_CABIN_RearGlassHatch", rg_g, mats['Dark laminated glass'], smooth=True, mirror_x=True, flip=True))

    # Dark liner 6 mm under the rear glass, on every LOD. The compare render
    # draws glass at alpha 0.55, and without this liner the pale windshield and
    # world show through, so the thin louvers read as wide pale boards.
    liner = []
    for i in range(ny // 2 + 1):
        u = i / (ny // 2)
        # Start behind the roof rear edge (y=1.05) and stop before the deck,
        # and inset the sides so the liner does not cross the C-pillar panel.
        y = 1.056 + (1.972 - 1.056) * u
        zr, wr = roof_z(y), roof_half_w(y) * 1.01
        liner.append([(wr * 0.955 * (j / nx), y, zr - 0.018 * (j / nx) ** 2 - 0.006) for j in range(nx + 1)])
    obs.append(build_obj_from_grid("V6_CABIN_RearGlassLiner", liner, mats['Satin exposed carbon'], smooth=True, mirror_x=True, flip=True))

    # Stepped black-glass louvers integrated into the rear glass: each slat follows the
    # glass crown, front lip raised ~9 mm, rear edge flush with the glass, ends tapered
    # and tucked into the glass beside the buttress channel (no floating parallel boards).
    def glass_z(y, x):
        wr = roof_half_w(y) * 1.01
        v = clamp(abs(x) / max(wr, 1e-4), 0.0, 1.0)
        return roof_z(y) - 0.018 * v * v
    n_louvers = 5
    nlx = max(10, int(round(16 * lod_scale)))
    for li in range(n_louvers):
        y0 = 1.12 + li * 0.158
        hw = min(roof_half_w(y0), roof_half_w(y0 + 0.012)) * 0.86
        grid = []
        for j in range(nlx + 1):
            s = -1.0 + 2.0 * j / nlx
            edge = smoothstep(0.62, 1.0, abs(s))
            x = hw * s
            # Pinch the strip toward its centreline at the ends so it fades into
            # the glass. Keep front edge ahead of rear edge (no crossed triangles).
            depth = 0.011 * (1.0 - 0.82 * edge)
            ya = y0 + 0.022 * edge * edge
            yb = ya + max(depth, 0.0016)
            ym = 0.5 * (ya + yb)
            lift = 0.0004 * (1.0 - edge)
            # Keep the louver a thin line, but lift it >= 2 mm off the rear glass.
            zf = glass_z(ya, x) + 0.0027 + lift
            zm = glass_z(ym, x) + 0.0026 + 0.4 * lift
            zr_ = glass_z(yb, x) + 0.0025
            grid.append([(x, ya, zf), (x, ym, zm), (x, yb, zr_)])
        obs.append(build_obj_from_grid(f"V6_CABIN_RearLouver_{li}", grid, mats['Painted panel gap'], smooth=True, mirror_x=False, flip=True))

    # Side Rear Cooling Vent Grilles flanking the rear glass hatch (散熱柵!)
    for side_idx in range(6):
        y0 = 1.08 + side_idx * 0.125
        y1 = y0 + 0.085
        x_in = roof_half_w(y0) * 0.84
        x_out = roof_half_w(y0) * 1.02
        z0 = roof_z(y0) - 0.016
        z1 = roof_z(y1) - 0.016
        # Lift the side grilles so they do not sit coplanar with the rear glass.
        vg = [[(x_in, y0, z0 + 0.0073), (x_out, y0, z0 + 0.0003)],
              [(x_in, y1, z1 + 0.0073), (x_out, y1, z1 + 0.0003)]]
        obs.append(build_obj_from_grid(f"V6_CABIN_RearCoolingVent_{side_idx}", vg, mats['Recessed intake'], smooth=False, mirror_x=True, flip=True))

    return obs


def build_lhd_interior(mats, lod_name='near'):
    """Build full LHD Interior (INTERIOR_*, steering wheel strictly on +X).
    Omitted on far LOD (keeps lightweight dark backing tub only)."""
    obs = []

    # Lightweight dark cabin floor/tub (present on ALL LODs so glass never looks hollow)
    tub_g = []
    for i in range(10):
        y = -0.92 + (1.72 - (-0.92)) * (i / 9.0)
        xw = cabin_base_half_w(y) - 0.09
        tub_g.append([(0.0, y, 0.22), (xw, y, 0.22), (xw, y, 0.52), (0.0, y, 0.52)])
    obs.append(build_obj_from_grid("V6_CABIN_InteriorFloorTub", tub_g, mats['Cockpit charcoal upholstery'], smooth=False, mirror_x=True, flip=True))

    if lod_name == 'far':
        return obs

    # 1. Sweeping Layered BMW i8 Dashboard (儀表台, Y in [-0.90, -0.52], Z in [0.62, 0.86])
    dash_g = []
    for i in range(7):
        u = i / 6.0
        y = -0.90 + 0.36 * u
        xw = 0.72 - 0.03 * u
        z_top = 0.855 - 0.065 * (u ** 1.3)
        dash_g.append([(xw * (j / 6.0), y, z_top - 0.025 * ((j / 6.0) ** 2)) for j in range(7)])
    obs.append(build_obj_from_grid("INTERIOR_Dashboard_Upper", dash_g, mats['Cockpit charcoal upholstery'], smooth=True, mirror_x=True, flip=True))

    # Driver-side sculpted gauge hood on +X (LHD!)
    hood_rings = []
    for k in range(5):
        u = k / 4.0
        y = -0.78 + 0.20 * u
        cx = +0.34
        hood_rings.append([
            (cx - 0.16, y, 0.81), (cx - 0.14, y, 0.90),
            (cx + 0.14, y, 0.90), (cx + 0.16, y, 0.81),
        ])
    obs.append(build_closed_tube_strip("INTERIOR_DriverGaugeHood_LHD", hood_rings, mats['Cockpit charcoal upholstery'], smooth=True, mirror_x=False, cap_ends=True))
    # Digital instrument cluster screen on +X
    ic_g = [[(+0.21, -0.60, 0.815), (+0.21, -0.61, 0.885)], [(+0.47, -0.60, 0.815), (+0.47, -0.61, 0.885)]]
    obs.append(build_obj_from_grid("INTERIOR_InstrumentCluster_LHD", ic_g, mats['Dark laminated glass'], smooth=False, mirror_x=False))

    # 2. Freestanding Central iDrive Infotainment Screen (中控螢幕, X in [-0.135, +0.135], Y=-0.56, Z in [0.84, 0.955])
    scr_rings = [
        [(-0.138, -0.575, 0.840), (0.138, -0.575, 0.840), (0.138, -0.575, 0.955), (-0.138, -0.575, 0.955)],
        [(-0.138, -0.555, 0.840), (0.138, -0.555, 0.840), (0.138, -0.555, 0.955), (-0.138, -0.555, 0.955)],
    ]
    obs.append(build_closed_tube_strip("INTERIOR_Infotainment_Housing", scr_rings, mats['Machined metal'], smooth=False, mirror_x=False, cap_ends=True))
    obs.append(build_obj_from_grid("INTERIOR_Infotainment_Display",
                                   [[(-0.128, -0.553, 0.848), (-0.128, -0.553, 0.947)], [(0.128, -0.553, 0.848), (0.128, -0.553, 0.947)]],
                                   mats['Dark laminated glass'], smooth=False, mirror_x=False))

    # 3. Sweeping Center Console Tunnel (中控台通道, Y in [-0.60, +0.65])
    con_rings = []
    for k in range(7):
        u = k / 6.0
        y = -0.60 + 1.25 * u
        zt = 0.64 - 0.14 * u
        hw = 0.135 - 0.025 * u
        con_rings.append([(-hw, y, 0.24), (hw, y, 0.24), (hw*0.85, y, zt), (-hw*0.85, y, zt)])
    obs.append(build_closed_tube_strip("INTERIOR_CenterConsole", con_rings, mats['Satin exposed carbon'], smooth=True, mirror_x=False, cap_ends=True))

    # 4. Twin Sport Bucket Seats (雙桶椅, X = ±0.35, Y in [-0.15, +0.48])
    def make_bucket_seat(tag, cx):
        # Seat cushion base
        cush_rings = []
        for k in range(5):
            u = k / 4.0
            y = -0.18 + 0.42 * u
            z_b = 0.28 + 0.02 * (1 - u)
            z_t = 0.40 + 0.03 * (1 - u)
            cush_rings.append([(cx-0.23, y, z_b), (cx+0.23, y, z_b), (cx+0.24, y, z_t+0.04), (cx+0.14, y, z_t), (cx-0.14, y, z_t), (cx-0.24, y, z_t+0.04)])
        obs.append(build_closed_tube_strip(f"INTERIOR_SeatCushion_{tag}", cush_rings, mats['Cockpit charcoal upholstery'], smooth=True, mirror_x=False, cap_ends=True))

        # Sculpted sport backrest + integrated headrest (raked back from Z=0.40 to Z=1.08)
        back_rings = []
        for k in range(7):
            u = k / 6.0
            z = 0.40 + 0.68 * u
            y = 0.20 + 0.26 * (u ** 1.15)
            # Taper gracefully into sporty headrest at top!
            hw = 0.23 * (1.0 - 0.48 * smoothstep(0.55, 1.0, u))
            thick = 0.085 * (1.0 - 0.30 * u)
            back_rings.append([
                (cx - hw, y - thick*0.4, z), (cx + hw, y - thick*0.4, z),
                (cx + hw*0.9, y + thick*0.6, z), (cx - hw*0.9, y + thick*0.6, z),
            ])
        obs.append(build_closed_tube_strip(f"INTERIOR_SeatBack_{tag}", back_rings, mats['Cockpit charcoal upholstery'], smooth=True, mirror_x=False, cap_ends=True))

        # Contrast sport center seat insert (Cockpit seat inserts material!)
        ins_g = []
        for k in range(6):
            u = k / 5.0
            z = 0.44 + 0.56 * u
            y = 0.195 + 0.25 * (u ** 1.15) - 0.036
            hw = 0.13 * (1.0 - 0.35 * smoothstep(0.55, 1.0, u))
            ins_g.append([(cx - hw, y, z), (cx + hw, y, z)])
        obs.append(build_obj_from_grid(f"INTERIOR_SeatInsert_{tag}", ins_g, mats['Cockpit seat inserts'], smooth=True, mirror_x=False))

    make_bucket_seat("Driver_LHD", +0.35)
    make_bucket_seat("Passenger", -0.35)

    # 5. Detailed LHD 3-Spoke Sport Steering Wheel on +X (X=+0.34, Y=-0.34, Z=0.78)
    cx, cy, cz, tilt = +0.34, -0.34, 0.78, math.radians(22.0)
    R_sw, r_sw = 0.168, 0.019
    ns_r = 24 if lod_name == 'near' else 16
    ns_t = 8 if lod_name == 'near' else 6
    sw_v, sw_f = [], []
    for i in range(ns_r):
        th = i * 2.0 * math.pi / ns_r
        for j in range(ns_t):
            ph = j * 2.0 * math.pi / ns_t
            rad = R_sw + r_sw * math.cos(ph)
            lx, lz, ly = rad * math.cos(th), rad * math.sin(th), r_sw * math.sin(ph)
            sw_v.append((cx + lx, cy + ly*math.cos(tilt) - lz*math.sin(tilt), cz + ly*math.sin(tilt) + lz*math.cos(tilt)))
    for i in range(ns_r):
        i2 = (i + 1) % ns_r
        for j in range(ns_t):
            j2 = (j + 1) % ns_t
            sw_f.append((i*ns_t+j, i2*ns_t+j, i2*ns_t+j2, i*ns_t+j2))
    me = bpy.data.meshes.new("INTERIOR_SteeringWheel_LHD")
    me.from_pydata(sw_v, [], sw_f); me.update()
    ob_sw = bpy.data.objects.new("INTERIOR_SteeringWheel_LHD", me)
    bpy.context.collection.objects.link(ob_sw)
    ob_sw.data.materials.append(mats['Cockpit charcoal upholstery'])
    for p in me.polygons: p.use_smooth = True
    obs.append(ob_sw)

    # Steering wheel central hub + 3 metallic spokes + steering column (all strictly on +X!)
    hub_rings = []
    for k, ly in enumerate((-0.025, +0.025)):
        ring = []
        for s in range(10):
            a = s * 2.0 * math.pi / 10.0
            lx, lz = 0.055 * math.cos(a), 0.055 * math.sin(a)
            ring.append((cx + lx, cy + ly*math.cos(tilt) - lz*math.sin(tilt), cz + ly*math.sin(tilt) + lz*math.cos(tilt)))
        hub_rings.append(ring)
    obs.append(build_closed_tube_strip("INTERIOR_SteeringHub_LHD", hub_rings, mats['Cockpit charcoal upholstery'], smooth=True, mirror_x=False, cap_ends=True))

    for sp_i, ang_deg in enumerate((0.0, 180.0, 270.0)):
        a = math.radians(ang_deg)
        ca, sa = math.cos(a), math.sin(a)
        px, pz = -sa * 0.016, ca * 0.016
        sp_rings = []
        for r_cur in (0.048, R_sw - 0.008):
            ring = []
            for dx, dz, dy in ((-px, -pz, -0.010), (px, pz, -0.010), (px, pz, 0.010), (-px, -pz, 0.010)):
                lx = r_cur * ca + dx; lz = r_cur * sa + dz
                ring.append((cx + lx, cy + dy*math.cos(tilt) - lz*math.sin(tilt), cz + dy*math.sin(tilt) + lz*math.cos(tilt)))
            sp_rings.append(ring)
        obs.append(build_closed_tube_strip(f"INTERIOR_SteeringSpoke_{sp_i}_LHD", sp_rings, mats['Machined metal'], smooth=True, mirror_x=False, cap_ends=True))

    # Steering column into dashboard
    col_rings = []
    for ly in (-0.26, -0.02):
        ring = [(cx + 0.032*math.cos(s*2*math.pi/8), cy + ly*math.cos(tilt) - 0.032*math.sin(s*2*math.pi/8)*math.sin(tilt),
                 cz + ly*math.sin(tilt) + 0.032*math.sin(s*2*math.pi/8)*math.cos(tilt)) for s in range(8)]
        col_rings.append(ring)
    obs.append(build_closed_tube_strip("INTERIOR_SteeringColumn_LHD", col_rings, mats['Satin exposed carbon'], smooth=True, mirror_x=False, cap_ends=True))

    return obs
