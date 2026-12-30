#!/usr/bin/env python3
"""Build deterministic P1 candidate meshes from extracted game packages."""
import hashlib, json, struct, subprocess, sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT.parent.parent
EXPECTED_HUB_FACES = {"near": 320, "far": 48}

def sha(b):
    return hashlib.sha256(b).hexdigest()

def decode(b):
    n, c = struct.unpack_from("<II", b, 0)
    width = (len(b) - 20 - 12*n) // c
    assert width in (2, 4) and len(b) == 20 + 12*n + width*c
    v = np.frombuffer(b, np.uint8, 12*n, 20).reshape(n, 12).copy()
    idx = np.frombuffer(b, "<u2" if width == 2 else "<u4", c, 20+12*n).astype(np.int64).reshape(-1, 3).copy()
    p = v[:, :6].copy().view("<i2").astype(float) / 10000
    return v, idx, p, width

def stats(b):
    v, idx, p, width = decode(b)
    R, G = v[idx, 9], v[idx, 10]
    roles = v[idx[:, 0], 9]
    groups = v[idx[:, 0], 10]
    zero = ~np.any(v[:, 6:9] != 0, axis=1)
    return {
        "vertices": len(v), "triangles": len(idx), "indexBits": width*8,
        "role12Total": int((roles == 12).sum()),
        "role12Wheels": int(((roles == 12) & (groups >= 1) & (groups <= 4)).sum()),
        "role12Calipers": int(((roles == 12) & (groups >= 5) & (groups <= 8)).sum()),
        "role12Other": int(((roles == 12) & ~((groups >= 1) & (groups <= 8))).sum()),
        "mixedRoleTriangles": int((np.any(R != R[:, :1], axis=1) | np.any(G != G[:, :1], axis=1)).sum()),
        "zeroNormals": int(zero.sum()),
    }

def unit(x):
    l = float(np.linalg.norm(x))
    return x / l if l > 1e-15 else np.zeros(3)

def build(b, lod):
    v, idx, p, width = decode(b)
    before = stats(b)
    hub = (v[:, 9] == 12) & (v[:, 10] >= 1) & (v[:, 10] <= 4)
    assert before["role12Wheels"] == EXPECTED_HUB_FACES[lod]
    assert not np.any(hub[idx] & (v[idx, 9] != 12)) 
    hub_selection = {}
    faces_role = v[idx[:, 0], 9]
    faces_group = v[idx[:, 0], 10]
    for g in range(1, 5):
        # Exclude tyre (10), original hub trim (12), and emissive lamp roles.
        mask = (faces_group == g) & ~np.isin(faces_role, [8, 9, 10, 12, 13, 26])
        values, counts = np.unique(faces_role[mask], return_counts=True)
        assert len(values), f"no rim material in group {g}"
        chosen = int(values[int(np.argmax(counts))])
        v[(v[:, 9] == 12) & (v[:, 10] == g), 9] = chosen
        hub_selection[str(g)] = {
            "role": chosen,
            "counts": {str(int(k)): int(c) for k, c in zip(values, counts)},
            "changedFaces": int(((faces_group == g) & (faces_role == 12)).sum()),
        }

    normals = v[:, 6:9].copy().view(np.int8).astype(float)
    t = p[idx]
    faces = np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0])
    extra = []
    repairs = []
    zeros = np.flatnonzero(~np.any(v[:, 6:9] != 0, axis=1))

    def encode(x):
        q = np.rint(unit(x)*127).astype(np.int8)
        assert np.any(q), "zero computed normal"
        return q

    for vi in map(int, zeros):
        assert v[vi, 9] != 28, "plate normal bytes encode texture coordinates"
        incident = np.flatnonzero(np.any(idx == vi, axis=1))
        oriented = []
        for fi in map(int, incident):
            f = faces[fi].copy()
            if np.linalg.norm(f) <= 1e-15:
                continue
            oriented.append((fi, f))
        if not oriented:
            same = np.flatnonzero(np.all(v[:, :6] == v[vi, :6], axis=1) & (v[:, 10] == v[vi, 10]))
            for fi in np.flatnonzero(np.any(np.isin(idx, same), axis=1)):
                if np.linalg.norm(faces[fi]) > 1e-15:
                    oriented.append((int(fi), faces[fi].copy()))
        if not oriented:
            raise RuntimeError(f"No adjacent face for zero normal at vertex {vi}")

        total = sum((f for _, f in oriented), np.zeros(3))
        magnitude = sum(float(np.linalg.norm(f)) for _, f in oriented)
        if np.linalg.norm(total) >= 0.75 * magnitude:
            clusters = [list(range(len(oriented)))]
        else:
            # Opposing double-sided faces cancel. Separate only the normals,
            # keeping every surface triangle and every spatial position.
            clusters = []
            order = sorted(range(len(oriented)), key=lambda j: (-float(np.linalg.norm(oriented[j][1])), j))
            for j in order:
                f = oriented[j][1]
                scores = [float(np.dot(unit(f), unit(sum((oriented[k][1] for k in cl), np.zeros(3))))) for cl in clusters]
                best = int(np.argmax(scores)) if scores else -1
                if best >= 0 and scores[best] > 0.25:
                    clusters[best].append(j)
                else:
                    clusters.append([j])

        groups = []
        for ci, cl in enumerate(clusters):
            q = encode(sum((oriented[j][1] for j in cl), np.zeros(3)))
            if ci == 0:
                v[vi, 6:9] = q.view(np.uint8)
                target = vi
            else:
                nv = v[vi].copy()
                nv[6:9] = q.view(np.uint8)
                target = len(v) + len(extra)
                extra.append(nv)
                for j in cl:
                    fi = oriented[j][0]
                    idx[fi][idx[fi] == vi] = target
            groups.append({"vertex": target, "normal": q.astype(int).tolist(),
                           "faces": sorted(oriented[j][0] for j in cl)})
        repairs.append({"vertex": vi, "positionMm": np.round(p[vi]*1000, 2).tolist(), "parts": groups})

    if extra:
        v = np.concatenate([v, np.array(extra, dtype=np.uint8)], axis=0)
    header = bytearray(b[:20])
    struct.pack_into("<I", header, 0, len(v))
    if width == 2:
        assert len(v) <= 65535
    out = bytes(header) + v.tobytes() + idx.astype("<u2" if width == 2 else "<u4").tobytes()

    ov, oi, op, _ = decode(b)
    nv, ni, np_, _ = decode(out)
    after = stats(out)
    assert np.array_equal(op[oi], np_[ni]), "triangle positions changed"
    assert out[4:20] == b[4:20]
    assert after["zeroNormals"] == 0 and after["role12Wheels"] == 0
    assert after["mixedRoleTriangles"] == before["mixedRoleTriangles"]
    for mask in [(ov[:, 10] >= 5) & (ov[:, 10] <= 8)]:
        assert np.array_equal(ov[mask], nv[:len(ov)][mask]), "calipers changed"
    assert after["role12Calipers"] == before["role12Calipers"]
    return out, {"before": before, "after": after, "changedHubVertices": int(hub.sum()), "hubSelection": hub_selection,
                 "addedVertices": len(extra), "normalRepairs": repairs,
                 "sourceSha256": sha(b), "sha256": sha(out), "bytes": len(out)}

def main():
    ex = ROOT / "extracted"
    subprocess.run(["node", str(ROOT/"tools/extract.mjs"), str(REPO), str(ex)], check=True)
    outdir = ROOT/"output"
    outdir.mkdir(exist_ok=True)
    check = "--check" in sys.argv
    report = {"hubMaterial": "most common rim role in each wheel group", "lods": {}}
    for lod in ["near", "far"]:
        source = (ex/f"{lod}.bin").read_bytes()
        baseline = (ROOT/"baseline"/f"p1_{lod}.bin").read_bytes()
        assert source == baseline, f"{lod}: source differs from original baseline"
        out, rec = build(source, lod)
        path = outdir/f"p1_{lod}.bin"
        (ex/f"{lod}_built.bin").write_bytes(out)
        if check or "--stage" in sys.argv:
            if not path.exists() or path.read_bytes() != out:
                raise SystemExit(f"{lod}: rebuilt mesh differs from delivered mesh")
        else:
            path.write_bytes(out)
        report["lods"][lod] = rec
        print(lod, json.dumps({"before": rec["before"], "after": rec["after"],
              "addedVertices": rec["addedVertices"], "sha256": rec["sha256"]}, ensure_ascii=False))
    if not check and "--stage" not in sys.argv:
        (ROOT/"data"/"build.json").write_text(json.dumps(report, ensure_ascii=False, indent=2)+chr(10))

if __name__ == "__main__":
    main()
