# Shared loader: defines CARS for Huracan EVO near/far using the copied arch-report arch_sweep.py helpers.
# Executed by the huracan_* scripts. Paths are relative to the qa/ directory.
from pathlib import Path
_src = (Path(__file__).resolve().parent / 'arch_sweep.py').read_text().split("if __name__")[0]
exec(_src)
QA = Path(__file__).resolve().parent.parent
for lod, f in (('near', 'car13-near.bin'), ('far', 'far13-far.bin')):
    T, N, W, CAL, ax = load_orbit(QA / 'meshes' / f)
    CARS['huracan_' + lod] = dict(T=T, N=N, W=W, CAL=CAL, axle=(ax[0], ax[1], ax[2]), car='huracan')
