# Shared loader for Ferrari 488 Pista (car id 17) near/far, using arch_sweep.py helpers
# (arch_sweep.py copied from huracan-evo QA, originally from arch-report). Paths relative to qa/.
from pathlib import Path
_src = (Path(__file__).resolve().parent / 'arch_sweep.py').read_text().split("if __name__")[0]
exec(_src)
QA = Path(__file__).resolve().parent
MESH = {'near': QA / 'meshes' / 'car17-near.bin', 'far': QA / 'meshes' / 'far17-far.bin'}
for lod, f in MESH.items():
    T, N, W, CAL, ax = load_orbit(f)
    CARS['pista_' + lod] = dict(T=T, N=N, W=W, CAL=CAL, axle=(ax[0], ax[1], ax[2]), car='pista')
