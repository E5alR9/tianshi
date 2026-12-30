#!/usr/bin/env python3
"""輕量確認：保留原版正確的 role 12，零法線為 0，索引有效。"""
import sys, struct, subprocess
from pathlib import Path
import numpy as np
from build_fix import ROOT,REPO,NAMES,decode,positions

folder=Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'media'
failed=False
for lod,name in NAMES.items():
 v,idx,stride=decode((folder/name).read_bytes())
 original,_,_=decode((ROOT/'baseline'/f'f40_{lod}.bin').read_bytes())
 zero=int(np.count_nonzero(np.all(v[:,6:9]==0,axis=1)))
 bad=int(np.count_nonzero((idx<0)|(idx>=len(v))))
 preserved=bool(np.array_equal(v[:len(original),9:11],original[:,9:11]))
 rotating=int(np.count_nonzero((v[:,9]==12)&np.isin(v[:,10],[1,2,3,4])))
 counts={int(g):int(np.count_nonzero((v[idx[:,0],9]==12)&(v[idx[:,0],10]==g))) for g in range(9)}
 print(f'{lod} {name}: role12={ {g:c for g,c in counts.items() if c} }, rotatingRole12={rotating}, '
       f'originalRolesAndGroupsPreserved={preserved}, zeroNormals={zero}, badIndices={bad}')
 failed|=bool(zero or bad or rotating or not preserved)
 require_data=(folder/name).read_bytes()
 ax=struct.unpack_from('<fff',require_data,8)
 base_data=(ROOT/'baseline'/f'f40_{lod}.bin').read_bytes()
 bv,bi,_=decode(base_data)
 p=positions(v)
 area=np.linalg.norm(np.cross(p[idx[:,1]]-p[idx[:,0]],p[idx[:,2]]-p[idx[:,0]]),axis=1)/2 if not bad else np.array([0.])
 degenerate=int((area<1e-12).sum())
 plate=(v[idx[:,0],10]==0)&(v[idx[:,0],9]==28) if not bad else np.zeros(len(idx),bool)
 unique=len(np.unique(v.view('V12').ravel()))
 fmt=bool(require_data[8:20]==base_data[8:20] and
   sorted(set(v[idx.ravel(),10].tolist()))==list(range(9)) and
   int(plate.sum())==4 and len(np.unique(idx[plate]))==8 and degenerate==0 and
   (lod!='far' or (stride==2 and len(v)<=65535 and unique<=65535)) and
   np.array_equal(p.min(0),positions(bv).min(0)) and np.array_equal(p.max(0),positions(bv).max(0)))
 print(f'{lod}: format={fmt}, degenerate={degenerate}, indices=uint{stride*8}')
 failed|=not fmt

if len(sys.argv)<=1:
 def git(*a):return subprocess.check_output(['git','-C',str(REPO),*a],text=True).splitlines()
 base='6f4e82f95481a1f1e4507478b2afa3917fc6cd7a'
 changed=set(git('diff','--name-only',base))|set(git('ls-files','--others','--exclude-standard'))
 outside=sorted(x for x in changed if x and x not in {'REPORT.md','PROGRESS.md'} and not x.startswith('candidates/f40/'))
 branch=git('branch','--show-current')
 scope=branch==['candidate/f40-grok'] and not outside
 print(f'scope={scope}, branch={branch}, outside={outside}')
 failed|=not scope
sys.exit(1 if failed else 0)
