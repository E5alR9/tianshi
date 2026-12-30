#!/usr/bin/env python3
"""Render modest same-camera, same-light before/after comparisons for near & far."""
import argparse, sys
from pathlib import Path
import bpy
from mathutils import Vector

def setup_scene():
    sc = bpy.context.scene
    bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 0, -0.002))
    o = bpy.context.object
    m = bpy.data.materials.new("studio_floor")
    m.diffuse_color = (0.09, 0.095, 0.103, 1)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.09, 0.095, 0.103, 1)
    bsdf.inputs["Roughness"].default_value = 0.46
    o.data.materials.append(m)
    if sc.world is None:
        sc.world = bpy.data.worlds.new("World")
    sc.world.use_nodes = False
    sc.world.color = (0.24, 0.25, 0.27)

    def area(name, p, s, power, target=(0, 0, 0.65)):
        bpy.ops.object.light_add(type="AREA", location=p)
        lo = bpy.context.object
        lo.name = name
        lo.data.energy = power
        lo.data.shape = "RECTANGLE"
        lo.data.size = s
        lo.data.size_y = s * 0.6
        lo.rotation_euler = (Vector(target) - lo.location).to_track_quat("-Z", "Y").to_euler()

    area("Key", (4.2, -3.8, 4.5), 5.0, 2000)
    area("Fill", (-4.0, -1.0, 3.0), 5.0, 1100)
    area("Rim", (0.5, 5.0, 4.0), 4.0, 1600)
    area("Top", (0.0, 0.0, 6.0), 4.0, 900)

    bpy.ops.object.camera_add()
    cam = bpy.context.object
    sc.camera = cam
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 16
    sc.cycles.use_denoising = False
    sc.render.resolution_x = 760
    sc.render.resolution_y = 440
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.threads_mode = "FIXED"
    sc.render.threads = 4
    return sc, cam

def render_views(blend_path: Path, out_dir: Path, prefix: str, views, hide_glass_on=()):
    bpy.ops.wm.open_mainfile(filepath=str(blend_path))
    sc, cam = setup_scene()
    for name, loc, target, lens in views:
        hide = name in hide_glass_on
        for o in bpy.data.objects:
            if o.type == "MESH" and (int(o.get("role", 0)) in (2, 4) or "roof" in o.name.lower()):
                o.hide_render = hide
        cam.location = Vector(loc)
        cam.data.lens = lens
        cam.rotation_euler = (Vector(target) - cam.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = str(out_dir / f"{prefix}_{name}.png")
        bpy.ops.render.render(write_still=True)

def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--before", type=Path, required=True)
    ap.add_argument("--after", type=Path, required=True)
    ap.add_argument("--tmp", type=Path, required=True)
    a = ap.parse_args(argv)
    a.tmp.mkdir(parents=True, exist_ok=True)

    near_views = [
        ("3q", (4.5, -5.6, 2.0), (0.0, 0.0, 0.65), 55),
        ("side", (7.4, 0.1, 0.85), (0.0, 0.1, 0.65), 48),
        ("rear_wheel", (2.15, 0.85, 0.52), (0.72, 1.38, 0.38), 55),
        ("cabin", (0.0, 1.05, 1.65), (0.0, -0.35, 0.85), 35),
    ]
    far_views = [
        ("3q", (4.5, -5.6, 2.0), (0.0, 0.0, 0.65), 55),
        ("side", (7.4, 0.1, 0.85), (0.0, 0.1, 0.65), 48),
    ]
    render_views(a.before / "near.blend", a.tmp, "before_near", near_views, hide_glass_on=("cabin",))
    render_views(a.after / "near.blend",  a.tmp, "after_near",  near_views, hide_glass_on=("cabin",))
    render_views(a.before / "far.blend",  a.tmp, "before_far",  far_views)
    render_views(a.after / "far.blend",   a.tmp, "after_far",   far_views)

if __name__ == "__main__":
    main()
