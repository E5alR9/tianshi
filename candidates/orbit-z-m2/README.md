# ORBIT Z（car 9）Milestone 2（m2）候選交件

- **分支**：`candidate/orbit-z-grok`（不碰 `main` / `gh-pages` / 共用物理 / 共用打包，不上線）
- **公開交件目錄**：`candidates/orbit-z-m2/`（零 `.blend`/`.glb`；m1 的 `.blend`/`.glb` 亦已移至私人目錄）
- **私人原檔目錄**：
  - m2：`/workspace/tianshi/private-handoff/orbit-z/m2/`（私人原檔，含主檔、8 個獨立可拆板件 GLB 與 `panels_metadata.json`，未確認公開授權）
  - m1：`/workspace/tianshi/private-handoff/orbit-z/m1/`（私人原檔，未確認公開授權）
- **建置確定性**：`PYTHONHASHSEED=0 /home/box/.local/bin/blender -t 1 -b --python candidates/orbit-z-m2/tools/build_m2.py`，`accept_m2.sh` 重建 near 與 far 皆與交件檔 **byte-identical**（`NEAR_REBUILD_IDENTICAL: PASS`、`FAR_REBUILD_IDENTICAL: PASS`）。

---

## 1. 頂點 / 三角面數對照（原檔 → m1 → m2 修正版）

| LOD | 指標 | 原始（original） | m1（v10 / v10b） | m2 候選（修正版） | 說明 |
|---|---|---:|---:|---:|---|
| **near**（`car9_m2_near.bin`） | 頂點（stored） | 60,729 | 65,256 | **57,404** | uint16 餘量 **8,132**（`qa-gate-v2` `damage_reserve` 餘量 ≥ 3,000） |
| **near**（`car9_m2_near.bin`） | 三角面 | 86,257 | 91,777 | **76,556** | 保留輪拱、鈑件線、立體六活塞卡鉗、內裝、多層燈組與車牌框 |
| **far**（`far9_m2_far.bin`） | 頂點（stored） | 14,915 | 16,255 | **21,118** | 由新 near 直接重建，uint16 餘量 **44,418**，far/near 索引比 **38.16% ≤ 60%** |
| **far**（`far9_m2_far.bin`） | 三角面 | 17,448 | 18,378 | **29,215** | 胎徑精準鎖回 747.46 mm，五輻鋁圈與紅色卡鉗遠距清楚可辨且 360° 零穿透 |

### 公開 `.bin` SHA256
- `car9_m2_near.bin`：`bafb80d4003b617232256681199a3f3ca4f5fa57648daf6c03460e94ea0bd0df`
- `far9_m2_far.bin`：`ea98181af885701dc82a989c92be4f6aa202f308dc63295898d968ba9e98f70b`

---

## 2. 輪圈旋轉 360° vs 煞車卡鉗穿透驗收（GPT 退件主因修正）

以與遊戲 `coach.vert` 完全一致的 X 軸輪心旋轉（header `ax`，144 步 = 每 2.5°、全旋轉材料 `m7/m16/m3/m6/m4/m5/m10` vs 固定卡鉗 `g5–g8`，Blender `BVHTree` 精確三角面相交）實測：

| LOD | 輪位 | 修正前（`cff4083`）命中姿勢 | 修正前相交三角對 | 修正後命中姿勢 | 修正後相交三角對 | 修正後最小正間隙 |
|---|---|---:|---:|---:|---:|---:|
| **near** | `g1 vs g5` (FL) | 144 / 144 | 27,801（`m7/m16`） | **0 / 144** | **0** | **+3.80 mm** |
| **near** | `g2 vs g6` (FR) | 144 / 144 | 27,130（`m7/m16`） | **0 / 144** | **0** | **+3.80 mm** |
| **near** | `g3 vs g7` (RL) | 144 / 144 | 27,593（`m7/m16`） | **0 / 144** | **0** | **+3.80 mm** |
| **near** | `g4 vs g8` (RR) | 144 / 144 | 27,484（`m7/m16`） | **0 / 144** | **0** | **+3.80 mm** |
| **far** | `g1 vs g5` (FL) | 144 / 144 | 14,483（`m7/m16`） | **0 / 144** | **0** | **+4.21 mm** |
| **far** | `g2 vs g6` (FR) | 144 / 144 | 14,193（`m7/m16`） | **0 / 144** | **0** | **+3.82 mm** |
| **far** | `g3 vs g7` (RL) | 144 / 144 | 14,296（`m7/m16`） | **0 / 144** | **0** | **+4.21 mm** |
| **far** | `g4 vs g8` (RR) | 144 / 144 | 14,091（`m7/m16`） | **0 / 144** | **0** | **+3.82 mm** |

### 局部幾何編輯說明（`tools/build_m2.py`）
1. **卡鉗外型與位置收斂（`build_sculpted_caliper`，`g5–g8`、`role 12`）**：外側六活塞主體收在 `|x| ∈ [1.0508, 1.0608]`（前）／`[1.0878, 1.0978]`（後）（距碟盤外側 `+3.8 mm`），徑向 `r ∈ [0.150, 0.236]`；跨碟盤橋架位於 `r ∈ [0.2195, 0.236]`（高於碟盤外緣 `0.2140` +5.5 mm、低於輪圈內桶 `0.250` 14 mm）。
2. **鋁圈輻條背面局域清隙（`recess_rim_inner_clearance`，`g1–g4` `m7/m3/m6`）**：僅將五輻鋁圈輻條背面與內側圓角收至 `|x| ≥ 1.0665`（前）／`1.1035`（後），保留外側可見輻條面（`|x| ≥ 1.074`）、碟盤、輪胎、輪心、輪距、車高與輪拱零變動；`far` 減面同步鎖定內桶/輪轂清隙邊界。
3. **不重用 m1 原始卡鉗，完全由腳本重建**（near 匯出 `keep_src_groups=()`），可重跑腳本：`candidates/orbit-z-m2/tools/check_rot_caliper.py` → `rot_caliper_report.json`。

---

## 3. 獨立可拆板件額外驗收與 Pivot / Debris Metadata（`ACCEPTANCE.md` 新增規則）

於私人檔 `/workspace/tianshi/private-handoff/orbit-z/m2/panels/{near,far}/` 單獨匯出全部 8 件可拆板件 GLB（含 glTF `extras` 與 `panels_metadata.json`），以 `candidates/orbit-z-m2/tools/check_panels_m2.py` 逐一檢查封閉流形、頂點包絡（無突刺／飛點）、異常長邊（> 350 mm）與非相鄰三角面自相交：

| LOD | 板件（獨立 GLB） | 頂點 / 面 | Open / NM / Deg | 飛點超界 | 最長邊 (>350mm) | 非相鄰自相交 | Hinge Pivot / Axis | Debris Metadata | 結果 |
|---|---|---:|---:|---:|---:|---:|---|---|---|
| near | `door_L` (`door_L_near.glb`) | 934 / 1864 | 0 / 0 / 0 | 0 | 184.56 mm (0) | **0** | `[-1.02, -0.92, 0.44]` / `[0, 0, 1]` | 18.5 kg, drag 0.45, rest 0.22, 14s | **PASS** |
| near | `door_R` (`door_R_near.glb`) | 924 / 1844 | 0 / 0 / 0 | 0 | 196.22 mm (0) | **0** | `[1.02, -0.92, 0.44]` / `[0, 0, -1]` | 18.5 kg, drag 0.45, rest 0.22, 14s | **PASS** |
| near | `front_lid` (`front_lid_near.glb`) | 784 / 1564 | 0 / 0 / 0 | 0 | 182.27 mm (0) | **0** | `[0, -1.36, 0.88]` / `[1, 0, 0]` | 11 kg, drag 0.62, rest 0.2, 14s | **PASS** |
| near | `engine_cover` (`engine_cover_near.glb`) | 592 / 1180 | 0 / 0 / 0 | 0 | 200.26 mm (0) | **0** | `[0, 0.68, 1.06]` / `[-1, 0, 0]` | 12.5 kg, drag 0.58, rest 0.2, 14s | **PASS** |
| far | `door_L` (`door_L_far.glb`) | 42 / 80 | 0 / 0 / 0 | 0 | 251.03 mm (0) | **0** | `[-1.02, -0.92, 0.44]` / `[0, 0, 1]` | 18.5 kg, drag 0.45, rest 0.22, 14s | **PASS** |
| far | `door_R` (`door_R_far.glb`) | 40 / 76 | 0 / 0 / 0 | 0 | 271.61 mm (0) | **0** | `[1.02, -0.92, 0.44]` / `[0, 0, -1]` | 18.5 kg, drag 0.45, rest 0.22, 14s | **PASS** |
| far | `front_lid` (`front_lid_far.glb`) | 556 / 1108 | 0 / 0 / 0 | 0 | 253.4 mm (0) | **0** | `[0, -1.36, 0.88]` / `[1, 0, 0]` | 11 kg, drag 0.62, rest 0.2, 14s | **PASS** |
| far | `engine_cover` (`engine_cover_far.glb`) | 336 / 668 | 0 / 0 / 0 | 0 | 197.72 mm (0) | **0** | `[0, 0.68, 1.06]` / `[-1, 0, 0]` | 12.5 kg, drag 0.58, rest 0.2, 14s | **PASS** |

- **全部 8 / 8 板件 `PASS = True`**（`OVERALL_PANELS_EXTRA_CHECK: True`；詳細 JSON 見 `candidates/orbit-z-m2/panels_check_m2.json` 與私人目錄 `panels_metadata.json`）。

---

## 4. 靜態間隙、轉向跳動 Sweep、實機 3D WebGL 與 `qa-gate-v2` 總表

- **靜態間隙 & 全行程 Sweep（`sweep_orig_vs_m2.csv`）**：8/8 輪 **0 靜態碰撞、全正間隙**（near: `+0.27 / +0.70 / +2.02 / +2.02 mm`；far: `+0.25 / +0.68 / +2.00 / +2.00 mm`），`ALL_NO_WORSE: True`，左右完全對稱（0.0 mm）。
- **實機遊戲隔離車庫 3D WebGL（`ingame/ingame_report.json`）**：`allPass: true`、`webglReady: true`、外部 WS/HTTP 已阻斷、0 console error / 0 warning。
- **共用 `/workspace/tianshi/qa-gate-v2/`（`qa_gate_v2_result.json`）**：**0 FAIL**；10 項本機可執行檢查全數 **PASS**（`near_integrity`、`damage_reserve`、`near_format`、`side_axle_mapping`、`header_plate`、`topology_regression`、`normal_regression`、`panels_closed`、`far`、`far_ratio`）；其餘項目因本機無 `fleet-specs.json`／`fleet-racing.mjs` 或 GPU/optical collector 而為 `NOT_RUN`。

---

## 5. 可重跑驗收指令

```bash
bash candidates/orbit-z-m2/accept_m2.sh
/home/box/.local/bin/blender -t 1 -b --python candidates/orbit-z-m2/tools/check_rot_caliper.py -- \
  m2_near candidates/orbit-z-m2/car9_m2_near.bin \
  m2_far  candidates/orbit-z-m2/far9_m2_far.bin \
  --out candidates/orbit-z-m2/rot_caliper_report.json
/home/box/.local/bin/blender -t 1 -b --python candidates/orbit-z-m2/tools/check_panels_m2.py -- \
  /workspace/tianshi/private-handoff/orbit-z/m2 \
  candidates/orbit-z-m2/panels_check_m2.json
```
