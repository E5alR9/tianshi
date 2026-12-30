#!/usr/bin/env python3
"""輕量確認：保留原版正確的 role 12，零法線為 0，索引有效。"""
import sys
from pathlib import Path
import numpy as np
from build_fix import ROOT,NAMES,decode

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
sys.exit(1 if failed else 0)
