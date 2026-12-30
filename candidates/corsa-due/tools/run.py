#!/usr/bin/python3
import sys, subprocess, json, hashlib, tempfile, os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from sweeps import *

BASE='7104ab9fa16b1f8a2e1c9ae71b407ffef2698b89'
def sha(b):return hashlib.sha256(b).hexdigest()
def git(*args):
 return subprocess.run(['git','-C',str(REPO),*args],capture_output=True)

def reproduce():
 with tempfile.TemporaryDirectory(prefix='corsa-rebuild-') as td:
  p=subprocess.run(['node',str(ROOT/'tools/extract.cjs'),str(REPO),td],check=True,capture_output=True)
  original=json.loads((ROOT/'mesh/manifest.json').read_text())
  rebuilt=json.loads((Path(td)/'manifest.json').read_text())
  assert original['car']==23 and car_name()=='CORSA DUE'
  rows={}
  basepaths=['packages.js',*sorted(set(a['pack'] for a in original['assets'].values()))]
  hasbase=git('cat-file','-e',BASE+'^{commit}').returncode==0
  base_same=None
  if hasbase:
   base_same=all(git('show',BASE+':'+f).stdout==(REPO/f).read_bytes() for f in basepaths)
  for k,a in original['assets'].items():
   d=(ROOT/'mesh'/a['file']).read_bytes()
   b=(Path(td)/a['file']).read_bytes()
   rows[k]=dict(pack=a['pack'],offset=a['offset'],sha256_delivered=sha(d),sha256_rebuilt=sha(b),
                identical=d==b and sha(d)==a['sha256'],checksum_verified=rebuilt['assets'][k]['checksumVerified'])
   assert rows[k]['identical'],f'Rebuild mismatch: {k}'
  assert base_same is not False,'Source packages differ from original main baseline'
  save('rebuild.json',dict(base=BASE,base_packages_identical=base_same,assets=rows))
  return td

def car_name():
 lines=(REPO/'track.js').read_text().splitlines()
 rows=[l for l in lines if l.startswith(" ['")]
 return "CORSA DUE" if rows[23].startswith(" ['CORSA','DUE'") else ''

def rigid(cars):
 rows=[]
 for lod,c in cars.items():
  m=c.m
  for g,w in c.w.items():
   freq=1.68 if g<=2 else 1.75
   share=.46 if g<=2 else .54
   W=38*(freq/1.55)**2
   rest=.25+9.81/(4*W)
   loaded=rest-(share/2)*9.81/W
   hi=int(math.ceil((loaded-(rest-.22))*1000))
   lo=int(math.floor(-(rest-loaded)*1000))
   for rack in poses(c,g):
    yaw=ack(rack,w['h'][0],float(m['ax'][0]+m['ax'][1]))
    poses_b=sorted(set(list(range(lo,hi+1,5))+[0,hi]))
    worst=1e9;count=0;worstloc=None;peak=0
    for b in poses_b:
      d=c.cylinder(g,yaw,b/1000);j=int(np.argmin(d))
      if d[j]<TOL:count+=1
      peak=max(peak,int((d<TOL).sum()))
      if d[j]<worst:worst=float(d[j]);worstloc=loc(c,g,j)
    endpoint={}
    for name,b in [('lower',lo),('upper',hi)]:
      nt,_=c.intersections((m['group']==g)&(m['role']==10),w['B'],g,yaw,b/1000)
      nc,_=c.intersections(m['group']==g+4,w['B'],g,yaw,b/1000)
      nw,_=c.intersections((m['group']==g)&(m['role']!=10),w['B'],g,yaw,b/1000)
      endpoint.update({name+'_tyre_pairs':nt,name+'_caliper_pairs':nc,name+'_wheel_component_pairs':nw})
    rows.append(dict(lod=lod,wheel=w['label'],rack_rad=rack,wheel_angle_deg=round(math.degrees(yaw),2),
      lower_mm=lo,upper_mm=hi,poses=len(poses_b),collision_poses=count,peak_colliding_body_triangles=peak,
      min_clearance_mm=mm(worst),**worstloc,**endpoint))
 csvout('rigid_range.csv',rows)

def references():
 src='https://www.ferrari.com/en-EN/corporate/articles/296-gts-defining-the-concept-of-driving-thrills-including-top-down'
 rows=[
 ['Ferrari 296 GTS','長×寬×高','4565×1958×1191 mm','官方',src],
 ['Ferrari 296 GTS','軸距','2600 mm','官方',src],
 ['Ferrari 296 GTS','前／後輪距','1665／1632 mm','官方',src],
 ['Ferrari 296 GTS','前胎／後胎','245/35 ZR20／305/35 ZR20','官方',src],
 ['Ferrari 296 GTS','前／後胎計算外徑','679.5／721.5 mm','由官方輪胎尺寸計算',src],
 ['Ferrari 296 GTS','靜態輪拱間隙','未公布','查無官方資料',src],
 ['同級低底盤跑車','視覺參考拱頂間隙','約 20–50 mm','工程估計，非實測','本報告粗估；不能視為 Ferrari 官方值'],
 ['BMW M2 G87','車主目測輪拱間隙','三根手指，約 50–60 mm','工程估計（其他車型）','既有 arch-report：Bimmerpost〈G87 M2 Walkaround & Ride Height Wheel Gap Closeup〉'],
 ['CORSA DUE','遊戲模型長×寬×高','4739.9×2184×1048.3 mm（z 最低至最高 1049.3 mm）','遊戲模型量測','mesh/car23.bin'],
 ]
 csvout('references.csv',[dict(vehicle=a[0],item=a[1],value=a[2],category=a[3],source=a[4]) for a in rows])

def scope():
 def out(*a):
  p=git(*a);return p.stdout.decode().strip() if p.returncode==0 else None
 branch=out('branch','--show-current')
 files=set((out('diff','--name-only',BASE) or '').splitlines())
 files.update((out('ls-files','--others','--exclude-standard') or '').splitlines())
 outside=sorted(f for f in files if f and not f.startswith('candidates/corsa-due/'))
 save('scope.json',dict(branch=branch,base=BASE,outside_changes=outside,
   changed_files_count=len([f for f in files if f]),
   passed=branch=='candidate/corsa-due-grok' and not outside))

def compare_images(cars):
 # Same camera and lighting for the original main extraction and delivered baseline.
 with tempfile.TemporaryDirectory(prefix='corsa-before-') as td:
  subprocess.run(['node',str(ROOT/'tools/extract.cjs'),str(REPO),td],check=True,capture_output=True)
  rows=[]
  for lod,name in [('near','car23.bin'),('far','far23.bin')]:
   c=cars[lod]
   after,_,_=view(c,(1,-1.15,.48))
   current=c.m
   try:
    c.m=parse(Path(td)/name)
    before,_,_=view(c,(1,-1.15,.48))
   finally:c.m=current
   rows.extend([label(before,f'CORSA DUE {lod} - main before'),label(after,f'CORSA DUE {lod} - baseline after (unchanged)')])
  sheet(rows,2,RENDERS/'before_after.png')

if __name__=='__main__':
 reproduce()
 a=Car('near');b=Car('far',a.hubwidth);cars={'near':a,'far':b}
 inventory(cars);format_checks(cars)
 profiles(cars)
 run_sweeps(cars)
 rigid(cars)
 visible_profiles(cars)
 references()
 hl={}
 for lod,c in cars.items():
  for g,w in c.w.items():
   d=c.cylinder(g);hl[(lod,g)]=w['bi'][d<TOL]
 render_all(cars,highlights=hl)
 compare_images(cars)
 scope()
 print('QA measurements complete',flush=True)
