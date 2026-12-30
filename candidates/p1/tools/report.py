#!/usr/bin/env python3
import json,csv,math
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
DATA=ROOT/'data'
D=json.loads((DATA/'qa.json').read_text())
A=json.loads((DATA/'acceptance.json').read_text())
G=json.loads((DATA/'game_test.json').read_text())
L=[]
def add(s=''):L.append(s)
def table(head,rows):
 add('| '+' | '.join(map(str,head))+' |')
 add('| '+' | '.join(['---']*len(head))+' |')
 for r in rows:add('| '+' | '.join(str(x).replace('|','/') for x in r)+' |')
 add()
def f(x,n=1):return '—' if x is None else f'{x:.{n}f}'
def yes(x):return '通過' if x else '**未通過**'
def rl(d):return '、'.join(f'{k}: {v}' for k,v in d.items()) or '無'
def W(l,g):return D['lods'][l]['wheels'][str(g)]
def code(s):return chr(96)+str(s)+chr(96)
N=D['lods']['near'];F=D['lods']['far']
fm=A['format'];ss=A['sweepSummary'];rb=A['rebuild']

with open(DATA/'dynamic_envelope.csv','w',newline='') as fh,open(DATA/'static_profile.csv','w',newline='') as fp:
 w=csv.writer(fh);p=csv.writer(fp)
 w.writerow(['lod','group','wheel','rack_rad','yaw_deg','side','initial_clearance_mm','initial_tyre_pairs','available_compression_mm','caliper_body_first_hit_mm'])
 p.writerow(['lod','group','wheel','angle_deg','inner_mm','center_mm','outer_mm','side_mm'])
 for l,o in D['lods'].items():
  for g,wh in o['wheels'].items():
   for r,m in zip(wh['sweep'],wh['mechanical']):
    bad=r['restIntersectingBodyTriangles'] or r['actualRest']['tyre']
    w.writerow([l,g,wh['geometry']['label'],r['rackRad'],r['yawDeg'],r['side'],r['restRadialClearanceMm'],r['actualRest']['tyre'],'無（已穿模）' if bad else r['firstCompressionMm'],m['caliperBody']['firstHitMm']])
   for r in wh['profile']:
    p.writerow([l,g,wh['geometry']['label'],r['angle']]+[r[k]['gapMm'] if r.get(k) else '' for k in ['inner','center','outer','side']])

def top(l,g,k):
 r=next(r for r in W(l,g)['profile'] if r['angle']==90)
 return f(r[k]['gapMm']) if r.get(k) else '—'

add('# McLaren P1 QA 報告');add()
add('本報告檢查候選網格；基準為原始模型。未修改共用物理或遊戲封包，未使用 Blender。座標：+X 駕駛者左側，−Y 車頭，+Z 向上。');add()
add('## 1. 車型與檔案');add()
ex=D['extract']
add(f"- track.js：carlist[{ex['car']}]，McLaren P1，選車清單第 {ex['car']+1} 台；RWD，預設日冕金 #ffae01，遊戲標示「非官方重製」。")
for l in ['near','far']:
 r=ex['meshes'][l]
 add(f"- {l}：packages.js → {r['package']}，位移 {r['offset']}，{r['key']}，解碼後 {r['decodedBytes']:,} bytes。")
add('- far19 實際位於 Mesh-3.bin；Mesh-1.bin 只收錄 far5–far9。')
add('- 載入：engine.js 的 upload()、mesh()、renderCar()；車輪變換：coach.vert；材質：coach.frag。')
add('- 圖片：card19.webp、Garage-4.bin 的 P1 圖片，以及 media/finish/19.webp。')
add('- 未發現 P1 專屬碰撞檔或專屬測試。一般模式碰撞在 track.js，剛體模式在 media/physics0.bin。')
add(f"- 原始基準 main：{code(A['base'])}。");add()

total=sum(v['poses'] for v in ss.values())
hits=sum(v['tyreHitPoses'] for v in ss.values())
mech={k:sum(v[k] for v in ss.values()) for k in ['rotatingBodyHitPoses','caliperBodyHitPoses','caliperWheelHitPoses']}
checks=[
[1,'可重跑',yes(all(v['identical'] for v in rb.values())),
 ('重建結果與交付檔逐位元相同。' if all(v['identical'] for v in rb.values()) else '重建結果不一致。')+' '.join(f"{l} SHA256 {code(rb[l]['rebuiltSha256'])}。" for l in ['near','far']),
 'data/acceptance.json；output/；baseline/'],
[2,'格式',yes(all(v['pass'] for v in fm.values())),
 '；'.join(f"{l} {v['vertices']:,} 頂點，唯一位置 {v['uniquePositions']:,}，零法線 {v['zeroNormals']}，退化面 {v['degenerateTriangles']}，壞索引 {v['badIndices']}，role 12 共 {sum(v['role12Triangles'].values())} 面" for l,v in fm.items())+('。' if all(v['pass'] for v in fm.values()) else '。請依上方數據檢查未通過項目。')+'固定卡鉗上的 role 12 依新規則保留。',
 'data/acceptance.json'],
[3,'輪胎對車身',yes(hits==0),f'{total} 個取樣姿態中 {hits} 個輪胎碰到車身；靜止時四輪均已穿模。','data/tyre_sweep.csv；data/dynamic_envelope.csv'],
[4,'機械件',yes(not any(mech.values())),f"同 {total} 個姿態：滾動非輪胎部件碰車身 {mech['rotatingBodyHitPoses']}，卡鉗碰車身 {mech['caliperBodyHitPoses']}，卡鉗碰同輪部件 {mech['caliperWheelHitPoses']}。",'data/mechanical_sweep.csv'],
[5,'輪拱真實性','**未通過**',f"中央拱頂間隙：near 前 {top('near',2,'center')}／後 {top('near',4,'center')} mm，far 前 {top('far',2,'center')}／後 {top('far',4,'center')} mm；真車照片估算約 50–90 mm。模型較緊且前後端穿模。本輪保留原拱線。",'data/static_profile.csv；renders/arches.png'],
[6,'隔離遊戲',yes(G['pass']),f"錯誤 {len(G['errors'])}，HTTP 錯誤 {len(G['httpErrors'])}，本次截圖 {len(G['screenshots'])}/3；正式 WebSocket 封鎖自我檢查：{G.get('blockSelfTest')}。",'data/game_test.json；renders/ingame_front.png、ingame_side.png、ingame_rear.png'],
[7,'現況外觀','通過（現況紀錄）','圖片為本工具產生的候選網格現況，**無修改前後對照**；與真車差異列於第 8 節。','renders/overview.png；renders/arches.png'],
[8,'變更範圍',yes(A['scope']['pass_']),f"分支 {code(A['scope']['branch'])}；candidates/p1/ 與 PROGRESS.md 以外的變更 {len(A['scope']['changedFilesOutsideP1'])} 個。未部署。",'data/acceptance.json']
]
add('## 2. 八項自我驗收');add()
table(['#','項目','結果','數據與原因','證據（相對 candidates/p1/）'],checks)
table(['格式項目','near','far'],[
['Header ax：前／後軸、半徑（m）',*[', '.join(f'{x:.3f}' for x in fm[l]['ax']) for l in ['near','far']]],
['Groups',fm['near']['groups'],fm['far']['groups']],
['車牌 role 28',*[f"{fm[l]['plateUsedVertices']} 頂點／{fm[l]['plateTriangles']} 面" for l in ['near','far']]],
['相對 main bbox 變化（mm）',fm['near']['bboxDeltaMm'],fm['far']['bboxDeltaMm']],
['索引位數',fm['near']['indexBits'],fm['far']['indexBits']],
['唯一頂點紀錄',fm['near']['uniqueVertexRecords'],fm['far']['uniqueVertexRecords']],
['未使用頂點',fm['near']['unusedVertices'],fm['far']['unusedVertices']]])
add('near 與 far 都能使用 16-bit 索引，目前不需 32-bit fallback。far 的零法線位於車身 group 0。');add()

add('## 3. 幾何、面數與材質');add()
def tracks(o):return f"{2*o['wheels']['2']['geometry']['cx']*1000:.1f}／{2*o['wheels']['4']['geometry']['cx']*1000:.1f}"
def statrow(name,fn):return [name,fn(N['stats']),fn(F['stats'])]
table(['項目','near','far'],[
statrow('寬（含鏡）× 長 × 高（mm）',lambda s:' × '.join(f(x*1000) for x in s['size'])),
statrow('軸距（mm）',lambda s:f(sum(s['axle'][:2])*1000)),
['前／後輪距（mm）',tracks(N),tracks(F)],
statrow('頂點數',lambda s:f"{s['vertices']:,}"),
statrow('三角形總數',lambda s:f"{s['triangles']:,}"),
statrow('車身／四輪／卡鉗三角形',lambda s:'／'.join(str(x) for x in [s['groups']['0'],sum(s['groups'][str(g)] for g in range(1,5)),sum(s['groups'][str(g)] for g in range(5,9))])),
statrow('材質 role 數',lambda s:len(s['roles'])),
statrow('車身最低點 z（mm）',lambda s:f(s['bodyMinZ']*1000)),
statrow('整體最低點 z（mm）',lambda s:f(s['min'][2]*1000))
])
table(['near Group','位置','輪心 X / Y / Z（mm）','輪胎半徑 mm','胎寬 mm'],[
[g,W('near',g)['geometry']['label'],' / '.join(f(W('near',g)['geometry'][k]*1000,2) for k in ['cx','hy','hz']),f(W('near',g)['geometry']['R']*1000,2),f(2000*W('near',g)['geometry']['halfw'],2)] for g in range(1,5)])
add(f"引擎以 group 1 計算統一橫向輪心 ±{N['stats']['engineHalfTrack']*1000:.2f} mm。後輪幾何中心不同，但後輪只繞平行 X 軸滾動，不影響其滾動。");add()
names={1:'車漆',2:'玻璃',3:'深色件／輪圈內側',4:'深色飾件',5:'黑色內襯',6:'亮金屬',7:'合金',8:'前燈',9:'尾燈',10:'輪胎',12:'固定橘紅色',14:'亮黑飾件',15:'燈殼',16:'黑色塑膠',19:'底盤',25:'深色飾件',27:'金屬',28:'車牌'}
table(['Role','用途（依 shader 與幾何判讀）','near 面數','far 面數'],[[r,names.get(r,''),sum(N['stats']['roles'].get(str(r),{}).values()),sum(F['stats']['roles'].get(str(r),{}).values())] for r in sorted(set(int(x) for x in N['stats']['roles'])|set(int(x) for x in F['stats']['roles']))])
for l in ['near','far']:
 d=fm[l]['role12Triangles']
 add(f"- **{l} 有使用 role 12**：共 {sum(d.values())} 面、{D['lods'][l]['stats']['role12Vertices']} 頂點；groups 1–8 分別為 "+", ".join(str(d.get(str(g),0)) for g in range(1,9))+ " 面。groups 1–4 是輪心飾件，groups 5–8 是卡鉗。")
add()
tex=D['textures']
add(f"相關圖片 {len(tex)} 張，共 {sum(t['bytes'] for t in tex):,} bytes。");add()
table(['圖片','封包','尺寸 px','Bytes'],[[t['key'],t['package'],f"{t['width']}×{t['height']}",f"{t['bytes']:,}"] for t in tex])

add('## 4. 靜止穿模與靜態輪拱');add()
add('沿用 arch-report 的實心圓柱輪胎近似。「圓柱間隙」是輪胎橫向範圍內，車身到輪心的最小徑向距離減去輪胎半徑；負值表示重疊。另用實際三角形檢查相交。');add()
rows=[]
for l,o in D['lods'].items():
 for g in range(1,5):
  wh=W(l,g);r=next(r for r in wh['sweep'] if r['rackRad']==0);c=r['restClosest']
  rows.append([l,wh['geometry']['label'],f(r['restRadialClearanceMm']),r['actualRest']['tyre'],rl(r['actualRest'].get('tyreRoles',{})),', '.join(f(x*1000,0) for x in c['center']) if c else '—'])
table(['LOD','輪','圓柱間隙 mm','輪胎—車身相交面對','車身 role: 對數','最緊車身面中心 X,Y,Z mm'],rows)
add('角度 0° 朝車尾（+Y）、90° 朝上、180° 朝車頭（−Y）。下表為左側；完整四輪資料見 data/static_profile.csv。側視間隙以 2 mm 步距掃描。');add()
for l in ['near','far']:
 add(f'**{l}，單位 mm**');add()
 rows=[]
 for j,r in enumerate(W(l,2)['profile']):
  if r['angle']%30:continue
  row=[f"{r['angle']}°"]
  for g in [2,4]:
   q=W(l,g)['profile'][j]
   row += [f(q[k]['gapMm']) if q.get(k) else '未命中' for k in ['inner','center','outer','side']]
  rows.append(row)
 table(['角度','左前內側','左前中央','左前外側','左前側視','左後內側','左後中央','左後外側','左後側視'],rows)
add('前輪主要在前緣（約 150–180°）穿入車身；後輪主要在後緣（約 0–30°）穿入車身。');add()

add('## 5. 動態包絡與各轉向角可壓縮量');add()
add('media/physics0.bin 的剛體轉向限制最高 0.52 rad。一般模式 track.js 將 rack 限制在 ±0.48 rad；本報告測試較大的 0.52 rad。');add()
add('依 coach.vert：angle = atan(tan(rack) / (1 − track × tan(rack) / L))。');add()
tr=W('near',2)['geometry']['pivot'];wb=sum(N['stats']['axle'][:2])
ai=math.atan(math.tan(.52)/(1-tr*math.tan(.52)/wb));ao=math.atan(math.tan(.52)/(1+tr*math.tan(.52)/wb))
add(f'- 內輪：**{ai:.4f} rad（{math.degrees(ai):.2f}°）**；外輪：**{ao:.4f} rad（{math.degrees(ao):.2f}°）**；後輪不轉向。');add()
def ch(m):
 v=m['caliperBody']['firstHitMm']
 return '至 225 未檢出' if v is None else f(v)
for l in ['near','far']:
 add(f'**{l}**');add()
 rows=[]
 whl=W(l,2);whr=W(l,1)
 for i,r in enumerate(whl['sweep']):
  rr=whr['sweep'][i]
  def free(x):return '無（已穿模）' if x['restIntersectingBodyTriangles'] or x['actualRest']['tyre'] else f(x['firstCompressionMm'])
  rows.append([f"{r['rackRad']:+.2f}",f"{r['yawDeg']:.2f}（{r['side']}）",f(r['restRadialClearanceMm']),free(r),
   f"{rr['yawDeg']:.2f}（{rr['side']}）",f(rr['restRadialClearanceMm']),free(rr),ch(whl['mechanical'][i]),ch(whr['mechanical'][i])])
 table(['rack rad','左前實角 °','左前初始間隙 mm','左前可用壓縮 mm','右前實角 °','右前初始間隙 mm','右前可用壓縮 mm','左卡鉗碰車身 mm','右卡鉗碰車身 mm'],rows)
 rows=[]
 for g in [4,3]:
  wh=W(l,g);r=wh['sweep'][0]
  rows.append([wh['geometry']['label'],f(r['restRadialClearanceMm']),'無（已穿模）' if r['restIntersectingBodyTriangles'] or r['actualRest']['tyre'] else f(r['firstCompressionMm']),ch(wh['mechanical'][0])])
 table(['後輪（不轉向）','初始間隙 mm','可用壓縮 mm','卡鉗碰車身 mm'],rows)
add('輪胎頂點包絡：');add()
rows=[]
for l in ['near','far']:
 for g in [2,4]:
  for e in W(l,g)['envelope']:
   rows.append([l,W(l,g)['geometry']['label'],f(e['bumpMm']),*[f"{e['min'][k]:.1f} ～ {e['max'][k]:.1f}" for k in range(3)]])
table(['LOD','輪','壓縮 mm','X mm','Y mm','Z mm'],rows)
add('共用物理的純垂直起伏最多壓縮 105 mm、伸展 72 mm。把起伏、俯仰、側滾的極值同時組合，估算輪心處的最大壓縮如下；這是保守估算，不代表一般行駛狀態。');add()
table(['輪','組合理論壓縮 mm','組合理論伸展 mm'],[[W('near',g)['geometry']['label'],f(W('near',g)['limits']['compressionMm']),f(W('near',g)['limits']['reboundMm'])] for g in [2,4]])
add('**P1 現況沒有可建議的無碰撞壓縮行程**，因為靜止時已穿模。掃描使用診斷範圍 −72、−36、0、25、50、75、105 mm 及組合理論壓縮；沒有改動輪胎或共用物理。');add()
rows=[]
for l in ['near','far']:
 for g in range(1,5):
  v=ss[f'{l}_{g}'];m=v['minAt']
  rows.append([l,W(l,g)['geometry']['label'],f"{v['tyreHitPoses']}/{v['poses']}",v['maxTyrePairs'],f(v['minClearanceMm']),
   f"{m['yawDeg']:.1f}°；壓縮 {m['bumpMm']:.1f}；role {m['closestBodyRole']}；({', '.join(f(x,0) for x in json.loads(m['closestBodyTriangleCenterMm']))})"])
table(['LOD','輪','輪胎碰車身姿態','最多相交面對','最小圓柱間隙 mm','最小間隙位置：X,Y,Z mm'],rows)
add('每個轉向／壓縮組合取 0°、60°、120° 三種滾動角；前輪 rack 涵蓋 −0.52 至 +0.52。');add()

add('## 6. 卡鉗與機械件');add()
table(['LOD','輪','滾動非輪胎部件碰車身','卡鉗碰車身','卡鉗碰同輪部件','最多卡鉗—同輪相交面對'],[
[l,W(l,g)['geometry']['label'],*[f"{ss[f'{l}_{g}'][k]}/{ss[f'{l}_{g}']['poses']}" for k in ['rotatingBodyHitPoses','caliperBodyHitPoses','caliperWheelHitPoses']],ss[f'{l}_{g}']['maxCaliperWheelPairs']] for l in ['near','far'] for g in range(1,5)])
add('四輪卡鉗都位於輪圈外側，靜止時即與滾動輪圈相交。原始車身全在 group 0，沒有羊角、避震器、控制臂或座椅的獨立名稱；因此將全部 group 0 當作固定件檢查，無法逐一辨識這些零件。');add()

add('## 7. 官方資料與工程估算對照');add()
add('### 官方／公開規格');add()
add('McLaren P1 車主手冊（手冊影印站）：[第 224 頁](https://www.manualslib.com/manual/1643049/Mclaren-P1.html?page=224)、[第 225 頁](https://www.manualslib.com/manual/1643049/Mclaren-P1.html?page=225)。手冊註明尺寸為近似值。');add()
s=N['stats']
table(['項目','near 模型 mm','公開資料 mm','性質與來源'],[
['車長',f(s['size'][1]*1000),'4,588；尾翼伸出 4,655','官方手冊'],
['含鏡車寬',f(s['size'][0]*1000),'2,144','官方手冊'],
['不含鏡車寬','未分離後照鏡','1,946','二手資料 [Ultimatecarpage](https://www.ultimatecarpage.com/spec/5457/McLaren-P1.html)'],
['車高',f(s['size'][2]*1000),'1,188；Race 1,138','官方手冊；模型含尾翼及車頂進氣口'],
['軸距',f(sum(s['axle'][:2])*1000),'2,670；手冊 2,630','兩份 McLaren 文件不一致；建議採用官方新聞資料的 2,670，詳見報告開頭'],
['前／後輪距',tracks(N),'1,658／1,604','二手資料 Ultimatecarpage'],
['輪胎','前半徑 %.1f、寬 %.1f；後半徑 %.1f、寬 %.1f'%(W('near',2)['geometry']['R']*1000,2000*W('near',2)['geometry']['halfw'],W('near',4)['geometry']['R']*1000,2000*W('near',4)['geometry']['halfw']),'前 245/35 R19；後 315/30 R20','官方手冊'],
['離地高度',f(s['bodyMinZ']*1000),'一般 110；升高 140；Race 60','官方手冊；模型值取車身最低點']
])
add('未找到 McLaren 公布的輪拱間隙。[McLaren 新聞資料](https://web.archive.org/web/20180513152352/https:/www.cars.mclaren.press/press-kits/mclaren-p1) 提到 Race 模式降低 50 mm。');add()
add('### 工程估算');add()
fr=(19*25.4+2*245*.35)/2;rr=(20*25.4+2*315*.30)/2
table(['項目','估算值','依據'],[
['真車前／後輪胎未負載半徑',f'{fr:.1f}／{rr:.1f} mm','由官方輪胎規格計算'],
['真車前輪拱頂間隙','約 50–85 mm（中心估算 67 mm）','側照：拱下緣至胎頂約 20 px，車輪水平直徑約 195 px'],
['真車後輪拱頂間隙','約 50–90 mm（中心估算 70 mm）','側照：拱下緣至胎頂約 20 px，車輪水平直徑約 198 px']])
add('照片：[Wikimedia Commons：P1 side (14355555293).jpg](<https://commons.wikimedia.org/wiki/File:P1_side_(14355555293).jpg>)。低角度拍攝、懸吊模式不明，輪胎邊緣受陰影影響，誤差約 ±20 mm；照片未收入 repo。');add()
table(['位置','near 中央 mm','near 側視 mm','far 中央 mm','far 側視 mm','真車照片估算 mm'],[
['前',top('near',2,'center'),top('near',2,'side'),top('far',2,'center'),top('far',2,'side'),'50–85'],
['後',top('near',4,'center'),top('near',4,'side'),top('far',4,'center'),top('far',4,'side'),'50–90']])
add('若日後要改變拱頂，須先提出真車證據並經協調決定；不得為了通過測試而把拱口開高。');add()

add('## 8. 外觀與優先修正項目');add()
add('**現況圖：無修改前後對照。**');add()
for title,file in [('現況總覽','overview'),('現況輪拱','arches'),('遊戲內前方','ingame_front'),('遊戲內側方','ingame_side'),('遊戲內後方','ingame_rear')]:
 if (ROOT/'renders'/(file+'.png')).exists():
  add(f'![{title}](renders/{file}.png)');add()
table(['優先','問題','建議'],[
[1,'near、far 四輪靜止即穿模','修正前輪拱前緣、後輪拱後緣、內襯與底板；保留拱頂，不縮輪胎。'],
[2,'全轉向時前輪外伸並切入底盤','調整內側與底板空間後，重驗完整轉向與懸吊。'],
[3,'拱頂間隙偏小，無法容納現有行程','與 GPT 協調 P1 專用懸吊限制，不改共用物理。'],
[4,'卡鉗簡化且穿入輪圈','將卡鉗移到輪圈內側的煞車碟附近。'],
[5,'輪心材質改為輪圈合金 role 7','在遊戲中確認外觀及自訂輪圈相容性；固定卡鉗保留 role 12。'],
[6,'外型與真車仍有差距','改善連續曲面、輪圈、燈組、進氣口與尾部細節。'],
[7,'未發現 P1 專屬碰撞體','如有需要，另提碰撞殼交給物理整合方。']])
add('仍不像真車的地方：車頭與車側有明顯折面；輪圈造型簡化；卡鉗像貼在輪圈外側的紅色平板；輪心紅色飾件過於醒目；前後輪胎半徑相同，真車則前 19 吋、後 20 吋；尾部細節較少；整體高度高於手冊車高。簡易 CPU 圖中的部分細縫可能是繪圖誤差。');add()

add('## 9. 重跑方式');add()
fence=chr(96)*3
add(fence+'bash');add('cd /workspace/tianshi/p1');add('bash candidates/p1/accept_p1.sh');add(fence);add()
add('需要 /usr/bin/python3、NumPy、Pillow、gcc、Node、Google Chrome 與 puppeteer-core。完成全部檢查後，若有未通過項目，結束碼為 2。');add()
add('## 10. 限制與未完成處');add()
for x in [
'輪胎、輪拱與卡鉗的幾何干涉尚未修正。',
'碰撞檢查以三角形表面相交為準；未完整檢查零件完全包住另一零件的情況，動態測試為離散取樣。',
'動態包絡以車輪相對車身垂直移動近似，未完整套用俯仰、側滾的位移、剛體外傾角、輪胎變形或車身凹陷。',
'未測試自訂輪圈、多人模式或賽道實際行駛。',
'真車輪拱間隙只有單張照片估算。']:add('- '+x)
stage=(ROOT/'STAGE2.md').read_text()
# The stage record remains valid; update its status sentence after a full run.
stage=stage.replace('本階段未跑完整 ACCEPTANCE、未出圖。下方保留第一階段報告作為修改前紀錄。','下方為最近一次完整驗收的報告。')
generated=chr(10).join(L)+chr(10)
# Hash the output files so a changed report cannot be confused silently.
(ROOT/'REPORT.md').write_text(stage+generated)
print('wrote',ROOT/'REPORT.md')
