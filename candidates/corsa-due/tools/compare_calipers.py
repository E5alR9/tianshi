#!/usr/bin/python3
"""Compare orange-red caliper pixels in the isolated garage screenshots."""
import json
from pathlib import Path
import numpy as np
from PIL import Image

ROOT=Path(__file__).resolve().parent.parent
p=ROOT/'data/v1_garage_calipers.json'
d=json.loads(p.read_text())
shots={s['file']:s for s in d['screenshots']}

def red(a):
 r,g,b=[a[:,:,i].astype(int) for i in range(3)]
 return (r>65)&(r>g*1.65)&(r>b*1.45)

results={}
allok=bool(not d.get('failure') and not d['errors'] and len(d['screenshots'])==6 and d.get('state',{}).get('state')=='garage')
manifest=json.loads((ROOT/'mesh/v1/manifest.json').read_text())
for lod in ['near','far']:
 entries=[shots['renders/v1_calipers_'+lod+'_'+c+'.png'] for c in ['blue_spin0','green_spin0','blue_spin90']]
 ims=[np.array(Image.open(ROOT/e['file']).convert('RGB')) for e in entries]
 camera=all(e['camera']==entries[0]['camera'] for e in entries)
 wheelres={}
 for w in ['FL','RL']:
  x,y=map(lambda q:int(round(q)),entries[0]['wheels'][w])
  crops=[im[y-90:y+90,x-90:x+90] for im in ims]
  masks=[red(c) for c in crops]
  base=masks[0]
  centroids=[]
  for m in masks:
   yy,xx=np.nonzero(m)
   centroids.append([float(xx.mean()-90),float(yy.mean()-90)] if len(xx) else [0.,0.])
  out={'red_pixels':[int(m.sum()) for m in masks]}
  for j,label in [(1,'paint_change'),(2,'wheel_rotation')]:
   union=base|masks[j]
   out[label+'_red_iou']=round(float((base&masks[j]).sum()/max(1,union.sum())),4)
  diff=np.abs(crops[0].astype(int)-crops[2].astype(int)).max(2)
  out['rotation_changed_wheel_pixels']=int((diff>20).sum())
  out['paint_change_mean_red_rgb_diff']=round(float(np.abs(crops[0].astype(int)-crops[1].astype(int))[base].mean()),3) if base.any() else None
  # Rotating spokes occlude different portions of a stationary caliper.
  out['red_centroid_from_wheel_center_px']=[[round(v,2) for v in c] for c in centroids]
  out['red_centroid_angle_deg']=[round(float(np.degrees(np.arctan2(c[1],c[0]))),2) for c in centroids]
  out['rotation_centroid_distance_px']=round(float(np.linalg.norm(np.array(centroids[2])-np.array(centroids[0]))),2)
  angles=np.full(base.shape,0.)
  yy,xx=np.indices(base.shape)
  angles=np.abs(np.degrees(np.arctan2(yy-90,xx-90)))
  out['red_fraction_within_45deg_of_caliper_side']=[round(float((m&(angles<=45)).sum()/max(1,m.sum())),4) for m in masks]
  wheelres[w]=out
  allok &= bool(base.sum()>10 and out['paint_change_red_iou']>.9 and out['rotation_centroid_distance_px']<12
                and min(out['red_fraction_within_45deg_of_caliper_side'])>.98 and out['rotation_changed_wheel_pixels']>100)

 # Measure paint change above and between the wheels.
 x0=int(entries[0]['wheels']['FL'][0])+120
 x1=int(entries[0]['wheels']['RL'][0])-120
 y=int(entries[0]['wheels']['FL'][1])
 body0=ims[0][y-60:y+20,x0:x1].astype(int)
 body1=ims[1][y-60:y+20,x0:x1].astype(int)
 body=int((np.abs(body0-body1).max(2)>25).sum())
 expected=manifest[lod]['after']
 matches=all(e['vertices']==expected['vertices'] and e['indices']==expected['triangles']*3 for e in entries)
 matches &= d['sha256'][lod]==expected['sha256']
 allok &= camera and body>100 and matches
 results[lod]=dict(same_camera=camera,matches_delivered_mesh=bool(matches),paint_changed_body_pixels=body,wheels=wheelres)
d['comparison']=results
d['passed']=bool(allok)
p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+chr(10),encoding='utf-8')
print(json.dumps({'passed':d['passed'],'comparison':results},ensure_ascii=False,indent=2))
raise SystemExit(0 if allok else 1)
