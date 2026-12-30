#!/usr/bin/env python3
"""Compose M4 vs M5 comparison PNGs, exact blueprint overlay, and local OEM front-3/4 check."""
import argparse, shutil, subprocess
from pathlib import Path

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

def compose_pair(before_path: Path, after_path: Path, out_path: Path, title: str, left_lbl="BEFORE (M4)", right_lbl="AFTER (M5 Front Look)"):
    font_opt = f":fontfile={FONT}" if Path(FONT).exists() else ""
    safe_title = title.replace(":", "\\:").replace("'", "")
    vf = (
        f"[0:v]scale=880:540:force_original_aspect_ratio=decrease,pad=880:540:(ow-iw)/2:(oh-ih)/2:color=0x181a1e,"
        f"pad=iw+8:ih+44:0:44:color=0x181a1e,"
        f"drawtext=text='{left_lbl}'{font_opt}:x=16:y=14:fontsize=18:fontcolor=0xe6af6e[l];"
        f"[1:v]scale=880:540:force_original_aspect_ratio=decrease,pad=880:540:(ow-iw)/2:(oh-ih)/2:color=0x181a1e,"
        f"pad=iw:ih+44:0:44:color=0x181a1e,"
        f"drawtext=text='{right_lbl} - {safe_title}'{font_opt}:x=16:y=14:fontsize=18:fontcolor=0x7de19b[r];"
        f"[l][r]hstack=inputs=2"
    )
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(before_path), "-i", str(after_path), "-filter_complex", vf, "-frames:v", "1", str(out_path)],
        check=True,
    )

def compose_blueprint_overlay(ortho_path: Path, bp_path: Path, out_path: Path):
    font_opt = f":fontfile={FONT}" if Path(FONT).exists() else ""
    vf = (
        f"[0:v]scale=1193:366,pad=1320:420:68:28:color=white[bp];"
        f"[1:v]format=rgba,colorchannelmixer=aa=0.62[m5];"
        f"[bp][m5]overlay=0:0,pad=iw:ih+44:0:44:color=0x181a1e,"
        f"drawtext=text='M5 Orthographic Side Profile Overlaid on BMW E92 M3 Factory Blueprint (Exact Ground + 2761 mm WB Datum)'{font_opt}:x=16:y=14:fontsize=16:fontcolor=0x7de19b"
    )
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(bp_path), "-i", str(ortho_path), "-filter_complex", vf, "-frames:v", "1", str(out_path)],
        check=True,
    )

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--blueprint", type=Path, default=None)
    ap.add_argument("--oem-front", type=Path, default=None)
    ap.add_argument("--local-oem-out", type=Path, default=None)
    a = ap.parse_args()
    a.out_dir.mkdir(parents=True, exist_ok=True)
    specs = [
        ("near", "front34", "near Front 3/4"),
        ("near", "side",    "near Side Profile"),
        ("near", "rear34",  "near Rear 3/4"),
        ("far",  "front34", "far Front 3/4"),
        ("far",  "side",    "far Side Profile"),
    ]
    for lod, view, title in specs:
        compose_pair(
            a.raw_dir / f"m4_{lod}_{view}.png",
            a.raw_dir / f"m5_{lod}_{view}.png",
            a.out_dir / f"compare_{lod}_{view}.png",
            title,
        )
    if (a.raw_dir / "m5_near_front_low34.png").exists():
        shutil.copy2(a.raw_dir / "m5_near_front_low34.png", a.out_dir / "m5_near_front_low34.png")
    if a.blueprint and a.blueprint.exists() and (a.raw_dir / "m5_near_ortho_side.png").exists():
        compose_blueprint_overlay(a.raw_dir / "m5_near_ortho_side.png", a.blueprint, a.out_dir / "overlay_side_blueprint.png")
    if a.oem_front and a.oem_front.exists() and a.local_oem_out and (a.raw_dir / "m5_near_front_low34.png").exists():
        compose_pair(
            a.oem_front,
            a.raw_dir / "m5_near_front_low34.png",
            a.local_oem_out,
            "OEM Presskit P0039869 Angle Match",
            left_lbl="OEM BMW UK Presskit (P0039869.JPG)",
            right_lbl="M5 Front-Low 3/4",
        )
    print("Composed M4 vs M5 comparison sheets into", a.out_dir)

if __name__ == "__main__":
    main()
