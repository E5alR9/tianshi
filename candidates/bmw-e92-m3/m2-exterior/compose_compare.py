#!/usr/bin/env python3
"""Compose side-by-side before/after comparison PNGs via ffmpeg (no external Python deps)."""
import argparse, subprocess
from pathlib import Path

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

def compose_pair(before_path: Path, after_path: Path, out_path: Path, title: str):
    font_opt = f":fontfile={FONT}" if Path(FONT).exists() else ""
    safe_title = title.replace(":", "\\:").replace("'", "")
    vf = (
        f"[0:v]pad=iw+8:ih+44:0:44:color=0x181a1e,"
        f"drawtext=text='BEFORE (M1 / V1)'{font_opt}:x=16:y=14:fontsize=18:fontcolor=0xe6af6e[l];"
        f"[1:v]pad=iw:ih+44:0:44:color=0x181a1e,"
        f"drawtext=text='AFTER (M2 E92 Rebuild) - {safe_title}'{font_opt}:x=16:y=14:fontsize=18:fontcolor=0x7de19b[r];"
        f"[l][r]hstack=inputs=2"
    )
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(before_path), "-i", str(after_path), "-filter_complex", vf, "-frames:v", "1", str(out_path)],
        check=True,
    )

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out-dir", type=Path, required=True)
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
            a.raw_dir / f"m1_{lod}_{view}.png",
            a.raw_dir / f"m2_{lod}_{view}.png",
            a.out_dir / f"compare_{lod}_{view}.png",
            title,
        )
    print("Composed", len(specs), "comparison sheets into", a.out_dir)

if __name__ == "__main__":
    main()
