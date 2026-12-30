#!/usr/bin/env python3
import os, sys, shutil, subprocess
here = os.path.dirname(os.path.abspath(__file__))
v9far, out, work = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(work, exist_ok=True)
py = sys.executable
env = os.environ.copy()
env['PYTHONPATH'] = here + os.pathsep + env.get('PYTHONPATH','')
def run(args):
    print('+', ' '.join(args), flush=True)
    subprocess.check_call(args, cwd=work, env=env)
run([py, os.path.join(here,'floor_rebuild.py'), os.path.abspath(v9far), 's1.bin'])
run([py, os.path.join(here,'pushverts.py'), 's1.bin', 's2.bin'])
run([py, os.path.join(here,'subdiv.py'), 's2.bin', 's3.bin', '1'])
run([py, os.path.join(here,'pushverts.py'), 's3.bin', 's4.bin'])
run([py, os.path.join(here,'subdiv.py'), 's4.bin', 's5.bin', '1'])
run([py, os.path.join(here,'pushverts.py'), 's5.bin', 's6.bin'])
run([py, os.path.join(here,'inboard_fix.py'), 's6.bin', 's7.bin'])
run([py, os.path.join(here,'inboard_fix2.py'), 's7.bin', 's8.bin', '0.010'])
run([py, os.path.join(here,'nudge_far.py'), 's8.bin', 'f10.bin', '0.002'])
run([py, os.path.join(here,'nudge_g2.py')])
run([py, os.path.join(here,'nudge_g2b.py')])
run([py, os.path.join(here,'nudge_g2c.py')])
code = '''
import sys
sys.path.insert(0, sys.argv[1])
from fixlib import *
M=load('f14.bin'); P=pos(M); I=M['idx'].reshape(-1,3)
T=P[I]
area=np.linalg.norm(np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]),axis=1)/2
M['idx']=I[area>=1e-10].reshape(-1)
save(M,'f15.bin')
print('removed degenerate', int((area<1e-10).sum()))
'''
run([py, '-c', code, here])
bl = os.environ.get('BLENDER','/home/box/apps/blender-5.3.1/blender')
run([bl, '-b', '--factory-startup', '--python', os.path.join(here,'dissolve_export.py'), '--', os.path.join(work,'f15.bin'), os.path.join(work,'rebuilt_far.bin'), '2.0'])
shutil.copy(os.path.join(work,'rebuilt_far.bin'), out)
print('wrote', out)
