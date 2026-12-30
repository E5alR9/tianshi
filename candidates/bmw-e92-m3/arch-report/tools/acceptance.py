#!/usr/bin/env python3
"""Run eight pre-delivery checks for the measurement-only E92 candidate."""
import argparse, collections, csv, json, math, re, subprocess, sys, tempfile, zipfile
from pathlib import Path
import numpy as np
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from measure_e92 import *

def run(args, check=True):
 p=subprocess.run(args,cwd=REPO,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
 if check and p.returncode: raise RuntimeError(p.stdout)
 return p

def git(*args):
 return run(["git",*args]).stdout.strip()

def main():
 ap=argparse.ArgumentParser()
 ap.add_argument("--input",type=Path,default=REPO/"BMW-E92-original-Grok-handoff.zip")
 a=ap.parse_args()
 results=[]
 def add(i,title,cmd,passed,summary):
  results.append(dict(item=i,title=title,command=cmd,passed=bool(passed),summary=summary))
  print(f"[{i}] {'PASS' if passed else 'FAIL'} {title}",flush=True)

 with tempfile.TemporaryDirectory(prefix="e92-accept-") as td:
  tmp=Path(td)
  manifest=json.loads((ROOT/"input-manifest.json").read_text())
  if a.input.is_file():
   P=tmp/"input";P.mkdir()
   with zipfile.ZipFile(a.input) as z:
    bad=z.testzip()
    if bad:raise RuntimeError("ZIP CRC error: "+bad)
    for name in manifest["sha256"]:(P/name).write_bytes(z.read(name))
  else:P=a.input
  for name,h in manifest["sha256"].items():
   if sha(P/name)!=h:raise RuntimeError("Checksum mismatch: "+name)

  out=tmp/"repeat"
  run([sys.executable,str(ROOT/"tools/measure_e92.py"),"--input",str(a.input),"--data",str(out)])
  files=sorted(p.name for p in out.iterdir() if p.is_file())
  diffs=[f for f in files if sha(out/f)!=sha(ROOT/"data"/f)]
  hashes={l:sha(P/(l+".bin")) for l in ("near","far")}
  add(1,"可重跑","bash accept_e92.sh（acceptance.py 第 1 項）",False,
   f"重跑測量 {len(files)} 個資料檔，差異 {len(diffs)} 個。輸入 near SHA256 {hashes['near']}；far SHA256 {hashes['far']}。"
   "本輪只有測量報告，沒有交付新模型；依低負載要求，未使用 Blender 從可編輯來源重建 near/far，因此未完成從來源重建並逐位元比對的要求。")

  fmt={};format_ok=True;models={}
  for lod in ("near","far"):
   M,I,G,N=load(P,lod);models[lod]=(M,I,G,N)
   raw=np.frombuffer((P/(lod+".bin")).read_bytes(),dtype=np.uint8,count=len(M["p"])*12,offset=20).reshape(-1,12)
   T=M["p"][I];norm=raw[:,6:9].copy().view(np.int8)
   deg=np.linalg.norm(np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]),axis=1)==0
   plates=[]
   for o in json.loads((P/(lod+"-components.json")).read_text()):
    if "plate" in o["name"]:
     z=o["firstIndex"]//3;e=z+o["indexCount"]//3
     plates.append(dict(name=o["name"],role=o["role"],vertices=int(len(np.unique(I[z:e]))),triangles=e-z))
   qa=json.loads((P/"qa.json").read_text())[lod]
   bounds=np.array([M["p"].min(0),M["p"].max(0)])
   f=dict(header_front_rear_radius=[round(float(x),6) for x in M["ax"]],
    vertices=len(M["p"]),unique_vertices=int(len(np.unique(raw,axis=0))),triangles=len(I),
    groups=sorted(set(M["g"].tolist())),role12=int((M["m"]==12).sum()),role28=int((M["m"]==28).sum()),
    plates=plates,zero_normals=int((~np.any(norm,axis=1)).sum()),degenerate_triangles=int(deg.sum()),
    degenerate_components=dict(collections.Counter(base_name(n) for n in N[deg])),
    bad_indices=int(((I<0)|(I>=len(M["p"]))).sum()),
    bounding_box_change_mm=round(float(np.max(np.abs(bounds-np.array(qa["packedBounds"]))))*1000,4))
   fmt[lod]=f
   format_ok &= (f["groups"]==list(range(9)) and f["role12"]==0 and f["unique_vertices"]<=65535
    and f["zero_normals"]==0 and f["degenerate_triangles"]==0 and f["bad_indices"]==0
    and len(plates)==2 and all(p["role"]==28 and p["vertices"]==8 and p["triangles"]==4 for p in plates))
  desc=[]
  for lod,f in fmt.items():
   desc.append(f"{lod}：header={f['header_front_rear_radius']}；{f['vertices']} 頂點、唯一完整頂點 {f['unique_vertices']}（uint16）；"
    f"groups={f['groups']}；role 12={f['role12']}；零法線={f['zero_normals']}；壞索引={f['bad_indices']}；"
    f"退化面={f['degenerate_triangles']}；相對交接模型 bbox 變化={f['bounding_box_change_mm']} mm。")
  desc.append("兩個 LOD 的前後車牌皆為 role 25，各 96 頂點、188 三角形，不符合 role 28、8 頂點／4 面。")
  add(2,"格式","bash accept_e92.sh（acceptance.py 第 2 項；詳見 data/acceptance.json）",format_ok," ".join(desc))

  S=json.loads((ROOT/"data/summary.json").read_text())
  with (ROOT/"data/suspension_recommendation.csv").open() as f:
   rec={r["axle"]:r for r in csv.DictReader(f)}
  tyre_rows=[];mech_rows=[]
  sw=Sweep(tmp)
  for lod in ("near","far"):
   M,I,G,N=models[lod];tris=M["p"][I]
   BT=np.ascontiguousarray(tris[G==0]);BN=N[G==0]
   for key,w in S["wheels"].items():
    if w["lod"]!=lod:continue
    g=w["group"];front=g<=2
    c=np.array(w["center_m"]);R0=w["tyre_radius_m"]
    tv=tris[(G==g)&(M["m"][I[:,0]]==10)].reshape(-1,3)
    q=tyre_cyl(tv,c[1],c[2]);q.update(hy=c[1],hz=c[2])
    rr=rec["front" if front else "rear"]
    low=int(rr["recommended_droop_mm"]);high=int(rr["recommended_compression_mm"])
    bs=np.unique(np.r_[np.arange(low,high+1,5),0,high]).astype(float)/1000
    angles=steer_cases(q)[0] if front else [0.]
    wheel=tris[G==g];cal=tris[G==g+4];wv=wheel.reshape(-1,3)
    rcyl=max(R0,float(np.hypot(wv[:,1]-c[1],wv[:,2]-c[2]).max()))
    hw=max(q["halfw"],float(np.abs(wv[:,0]-c[0]).max()))
    reach=math.hypot(rcyl,hw)+.26
    lo,hi=BT.min(1),BT.max(1)
    sel=((hi[:,0]>=c[0]-reach)&(lo[:,0]<=c[0]+reach)&(hi[:,1]>=c[1]-reach)&(lo[:,1]<=c[1]+reach)&
         (hi[:,2]>=c[2]+bs[0]-reach)&(lo[:,2]<=c[2]+bs[-1]+reach))
    B=np.ascontiguousarray(BT[sel]);BNn=BN[sel]
    poses=hits=mposes=mhits=0;minimum=1e9;where=None;mc=collections.Counter()
    for angle in angles:
     yaw=math.radians(angle)
     cl,ix=sw(B,q,yaw,bs,R=max(R0, next(
       float(r["tread_max_radius_mm"])/1000 for r in csv.DictReader((ROOT/"data/static_envelope.csv").open())
       if r["lod"]==lod and r["wheel"]==w["wheel"])))
     poses+=len(bs);hits+=int((cl<=0).sum())
     k=int(np.argmin(cl))
     if cl[k]<minimum:
      minimum=float(cl[k]);idx=int(ix[k])
      where=dict(steer_deg=round(angle,3),compression_mm=round(float(bs[k])*1000,2),
       component=str(BNn[idx]) if idx>=0 else None,
       triangle_center_mm=[round(float(x)*1000,2) for x in B[idx].mean(0)] if idx>=0 else None)
     env,_=sw(B,q,yaw,bs,hw=hw,R=rcyl)
     for j,bv in enumerate(bs):
      mposes+=1
      if env[j]<=0:
       count,ids=intersections(transform(wheel,c,yaw=yaw,bump=float(bv)),B,True)
       if count:
        mhits+=1
        for name in set(str(BNn[t]) for t in ids):mc[name]+=1
    spins=[]
    for spin in (0,45,90):
     count,ids=intersections(cal,transform(wheel,c,spin=math.radians(spin)),True)
     wn=collections.Counter(base_name(N[G==g][t]) for t in ids)
     spins.append(dict(spin_deg=spin,pairs=count,components=dict(wn)))
    tyre_rows.append(dict(lod=lod,wheel=w["wheel"],range_mm=[low,high],conditional=not front,
      poses=poses,collision_poses=hits,min_clearance_mm=round(minimum*1000,2),worst=where))
    mech_rows.append(dict(lod=lod,wheel=w["wheel"],body_poses=mposes,body_collision_poses=mhits,
      body_components=dict(mc),caliper_spins=spins))
   print("acceptance sweep",lod,"done",flush=True)

  lines=[]
  for r in tyre_rows:
   w=r["worst"]
   lines.append(f"{r['lod']} {r['wheel']}：{r['collision_poses']}/{r['poses']} 碰撞；最小 {r['min_clearance_mm']} mm，"
    f"{w['component']}，轉向 {w['steer_deg']}°、壓縮 {w['compression_mm']} mm，位置 {w['triangle_center_mm']} mm。")
  add(3,"輪胎對車身","bash accept_e92.sh（acceptance.py 第 3 項）",not any(r["collision_poses"] for r in tyre_rows),
   "含胎面紋。前輪 −70～45 mm；後輪使用條件式 −70～61 mm（目前後輪實際無可用行程）。垂直每 5 mm 並含端點；前輪每 5° 及內外極限。"+" ".join(lines))

  lines=[];mech_fail=False
  for r in mech_rows:
   bad_self=any(any(n!="ventilated brake rotor" and count>0 for n,count in s["components"].items()) for s in r["caliper_spins"])
   mech_fail |= bool(r["body_collision_poses"]) or bad_self
   pairs="、".join(f"{s['spin_deg']}°:{s['pairs']}" for s in r["caliper_spins"])
   lines.append(f"{r['lod']} {r['wheel']}：旋轉件／車身 {r['body_collision_poses']}/{r['body_poses']}；旋轉件／卡鉗三角形對 {pairs}。")
  add(4,"機械件","bash accept_e92.sh（acceptance.py 第 4 項）",not mech_fail,
   " ".join(lines)+" 車身檢查使用自轉 0° 的實際網格，先以包含整個旋轉輪組的保守圓柱篩選；自身卡鉗另測 0、45、90°，計數包含碟盤接觸。模型缺少羊角、避震器與控制臂，無法檢查這些零件。")

  tops={}
  with (ROOT/"data/static_profile.csv").open() as f:
   for r in csv.DictReader(f):
    if r["profile_angle_deg"]=="90" and r["band"]=="visible_lip_side_projection":
     tops[r["lod"]+"_"+r["wheel"]]=float(r["radial_gap_mm"])
  add(5,"輪拱真實性","bash accept_e92.sh（acceptance.py 第 5 項）",False,
   f"側視拱頂間隙（mm）：{tops}。輸入模型雜湊未變，輪拱沒有開高；官方規格與工程估計已分列。未取得可核實的 E92 實車輪拱間隙；M2 約 50–60 mm 的車主目測只是跨車參考，因此真實性未能確認。")

  p=run(["rg","-n","-i","-o",".{0,20}(E92|BMW M3 Coup).{0,20}","game.js","engine.js","packages.js","index.html"],check=False)
  # Do not include unrelated minified content; report only the exit status and count.
  count=len(p.stdout.splitlines()) if p.returncode==0 else 0
  add(6,"隔離遊戲實機","rg -n -i -o 'E92|BMW M3 Coup' game.js engine.js packages.js index.html",False,
   f"實際以正規表示式檢查上述四個遊戲入口，結果行數 {count}，rg 結束碼 {p.returncode}。這兩行分別出現在內嵌圖片資料及校驗碼中，並非車輛定義。交接檔標明沒有正式車輛編號。本輪未整合、未啟動隔離遊戲，也未取得前／後／側截圖；未連線至線上服務，因此不能判定遊戲載入通過。")
  add(7,"外觀對照","bash accept_e92.sh（acceptance.py 第 7 項；核對輸入雜湊）",False,
   "本輪沒有修改外觀，因此沒有同鏡頭、同光線的修改後對照圖。已人工檢視交接圖 V1-visual-contact.jpg：車身與車頭比例簡化、燈組及水箱護罩近似、輪圈樣式簡化、輪拱內側缺少內襯。已另產生未修改模型的正交示意圖 renders/model_views.png 與輪組包絡圖 renders/wheel_envelopes.png；這些圖不是修改前後對照，也不是遊戲截圖。")

  branch=git("branch","--show-current")
  changed=git("diff","--name-only","7104ab9fa16b1f8a2e1c9ae71b407ffef2698b89","HEAD").splitlines()
  status=run(["git","status","--porcelain","--untracked-files=all"]).stdout.splitlines()
  changed += [line[3:] for line in status]
  outside=sorted(set(p for p in changed if not p.startswith("candidates/bmw-e92-m3/")))
  remote=run(["git","ls-remote","https://github.com/E5alR9/tianshi.git"],check=False)
  mainsha=next((line.split()[0] for line in remote.stdout.splitlines() if line.endswith("\trefs/heads/main")),None)
  add(8,"修改範圍","git branch --show-current; git diff --name-only 7104ab9 HEAD; git status --porcelain; git ls-remote https://github.com/E5alR9/tianshi.git",
   branch=="candidate/bmw-e92-grok" and not outside and remote.returncode==0,
   f"分支 {branch}；變更檔案 {len(set(changed))} 個；超出 candidates/bmw-e92-m3/ 的檔案 {len(outside)} 個：{outside}。"
   f"遠端 main={mainsha}；遠端 gh-pages={'存在' if 'refs/heads/gh-pages' in remote.stdout else '不存在'}。")

 result=dict(format=fmt,tyre=tyre_rows,mechanical=mech_rows,results=results)
 (ROOT/"data/acceptance.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+chr(10),encoding="utf-8")
 lines=["# BMW E92 M3 交件前自驗收","","依 /workspace/tianshi/ACCEPTANCE.md 的 8 項檢查。測量可以重跑，但原始模型未通過交付驗收。",""]
 for r in results:
  lines += [f"## {r['item']}. {r['title']}：{'通過' if r['passed'] else '未通過'}","",
   "執行："+r["command"],"",r["summary"],""]
 (ROOT/"ACCEPTANCE.md").write_text(chr(10).join(lines),encoding="utf-8")
 return 1 if any(not r["passed"] for r in results) else 0

if __name__=="__main__":
 sys.exit(main())
