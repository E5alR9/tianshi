"""Blender BVH cross-check of actual wheel, rotor and caliper meshes.
Run: blender -b --disable-autoexec --factory-startup -t 4 --python-exit-code 1 --python mechanical.py -- SOURCE OUT
"""
import bpy, sys, json, math, time
from pathlib import Path
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

args=sys.argv[sys.argv.index('--')+1:]
src=Path(args[0]).resolve(); out=Path(args[1]).resolve()
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here))
from glb_io import load, sha, LODS
import numpy as np

out.mkdir(parents=True,exist_ok=True)
limits=json.loads((out/'proposal.json').read_text())

def tree(T):
    v=[tuple(map(float,p)) for p in T.reshape(-1,3)]
    f=[(i,i+1,i+2) for i in range(0,len(v),3)]
    return BVHTree.FromPolygons(v,f,all_triangles=True,epsilon=0)

def transform(T,h,yaw,dz,spin=0):
    c,s=math.cos(yaw),math.sin(yaw)
    cp,sp=math.cos(spin),math.sin(spin)
    Q=T-h
    x=Q[...,0].copy(); y=Q[...,1].copy(); z=Q[...,2].copy()
    y,z=cp*y-sp*z,sp*y+cp*z
    return np.stack([c*x-s*y+h[0],s*x+c*y+h[1],z+h[2]+dz],axis=-1)

def ack(rack,x,L):
    t=math.tan(rack)
    return math.atan(t/(1-x*t/L))

def get(parts,fn):
    sel=[p['T'] for p in parts if fn(p)]
    if not sel: raise RuntimeError('Missing mesh group')
    return np.concatenate(sel)

result={}
for lod in ('near','mid','far'):
    model=load(src/LODS[lod]); parts=model['parts']
    body=get(parts,lambda p:p['susp'] is None)
    bt=tree(body)
    hubs={w:model['nodes']['SUSP_'+w]['position'] for w in ('FL','FR','RL','RR')}
    L=float(hubs['RL'][1]-hubs['FL'][1])
    rows=[]
    for w,h in hubs.items():
        tyre=get(parts,lambda p:p['wheel']==w and p['material'].startswith('Tyre'))
        rim=get(parts,lambda p:p['wheel']==w and p['material']=='Machined metal')
        disc=get(parts,lambda p:p['wheel']==w and p['material']=='Ceramic brake')
        cal=get(parts,lambda p:p['susp']==w and p['wheel'] is None and p['material']=='Caliper orange')
        prop=limits['axles'][w[0]]
        travels=sorted(set([-220.,-120.,float(prop['droop_mm']),-40.,0.,float(prop['bump_engage_mm']),
                            float(prop['compression_hard_mm']),60.,120.,160.,220.]))
        racks=[-.52,-.26,0,.26,.52] if w[0]=='F' else [0.]
        for rack in racks:
            yaw=ack(rack,float(h[0]),L)
            for dzmm in travels:
                dz=dzmm/1000
                ct=tree(transform(cal,h,yaw,dz))
                counts=dict(body_caliper=len(bt.overlap(ct)),body_tyre=0,body_rim=0,body_disc=0,
                            tyre_caliper=0,rim_caliper=0,disc_caliper=0)
                # Use a coarse body subset per corner after building isn't possible;
                # full body BVH is still acceptable for this sampled check.
                for spin in (0,math.pi/4,math.pi/2):
                    tt=tree(transform(tyre,h,yaw,dz,spin))
                    rt=tree(transform(rim,h,yaw,dz,spin))
                    dt=tree(transform(disc,h,yaw,dz,spin))
                    counts['body_tyre']=max(counts['body_tyre'],len(bt.overlap(tt)))
                    counts['body_rim']=max(counts['body_rim'],len(bt.overlap(rt)))
                    counts['body_disc']=max(counts['body_disc'],len(bt.overlap(dt)))
                    counts['tyre_caliper']=max(counts['tyre_caliper'],len(tt.overlap(ct)))
                    counts['rim_caliper']=max(counts['rim_caliper'],len(rt.overlap(ct)))
                    counts['disc_caliper']=max(counts['disc_caliper'],len(dt.overlap(ct)))
                rows.append(dict(wheel=w,rack_rad=rack,steer_deg=round(math.degrees(yaw),3),
                                 compression_mm=dzmm,
                                 within_proposal=bool(prop['droop_mm']-1e-6<=dzmm<=prop['compression_hard_mm']+1e-6),
                                 **counts))
        (out/'mechanical_progress.txt').write_text(f'{time.strftime("%Y-%m-%d %H:%M:%S %z")} {lod} {w} done\n')
    result[lod]=dict(sha256=sha(src/LODS[lod]),rows=rows)
    tmp=out/'mechanical.json.tmp'
    tmp.write_text(json.dumps(result,indent=1)+'\n')
    tmp.replace(out/'mechanical.json')
    print(lod,len(rows),flush=True)
