#!/usr/bin/env python3
"""Generate reproducible recommendation tables. Human-readable analysis is REPORT.md."""
import csv, json, math, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from measure_e92 import ROOT, writecsv

D = ROOT / "data"
S = json.loads((D / "summary.json").read_text())
with (D / "dynamic_envelope.csv").open(encoding="utf-8") as f:
    dyn = list(csv.DictReader(f))
front = min(v["minimum_compression_mm"] for k, v in S["dense_sweep"].items() if k.endswith("F"))
rear = min(int(r["diagnostic_without_rear_floor_mm"]) for r in dyn if r["wheel"].endswith("R"))
travel, curves = [], []
mass = 1580 / 4
for axle, limit in [("front", front), ("rear", rear)]:
    end, start = limit - 7, 30
    # Front lateral clearance becomes small before the vertical limit.
    if axle == "front":
        end, start = 45, 20
    energy = .5 * mass * .5 ** 2
    peak = 3 * energy / ((end-start)/1000)
    travel.append(dict(axle=axle, classification="provisional_engineering_candidate",
        status="pending_independent_verification_by_Dot;after_caliper_repair" if axle == "front" else "pending_independent_verification_by_Dot;conditional_on_floor_and_caliper_repair",
        basis_limit_mm=limit, recommended_compression_mm=end, recommended_droop_mm=-70,
        current_neutral_collision=int(axle == "rear"),
        bump_start_mm=start, peak_bump_force_N=round(peak, 2)))
    for x in range(end+1):
        u=max(0., (x-start)/(end-start))
        curves.append(dict(axle=axle, compression_mm=x,
            additional_force_N=round(peak*u*u,2),
            additional_stiffness_N_per_mm=round(2*peak*u/(end-start),2),
            classification="provisional_engineering_candidate"))
writecsv(D/"suspension_recommendation.csv",travel)
writecsv(D/"bump_stop_curve.csv",curves)

de="https://www.press.bmwgroup.com/deutschland/article/attachment/T0082243DE/125133"
gr="https://www.press.bmwgroup.com/greece/article/attachment/T0123467EL/180722"
jp="https://www.press.bmwgroup.com/japan/article/detail/T0018975JA/%E3%83%8B%E3%83%A5%E3%83%BC-bmw-m3"
specs=[
("長／寬（不含後照鏡）／高","4615 / 1804 / 1424 mm","官方",de),
("軸距","2761 mm","官方",de),
("前／後輪距","1538 / 1539 mm","官方",de),
("前／後輪距（2011 年）","1540 / 1539 mm","官方，年份差異",gr),
("前／後輪胎","245/40 ZR18 / 265/40 ZR18","官方",de),
("前／後輪圈","8.5J × 18 / 9.5J × 18","官方",de),
("空車質量 DIN","1580 kg","官方",de),
("引擎／最大功率／最大扭矩","3999 cc V8 / 309 kW / 400 Nm","官方",jp),
("前胎名目半徑","326.6 mm","由官方輪胎尺寸計算","(18×25.4 + 2×245×0.40)/2"),
("後胎名目半徑","334.6 mm","由官方輪胎尺寸計算","(18×25.4 + 2×265×0.40)/2"),
("前／後懸吊頻率","1.55 / 1.65 Hz","工程估計","GPT 交接檔 spec.json"),
("實車輪拱間隙","見第 3 節參考影像","工程估計","data/reference_arch_gaps.csv"),
("原廠懸吊行程","未取得","未確認","本次查閱資料未提供"),
]
writecsv(D/"specifications.csv",[dict(item=a,value=b,classification=c,source=d) for a,b,c,d in specs])

import re

def loadcsv(name):
    with (D/(name+".csv")).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))

def n(v):
    if v is None or v=="": return "—"
    return f"{float(v):.2f}".rstrip("0").rstrip(".")

def table(head, rows):
    return "\n".join(["| "+" | ".join(head)+" |", "|"+"|".join(["---"]*len(head))+"|"]+
                     ["| "+" | ".join(str(c) for c in row)+" |" for row in rows])

T={}
T["specs"]=table(["項目","數值","分類","來源"],[
 [a,b,c, "[BMW]("+d+")" if d.startswith("http") else d] for a,b,c,d in specs])

st=loadcsv("static_envelope")
T["static"]=table(["LOD","輪","group","輪心 X／Y／Z","半徑","胎寬","含胎面紋半徑","X 範圍","Y 範圍","Z 範圍"],[
 [r["lod"],r["wheel"],r["group"],"／".join(n(r[k]) for k in ("center_x_mm","center_y_mm","center_z_mm")),
 n(r["tyre_radius_mm"]),n(r["tyre_width_mm"]),n(r["tread_max_radius_mm"])]+
 [n(r[a+"min_mm"])+" ～ "+n(r[a+"max_mm"]) for a in "xyz"] for r in st])

pr=loadcsv("static_profile")
rows=[]
for a in range(0,181,30):
 row=[str(a)+"°"]
 for lod,w in [("near","LF"),("near","LR"),("far","LF"),("far","LR")]:
  r=next(r for r in pr if r["lod"]==lod and r["wheel"]==w and int(r["profile_angle_deg"])==a and r["band"]=="visible_lip_side_projection")
  row.append(n(r["radial_gap_mm"]))
 rows.append(row)
T["profile"]=table(["角度","near LF","near LR","far LF","far LR"],rows)

cases=[("0°","straight",0.)]
for a in [5,10,15,20,25]:
 cases += [(f"內側 {a}°","inner",float(a)),(f"外側 {a}°","outer",float(a))]
cases += [("外側極限 26.281°","outer",26.281),("內側 30°","inner",30.),("內側極限 34.262°","inner",34.262)]
rows=[]
for label,turn,a in cases:
 row=[label]
 for lod in ("near","far"):
  for w in ("LF","RF"):
   r=next(r for r in dyn if r["lod"]==lod and r["wheel"]==w and r["turn"]==turn and abs(abs(float(r["steer_deg"]))-a)<.002)
   row.append(r["max_compression_mm"]+"／"+(r["allowed_compression_with_7mm_margin"] or "無") if r["max_compression_mm"] else "無")
 rows.append(row)
T["dynamic"]=table(["前輪轉向","near LF","near RF","far LF","far RF"],rows)
T["rear"]=table(["LOD","輪","靜止徑向間隙 mm","理論最大伸展端點間隙 mm","目前允許壓縮","僅排除固定底板的診斷上限 mm"],[
 [r["lod"],r["wheel"],r["neutral_clearance_mm"],r["reference_droop_clearance_mm"],"無",r["diagnostic_without_rear_floor_mm"]]
 for r in dyn if r["wheel"].endswith("R")])
T["dense"]=table(["LOD","輪","角度數","靜止干涉角度數","最小可壓縮量 mm","最差轉向角","限制零件"],[
 [*k.split("_"),v["samples"],v["neutral_collision_samples"],n(v["minimum_compression_mm"]),n(v["worst_steer_deg"]),
 v["worst_component"] or "fixed floor（靜止即干涉）"] for k,v in S["dense_sweep"].items()])
T["union"]=table(["near 輪","X 最小～最大","Y 最小～最大","Z 最小～最大","理論位移：伸展～壓縮"],[
 [k.split("_")[1]]+[n(v["dynamic_union_reference_travel_mm"][a+"min_mm"])+" ～ "+n(v["dynamic_union_reference_travel_mm"][a+"max_mm"]) for a in "xyz"]+
 [n(v["reference_droop_mm"])+" ～ "+n(v["reference_compression_mm"])]
 for k in ("near_LF","near_RF","near_LR","near_RR") for v in [S["wheels"][k]]])

cw=loadcsv("caliper_wheel");cb=loadcsv("caliper_body")
rows=[]
for lod in ("near","far"):
 for w in ("LF","RF","LR","RR"):
  row=[lod,w]
  for part in ("tyre carcass","alloy barrel","ventilated brake rotor","forged split spoke"):
   vals=[int(r["intersecting_triangle_pairs"]) for r in cw if r["lod"]==lod and r["wheel"]==w and r["component"].split(" G")[0]==part]
   assert vals
   row.append(str(min(vals)) if min(vals)==max(vals) else f"{min(vals)}–{max(vals)}")
  bb=[r for r in cb if r["lod"]==lod and r["wheel"]==w]
  row.append(f'{sum(int(r["intersecting_triangle_pairs"])>0 for r in bb)}／{len(bb)}')
  rows.append(row)
T["caliper"]=table(["LOD","輪","卡鉗／輪胎","卡鉗／輪圈內桶","卡鉗／碟盤","卡鉗／輪輻","卡鉗碰車身姿態／取樣姿態"],rows)
T["qa"]=table(["LOD","輪","車身／輪胎：本次","車身／輪胎：原 QA","輪胎／卡鉗：本次","輪胎／卡鉗：原 QA"],[
 [*k.split("_"),v["neutral_triangle_pairs"]["body_tyre"],v["historical_neutral_triangle_pairs"]["bodyTyrePairs"],
 v["neutral_triangle_pairs"]["tyre_caliper"],v["historical_neutral_triangle_pairs"]["tyreCaliperPairs"]]
 for k,v in S["wheels"].items()])

p=ROOT/"REPORT.md"
s=p.read_text(encoding="utf-8")
s=s.replace("最大半徑比輪胎大半約 2 mm","最大半徑比輪胎大半約 2 mm".replace("大半","大"))
for key,value in T.items():
 block=f"<!-- TABLE:{key} -->\n{value}\n<!-- /TABLE:{key} -->"
 pattern=rf"<!-- TABLE:{key} -->(?:\n.*?\n<!-- /TABLE:{key} -->)?"
 s,count=re.subn(pattern,lambda m:block,s,flags=re.S)
 assert count==1,(key,count)
p.write_text(s,encoding="utf-8")
