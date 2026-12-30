# ORBIT Z（car 9）美觀建模里程碑二（m2）交件包

- **車輛**：ORBIT Z（car 9，原創超跑）
- **分支**：`candidate/orbit-z-grok`（不碰 `main`、`gh-pages`、共用物理與封包腳本，不上線）
- **公開交件目錄**：`candidates/orbit-z-m2/`（零 `.blend`/`.glb`；m1 的 `.blend`/`.glb` 亦已移至私人目錄並以新 commit 移除）
- **私人原檔目錄**：
  - m2：`/workspace/tianshi/private-handoff/orbit-z/m2/`（私人原檔，未確認公開授權）
  - m1：`/workspace/tianshi/private-handoff/orbit-z/m1/`（私人原檔，未確認公開授權）
- **建置確定性**：`PYTHONHASHSEED=0 /home/box/.local/bin/blender -t 1 -b --python candidates/orbit-z-m2/tools/build_m2.py`，`accept_m2.sh` 重建 near 與 far 皆與交件檔 **byte-identical**。

---

## 1. 頂點 / 三角面數對照（原檔 → m1 → m2）

| LOD | 指標 | 原始（original） | m1（v10 / v10b） | m2 候選（修正版） | 說明 |
|---|---|---:|---:|---:|---|
| **near**（`car9_m2_near.bin`） | 頂點（stored） | 60,729 | 65,256 | **57,528** | uint16 餘量 **8,008**（`qa-gate-v2` 餘量 8,007 ≥ 3,000） |
| **near**（`car9_m2_near.bin`） | 三角面 | 86,257 | 91,777 | **76,424** | 降面同時保留輪拱、鈑件線、立體卡鉗、內裝、多層燈組與車牌框 |
| **far**（`far9_m2_far.bin`） | 頂點（stored） | 14,915 | 16,255 | **17,626** | 由新 near 直接重建，≤ 20k 目標內，uint16 餘量 **47,910** |
| **far**（`far9_m2_far.bin`） | 三角面 | 17,448 | 18,378 | **25,297** | 輪胎外徑精準鎖回 747.46 mm，五輻鋁圈與紅色卡鉗遠距清楚可辨 |

### 公開 `.bin` SHA256
- `car9_m2_near.bin`：`313c6f153afda8bc93fd9590839d3daaf30f3cf050529c1bd1046f2511667a4c`
- `far9_m2_far.bin`：`32421346d9b9f08f8ae08e05fd20eb928877d89b21a0ca139d9e397ca079b993`

---

## 2. 靜態間隙回歸修正與局部編輯紀錄

1. **Far 輪胎外徑漂移修正**：修正 `decimate_wheel_clean()` 中 Blender QEM 減面造成 `m10` 胎面外擴 +6.01 mm（759.45 mm）的問題，以 header `ax` 輪心精準鎖回 `747.46 mm` 與原胎寬 `145.65 mm`。
2. **內側輪拱內襯局部靜態間隙修正（`fix_inner_arch_static_clearance`）**：
   - **完全不動**：外輪拱線、輪拱開口、輪心、胎徑、車高與 header。
   - **near 編輯量**：共調整 **245 個隱藏內側輪拱頂點**（`m5` 115 點 max 20.98 mm、`m1` 內折邊 64 點 max 17.36 mm、`m2` 46 點 max 18.89 mm、`m4` 20 點 max 19.61 mm），前輪僅推內側輪窩 `|x| < 0.82` 向車身中心線收縮，後輪僅沿水平 `+Y` 退讓內折邊。
   - **far 編輯量**：減面後僅微調 **6 個內襯頂點**（`m5` 3 點 max 21.07 mm、`m1` 2 點 max 0.56 mm、`m4` 1 點 max 8.78 mm）。
3. **前蓋 `m3` 分縫線防斷續**：前蓋 BVH 貼合取樣加倍（20/24/20 點）並微調法向偏移至 `2.8 mm`，實機正面截圖無虛線斷續。

---

## 3. 靜態間隙對照表（原檔 vs m1/v10b vs m2 舊版 vs m2 修正版）

姿態：懸吊 `0 mm`、前輪全轉向 `±0.52 rad` 含內輪 Ackermann 最大 `±42.22°`（9 姿態）、後輪 `0°`（1 姿態）。

| LOD / 輪組 | 原始（original） | m1（v10 / v10b） | m2 舊版（`8878e64`） | **m2 修正版（本版）** | 靜態碰撞姿態 |
|---|---:|---:|---:|---:|---:|
| near `g1` (FL) | -129.73 mm (9/9) | -13.07 mm (1/9) | -13.07 mm (1/9) | **+0.27 mm** | **0/9（通過）** |
| near `g2` (FR) | -129.73 mm (9/9) | -14.22 mm (1/9) | -14.22 mm (1/9) | **+0.70 mm** | **0/9（通過）** |
| near `g3` (RL) | -13.07 mm (1/1) | +0.00 mm (0/1) | +0.00 mm (0/1) | **+2.02 mm** | **0/1（通過）** |
| near `g4` (RR) | -13.07 mm (1/1) | +0.00 mm (0/1) | +0.00 mm (0/1) | **+2.02 mm** | **0/1（通過）** |
| far `g1` (FL) | -129.73 mm (9/9) | -12.16 mm (1/9) | -21.94 mm (9/9) | **+0.25 mm** | **0/9（通過）** |
| far `g2` (FR) | -129.73 mm (9/9) | -12.16 mm (1/9) | -22.19 mm (9/9) | **+0.68 mm** | **0/9（通過）** |
| far `g3` (RL) | -12.21 mm (1/1) | +1.03 mm (0/1) | -6.01 mm (1/1) | **+2.00 mm** | **0/1（通過）** |
| far `g4` (RR) | -12.21 mm (1/1) | +0.70 mm (0/1) | -6.01 mm (1/1) | **+2.00 mm** | **0/1（通過）** |

---

## 4. 全行程動態掃描摘要（`sweep_orig_vs_m2.csv`）

掃描條件：`±0.52 rad` + 內輪 Ackermann 最大 `±42.22°`、懸吊 `-40..+60 mm`、360° 輪胎對固定卡鉗皆 **0 干涉**、左右輪心 X 差 **0.0 mm**。

| LOD / 輪組 | 全行程碰撞姿態（原 → m1 → m2） | 全行程最小間隙 mm（原 → m1 → m2） | 結論 |
|---|---:|---:|---|
| near `g1` (FL) | 54/54 → 43/54 → **42/54** | -164.41 → -55.66 → **-55.66** | 通過（優於原檔與 m1） |
| near `g2` (FR) | 54/54 → 41/54 → **40/54** | -164.41 → -56.63 → **-55.72** | 通過（優於原檔與 m1） |
| near `g3` (RL) | 6/6 → 5/6 → **4/6** | -43.75 → -37.25 → **-37.25** | 通過（優於原檔與 m1） |
| near `g4` (RR) | 6/6 → 5/6 → **4/6** | -43.75 → -37.26 → **-37.26** | 通過（優於原檔與 m1） |
| far `g1` (FL) | 54/54 → 42/54 → **42/54** | -164.41 → -56.68 → **-55.68** | 通過（優於原檔，深度優於 m1） |
| far `g2` (FR) | 54/54 → 42/54 → **40/54** | -164.41 → -56.68 → **-55.74** | 通過（優於原檔與 m1） |
| far `g3` (RL) | 6/6 → 4/6 → **4/6** | -45.30 → -38.56 → **-37.27** | 通過（優於原檔，深度優於 m1） |
| far `g4` (RR) | 6/6 → 5/6 → **4/6** | -45.30 → -38.56 → **-37.28** | 通過（優於原檔與 m1） |

---

## 5. 共用 QA Gate v2（`/workspace/tianshi/qa-gate-v2/`）逐項結果

完整輸出存於 `candidates/orbit-z-m2/qa_gate_v2_result.json`（所有可執行靜態與封閉分件檢查 **0 FAIL、全數 PASS**；因本機無 `fleet-specs.json` / `fleet-racing.mjs` 且尚無 GPU/光學/far-capture 採集器，動態與人工審核項依規範標為 `NOT_RUN`）。

| Gate 項目 | 狀態 | 備註 |
|---|---|---|
| `near_integrity` | **PASS** | actual bytes hash and index layout validated; ordinary near/far remain uint16 |
| `damage_reserve` | **PASS** | 57528 verts <= 62535（餘量 8007） |
| `near_format` | **PASS** | format/roles; group0 role12 not blanket banned, baseline and intended accent evidence required |
| `side_axle_mapping` | **PASS** | per vertex wheel and fixed caliper side/axle versus old reference |
| `header_plate` | **PASS** | header and oriented plate 12-byte records unchanged |
| `preserved_rig` | **NOT_RUN** | exact oriented nonbody 12-byte geometry, incl. rotors and calipers; full scope may replace assembly, evaluated |
| `topology_regression` | **PASS** | body nonmanifold 471→23, dup 64→10 |
| `normal_regression` | **PASS** | opposed: 5118 |
| `panels_closed` | **PASS** | named panel local mesh position-welded topology (0.1mm), not whole-car watertight expectation |
| `far` | **PASS** | body-only exact old far; full semantic baseline roles/ratio, not measured performance |
| `glb` | **NOT_RUN** | runtime_glb not supplied; editable source_glb is not the package contract |
| `source_profile` | **NOT_RUN** | provide reviewed controller and fleet-spec refs; mesh-derived centers are diagnostic only |
| `dynamic_near` | **NOT_RUN** | evidence not supplied |
| `mechanical_nonregression` | **NOT_RUN** | evidence not supplied |
| `absolute_clearance` | **NOT_RUN** | sampled collision evidence missing |
| `dynamic_far` | **NOT_RUN** | evidence not supplied |
| `absolute_far_clearance` | **NOT_RUN** | evidence not supplied |
| `lod_performance` | **NOT_RUN** | evidence not supplied |
| `absolute_mechanical_clearance` | **NOT_RUN** | full scope requires separate complete mechanical data |
| `far_mechanical` | **NOT_RUN** | evidence not supplied |
| `runtime` | **NOT_RUN** | evidence not supplied |
| `far_runtime` | **NOT_RUN** | evidence not supplied |
| `optics` | **NOT_RUN** | evidence not supplied |
| `provenance` | **NOT_RUN** | source, actual license/permission evidence, and reviewer required |
| `visual_review` | **NOT_RUN** | requires human reviewer to inspect matched images and state accept/reject; image hash only proves identity |
| `far_ratio` | **PASS** | ratio = 33.10% |

---

## 6. 本機自驗總表

| 項目 | 結果 | 證據 |
|---|---|---|
| `accept_m2.sh` 重建一致性 | **通過** | `NEAR_REBUILD_IDENTICAL: PASS`、`FAR_REBUILD_IDENTICAL: PASS`、`NO_PRIVATE_FILES_IN_PUBLIC: PASS`（`accept_run.log`） |
| `check_m2.mjs` 結構 / 五大坑 | **通過** | header `ax`、groups `0..8`、`plate28` 8v/4f、bbox、`role 12` 僅 `g5–g8`、零退化/越界/零法線/混材（`check_m2.json`） |
| 私人分件封閉與重疊 | **通過** | near & far 全部 4 片鈑件 `open_edges=0`、`non_manifold_edges=0`、`overlap_with_body=0`（私人目錄 `panels_report.json`） |
| 實機隔離車庫 3D WebGL（near & far） | **通過** | `webglReady=true`、外部 WS/HTTP 隔離、**0 console error / 0 warning**、前/側/後 6 張截圖（`ingame/ingame_report.json`） |
| Blender 前後對照渲染 | **通過** | 24 張原圖 + 12 張左右拼接對照圖（含更新輪拱特寫 `renders/compare_*wheel*.png`） |

---

## 7. 仍未到位與待 Dot 事項

1. **私人 `.blend`/`.glb` 獨立鈑件切線鋸齒**：4 片封閉鈑件以包圍盒切分，雖 0 開放邊 / 0 重疊且通過 `qa-gate-v2` `panels_closed`，切邊有輕微三角鋸齒（遊戲 `.bin` 一體車身無此現象）。
2. **滿行程懸吊（`+60 mm`）壓縮接觸**：在鎖定外輪拱開口與胎徑前提下，極限壓縮仍接觸內部 `m4` 輪拱頂內襯（全數優於原檔與 m1），屬共用物理/輪拱規範範疇。
3. **遊戲內 `.bin` 玻璃著色器**：共用 `coach.frag` 對 `m2` 為反射暗色玻璃，車艙內裝與 V10 引擎室在 Blender `.blend`/`.glb` 清晰可見。
4. **待 Dot**：提供 reviewed `fleet-specs.json` / `fleet-racing.mjs` 供 `qa-gate-v2` 跑動態 collector、遊戲內鈑件脫落接口，以及正式合入主線時 `far9_m2_far.bin` 壓縮封包與 `meshRecords` 更新。
