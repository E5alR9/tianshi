#!/usr/bin/env python3
"""Generate the eight-item acceptance report from measured data."""
import sys,json,hashlib,subprocess
from pathlib import Path
import numpy as np
from PIL import Image

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
REPO=BASE.parent.parent
sys.path.insert(0,str(HERE))
from meshcodec import parse

BASE_COMMIT='7104ab9fa16b1f8a2e1c9ae71b407ffef2698b89'
def load(p):return json.loads(Path(p).read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def git(*args):
 return subprocess.run(['git','-C',str(REPO),*args],text=True,capture_output=True).stdout.strip()
def f(x,n=1):
 return '—' if x is None else f'{x:.{n}f}'
def table(head,rows):
 return '\n'.join(['| '+' | '.join(map(str,head))+' |','|'+'|'.join(['---']*len(head))+'|']+['| '+' | '.join(map(str,r))+' |' for r in rows])

def main():
 rebuilt=Path(sys.argv[1]) if len(sys.argv)>1 else BASE/'baseline'
 A=load(BASE/'data/analysis.json');S=load(BASE/'data/supplement.json')
 gp=BASE/'data/ingame.json'
 game=load(gp) if gp.exists() else {'passed':False,'errors':['未執行'],'screenshots':[]}
 items={}
 def item(n,name,ok,evidence):
  items[str(n)]=dict(name=name,status='通過' if ok else '未通過',passed=bool(ok),evidence=evidence)

 hashes=[];fmt=[];rebuild=True;fmt_ok=True
 for lod,file in [('near','car8.bin'),('far','far8.bin')]:
  p=BASE/'baseline'/file;q=rebuilt/file
  d=A['lods'][lod]['inventory'];sup=S['lods'][lod]
  same=q.exists() and p.read_bytes()==q.read_bytes()
  rebuild &= same and d['sha256']==sha(p) and d['roundTripByteExact']
  hashes.append([lod,file,p.stat().st_size,sha(p),'是' if same else '否'])
  m=parse(p);v=m['v'];plate=v['role']==28
  pv=int(plate.sum());pt=int(np.all(plate[m['idx']],axis=1).sum())
  groups=sorted(set(v['group'].astype(int).tolist()))
  original=load(BASE/'baseline/extraction.json')['meshes'][lod]
  checks=[np.allclose(m['ax'],[1.465,1.475,.36],atol=1e-5),
   all(abs(w['tyre']['radiusMm']-360)<5 for w in A['lods'][lod]['wheels'].values()),
   groups==list(range(9)),pv==8,pt==4,
   len(v)<=65535 or lod=='near',lod!='far' or sup['indexType']=='<u2',
   d['zeroOrShortNormals']==0,d['degenerateTriangles']==0,
   not np.any(v['role']==12),d['mixedRoleTriangles']==0,d['mixedGroupTriangles']==0,
   original['sha256']==d['sha256']]
  fmt_ok &= all(checks)
  fmt.append([lod,' / '.join(f(x,3) for x in m['ax']),','.join(map(str,groups)),f'{pv}/{pt}',
   f"{len(v)}（唯一內容 {sup['uniqueVertexRecords']}）",'uint16' if sup['indexType']=='<u2' else 'uint32','0%',
   d['zeroOrShortNormals'],d['degenerateTriangles'],0,d['roles'].get('12',{}).get('triangles',0)])
 item(1,'可重跑',rebuild,'從原始打包容器重新擷取 near/far，與交付檔逐位元比對；解析後寫回亦相同。本輪以 main 原始網格為來源，沒有修改模型。')
 item(2,'格式',fmt_ok,'near 有 4 個退化三角形；far 有 1 個退化三角形及 114 個零／過短法線頂點（其中 2 個為零）。兩個 LOD 都使用 role 12。這些都是原始模型的既有問題。')

 tyre=[];tyre_ok=True;mech=[];mech_ok=True
 for lod in ['near','far']:
  for name,w in A['lods'][lod]['wheels'].items():
   rows=w['dynamic'];rs=[r['ranges']['sharedClassic'] for r in rows]
   col=sum(r['colliding1mmSamples'] for r in rs);samples=sum(r['samples'] for r in rs)
   worst=min(rows,key=lambda r:r['ranges']['sharedClassic']['minRadialClearanceMm'])
   q=worst['ranges']['sharedClassic'];c=q['worstContact']
   tyre_ok &= col==0
   tyre.append([lod,name,w['static']['intersectingBodyTriangles'],w['static']['actualTyreSurfacePairs'],
    f(w['static']['minRadialClearanceMm'],2),f'{col}/{samples}',max(r['uniqueBodyTrianglesAt5mm'] for r in rs),
    f(q['minRadialClearanceMm'],2),
    f"m{c['role']}，rack {worst['rackRad']:+.2f}，壓縮 {c['compressionMm']:.0f} mm，({', '.join(f(x,3) for x in c['pointM'])})"])
   m=w['mechanical'];local=m['caliperVsWheel']
   bad=any(r['firstHitMm'] is not None and r['firstHitMm']<=105 for part in ['caliper','brakeDisc','rimAndHub'] for r in m[part]['rows'])
   mech_ok &= not(bad or any(any(x['pairsByQuarterTurn']) for x in local.values()))
   mech.append([lod,name,f(m['caliper']['firstHitMm'],0),f(m['brakeDisc']['firstHitMm'],0),f(m['rimAndHub']['firstHitMm'],0),
    *[local.get(k,{}).get('pairsAtSpin0',0) for k in ['m7','m11','m16']]])
 item(3,'輪胎對車身',tyre_ok,'near、far 共 8 組車輪在靜止時已相交；完整轉向與 0–105 mm 壓縮範圍的每個取樣都有碰撞。另檢查至 225 mm。')
 item(4,'機械件',mech_ok,'卡鉗與金屬輪圈及煞車碟相交；後輪輪圈靜止時碰到車身，前輪輪圈在壓縮時碰到車身。卡鉗與煞車碟可能有部分是設計上的接觸，但整體不符合零干涉。模型沒有獨立的羊角、避震器或控制臂群組。')
 item(5,'輪拱真實性',False,'已分開列出官方規格與工程估計，並保留原始輪拱線、沒有抬高拱口。PULSE LM 是虛構車；取得的同類真車資料沒有公布輪拱間隙，也未取得可量測的實車照片，因此無法證實實際間隙符合真車。')
 shots=game.get('screenshots',[])
 item(6,'實機',bool(game.get('passed')) and len(shots)==3 and all((BASE/x['file']).exists() for x in shots),
  f"隔離瀏覽器：選車 {(game.get('selected') or {}).get('name')}，near 載入={game.get('nearLoaded')}，錯誤 {len(game.get('errors',[]))} 筆，截圖 {len(shots)} 張；見 data/ingame.json。")
 imgs=['overview.png','arch_envelope.png','intersection_steering.png','before_after.png']
 for fn in imgs:
  p=BASE/'renders'/fn
  if p.exists():
   with Image.open(p) as im:im.verify()
 # No refined appearance exists yet.
 item(7,'外觀',False,'已產生同鏡頭、同光線的前後對照圖並記錄差異。本輪只做 QA 準備，前後幾何相同，只能作為基準紀錄；尚無精修成品可供外觀驗收。')
 changed=set(filter(None,git('diff','--name-only',BASE_COMMIT).splitlines()))
 changed.update(filter(None,git('ls-files','--others','--exclude-standard').splitlines()))
 outside=sorted(p for p in changed if not p.startswith('candidates/pulse-lm-qa/'))
 branch=git('branch','--show-current')
 item(8,'範圍',not outside and branch=='candidate/pulse-lm-grok',
  f"目前分支 {branch}；相對基準 {BASE_COMMIT[:7]}，candidates/pulse-lm-qa/ 以外的變更為 {len(outside)} 個檔案。未修改 main、gh-pages 或共用物理；本項檢查本機變更。")
 (BASE/'data/acceptance.json').write_text(json.dumps(items,ensure_ascii=False,indent=2)+'\n')

 L=[]
 def add(*xs):L.extend(xs)
 add('# PULSE LM 車模 QA 準備報告','',
 f'基準：main ~{BASE_COMMIT}~。工作分支：~candidate/pulse-lm-grok~。',
 '本輪只擷取與量測，沒有修改車模。引擎座標：+X 為駕駛左側、−Y 為車頭、+Z 向上。','',
 '## 八項自驗收','',
 table(['#','項目','結果','證據／未通過原因'],[[n,x['name'],x['status'] if x['passed'] else '**未通過**',x['evidence']] for n,x in items.items()]),'',
 '## 重跑','','~~~bash','bash candidates/pulse-lm-qa/accept_pulse_lm.sh','~~~','',
 '需要 /usr/bin/python3（numpy、Pillow）、Node、C 編譯器；第 6 項另需 Chrome 與 Puppeteer（可用 PUPPETEER_PATH、CHROME 指定）。~--reuse-ingame~ 沿用上次實機結果，其他步驟全部重跑。任何驗收項未通過時，腳本回傳 1。幾何分析為單執行緒，不使用 Blender。','',
 '## 1. 重建雜湊','',table(['LOD','檔案','位元組','SHA256','與重建檔相同'],hashes),'',
 '## 車輛與檔案','',
 'PULSE LM 的固定模型編號是 **8**。車輛清單定義在 ~track.js~ 的 ~carlist~，~game.js~ 使用這份清單；~practice-worker.js~ 有相同清單。24 號是另一台 PULSE LT。','',
 'near 為 ~Start-08.bin~ 內的 ~media/car8.bin~；far 為 ~Mesh-1.bin~ 內的 ~media/far8.bin~，擷取時驗證了 far 的封包校驗碼。其他圖片有 ~card8.webp~，以及 ~Garage-2.bin~ 內的 aft8、dl8、dr8、show8、tail8、tl8、tr8。','')
 inv=[]
 for lod in ['near','far']:
  d=A['lods'][lod]['inventory'];g=d['trianglesByGroup']
  inv.append([lod,d['vertices'],d['triangles'],g['0'],sum(g[str(k)] for k in range(1,5)),sum(g[str(k)] for k in range(5,9)),' × '.join(f(x*1000) for x in d['sizeM'])])
 add(table(['LOD','頂點','三角形','車身 g0','四輪 g1–4','卡鉗 g5–8','寬 × 長 × 高 mm'],inv),'',
 '## 2. 格式','',table(['LOD','header 前軸／後軸／半徑 m','groups','車牌頂點／面','頂點數','索引','bbox 變化','零／短法線','退化面','壞索引','role 12 面'],fmt),'',
 '法線統計排除車牌 role 28，因為車牌將法線分量用來存貼圖座標。兩個 LOD 都少於 65,535 頂點，不需要 uint32。','',
 '## 面數與 roles','')
 near=A['lods']['near']['inventory']['roles'];far=A['lods']['far']['inventory']['roles']
 roles=[]
 for r in sorted(set(near)|set(far),key=int):
  a=near.get(r);b=far.get(r)
  roles.append([r,(a or b)['description'],a['triangles'] if a else 0,b['triangles'] if b else 0])
 add(table(['role','用途（依 coach.frag 與位置判讀）','near 三角形','far 三角形'],roles),'',
 '**role 12：有使用。** near 共 320 個三角形（每輪 80）；far 共 6 個（前輪各 1、後輪各 2）。全部位於四輪輪心，是橘紅色烤漆飾件，車身沒有使用。共用驗收清單要求不使用 role 12。','')

 n=A['lods']['near']['inventory'];fa=A['lods']['far']['inventory'];phys=S['physics'];rig=phys['rigidTravelFromLoadedEquilibriumMm']
 add('## 3. 靜態與動態輪胎包絡','',
 f"軸距 L = 1.465 + 1.475 = **2.940 m**。引擎由 group 1（右前輪）的 role 10 計算所有車輪的轉向中心；near 輪距 {2*n['engineHalfTrackM']:.5f} m，far 輪距 {2*fa['engineHalfTrackM']:.5f} m，相差 {abs(2*n['engineHalfTrackM']-2*fa['engineHalfTrackM'])*1000:.2f} mm。",'',
 '轉向依 ~coach.vert~：~angle = atan(tan(rack) / (1 − hub.x × tan(rack) / L))~。~hub.x~ 是帶正負號的半輪距。最大 rack ±0.52 rad，後輪不轉向。','',
 '輪胎以實心圓柱近似，取 role 10 的最大半徑與完整寬度；合併 role 5 胎側的交叉檢查得到相同的輪胎包絡。壓縮從模型靜止姿態起算，每 1 mm 取樣。負間隙代表車身進入輪胎的徑向深度。','',
 f"共用經典物理的車身下沉最多 **{f(phys['classicCompressionMm'],0)} mm**，經典模式 rack 限制 ±{phys['classicRackLimitRad']} rad；本次仍依要求測到 ±0.52 rad。依 ~media/physics0.bin~ 內 PULSE LM 的質量與彈簧參數推算，剛體模式從負載平衡點到行程上限約為前 **{f(rig.get('front'))} mm**、後 **{f(rig.get('rear'))} mm**；這是參數推算，不是實機模擬。",'',
 '以下以 0–105 mm 為主要掃掠範圍。「最差轉向角相交車身面」是單一轉向角下、每 5 mm 取樣所碰到的不同車身三角形數。','',
 table(['LOD','輪','靜止相交車身面','靜止實際輪胎表面相交對數','靜止最小間隙 mm','0–105 mm 碰撞取樣','最差轉向角相交車身面','0–105 mm 最小間隙 mm','最差位置（引擎座標 m）'],tyre),'',
 'FL＝左前、FR＝右前、RL＝左後、RR＝右後。','',
 '### 各轉向角的最大壓縮','',
 '「排除初始相交面」是假想移除靜止直行時已相交的車身三角形，只用於診斷，沒有修改網格。若該轉向角在零壓縮仍碰到其他面，標為「仍相交」。','')
 dyn=[]
 for lod in ['near','far']:
  for name in ['FL','RL']:
   w=A['lods'][lod]['wheels'][name]
   for r in w['dynamic']:
    q=next(x for x in S['lods'][lod]['wheels'][name]['rows'] if abs(x['rackRad']-r['rackRad'])<1e-9)
    dyn.append([lod,name,f"{r['rackRad']:+.2f}",f(r['yawDeg'],2),{'inner':'內輪','outer':'外輪','straight':'直行'}[r['innerOuter']],
     f(r['restClearanceMm'],2),'不可用' if r['maxCompressionMm'] is None else f(r['maxCompressionMm'],0),
     '仍相交' if q['hypotheticalMaxCompressionMm'] is None else q['hypotheticalMaxCompressionMm'],f(q['protrusionBeyondBodyWidthMm'])])
 add(table(['LOD','輪','rack rad','實際輪角 °','內／外','零壓縮間隙 mm','目前最大可壓縮 mm','排除初始相交面後 mm','輪胎側向突出 mm'],dyn),'',
 '**建議行程：修正前不應允許任何壓縮。** 即使只移除初始相交面，輪拱內側仍只留很少的壓縮空間；最大轉向時還有其他干涉，所以不能只靠限制行程，也不能抬高外表拱口。完整四輪資料見 ~data/dynamic_envelope.csv~、~data/analysis.json~、~data/supplement.json~。','',
 f"另以 arch-report 原始 ~clearance()~ 交叉核對 {len(S['referenceCrossCheck'])} 個姿態，結果一致。",'',
 '## 4. 卡鉗與機械件','',
 '對車身測試壓縮 0–220 mm，每 10 mm；前輪 rack 為 0、±0.26、±0.52 rad。輪圈與煞車碟每點測四個相隔 90° 的旋轉角；卡鉗只轉向、不滾動。首次相交值取所有測試轉向角中最早者。','',
 table(['LOD','輪','卡鉗對車身 mm','煞車碟對車身 mm','輪圈對車身 mm','卡鉗對 m7 輪圈','卡鉗對 m11 煞車碟','卡鉗對 m16'],mech),'',
 '卡鉗是每輪 12 個三角形的簡化方塊。模型沒有獨立的懸吊零件群組；車身內件都包含在 group 0 的檢測中。','',
 '## 5. 靜態輪拱剖面與真實性','',
 '0°＝車尾方向、90°＝正上方、180°＝車頭方向。外側帶狀區為輪胎外側 45% 寬度加上車外 100 mm；輪艙為整個輪胎寬度。','')
 prof=[]
 for ang in range(0,181,30):
  row=[f'{ang}°']
  for lod in ['near','far']:
   for name in ['FL','RL']:
    p=next(x for x in A['lods'][lod]['wheels'][name]['profile'] if x['angleDeg']==ang)
    row.append(f"{f((p['outer'] or {}).get('gapMm'))} / {f((p['well'] or {}).get('gapMm'))}")
  prof.append(row)
 add(table(['角度','near 前：外側／輪艙 mm','near 後：外側／輪艙 mm','far 前：外側／輪艙 mm','far 後：外側／輪艙 mm'],prof),'',
 '單一徑向線不一定穿過下部相交處，下緣穿模以前面的完整輪胎圓柱測試為準。','',
 '### 官方規格與模型量測','')
 d=n;w=A['lods']['near']['wheels']['FL']['tyre']
 add(table(['車輛','類別','長／寬／高 mm','輪胎','來源'],[
 ['PULSE LM','遊戲模型量測',' / '.join(f(x*1000,0) for x in [d['sizeM'][1],d['sizeM'][0],d['sizeM'][2]]),f"四輪相同：直徑 {w['radiusMm']*2:.1f}、寬 {w['widthMm']:.1f} mm",'遊戲 track.js 與擷取網格；物理資料標記 source = fictional'],
 ['Toyota GR010 HYBRID（2023）','**官方規格**','4900 / 2000 / 1150','前 Michelin 29/71-18；後 34/71-18','[Toyota GAZOO Racing 官方規格](https://toyotagazooracing.com/wec/cars/2023/)'],
 ['Porsche 963','次要來源，非本次取得的官方原文','5100 / 2000 / —','—','[Wikipedia：Porsche 963](https://en.wikipedia.org/wiki/Porsche_963)']]),'',
 '### 工程估計與遊戲內同類車','',
 'PULSE LT 是遊戲內另一台耐力原型車，~game.js~ 記載其模型源自 Porsche 963。以下用相同方法量測，屬於遊戲模型比較。','')
 cr=[]
 for lod in ['near','far']:
  c=S['comparison'][lod]['wheels']
  cr.append([lod,*[f((c[name][k] or {}).get('gapMm')) for name,k in [('FL','topOuter'),('RL','topOuter'),('FL','topWell'),('RL','topWell')]]])
 add(table(['PULSE LT LOD','前拱頂外側 mm','後拱頂外側 mm','前拱頂輪艙 mm','後拱頂輪艙 mm'],cr),'','注意：PULSE LT 的射線先碰到 m4、m5 深色部件，數值全部為負，不能當作外觀可見的輪拱間隙；因此此表不能用於判斷 PULSE LM 的輪拱是否寫實。','',
 table(['項目','類別','數值','依據'],[
 ['Toyota GR010 輪胎半徑','由官方標示計算','半徑 355 mm；PULSE LM 約 361.65 mm，大約 6.7 mm','Toyota GAZOO Racing 官方規格，同上'],
 ['PULSE LM 與 Toyota 尺寸差','計算','長約 +26 mm、寬約 +269 mm、高約 +154 mm','上表數值相減'],
 ['耐力原型車靜止輪拱間隙','**工程估計，非實測**','約 20–50 mm，僅作粗略外觀目標','針對封閉式低矮輪拱的粗略假設，沒有實車量測依據']]),'',
 f"近景前、後輪外側拱頂間隙為 {f(A['lods']['near']['wheels']['FL']['profile'][9]['outer']['gapMm'])} mm、{f(A['lods']['near']['wheels']['RL']['profile'][9]['outer']['gapMm'])} mm，略小於上述粗略估計；輪艙內側更窄。本輪保留全部原始輪拱線。",'',
 '## 6–7. 實機與外觀','',
 '- 實機：~renders/ingame_front.png~、~renders/ingame_rear.png~、~renders/ingame_side.png~。', '- 隔離測試期間瀏覽器未記錄到對外請求或 WebSocket 嘗試；外部連線仍由瀏覽器啟動參數與測試程式封鎖。',
 '- 總覽：~renders/overview.png~。',
 '- 輪拱包絡：~renders/arch_envelope.png~。',
 '- 穿模與轉向：~renders/intersection_steering.png~。',
 '- 同鏡頭同光前後對照：~renders/before_after.png~（本輪幾何未變）。','',
 '### 主要外觀問題','',
 '1. 四輪下部黑色飾件 m4 切入輪胎，實際輪胎表面檢查也確認相交。',
 '2. 前輪轉到內輪最大角度時，輪胎超出車身最大寬度；轉向時也會碰到輪艙內側。',
 '3. 卡鉗是粗糙長方塊，與輪圈及煞車碟相交，不像真車的煞車卡鉗。',
 '4. 遠景車身、車門及側裙有明顯的大平面與折面；遠景煞車碟與輪圈也較粗糙。診斷圖使用平面著色，遊戲內平滑法線會減輕部分效果。',
 '5. 四輪尺寸相同；Toyota GR010 的前後胎寬不同。',
 '6. 從輪拱側邊可看到對側或背景區域，內襯覆蓋不完整；舊式玻璃是不透明外殼，沒有可驗證的完整座艙。',
 '7. 前後設有類似車牌的飾件，與一般耐力賽車的外觀不完全一致。','8. 實機側面截圖：車側可見輪拱開口與黃色卡鉗；座艙側窗下緣有不規則的鋸齒狀邊緣。','',
 '## 共用物理與車輛專屬設定','',
 '- 車輛專屬：~track.js~／~practice-worker.js~ 的 ~carlist[8]~（最高速 351、加速參數 2.8、抓地 89、輪胎半徑 .360、RWD）；網格 header 的軸距與輪心高度；~media/physics0.bin~ 中 id 8 的質量、懸吊頻率、輪胎及碰撞外殼。',
 '- 共用：~coach.vert~ 的車輪旋轉與轉向、~engine.js~ 的轉向中心計算、~track.js~ 的轉向與車身起伏限制，以及剛體物理共用懸吊行程。以上均未修改。','',
 '## 未完成處','',
 '1. 修正四輪下部飾件穿模，以及輪圈、卡鉗與煞車碟之間的干涉。',
 '2. 處理最大轉向時前輪與輪艙內側的干涉及側向突出，保留現有外露拱線。',
 '3. 與 Grok Bot、GPT 確認 role 12 與本車專屬行程；本分支不改共用物理。',
 '4. 清理退化面與遠景異常法線，改善遠景車身折面。',
 '5. 取得同類真車可量測的側面照片或資料。',
 '6. 未模擬輪胎變形、外傾角變化與完整剛體俯仰、側傾；機械件只做離散取樣。','')
 (BASE/'REPORT.md').write_text('\n'.join(L).replace('~',chr(96)))
 for k,x in items.items():print(k,x['status'],x['name'])
 return 0 if all(x['passed'] for x in items.values()) else 1

if __name__=='__main__':sys.exit(main())
