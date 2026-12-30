#!/usr/bin/env python3
"""輕量確認：role 12、零法線、索引。"""
import sys
from pathlib import Path
import numpy as np
from build_fix import ROOT,NAMES,decode

folder=Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'media'
failed=False
for lod,name in NAMES.items():
 v,idx,stride=decode((folder/name).read_bytes())
 role12=int(np.count_nonzero(v[:,9]==12))
 zero=int(np.count_nonzero(np.all(v[:,6:9]==0,axis=1)))
 bad=int(np.count_nonzero((idx<0)|(idx>=len(v))))
 print(f'{lod} {name}: role12={role12}, zeroNormals={zero}, badIndices={bad}')
 failed|=bool(role12 or zero or bad)
sys.exit(1 if failed else 0)
