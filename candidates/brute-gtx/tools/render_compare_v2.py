#!/usr/bin/env python3
"""
Same-camera, same-light comparison renders for BRUTE GTX (slot 21) v2:
  - v1 vs v2: front34, rear34, side
  - baseline vs v2: front34, rear34
  - close-up sheet (v1 vs v2): front headlamp + hood seam, door handle + seams + fuel door, rear taillight + trunk seam
"""
import sys
from pathlib import Path
import bpy
from mathutils import Vector

BASELINE_GLB = Path("/workspace/tianshi/brute-gtx/source/BRUTE-GTX.glb")
V1_GLB = Path("/workspace/tianshi/private-handoff/brute-gtx/v1-appearance/BRUTE-GTX-v1.glb")
V2_GLB = Path("/workspace/tianshi/private-handoff/brute-gtx/v2-body-seams-lamps/BRUTE-GTX-v2.glb")
OUT_DIR = Path("/workspace/tianshi/brute-gtx/git-wt/candidates/brute-gtx/renders")
TMP_DIR = Path("/workspace/tianshi/brute-gtx/work/v2_renders_tmp")

MAT_PBR = {
    "BRUTE GTX · pearl": ((0.58, 0.058, 0.036, 1.0), 0.65, 0.19, 0.55),
    "Tinted glass": ((0.008, 0.016, 0.035, 1.0), 0.18, 0.08, 0.65),
    "Satin black": ((0.012, 0.016, 0.023, 1.0), 0.42, 0.28, 0.20),
    "Carbon": ((0.021, 0.024, 0.036, 1.0), 0.48, 0.26, 0.36),
    "Seals": ((0.004, 0.004, 0.006, 1.0), 0.0, 0.56, 0.0),
    "Chrome": ((0.72, 0.79, 0.87, 1.0), 0.98, 0.14, 0.0),
    "Forged alloy": ((0.33, 0.345, 0.37, 1.0), 0.93, 0.23, 0.33),
    "LED": ((0.70, 0.92, 1.0, 1.0), 0.14, 0.11, 0.0),
    "Tail LED": ((1.0, 0.012, 0.004, 1.0), 0.20, 0.17, 0.40),
    "Tyre": ((0.014, 0.015, 0.018, 1.0), 0.0, 0.54, 0.0),
    "Stripes": ((0.95, 0.06, 0.008, 1.0), 0.42, 0.19, 0.54),
    "Signal": ((1.0, 0.20, 0.014, 1.0), 0.15, 0.24, 0.0),
    "Housing": ((0.010, 0.015, 0.020, 1.0), 0.43, 0.12, 0.32),
    "Projector": ((0.05, 0.11, 0.20, 1.0), 0.67, 0.09, 0.53),
    "Inlet": ((0.003, 0.004, 0.006, 1.0), 0.18, 0.58, 0.0),
    "Interior matte": ((0.008, 0.008, 0.011, 1.0), 0.0, 0.58, 0.0),
    "Diffuser": ((0.023, 0.024, 0.027, 1.0), 0.14, 0.54, 0.0),
    "Plate": ((0.008, 0.010, 0.014, 1.0), 0.28, 0.44, 0.0),
    "Plate frame": ((0.38, 0.405, 0.438, 1.0), 0.76, 0.265, 0.0),
    "BRUTE GTX · Registration": ((0.008, 0.012, 0.022, 1.0), 0.16, 0.23, 0.0),
}

SHOTS_MAIN = {
    "front34": (Vector((3.75, -5.40, 1.52)), Vector((0.0, -0.15, 0.52)), 42.0),
    "rear34":  (Vector((-3.70, 5.25, 1.48)), Vector((0.0, 0.05, 0.54)), 42.0),
    "side":    (Vector((6.80, -0.12, 0.88)), Vector((0.0, -0.12, 0.54)), 44.0),
}

SHOTS_CLOSEUP = {
    "cu_front_lamp": (Vector((1.65, -3.70, 0.92)), Vector((0.62, -2.40, 0.62)), 62.0),
    "cu_door_fuel":  (Vector((2.70, +0.35, 1.05)), Vector((1.05, +0.35, 0.68)), 58.0),
    "cu_rear_lamp":  (Vector((1.75, +3.65, 1.02)), Vector((0.62, +2.25, 0.72)), 60.0),
}


def calibrate_mats():
    for m in bpy.data.materials:
        key = m.name.split(".")[0]
        for k in MAT_PBR:
            if m.name == k or m.name.startswith(k + "."):
                key = k
                break
        if key not in MAT_PBR or not m.node_tree:
            continue
        bsdf = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if not bsdf:
            continue
        col, met, rough, coat = MAT_PBR[key]
        bsdf.inputs["Base Color"].default_value = col
        bsdf.inputs["Metallic"].default_value = met
        bsdf.inputs["Roughness"].default_value = rough
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = coat
        if key == "Tinted glass":
            if "Alpha" in bsdf.inputs:
                bsdf.inputs["Alpha"].default_value = 0.42
            if "Transmission Weight" in bsdf.inputs:
                bsdf.inputs["Transmission Weight"].default_value = 0.62
        if key == "LED" and "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = (0.75, 0.94, 1.0, 1.0)
            bsdf.inputs["Emission Strength"].default_value = 2.8
        elif key == "Tail LED" and "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = (1.0, 0.02, 0.01, 1.0)
            bsdf.inputs["Emission Strength"].default_value = 2.4
        elif key == "Signal" and "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = (1.0, 0.22, 0.01, 1.0)
            bsdf.inputs["Emission Strength"].default_value = 1.8


def setup_studio(scene, width, height, samples):
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 3
    scene.cycles.transmission_bounces = 4
    scene.cycles.transparent_max_bounces = 4
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.image_settings.file_format = 'PNG'
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'None'
    scene.view_settings.exposure = 0.15

    w = bpy.data.worlds.new("StudioWorld")
    scene.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.045, 0.052, 0.068, 1.0)
        bg.inputs["Strength"].default_value = 0.85

    bpy.ops.mesh.primitive_plane_add(size=36.0, location=(0.0, 0.0, -0.002))
    fl = bpy.context.active_object
    fmat = bpy.data.materials.new("StudioFloor")
    fmat.use_nodes = True
    fbsdf = next(n for n in fmat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    fbsdf.inputs["Base Color"].default_value = (0.028, 0.032, 0.040, 1.0)
    fbsdf.inputs["Metallic"].default_value = 0.25
    fbsdf.inputs["Roughness"].default_value = 0.28
    fl.data.materials.append(fmat)

    def add_area(name, loc, target, energy, sx, sy, color):
        ld = bpy.data.lights.new(name, type='AREA')
        ld.energy = energy
        ld.shape = 'RECTANGLE'
        ld.size = sx
        ld.size_y = sy
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (target - loc).to_track_quat('-Z', 'Y').to_euler()

    add_area("KeyTop", Vector((2.5, -2.2, 5.2)), Vector((0.0, -0.2, 0.6)), 900.0, 5.0, 2.2, (0.95, 0.97, 1.0))
    add_area("FillSide", Vector((-4.5, 1.0, 3.2)), Vector((0.0, 0.0, 0.6)), 550.0, 4.5, 1.4, (0.85, 0.92, 1.0))
    add_area("RimFront", Vector((0.5, -6.0, 1.8)), Vector((0.0, -1.5, 0.5)), 380.0, 5.0, 0.8, (0.88, 0.94, 1.0))
    add_area("RimRear", Vector((-0.5, 6.2, 2.0)), Vector((0.0, 1.5, 0.6)), 420.0, 5.0, 0.8, (0.92, 0.94, 1.0))

    cd = bpy.data.cameras.new("Cam")
    co = bpy.data.objects.new("Cam", cd)
    scene.collection.objects.link(co)
    scene.camera = co
    return co


def render_set(glb_path: Path, tag: str, shots: dict, width=720, height=420, samples=20):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(glb_path))
    calibrate_mats()
    scene = bpy.context.scene
    cam = setup_studio(scene, width, height, samples)
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    for name, (loc, target, lens) in shots.items():
        cam.location = loc
        cam.data.lens = lens
        cam.rotation_euler = (target - loc).to_track_quat('-Z', 'Y').to_euler()
        scene.render.filepath = str(TMP_DIR / f"{tag}_{name}.png")
        bpy.ops.render.render(write_still=True)


def main():
    render_set(BASELINE_GLB, "base", {"front34": SHOTS_MAIN["front34"], "rear34": SHOTS_MAIN["rear34"]})
    render_set(V1_GLB, "v1", {**SHOTS_MAIN, **SHOTS_CLOSEUP})
    render_set(V2_GLB, "v2", {**SHOTS_MAIN, **SHOTS_CLOSEUP})
    print("V2_RENDERS_DONE")


if __name__ == "__main__":
    main()
