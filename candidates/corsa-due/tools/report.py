#!/usr/bin/python3
import csv,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
D=ROOT/'data'
def js(n):return json.loads((D/n).read_text())
def rd(n):
 with open(D/(n+'.csv'),encoding='utf-8') as f:return list(csv.DictReader(f))
inv=js('inventory.json');fmt=js('format.json');rb=js('rebuild.json');sc=js('scope.json')
game=js('game_test.json') if (D/'game_test.json').exists() else {'passed':False}
st=rd('static_interference');dy=rd('dynamic_envelope');me=rd('mechanical');sp=rd('wheel_caliper')
pr=rd('static_profile');vi=rd('visible_arch');rg=rd('rigid_range');roles=rd('roles')
def table(head,rows):
 return '\n'.join(['| '+' | '.join(map(str,head))+' |','|'+'|'.join(['---']*len(head))+'|']+['| '+' | '.join(str(x) for x in r)+' |' for r in rows])
def get(rows,**kw):return [r for r in rows if all(str(r[k])==str(v) for k,v in kw.items())]
def one(rows,**kw):return get(rows,**kw)[0]
def code(s):return chr(96)+str(s)+chr(96)
L=['near','far']
op=[r for r in me if -72<=int(r['compression_mm'])<=105]
calhits=sum(int(r['caliper_body_pairs'])>0 for r in op)
whhits=sum(int(r['wheel_components_body_pairs_max'])>0 for r in op)
spin_t=sum(int(r['tyre_caliper_pairs']) for r in sp)
spin_w=sum(int(r['wheel_components_caliper_pairs'])>0 for r in sp)
total=sum(int(r['operating_poses']) for r in dy)
hits=sum(int(r['operating_collision_poses']) for r in dy)
rt=sum(int(r['poses']) for r in rg);rh=sum(int(r['collision_poses']) for r in rg)
rebuild_ok=all(a['identical'] for a in rb['assets'].values()) and rb['base_packages_identical'] is not False
format_ok=all(not fmt[l]['degenerate_by_part'] and not fmt[l]['zero_normals_by_role'] and not fmt[l]['bad_indices'] and not any(x['lod']==l and int(x['role'])==12 and 1<=int(x['group'])<=4 and (int(x['triangles'])>0 or int(x['vertices'])>0) for x in roles) and fmt[l]['plate_vertices']==8 and fmt[l]['plate_triangles']==4 and fmt[l]['groups']==list(range(9)) for l in L)
game_ok=bool(game.get('passed')) and len(game.get('screenshots',[]))==3 and all((ROOT/p).exists() for p in game['screenshots'])
worst=min(dy,key=lambda r:float(r['operating_min_clearance_mm']))
checks=[
(1,'可重跑',rebuild_ok,'從原始封包重新提取 near/far，交付檔逐位元相同；SHA256 見第 1 節。'),
(2,'格式',format_ok,'基準 near：100 個退化面、4 個零法線；far：0 個退化面、100 個零法線。依 14:01 更正，基準 role 12（near 696 面、far 168 面）使用位置正確，不再視為錯誤。標頭、groups 0–8、車牌及 uint16 索引符合要求；壞索引 0。修正後的 v1 另見第 10–11 節。'),
(3,'輪胎對車身',hits==0 and rh==0,f"經典模式 −72～+105 mm：{hits}/{total} 姿態干涉；推算剛體行程：{rh}/{rt} 姿態干涉。最深經典模式徑向值 {worst['operating_min_clearance_mm']} mm（{worst['lod']} {worst['wheel']}，{worst['min_part']}）。"),
(4,'機械件',calhits==0 and whhits==0 and spin_w==0 and spin_t==0,f"經典模式取樣：卡鉗↔車身 {calhits}/{len(op)} 姿態、旋轉輪件↔車身 {whhits}/{len(op)} 姿態干涉；旋轉輪件↔自身卡鉗 {spin_w}/{len(sp)} 取樣干涉。"),
(5,'輪拱真實性',False,'已分開官方規格與工程估計，輪拱線未改。near 拱頂間隙約 10.4–10.7 mm，小於同級跑車 20–50 mm 的工程粗估；虛構車，無真車官方間隙，故真實性未通過。'),
(6,'實機',game_ok,f"隔離本機車庫載入 CORSA DUE（24/26）；頁面／console 錯誤 {len(game.get('errors',[]))} 筆；前、後、側截圖 {len(game.get('screenshots',[]))} 張，外部網路已封鎖。"),
(7,'外觀',(ROOT/'renders/before_after.png').exists(),'已附同鏡頭、同光的前後對照圖；本輪只有 QA，前後相同。寫實度不足之處見第 8 節。'),
(8,'範圍',bool(sc['passed']),'所有變更僅在 candidates/corsa-due/，分支 candidate/corsa-due-grok；未改 CORSA SP、main、gh-pages 或共用物理。')]
records=[dict(item=i,name=n,result='通過' if ok else '未通過',evidence=e) for i,n,ok,e in checks]
(D/'acceptance.json').write_text(json.dumps(records,ensure_ascii=False,indent=2)+'\n')
out=[]
def add(s=''):out.append(s)
add('# CORSA DUE 現況 QA 報告\n')
add('本輪只測量現有遊戲車模，未修改車身、輪拱或物理。基準為 main '+code(rb['base'])+'。未通過項目均為基準模型的現存問題。\n')
add('## 自驗收 8 項\n')
add(table(['#','項目','結果','證據'],[(r['item'],r['name'],r['result'] if r['result']=='通過' else '**'+r['result']+'**',r['evidence']) for r in records])+'\n')
add('## 1. 來源與重跑\n')
add('CORSA DUE 是虛構的雙峰敞篷跑車（RWD、瓷釉藍）。track.js 的持久車輛 ID 為 **23**（第 24 台）；engine.js:1325–1326 依此 ID 載入 near/far，game.js 的車輛選擇使用同一份 carlist，實機選單顯示 24 / 26。\n')
add('**遠景實際位於 Mesh-4.bin，而非交接時所寫的 Mesh-1.bin。** 依 packages.js manifest，Mesh-1.bin 存放 far5–far9。\n')
add(table(['資產','封包','偏移','交付與重建 SHA256','逐位元相同'],[(k,a['pack'],a['offset'],code(a['sha256_delivered']),'是' if a['identical'] else '否') for k,a in rb['assets'].items()])+'\n')
add('near 在封包內未壓縮；far 解壓時驗證了封包 checksum。重建時也核對來源封包與基準 main 一致。\n')
fence=chr(96)*3
add(fence+'bash\nbash candidates/corsa-due/accept_corsa_due.sh\nbash candidates/corsa-due/accept_corsa_due.sh --game --strict\n'+fence+'\n')
add('需要 Python 3、NumPy、Pillow、Node.js、C 編譯器；遊戲測試另需 Chrome 和 puppeteer-core。可用 PYTHON、PUPPETEER_PATH、CHROME_PATH 指定路徑。單執行緒執行，不使用 Blender。未加 --game 時沿用已保存的遊戲測試結果。預設只在執行或重建失敗時返回錯誤；--strict 會在任一驗收項未通過時返回 2。\n')
add('其他相關資產：card23.webp；Garage-5.bin 內的 aft23、dl23、dr23、tl23、tr23、show23、tail23 及 tint 圖片；Start-03.bin 內的 finish/23.webp 與 grid/23 預覽。盤點時 GitHub 沒有開啟或關閉的 issue／PR。\n')
add('## 2. 面數、格式與 role\n')
add('座標：+X＝駕駛者左側，−Y＝前方，+Z＝上方。依實際座標，1＝前右 FR、2＝前左 FL、3＝後右 RR、4＝後左 RL；5–8 為對應卡鉗。\n')
add(table(['項目','near','far'],[
['頂點數',*[f"{inv[l]['vertices']:,}" for l in L]],
['唯一位置／唯一完整頂點記錄',*[f"{fmt[l]['unique_positions']:,}／{fmt[l]['unique_records']:,}" for l in L]],
['三角形總數',*[f"{inv[l]['triangles']:,}" for l in L]],
['車身／輪組／卡鉗三角形',*[f"{inv[l]['body_triangles']:,}／{inv[l]['wheel_triangles']:,}／{inv[l]['caliper_triangles']:,}" for l in L]],
['索引格式','uint16','uint16'],
['header ax（m）','1.300、1.290、0.348','1.300、1.290、0.348'],
['外包尺寸 X×Y×Z（mm）',*[' × '.join(f'{x*1000:.1f}' for x in inv[l]['size_m']) for l in L]],
['車牌 role 28',*[f"{fmt[l]['plate_vertices']} 頂點／{fmt[l]['plate_triangles']} 面" for l in L]],
['壞索引／退化面／零法線',*[f"{fmt[l]['bad_indices']}／{inv[l]['degenerate_triangles']}／{inv[l]['zero_normal_vertices']}" for l in L]],
['role 12 頂點／三角形',*[f"{inv[l]['role12_vertices']}／{inv[l]['role12_triangles']}" for l in L]]])+'\n')
add('兩級都未超過 uint16 上限，不需要 fallback。交付檔相對 main 的 bbox 變化為 0；far 相對 near 僅最高點低 6 mm。所有 group 均在 0–8。\n')
add('**role 12 有使用，且在正式版 6f4e82f 中是正常的固定橘紅金屬漆／清漆。** role 是頂點 offset 9，group 是 offset 10。coach.frag:147 將 role 12 定義為橘紅色烤漆：\n')
add(table(['LOD','座艙內 g0 三角形','卡鉗 g5–8 三角形'],[(l,sum(int(r['triangles']) for r in roles if r['lod']==l and r['role']=='12' and r['group']=='0'),sum(int(r['triangles']) for r in roles if r['lod']==l and r['role']=='12' and r['group']!='0')) for l in L])+'\n')
add('卡鉗與原始紅色安全帶都保留 role 12；先前更換材質的建議已撤回，見第 9.2、11 節。完整資料：data/roles.csv、data/format.json。\n')
add('## 3. 靜止穿模\n')
add('輪胎以各輪 role 10 的範圍建立實心圓柱，沿用 arch-report 的方法。徑向間隙只計算輪胎軸向範圍內的車身；負值是從輪心量得的穿入深度，不等於排除碰撞所需的最短位移。另做原始三角形相交檢查，相交對數不等於缺陷面積。\n')
add(table(['LOD','輪','輪胎↔車身相交對','相交部位','圓柱最小徑向間隙 mm','旋轉輪件↔車身','卡鉗↔車身'],[
(r['lod'],r['wheel'],r['actual_intersecting_pairs'],r['actual_parts'].replace('g0/','').replace('"',''),r['cylinder_min_clearance_mm'],
one(st,lod=r['lod'],wheel=r['wheel'],assembly='輪圈及旋轉煞車件')['actual_intersecting_pairs'],
one(st,lod=r['lod'],wheel=r['wheel'],assembly='卡鉗')['actual_intersecting_pairs'])
for r in st if r['assembly']=='輪胎'])+'\n')
add('near 前左輪最深的相交面是車輪前後下方的 r5 深色內襯（例如三角形 68882、68883，約 x=0.77、y=−1.395、z=0.293 m）；後輪也有類似 r5 面，另有 r4 飾件。實際三角形檢查也確認這些面與輪胎相交。近景前輪拱頂另有約 0.2–2.4 mm 的輕微徑向穿入。直行靜止時，兩級四輪的卡鉗都未與車身相交。明細：data/static_interference.csv。\n')
add('## 4. 靜態輪拱剖面與同級車對照\n')
add('剖面取輪胎外側面往內 15 mm 的截面，從輪心放射；0° 朝車尾、90° 朝上、180° 朝車頭。另由側視投影量測外側油漆邊緣。\n')
rows=[]
for l in L:
 for w in ['FL','FR','RL','RR']:
  a=one(pr,lod=l,wheel=w,angle_deg='90');v=one(vi,lod=l,wheel=w,angle_deg='90')
  rows.append((l,w,a['body_gap_mm'],a['paint_gap_mm'],v['visible_paint_gap_from_tyre_radius_mm'],v['paint_height_above_ground_mm']))
add(table(['LOD','輪','拱頂車身間隙 mm','拱頂油漆間隙 mm','側視油漆間隙 mm','拱頂離地約 mm'],rows)+'\n')
fl=inv['near']['wheels']
add(table(['數據類別','內容','來源'],[
['官方：Ferrari 296 GTS（同級敞篷跑車）','長×寬×高 4565×1958×1191 mm；軸距 2600 mm；前／後輪距 1665／1632 mm；前胎 245/35 ZR20、後胎 305/35 ZR20','[Ferrari 官方技術資料](https://www.ferrari.com/en-EN/corporate/articles/296-gts-defining-the-concept-of-driving-thrills-including-top-down)'],
['由官方規格計算','Ferrari 前／後胎外徑 679.5／721.5 mm','輪圈直徑＋2×胎寬×扁平比'],
['遊戲設定／模型量測',f"CORSA DUE 軸距 2590 mm；模型前／後輪距 {2*fl['2']['tyre_center_x_m']*1000:.1f}／{2*fl['4']['tyre_center_x_m']*1000:.1f} mm；輪胎最大半徑約 349.6 mm（header 名目半徑 348 mm）；胎寬約 272.5 mm",'mesh/car23.bin'],
['工程估計','同級低底盤跑車輪拱間隙粗估 20–50 mm，沒有實車量測','data/references.csv'],
['工程估計（不同級車）','BMW M2 G87 車主目測約三根手指，換算 50–60 mm；既有 M2 忠實模型前 93／後 80 mm','既有 arch-report，引用 Bimmerpost 車主討論']])+'\n')
add('沒有 CORSA DUE 的真車；引用的官方資料也未公布輪拱間隙或懸吊行程。本車拱頂已非常貼胎，後續應保留現有輪拱線、不抬高拱口，改修內襯，並協調視覺懸吊限制。完整角度資料：data/static_profile.csv、data/visible_arch.csv。\n')
add('引擎由前輪推得所有車輪共用的轉向軸 |x|=0.90265 m；後輪胎中心比這個軸再往外約 20 mm。後輪不轉向，因此直行時不影響後輪位置。\n')
add('## 5. 動態輪拱包絡與各轉向角最大壓縮\n')
add('依 coach.vert：angle = atan(tan(rack) / (1 − hub.x × tan(rack) / 軸距))。rack 上限 **0.52 rad（29.79°）**，換算**內輪 35.58°、外輪 25.52°**；後輪不轉向。far 使用 near 提供的共用輪軸，與 engine.js:1632 一致。\n')
add('壓縮從模型靜止姿態起算，以 1 mm 步距掃描至 +225 mm。四輪靜止時已穿模，因此從靜止起的**無碰撞最大壓縮全部為 0 mm**。下表每格為「實際輪角／最大壓縮 mm／取樣輪胎相交對峰值／全程最小徑向間隙 mm」。\n')
rows=[]
for r in get(dy,lod='near',wheel='FL'):
 rack=r['rack_rad'];cells=[rack]
 for l,w in [('near','FL'),('near','FR'),('far','FL'),('far','FR')]:
  q=one(dy,lod=l,wheel=w,rack_rad=rack)
  cells.append(f"{float(q['wheel_angle_deg']):.2f}°／{q['max_compression_mm']}／{q['operating_peak_pairs_tire']}／{float(q['operating_min_clearance_mm']):.1f}")
 rows.append(cells)
cells=['後輪不轉向（依欄：RL、RR、RL、RR）']
for l,w in [('near','RL'),('near','RR'),('far','RL'),('far','RR')]:
 q=one(dy,lod=l,wheel=w)
 cells.append(f"0°／{q['max_compression_mm']}／{q['operating_peak_pairs_tire']}／{float(q['operating_min_clearance_mm']):.1f}")
rows.append(cells)
add(table(['rack (rad)','near FL','near FR','far FL','far FR'],rows)+'\n')
add('經典模式依 track.js:341 的 heave −105～+72 mm，換算相對壓縮 **−72～+105 mm**。遊戲預設開啟真實物理（game.js:38、995）；從 media/physics0.bin 的本車參數推算，剛體模式前輪約 **−51～+170 mm**、後輪約 **−55～+166 mm**，另以約 5 mm 步距掃掠，存於 data/rigid_range.csv。兩者均近似為垂直位移加轉向，未模擬完整剛體運動。\n')
add('各轉向角的輪胎 XYZ 包絡及最小間隙位置：data/dynamic_envelope.csv；實際三角形取樣：data/dynamic_samples.csv。\n')
add('僅供診斷：直行時若只檢查 role 1 油漆車身，接觸前可壓縮 '+ '、'.join(f"{r['lod']} {r['wheel']} {r['diagnostic_paint_only_mm']} mm" for r in dy if float(r['rack_rad'])==0 and r['wheel'] in ('FL','RL'))+'。這些診斷值不代表整體通過。\n')
add('## 6. 卡鉗與機械件\n')
rows=[]
for l in L:
 for w in ['FL','FR','RL','RR']:
  a=get(op,lod=l,wheel=w);b=get(sp,lod=l,wheel=w)
  rack=.52 if w=='FL' else -.52 if w=='FR' else 0
  steer=next(r for r in a if float(r['rack_rad'])==rack and r['compression_mm']=='0')
  rows.append((l,w,f"{sum(int(r['caliper_body_pairs'])>0 for r in a)}/{len(a)}",max(int(r['caliper_body_pairs']) for r in a),steer['caliper_body_pairs'],
   f"{sum(int(r['wheel_components_body_pairs_max'])>0 for r in a)}/{len(a)}",
   f"{min(int(r['wheel_components_caliper_pairs']) for r in b)}–{max(int(r['wheel_components_caliper_pairs']) for r in b)}"))
add(table(['LOD','輪','卡鉗↔車身干涉姿態','卡鉗最大相交對','最大內轉、0 mm 的卡鉗相交對','旋轉輪件↔車身干涉姿態','旋轉輪件↔自身卡鉗相交對'],rows)+'\n')
add('機械檢查使用實際三角形，壓縮取樣間隔約 15 mm 並包含兩端；旋轉輪件在 0 和 105 mm 另測 60°、120° 自轉。卡鉗隨車輪上下移動及轉向，但不自轉。自身卡鉗另以每 30° 檢查 0–150°：輪胎對自身卡鉗全部為 0。near 前左輪對自身卡鉗的 207 對中，輪件 role 7 有 186 對、role 3 有 17 對、role 6 有 4 對。部分重疊可能是煞車盤與卡鉗的建模接合，但二進位檔沒有零件名稱，無法逐一確認。模型也沒有獨立命名的羊角、避震器或控制臂，因此將整個 g0 視為固定車身及內裝。資料：data/mechanical.csv、data/wheel_caliper.csv。\n')
add('## 7. 實機測試\n')
add('由本機 127.0.0.1 提供目前 repo，使用獨立無頭 Chrome，封鎖所有非本機 HTTP 與 WebSocket，包括 wss://tianshi-race-service.qiwai.chatgpt.site/ws。解析度 1024×640、預設畫質。Start-23.bin 與 Mesh-4.bin 均回傳 200，近遠頂點數與提取檔一致。記錄：data/game_test.json。\n')
add('![遊戲內車頭](renders/ingame_front.png)\n\n![遊戲內車尾](renders/ingame_rear.png)\n\n![遊戲內側面](renders/ingame_side.png)\n')
add('## 8. 外觀問題\n')
add('- 四個輪拱非常貼胎；壓縮或轉向時，輪胎進入輪拱及車身。\n- 遠景輪拱、輪圈和車身曲面有明顯多邊形折角，遠景輪圈細節大幅減少。\n- 遊戲正面截圖中，引擎蓋通風口附近有破碎的黑色及白色條紋；側面截圖的前擋與座艙附近也有不規則色塊。診斷見第 9.3 節：通風件在低視角互相遮擋、黑色飾條與前擋邊緣有材質相交，玻璃中央灰色色塊較符合環境反光。\n- 離線預覽使用簡化平面著色，不代表遊戲材質。輪拱特寫中的洋紅色標示直行靜止時與輪胎相交的車身面。\n- 車身接縫、內裝、輪胎胎面仍未達到真車照片的寫實程度。\n')
add('![近遠景](renders/overview.png)\n\n![近景車尾與車頭](renders/rear_front.png)\n\n![輪拱](renders/wheel_arches.png)\n\n![同鏡頭修改前後](renders/before_after.png)\n')
add((ROOT/'tools/followup.md').read_text(encoding='utf-8').strip()+'\n')
add('## 協調依據\n')
add('- [分工：CORSA DUE 交由 Grok 精修，CORSA SP 不碰](https://ae-kdr4375.slack.com/archives/C0CS0TH6PGW/p1798588993136449)\n- [天駛主討論串：獨立候選分支、保留輪組及車牌](https://ae-kdr4375.slack.com/archives/C0CS0TH6PGW/p1798588677327289)\n- [最新進度：role 12 清理、+X 為駕駛者左側、保留拱頂](https://ae-kdr4375.slack.com/archives/C0CS0TH6PGW/p1798608663950099?thread_ts=1798588677.327289)\n')
add('## 未完成處與建議順序\n')
add('1. 優先修正兩級 LOD 的輪拱內襯及下緣，消除四輪靜止穿模，保留原有外側輪拱線。\n2. 修正內轉時卡鉗與內襯的干涉，檢查輪圈、煞車盤與卡鉗的接合。\n3. v1 已清理近景退化面與兩級零法線，並保留原設計的 role 12 卡鉗和安全帶；實機卡鉗檢查見第 11 節。\n4. 與負責引擎的人員協調所需視覺懸吊行程，不以抬高拱口換取通過。\n5. 依第 9.3 節修正引擎蓋通風口、縱向飾條及前擋交界，改善遠景輪拱和輪圈。\n6. 未測試比賽中的動態畫面、自訂輪圈、損傷變形或完整剛體運動；也沒有同級真車的輪拱間隙實測。\n7. 已產生輕量修正 v1，尚未進行大型建模；未打包或發布任何遊戲資產。\n8. 先前新增共用卡鉗材質的提案已撤回，不新增全域或共用材質。\n9. 開始建模前，關閉反光驗證前擋中央色塊的成因。\n10. 修正版 v1（第 10–11 節）只完成車庫卡鉗檢查，尚未執行完整 8 項驗收；現有驗收腳本仍以基準檔為對象。引擎蓋縱向飾條、前擋與車身相交、輪拱內襯、卡鉗及輪組干涉均留待建模階段，輪拱線保持不動。幾何問題修正並通過完整驗收前，不發布此版本。')
(ROOT/'REPORT.md').write_text('\n'.join(out)+'\n',encoding='utf-8')
if '--strict' in sys.argv and any(not c[2] for c in checks):sys.exit(2)
