#!/usr/bin/env python3
"""Run milestone-only checks for PULSE LM appearance refinement:
  - File opens & exports (.blend re-opens in Blender, .glb header valid, .bin parses & round-trips)
  - Format (#2): header ax/radius, groups 0..8, m28 plate (8 verts/4 tris), bbox delta,
    unique verts (far <= 65535 uint16), zero/short normals = 0, degenerate faces = 0, bad indices = 0
  - Role 12 rule: role 12 ONLY on fixed calipers in groups 5..8; zero role 12 on rotating groups 1..4;
    zero glowing role 13 on calipers
  - Scope (#8): candidate/pulse-lm-grok branch only, no changes outside candidates/pulse-lm-qa/ and candidates/pulse-lm-model/
"""
import hashlib
import json
import struct
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
MODEL_DIR = HERE.parent
REPO = MODEL_DIR.parent.parent
QA_DIR = REPO / "candidates" / "pulse-lm-qa"
FIXED_DIR = QA_DIR / "fixed"
BASE_COMMIT = "7104ab9fa16b1f8a2e1c9ae71b407ffef2698b89"

sys.dont_write_bytecode = True
sys.path.insert(0, str(QA_DIR / "tools"))
from meshcodec import parse, write


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def git(*args):
    return subprocess.run(["git", "-C", str(REPO), *args], text=True, capture_output=True, check=True).stdout.strip()


def check_bin(lod, new_path, base_path):
    M = parse(new_path)
    B = parse(base_path)
    v = M["v"]
    I = M["idx"].astype(int)
    p = M["p"]
    T = p[I]

    # Round-trip byte-exact
    with tempfile.TemporaryDirectory() as td:
        rt = Path(td) / "rt.bin"
        write(rt, M)
        roundtrip_ok = rt.read_bytes() == Path(new_path).read_bytes()

    cross = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    area = np.linalg.norm(cross, axis=1) * 0.5
    deg = int((area <= 5e-11).sum())

    nlen = np.linalg.norm(v["nor"].astype(float), axis=1) / 127.0
    bad_nor = int(((nlen < 0.5) & (v["role"] != 28)).sum())
    exact_zero_nor = int(((~v["nor"].any(axis=1)) & (v["role"] != 28)).sum())

    bad_idx = int(((I < 0) | (I >= len(v))).sum())
    mixed_roles = int(np.any(v["role"][I] != v["role"][I[:, 0, None]], axis=1).sum())
    mixed_groups = int(np.any(v["group"][I] != v["group"][I[:, 0, None]], axis=1).sum())

    groups = sorted(set(v["group"].astype(int).tolist()))
    plate_v = int((v["role"] == 28).sum())
    plate_t = int(np.all(v["role"][I] == 28, axis=1).sum())

    # Bbox comparison vs fixed baseline
    b_size = B["p"].max(0) - B["p"].min(0)
    n_size = p.max(0) - p.min(0)
    bbox_pct = ((n_size - b_size) / b_size * 100.0).round(3).tolist()

    # Role 12 & Role 13 audit
    g0 = v["group"][I[:, 0]]
    r0 = v["role"][I[:, 0]]
    r12_by_group = {str(int(g)): int(((g0 == g) & (r0 == 12)).sum()) for g in range(9) if np.any((g0 == g) & (r0 == 12))}
    r13_by_group = {str(int(g)): int(((g0 == g) & (r0 == 13)).sum()) for g in range(9) if np.any((g0 == g) & (r0 == 13))}
    r12_rotating = sum(int(((g0 == g) & (r0 == 12)).sum()) for g in range(1, 5))
    r12_fixed_cal = sum(int(((g0 == g) & (r0 == 12)).sum()) for g in range(5, 9))
    r12_body = int(((g0 == 0) & (r0 == 12)).sum())
    r13_cal = sum(int(((g0 == g) & (r0 == 13)).sum()) for g in range(5, 9))

    # Role histogram
    role_tris = {str(int(k)): int(n) for k, n in sorted(Counter(r0.tolist()).items())}
    group_tris = {str(int(k)): int(n) for k, n in sorted(Counter(g0.tolist()).items())}

    # Wheel radius check on role 10
    tyre_radii = {}
    for g in range(1, 5):
        tp = p[(v["group"] == g) & (v["role"] == 10)]
        cy = -float(M["ax"][0]) if g <= 2 else float(M["ax"][1])
        cz = float(M["ax"][2])
        tyre_radii[str(g)] = round(float(np.hypot(tp[:, 1] - cy, tp[:, 2] - cz).max()) * 1000.0, 2)

    fmt_ok = all([
        np.allclose(M["ax"], [1.465, 1.475, 0.360], atol=1e-5),
        all(abs(r - 360.0) < 5.0 for r in tyre_radii.values()),
        groups == list(range(9)),
        plate_v == 8 and plate_t == 4,
        (len(v) <= 65535 and M["index_dtype"] == "<u2") if lod == "far" else True,
        deg == 0,
        bad_nor == 0,
        bad_idx == 0,
        mixed_roles == 0 and mixed_groups == 0,
        roundtrip_ok,
    ])
    role12_ok = (r12_rotating == 0) and (r12_body == 0) and (r12_fixed_cal > 0) and (r13_cal == 0)

    return dict(
        lod=lod,
        file=Path(new_path).name,
        bytes=Path(new_path).stat().st_size,
        sha256=sha256(new_path),
        vertices=int(len(v)),
        uniqueVertexRecords=int(len(np.unique(v))),
        triangles=int(len(I)),
        indexType="uint16" if M["index_dtype"] == "<u2" else "uint32",
        headerAx=[round(float(x), 5) for x in M["ax"]],
        tyreRadiiMm=tyre_radii,
        groups=groups,
        plateVerts=plate_v,
        plateTris=plate_t,
        bboxMinM=p.min(0).round(4).tolist(),
        bboxMaxM=p.max(0).round(4).tolist(),
        sizeM=n_size.round(4).tolist(),
        bboxChangePct=bbox_pct,
        degenerateFaces=deg,
        zeroOrShortNormals=bad_nor,
        exactZeroNormals=exact_zero_nor,
        badIndices=bad_idx,
        mixedRoleTriangles=mixed_roles,
        mixedGroupTriangles=mixed_groups,
        roundTripByteExact=roundtrip_ok,
        role12ByGroup=r12_by_group,
        role13ByGroup=r13_by_group,
        roleTriangles=role_tris,
        groupTriangles=group_tris,
        formatPassed=fmt_ok,
        role12Passed=role12_ok,
    )


def check_blend_and_glb():
    blend = MODEL_DIR / "pulse_lm_near.blend"
    glb = MODEL_DIR / "pulse_lm_near.glb"

    # Re-open .blend in headless Blender to verify it opens cleanly and count objects/materials
    cmd = [
        "/home/box/.local/bin/blender", "-b", str(blend), "--python-exit-code", "1",
        "--python-expr",
        "import bpy, json; print('BLEND_CHECK:' + json.dumps({'objects': len([o for o in bpy.data.objects if o.type=='MESH']), 'materials': len(bpy.data.materials)}))"
    ]
    res = subprocess.run(cmd, text=True, capture_output=True)
    blend_info = None
    for line in res.stdout.splitlines():
        if line.startswith("BLEND_CHECK:"):
            blend_info = json.loads(line[len("BLEND_CHECK:"):])
    blend_ok = (res.returncode == 0) and (blend_info is not None) and (blend_info["objects"] > 0)

    # Check GLB magic header (glTF v2)
    gb = glb.read_bytes()
    magic, version, length = struct.unpack_from("<4sII", gb, 0)
    glb_ok = (magic == b"glTF") and (version == 2) and (length == len(gb))

    return dict(
        blend=dict(file=blend.name, bytes=blend.stat().st_size, sha256=sha256(blend), passed=blend_ok, info=blend_info),
        glb=dict(file=glb.name, bytes=glb.stat().st_size, sha256=sha256(glb), passed=glb_ok, version=version),
    )


def main():
    files_check = check_blend_and_glb()
    near = check_bin("near", MODEL_DIR / "bin" / "car8.bin", FIXED_DIR / "car8.bin")
    far = check_bin("far", MODEL_DIR / "bin" / "far8.bin", FIXED_DIR / "far8.bin")

    branch = git("branch", "--show-current")
    changed = set(filter(None, git("diff", "--name-only", BASE_COMMIT).splitlines()))
    changed.update(filter(None, git("ls-files", "--others", "--exclude-standard").splitlines()))
    outside = sorted(p for p in changed if not (p.startswith("candidates/pulse-lm-qa/") or p.startswith("candidates/pulse-lm-model/")))
    scope_ok = (branch == "candidate/pulse-lm-grok") and (len(outside) == 0)

    report = dict(
        filesOpenAndExport=dict(passed=files_check["blend"]["passed"] and files_check["glb"]["passed"] and near["roundTripByteExact"] and far["roundTripByteExact"], **files_check),
        formatCheck=dict(passed=near["formatPassed"] and far["formatPassed"], near=near, far=far),
        role12Rule=dict(
            passed=near["role12Passed"] and far["role12Passed"],
            nearRole12ByGroup=near["role12ByGroup"],
            farRole12ByGroup=far["role12ByGroup"],
            nearRole13ByGroup=near["role13ByGroup"],
            farRole13ByGroup=far["role13ByGroup"],
        ),
        scopeCheck=dict(passed=scope_ok, branch=branch, outsideFiles=outside),
    )
    out = MODEL_DIR / "data" / "milestone_check.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")

    for k in ["filesOpenAndExport", "formatCheck", "role12Rule", "scopeCheck"]:
        print(f"{k}: {'PASS' if report[k]['passed'] else 'FAIL'}")
    print(f"NEAR: verts={near['vertices']} tris={near['triangles']} deg={near['degenerateFaces']} badNor={near['zeroOrShortNormals']} r12={near['role12ByGroup']} bboxPct={near['bboxChangePct']}")
    print(f"FAR:  verts={far['vertices']} tris={far['triangles']} deg={far['degenerateFaces']} badNor={far['zeroOrShortNormals']} r12={far['role12ByGroup']} bboxPct={far['bboxChangePct']}")
    if not all(report[k]["passed"] for k in report):
        sys.exit(1)


if __name__ == "__main__":
    main()
