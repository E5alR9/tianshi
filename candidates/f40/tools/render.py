#!/usr/bin/env python3
"""Small CPU raster preview; uses no Blender."""
import sys, ctypes, math, json
sys.dont_write_bytecode=True
import numpy as np
from PIL import Image,ImageDraw
import qa

def panel(M,view,title,rack=0,hide_body=False,size=(720,400)):
 W,H=size
 p=M['p'];I=M['I'];G=M['G'];R=M['R'];T=p[I].copy()
 L=sum(M['ax'][:2])
 for g,w in M['wheels'].items():
  hub=[w['pivot'],w['hy'],w['hz']]
  yaw=qa.ack(rack,w['pivot'],L) if g<=2 else 0
  for gg in [g,g+4]:
   T[G==gg]=qa.transform(T[G==gg],hub,yaw)
 if view=='side': cam=np.array([1.,0,0]); center=np.array([0,-.09,.60]);scale=150
 elif view=='front': cam=np.array([.65,-.72,.30]);center=np.array([0,-.09,.52]);scale=137
 elif view=='rear':cam=np.array([-.65,.72,.30]);center=np.array([0,-.09,.52]);scale=137
 elif view=='front_direct':cam=np.array([0.,-1,0]);center=np.array([0,0,.58]);scale=145
 elif view=='rear_direct':cam=np.array([0.,1,0]);center=np.array([0,0,.58]);scale=145
 elif view=='top':cam=np.array([0.,0,1]);center=np.array([0,-.09,.5]);scale=145
 elif view in ['fl','rl']:
  cam=np.array([1.,0,0]);center=np.array([0,-L/2 if view=='fl' else L/2,.40]);scale=410
 elif view=='fl34':
  cam=np.array([.7,-.7,.18]);center=np.array([.75,-L/2,.40]);scale=390
 elif view=='wheel':
  cam=np.array([1.,-.35,.12]);center=np.array([.8,-L/2,.35]);scale=450
 cam=cam/np.linalg.norm(cam)
 right=np.array([0.,1,0]) if view=='top' else np.cross([0,0,1],cam);right/=np.linalg.norm(right)
 up=np.cross(cam,right)
 keep=np.ones(len(T),bool)
 if hide_body:keep=G!=0
 T=T[keep];rr=R[keep];gg=G[keep]
 n=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0])
 n/=np.maximum(np.linalg.norm(n,axis=1)[:,None],1e-15)
 cols=np.tile([95,98,104],(len(T),1)).astype(float)
 palette={1:[242,15,20],2:[36,65,90],3:[55,56,60],4:[65,67,73],5:[30,30,33],6:[190,193,198],
 7:[140,143,150],8:[230,240,255],9:[220,30,25],10:[42,42,45],11:[75,76,80],12:[255,0,255],13:[225,180,65],14:[45,45,50],
 15:[100,150,190],16:[50,50,55],19:[60,60,60],25:[65,65,65],27:[160,160,160],28:[230,230,230]}
 for k,v in palette.items():cols[rr==k]=v
 light=cam*.65+np.array([-.15,-.25,.7]);light/=np.linalg.norm(light)
 shade=.38+.62*np.abs(n@light)
 cols=qa.arr(np.clip(cols*shade[:,None],0,255))
 q=T-center
 S=np.empty_like(q)
 S[:,:,0]=W/2+(q@right)*scale
 S[:,:,1]=H/2-(q@up)*scale
 S[:,:,2]=-(q@cam)
 S=qa.arr(S)
 img=np.full((H,W,3),225,np.uint8);zb=np.full((H,W),1e9,np.float64)
 qa.LIB.render(qa.ptr(S),qa.ptr(cols),ctypes.c_int(len(S)),ctypes.c_int(W),ctypes.c_int(H),qa.ptr(img),qa.ptr(zb))
 im=Image.fromarray(img);dr=ImageDraw.Draw(im)
 from PIL import ImageFont
 font=ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',14)
 dr.text((10,8),'現況｜'+title.replace('CURRENT - no before/after comparison | ',''),fill=(0,0,0),font=font)
 if view in ['fl','rl']:
  w=M['wheels'][2 if view=='fl' else 4]
  def proj(y,z):
   a=np.array([w['cx'],y,z])-center
   return (W/2+(a@right)*scale,H/2-(a@up)*scale)
  y0=w['hy'];z0=w['hz'];r=w['R']
  pts=[proj(y0+r*math.cos(a),z0+r*math.sin(a)) for a in np.linspace(0,2*math.pi,121)]
  dr.line(pts,fill=(0,190,70),width=2)
  for b,col in [(.050,(20,100,255)),(.105,(255,0,180))]:
   pts=[proj(y0+r*math.cos(a),z0+b+r*math.sin(a)) for a in np.linspace(0,math.pi,61)]
   dr.line(pts,fill=col,width=2)
  dr.text((10,H-20),'green: rest tyre | blue: +50 mm | magenta: +105 mm',fill=(0,0,0))
 return im

def make(name,items,cols=2):
 ims=[]
 (qa.ROOT/'renders').mkdir(exist_ok=True)
 for key,it in items:
  im=panel(**it)
  im.save(qa.ROOT/'renders'/(key+'.png'))
  ims.append(im)
 w,h=ims[0].size
 out=Image.new('RGB',(w*cols,h*math.ceil(len(ims)/cols)),(255,255,255))
 for i,im in enumerate(ims):out.paste(im,((i%cols)*w,(i//cols)*h))
 out.save(qa.ROOT/'renders'/name)

if __name__=='__main__':
 n=qa.load('near')
 make('overview.png',[
 ('front',dict(M=n,view='front_direct',title='F40 近景｜正面')),
 ('rear',dict(M=n,view='rear_direct',title='F40 近景｜背面')),
 ('side',dict(M=n,view='side',title='F40 近景｜駕駛者左側')),
 ('front34',dict(M=n,view='front',title='F40 近景｜前 3/4')),
 ('rear34',dict(M=n,view='rear',title='F40 近景｜後 3/4')),
 ('top',dict(M=n,view='top',title='F40 近景｜俯視'))])
