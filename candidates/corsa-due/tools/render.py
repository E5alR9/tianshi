from qa import *

COLORS={1:(107,173,211),2:(35,58,79),3:(48,48,54),4:(55,58,65),5:(30,31,35),6:(190,194,200),
7:(140,145,153),8:(235,240,225),9:(190,35,30),10:(38,38,42),12:(230,91,38),14:(35,38,45),
15:(100,135,160),16:(43,43,46),19:(65,65,65),25:(45,45,48),27:(150,153,160),28:(220,220,210)}

def normalized(v):
 v=np.asarray(v,dtype=float);return v/np.linalg.norm(v)

def view(c,direction,target=(0,0,.5),scale=170,w=900,h=410,rack=0,bump=0,highlight=None,hide_body=False):
 m=c.m;T=m['T'].copy()
 for g,wh in c.w.items():
   yaw=ack(rack,wh['h'][0],float(m['ax'][0]+m['ax'][1])) if g<=2 else 0
   sel=(m['group']==g)|(m['group']==g+4)
   T[sel]=forward(T[sel],wh['h'],yaw,bump)
 d=normalized(direction)
 up=np.array([0.,0.,1.]) if abs(d[2])<.99 else np.array([0.,-1.,0.])
 right=normalized(np.cross(up,d))
 # Camera looks toward -d. right = forward cross up = -d cross up = up cross d.
 up2=np.cross(d,right)
 p=T-np.asarray(target)
 proj=np.stack([w/2+p@right*scale,h/2-p@up2*scale,-p@d],axis=-1)
 proj=arr(proj)
 n=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0])
 n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-15)
 light=normalized(d*.7+up2*.6-right*.3)
 shade=.40+.60*np.abs(n@light)
 col=np.array([COLORS.get(int(r),(150,150,150)) for r in m['role']],dtype=float)
 if highlight is not None:col[highlight]=(255,0,220)
 col=arr(np.clip(col*shade[:,None],0,255),np.uint8)
 keep=np.ones(len(T),bool)
 if hide_body:keep=m['group']!=0
 pp=arr(proj[keep]);cc=np.ascontiguousarray(col[keep],dtype=np.uint8);idsrc=arr(np.arange(len(T))[keep],np.int32)
 img=np.zeros((h,w,3),np.uint8);img[:]=(238,239,241)
 zb=np.full((h,w),1e9,np.float64);ids=np.full((h,w),-1,np.int32)
 L.render(ptr(pp),ptr(cc),len(pp),w,h,ptr(img),ptr(zb),ptr(ids),ptr(idsrc))
 def project(pt):
   q=np.asarray(pt)-target
   return (float(w/2+q@right*scale),float(h/2-q@up2*scale))
 return Image.fromarray(img),ids,project

def label(im,text):
 d=ImageDraw.Draw(im)
 try:f=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',17)
 except OSError:f=ImageFont.load_default()
 d.rectangle([0,0,im.width,27],fill=(238,239,241))
 d.text((8,4),text,fill=(15,15,15),font=f)
 return im

def sheet(images,cols,path):
 w=max(i.width for i in images);h=max(i.height for i in images)
 out=Image.new('RGB',(w*cols,h*math.ceil(len(images)/cols)),(238,239,241))
 for j,im in enumerate(images):out.paste(im,((j%cols)*w,(j//cols)*h))
 out.save(path)

def render_all(cars,highlights=None):
 images=[]
 for lod,c in cars.items():
   for name,d in [('left side',(1,0,0)),('front left 3/4',(1,-1.15,.48))]:
      im,_,_=view(c,d,scale=170 if name=='left side' else 180)
      images.append(label(im,f'CORSA DUE {lod} - {name} - rest'))
 sheet(images,2,RENDERS/'overview.png')
 c=cars['near']
 im,_,_=view(c,(-1,1.15,.55),scale=180)
 im4,_,_=view(c,(0,-1,.10),scale=220)
 sheet([label(im,'CORSA DUE near - rear right'),label(im4,'CORSA DUE near - front')],2,RENDERS/'rear_front.png')
 ims=[]
 for lod,c in cars.items():
  for g in (2,4):
   w=c.w[g];target=np.array([w['tx'],w['h'][1],w['h'][2]+.04])
   poses=[(0,0,'rest')]
   if g==2:poses.append((.52,0,'full left steer'))
   else:poses.append((0,.05,'50 mm compression'))
   poses.append((.52 if g==2 else 0,.105,'full steer + 105 mm' if g==2 else '105 mm compression'))
   for rack,bump,title in poses:
      im,ids,pr=view(c,(1,-.35 if rack else 0,.16),target=target,scale=360,w=440,h=390,rack=rack,bump=bump,
                     highlight=None if highlights is None else highlights.get((lod,g)))
      ims.append(label(im,f'{lod} {w["label"]}: {title}'))
 sheet(ims,3,RENDERS/'wheel_arches.png')
