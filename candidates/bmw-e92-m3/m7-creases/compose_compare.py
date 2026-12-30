#!/usr/bin/env python3
"""Compose M6 vs M7 comparisons (front 3/4, side), 15 deg low front render, blueprint overlay, and local-only OEM comparison."""
import subprocess
from pathlib import Path

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

def compose_pair(before_path: Path, after_path: Path, out_path: Path, title: str, left_lbl="BEFORE (M6)", right_lbl="AFTER (M7 Creases & Fender)"):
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
        f"[0:v]hflip,scale=1193:366,pad=1320:420:68:28:color=white[bp];"
        f"[1:v]format=rgba,colorchannelmixer=aa=0.62[m7];"
        f"[bp][m7]overlay=0:0,pad=iw:ih+44:0:44:color=0x181a1e,"
        f"drawtext=text='M7 Orthographic Side Profile Overlaid on BMW E92 M3 Factory Blueprint (Exact Ground + 2761 mm WB Datum)'{font_opt}:x=16:y=14:fontsize=16:fontcolor=0x7de19b"
    )
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(bp_path), "-i", str(ortho_path), "-filter_complex", vf, "-frames:v", "1", str(out_path)],
        check=True,
    )

def main():
    repo = Path("/workspace/tianshi/bmw-e92")
    raw_m6 = Path("/tmp/e92_m7_m6ref")
    raw_m7 = Path("/tmp/e92_m7_renders")
    out = repo / "candidates/bmw-e92-m3/m7-creases/renders"
    out.mkdir(parents=True, exist_ok=True)
    compose_pair(raw_m6 / "m6_front34.png", raw_m7 / "m7_front34.png", out / "m6_vs_m7_front34.png", "Front 3/4")
    compose_pair(raw_m6 / "m6_side.png",    raw_m7 / "m7_side.png",    out / "m6_vs_m7_side.png",    "Side Profile")
    subprocess.run(["cp", str(raw_m7 / "m7_front_15deg.png"), str(out / "m7_front_15deg.png")], check=True)
    bp = repo / ".local-handoff/references/drawing_side.png"
    if bp.exists() and (raw_m7 / "m7_side_ortho.png").exists():
        compose_blueprint_overlay(raw_m7 / "m7_side_ortho.png", bp, out / "m7_blueprint_side_overlay.png")
    oem = repo / ".local-handoff/references/P0039869.jpg"
    if oem.exists():
        compose_pair(
            oem, raw_m7 / "m7_front_15deg.png",
            repo / "local-m7/local_oem_vs_m7_front_15deg.png",
            "BMW OEM P0039869 vs M7 ~15 deg Low Front (LOCAL ONLY)",
            left_lbl="BMW OEM Press Photo (P0039869)",
            right_lbl="M7 ~15 deg Low Front"
        )
    print("COMPOSED ALL M7 RENDERS OK")

if __name__ == "__main__":
    main()
