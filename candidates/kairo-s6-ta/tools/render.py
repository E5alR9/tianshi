#!/usr/bin/env python3
"""Current-state orthographic previews; no game assets are modified."""
import sys, ctypes, subprocess, tempfile, argparse
sys.dont_write_bytecode=True
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from format_check import parse

PALETTE={1:[57,215,170],2:[30,55,75],3:[65,66,70],4:[72,76,82],5:[38,39,43],6:[192,195,200],
7:[145,148,154],8:[235,242,255],9:[220,30,25],10:[43,44,46],12:[245,65,20],14:[50,52,58],
16:[55,55,60],19:[60,60,60],25:[65,65,65],27:[160,160,160],28:[230,230,230]}

def main():
 ap=argparse.ArgumentParser();ap.add_argument('src');ap.add_argument('out');ap.add_argument('--compare')
 a=ap.parse_args();out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
 here=Path(__file__).resolve().parent
 with tempfile.TemporaryDirectory() as td:
  # Render function is kept in this directory for reproducibility.
  so=Path(td)/'render.so'
  subprocess.run(['gcc','-O3','-shared','-fPIC',str(here/'render.c'),'-lm','-o',str(so)],check=True)
  lib=ctypes.CDLL(str(so))
  font=ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',20)
  def panel(M,view,title,mode='all',highlight=False):
   W,H=900,500
   views={
    'front':([0,-1,0],[0,0,.68],175),
    'rear':([0,1,0],[0,0,.68],175),
    'side':([1,0,0],[0,0,.66],170),
    'right':([-1,0,0],[0,0,.66],170),
    'top':([0,0,1],[0,0,.6],165),
    'iso':([.75,-.8,.38],[0,0,.62],145),
    'reariso':([-.75,.8,.38],[0,0,.62],145),
    'under':([.5,-.5,-.7],[0,0,.4],140),
    'fl':([1,0,0],[1,-1.315,.45],450),
    'rl':([1,0,0],[1,1.305,.45],450),
    'innerfl':([-1,-.25,.1],[.9,-1.315,.4],450),
    'innerrl':([-1,.25,.1],[.9,1.305,.4],450)}
   cam,center,scale=views[view]
   cam=np.array(cam,float);cam/=np.linalg.norm(cam)
   if view=='top':right=np.array([0.,1,0]);up=np.cross(cam,right)
   else:
    right=np.cross([0,0,1],cam);right/=np.linalg.norm(right);up=np.cross(cam,right)
   F=M['idx'].reshape(-1,3);T=M['p'][F];G=M['g'][F[:,0]];R=M['m'][F[:,0]]
   keep=np.ones(len(T),bool)
   if mode=='cut':
    # Hide the opposite side and central interior to show inside of left wheels.
    keep=(T[:,:,0].max(1)>.55)
   if mode=='wheels':keep=G!=0
   T=T[keep];G=G[keep];R=R[keep]
   n=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]);n/=np.maximum(np.linalg.norm(n,axis=1)[:,None],1e-15)
   cols=np.tile([110.,110,110],(len(T),1))
   for k,v in PALETTE.items():cols[R==k]=v
   if highlight:
    cols[G>0]*=.8
   light=cam*.65+np.array([-.15,-.25,.7]);light/=np.linalg.norm(light)
   cols=np.ascontiguousarray(np.clip(cols*(.4+.6*np.abs(n@light))[:,None],0,255))
   q=T-np.array(center)
   S=np.ascontiguousarray(np.stack([W/2+(q@right)*scale,H/2-(q@up)*scale,-(q@cam)],axis=-1),dtype=np.float64)
   img=np.full((H,W,3),226,np.uint8);zb=np.full((H,W),1e9,np.float64)
   p=lambda x:ctypes.c_void_p(x.ctypes.data)
   lib.render(p(S),p(cols),ctypes.c_int(len(S)),ctypes.c_int(W),ctypes.c_int(H),p(img),p(zb))
   im=Image.fromarray(img);d=ImageDraw.Draw(im);d.text((12,10),title,fill=(0,0,0),font=font)
   return im
  near=parse(Path(a.src)/'near.bin');far=parse(Path(a.src)/'far.bin')
  def sheet(name,items,cols=2):
   ims=[panel(*it[:2],**it[2]) for it in items]
   # rendered below
   im=Image.new('RGB',(900*cols,500*((len(ims)+cols-1)//cols)),(255,255,255))
   for i,x in enumerate(ims):im.paste(x,((i%cols)*900,(i//cols)*500))
   im.save(out/name)
  sheet('overview_near.png',[
   (near,'front',dict(title='KAIRO S6 TA near｜正面（自 −Y 看向車頭）')),
   (near,'rear',dict(title='KAIRO S6 TA near｜背面')),
   (near,'side',dict(title='near｜駕駛者左側 +X；車頭在左（−Y）')),
   (near,'top',dict(title='near｜俯視')),
   (near,'iso',dict(title='near｜前側；橘紅色為 role 12')),
   (near,'reariso',dict(title='near｜後側'))])
  sheet('wheels_arches.png',[
   (near,'fl',dict(title='near｜左前輪')),
   (near,'rl',dict(title='near｜左後輪')),
   (near,'innerfl',dict(title='near｜左前輪內側（隱藏中央及另一側）',mode='cut')),
   (near,'innerrl',dict(title='near｜左後輪內側（隱藏中央及另一側）',mode='cut')),
   (far,'side',dict(title='far｜駕駛者左側')),
   (near,'under',dict(title='near｜車底'))])
  if a.compare:
   other=parse(a.compare)
   sheet('compare_s6_ta.png',[
    (other,'iso',dict(title='對照：KAIRO S6（ID 1），使用相同顯示配色')),
    (near,'iso',dict(title='KAIRO S6 TA（ID 20），相同鏡頭與光線')),
    (other,'side',dict(title='KAIRO S6（ID 1）側視')),
    (near,'side',dict(title='KAIRO S6 TA（ID 20）側視'))])

if __name__=='__main__':main()
