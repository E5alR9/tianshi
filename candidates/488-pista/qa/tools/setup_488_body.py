# Same as setup_488.py but body = group 0 EXCLUDING role 12 triangles (baseline model uses role 12;
# this variant shows whether role-12 parts are the ones touching the tyres). Measurement only.
from setup_488 import *
for lod, f in MESH.items():
    M = parse_bin(f)
    I = M['idx'].reshape(-1, 3); G = M['g'][I[:, 0]]; MM = M['m'][I[:, 0]]
    sel = (G == 0) & (MM != 12)
    CARS['pista_' + lod]['T'] = M['p'][I[sel]]
    CARS['pista_' + lod]['N'] = np.array([f"{ORBIT_MAT.get(int(x), 'm%d' % x)}|g0" for x in MM[sel]])
