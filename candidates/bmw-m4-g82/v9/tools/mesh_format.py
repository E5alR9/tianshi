"""Tianshi vertex clustering and interleaved WebGL binary encoding."""
import struct

import numpy as np


def collapse(vertices, faces):
    # Grid sizes from the production LOD recipe. Never merge moving parts,
    # different materials, or the eight UV corners of the two plates.
    grid = np.rint(vertices[:, :3] / [.061, .073, .058])
    plate = vertices[:, 6] == 28
    grid[plate, 0] = np.arange(plate.sum())
    _, groups = np.unique(np.c_[grid, vertices[:, 6:]], axis=0, return_inverse=True)
    groups = groups.ravel()
    idx = groups[faces]
    idx = idx[np.all(idx != np.roll(idx, 1, axis=1), axis=1)]
    _, first = np.unique(np.sort(idx, axis=1), axis=0, return_index=True)
    used, mapped = np.unique(idx[np.sort(first)], return_inverse=True)
    sums = np.stack([np.bincount(groups, weights=a) for a in vertices.T], axis=1)
    low = sums[used] / np.bincount(groups)[used, None]
    norms = low[:, 3:6]
    norms[low[:, 6] != 28] /= np.maximum(.005, np.linalg.norm(
        norms[low[:, 6] != 28], axis=1, keepdims=True))
    return low, mapped.reshape(-1, 3)


def encode(vertices, faces, axles):
    pos = np.rint(vertices[:, :3] * 10000)
    if not np.isfinite(vertices).all() or np.max(np.abs(pos)) > 32767:
        raise ValueError('Non-finite data or vertex outside ±3.2767 metres')
    if not 0 < len(vertices) <= 65535 or faces.max() >= len(vertices):
        raise ValueError('Mesh exceeds WebGL 16-bit index budget')
    buf = np.zeros((len(vertices), 12), dtype=np.uint8)
    buf[:, :6] = np.ascontiguousarray(pos, dtype='<i2').view('u1')
    buf[:, 6:9] = np.rint(vertices[:, 3:6] * 127).astype('i1').view('u1')
    buf[:, 9:11] = np.rint(vertices[:, 6:8])
    return (struct.pack('<IIfff', len(vertices), faces.size, *axles)
            + buf.tobytes() + faces.astype('<u2').tobytes())
