#!/usr/bin/env python3
"""Build the rear-collision and suspension planning lists from saved measurements only."""
import csv,json,math,collections,argparse,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
D=ROOT/'data'
ap=argparse.ArgumentParser(description=__doc__)
ap.add_argument('--input',type=Path,default=ROOT.parents[2]/'BMW-E92-original-Grok-handoff.zip')
a=ap.parse_args()

def rows(n):
 with open(D/n,encoding='utf-8',newline='') as f:return list(csv.DictReader(f))
def write(n,data):
 with open(D/n,'w',encoding='utf-8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(data[0]),lineterminator=chr(10));w.writeheader();w.writerows(data)
def table(headers,data):
 return chr(10).join(['| '+' | '.join(map(str,headers))+' |','|'+'---|'*len(headers)]+['| '+' | '.join(str(v).replace('|','／') for v in r)+' |' for r in data])
def fmt(x):return f'{x:.2f}'.rstrip('0').rstrip('.')
def xyz(p):return '('+', '.join(fmt(v) for v in p)+')'

comp=[r for r in rows('component_interference.csv') if r['wheel'] in ('RR','LR')]
dyn={(r['lod'],r['wheel']):r for r in rows('dynamic_envelope.csv') if r['wheel'] in ('RR','LR')}
st={(r['lod'],r['wheel']):r for r in rows('static_envelope.csv') if r['wheel'] in ('RR','LR')}
acc=json.loads((D/'acceptance.json').read_text())
points={}
for k,r in dyn.items():
 points[(*k,float(r['limiting_bump_mm']),r['limiting_component'])]=tuple(float(r[f'limiting_triangle_center_{c}_mm']) for c in 'xyz')
for r in acc['tyre']:
 if r['wheel'] in ('RR','LR'):
  w=r['worst'];points[(r['lod'],r['wheel'],float(w['compression_mm']),w['component'])]=tuple(w['triangle_center_mm'])

def region(lod,wheel,part,b):
 s=st[(lod,wheel)]
 sign=-1 if wheel=='RR' else 1
 if part=='fixed floor':
  lo=max(float(s['xmin_mm']),-710);hi=min(float(s['xmax_mm']),710)
  ty0=float(s['ymin_mm']);ty1=min(float(s['ymax_mm']),1145)
  z0=float(s['zmin_mm']);z1=float(s['zmax_mm'])
  if b is not None:z0+=b;z1+=b
  return f'X {fmt(lo)}～{fmt(hi)}; Y {fmt(ty0)}～{fmt(ty1)}; Z {fmt(max(z0,242.5))}～{fmt(min(z1,327.5))} mm（既有包圍盒交集，非精確接觸點）'
 return f'{"−X" if sign<0 else "+X"} 後輪上方輪拱；頂點參考見 REPORT.md 輪拱剖面（此姿態未記錄精確接觸點）'

out=[]
def add(lod,wheel,group,label,steer,pose,b,part,clear,source,iv='',loc_note=None):
 if clear>0:return
 pt=points.get((lod,wheel,float(b),part)) if b is not None else None
 if b in (None,) or pt is None:
  location=loc_note or region(lod,wheel,part,b)
 else:
  location='已記錄的限制三角面中心 '+xyz(pt)+' mm；非精確接觸點'
 s=st[(lod,wheel)]
 center=(float(s['center_x_mm']),float(s['center_y_mm']),float(s['center_z_mm'])+b) if b is not None else None
 out.append(dict(record=len(out)+1,lod=lod,wheel=wheel,side='−X 駕駛者右側' if wheel=='RR' else '+X 駕駛者左側',
  group=group,handoff_label=label,steer_deg=steer,pose=pose,compression_mm='' if b is None else fmt(b),
  wheel_center_mm=xyz(center) if center else '',body_part=part,location=location,
  recorded_triangle_center_x_mm='' if pt is None else pt[0],
  recorded_triangle_center_y_mm='' if pt is None else pt[1],
  recorded_triangle_center_z_mm='' if pt is None else pt[2],
  clearance_mm=fmt(clear),overlap_depth_mm=fmt(-clear),collision_intervals_mm=iv,source=source))

poses=[('reference_droop_clearance_mm','參考伸展',-276.95),('neutral_clearance_mm','靜止',0),
 ('at_60mm_clearance_mm','壓縮 60',60),('at_120mm_clearance_mm','壓縮 120',120),('reference_bump_clearance_mm','參考壓縮',163.05)]
for r in comp:
 for key,name,b in poses:
  add(r['lod'],r['wheel'],r['group'],r['handoff_label'],r['steer_deg'],name,b,r['component'],float(r[key]),'data/component_interference.csv',r['collision_intervals_mm'])
 add(r['lod'],r['wheel'],r['group'],r['handoff_label'],r['steer_deg'],'全掃描最大深度（姿態未記錄）',None,r['component'],float(r['minimum_clearance_mm']),'data/component_interference.csv',r['collision_intervals_mm'])
for r in acc['tyre']:
 if r['wheel'] in ('RR','LR'):
  d=dyn[(r['lod'],r['wheel'])];w=r['worst']
  add(r['lod'],r['wheel'],d['group'],d['handoff_label'],w['steer_deg'],'既有驗收最差姿態',w['compression_mm'],w['component'],r['min_clearance_mm'],'data/acceptance.json')
write('rear_collisions.csv',out)

if a.input.is_file():
 with zipfile.ZipFile(a.input) as z:qa=json.loads(z.read('qa.json'))
else:qa=json.loads((a.input/'qa.json').read_text())
handoff=[]
for lod in ('near','far'):
 groups=collections.defaultdict(list)
 for p in qa[lod]['poses']:
  if p['wheel'] in (3,4) and p['bodyTyrePairs']>0:
   groups[(p['wheel'],round(p['travel']*1000,2),round(math.degrees(p['steer']),3))].append(p)
 for (g,b,steer),ps in sorted(groups.items()):
  counts=[p['bodyTyrePairs'] for p in ps]
  handoff.append((lod,'RR' if g==3 else 'LR',fmt(b),fmt(steer),len(ps),f'{min(counts)}–{max(counts)}' if min(counts)!=max(counts) else counts[0]))

BMW='https://www.press.bmwgroup.com/deutschland/article/attachment/T0082243DE/125133'
CH='https://newsroom.bmwgroup.com/emea/the-new-bmw-m3-coupe/'
GR='https://www.press.bmwgroup.com/greece/article/attachment/T0123467EL/180722'
M2='BMW M2 G87 v4/far/parts.json（僅作 repo 材質與分組慣例；不代表 E92 尺寸）'

# x is absolute lateral coordinate; mirrored by side.
parts=[]
def P(axle,key,name,kind,A,B,A2=None,diam=30,role=3,moving=False,dims=''):
 parts.append(dict(axle=axle,key=key,name=name,kind=kind,A=A,B=B,A2=A2,diam=diam,role=role,moving=moving,dims=dims))
P('front','knuckle','前羊角（轉向節）','鑄件',(655,-1380.5,215),(675,-1380.5,445),diam=0,role=3,moving=True,dims='60×110×230 mm 主體')
P('front','knuckle_mount','前羊角輪轂座','圓柱',(655,-1380.5,326.6),(738,-1380.5,326.6),diam=90,role=7,moving=True,dims='直徑 90 mm')
P('front','damper','前麥佛遜避震外筒與彈簧','套筒',(675,-1380.5,410),(560,-1360.5,850),diam=55,role=7,dims='外筒直徑 55；活塞桿直徑 22；彈簧外徑 120、線徑 10、6 圈')
P('front','lower_front','前下控制臂前支臂','支臂',(380,-1650.5,230),(650,-1380.5,215),diam=32)
P('front','lower_rear','前下控制臂後支臂','支臂',(380,-1160.5,235),(650,-1380.5,215),diam=32)
P('front','tie_rod','前轉向橫拉桿','支臂',(390,-1260.5,310),(665,-1250.5,310),diam=24)
P('rear','knuckle','後羊角（後輪承座）','鑄件',(705,1380.5,220),(690,1380.5,465),diam=0,role=3,moving=True,dims='55×130×245 mm 主體')
P('rear','knuckle_mount','後羊角輪轂座','圓柱',(705,1380.5,334.6),(738,1380.5,334.6),diam=90,role=7,moving=True,dims='直徑 90 mm')
P('rear','damper','後避震器與彈簧','套筒',(595,1430.5,275),(545,1430.5,825),diam=50,role=7,dims='外筒直徑 50；活塞桿直徑 20；彈簧外徑 110、線徑 10、6 圈')
P('rear','link1','後上前橫向連桿','支臂',(330,1260.5,445),(700,1320.5,450),diam=28)
P('rear','link2','後上後橫向連桿','支臂',(330,1500.5,445),(700,1440.5,450),diam=28)
P('rear','link3','後下前橫向連桿','支臂',(330,1240.5,250),(705,1320.5,235),diam=34)
P('rear','link4','後下後橫向連桿（前束連桿）','支臂',(330,1530.5,260),(705,1450.5,255),diam=28)
P('rear','link5','後縱向連桿','支臂',(450,1010.5,285),(700,1320.5,290),diam=32)
P('rear','damper_bracket','後避震下座連接件','支臂',(565,1290.6,240.6),(595,1430.5,275),diam=28)

sus=[]
wheelmap={'front':[(2,6,1,'LF','左前'),(1,5,-1,'RF','右前')],
          'rear':[(4,8,1,'LR','左後'),(3,7,-1,'RR','右後')]}
def mirror(p,s):return (p[0]*s,p[1],p[2])
for p in parts:
 for g,cg,s,w,label in wheelmap[p['axle']]:
  A=mirror(p['A'],s);B=mirror(p['B'],s)
  length=math.dist(A,B)
  sus.append(dict(axle=p['axle'],wheel=w,wheel_name=label,part=p['key'],name=p['name'],shape=p['kind'],
   start_x_mm=A[0],start_y_mm=A[1],start_z_mm=A[2],end_x_mm=B[0],end_y_mm=B[1],end_z_mm=B[2],
   length_mm=f'{length:.1f}',diameter_mm=p['diam'] or '',dimensions=p['dims'] or f"直徑 {p['diam']} mm；兩端襯套直徑 {p['diam']+16} mm、寬 30 mm",
   role=p['role'],group=cg if p['moving'] else 0,
   motion='隨對應卡鉗升降及轉向，不自轉' if p['moving'] else '引擎現有固定 group 0；動態變形另列為待辦',
   classification='工程估計',source='本計畫由 E92 模型輪心推算；BMW 未提供這些接點',material_convention=M2))
write('suspension_parts.csv',sus)

intervals=[[r['lod'],r['wheel'],r['component'],json.loads(r['collision_intervals_mm'])[0],fmt(-float(r['minimum_clearance_mm']))] for r in comp]
for r in intervals:r[3]=f'{r[3][0]}～{r[3][1]}'

pose_rows=[]
for r in out:
 loc=xyz((float(r['recorded_triangle_center_x_mm']),float(r['recorded_triangle_center_y_mm']),float(r['recorded_triangle_center_z_mm']))) if r['recorded_triangle_center_x_mm']!='' else '—'
 pose=r['compression_mm'] if r['compression_mm']!='' else '未知（全掃描最大值）'
 pose_rows.append([r['lod'],r['wheel'],pose,r['body_part'],r['overlap_depth_mm'],loc])

susrows=[]
for p in parts:
 length=math.dist(p['A'],p['B'])
 susrows.append([p['name'],xyz(p['A']),xyz(p['B']),f'{length:.1f}',p['dims'] or f"直徑 {p['diam']}",p['role'],'對應 5–8' if p['moving'] else '0'])

nl=chr(10)
md=f"""# E92 M3 後輪碰撞清單與前後懸吊補件計畫

本檔由 tools/rear_list.py 從既有測量資料產生，沒有重新掃描模型。CSV：data/rear_collisions.csv、data/suspension_parts.csv。

重跑：在 arch-report 執行 /usr/bin/python3 tools/rear_list.py。可用 --input 指定交接 ZIP 或目錄；本腳本讀取其中的 qa.json，僅整理交接檔原有的姿態紀錄。

## A. 後輪與車身的碰撞

座標單位 mm：+X＝駕駛者左側，−Y＝車頭，+Z＝上方。RR 是 −X 右後輪（group 3，交接檔標為 LR）；LR 是 +X 左後輪（group 4，交接檔標為 RR）。後輪全部轉向 0°。正壓縮向上。

兩個 LOD、兩側後輪共有 **{len(comp)} 組**零件碰撞：fixed floor、後側輪拱（rear quarter-1／rear quarter1）、rolled arch lip.001／.003。下表為 −284～+225 mm、每 1 mm 掃描中重疊（間隙 ≤ 0）的區間。

{table(['LOD','輪','車身零件','碰撞壓縮區間 mm','全掃描最大重疊 mm'],intervals)}

重疊深度＝−徑向間隙，是輪胎軸向寬度內的徑向重疊，不是三維最短穿透距離。下列逐姿態列出既有數值中所有碰撞，共 {len(out)} 筆，包含 12 筆全掃描最大值及 4 筆既有驗收最差姿態。其餘已記錄姿態的數值為正，不列入。

{table(['LOD','輪','壓縮 mm','車身零件','重疊深度 mm','已記錄三角面中心 (X, Y, Z)'],pose_rows)}

### 位置的解讀與缺漏

- 既有資料沒有逐零件、逐姿態保存精確接觸點；本表及 CSV 不虛構這些點。「—」表示該姿態沒有記錄限制三角面中心。全掃描最大深度也未保存發生時的壓縮值，只知道落在上表區間內。
- 底板原始範圍 X＝−710～710、Y＝−905～1145、Z＝242.5～327.5 mm。後輪胎內側 |X|＝637 mm，外側 |X|＝902 mm。底板只碰到後輪**內側前段**。靜止時包圍盒交集為 |X| 637～710、Y 約 1045.86～1145、Z 242.5～327.5 mm。CSV 為各指定姿態列出該姿態下的包圍盒交集，這是粗略可能區域。
- 記錄的底板三角面中心 X＝±225 mm，位於整片底板橫跨中央的大三角形上；近輪處的截面才與輪胎相交，不能把 ±225 當成實際接觸點。near LR 靜止值記錄為 (−225, 1145, 287.5)，也是同一片大底板的三角形中心。
- 後側輪拱與輪拱唇位於 |X| 較大的外側。near LR 在輪心正上方（1380.5 mm）的可見輪拱唇參考點為 (897.5, 1380.5, 738.0)，−X 側為 (−897.5, 1380.5, 738.0)；這些是靜態參考，不是各壓縮姿態的接觸點。
- 後輪壓縮超過輪拱碰撞起點 69 mm 或 73／75 mm 後，會碰到外側車身。外側輪拱線不得上移；只能修改內襯與底板。
- 既有驗收在 −70～+61 mm 的取樣中，每個 LOD 每個後輪 28 個姿態都碰到底板。

### GPT 交接檔 QA 中的後輪碰撞姿態

以下由原始 qa.json 合併相同行程與轉向的自轉紀錄。交接檔此表沒有深度和座標。

{table(['LOD','輪','壓縮 mm','轉向 °','自轉紀錄數','相交三角面對數'],handoff)}

## B. 補建前後羊角、避震器與控制臂

目前兩個 LOD 都沒有這些零件。此節只是計畫，排在現有七項建模之後，是否執行仍需協調。新增零件不得使用 role 12。

### 官方資料與估計

| 項目 | 內容 | 分類 | 來源 |
|---|---|---|---|
| 軸距／前、後輪距 | 2761 mm／1538、1539 mm | 官方 | [BMW 技術資料]({BMW}) |
| 前、後輪胎與輪圈 | 245/40 ZR18、8.5J×18／265/40 ZR18、9.5J×18 | 官方 | [BMW 技術資料]({BMW}) |
| 前懸型式與材料 | BMW 英國新聞稿：前軸部件全部為鋁合金 | 官方 | [BMW 新聞稿]({CH}) |
| 後懸型式與材料 | 五連桿後軸，E92 M3 使用鋁合金部件 | 官方 | [BMW 新聞稿]({CH}) |
| 下列所有接點、截面、長度、襯套 | 依模型輪心安排的視覺幾何 | 工程估計 | 未取得 BMW 懸吊硬點圖；非原廠尺寸 |
| 建議行程與緩衝塊 | 暫定工程候選值，待 Dot 獨立驗證 | 工程估計 | REPORT.md 第 6 節 |

### 幾何與接點

下表是 **+X 駕駛者左側**的靜止座標；−X 側將 X 變號。控制臂由車身／副車架端 A 連到羊角端 B。CSV 分別列出四輪全部 {len(sus)} 件。

{table(['零件','A (X, Y, Z) mm','B (X, Y, Z) mm','A–B 長度 mm','截面／尺寸','role','group'],susrows)}

- **前輪**：本計畫採用單一支柱加雙支臂下控制臂的簡化形式（工程估計）。兩支下臂共用外側球頭，可視為一件三角形下控制臂。轉向橫拉桿另接羊角後方。前羊角上端接避震外筒，外側輪轂座接到碟盤內側附近。
- **後輪**：每側五根連桿，符合 BMW 公布的五連桿形式；五根的個別方向及接點是估計。後避震器下端接第 3 根下連桿的下座連接件。
- **羊角**：用倒角長方體或橢球連接各球頭；前羊角約 60×110×230 mm，後羊角約 55×130×245 mm。
- **避震器**：下段圓筒套住上段活塞桿，活塞桿頂端接車身塔座；周圍以螺旋管建彈簧。前塔座 (s×560, −1360.5, 850)，後塔座 (s×545, 1430.5, 825)。
- **細節預算**：near 每根支臂 12 邊，far 6 邊；兩端加襯套僅在 near。新增後整個 LOD 必須維持 uint16，頂點數以不超過 65535 為目標；若超出，停止並降低分段數。
- **鏡射**：(x, y, z) → (−x, y, z)，法線 (nx, ny, nz) → (−nx, ny, nz)，反轉三角面纏繞。

### Role 與 group 慣例

依 M2 G87 v4/far/parts.json：羊角主體 role 3（黑色飾件）、羊角安裝座 role 7（合金），與對應卡鉗同 group；控制臂 role 3、group 0；避震器視覺件 role 7、group 0。輪拱內襯 role 5（橡膠）、group 0。彈簧建議 role 3，襯套建議 role 5、group 0。

| 輪 | 車輪旋轉 group | 羊角與卡鉗 group |
|---|---:|---:|
| −X 右前 RF | 1 | 5 |
| +X 左前 LF | 2 | 6 |
| −X 右後 RR | 3 | 7 |
| +X 左後 LR | 4 | 8 |

引擎目前把 group 0 視為固定車身，所以控制臂和避震器在升降時不會跟著變形。這是視覺上的限制；若要使兩端始終相接，需另外協調引擎或使用可變形表示，不能自行修改共用物理。

### 間隙與待檢查事項

- 懸吊零件與輪胎的一般目標間隙為 10 mm（工程估計），設計上的球頭、襯套及輪轂接合處除外。後輪內襯內壁計畫在 |X|＝612 mm，內側表面為 |X|＝615 mm。
- 有多個後輪接點位於 |X| 690～738 mm，靠近現有碟盤內側面 |X|＝751.5 mm；羊角和輪轂座可能與碟盤、卡鉗或內襯重疊。避震上座也需穿過內襯。建模時須在內襯留局部開口或凹槽，不能改外側輪拱線。
- 後羊角、輪轂座及外側接點在本計畫中是初步佈局；最終驗收集中在整個區塊完成後執行。
"""
(ROOT/'REAR_COLLISIONS_AND_SUSPENSION.md').write_text(md,encoding='utf-8')
print(len(comp),len(out),len(sus),len(handoff))
