#!/usr/bin/env python3
"""Identical collision sweep for baseline, v3, v4 and v4.1.
Counts are maximum intersecting triangle pairs over sampled poses.
Role 10 = tyre; other roles in g1-4 = rims and other rotating wheel parts.
Steering: inner front wheel reaches +/-0.52 rad; outer wheel follows Ackermann.
"""
import csv, json, math, subprocess, tempfile, hashlib, ctypes
from pathlib import Path
import numpy as np
import qa
import self_check_v3 as sc

ROOT=qa.ROOT
GIT=ROOT.parent.parent
COMMITS={"v3":"c33602f","v4":"0442a0a"}

def query(tree,A):
    return tree.query(A,dist=True)

def steering(command,hub):
    if command==0:
        return 0.0
    sign=1.0 if command>0 else -1.0
    t=math.tan(command)
    rack=math.atan(t/(1.0+sign*abs(hub[0])*t/sc.WHEELBASE))
    return qa.ack(rack,hub[0],sc.WHEELBASE)

def run(path):
    M,G=sc.load_tris_by_group(path)
    unknown=sorted(set(int(x) for x in np.unique(M["g"]))-set(range(9)))
    if unknown:
        raise RuntimeError(f"Unknown groups: {unknown}")
    body=sc.Tree(G[0])
    fg=M["g"][M["I"][:,0]]
    out=[]
    spins=[math.radians(a) for a in range(0,360,45)]
    for gid,(wn,hub,front,cg) in sc.HUBS.items():
        W=G[gid];C=G[cg]
        roles=M["m"][M["I"][fg==gid,0]]
        tire=W[roles==10];rim=W[roles!=10]
        cal=sc.Tree(C)
        trees={"tire_body":body,"wheel_caliper":cal,"other_rotating_body":body}
        for rng in ("static","real80","univ220"):
            if rng=="static":
                bumps=[0];commands=[0.0];spins_here=[0.0]
            else:
                amp=80 if rng=="real80" else 220
                bumps=[-amp,-amp/2,0,amp/2,amp]
                commands=[-.52,-.26,0.0,.26,.52] if front else [0.0]
                spins_here=spins
            acc={k:[0,999.0] for k in list(trees)+["whole_wheel_body"]}
            def add(k,tree,A):
                h,d=query(tree,A)
                acc[k][0]=max(acc[k][0],int(h))
                acc[k][1]=min(acc[k][1],float(d)*1000)
            for sp in spins_here:
                add("wheel_caliper",cal,qa.transform(W,hub,spin=sp))
            for b in bumps:
                for cmd in commands:
                    yaw=steering(cmd,hub) if front else 0.0
                    for sp in spins_here:
                        kw=dict(yaw=yaw,bump=b/1000,spin=sp)
                        add("tire_body",body,qa.transform(tire,hub,**kw))
                        add("other_rotating_body",body,qa.transform(rim,hub,**kw))
                        add("whole_wheel_body",body,qa.transform(W,hub,**kw))
            out.append(dict(lod="",wheel=wn,range=rng,
                **{k:acc[k][0] for k in acc},
                **{k+"_mm":round(acc[k][1],2) for k in acc},
                poses=len(bumps)*len(commands)*len(spins_here)))
        del cal
    return out

def main():
    with tempfile.TemporaryDirectory() as td:
        td=Path(td)
        data={};hashes={}
        for lod in ("near","far"):
            paths={"baseline":ROOT/f"extracted/{lod}.bin"}
            for ver,commit in COMMITS.items():
                p=td/f"{ver}_{lod}.bin"
                p.write_bytes(subprocess.check_output(["git","-C",str(GIT),"show",f"{commit}:candidates/brute-gtx/mesh/{lod}.bin"]))
                paths[ver]=p
            paths["v4.1"]=ROOT/f"mesh/{lod}.bin"
            for ver,p in paths.items():
                print("Sweeping",ver,lod,flush=True)
                hashes[f"{ver}_{lod}"]=hashlib.sha256(p.read_bytes()).hexdigest()
                for r in run(p):
                    r["lod"]=lod
                    data[(ver,lod,r["wheel"],r["range"])]=r
    rows=[]
    for lod in ("near","far"):
      for gid,(wn,_,__,___) in sc.HUBS.items():
       for rng in ("static","real80","univ220"):
        for metric in ("tire_body","wheel_caliper","other_rotating_body","whole_wheel_body"):
            row=dict(lod=lod,wheel=wn,range=rng,metric=metric)
            for ver in ("baseline","v3","v4","v4.1"):
                r=data[(ver,lod,wn,rng)]
                row[ver+"_hits"]=r[metric]
                row[ver+"_min_mm"]=r[metric+"_mm"]
            row["v4.1_le_baseline"]=row["v4.1_hits"]<=row["baseline_hits"]
            row["poses"]=data[("baseline",lod,wn,rng)]["poses"]
            rows.append(row)
    with (ROOT/"data/v4_1_sweep_comparison.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    failures=[r for r in rows if not r["v4.1_le_baseline"]]
    summary=dict(hashes=hashes,
        sampling=dict(bumpsMm={"static":[0],"real80":[-80,-40,0,40,80],"univ220":[-220,-110,0,110,220]},
                      innerSteeringRad=[-.52,-.26,0,.26,.52],rearSteeringRad=[0],
                      spinDeg=[0,45,90,135,180,225,270,315],ackermann=True),
        rows=rows,failures=failures)
    (ROOT/"data/v4_1_sweep_comparison.json").write_text(json.dumps(summary,indent=2)+chr(10))

    print("Completed",len(rows),"comparison rows;",len(failures),"above baseline.")
    for r in rows:
        if r["metric"] in ("tire_body","wheel_caliper","other_rotating_body"):
            print(r["lod"],r["wheel"],r["range"],r["metric"],
                  " / ".join(f'{r[v+"_hits"]}({r[v+"_min_mm"]})' for v in ("baseline","v3","v4","v4.1")))

if __name__=="__main__":
    main()
