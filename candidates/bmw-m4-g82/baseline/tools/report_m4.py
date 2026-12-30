#!/usr/bin/env python3
"""Generate Traditional Chinese reports and supplemental acceptance data."""
import os,sys
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
sys.dont_write_bytecode=True
from pathlib import Path
import json,csv,math,struct,hashlib,subprocess
import numpy as np
HERE=Path(__file__).resolve().parent
B=HERE.parent;ROOT=B.parents[2]
sys.path.insert(0,str(HERE))
import measure_m4 as m
import arch_sweep as a

def readcsv(p):
 with open(p,encoding='utf8') as f:return list(csv.DictReader(f))
def md(cols,rows):
 rows=[[str(x).replace('|',' / ') for x in row] for row in rows]
 return '\n'.join(['| '+' | '.join(map(str,cols))+' |','|'+'---|'*len(cols)]+['| '+' | '.join(str(x) for x in r)+' |' for r in rows])
def fmt(x):
 if x is None or x=='':return '—'
 return f'{float(x):g}' if isinstance(x,(int,float)) else str(x)
def num(x):
 return '—' if x in (None,'') else (f'{float(x):.2f}'.rstrip('0').rstrip('.'))

def format_check(v,l):
 p=B/v/'input'/f'{l}-g82.bin';b=p.read_bytes()
 n,c=struct.unpack_from('<II',b)
 width=(len(b)-20-n*12)//c
 if width not in (2,4) or len(b)!=20+n*12+c*width:raise ValueError('Invalid binary length')
 raw=np.frombuffer(b,np.uint8,count=n*12,offset=20).reshape(n,12)
 pos=raw[:,:6].copy().view('<i2').astype(float)/10000
 idx=np.frombuffer(b,dtype='<u4' if width==4 else '<u2',count=c,offset=20+n*12).astype(np.int64)
 bad=int(np.sum((idx<0)|(idx>=n)))
 I=idx.reshape(-1,3) if not bad else np.zeros((0,3),int)
 cr=np.cross(pos[I[:,1]]-pos[I[:,0]],pos[I[:,2]]-pos[I[:,0]])
 normals=raw[:,6:9].copy().view('i1')
 mat=raw[:,9];g=raw[:,10]
 qa=json.loads((B/v/'input/binary-QA.json').read_text())[l]
 rig=json.loads((B/v/'input/rig-g82.json').read_text())
 C,F=m.load(v,l)
 ax=list(struct.unpack_from('<fff',b,8))
 return dict(file=str(p.relative_to(B)),sha256=hashlib.sha256(b).hexdigest(),handoffSha256=qa['sha256'],
 bytes=len(b),vertices=n,uniqueVertexBytes=int(len(np.unique(raw,axis=0))),triangles=c//3,indexBytes=width,
 headerAxlesM=ax,groups=sorted(map(int,np.unique(g))),
 plateVertices=int((mat==28).sum()),plateFaces=int((mat[I[:,0]]==28).sum()),
 zeroNormals=int((np.all(normals==0,axis=1)&(mat!=28)).sum()),
 degenerate=int((~np.any(cr!=0,axis=1)).sum()),badIndices=bad,role12=int((mat==12).sum()),
 unknownMaterials=sorted(set(map(int,np.unique(mat)))-set(m.MATS)),
 mixedFaces=int((np.any(g[I]!=g[I[:,:1]],axis=1)|np.any(mat[I]!=mat[I[:,:1]],axis=1)).sum()),
 boundsM=[pos.min(0).tolist(),pos.max(0).tolist()],
 bboxChangeFromHandoffMm=float(np.max(np.abs(np.array([pos.min(0),pos.max(0)])-np.array(qa['bounds'])))*1000),
 tyreRadiusMm=[round(F[k]['R']*1000,3) for k in range(1,5)])

def sat_count(A,T):
 if not len(A) or not len(T):return 0
 tlo=T.min(1);thi=T.max(1)
 count=0
 lo=A.min((0,1));hi=A.max((0,1))
 keep=np.all(thi>=lo-1e-10,1)&np.all(tlo<=hi+1e-10,1)
 T=T[keep];tlo=tlo[keep];thi=thi[keep]
 if not len(T):return 0
 for i in range(0,len(A),16):
  aa=A[i:i+16]
  mask=np.all((thi[None]>=aa.min(1)[:,None]-1e-10)&(tlo[None]<=aa.max(1)[:,None]+1e-10),axis=2)
  x,y=np.nonzero(mask)
  if not len(x):continue
  P=aa[x];Q=T[y]
  ep=np.roll(P,-1,axis=1)-P;eq=np.roll(Q,-1,axis=1)-Q
  axes=[np.cross(ep[:,0],ep[:,1]),np.cross(eq[:,0],eq[:,1])]
  axes += [np.cross(ep[:,j],eq[:,k]) for j in range(3) for k in range(3)]
  # In-plane edge normals also cover coplanar triangles.
  npn=axes[0];nqn=axes[1]
  axes += [np.cross(npn,ep[:,j]) for j in range(3)]
  axes += [np.cross(nqn,eq[:,j]) for j in range(3)]
  hit=np.ones(len(P),bool)
  for ax in axes:
   norm=np.linalg.norm(ax,axis=1);valid=norm>1e-14
   pp=np.einsum('nki,ni->nk',P,ax);qq=np.einsum('nki,ni->nk',Q,ax)
   sep=(pp.max(1)<qq.min(1)-1e-10)|(qq.max(1)<pp.min(1)-1e-10)
   hit &= ~(sep&valid)
  count+=int(hit.sum())
 return count

def supplemental(v,out):
 dyn=readcsv(out/'dynamic_envelope.csv')
 recs={};fmtchecks={};sweeps=[];cal=[];checks=[]
 for axle,prefix in [('front','F'),('rear','R')]:
  rr=[r for r in dyn if r['wheel'].startswith(prefix)]
  worst=min(rr,key=lambda r:float(r['maxCompressionMm']))
  lim=float(worst['maxCompressionMm'])
  hard=math.floor(lim-10)
  start=int(round(hard*.5/5)*5)
  recs[axle]=dict(geometricLimitMm=lim,hardLimitMm=hard,bumpStartMm=start,droopMm=-70,
   marginMm=round(lim-hard,2),worst=worst)
 for l in ('near','far'):
  fmtchecks[l]=format_check(v,l)
  C,F=m.load(v,l);M=C['M'];I=M['idx'].reshape(-1,3);G=M['g'][I[:,0]]
  for g,c in F.items():
   wheel=('F' if g<=2 else 'R')+('L' if c['hx']>0 else 'R')
   rec=recs['front' if g<=2 else 'rear']
   T,N=m.local_body(C,c)
   rows=[r for r in dyn if r['lod']==l and int(r['group'])==g]
   props=[float(r['steerDeg']) for r in rows]
   count=hits=0;minimum=1e9;loc=None
   for deg in props:
    p=m.Probe(T,N,c,deg)
    # Supplement: verify the complete recommended range at 5 mm, including endpoints.
    values=sorted(set([float(x) for x in range(-70,rec['hardLimitMm']+1,5)]+[float(rec['hardLimitMm']),float(rec['bumpStartMm'])]))
    for z in values:
     d,part,cen=p(z/1000);count+=1;hits+=int(d<0)
     if d<minimum:
      minimum=d;loc=dict(steerDeg=deg,bumpMm=z,part=part,triangleCentroidMm=None if cen is None else [round(float(x)*1000,2) for x in cen])
    if deg==0:
     d0=a.clearance(T,N,c['hx'],c['hy'],c['hz']+rec['hardLimitMm']/1000,0,c['halfw'],c['R'])
     checks.append(abs(d0[0]-p(rec['hardLimitMm']/1000)[0])*1000)
   sweeps.append(dict(lod=l,wheel=wheel,group=g,poses=count,collisions=hits,minClearanceMm=round(minimum*1000,2),minimumLocation=loc))
   # Limited mechanical check: groups 5-8 against body at endpoint steering angles.
   K=M['p'][I[G==g+4]]
   cp=ch=0;detail=[]
   outer=26.2307 if v=='stock' else 25.9303
   degs=sorted(set([min(props),max(props),0.0]+([outer,-outer] if g<=2 else [])))
   degs=[min(props,key=lambda q:abs(q-x)) for x in degs]
   for deg in sorted(set(degs)):
    yaw=math.radians(deg);co,si=math.cos(yaw),math.sin(yaw)
    for z in (-70,0,rec['hardLimitMm']):
     P=K.copy();dx=K[:,:,0]-c['hx'];dy=K[:,:,1]-c['hy']
     # Forward rotation matching coach.vert.
     P[:,:,0]=c['hx']+co*dx-si*dy
     P[:,:,1]=c['hy']+si*dx+co*dy
     P[:,:,2]+=z/1000
     n=sat_count(P,T);cp+=1;ch+=int(n>0)
     if n:detail.append(dict(steerDeg=deg,bumpMm=z,pairs=n))
   cal.append(dict(lod=l,wheel=wheel,poses=cp,collidingPoses=ch,hits=detail))
  print(v,l,'supplemental checks done',flush=True)
 data=dict(recommendations=recs,format=fmtchecks,sweeps=sweeps,calipers=cal,originalFunctionMaxDifferenceMm=max(checks))
 (out/'acceptance-data.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
 return data

def draw(v,out):
 from PIL import Image,ImageDraw,ImageFont
 C,F=m.load(v,'near')
 data=json.loads((out/'acceptance-data.json').read_text())
 im=Image.new('RGB',(1200,760),'white');dr=ImageDraw.Draw(im)
 try:font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',16)
 except OSError:font=ImageFont.load_default()
 for i,g in enumerate((2,4)):
  c=F[g];ox=300+i*600;oy=490;s=450
  def pt(y,z):return (ox+(y-c['hy'])*s,oy-(z)*s)
  T,N=m.local_body(C,c)
  for tri,n in zip(T,N):
   if not n.startswith('m1 ') and not n.startswith('m3 '):continue
   poly=a._clip(list(tri),c['hx']+c['halfw']-.045,1)
   poly=a._clip(poly,c['hx']+c['halfw']+.01,-1) if poly else poly
   # Project only the lower arch region, excluding upper body surfaces.
   if len(poly)<2:continue
   for j in range(len(poly)):
    p0,p1=poly[j],poly[(j+1)%len(poly)]
    ok=all(abs(q[1]-c['hy'])<.50 and .20<q[2]<c['hz']+c['R']+.18 for q in (p0,p1))
    if ok:dr.line([pt(p0[1],p0[2]),pt(p1[1],p1[2])],fill=(150,150,150),width=1)
  rec=data['recommendations']['front' if g<=2 else 'rear']
  for b,col in [(0,(0,0,0)),(-70,(30,100,220)),(rec['hardLimitMm'],(0,150,60)),(116.6,(220,30,30))]:
   z=c['hz']+b/1000
   pts=[pt(c['hy']+c['R']*math.cos(t),z+c['R']*math.sin(t)) for t in np.linspace(0,2*math.pi,181)]
   dr.line(pts,fill=col,width=2)
  dr.line([pt(c['hy']-.55,0),pt(c['hy']+.55,0)],fill=(120,120,120))
  dr.text((i*600+20,650),f'{v} near - '+('front left' if g==2 else 'rear left'),fill='black',font=font)
  dr.text((i*600+20,675),f"green: recommended {rec['hardLimitMm']} mm",fill=(0,120,40),font=font)
 dr.text((20,720),'Grey: outer arch band; Tyres: black=rest, blue=-70 mm, green=recommended limit, red=+116.6 mm',fill='black',font=font)
 im.save(out/'envelope.png')

def report(v,out,dest):
 d=json.loads((out/'measurement.json').read_text())['lods']
 dyn=readcsv(out/'dynamic_envelope.csv');st=readcsv(out/'static_profile.csv')
 sec=readcsv(out/'static_sections.csv');sp=readcsv(out/'spatial_envelope.csv');dro=readcsv(out/'droop_samples.csv')
 ac=json.loads((out/'acceptance-data.json').read_text());R=ac['recommendations']
 gpt=json.loads((B/v/'input/wheel-sweep.json').read_text())
 wide=v=='widebody';title='寬體版' if wide else '原廠版'
 L=[]
 def add(x=''):L.append(x)
 add(f'# BMW M4 G82 {title} — 輪拱與懸吊包絡基線報告')
 add('\n日期：2026-12-30（台北時間）。分支 '+chr(96)+'candidate/bmw-m4-grok'+chr(96)+'。只做測量，未修改車模幾何、遊戲或共用物理。')
 add('\n座標以引擎為準：單位 m，**+X 為駕駛者左側，前方 −Y，+Z 向上**。本報告依實際座標命名車輪：g1 右前、g2 左前、g3 右後、g4 左後。GPT 交接檔的 FL/FR、RL/RR 名稱剛好左右相反；未更動交接資料。物理候選檔另用 (+x 向前、+y 向上) 的轉換座標。')
 add('\n## 1. 結論\n')
 for ax,label in [('front','前軸'),('rear','後軸')]:
  r=R[ax];w=r['worst']
  add(f"- **{label}**：near/far、左右輪及全部量測轉向角中，最小不接觸壓縮量 **{num(r['geometricLimitMm'])} mm**（{w['lod']} {w['wheel']}，{num(w['steerDeg'])}°）。工程建議緩衝塊 {r['bumpStartMm']} mm 開始，物理硬限位 {r['hardLimitMm']} mm，伸展 −70 mm。")
 add('- 兩版都應保留現有輪拱線，以單車專屬物理行程限制壓縮；不得抬高拱口來通過測試。正常斜坡落地 116.6 mm 超過部分幾何上限，因此這套限制會改變落地手感，須由 GPT 驗證後才能整合。')
 add('\n## 2. 官方規格\n')
 add('主參考為 GPT 交接所採用的 **2021 BMW M4 Competition Coupé M xDrive**。現有遊戲 ID 15 則是後驅；2020 後驅 Competition 官方車高 1393 mm、DIN/EU 1725/1800 kg、離地高 120 mm，可解釋使用者提供的 1393 mm 與交接檔 1394 mm 的差異。2024 小改款尺寸不同，不混用。\n')
 add((B/'spec_comparison.md').read_text())
 add('其他官方資料：2021 xDrive EU 質量 1850 kg、選配限速 290 km/h；2020 後驅含鏡寬 2081 mm、前後懸 860/1077 mm。官方煞車參考見交接 README：前 380 mm／後 370 mm，來源 B。L 為 2024 官方資料，只用來確認相同的 19/20 吋輪胎規格及限速。')
 if wide:
  add('\n**寬體是 GPT 原創概念，不是 BMW 原廠，也不是現有改裝廠複製品。** 前方每側外擴參數 +100 mm、後方 +119 mm，另有獨立輪拱飾帶、碳纖側裙、分流器與擴散器鰭片。設計輪距前 1772／後 1790 mm；輪胎前 305/30 ZR20、後 325/30 ZR20；七組雙輻輪圈、紅色卡鉗，軸距不變。表中官方欄只供比較原廠基準，寬體沒有官方重量、動力或懸吊規格。')
 add('\n## 3. 方法\n')
 add('- 直接沿用 '+chr(96)+'/workspace/tianshi/arch-report/tools/arch_sweep.py'+chr(96)+' 的未修改副本（本目錄 tools/arch_sweep.py）：解析 bin、實心圓柱輪胎裁切測試、Ackermann 換算及 1 mm 行程搜尋。靜態取樣使用相同 12 等分重心座標的向量化版本。')
 add('- 輪心使用交接 rig 中各輪自己的中心，因為二進位 header 只存前後平均高度；若直接用 header 計算輪胎半徑，會高估半徑。車身包含所有 g0 三角形。M4 適配層以三角形外框重疊選取候選面，避免漏掉大三角形。')
 add('- 壓縮從模型靜止姿態起算，掃過 −80 至 +225 mm，1 mm 步距。前輪轉向為實際輪胎角度，涵蓋兩個方向；rack 上限 0.52 rad，依 coach.vert 換算內外側 Ackermann。後輪不轉向。另測 −220、−165、−110 mm 的離散伸展姿態。')
 add('- 間隙是輪胎局部投影中、輪胎寬度切片內的徑向差值，不等於三維最短距離。負值代表實心圓柱與車身干涉。所有包絡數值皆為網格量測。')
 add('\n## 4. 靜態包絡\n')
 rows=[]
 for l in ('near','far'):
  x=d[l];lo,hi=x['fullBounds']
  rows.append([l,f"{num(round((hi[1]-lo[1])*1000,1))} × {num(round((hi[0]-lo[0])*1000,1))} × {num(round((hi[2]-lo[2])*1000,1))}",x['vertices'],x['triangles'],x['role12Vertices'],f"{x['plateVertices']} 頂點／{ac['format'][l]['plateFaces']} 面"])
 add(md(['LOD','完整外框 長×寬×高 mm','頂點','三角形','role 12','車牌 role 28'],rows))
 add('\n下表為靜止時距輪心正上方的情況。取樣剖面是拱頂 ±5° 內、整個胎寬中最近的取樣點；外側射線位於輪胎外緣向內 30 mm。輪拱內襯只從外側向內延伸約 52 mm，所以輪中心射線會打到較高的車身。\n')
 rows=[]
 for l in ('near','far'):
  for w in ('FL','FR','RL','RR'):
   c=d[l]['wheels'][w]
   get=lambda rows,key,val:[r for r in rows if r['lod']==l and r['wheel']==w and r['angleDeg']=='90' and r[key]==val][0]
   rows.append([l,w,c['group'],num(c['radiusMm']),num(c['widthMm']),num(get(st,'region','lip')['gapMm']),num(get(st,'region','well')['gapMm']),num(get(sec,'plane','outer')['gapMm']),num(get(sec,'plane','centre')['gapMm'])])
 add(md(['LOD','輪','群組','胎半徑 mm','胎寬 mm','外側帶取樣 mm','全胎寬取樣 mm','外側射線 mm','中央射線 mm'],rows))
 design=(478,478) if wide else (459,450)
 add(f'\n交接設計曲線（工程設計值，非官方）：前拱頂高於輪心 {design[0]} mm、後拱頂 {design[1]} mm。' + ('寬體名義輪胎半徑 345.5／351.5 mm，名義拱頂間隙 132.5／126.5 mm。' if wide else '原廠名義輪胎半徑 337.55／339.5 mm，名義拱頂間隙 121.45／110.5 mm。'))
 add('\n完整 0–180°、每 10° 的剖面見 data/static_profile.csv'+' 與 data/static_sections.csv'+'。角度 0° 朝車尾（+Y），90° 朝上，180° 朝車頭（−Y）。')
 add('\n## 5. 動態包絡：各轉向角最大允許壓縮量\n')
 add('單位 mm。每格取左右輪、兩個轉向方向的最小值；正負方向原始資料保留在 CSV。這是接觸前的幾何上限，建議物理值還要再扣餘裕。\n')
 angles=sorted(set(abs(float(r['steerDeg'])) for r in dyn if r['wheel'].startswith('F')))
 rows=[]
 for ang in angles:
  vals=[];detail=[]
  for l in ('near','far'):
   rr=[r for r in dyn if r['lod']==l and r['wheel'].startswith('F') and abs(float(r['steerDeg']))==ang]
   vals.append(min(float(r['maxCompressionMm']) for r in rr))
   detail+=rr
  lim=min(vals)
  worst=min(detail,key=lambda r:float(r['maxCompressionMm']))
  rows.append([f'±{ang:.2f}' if ang else '0',num(vals[0]),num(vals[1]),math.floor(lim-10),num(min(float(r['clearance116p6Mm']) for r in detail)),worst['limitingPart']])
 for label in ['後輪 0°']:
  vals=[min(float(r['maxCompressionMm']) for r in dyn if r['lod']==l and r['wheel'].startswith('R')) for l in ('near','far')]
  rr=[r for r in dyn if r['wheel'].startswith('R')]
  rows.append([label,*map(num,vals),math.floor(min(vals)-10),num(min(float(r['clearance116p6Mm']) for r in rr)),rr[0]['limitingPart']])
 add(md(['轉向角','near 接觸前上限','far 接觸前上限','依角度建議上限（工程）','116.6 mm 時最小間隙','最先限制材質'],rows))
 w=d['near']['wheels']['FL']
 add(f"\n實車轉向對應的內輪最大值 {w['innerAckermannDeg']:.2f}°、外輪 {w['outerAckermannDeg']:.2f}°。為保守起見，兩個轉向方向都測到內輪最大值。")
 rows=[]
 for l in ('near','far'):
  for ax,p in [('前','F'),('後','R')]:
   rr=[r for r in dyn if r['lod']==l and r['wheel'].startswith(p)]
   cells=[]
   for k in ['clearance80Mm','clearance116p6Mm','clearance127p4Mm','clearance165Mm','clearance220Mm']:
    cells.append(f"{num(min(float(r[k]) for r in rr))}（{sum(float(r[k])<0 for r in rr)}/{len(rr)}）")
   rows.append([l,ax,*cells])
 add('\n固定壓縮量下的最小間隙 mm（括號為干涉的轉向姿態數）：\n')
 add(md(['LOD','軸','80 mm','116.6 mm','127.4 mm（假設）','165 mm','220 mm'],rows))
 add('\nGPT 原文：[Slack #ai，10:19 台北時間](https://ae-kdr4375.slack.com/archives/C0CS0TH6PGW/p1798597150355499?thread_ts=1798588677.327289&cid=C0CS0TH6PGW)。GPT 以現有 M4 隔離物理測得斜坡落地最大壓縮約 116.6 mm；1.2 m 重落地即使有 120 mm 限制，仍有約 7.4 mm raw tire 過度穿透。原文前文提到輪胎與地面，未明確說明 7.4 mm 是對地面還是對車身，也未說明測試的是哪一個 M4 網格。表中 127.4 mm 僅是把 120 + 7.4 當成最不利壓縮的**工程假設**，不是 GPT 量到的車身穿透量。此落地數據也不應視為寬體版的實測。')
 add(f"\nGPT 原交接實際輪胎表面離散測試：靜止 {gpt['neutral']['clear']}/{gpt['neutral']['cases']}，一般行程 {gpt['ordinaryTravel']['clear']}/{gpt['ordinaryTravel']['cases']}，全壓力測試 {gpt['stressFullTravel']['clear']}/{gpt['stressFullTravel']['cases']}。本輪使用較保守的實心圓柱，結果可與交接檔不同。")
 add('\n各轉向角的輪胎空間外框（X/Y/Z）見 data/spatial_envelope.csv'+'。下圖為 near 正直前行時的側面剖面示意，不是遊戲截圖。\n')
 add('![動態包絡](data/envelope.png)')
 add('\n## 6. 建議懸吊行程與漸進式 bump-stop（全部為工程估計）\n')
 add('本次查閱的 BMW 資料沒有提供 G82 壓縮／伸展行程或緩衝塊力曲線，也沒有官方輪拱間隙。先前 arch-report 引用乘用車壓縮 60–100 mm、伸展 70–120 mm 的一般工程範圍；M2 忠實模型拱頂間隙前 93／後 80 mm，僅作同級幾何參考。交接模型拱口較 M2 寬鬆，尚無真車 M4 輪拱照片校正。')
 add('\n每軸採固定上限，涵蓋所有轉向角，避免轉向時上限跳動。硬限位＝最小幾何上限扣 10 mm：包含 7.4 mm 瞬時超差、1 mm 取樣及額外餘裕。\n')
 rows=[]
 for ax,label in [('front','前軸'),('rear','後軸')]:
  r=R[ax];h=r['hardLimitMm'];s=r['bumpStartMm']
  rows.append([label,num(r['geometricLimitMm']),f'0–{s}',f'{s}–{h}',f'**{h}**',num(r['marginMm']),r['droopMm']])
 add(md(['軸','幾何上限 mm','僅主彈簧 mm','緩衝塊漸進區 mm','物理硬限位 mm','保留餘裕 mm','伸展 mm'],rows))
 add('\n建議曲線（工程估計）：令 x 為壓縮量，s 為緩衝塊起點，h 為硬限位。x ≤ s 時 Fᵦ=0；s < x < h 時 **Fᵦ = 2 × W × ((x−s)/(h−s))³**；x = h 由物理求解器作不穿透的硬限位，並消除朝向限位的相對速度。W 為該輪靜態負載。立方曲線在起點的力與斜率皆為 0，可減少突兀感。緩衝區可另加隨壓縮速度增加的阻尼，避免落地反彈。\n')
 # Use BMW mass for stock; widebody has no defined mass, so express normalized force.
 curve=[]
 for ax,label in [('front','前軸'),('rear','後軸')]:
  r=R[ax];h=r['hardLimitMm'];s=r['bumpStartMm']
  for q in [0,.25,.5,.75,1]:
   x=s+q*(h-s);force=2*q**3
   curve.append(dict(axle=ax,compressionMm=round(x,2),normalizedProgress=q,bumpForcePerStaticWheelLoad=round(force,4)))
 m.write_csv(out/'bump_stop_curve.csv',curve)
 add(md(['行程比例','原／寬…'][:0] or ['前軸壓縮 mm','前軸附加力 / W','後軸壓縮 mm','後軸附加力 / W'],
   [[num(curve[i]['compressionMm']),num(curve[i]['bumpForcePerStaticWheelLoad']),num(curve[i+5]['compressionMm']),num(curve[i+5]['bumpForcePerStaticWheelLoad'])] for i in range(5)]))
 add('\n能量（工程估計）：立方曲線吸收 E = 2W × (h−s) / 4。' + ' '.join(
  f"{label}為 {(R[ax]['hardLimitMm']-R[ax]['bumpStartMm'])/2000:.4f} W·m（W 以 N 計）；"
  for ax,label in [('front','前軸'),('rear','後軸')]))
 add('若原廠取官方 DIN 1775 kg，並沿用現有遊戲前軸 52% 配重（遊戲值，非官方），前輪 W≈4530 N、後輪 W≈4181 N。寬體未定義質量，保留正規化曲線。')
 add('\n主彈簧與緩衝塊必須實際吸收落地能量；只改視覺位置不合格。若 1.2 m 落地能量超過可吸收量，需要調整彈簧、阻尼或允許損耗，不能把車身拱口抬高。建議先由物理協調方重跑正常繞圈、全轉向、斜坡落地與 1.2 m 重落地。')
 add(f"\n伸展檢查：−80 mm 內每 1 mm 均無干涉；−220／−165／−110／−80 mm 的補充離散檢查最小間隙 {num(min(float(r['clearanceMm']) for r in dro))} mm，見 {v}/data/droop_samples.csv。建議伸展 −70 mm，屬工程估計。")
 add('\n## 7. 建議行程內的補充檢查\n')
 add(md(['LOD','輪','姿態數','碰撞數','最小間隙 mm','最小間隙位置（轉向°／壓縮 mm／材質）'],[
 [r['lod'],r['wheel'],r['poses'],r['collisions'],num(r['minClearanceMm']),f"{num(r['minimumLocation']['steerDeg'])} / {num(r['minimumLocation']['bumpMm'])} / {r['minimumLocation']['part']}"] for r in ac['sweeps']]))
 cp=sum(r['poses'] for r in ac['calipers']);ch=sum(r['collidingPoses'] for r in ac['calipers'])
 add(f'\n群組 5–8（不隨車輪自轉的卡鉗／羊角）對車身：離散檢查 {cp} 個姿態，{ch} 個發生表面相交。每輪取 0、外側與內側最大轉向角，以及 −70、0、建議硬限位。這不是完整機械驗收。')
 add('\n## 8. 限制與未完成處\n')
 add('- 未模擬輪胎受壓變形、外傾角與前束變化、車身俯仰／側傾造成的非垂直相對位移；離散取樣也不能保證取樣點之間完全無接觸。打包格式沒有逐零件名稱，接觸位置只能標材質及三角形中心。')
 add('- coach.vert 的非剛體路徑使用單一 header 輪心高度，並以第一群組前輪推算共同半輪距；剛體路徑使用各輪獨立資料。整合前需確認車庫路徑如何處理前後不同輪距與輪心高度。')
 add('- 車牌 role 28 為 4 頂點、2 面，與共用驗收清單要求的 8 頂點、4 面不符；本輪不建模，留待後續整合。')
 add('- 未載入實際遊戲、未驗證建議物理、未指定新車 ID。不得直接發布。')
 add('\n## 9. 重跑\n')
 add('~~~bash\ncd /workspace/tianshi/bmw-m4/git-wt/candidates/bmw-m4-g82/baseline\nbash accept_baseline.sh\n~~~\n')
 add('需要 Python 3、NumPy、Pillow 與 Node.js；不需要 Blender。完整流程約數分鐘，單執行緒低優先權執行。')
 dest.write_text('\n'.join(L)+'\n')

if __name__=='__main__':
 for v in (sys.argv[1:] or ['stock','widebody']):
  out=B/v/'data'
  supplemental(v,out)
  draw(v,out)
  report(v,out,B/v/'REPORT.md')
