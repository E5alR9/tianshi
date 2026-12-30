#!/usr/bin/env python3
"""Compose M7 vs M8 front 3/4, 15 deg low front, straight rear, top, blueprint overlay, and local-only OEM comparison."""
import subprocess
from pathlib import Path

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

def compose_pair(before_path: Path, after_path: Path, out_path: Path, title: str, left_lbl="BEFORE (M7)", right_lbl="AFTER (M8 Mirrors & Lights)"):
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
        f"[1:v]format=rgba,colorchannelmixer=aa=0.62[m8];"
        f"[bp][m8]overlay=0:0,pad=iw:ih+44:0:44:color=0x181a1e,"
        f"drawtext=text='M8 Orthographic Side Profile Overlaid on BMW E92 M3 Factory Blueprint (Exact Ground + 2761 mm WB Datum)'{font_opt}:x=16:y=14:fontsize=16:fontcolor=0x7de19b"
    )
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(bp_path), "-i", str(ortho_path), "-filter_complex", vf, "-frames:v", "1", str(out_path)],
        check=True,
    )

def main():
    repo = Path("/workspace/tianshi/bmw-e92")
    raw_m7 = Path("/tmp/e92_m7_renders")
    raw_m8 = Path("/tmp/e92_m8_renders")
    out = repo / "candidates/bmw-e92-m3/m8-mirrors-lights/renders"
    out.mkdir(parents=True, exist_ok=True)
    compose_pair(raw_m7 / "m7_front34.png", raw_m8 / "m8_front34.png", out / "m7_vs_m8_front34.png", "Front 3/4")
    subprocess.run(["cp", str(raw_m8 / "m8_front_15deg.png"), str(out / "m8_front_15deg.png")], check=True)
    subprocess.run(["cp", str(raw_m8 / "m8_rear.png"),        str(out / "m8_rear.png")],        check=True)
    subprocess.run(["cp", str(raw_m8 / "m8_top.png"),         str(out / "m8_top.png")],         check=True)
    bp = repo / ".local-handoff/references/drawing_side.png"
    if bp.exists() and (raw_m8 / "m8_side_ortho.png").exists():
        compose_blueprint_overlay(raw_m8 / "m8_side_ortho.png", bp, out / "m8_blueprint_side_overlay.png")
    oem = repo / ".local-handoff/references/P0039869.jpg"
    if oem.exists():
        compose_pair(
            oem, raw_m8 / "m8_front_15deg.png",
            repo / "local-m8/local_oem_vs_m8_front_15deg.png",
            "BMW OEM P0039869 vs M8 ~15 deg Low Front (LOCAL ONLY)",
            left_lbl="BMW OEM Press Photo (P0039869)",
            right_lbl="M8 ~15 deg Low Front"
        )
    print("COMPOSED ALL M8 RENDERS OK")

if __name__ == "__main__":
    main()
