#!/usr/bin/env python3
"""Low-sample single-threaded comparison renders for BMW E92 M3 Milestone 8 (15 deg front, front 3/4, straight rear, top, ortho side)."""
import argparse, sys
from pathlib import Path
import bpy
from mathutils import Vector

VIEWS = {
    "front34":     ((-4.30, -4.35, 1.48), (0.0,  0.00, 0.72), 45),
    "front_15deg": ((-1.55, -5.65, 0.88), (0.0, -0.45, 0.62), 62),
    "rear":        (( 0.00,  5.90, 0.92), (0.0,  0.00, 0.68), 55),
    "top":         (( 0.00,  0.12, 7.60), (0.0,  0.12, 0.60), 55),
}

def setup_studio(transparent_bg=False):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 16
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 960
    scene.render.resolution_y = 580
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = transparent_bg
    scene.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.12, 0.14, 0.17, 1.0)
        bg.inputs[1].default_value = 0.78

    if not transparent_bg:
        bpy.ops.mesh.primitive_plane_add(size=40.0, location=(0.0, 0.0, -0.002))
        floor = bpy.context.active_object
        floor.name = "StudioFloor"
        fm = bpy.data.materials.new("StudioFloorMat")
        fm.use_nodes = True
        bsdf = fm.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value = (0.10, 0.11, 0.13, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.78
        floor.data.materials.append(fm)

    def add_area(name, loc, target, energy, size, color=(1.0, 1.0, 1.0)):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

    add_area("KeyLight",  (-4.8, -3.5, 4.6), (0.0, 0.0, 0.7), 1900, 2.8, (1.0, 0.98, 0.95))
    add_area("FillLight", ( 5.5, -3.0, 3.6), (0.0, 0.0, 0.7),  520, 4.8, (0.86, 0.92, 1.0))
    add_area("RimLight",  ( 1.5,  5.8, 4.2), (0.0, 0.0, 0.8),  980, 3.2, (0.95, 0.97, 1.0))

    cam_d = bpy.data.cameras.new("CompareCam")
    cam_o = bpy.data.objects.new("CompareCam", cam_d)
    scene.collection.objects.link(cam_o)
    scene.camera = cam_o
    return scene, cam_o, cam_d

def render_blend(blend_path: Path, out_dir: Path, prefix: str, views, do_ortho: bool):
    out_dir.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(blend_path))
    scene, cam_o, cam_d = setup_studio(transparent_bg=False)
    for vname in views:
        loc, target, lens = VIEWS[vname]
        cam_d.type = "PERSP"
        cam_d.lens = lens
        cam_o.location = loc
        if vname == "top":
            # Point straight down (-Z) with car nose (-Y) pointing right (+X on screen) or up!
            cam_o.rotation_euler = (0.0, 0.0, -1.5707963)
        else:
            cam_o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(out_dir / f"{prefix}_{vname}.png")
        bpy.ops.render.render(write_still=True)

    if do_ortho:
        bpy.ops.wm.open_mainfile(filepath=str(blend_path))
        scene, cam_o, cam_d = setup_studio(transparent_bg=True)
        scene.render.resolution_x = 1320
        scene.render.resolution_y = 420
        cam_d.type = "ORTHO"
        cam_d.ortho_scale = 5.10
        cam_o.location = (-8.0, 0.12, 0.72)
        cam_o.rotation_euler = (Vector((0.0, 0.12, 0.72)) - Vector((-8.0, 0.12, 0.72))).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(out_dir / f"{prefix}_side_ortho.png")
        bpy.ops.render.render(write_still=True)

def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--blend", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--prefix", required=True)
    ap.add_argument("--views", default="front34,front_15deg,rear,top")
    ap.add_argument("--ortho", action="store_true")
    a = ap.parse_args(argv)
    render_blend(a.blend, a.out, a.prefix, a.views.split(","), a.ortho)

if __name__ == "__main__":
    main()
