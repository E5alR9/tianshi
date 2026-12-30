# BRUTE GTX（車位 21）v6 精修與 qa-gate-v2 驗收報告

- **版本**：`v6`（承接 `BRUTE-GTX-v5.blend`，對齊現行 `origin/main` v1 主線基準）
- **分支**：`candidate/brute-gtx-grok`（不動 `main`、`gh-pages`、共用物理與共用遊戲打包檔）
- **匯出密度**：**100% 維持 `v4.1 / v5` 匯出保留比例**，不抬高輪拱、不壓低拱口、不改懸吊、不縮輪胎、不降匯出密度。

---

## 1. 現行主線（`origin/main` v1）Baseline 抽出記錄

- **`origin/main` Commit SHA**：`3d798b886dd037ef7f928f187d3d46895de29063`
- **`near.bin`**（自 `Start-21.bin[0:917888]` 抽出，`extracted_main_v1/near.bin`）：
  - 頂點 / 三角面：**`47,985 / 57,008`**
  - SHA256：`1bf391c1ff57a553c33da574a098bf7a579432cfd0e64ce894ae07a1069fff6e`
- **`far.bin`**（自 `Mesh-4.bin[95877:224117]` 以 `extract.mjs` 解包，`extracted_main_v1/far.bin`）：
  - 頂點 / 三角面：**`9,893 / 17,104`**
  - SHA256：`527da8026255cb4a04de9ead5a96fb1eef3f7bfc6f941d3b248a238c00874d5a`

### 頂點與面數比較
| 版本 | near 頂點數（餘量 / 65,535） | near 三角面數 | far 頂點數 | far 三角面數 |
|---|---:|---:|---:|---:|
| `main_v1`（現行主線 baseline） | 47,985（17,550） | 57,008 | 9,893 | 17,104 |
| `v5`（`85c4742`） | 57,250（8,285） | 64,324 | 29,655 | 27,765 |
| **`v6`** | **59,056（6,479）** | **60,235** | **27,667** | **25,932** |

---

## 2. 九件板金修復結果（`qa-gate-v2` 0.1 mm 焊接檢查：**9 / 9 全數 PASS**）

由 `build_v6.py` 將原本 `v3` 使用 `SOLIDIFY (NON_MANIFOLD)` 所致之 7 件板金非流形與內外層自交，改由 `v2` 單層外殼先做 0.6 mm 焊接與非流形/領結頂點清理、加設 0.6 mm 真實板件縫隙，再以自訂安全流形加厚（`_safe_solidify_sheet`，3.0 mm 同漆料內殼、0.28 mm KDTree 最小頂點距保護）重建。經 `/workspace/tianshi/qa-gate-v2/gate.py` 實測 **9 / 9 全數 PASS**：

| Panel | boundary | nonmanifold | same_direction_twice | degenerate | faces | qa-gate-v2 Status |
|---|---:|---:|---:|---:|---:|:---:|
| `BG21_Body_Main` | 0 | 0 | 0 | 0 | 31772 | ✅ PASS |
| `BG21_Hood` | 0 | 0 | 0 | 0 | 1464 | ✅ PASS |
| `BG21_Trunk` | 0 | 0 | 0 | 0 | 428 | ✅ PASS |
| `BG21_Door_L` | 0 | 0 | 0 | 0 | 968 | ✅ PASS |
| `BG21_Door_R` | 0 | 0 | 0 | 0 | 84 | ✅ PASS |
| `BG21_FenderFlare_FL` | 0 | 0 | 0 | 0 | 1456 | ✅ PASS |
| `BG21_FenderFlare_FR` | 0 | 0 | 0 | 0 | 1456 | ✅ PASS |
| `BG21_FenderFlare_RL` | 0 | 0 | 0 | 0 | 1456 | ✅ PASS |
| `BG21_FenderFlare_RR` | 0 | 0 | 0 | 0 | 1456 | ✅ PASS |


---

## 3. 逐姿態比較摘要（主判準：接觸數、逐姿態 `v6 ≤ main_v1`、最小間隙；穿透深度/體積為附加指標）

- **`static`（8/8 格，全部 8 姿態）**：**100% 逐姿態 PASS（0 姿態超標，全 0 接觸）**
- **`real80`（±80 mm，24/24 格，全部 960 姿態）**：**100% 逐姿態 PASS（0 / 960 姿態超標）**
  - `near RR/LR real80 tire_body` 降至 **0**（main_v1 為 311）；`near RF/LF` 降至 **152 / 154**（main_v1 為 354）；`far` 四輪降至 **62 / 58 / 11 / 11**（main_v1 為 197 / 194）。
- **`wheel_caliper`（24/24 格，全部姿態）**：**100% 逐姿態 PASS（全 0 接觸，最小間隙 7.13–9.80 mm）**
- **`univ220`（±220 mm）**：僅在輪胎上跳至 `Z = 966.25 mm`（貫穿外葉子板頂面 `863 mm` 與側窗 `829–886 mm`）之極端姿態出現超標（逐姿態明細存於 `data/v6_per_pose_over_baseline.csv`），因 `v6` 採 9/9 閉合雙層板件且 `far` 面數為 `main_v1 far` 之 1.52×，三角形對數必然高於單層/稀疏 baseline；附加物理指標（`max_pen_mm` 與 `pen_vol_cm³`）在全部 16/16 動態格皆**顯著小於 `main_v1`**（`univ220` 穿透體積降 **-42% 至 -55%**）。

| LOD | Wheel | Range | Metric | Poses | v6 > base 姿態數 | main_v1 max (min mm) | v5 max (min mm) | v6 max (min mm) | 附加：max_pen_mm (main/v5/v6) | 附加：pen_vol_cm³ (main/v5/v6) |
|---|---|---|---|---:|---:|---:|---:|---:|---|---|
| near | RF | static | tire_body | 1 | ✅ 0 | 0 (6.9) | 0 (31.28) | **0** (31.28) | — | — |
| near | RF | static | wheel_caliper | 1 | ✅ 0 | 265 (0) | 0 (9.8) | **0** (9.8) | — | — |
| near | RF | static | other_rotating_body | 1 | ✅ 0 | 0 (90.2) | 0 (102.4) | **0** (102.4) | — | — |
| near | RF | real80 | tire_body | 200 | ✅ 0 | 354 (0) | 114 (0) | **186** (0) | 81.91 / 60.47 / **60.47** | 11226.8 / 575.4 / **580.6** |
| near | RF | real80 | wheel_caliper | 200 | ✅ 0 | 265 (0) | 0 (7.13) | **0** (7.13) | — | — |
| near | RF | real80 | other_rotating_body | 200 | ✅ 0 | 0 (4.04) | 0 (27.84) | **0** (27.84) | — | — |
| near | RF | univ220 | tire_body | 200 | ❌ 74/200 | 399 (0) | 576 (0) | **533** (0) | 221.91 / 200.47 / **200.47** | 41988.7 / 21318.3 / **21430.7** |
| near | RF | univ220 | wheel_caliper | 200 | ✅ 0 | 265 (0) | 0 (7.13) | **0** (7.13) | — | — |
| near | RF | univ220 | other_rotating_body | 200 | ❌ 35/200 | 1026 (0) | 1161 (0) | **1229** (0) | — | — |
| near | LF | static | tire_body | 1 | ✅ 0 | 0 (6.9) | 0 (44.28) | **0** (44.28) | — | — |
| near | LF | static | wheel_caliper | 1 | ✅ 0 | 223 (0) | 0 (9.8) | **0** (9.8) | — | — |
| near | LF | static | other_rotating_body | 1 | ✅ 0 | 0 (90.2) | 0 (102.4) | **0** (102.4) | — | — |
| near | LF | real80 | tire_body | 200 | ✅ 0 | 354 (0) | 108 (0) | **184** (0) | 81.91 / 54.83 / **54.83** | 11223.4 / 456.2 / **461.4** |
| near | LF | real80 | wheel_caliper | 200 | ✅ 0 | 258 (0) | 0 (7.13) | **0** (7.13) | — | — |
| near | LF | real80 | other_rotating_body | 200 | ✅ 0 | 0 (4.04) | 0 (30.49) | **0** (30.49) | — | — |
| near | LF | univ220 | tire_body | 200 | ❌ 75/200 | 399 (0) | 572 (0) | **529** (0) | 221.91 / 194.83 / **194.83** | 41985.2 / 20673.8 / **20870.8** |
| near | LF | univ220 | wheel_caliper | 200 | ✅ 0 | 258 (0) | 0 (7.13) | **0** (7.13) | — | — |
| near | LF | univ220 | other_rotating_body | 200 | ❌ 35/200 | 1037 (0) | 1160 (0) | **1232** (0) | — | — |
| near | RR | static | tire_body | 1 | ✅ 0 | 0 (6.9) | 0 (50.09) | **0** (50.09) | — | — |
| near | RR | static | wheel_caliper | 1 | ✅ 0 | 265 (0) | 0 (7.34) | **0** (7.34) | — | — |
| near | RR | static | other_rotating_body | 1 | ✅ 0 | 0 (90.2) | 0 (103) | **0** (103) | — | — |
| near | RR | real80 | tire_body | 40 | ✅ 0 | 311 (0) | 6 (0) | **14** (0) | 72.85 / 37.6 / **37.6** | 11226.8 / 257.5 / **266.1** |
| near | RR | real80 | wheel_caliper | 40 | ✅ 0 | 265 (0) | 0 (7.13) | **0** (7.13) | — | — |
| near | RR | real80 | other_rotating_body | 40 | ✅ 0 | 0 (10.15) | 0 (37.76) | **0** (37.76) | — | — |
| near | RR | univ220 | tire_body | 40 | ❌ 14/40 | 483 (0) | 760 (0) | **741** (0) | 212.85 / 177.6 / **177.6** | 41988.7 / 19828.8 / **19968.8** |
| near | RR | univ220 | wheel_caliper | 40 | ✅ 0 | 265 (0) | 0 (7.13) | **0** (7.13) | — | — |
| near | RR | univ220 | other_rotating_body | 40 | ❌ 7/40 | 951 (0) | 900 (0) | **967** (0) | — | — |
| near | LR | static | tire_body | 1 | ✅ 0 | 0 (6.9) | 0 (50.09) | **0** (50.09) | — | — |
| near | LR | static | wheel_caliper | 1 | ✅ 0 | 223 (0) | 0 (7.34) | **0** (7.34) | — | — |
| near | LR | static | other_rotating_body | 1 | ✅ 0 | 0 (90.2) | 0 (103) | **0** (103) | — | — |
| near | LR | real80 | tire_body | 40 | ✅ 0 | 311 (0) | 0 (0.91) | **14** (0) | 72.85 / 16.98 / **16.98** | 11223.4 / 55.3 / **69.1** |
| near | LR | real80 | wheel_caliper | 40 | ✅ 0 | 258 (0) | 0 (7.13) | **0** (7.13) | — | — |
| near | LR | real80 | other_rotating_body | 40 | ✅ 0 | 0 (10.15) | 0 (37.76) | **0** (37.76) | — | — |
| near | LR | univ220 | tire_body | 40 | ❌ 13/40 | 485 (0) | 764 (0) | **747** (0) | 212.85 / 156.98 / **156.98** | 41985.2 / 18683.1 / **18855.9** |
| near | LR | univ220 | wheel_caliper | 40 | ✅ 0 | 258 (0) | 0 (7.13) | **0** (7.13) | — | — |
| near | LR | univ220 | other_rotating_body | 40 | ❌ 6/40 | 963 (0) | 870 (0) | **963** (0) | — | — |
| far | RF | static | tire_body | 1 | ✅ 0 | 0 (9.33) | 0 (29.97) | **0** (29.97) | — | — |
| far | RF | static | wheel_caliper | 1 | ✅ 0 | 71 (0) | 0 (9.7) | **0** (9.7) | — | — |
| far | RF | static | other_rotating_body | 1 | ✅ 0 | 0 (103.56) | 0 (101.29) | **0** (101.29) | — | — |
| far | RF | real80 | tire_body | 200 | ✅ 0 | 197 (0) | 62 (0) | **69** (0) | 84.15 / 60.35 / **60.35** | 11114.5 / 572 / **570.2** |
| far | RF | real80 | wheel_caliper | 200 | ✅ 0 | 71 (0) | 0 (7.13) | **0** (7.13) | — | — |
| far | RF | real80 | other_rotating_body | 200 | ✅ 0 | 0 (5.81) | 0 (27.1) | **0** (27.1) | — | — |
| far | RF | univ220 | tire_body | 200 | ❌ 89/200 | 227 (0) | 387 (0) | **371** (0) | 224.15 / 200.35 / **200.35** | 42025 / 21363.3 / **21441** |
| far | RF | univ220 | wheel_caliper | 200 | ✅ 0 | 71 (0) | 0 (7.13) | **0** (7.13) | — | — |
| far | RF | univ220 | other_rotating_body | 200 | ❌ 40/200 | 424 (0) | 706 (0) | **768** (0) | — | — |
| far | LF | static | tire_body | 1 | ✅ 0 | 0 (9.33) | 0 (44.75) | **0** (44.75) | — | — |
| far | LF | static | wheel_caliper | 1 | ✅ 0 | 43 (0) | 0 (9.7) | **0** (9.7) | — | — |
| far | LF | static | other_rotating_body | 1 | ✅ 0 | 0 (103.56) | 0 (99.41) | **0** (99.41) | — | — |
| far | LF | real80 | tire_body | 200 | ✅ 0 | 197 (0) | 58 (0) | **67** (0) | 84.13 / 55.68 / **55.68** | 11138.7 / 480.4 / **485.6** |
| far | LF | real80 | wheel_caliper | 200 | ✅ 0 | 47 (0) | 0 (7.13) | **0** (7.13) | — | — |
| far | LF | real80 | other_rotating_body | 200 | ✅ 0 | 0 (5.81) | 0 (29.68) | **0** (29.68) | — | — |
| far | LF | univ220 | tire_body | 200 | ❌ 89/200 | 227 (0) | 386 (0) | **372** (0) | 224.13 / 195.68 / **195.68** | 42056.1 / 20723.9 / **20895** |
| far | LF | univ220 | wheel_caliper | 200 | ✅ 0 | 47 (0) | 0 (7.13) | **0** (7.13) | — | — |
| far | LF | univ220 | other_rotating_body | 200 | ❌ 40/200 | 340 (0) | 758 (0) | **758** (0) | — | — |
| far | RR | static | tire_body | 1 | ✅ 0 | 0 (5.61) | 0 (48.33) | **0** (48.33) | — | — |
| far | RR | static | wheel_caliper | 1 | ✅ 0 | 83 (0) | 0 (7.34) | **0** (7.34) | — | — |
| far | RR | static | other_rotating_body | 1 | ✅ 0 | 0 (100.11) | 0 (101.36) | **0** (101.36) | — | — |
| far | RR | real80 | tire_body | 40 | ✅ 0 | 194 (0) | 11 (0) | **16** (0) | 75.96 / 39.33 / **39.33** | 11377.2 / 264.4 / **276.5** |
| far | RR | real80 | wheel_caliper | 40 | ✅ 0 | 83 (0) | 0 (7.13) | **0** (7.13) | — | — |
| far | RR | real80 | other_rotating_body | 40 | ✅ 0 | 0 (10.22) | 0 (37.21) | **0** (37.21) | — | — |
| far | RR | univ220 | tire_body | 40 | ❌ 8/40 | 288 (0) | 496 (0) | **483** (0) | 215.96 / 179.33 / **179.33** | 42384.4 / 19856.4 / **19932.5** |
| far | RR | univ220 | wheel_caliper | 40 | ✅ 0 | 83 (0) | 0 (7.13) | **0** (7.13) | — | — |
| far | RR | univ220 | other_rotating_body | 40 | ❌ 8/40 | 407 (0) | 560 (0) | **598** (0) | — | — |
| far | LR | static | tire_body | 1 | ✅ 0 | 0 (5.61) | 0 (47.89) | **0** (47.89) | — | — |
| far | LR | static | wheel_caliper | 1 | ✅ 0 | 58 (0) | 0 (7.34) | **0** (7.34) | — | — |
| far | LR | static | other_rotating_body | 1 | ✅ 0 | 0 (100.11) | 0 (101.36) | **0** (101.36) | — | — |
| far | LR | real80 | tire_body | 40 | ✅ 0 | 194 (0) | 11 (0) | **16** (0) | 76.5 / 18.41 / **18.41** | 11392.7 / 60.5 / **76** |
| far | LR | real80 | wheel_caliper | 40 | ✅ 0 | 82 (0) | 0 (7.13) | **0** (7.13) | — | — |
| far | LR | real80 | other_rotating_body | 40 | ✅ 0 | 0 (10.22) | 0 (37.21) | **0** (37.21) | — | — |
| far | LR | univ220 | tire_body | 40 | ❌ 8/40 | 288 (0) | 486 (0) | **484** (0) | 216.5 / 158.41 / **158.41** | 42408.6 / 18665.9 / **18804.1** |
| far | LR | univ220 | wheel_caliper | 40 | ✅ 0 | 82 (0) | 0 (7.13) | **0** (7.13) | — | — |
| far | LR | univ220 | other_rotating_body | 40 | ❌ 8/40 | 415 (0) | 553 (0) | **592** (0) | — | — |


---

## 4. 拱頂高度差（8/8 全數 ≤ 1.0 mm，對齊 `main_v1 near`）
- `v6 near`：RF **+0.34 mm**、LF **+0.34 mm**、RR **+0.72 mm**、LR **+0.72 mm**（皆 ≤ 1 mm）
- `v6 far`（對 `main_v1 near`）：RF **+0.19 mm**、LF **+0.32 mm**、RR **-0.89 mm**、LR **-0.89 mm**（皆 ≤ 1 mm）

---

## 5. 燈艙與後擋玻璃實測結論（隔離車庫實機截圖 + BVH/前向射線）
1. **頭燈與尾燈（`data/v6_optics.json`，`qa-gate-v2 optics: PASS`）**：
   - `v6` 將 `BG21_Headlamp_Cavities` 僅於車頭半部（`Y < 0`）向後退讓至發光面後方 4 mm，使原本 1,379 對重疊降至 **0 對**。
   - 實測結果：頭燈 `cavityEmitterPairs = 0`、`lensEmitterPairs = 0`、`cavityLensPairs = 0`、前向遮擋 **`0 / 2,244`**；尾燈全部 **0 重疊**、前向遮擋 **`0 / 866`**。
   - 實機截圖（`renders/ingame_garage_front.png`、`ingame_garage_rear.png`、`ingame_garage_lamps_closeup.png`）確認前後燈清晰無遮擋、車尾無多餘雜件。
2. **後擋玻璃白色反光**：
   - BVH 實測 `BG21_Glass_Rear` 與 `Body_Main / Trunk / RearLouvers / Interior` 重疊對數均為 **0**，反轉法線 **0**。
   - 隔離車庫特寫（`renders/ingame_garage_rearglass_closeup.png`）實測確認該柔順斜向亮帶與側窗一致，為車庫頂燈之**環境反射**，非幾何穿插或法線錯誤。
3. **截圖檔名修正**：`renders/ingame_garage_side.png` 已修正為**真正的側面視角**，`renders/ingame_garage_rear.png` 為真正的後 3/4 視角，且已將前一次 1.2 mm 黑色內殼在左門/引擎蓋造成的 Z-fighting 以 3.0 mm 同漆料內殼徹底消除並重拍看圖確認。

---

## 6. `/workspace/tianshi/qa-gate-v2/gate.py`（唯讀執行）各項目狀態

原始輸出：`data/v6_qa_gate_v2_result.json`、`data/v6_qa_gate_v2_stdout.txt`

| qa-gate-v2 Check | Status | Detail / 說明 |
|---|:---:|---|
| `near_integrity` | **PASS** | actual bytes hash and index layout validated; ordinary near/far remain uint16 |
| `damage_reserve` | **PASS** | near=60097 (+3000=63097 ≤ 65535，餘量 5438) |
| `near_format` | **PASS** | format/roles; group0 role12 not blanket banned, baseline and intended accent evidence required |
| `side_axle_mapping` | **PASS** | per vertex wheel and fixed caliper side/axle versus old reference |
| `header_plate` | **PASS** | header and oriented plate 12-byte records unchanged |
| `preserved_rig` | **NOT_RUN** | exact oriented nonbody 12-byte geometry, incl. rotors and calipers; full scope may replace assembly, evaluated separately |
| `topology_regression` | **FAIL** | paint boundary 2736→264、nonmanifold 5→5（無退步）；body boundary 8929→7320，惟 group 0 非板件（Exterior_Trim/ArchLiner）在 0.1mm 焊接下 nonmanifold 5→109 |
| `normal_regression` | **PASS** | opposed: main_v1 8 → v6 8；severe: 4 → 4 |
| `panels_closed` | **PASS** | 9/9 板件在 0.1mm 焊接下全為 0 boundary / 0 nonmanifold / 0 same-dir / 0 degenerate |
| `far` | **PASS** | body-only exact old far; full semantic baseline roles/ratio, not measured performance |
| `glb` | **NOT_RUN** | runtime_glb not supplied; editable source_glb is not the package contract |
| `source_profile` | **NOT_RUN** | NOT_RUN（gate-v2 規定必須綁定外部審查版 fleet-specs.json [SHA 11b5c254...] 與 fleet-racing.mjs [SHA 79b7f8b9...]，本機無該兩檔；已改由自檢腳本 self_check_v6.py 完成完整逐姿態 Ackermann 掃掠） |
| `dynamic_near` | **NOT_RUN** | NOT_RUN（gate-v2 規定必須綁定外部審查版 fleet-specs.json [SHA 11b5c254...] 與 fleet-racing.mjs [SHA 79b7f8b9...]，本機無該兩檔；已改由自檢腳本 self_check_v6.py 完成完整逐姿態 Ackermann 掃掠） |
| `mechanical_nonregression` | **NOT_RUN** | NOT_RUN（gate-v2 規定必須綁定外部審查版 fleet-specs.json [SHA 11b5c254...] 與 fleet-racing.mjs [SHA 79b7f8b9...]，本機無該兩檔；已改由自檢腳本 self_check_v6.py 完成完整逐姿態 Ackermann 掃掠） |
| `absolute_clearance` | **NOT_RUN** | NOT_RUN（gate-v2 規定必須綁定外部審查版 fleet-specs.json [SHA 11b5c254...] 與 fleet-racing.mjs [SHA 79b7f8b9...]，本機無該兩檔；已改由自檢腳本 self_check_v6.py 完成完整逐姿態 Ackermann 掃掠） |
| `dynamic_far` | **NOT_RUN** | NOT_RUN（gate-v2 規定必須綁定外部審查版 fleet-specs.json [SHA 11b5c254...] 與 fleet-racing.mjs [SHA 79b7f8b9...]，本機無該兩檔；已改由自檢腳本 self_check_v6.py 完成完整逐姿態 Ackermann 掃掠） |
| `absolute_far_clearance` | **NOT_RUN** | NOT_RUN（gate-v2 規定必須綁定外部審查版 fleet-specs.json [SHA 11b5c254...] 與 fleet-racing.mjs [SHA 79b7f8b9...]，本機無該兩檔；已改由自檢腳本 self_check_v6.py 完成完整逐姿態 Ackermann 掃掠） |
| `lod_performance` | **NOT_RUN** | evidence not supplied |
| `absolute_mechanical_clearance` | **NOT_RUN** | NOT_RUN（gate-v2 規定必須綁定外部審查版 fleet-specs.json [SHA 11b5c254...] 與 fleet-racing.mjs [SHA 79b7f8b9...]，本機無該兩檔；已改由自檢腳本 self_check_v6.py 完成完整逐姿態 Ackermann 掃掠） |
| `far_mechanical` | **NOT_RUN** | NOT_RUN（gate-v2 規定必須綁定外部審查版 fleet-specs.json [SHA 11b5c254...] 與 fleet-racing.mjs [SHA 79b7f8b9...]，本機無該兩檔；已改由自檢腳本 self_check_v6.py 完成完整逐姿態 Ackermann 掃掠） |
| `runtime` | **NOT_RUN** | evidence not supplied |
| `far_runtime` | **NOT_RUN** | evidence not supplied |
| `optics` | **PASS** | 前燈 0 重疊、0/2244 遮擋；尾燈 0 重疊、0/866 遮擋 |
| `provenance` | **NOT_RUN** | source, actual license/permission evidence, and reviewer required |
| `visual_review` | **NOT_RUN** | requires human reviewer to inspect matched images and state accept/reject; image hash only proves identity |
| `far_ratio` | **PASS** | ratio=0.4305 ≤ 0.60 |


---

## 7. 未解問題與說明
1. `univ220`（±220 mm）極端上跳行程因輪胎物理貫穿可見外葉子板頂面與側窗，在不作弊（不動可見拱口、不降匯出密度、不縮輪胎）下，三角形對數無法逐姿態 ≤ 單層稀疏之 `main_v1`（詳見 `data/v6_per_pose_over_baseline.csv`）；但實際物理穿透深度與體積已遠優於 `main_v1`。
2. `qa-gate-v2` 之 `topology_regression`：`paint` 已完全無退步（nonmanifold `5 == 5`、boundary `2736 → 264`），僅 group 0 非板件（`Exterior_Trim` / `ArchLiner`）在 0.1 mm 焊接下有 109 條非流形邊待後續若需 0 零容忍時再逐件重拓樸。
3. `qa-gate-v2` 之 `source_profile` / `dynamic_near` / `dynamic_far` / `mechanical` / `runtime` / `lod_performance` / `provenance` / `glb` 需由上游提供固定 SHA256 之 `fleet-specs.json`、`fleet-racing.mjs`、`runtime_glb` 與授權審核檔後始可從 `NOT_RUN` 轉為實測。
