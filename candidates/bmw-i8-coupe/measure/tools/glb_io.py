#!/usr/bin/env python3
"""Read GLB geometry directly and convert source Blender coordinates to engine coordinates.

Source: front -X, driver left -Y, +Z up.
Engine: +X driver left, front -Y, +Z up.
Rotation +90 deg about Z: (x, y, z) -> (-y, x, z).
"""
import json, struct, hashlib
from pathlib import Path
import numpy as np

LODS = {
    'near': 'BMW-i8-original-v1.glb',
    'mid': 'BMW-i8-original-v1-LOD.glb',
    'far': 'BMW-i8-original-v1-LOD2.glb',
    'editable': 'BMW-i8-original-v1-editable.glb',
}
ROT = np.array([[0., -1., 0.], [1., 0., 0.], [0., 0., 1.]])
GLTF_TO_BLENDER = np.array([[1., 0., 0.], [0., 0., -1.], [0., 1., 0.]])

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def read_glb(path):
    b = Path(path).read_bytes()
    magic, version, length = struct.unpack_from('<4sII', b, 0)
    if magic != b'glTF' or version != 2 or length != len(b):
        raise ValueError(f'Invalid GLB: {path}')
    off = 12
    doc = None
    binary = b''
    while off < len(b):
        n, kind = struct.unpack_from('<I4s', b, off)
        chunk = b[off + 8:off + 8 + n]
        if kind == b'JSON':
            doc = json.loads(chunk)
        elif kind == b'BIN\x00':
            binary = chunk
        off += 8 + n
    return doc, binary

def accessor(doc, binary, i):
    a = doc['accessors'][i]
    v = doc['bufferViews'][a['bufferView']]
    dt = np.dtype({5120:'i1',5121:'u1',5122:'<i2',5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']])
    k = {'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}[a['type']]
    off = v.get('byteOffset', 0) + a.get('byteOffset', 0)
    stride = v.get('byteStride', dt.itemsize * k)
    arr = np.ndarray((a['count'], k), dtype=dt, buffer=binary, offset=off, strides=(stride, dt.itemsize))
    return arr.copy()

def local_matrix(n):
    if 'matrix' in n:
        return np.array(n['matrix'], dtype=float).reshape(4, 4).T
    x, y, z, w = n.get('rotation', [0, 0, 0, 1])
    R = np.array([
        [1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)],
        [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)],
        [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]])
    M = np.eye(4)
    M[:3,:3] = R @ np.diag(n.get('scale', [1,1,1]))
    M[:3,3] = n.get('translation', [0,0,0])
    return M

def load(path, engine=True):
    doc, binary = read_glb(path)
    parts, nodes = [], {}
    conv = ROT @ GLTF_TO_BLENDER if engine else GLTF_TO_BLENDER
    def walk(i, parent, chain):
        n = doc['nodes'][i]
        M = parent @ local_matrix(n)
        name = n.get('name', str(i))
        nodes[name] = dict(position=(conv @ M[:3,3]), chain=chain + [name], raw=n)
        if 'mesh' in n:
            for p in doc['meshes'][n['mesh']]['primitives']:
                if p.get('mode', 4) != 4:
                    raise ValueError('Unsupported primitive mode')
                v = accessor(doc, binary, p['attributes']['POSITION']).astype(float)
                f = accessor(doc, binary, p['indices']).reshape(-1,3).astype(np.int64) if 'indices' in p else np.arange(len(v)).reshape(-1,3)
                world = v @ M[:3,:3].T + M[:3,3]
                wheel = next((c[6:] for c in chain + [name] if c.startswith('WHEEL_')), None)
                susp = next((c[5:] for c in chain + [name] if c.startswith('SUSP_')), None)
                mat = doc['materials'][p['material']]['name'] if 'material' in p else ''
                parts.append(dict(name=name, material=mat, wheel=wheel, susp=susp,
                                  T=(world @ conv.T)[f], vertices=world @ conv.T))
        for c in n.get('children', []):
            walk(c, M, chain + [name])
    scene = doc['scenes'][doc.get('scene', 0)]
    for i in scene['nodes']:
        walk(i, np.eye(4), [])
    return dict(doc=doc, parts=parts, nodes=nodes)
