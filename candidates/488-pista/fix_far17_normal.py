#!/usr/bin/env python3
"""修復 488 Pista far17 頂點 2235 的零法線（group 0、role 16、前保桿）。
唯讀讀取 packages.js 與 Mesh-3.bin，解出原始 far17，只改這個頂點的 3 個法線位元組。
用法：python3 candidates/488-pista/fix_far17_normal.py [output.bin]
"""
import hashlib, json, math, struct, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
V = 2235
ORIG_SHA = '06099ceac9e4c2f2507421ed8f4bb18a5ec2ed406297cd271e547ef8a432387b'


def sha(b):
    return hashlib.sha256(b).hexdigest()


def extract():
    s = (ROOT / 'packages.js').read_text('utf8')

    def obj(name):
        a = s.index('const ' + name + '=')
        a = s.index('{', a)
        return json.JSONDecoder().raw_decode(s[a:])[0]

    f, o, size = obj('manifest')['media/far17.bin']
    rec = obj('meshRecords').get('media/far17.bin')
    block = (ROOT / f).read_bytes()[o:o + size]
    if not rec:
        return block
    out_size, checksum = rec

    src = 0

    def byte():
        nonlocal src
        if src >= len(block):
            raise ValueError('Invalid packed mesh')
        x = block[src]
        src += 1
        return x

    def length(n):
        if n == 15:
            while True:
                e = byte()
                n += e
                if e != 255:
                    break
        return n

    lanes = bytearray()
    while src < len(block):
        token = byte()
        lit = length(token >> 4)
        if src + lit > len(block):
            raise ValueError('Invalid packed mesh')
        lanes += block[src:src + lit]
        src += lit
        if src == len(block):
            break
        offset = byte()
        offset |= byte() << 8
        match = length(token & 15) + 4
        if not offset or offset > len(lanes):
            raise ValueError('Invalid packed mesh')
        for _ in range(match):
            lanes.append(lanes[-offset])
    if len(lanes) != out_size:
        raise ValueError('Invalid packed mesh')
    n, ic = struct.unpack_from('<II', lanes, 0)
    stride_i = (out_size - 20 - 12 * n) // ic
    if stride_i not in (2, 4):
        raise ValueError('Invalid packed mesh')
    out = bytearray(out_size)
    out[:20] = lanes[:20]
    src = 20
    for start, count, stride in ((20, n, 12), (20 + 12 * n, ic, stride_i)):
        for lane in range(stride):
            prev = 0
            for j in range(start + lane, start + count * stride, stride):
                out[j] = (lanes[src] + prev) & 255
                src += 1
                if stride != 12:
                    prev = out[j]
    h = 2166136261
    for x in out:
        h = ((h ^ x) * 16777619) & 0xFFFFFFFF
    if h != checksum:
        raise ValueError('Checksum mismatch')
    return bytes(out)


def norm(a):
    return math.sqrt(sum(x * x for x in a))


def encode(a):
    l = norm(a)
    if l < 1e-12:
        return None
    q = tuple(int(round(x / l * 127)) for x in a)
    return q if any(q) else None


def main():
    dst = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else HERE / 'mesh' / 'far17.bin'
    orig = extract()
    if sha(orig) != ORIG_SHA:
        raise SystemExit('Original far17 SHA256 mismatch: ' + sha(orig))
    n, ic = struct.unpack_from('<II', orig, 0)
    base = 20 + n * 12
    fmt = '<I' if len(orig) == base + ic * 4 else '<H'
    step = struct.calcsize(fmt)
    idx = [struct.unpack_from(fmt, orig, base + i * step)[0] for i in range(ic)]

    def pos(i):
        return tuple(x / 10000 for x in struct.unpack_from('<3h', orig, 20 + i * 12))

    def normal(i):
        return struct.unpack_from('<3b', orig, 20 + i * 12 + 6)

    off = 20 + V * 12 + 6
    before = normal(V)
    assert orig[20 + V * 12 + 9] == 16 and orig[20 + V * 12 + 10] == 0
    assert before == (0, 0, 0)

    # 叉積長度 = 2 倍面積，直接加總即為面積加權。
    total = [0.0, 0.0, 0.0]
    neighbors = set()
    for k in range(0, ic, 3):
        t = idx[k:k + 3]
        if V not in t:
            continue
        a, b, c = (pos(i) for i in t)
        u = [b[i] - a[i] for i in range(3)]
        w = [c[i] - a[i] for i in range(3)]
        cr = (u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0])
        for i in range(3):
            total[i] += cr[i]
        neighbors.update(j for j in t if j != V)
    after = encode(total)
    method = 'area-weighted adjacent faces'
    if after is None:
        avg = [sum(normal(j)[i] for j in sorted(neighbors)) for i in range(3)]
        after = encode(avg)
        method = 'neighbor normals'
    if after is None:
        raise SystemExit('Cannot compute normal')

    out = bytearray(orig)
    struct.pack_into('<3b', out, off, *after)
    out = bytes(out)
    changed = [i for i in range(len(out)) if out[i] != orig[i]]
    assert len(out) == len(orig) and all(off <= i < off + 3 for i in changed)

    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(out)
    print(json.dumps({
        'output': str(dst), 'originalSha256': sha(orig), 'sha256': sha(out),
        'vertex': V, 'before': before, 'after': after,
        'beforeUnit': [round(x / 127, 6) for x in before],
        'afterUnit': [round(x / 127, 6) for x in after],
        'method': method, 'changedByteOffsets': changed,
    }, indent=1))


if __name__ == '__main__':
    main()
