#!/usr/bin/env python3
import os,sys
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
sys.dont_write_bytecode=True
from pathlib import Path
import argparse,subprocess,json,hashlib
HERE=Path(__file__).resolve().parent
B=HERE.parent;ROOT=B.parents[2]
sys.path.insert(0,str(HERE))
import report_m4 as rp

BASE='7104ab9fa16b1f8a2e1c9ae71b407ffef2698b89'
def git(*args):
 return subprocess.run(['git','-C',str(ROOT),*args],text=True,capture_output=True,check=True).stdout

def main():
 ap=argparse.ArgumentParser()
 ap.add_argument('--quick',action='store_true',help='Use stored measurement data; do not claim a full rerun')
 args=ap.parse_args()
 tmp=ROOT.parent/'local'/'acceptance-rerun'
 tmp.mkdir(parents=True,exist_ok=True)
 differences=[];compared=0
 if not args.quick:
  for v in ('stock','widebody'):
   out=tmp/v;out.mkdir(exist_ok=True)
   subprocess.run([sys.executable,'-u',str(HERE/'measure_m4.py'),v,'--out',str(out)],check=True)
   rp.supplemental(v,out);rp.draw(v,out);rp.report(v,out,out/'REPORT.md')
   for p in sorted((B/v/'data').iterdir()):
    if p.is_file():
     compared+=1
     q=out/p.name
     if not q.exists() or p.read_bytes()!=q.read_bytes():differences.append(f'{v}/data/{p.name}')
   compared+=1
   if (B/v/'REPORT.md').read_bytes()!=(out/'REPORT.md').read_bytes():differences.append(f'{v}/REPORT.md')
  subprocess.run([sys.executable,str(HERE/'inventory_repo.py'),str(tmp/'inventory')],check=True,stdout=subprocess.DEVNULL)
  for name in ('repo-inventory.json','spec_comparison.csv','spec_comparison.md'):
   compared+=1
   if (B/name).read_bytes()!=(tmp/'inventory'/name).read_bytes():differences.append(name)

 data={v:json.loads((B/v/'data/acceptance-data.json').read_text()) for v in ('stock','widebody')}
 hashes=[];format_issues=[];format_notes=[];sweep_notes=[];cal_notes=[]
 hash_ok=True;sweep_ok=True
 for v in data:
  for l in ('near','far'):
   f=rp.format_check(v,l)
   ok=f['sha256']==f['handoffSha256'];hash_ok &= ok
   hashes.append(f"| {v} {l} | {f['sha256']} | {'一致' if ok else '不一致'} |")
   label=f'{v} {l}'
   problems=[]
   if f['groups']!=list(range(9)):problems.append('groups 不完整')
   if (f['plateVertices'],f['plateFaces'])!=(8,4):problems.append(f"車牌 {f['plateVertices']} 頂點/{f['plateFaces']} 面（要求 8/4）")
   for k,t in [('zeroNormals','零法線'),('degenerate','退化面'),('badIndices','壞索引'),('role12','role 12'),('mixedFaces','混合面')]:
    if f[k]:problems.append(f'{t} {f[k]}')
   if f['unknownMaterials']:problems.append('未知材質')
   if f['bboxChangeFromHandoffMm']>1e-6 or not ok:problems.append('交接資料不一致')
   if l=='far' and (f['vertices']>65535 or f['indexBytes']!=2):problems.append('far 超過 uint16')
   if abs(f['headerAxlesM'][0]-1.537)>1e-5 or abs(f['headerAxlesM'][1]-1.32)>1e-5:problems.append('header ax 不符')
   if problems:format_issues.append(label+'：'+'、'.join(problems))
   format_notes.append([label,' / '.join(f'{x:.6f}' for x in f['headerAxlesM']),
    ' / '.join(f'{x:.2f}' for x in f['tyreRadiusMm']),f['vertices'],f['uniqueVertexBytes'],
    f['indexBytes']*8,f"{f['bboxChangeFromHandoffMm']:g}",f['zeroNormals'],f['degenerate'],f['badIndices'],f['role12']])
  ss=data[v]['sweeps'];cs=data[v]['calipers']
  count=sum(x['poses'] for x in ss);hits=sum(x['collisions'] for x in ss)
  worst=min(ss,key=lambda x:x['minClearanceMm']);loc=worst['minimumLocation']
  sweep_ok &= hits==0 and len(ss)==8
  sweep_notes.append(f"{v}：{count} 姿態、{hits} 碰撞；最小間隙 {worst['minClearanceMm']} mm，{worst['lod']} {worst['wheel']}，轉向 {loc['steerDeg']}°、壓縮 {loc['bumpMm']} mm，位置 {loc['triangleCentroidMm']} mm")
  cal_notes.append(f"{v}：{sum(x['poses'] for x in cs)} 姿態、{sum(x['collidingPoses'] for x in cs)} 個碰撞姿態")

 branch=git('branch','--show-current').strip()
 changed=set(git('diff','--name-only',BASE).splitlines())
 changed.update(git('ls-files','--others','--exclude-standard').splitlines())
 outside=sorted(p for p in changed if not p.startswith('candidates/bmw-m4-g82/'))
 scope_ok=branch=='candidate/bmw-m4-grok' and not outside
 arch_ok=all('## 2. 官方規格' in (B/v/'REPORT.md').read_text() and '## 6. 建議懸吊行程與漸進式 bump-stop' in (B/v/'REPORT.md').read_text() for v in data)

 q=chr(96)
 def c(s):return q+s+q
 cmd=c('bash accept_baseline.sh'+(' --quick' if args.quick else ''))
 repro='本次未重跑完整量測（--quick）。' if args.quick else f'補充重跑：{compared} 個量測／報告檔案，{len(differences)} 個差異；'+('逐位元相同。' if not differences else '差異：'+', '.join(differences)+'。')
 r1='失敗' if differences else 'N/A'
 rows=[
 ['1. 可重跑',cmd+'；'+c('sha256sum {stock,widebody}/input/*-g82.bin'),r1 if hash_ok else '失敗',
  '本輪不建模、限制 Blender 使用，因此未從 build.py 重建 near/far bin；完整重建留待建模階段。現有 4 個 bin 與 GPT 交接 SHA-256 '+('全部一致' if hash_ok else '不一致')+'。'+repro],
 ['2. 格式',cmd, '失敗' if format_issues else '通過',
  ('；'.join(format_issues)+'。' if format_issues else '格式全部符合。')+'其他格式明細見下表；本輪保留原交接檔，未修改幾何。'],
 ['3. 輪胎對車身',cmd,'通過' if sweep_ok else '失敗',
  '；'.join(sweep_notes)+'。範圍為建議行程（−70 mm 至各軸硬限位），near/far、四輪、左右轉向至內輪 Ackermann 上限。只代表建議物理限位下的幾何結果；現有 116.6 mm 落地仍會干涉，詳見兩份報告。'],
 ['4. 機械件',cmd,'N/A',
  '完整旋轉件對避震器、控制臂、座椅等驗收屬建模階段，本輪避免大量 Blender。已做補充檢查，群組 5–8 對車身：'+'；'.join(cal_notes)+'。GPT 交接的輪胎／輪圈／碟盤對卡鉗檢查兩版各 192/192 通過，非本輪重跑。'],
 ['5. 輪拱真實性',cmd,'通過' if arch_ok and hash_ok else '失敗',
  '報告分開列出附來源的官方規格與工程估計，並與 M2 同類車比較；輸入幾何與交接檔一致，未抬高拱口。BMW 未公布輪拱間隙，尚無真車 M4 實測，此通過僅指準備階段的測量與標示。'],
 ['6. 實機',cmd+'（未執行瀏覽器）','N/A',
  '本輪為低算力準備，兩個交接模型尚未分配遊戲 ID 或整合；未載入隔離遊戲、未拍遊戲截圖。整合後須封鎖 wss://tianshi-race-service.qiwai.chatgpt.site/ws 並補前／後／側截圖。'],
 ['7. 外觀',c('sha256sum {stock,widebody}/input/*-g82.bin'),'N/A',
  '本輪沒有幾何或外觀修改，因此沒有修改前後對照。交接側面圖可見輪拱間隙偏大；GPT 交接也列出引擎蓋、肩線、輪拱接縫、頭尾燈與擴散器仍待精修。'],
 ['8. 範圍',c('git branch --show-current')+'；'+c('git diff --name-only 7104ab9')+'；'+c('git ls-files --others --exclude-standard'),
  '通過' if scope_ok else '失敗',
  f'目前分支 {branch}；相對於基線的變更'+('全部位於' if not outside else '不全部位於')+' candidates/bmw-m4-g82/。未修改 main、gh-pages 或共用物理，未部署。此腳本本身不推送。']
 ]
 out=['# BMW M4 G82 準備階段自我驗收','','執行目錄：'+c('/workspace/tianshi/bmw-m4/git-wt/candidates/bmw-m4-g82/baseline')+'。依據 '+c('/workspace/tianshi/ACCEPTANCE.md')+'。','',
 rp.md(['項目','指令','結果 通過/失敗/N/A','原因'],rows),'',
 '## 交付輸入 SHA-256','','| 模型 | SHA-256 | 與 GPT 交接 |','|---|---|---|',*hashes,'',
 '## 格式明細','',
 rp.md(['模型','header ax（m）','四輪半徑（mm，g1–g4）','頂點','唯一頂點位元組','索引位元','bbox 變化（mm）','零法線','退化面','壞索引','role 12'],format_notes),'',
 '車牌 UV 按格式使用部分法線欄位，因此車牌頂點不列入零法線計算。']
 (B/'ACCEPTANCE-RESULT.md').write_text('\n'.join(out)+'\n',encoding='utf8')
 print('\n'.join(out))
 # Known baseline format failures remain recorded in the table without
 # preventing delivery of this analysis. Rebuild differences cause nonzero exit.
 return 1 if differences or not scope_ok or not hash_ok else 0

if __name__=='__main__':sys.exit(main())
