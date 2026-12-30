#!/usr/bin/env python3
"""Draw orthographic side sections and a bump-stop chart with Pillow."""
import argparse,csv,json,math
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from glb_io import load,LODS
from measure import BASE

ap=argparse.ArgumentParser()
ap.add_argument('--source',type=Path,default=BASE/'source')
ap.add_argument('--data',type=Path,default=BASE/'data')
ap.add_argument('--out',type=Path,default=BASE/'renders')
a=ap.parse_args();a.out.mkdir(parents=True,exist_ok=True)
fontpath='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
if not Path(fontpath).exists():fontpath='/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'
def font(n):return ImageFont.truetype(fontpath,n)
proposal=json.loads((a.data/'proposal.json').read_text())['axles']

def sections(T,x):
    if not len(T):return np.empty((0,2,2))
    T=T[(T[:,:,0].min(1)<=x)&(T[:,:,0].max(1)>=x)]
    out=[]
    for k in range(3):
        u=T[:,k];v=T[:,(k+1)%3]
        cross=((u[:,0]<x)&(v[:,0]>=x))|((v[:,0]<x)&(u[:,0]>=x))
        out.append((cross,u,v))
    pts=[[] for _ in range(len(T))]
    for cross,u,v in out:
        ids=np.flatnonzero(cross)
        if len(ids):
            t=(x-u[ids,0])/(v[ids,0]-u[ids,0])
            q=u[ids]+t[:,None]*(v[ids]-u[ids])
            for i,p in zip(ids,q):pts[i].append(p[1:])
    return np.array([p[:2] for p in pts if len(p)>=2]).reshape(-1,2,2)

def circle(d,cx,cy,r,color,width=2,dash=False,clip=None):
    if not dash:
        d.ellipse([cx-r,cy-r,cx+r,cy+r],outline=color,width=width)
    else:
        for ang in range(0,360,12):
            d.arc([cx-r,cy-r,cx+r,cy+r],ang,ang+7,fill=color,width=width)

def panel(lod,w,size=(900,670)):
    d=json.loads((a.data/'checkpoints'/f'{lod}.json').read_text())
    m=load(a.source/LODS[lod]);W=d['wheels'][w];h=np.array(W['hub'])
    body=np.concatenate([p['T'] for p in m['parts'] if p['susp'] is None])
    im=Image.new('RGB',size,'white');dr=ImageDraw.Draw(im)
    scale=500
    cx=size[0]/2; ground=590
    def xy(y,z):return(cx+(y-h[1])*scale,ground-z*scale)
    def clipped_line(p,q,color,width=1):
        # Draw on separate layer so clipping is handled by compositing.
        layer.line([xy(*p),xy(*q)],fill=color,width=width)
    overlay=Image.new('RGBA',size,(0,0,0,0));layer=ImageDraw.Draw(overlay)
    lo=W['envelope_axial_min_mm']/1000;hi=W['envelope_axial_max_mm']/1000
    for off in np.linspace(lo+.002,hi-.002,5):
        for p,q in sections(body,h[0]+off):
            if max(abs(p[0]-h[1]),abs(q[0]-h[1]))<1.2:
                clipped_line(p,q,(175,185,195,180),1)
    # Outer visible silhouette projected from the painted body.
    for p in m['parts']:
        if p['susp'] is None and p['material']=='Ionic silver white':
            pass
    st=[r for r in d['static'] if r['wheel']==w and r['band']=='outer' and r['radius_mm'] is not None]
    pts=[]
    for r in st:
        th=math.radians(r['angle_deg']);rr=r['radius_mm']/1000
        pts.append(xy(h[1]+rr*math.cos(th),h[2]+rr*math.sin(th)))
    mask=Image.new('L',size,0);ImageDraw.Draw(mask).rectangle([10,52,size[0]-10,595],fill=255)
    im.paste(overlay,(0,0),Image.composite(overlay.getchannel('A'),Image.new('L',size,0),mask))
    dr=ImageDraw.Draw(im)
    if len(pts)>1:dr.line(pts,fill=(30,90,180),width=4)
    R=W['envelope_radius_mm']/1000
    pr=proposal[w[0]]
    rows=[r for r in d['dynamic'] if r['wheel']==w]
    worst=min(rows,key=lambda r:r['compression_contact_mm'])
    for dz,color,dash in [
        (0,(20,20,20,255),False),
        (pr['compression_hard_mm'],(0,145,75,255),True),
        (worst['compression_contact_mm'],(220,145,0,255),True),
        (160,(210,35,35,255),True)]:
        ov=Image.new('RGBA',size,(0,0,0,0));od=ImageDraw.Draw(ov)
        X,Y=xy(h[1],h[2]+dz/1000)
        circle(od,X,Y,R*scale,color,3,dash)
        im.paste(ov,(0,0),Image.composite(ov.getchannel('A'),Image.new('L',size,0),mask))
    dr=ImageDraw.Draw(im)
    dr.line([(10,ground),(size[0]-10,ground)],fill=(100,100,100),width=1)
    dr.text((18,10),f'{lod} / {w}　'+('前輪' if w[0]=='F' else '後輪')+'　← 車頭　　車尾 →',font=font(23),fill='black')
    legend=[
      ((30,90,180),'藍色：外觀輪拱投影'),
      ((20,20,20),'黑色：靜止輪胎'),
      ((0,145,75),f"綠色：建議上限 +{pr['compression_hard_mm']} mm"),
      ((220,145,0),f"橙色：最差轉向首次接觸 +{worst['compression_contact_mm']:.1f} mm"),
      ((210,35,35),'紅色：診斷壓縮 +160 mm；灰色：胎寬內車身剖面')]
    # compact two-column legend
    for i,(c,t) in enumerate(legend):
        col=i%2;row=i//2
        dr.text((18+col*380,600+row*22),t,font=font(16),fill=c)
    return im

def save_grid(images,path,cols=2):
    w,h=images[0].size;rows=math.ceil(len(images)/cols)
    out=Image.new('RGB',(w*cols,h*rows),'white')
    for i,im in enumerate(images):out.paste(im,((i%cols)*w,(i//cols)*h))
    out.save(path)

save_grid([panel(l,w) for l in ('near','far') for w in ('FL','RL')],a.out/'i8_arch_envelopes.png')
save_grid([panel('mid',w) for w in ('FL','RL')],a.out/'i8_mid_arch_envelopes.png')

curve=list(csv.DictReader((a.data/'bump_stop.csv').open()))
im=Image.new('RGB',(1000,620),'white');dr=ImageDraw.Draw(im)
left,right,top,bottom=100,950,80,530
xmax=55;ymax=10000
dr.text((left,20),'建議漸進式緩衝塊附加力（工程估計，未套用）',font=font(27),fill='black')
for x in range(0,56,5):
 X=left+(right-left)*x/xmax
 dr.line([(X,top),(X,bottom)],fill=(225,225,225))
 dr.text((X-10,bottom+10),str(x),font=font(17),fill='black')
for y in range(0,10001,2000):
 Y=bottom-(bottom-top)*y/ymax
 dr.line([(left,Y),(right,Y)],fill=(225,225,225))
 dr.text((25,Y-10),str(y),font=font(17),fill='black')
for ax,color,label in [('F',(20,100,200),'前軸'),('R',(200,60,40),'後軸')]:
 pts=[(left+(right-left)*float(r['compression_mm'])/xmax,
       bottom-(bottom-top)*float(r['bump_force_N'])/ymax) for r in curve if r['axle']==ax]
 dr.line(pts,fill=color,width=4)
 p=proposal[ax]
 dr.text((left+20,95+(0 if ax=='F' else 32)),
   f"{label}：{p['bump_engage_mm']} mm 開始，{p['compression_hard_mm']} mm 硬限制",font=font(21),fill=color)
dr.text((450,570),'壓縮量（mm）',font=font(20),fill='black')
dr.text((30,52),'N',font=font(18),fill='black')
im.save(a.out/'i8_bump_stop.png')
print('drawings saved',a.out)
