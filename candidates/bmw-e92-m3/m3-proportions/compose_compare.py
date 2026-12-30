#!/usr/bin/env python3
"""Compose side-by-side M2 vs M3 comparison PNGs + blueprint side overlay via ffmpeg."""
import argparse, subprocess
from pathlib import Path

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

def compose_pair(before_path: Path, after_path: Path, out_path: Path, title: str):
    font_opt = f":fontfile={FONT}" if Path(FONT).exists() else ""
    safe_title = title.replace(":", "\\:").replace("'", "")
    vf = (
        f"[0:v]pad=iw+8:ih+44:0:44:color=0x181a1e,"
        f"drawtext=text='BEFORE (M2)'{font_opt}:x=16:y=14:fontsize=18:fontcolor=0xe6af6e[l];"
        f"[1:v]pad=iw:ih+44:0:44:color=0x181a1e,"
        f"drawtext=text='AFTER (M3 Proportions) - {safe_title}'{font_opt}:x=16:y=14:fontsize=18:fontcolor=0x7de19b[r];"
        f"[l][r]hstack=inputs=2"
    )
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(before_path), "-i", str(after_path), "-filter_complex", vf, "-frames:v", "1", str(out_path)],
        check=True,
    )

def compose_blueprint_overlay(ortho_path: Path, bp_path: Path, out_path: Path):
    font_opt = f":fontfile={FONT}" if Path(FONT).exists() else ""
    # Scale & align blueprint (wheelbase 775.5px = 2761mm -> ortho 1320px = 5200mm -> 2761mm = 700.9px -> scale bp to 1193x366)
    # Place M3 ortho render semi-transparent over blueprint with red/cyan contrast!
    vf = (
        f"[0:v]scale=1193:366,pad=1320:420:(1320-1193)/2:404-366:color=white[bp];"
        f"[1:v]format=rgba,colorchannelmixer=aa=0.62[m3];"
        f"[bp][m3]overlay=0:0,pad=iw:ih+44:0:44:color=0x181a1e,"
        f"drawtext=text='M3 Orthographic Side Profile Overlaid on BMW E92 M3 Factory Side Blueprint (Wheelbase Datum 2761 mm)'{font_opt}:x=16:y=14:fontsize=16:fontcolor=0x7de19b"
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
            a.raw_dir / f"m2_{lod}_{view}.png",
            a.raw_dir / f"m3_{lod}_{view}.png",
            a.out_dir / f"compare_{lod}_{view}.png",
            title,
        )
    if a.blueprint and a.blueprint.exists() and (a.raw_dir / "m3_near_ortho_side.png").exists():
        compose_blueprint_overlay(a.raw_dir / "m3_near_ortho_side.png", a.blueprint, a.out_dir / "overlay_side_blueprint.png")
    print("Composed comparison sheets into", a.out_dir)

if __name__ == "__main__":
    main()
