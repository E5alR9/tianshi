#!/usr/bin/env python3
"""Lightweight single-threaded M4 vs M5 Cycles renders + OEM front-low 3/4 + ortho side blueprint."""
import argparse, sys
from pathlib import Path
import bpy
from mathutils import Vector

VIEWS = {
    "front34":     ((-4.65, -5.25, 1.55), (0.0, 0.08, 0.64), "PERSP", 40.0),
    "side":        (( 6.45,  0.10, 0.90), (0.0, 0.10, 0.66), "PERSP", 44.0),
    "rear34":      (( 4.55,  5.35, 1.60), (0.0, 0.10, 0.66), "PERSP", 40.0),
    "front_low34": ((-1.85, -5.50, 0.95), (0.0, -0.35, 0.58), "PERSP", 56.0),
    "ortho_side":  (( 6.00,  0.125, 0.72), (0.0, 0.125, 0.72), "ORTHO", 5.20),
}

def setup_studio(samples=12):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.cycles.transmission_bounces = 3
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 1
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.28, 0.30, 0.34, 1.0)
    bg.inputs["Strength"].default_value = 0.9

    bpy.ops.mesh.primitive_plane_add(size=40.0, location=(0.0, 0.0, 0.0))
    fl = bpy.context.active_object
    fl.name = "StudioFloor"
    fm = bpy.data.materials.new("StudioFloorMat")
    fm.use_nodes = True
    bsdf = fm.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.16, 0.17, 0.19, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.72
    fl.data.materials.append(fm)

    for name, loc, energy, size in (
        ("Key",  (-5.0, -5.0, 6.0), 1400.0, 4.5),
        ("Fill", ( 5.5, -2.5, 4.5),  850.0, 5.0),
        ("Rim",  ( 2.5,  5.5, 4.2),  950.0, 4.5),
    ):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.size = size
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector((0.0, 0.0, 0.65)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

    cd = bpy.data.cameras.new("Cam")
    co = bpy.data.objects.new("Cam", cd)
    bpy.context.collection.objects.link(co)
    scene.camera = co
    return scene, co, cd, fl

def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--blend", type=Path, required=True)
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--prefix", required=True)
    ap.add_argument("--views", nargs="+", default=["front34", "side", "rear34"])
    ap.add_argument("--samples", type=int, default=12)
    a = ap.parse_args(argv)
    a.out_dir.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(a.blend))
    scene, co, cd, fl = setup_studio(samples=a.samples)
    for v in a.views:
        loc, tgt, ctype, val = VIEWS[v]
        is_ortho = ctype == "ORTHO"
        scene.render.resolution_x = 1320 if is_ortho else 880
        scene.render.resolution_y = 420 if is_ortho else 540
        scene.render.film_transparent = is_ortho
        scene.render.image_settings.color_mode = "RGBA" if is_ortho else "RGB"
        fl.hide_render = is_ortho
        cd.type = ctype
        if is_ortho:
            cd.ortho_scale = val
        else:
            cd.lens = val
        co.location = loc
        co.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(a.out_dir / f"{a.prefix}_{v}.png")
        bpy.ops.render.render(write_still=True)

if __name__ == "__main__":
    main()
