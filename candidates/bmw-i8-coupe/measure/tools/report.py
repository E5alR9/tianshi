#!/usr/bin/env python3
import json
import numpy as np
from measure import BASE,write_csv,load,LODS
EU='https://www.press.bmwgroup.com/italy/article/attachment/T0172106IT/255567'
BG='https://www.press.bmwgroup.com/bulgaria/article/attachment/T0178410BG/263982'
US='https://www.press.bmwgroup.com/usa/article/detail/T0145577EN_US/the-bmw-i8-%20-ushering-in-a-new-era-of-sustainable-performance-priced-from-135-925-in-the-us'
specs=[]
def add(k,v,c='官方規格',s=EU):specs.append(dict(item=k,value=v,classification=c,source=s))
for k,v in [
('車門／座位','2／4'),('長／寬／高（空載）','4689／1942／1293 mm'),('軸距','2800 mm'),
('前／後輪距','1644／1721 mm'),('離地高','117 mm'),('迴轉圓','12.3 m'),
('車重 DIN／EU','1485／1560 kg'),('空載前後配重','49／51 %'),('Cd × 正面面積','0.26 × 2.15 m²'),
('驅動方式','插電式混合動力四驅；汽油引擎驅動後軸，電動馬達驅動前軸'),
('汽油引擎','1.5 L 直列三缸 Turbo，1499 cm³'),
('汽油引擎輸出','170 kW／231 hp @ 5800 rpm；320 Nm @ 3700 rpm')]:add(k,v)
add('前軸馬達','96 kW／131 hp @ 4800 rpm；250 Nm @ 0 rpm',s=BG)
add('變速箱','後軸 6 速自排；前軸馬達 2 速自排')
add('系統輸出','266 kW／362 hp')
add('系統扭力','570 Nm',s=US)
add('高壓電池','鋰離子 355 V；總／可用 7.1／5.2 kWh',s=BG)
for k,v in [('0–100 km/h','4.4 s'),('80–120 km/h','2.6 s'),('極速','250 km/h（電子限制）；純電 120 km/h'),
('前／後輪胎','195/50 R20／215/45 R20'),('前／後輪圈','7J × 20／7.5J × 20 鍛造鋁圈'),('轉向','電動齒輪齒條，16.0:1')]:add(k,v)
add('前懸吊','鋁合金；下層有 wishbone 與 tie rod，具抗點頭',s=BG)
add('後懸吊','鋁合金五連桿',s=BG)
add('前／後胎名目半徑','351.50／350.75 mm','由官方輪胎尺寸計算')
add('懸吊壓縮／伸展行程','未找到公開官方數值','未取得','—')
add('真車輪拱間隙','未找到官方數值或可靠實車量測','未取得','—')
add('含後照鏡總寬','2080 mm（模型）','工程估計（交接模型）','source/README.md')
D=BASE/'data'
write_csv(D/'specifications.csv',specs)
data={l:json.loads((D/'checkpoints'/f'{l}.json').read_text()) for l in LODS}
summary=json.loads((D/'summary.json').read_text())
prop=json.loads((D/'proposal.json').read_text())['axles']
ver=json.loads((D/'verification.json').read_text())
conv=json.loads((BASE/'engine/conversion.json').read_text())
out=[]
p=out.append
def table(head,rows):
 p('| '+' | '.join(map(str,head))+' |')
 p('| '+' | '.join('---' for _ in head)+' |')
 for r in rows:p('| '+' | '.join(str(x) for x in r)+' |')
 p('')
def fmt(x):return '—' if x is None else f'{x:.2f}'
def section(title,text=''):
 p(title);p('')
 if text:p(text);p('')

section('# BMW i8 Coupé (2014) — 第一階段輪組測量報告',
'日期：2026-12-30（台北時間）。基準：main 7104ab9fa16b1f8a2e1c9ae71b407ffef2698b89。分支：candidate/bmw-i8-grok。本階段只測量交接模型並建立引擎座標基準，沒有改動車身、輪拱或共用物理。尚不可上線。')
section('## 1. 結論')
p('- 三個 LOD、四輪在所有取樣轉向角的靜止高度，都沒有輪胎與車身相交；壓縮較大時才出現干涉。')
p(f"- 跨 near／mid／far 的最小首次接觸壓縮量：前軸 **{prop['F']['geometric_compression_mm']:.2f} mm**，後軸 **{prop['R']['geometric_compression_mm']:.2f} mm**。限制零件是輪拱內折邊 B_ARCH inner return，其內端比外側拱線低 8 mm。")
p(f"- 建議壓縮上限（工程估計）：前 **{prop['F']['compression_hard_mm']} mm**、後 **{prop['R']['compression_hard_mm']} mm**；兩軸伸展 {prop['F']['droop_mm']} mm。")
p('- 三個 LOD 的卡鉗都與碟盤相交；mid 四輪、far 後輪的卡鉗還與輪圈／輪輻組相交。這些在靜止時就存在，限制懸吊行程無法解決。')
p('')
section('## 2. 來源與座標')
p('- 主來源為 Slack #ai 的 i8-Coupe-original-Grok-handoff.zip。Google Drive 04_Original-BMW-classic-and-i8_5-models.zip 內的 i8，23 個解壓檔與 Slack 版本逐檔相同。未使用 Roadster 掃描模型。雜湊見 source_manifest.json。')
p('- 來源 Blender 座標：前方 −X、駕駛左側 −Y、+Z 向上。引擎座標：+X 駕駛左側、前方 −Y、+Z 向上。轉換為繞 Z 軸 +90°：(x, y, z) → (−y, x, z)，行列式 +1，沒有鏡像。')
p('- engine/ 的基準 GLB 以新增根節點完成轉換，原始二進位區塊及 14 個 PBR 材質完全保留。本階段沒有遊戲 .bin。後續匯出 .bin 時不可用 role 12，該類深色材質改用 role 3。')
p('')
rows=[]
for l in ('near','mid','far'):
 d=data[l];a=ver['assets'][l];size=np.array(d['bounds_max'])-np.array(d['bounds_min'])
 rows.append([l,d['triangles'],' × '.join(f'{x:.4f}' for x in [size[1],size[0],size[2]]),a['degenerate_triangles'],conv[l]['materials_preserved']])
table(['LOD','GLB 三角形','長×寬×高 m（含後照鏡）','退化三角形','PBR 材質'],rows)
p('三角形數直接讀取 GLB；mid／far 比交接手冊的 Blender 匯入統計多 40 面，尚未確認這 40 面差異的原因。原始 GLB 的退化面須在後續匯出遊戲檔前清理。');p('')
rows=[]
for w,W in data['near']['wheels'].items():
 rows.append([w,', '.join(f'{v:.5f}' for v in W['hub']),fmt(W['actual_radius_mm']),fmt(W['actual_width_mm']),
 fmt(data['mid']['wheels'][w]['actual_radius_mm']),fmt(data['far']['wheels'][w]['actual_radius_mm'])])
table(['輪','near 輪心 (X,Y,Z) m','near 半徑 mm','near 實際胎寬 mm','mid 半徑 mm','far 半徑 mm'],rows)
p('模型胎寬比名目胎寬小 8 mm。測量採保守實心圓柱，半徑與軸向範圍取各 LOD 實際輪胎和官方名目尺寸的聯集。mid／far 輪胎減面後半徑略增；遠景前輪鋁圈組的最大半徑約 270 mm，高於近景的 254 mm，宜檢查減面變形。');p('')

section('## 3. 規格基準','以 2014 年 3 月歐洲 Coupe 為準。BMW 原附件連結目前回到新聞室首頁，官方數值取自搜尋引擎保留的 BMW 官方頁內容。美國資料只用於補充系統扭力。交接檔記錄英國文章高度為 1298 mm，本模型維持歐洲規格 1293 mm。')
table(['項目','數值','類別','來源'],[[s['item'],s['value'],s['classification'],f"[BMW]({s['source']})" if s['source'].startswith('http') else s['source']] for s in specs])

section('## 4. 靜態包絡','角度：0° 為輪心往車尾，90° 為正上方，180° 為輪心往車頭。外觀輪拱取該側烤漆車身的正交側面投影；胎寬內間隙在胎寬範圍內取 21 個縱向剖面。每格為「外觀輪拱／胎寬內」間隙，單位 mm。下表為左側，完整資料見 data/static_profile.csv。')
rows=[]
for a in range(0,181,30):
 row=[a]
 for l in ('near','mid','far'):
  for w in ('FL','RL'):
   vals=[]
   for band in ('outer','full'):
    r=next(r for r in data[l]['static'] if r['wheel']==w and r['angle_deg']==a and r['band']==band)
    vals.append('—' if r['gap_mm'] is None else f"{r['gap_mm']:.1f}")
   row.append(' / '.join(vals))
 rows.append(row)
table(['角度','near 前','near 後','mid 前','mid 後','far 前','far 後'],rows)
p('胎寬內讀值受離散剖面取樣影響，尤其車身外側很窄的區域；增加剖面數會得到較小的讀值。far 的部分內折邊在減面後不連續，因此某些方向會射到更遠的車身。例如 RL 90°，21 個剖面讀到 138.0 mm，101 個剖面約 88.4 mm。這些靜態徑向讀值不用來決定行程，行程以涵蓋全部三角面的動態計算為準。');p('')
p('near 拱頂外觀間隙前 65.00、後 45.00 mm，符合交接建模腳本的設計值；拱頂離地約 768.0、746.5 mm。這是模型設計值，未找到真車輪拱間隙的可靠數據，不能宣稱與實車一致。本階段保留原拱線。');p('')

section('## 5. 動態包絡','壓縮由模型靜止姿態起算，正值為車輪相對車身上升，掃描範圍 −220 至 +225 mm。每個三角面裁切到輪胎軸向範圍後，解析計算與實心圓柱相交的連續垂直區間，取離開靜止姿態後的第一個接觸點。轉向依 coach.vert 的 Ackermann 公式：angle = atan(tan(rack) / (1 − x·tan(rack) / L))。前輪齒條 −0.52 至 +0.52 rad，步距 0.04 rad，另加 ±0.48 rad，共 27 個值；後輪不轉向。')
rows=[]
for rk in [0,.16,.32,.48,.52]:
 row=[f'±{rk:.2f}' if rk else '0']
 for sg in (1,-1):
  rr=next(r for r in data['near']['dynamic'] if r['wheel']=='FL' and abs(r['rack_rad']-sg*rk)<1e-8)
  row.append(f"{abs(rr['steer_deg']):.2f}")
  for l in ('near','mid','far'):
   r=next(r for r in data[l]['dynamic'] if r['wheel']=='FL' and abs(r['rack_rad']-sg*rk)<1e-8)
   row.append(fmt(r['compression_contact_mm']))
 rows.append(row)
table(['齒條 rad','內輪 °','near mm','mid mm','far mm','外輪 °','near mm','mid mm','far mm'],rows)
p('上表為前輪首次接觸壓縮量；左右輪結果相同。');p('')
rows=[]
for l in ('near','mid','far'):
 for ax,name in [('F','前'),('R','後')]:
  s=summary[l][ax];rs=[r for r in data[l]['dynamic'] if r['wheel'][0]==ax]
  zero=next(r for r in rs if r['rack_rad']==0)
  down=max(r['droop_contact_mm'] for r in rs)
  rows.append([l,name,fmt(zero['compression_contact_mm']),fmt(s['min_compression_mm']),
   fmt(s['min_margin_7mm_compression_mm']),fmt(down) if down>-220 else '至 −220 未接觸',s['part']])
table(['LOD','軸','直行接觸 mm','全轉向最小接觸 mm','擴張 7 mm 後接觸 mm','最限制伸展 mm','限制零件'],rows)
p('前輪滿轉向且大幅伸展時，輪胎內側會靠近底板 C_Undertray：far 在 −142.87 mm 接觸，擴張 7 mm 後為 −86.36 mm。完整資料見 data/dynamic_envelope.csv 和 data/sampled_states.csv。');p('')

section('## 6. 建議行程與漸進式緩衝塊（工程估計）')
rows=[]
for key,label in [
('geometric_compression_mm','幾何首次接觸 mm'),('expanded_7mm_compression_mm','胎徑及兩側各擴張 7 mm 後的接觸 mm'),
('bump_engage_mm','緩衝塊開始作用 mm'),('compression_hard_mm','建議壓縮硬限制 mm'),('droop_mm','建議伸展限制 mm'),
('static_wheel_load_N','單輪靜態載重 N'),('bump_force_at_hard_N','硬限制處緩衝塊附加力 N')]:
 rows.append([label,prop['F'][key],prop['R'][key]])
table(['項目','前軸','後軸'],rows)
p('曲線：u = clamp((c − engage)/(hard − engage), 0, 1)，F_bump = 2.25 × 單輪靜態載重 × u²。開始作用點為硬限制的一半。載重以 EU 1560 kg、前後 49/51 計算。2.25 倍力和 0.2 阻尼比沿用現有物理中隔離的 KAIRO／X5 緩衝塊實驗預設；7 mm 餘裕沿用 M2 測量報告。這些都是工程建議，需要負責物理的協作者接入並測試落地與側傾。');p('')
p('現有共用物理：track.js 舊物理車身 heave 限制 −105 至 +72 mm、齒條 ±0.48 rad；Start-00.bin 內剛體物理 setWheelMaxSuspensionTravel(..., .22)，齒條上限 0.52 rad。先前 M2 報告估計剛體從模型姿態起算最多可壓縮約 186.5 mm，實際值取決於各車懸吊頻率；i8 尚無車隊編號。因此目前遊戲物理仍會讓 i8 穿模。');p('')
p('後軸 28 mm 壓縮可能使落地和側傾偏硬。若需增加行程，下一階段可只調整內側輪拱折邊，固定可見的外側拱線後重新測量。即使消除 8 mm 下折，增加空間仍有限。不建議抬高外觀輪拱。');p('')

section('## 7. 建議行程內掃掠與機械件')
rows=[]
for l in ('near','mid','far'):
 for ax,ws in [('F',('FL','FR')),('R',('RL','RR'))]:
  rs=[r for r in ver['sweep'] if r['lod']==l and r['wheel'] in ws]
  q=min(rs,key=lambda r:r['min_clearance_mm'])
  rows.append([l,ax,sum(r['poses'] for r in rs),sum(r['collisions'] for r in rs),fmt(q['min_clearance_mm']),
   f"{q['wheel']}，{q['min_compression_mm']} mm，{q['min_steer_deg']:.2f}°",
   ', '.join(f'{v:.3f}' for v in q['min_location']['centroid_m'])])
table(['LOD','軸','姿態數','碰撞數','最小徑向間隙 mm','所在姿態','最近三角面中心 X,Y,Z m'],rows)
p('掃掠步距 1 mm，包含建議範圍兩端；另以連續區間確認各取樣轉向角的整個建議行程。間隙是輪胎軸向切片內的徑向差，不是完整三維歐氏距離。每個轉向角的首次接觸點前後 0.5 mm 也以獨立徑向測試核對。');p('')
rows=[]
for l in ('near','mid','far'):
 for scope,label in [('proposed','建議範圍'),('all','全部診斷姿態')]:
  m=ver['mechanical'][l][scope]
  rows.append([l,label,m['poses'],m['body_tyre'],m['body_rim'],m['body_disc'],m['body_caliper'],m['tyre_caliper'],m['rim_caliper'],m['disc_caliper']])
table(['LOD','範圍','姿態','胎／車身','輪圈／車身','碟盤／車身','卡鉗／車身','胎／卡鉗','輪圈／卡鉗','碟盤／卡鉗'],rows)
p('機械檢查使用 Blender BVH 實際網格；前輪齒條 −0.52、−0.26、0、0.26、0.52 rad，自轉 0°、45°、90°。數值為發生相交的姿態數。BVH 只檢查表面相交，不保證偵測到完全包覆的情況。');p('')
e=load(BASE/'source'/LODS['editable']);brake=[]
for w in ('FL','RL'):
 h=e['nodes']['SUSP_'+w]['position'];row=[w]
 for name in ('M_Caliper_','M_Disc_','L_Rim_'):
  v=np.concatenate([q['vertices'] for q in e['parts'] if q['name']==name+w])-h
  row.append(f'{v[:,0].min()*1000:.1f} 至 {v[:,0].max()*1000:.1f}')
 brake.append(row)
table(['輪','卡鉗相對輪心 X mm','碟盤相對輪心 X mm','輪圈相對輪心 X mm'],brake)
p('交接原本只檢查輪胎對卡鉗，因此未記錄碟盤對卡鉗。原始卡鉗是單一倒角方塊，直接跨入碟盤。下一階段應將卡鉗改成有碟盤槽的形狀或調整位置，並修正減面後輪圈與卡鉗的干涉，同時保留碟盤隨輪旋轉、卡鉗只隨懸吊和轉向移動的階層。原始模型沒有獨立羊角、避震器或控制臂，無法測試這些零件。');p('')

section('## 8. 圖片與重跑')
for s in [
'renders/i8_arch_envelopes.png：near／far 前後輪拱。',
'renders/i8_mid_arch_envelopes.png：mid 前後輪拱。',
'renders/i8_bump_stop.png：建議緩衝塊曲線。',
'renders/i8_baseline_side.png、i8_baseline_front34.png、i8_baseline_rear34.png：轉換後模型的 Workbench 基準圖。']:p('- '+s)
p('')
p('~~~bash\nbash candidates/bmw-i8-coupe/measure/accept_measure.sh\n~~~');p('')
p('需要 Python 3、NumPy、Pillow、C 編譯器和 Blender。預設輸出到 accept-out/，並與交付資料逐位元比對。tools/measure.py 每完成一個 LOD 就存檔，中斷後可用相同輸出目錄接續。');p('')
section('## 9. 限制與下一步')
p('- 未模擬輪胎變形、外傾角、前束，以及車身俯仰和側傾造成的非垂直相對位移。轉向角為離散取樣。')
p('- 下一步先修卡鉗、碟盤及輪圈干涉，整理 LOD 減面偏差，再決定是否調整後軸內折邊。之後匯出遊戲 .bin、碰撞外殼，並在隔離遊戲中測試；外觀細化放在機械件通過之後。')
p('- 目前外觀仍有交接檔所述問題：車頭和車尾偏方盒、鈑件及窗形簡化、後輪拱附近可見接縫、內裝簡化。')
p('- 交接檔將模型標為私人原創幾何原型，不代表取得 BMW 外觀的商業權利；本交件僅供候選分支審查。')
(BASE/'REPORT.md').write_text('\n'.join(out)+'\n')
print(BASE/'REPORT.md')
