#!/usr/bin/env python3
"""Car-specific suspension envelopes relative to the delivered model pose."""
import json, re, sys, csv, subprocess
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[3]

def definitions():
 # Read the packed physics runtime using the package manifest.
 js="""
 const fs=require('fs');const s=fs.readFileSync('packages.js','utf8');
 const m=s.match(/"media\\/physics0\\.bin":\\[(".*?"),(\\d+),(\\d+)\\]/);
 if(!m)throw Error('physics missing');
 const f=fs.openSync(JSON.parse(m[1]),'r'),b=Buffer.alloc(+m[3]);
 fs.readSync(f,b,0,b.length,+m[2]);fs.closeSync(f);process.stdout.write(b);
 """
 s=subprocess.check_output(['node','-e',js],cwd=ROOT).decode()
 a=s.index('{id:20,name:"KAIRO S6 TA"')
 spec=s[a:s.index('hulls:',a)]
 def num(k):return float(re.search(r'\b'+k+r':([-.+\d.]+)',spec).group(1))
 fw=num('frontWeight')
 m=re.search(r'O=([\d.]+)\*\(v/([\d.]+)\)\*\*2,V=j\.y\+([\d.]+),K=([\d.]+)\+([\d.]+)/\((\d+)\*O\)',s)
 if not m or 'setWheelMaxSuspensionTravel(Z,.22)' not in s:
  raise RuntimeError('Rigid suspension definition changed; review travel calculation')
 coef,norm,hard,k0,grav,div=map(float,m.groups())
 rows=[]
 for axle,f,share in [('front',num('frontFrequency'),fw),('rear',num('rearFrequency'),1-fw)]:
  stiffness=coef*(f/norm)**2
  rest=k0+grav/(div*stiffness)
  loaded=rest-(share/2)*grav/stiffness
  rows.append(dict(mode='rigid',axle=axle,frequency_hz=f,stiffness=round(stiffness,6),
   rest_length_mm=round(rest*1000,5),loaded_compression_from_model_mm=round((hard-loaded)*1000,5),
   min_mm=round((hard-rest)*1000,5),max_mm=round((hard-(rest-.220))*1000,5),
   source='media/physics0.bin id 20; relative to modeled wheel position'))
 # Classic body heave: wheel motion relative to body is opposite.
 heaves=[]
 for fn in ['track.js','practice-worker.js']:
  t=(ROOT/fn).read_text()
  m=re.search(r'c\.heave=limit\(c\.heave\+c\.damper\*dt,([-.+\d]+),([-.+\d]+)\)',t)
  if not m:raise RuntimeError('Classic heave definition changed')
  heaves.append(tuple(map(float,m.groups())))
 if heaves[0]!=heaves[1]:raise RuntimeError('Classic travel differs between game scripts')
 lo,hi=heaves[0]
 for axle in ['front','rear']:
  rows.append(dict(mode='classic',axle=axle,frequency_hz='',stiffness='',rest_length_mm='',
   loaded_compression_from_model_mm=0,min_mm=-hi*1000,max_mm=-lo*1000,
   source='track.js:343; practice-worker.js:343; vertical heave only'))
 return rows

def samples(lo,hi):
 vals=[lo,hi,0.0]
 vals += [float(x) for x in range(-100,191,10) if lo<x<hi]
 return sorted(set(round(float(v),5) for v in vals))

if __name__=='__main__':
 out=Path(sys.argv[1]);rows=definitions()
 with open(out/'travel_ranges.csv','w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator=chr(10));w.writeheader();w.writerows(rows)
 for r in rows:print(r)
