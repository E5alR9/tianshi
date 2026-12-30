#!/usr/bin/env python3
"""Create engine-coordinate baseline GLBs by adding one rigid root transform.
The original binary chunk, node hierarchy and PBR materials remain unchanged."""
import argparse, json, struct
from pathlib import Path
import numpy as np
from glb_io import read_glb, load, sha, LODS, ROT, GLTF_TO_BLENDER

BASE=Path(__file__).resolve().parent.parent
def convert(src,dst):
    doc,binary=read_glb(src)
    C=GLTF_TO_BLENDER
    G=np.linalg.inv(C)@ROT@C
    M=np.eye(4);M[:3,:3]=G
    doc['nodes'].append(dict(name='TIANSHI_ENGINE_AXES',matrix=M.T.reshape(-1).tolist(),
                             children=[],extras=dict(engine_axes='+X driver left, -Y forward, +Z up; converted through standard glTF Y-up')))
    root=len(doc['nodes'])-1
    scene=doc['scenes'][doc.get('scene',0)]
    doc['nodes'][root]['children']=list(scene['nodes'])
    scene['nodes']=[root]
    j=json.dumps(doc,separators=(',',':'),ensure_ascii=False).encode()
    j+=b' '*((-len(j))%4)
    total=12+8+len(j)+8+len(binary)
    dst.parent.mkdir(parents=True,exist_ok=True)
    dst.write_bytes(struct.pack('<4sII',b'glTF',2,total)+struct.pack('<I4s',len(j),b'JSON')+j+
                    struct.pack('<I4s',len(binary),b'BIN\x00')+binary)

def verify(src,dst):
    a,ab=read_glb(src);b,bb=read_glb(dst)
    assert ab==bb,'Binary geometry changed'
    assert a['materials']==b['materials'],'PBR materials changed'
    for key in ('meshes','accessors','bufferViews','textures','images','samplers'):
        assert a.get(key)==b.get(key),key+' changed'
    x=load(src,engine=True);y=load(dst,engine=False)
    assert len(x['parts'])==len(y['parts'])
    err=max(float(np.abs(p['vertices']-q['vertices']).max()) for p,q in zip(x['parts'],y['parts']))
    assert err<1e-6,err
    hubs={w:y['nodes']['SUSP_'+w]['position'].tolist() for w in ('FL','FR','RL','RR')}
    assert hubs['FL'][0]>0 and hubs['RL'][0]>0 and hubs['FR'][0]<0 and hubs['RR'][0]<0
    assert hubs['FL'][1]<0<hubs['RL'][1]
    return dict(file=dst.name,sha256=sha(dst),source_sha256=sha(src),max_coordinate_error_m=err,
                materials_preserved=len(a['materials']),binary_chunk_identical=True,hubs=hubs)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--source',type=Path,default=BASE/'source')
    ap.add_argument('--out',type=Path,default=BASE/'engine')
    a=ap.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    res={}
    for lod in ('near','mid','far'):
        src=a.source/LODS[lod];dst=a.out/f'BMW-i8-{lod}-engine.glb'
        convert(src,dst);res[lod]=verify(src,dst)
        print(lod,res[lod]['sha256'],'PBR preserved')
    (a.out/'conversion.json').write_text(json.dumps(res,indent=2)+'\n')
if __name__=='__main__':main()
