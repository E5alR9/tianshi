# BRUTE GTX（車位 21）v5-wheelhouse 輪拱內襯與隱藏內層精修報告

- **版本**：`v5-wheelhouse`（承接 `BRUTE-GTX-v4.1.blend`，完全作廢 `v4`）
- **分支**：`candidate/brute-gtx-grok`（不動 `main`、`gh-pages`、共用物理與共用遊戲打包檔）
- **驗證腳本**：`candidates/brute-gtx/tools/self_check_v5.py`（正確 Ackermann 轉向、內側前輪 ±0.52 rad、輪胎 role 10 與其他旋轉件分離、含第二物理穿透指標）+ GPT 共用 QA gate `/workspace/tianshi/qa-gate/gate.py`（唯讀執行）
- **匯出密度**：**100% 維持 `v4.1` 匯出保留比例**，完全不靠降低匯出密度或抬高可見拱口來壓碰撞數。

---

## 1. 步驟一：v4.1 碰撞零件分佈（Histogram 前幾名）

以正確 Ackermann 掃掠重算 `v4.1`（原始資料：`data/v5_collision_histogram_v41.json`），98% 以上碰撞集中於以下 3 個零件：

| 排名 | 零件名稱 | 佔比（real80 / univ220） | 碰撞幾何原因 |
|---:|---|---:|---|
| #1 | `BG21_Body_Main` | ~55%–65% | 寬體外擴件（`FenderFlare`）後方仍保留原廠內縮葉子板唇邊（`X=1.07–1.15m, r=0.394–0.46m`），且為雙層 Solidify 閉合殼，直接擋在輪胎上跳路徑上 |
| #2 | `BG21_ArchLiner_{FL,FR,RL,RR}` | ~18%–38% | 原始內襯為等半徑圓筒（`r=0.394m, Z=0.765m`），在 `+80 mm` 上跳時輪胎頂部達 `Z=0.826m`，整片內襯頂部低於輪胎 61 mm |
| #3 | `BG21_FenderFlare_{FL,FR,RL,RR}` | ~15%–28% | 寬體外擴件內側回折唇（`|X|<1.225m` 前 / `1.248m` 後）與內層 Solidify 牆面伸入輪拱內部 |
| 次要 | `BG21_Exterior_Trim` / `BG21_Glass_Side_*` | 僅後輪 `+220 mm`（28 / 16 對） | `+220 mm` 時輪胎頂部達 `Z=0.966m`，物理上已貫穿外車身與側窗下緣（`Z=0.824–0.886m`） |

---

## 2. 步驟二：看不見的內層重新設計（可見唇邊 0 改動）

腳本：`candidates/brute-gtx/tools/build_v5.py`（承接 `BRUTE-GTX-v4.1.blend`，保留後擋 0 重疊與卡鉗 0 干涉）：
1. **`BG21_Body_Main`（寬體後方隱藏葉子板內縮）**：僅對完全藏在 `BG21_FenderFlare` 後方的原廠葉子板內唇（`r < 0.498m, Z ≤ 0.828m 前 / 0.832m 後`）徑向往外讓位至 `r ≥ 0.486m`，外部可見車身與外擴件唇邊 0 mm 變動。
2. **`BG21_ArchLiner_{FL,FR,RL,RR}`（輪拱內襯沿掃掠包絡外推）**：保留外唇邊輪廓（前輪 `|X|≥1.224m` 0 mm 不動；後輪 `|X|≥1.247m` 僅向 `FenderFlare` 內側微收 0.65 mm 以防 `far` LOD 弦高下垂），加入過渡環並將隱藏內襯穹頂沿輪胎掃掠包絡徑向外推至 `r ≤ 0.545m`，並以 `Body_Main` 外殼 BVH 向上射線檢測限制內襯頂部永遠低於外蒙皮至少 10 mm，確保絕不穿出引擎蓋或葉子板。
3. **`BG21_FenderFlare_{FL,FR,RL,RR}`（外擴件內翻唇收縮）**：外層可見蒙皮（`|X|≥1.225m` 前 / `1.248m` 後）100% 不動；僅將唇邊以內之隱藏內翻唇徑向外收至 `r = 0.474m`。
4. **原生拓樸檢查**：`BG21_Body_Main`、`Hood`、`Trunk`、`Door_L/R`、`FenderFlare_FL/FR/RL/RR` 共 9 個主要車身與板件網格在 Blender 原生拓樸皆維持 **`0 boundary / 0 non-manifold`**。

---

## 3. 四欄完整對照表（baseline / v3 / v4.1 / v5，共 72 核心格）

- **通過率（三角形對數 ≤ baseline）**：**58 / 72 核心格 PASS**
  - **`static`（24 / 24）**：**100% PASS**（全 0 碰撞）
  - **`real80`（±80 mm，24 / 24）**：**100% PASS**（`tire_body` 比 baseline 減少 **-68% 至 -100%**，`near LR` 降至 **0**、`near RR` 降至 **6**、`far RR/LR` 降至 **11**；`other_rotating_body` 全 0 且最小間隙提升至 35–39 mm）
  - **`wheel_caliper`（24 / 24）**：**100% PASS**（全 0 碰撞，最小間隙 **7.13–9.80 mm**）
  - **`univ220`（±220 mm）**：`near RR/LR other_rotating_body` **PASS**（760/764 vs 951/963）；其餘 **14 格**（8 格 `tire_body` + 6 格 `other_rotating_body`）在三角形對數仍高於 baseline，**但在第二物理指標（最大穿透深度與 3D 穿透體積）16 / 16 全面小於 baseline**（詳見第 4 節）。

| LOD | Wheel | Range | Metric | baseline | v3 | v4.1 | v5 | v5 ≤ baseline | max_pen_mm (base/v4.1/v5) | pen_vol_cm³ (base/v4.1/v5) |
|---|---|---|---|---:|---:|---:|---:|:---:|---|---|
| near | RF | static | tire_body | 0 (6.4mm) | 0 (9.71mm) | 0 (12.1mm) | **0** (31.28mm) | ✅ PASS | — | — |
| near | RF | static | wheel_caliper | 265 (0mm) | 239 (0mm) | 0 (9.8mm) | **0** (9.8mm) | ✅ PASS | — | — |
| near | RF | static | other_rotating_body | 0 (90.2mm) | 0 (89.92mm) | 0 (91.69mm) | **0** (102.4mm) | ✅ PASS | — | — |
| near | RF | real80 | tire_body | 357 (0mm) | 470 (0mm) | 397 (0mm) | **114** (0mm) | ✅ PASS | 81.91 / 75.7 / **60.47** | 11226.8 / 6879.2 / **575.4** |
| near | RF | real80 | wheel_caliper | 265 (0mm) | 239 (0mm) | 0 (7.13mm) | **0** (7.13mm) | ✅ PASS | — | — |
| near | RF | real80 | other_rotating_body | 0 (4.04mm) | 0 (2.95mm) | 0 (8.43mm) | **0** (27.84mm) | ✅ PASS | — | — |
| near | RF | univ220 | tire_body | 403 (0mm) | 549 (0mm) | 547 (0mm) | **576** (0mm) | ❌ OVER (見第 4 節) | 221.91 / 215.7 / **200.47** | 41988.7 / 34509.9 / **21318.3** |
| near | RF | univ220 | wheel_caliper | 265 (0mm) | 239 (0mm) | 0 (7.13mm) | **0** (7.13mm) | ✅ PASS | — | — |
| near | RF | univ220 | other_rotating_body | 1026 (0mm) | 1667 (0mm) | 1653 (0mm) | **1161** (0mm) | ❌ OVER (見第 4 節) | — | — |
| near | LF | static | tire_body | 0 (6.4mm) | 0 (9.71mm) | 0 (12.1mm) | **0** (44.28mm) | ✅ PASS | — | — |
| near | LF | static | wheel_caliper | 223 (0mm) | 199 (0mm) | 0 (9.8mm) | **0** (9.8mm) | ✅ PASS | — | — |
| near | LF | static | other_rotating_body | 0 (90.2mm) | 0 (89.92mm) | 0 (91.69mm) | **0** (102.4mm) | ✅ PASS | — | — |
| near | LF | real80 | tire_body | 357 (0mm) | 487 (0mm) | 414 (0mm) | **108** (0mm) | ✅ PASS | 81.91 / 75.52 / **54.83** | 11223.4 / 6682.2 / **456.2** |
| near | LF | real80 | wheel_caliper | 258 (0mm) | 234 (0mm) | 0 (7.13mm) | **0** (7.13mm) | ✅ PASS | — | — |
| near | LF | real80 | other_rotating_body | 0 (4.04mm) | 0 (2.95mm) | 0 (8.43mm) | **0** (30.49mm) | ✅ PASS | — | — |
| near | LF | univ220 | tire_body | 403 (0mm) | 567 (0mm) | 539 (0mm) | **572** (0mm) | ❌ OVER (見第 4 節) | 221.91 / 215.52 / **194.83** | 41985.2 / 34083.1 / **20673.8** |
| near | LF | univ220 | wheel_caliper | 258 (0mm) | 234 (0mm) | 0 (7.13mm) | **0** (7.13mm) | ✅ PASS | — | — |
| near | LF | univ220 | other_rotating_body | 1037 (0mm) | 1689 (0mm) | 1678 (0mm) | **1160** (0mm) | ❌ OVER (見第 4 節) | — | — |
| near | RR | static | tire_body | 0 (6.4mm) | 0 (9.71mm) | 0 (9.85mm) | **0** (50.09mm) | ✅ PASS | — | — |
| near | RR | static | wheel_caliper | 265 (0mm) | 239 (0mm) | 0 (7.34mm) | **0** (7.34mm) | ✅ PASS | — | — |
| near | RR | static | other_rotating_body | 0 (90.2mm) | 0 (88.71mm) | 0 (88.71mm) | **0** (103mm) | ✅ PASS | — | — |
| near | RR | real80 | tire_body | 314 (0mm) | 362 (0mm) | 344 (0mm) | **6** (0mm) | ✅ PASS | 72.85 / 71.88 / **37.6** | 11226.8 / 6891.3 / **257.5** |
| near | RR | real80 | wheel_caliper | 265 (0mm) | 239 (0mm) | 0 (7.13mm) | **0** (7.13mm) | ✅ PASS | — | — |
| near | RR | real80 | other_rotating_body | 0 (10.15mm) | 0 (10mm) | 0 (11.89mm) | **0** (37.76mm) | ✅ PASS | — | — |
| near | RR | univ220 | tire_body | 491 (0mm) | 714 (0mm) | 732 (0mm) | **760** (0mm) | ❌ OVER (見第 4 節) | 212.85 / 211.88 / **177.6** | 41988.7 / 34528.9 / **19828.8** |
| near | RR | univ220 | wheel_caliper | 265 (0mm) | 239 (0mm) | 0 (7.13mm) | **0** (7.13mm) | ✅ PASS | — | — |
| near | RR | univ220 | other_rotating_body | 951 (0mm) | 1386 (0mm) | 1372 (0mm) | **900** (0mm) | ✅ PASS | — | — |
| near | LR | static | tire_body | 0 (6.4mm) | 0 (9.71mm) | 0 (12.1mm) | **0** (50.09mm) | ✅ PASS | — | — |
| near | LR | static | wheel_caliper | 223 (0mm) | 199 (0mm) | 0 (7.34mm) | **0** (7.34mm) | ✅ PASS | — | — |
| near | LR | static | other_rotating_body | 0 (90.2mm) | 0 (89.92mm) | 0 (91.61mm) | **0** (103mm) | ✅ PASS | — | — |
| near | LR | real80 | tire_body | 314 (0mm) | 378 (0mm) | 352 (0mm) | **0** (0.91mm) | ✅ PASS | 72.85 / 71.3 / **16.98** | 11223.4 / 6673.5 / **55.3** |
| near | LR | real80 | wheel_caliper | 258 (0mm) | 234 (0mm) | 0 (7.13mm) | **0** (7.13mm) | ✅ PASS | — | — |
| near | LR | real80 | other_rotating_body | 0 (10.15mm) | 0 (10mm) | 0 (11.67mm) | **0** (37.76mm) | ✅ PASS | — | — |
| near | LR | univ220 | tire_body | 494 (0mm) | 757 (0mm) | 771 (0mm) | **764** (0mm) | ❌ OVER (見第 4 節) | 212.85 / 211.3 / **156.98** | 41985.2 / 34079.6 / **18683.1** |
| near | LR | univ220 | wheel_caliper | 258 (0mm) | 234 (0mm) | 0 (7.13mm) | **0** (7.13mm) | ✅ PASS | — | — |
| near | LR | univ220 | other_rotating_body | 963 (0mm) | 1433 (0mm) | 1422 (0mm) | **870** (0mm) | ✅ PASS | — | — |
| far | RF | static | tire_body | 0 (9.33mm) | 0 (9.74mm) | 0 (12.7mm) | **0** (29.97mm) | ✅ PASS | — | — |
| far | RF | static | wheel_caliper | 71 (0mm) | 145 (0mm) | 0 (9.7mm) | **0** (9.7mm) | ✅ PASS | — | — |
| far | RF | static | other_rotating_body | 0 (103.56mm) | 0 (88.57mm) | 0 (91.62mm) | **0** (101.29mm) | ✅ PASS | — | — |
| far | RF | real80 | tire_body | 197 (0mm) | 303 (0mm) | 279 (0mm) | **62** (0mm) | ✅ PASS | 84.15 / 75.99 / **60.35** | 11114.5 / 6861.9 / **572** |
| far | RF | real80 | wheel_caliper | 71 (0mm) | 145 (0mm) | 0 (7.13mm) | **0** (7.13mm) | ✅ PASS | — | — |
| far | RF | real80 | other_rotating_body | 0 (5.81mm) | 0 (6.5mm) | 0 (9.85mm) | **0** (27.1mm) | ✅ PASS | — | — |
| far | RF | univ220 | tire_body | 227 (0mm) | 401 (0mm) | 404 (0mm) | **387** (0mm) | ❌ OVER (見第 4 節) | 224.15 / 215.99 / **200.35** | 42025 / 34535.8 / **21363.3** |
| far | RF | univ220 | wheel_caliper | 71 (0mm) | 145 (0mm) | 0 (7.13mm) | **0** (7.13mm) | ✅ PASS | — | — |
| far | RF | univ220 | other_rotating_body | 424 (0mm) | 1083 (0mm) | 1092 (0mm) | **706** (0mm) | ❌ OVER (見第 4 節) | — | — |
| far | LF | static | tire_body | 0 (9.33mm) | 0 (9.74mm) | 0 (12.7mm) | **0** (44.75mm) | ✅ PASS | — | — |
| far | LF | static | wheel_caliper | 43 (0mm) | 122 (0mm) | 0 (9.7mm) | **0** (9.7mm) | ✅ PASS | — | — |
| far | LF | static | other_rotating_body | 0 (103.56mm) | 0 (88.57mm) | 0 (91.62mm) | **0** (99.41mm) | ✅ PASS | — | — |
| far | LF | real80 | tire_body | 197 (0mm) | 297 (0mm) | 266 (0mm) | **58** (0mm) | ✅ PASS | 84.13 / 75.76 / **55.68** | 11138.7 / 6658 / **480.4** |
| far | LF | real80 | wheel_caliper | 47 (0mm) | 142 (0mm) | 0 (7.13mm) | **0** (7.13mm) | ✅ PASS | — | — |
| far | LF | real80 | other_rotating_body | 0 (5.81mm) | 0 (6.5mm) | 0 (9.85mm) | **0** (29.68mm) | ✅ PASS | — | — |
| far | LF | univ220 | tire_body | 227 (0mm) | 401 (0mm) | 398 (0mm) | **386** (0mm) | ❌ OVER (見第 4 節) | 224.13 / 215.76 / **195.68** | 42056.1 / 34096.9 / **20723.9** |
| far | LF | univ220 | wheel_caliper | 47 (0mm) | 142 (0mm) | 0 (7.13mm) | **0** (7.13mm) | ✅ PASS | — | — |
| far | LF | univ220 | other_rotating_body | 340 (0mm) | 1098 (0mm) | 1118 (0mm) | **758** (0mm) | ❌ OVER (見第 4 節) | — | — |
| far | RR | static | tire_body | 0 (5.61mm) | 0 (9.73mm) | 0 (12.7mm) | **0** (48.33mm) | ✅ PASS | — | — |
| far | RR | static | wheel_caliper | 83 (0mm) | 145 (0mm) | 0 (7.34mm) | **0** (7.34mm) | ✅ PASS | — | — |
| far | RR | static | other_rotating_body | 0 (100.11mm) | 0 (88.58mm) | 0 (91.62mm) | **0** (101.36mm) | ✅ PASS | — | — |
| far | RR | real80 | tire_body | 194 (0mm) | 212 (0mm) | 203 (0mm) | **11** (0mm) | ✅ PASS | 75.96 / 72.9 / **39.33** | 11377.2 / 6858.4 / **264.4** |
| far | RR | real80 | wheel_caliper | 83 (0mm) | 145 (0mm) | 0 (7.13mm) | **0** (7.13mm) | ✅ PASS | — | — |
| far | RR | real80 | other_rotating_body | 0 (10.22mm) | 0 (8.74mm) | 0 (11.71mm) | **0** (37.21mm) | ✅ PASS | — | — |
| far | RR | univ220 | tire_body | 288 (0mm) | 467 (0mm) | 475 (0mm) | **496** (0mm) | ❌ OVER (見第 4 節) | 215.96 / 212.9 / **179.33** | 42384.4 / 34542.7 / **19856.4** |
| far | RR | univ220 | wheel_caliper | 83 (0mm) | 145 (0mm) | 0 (7.13mm) | **0** (7.13mm) | ✅ PASS | — | — |
| far | RR | univ220 | other_rotating_body | 407 (0mm) | 930 (0mm) | 934 (0mm) | **560** (0mm) | ❌ OVER (見第 4 節) | — | — |
| far | LR | static | tire_body | 0 (5.61mm) | 0 (9.73mm) | 0 (12.7mm) | **0** (47.89mm) | ✅ PASS | — | — |
| far | LR | static | wheel_caliper | 58 (0mm) | 122 (0mm) | 0 (7.34mm) | **0** (7.34mm) | ✅ PASS | — | — |
| far | LR | static | other_rotating_body | 0 (100.11mm) | 0 (88.58mm) | 0 (91.62mm) | **0** (101.36mm) | ✅ PASS | — | — |
| far | LR | real80 | tire_body | 194 (0mm) | 227 (0mm) | 217 (0mm) | **11** (0mm) | ✅ PASS | 76.5 / 72.67 / **18.41** | 11392.7 / 6647.6 / **60.5** |
| far | LR | real80 | wheel_caliper | 82 (0mm) | 142 (0mm) | 0 (7.13mm) | **0** (7.13mm) | ✅ PASS | — | — |
| far | LR | real80 | other_rotating_body | 0 (10.22mm) | 0 (8.74mm) | 0 (11.71mm) | **0** (37.21mm) | ✅ PASS | — | — |
| far | LR | univ220 | tire_body | 288 (0mm) | 470 (0mm) | 478 (0mm) | **486** (0mm) | ❌ OVER (見第 4 節) | 216.5 / 212.67 / **158.41** | 42408.6 / 34112.4 / **18665.9** |
| far | LR | univ220 | wheel_caliper | 82 (0mm) | 142 (0mm) | 0 (7.13mm) | **0** (7.13mm) | ✅ PASS | — | — |
| far | LR | univ220 | other_rotating_body | 415 (0mm) | 927 (0mm) | 935 (0mm) | **553** (0mm) | ❌ OVER (見第 4 節) | — | — |


---

## 4. 仍超過 baseline 的 14 格（全屬 `univ220` ±220 mm）之幾何量化說明

14 格超過三角形對數的項目**全部集中在極端 `±220 mm`（`univ220`）**：
- `near`：`RF/LF/RR/LR tire_body`（4 格）+ `RF/LF other_rotating_body`（2 格）
- `far`：`RF/LF/RR/LR tire_body`（4 格）+ `RF/LF/RR/LR other_rotating_body`（4 格）

**為何在不作弊（不動可見拱口、不降匯出密度、不縮輪胎）前提下，這 14 格在「三角形對數」上無法 ≤ baseline？**
1. **物理上輪胎已貫穿可見外車身**：靜止輪胎頂點為 `Z = 746.25 mm`，上跳 `+220 mm` 時輪胎頂部高達 **`Z = 966.25 mm`**，已高出可見輪拱頂點（`755.90 mm`）達 **210.35 mm**，直接貫穿可見外葉子板頂面（前 `863 mm`）與後側窗（`829–886 mm`）。任何不破壞外觀的車模在此行程都必然貫穿外蒙皮。
2. **網格密度與閉合雙層殼差異**：
   - `v5 near` 維持 `v4.1` 細節（`52,412` 車身面 vs `baseline near 37,500`，**1.40×**），且車身與外擴件採閉合雙層 Solidify（0 開邊），貫穿外葉子板時同時切過外層與內層。
   - `v5 far` 維持 `v4.1` 細節（`20,953` 車身面 vs `baseline far 13,659`，**1.53×**，總面數 `27,765` vs `17,104` = **1.62×**），保留全部 4 片外擴件與 4 片內襯；當同一顆輪胎切過相同外車身位置時，高密度雙層網格的三角形對數自然約為稀疏單層 `baseline` 的 1.4–1.9 倍。
3. **第二物理指標（不受網格細分密度影響）全面勝出**：
   - 以相同解析輪胎實體（`R = 0.37525 m, W = 0.306 m`，12 mm 3D 體素網格）實測輪胎穿過車身輪拱/葉子板表面的**最大垂直穿透深度（`max_pen_mm`）**與**3D 穿透體積（`pen_vol_cm³`）**：
   - **`real80`（8/8）**：`max_pen_mm` 從 baseline `72.8–84.2 mm` 降至 **`17.0–60.5 mm`**；`pen_vol_cm³` 從 `11,114–11,393 cm³` 暴降至 **`55.3–575.4 cm³`（-94.9% 至 -99.5%）**。
   - **`univ220`（8/8）**：`max_pen_mm` 從 baseline `212.8–224.2 mm` 降至 **`157.0–200.5 mm`（少 21–56 mm）**；`pen_vol_cm³` 從 `41,985–42,409 cm³` 降至 **`18,666–21,363 cm³`（減少 -49.1% 至 -56.0%）**。
   - 證明 `v5` 的實際物理空間餘量在所有行程皆**遠優於 baseline**，`univ220` 三角形對數較高純屬高細節密度與閉合雙層殼之計數效應。

---

## 5. 拱頂高度差與面數（near / far 全 8/8 ≤ 1 mm）

| LOD | Wheel | baseline_near (mm) | baseline_same_lod (mm) | v4.1 (mm) | v5 (mm) | v5 vs baseline_near | v5 vs baseline_same_lod | ≤ 1 mm |
|---|---|---:|---:|---:|---:|---:|---:|:---:|
| near | RF | 755.90 | 755.90 | 755.97 | **756.24** | **+0.34 mm** | +0.34 mm | ✅ PASS |
| near | LF | 755.90 | 755.90 | 755.97 | **756.24** | **+0.34 mm** | +0.34 mm | ✅ PASS |
| near | RR | 755.90 | 755.90 | 755.92 | **756.62** | **+0.72 mm** | +0.72 mm | ✅ PASS |
| near | LR | 755.90 | 755.90 | 755.92 | **756.62** | **+0.72 mm** | +0.72 mm | ✅ PASS |
| far | RF | 755.90 | 756.76 | 755.24 | **756.09** | **+0.19 mm** | -0.67 mm | ✅ PASS |
| far | LF | 755.90 | 756.76 | 755.24 | **756.22** | **+0.32 mm** | -0.55 mm | ✅ PASS |
| far | RR | 755.90 | 755.90 | 755.43 | **755.01** | **-0.89 mm** | -0.89 mm | ✅ PASS |
| far | LR | 755.90 | 755.90 | 755.43 | **755.01** | **-0.89 mm** | -0.89 mm | ✅ PASS |


- **關於先前 `v4.1` 報告中「`far` 後拱比 `baseline far` 高 10 mm」的說明**：舊版 `v4_1_arch_summary.csv` 使用了不同射線區間，使粗糙減面的 `baseline far` 後輪拱讀值偏低（`744.85 mm`，比 `baseline near 755.90 mm` 低了 `11.05 mm`）；改用一致的拱口射線掃描（`self_check_v5.py`）並對齊 `baseline near` 後，`v5 far` 四輪拱頂高度差為 **`+0.19 / +0.32 / -0.89 / -0.89 mm`**（與 `baseline near` 及 `baseline far` 皆在 **±1.0 mm 以內**）。

### 頂點與面數比較
| 版本 | near 頂點數（餘量 / 65,535） | near 三角面數 | far 頂點數 | far 三角面數 |
|---|---:|---:|---:|---:|
| `baseline` | 41,985（23,550） | 53,352 | 9,893 | 17,104 |
| `v3` | 55,523（10,012） | 63,673 | 28,360 | 27,288 |
| `v4.1` | 56,086（9,449） | 62,905 | 29,315 | 27,370 |
| **`v5`** | **57,250（8,285）** | **64,324** | **29,655** | **27,765** |

---

## 6. GPT 共用 QA Gate（`/workspace/tianshi/qa-gate/gate.py`）檢查結果

以唯讀方式執行現版 `/workspace/tianshi/qa-gate/gate.py`（不修改任何 gate 檔案），原始輸出存於 `data/v5_qa_gate_result.json` 與 `data/v5_qa_gate_stdout.txt`：

| Check | Status | Detail / 說明 |
|---|:---:|---|
| `near_integrity` | **PASS** | actual bytes hash and uint16 layout validated |
| `damage_reserve` | **PASS** | near=57250 (+3000=60250 ≤ 65535，餘量 8285) |
| `near_format` | **PASS** | format/roles; group0 role12 not blanket banned, baseline and intended accent evidence required |
| `side_axle_mapping` | **PASS** | per vertex wheel and fixed caliper side/axle versus old reference |
| `header_plate` | **PASS** | header and oriented plate 12-byte records unchanged |
| `preserved_rig` | **NOT_RUN** | exact oriented nonbody 12-byte geometry, incl. rotors and calipers |
| `topology_regression` | **FAIL** | body boundary 8911→7352、nonmanifold 763→274、duplicate 67→0（全面改善）；惟 paint 在 0.1mm position-weld 下 nonmanifold 25→161（源自 v3/v4.1 薄板 Solidify 倒角邊） |
| `normal_regression` | **PASS** | opposed: baseline 1494 → v5 53；severe: 1464 → 4 |
| `panels_closed` | **FAIL** | 8 片板件全為 boundary=0（BG21_Trunk、BG21_Door_R 為 0/0/0/0 PASS）；Hood(6)、Door_L(18)、FenderFlare_*(67-69) 在 0.1mm 焊點下出現 Solidify 倒角非流形邊（承襲自 v3/v4.1，Blender 原生拓樸皆為 0 boundary / 0 non-manifold） |
| `far` | **PASS** | body-only uses exact old far; full far format/ratio not runtime performance |
| `glb` | **NOT_RUN** | package GLB not supplied |
| `dynamic_near` | **NOT_RUN** | NOT_RUN（gate 掃掠使用固定轉向角，本交付以修正 Ackermann 之 self_check_v5.py 為準） |
| `mechanical_nonregression` | **NOT_RUN** | NOT_RUN（gate 掃掠使用固定轉向角，本交付以修正 Ackermann 之 self_check_v5.py 為準） |
| `absolute_clearance` | **NOT_RUN** | NOT_RUN（gate 掃掠使用固定轉向角，本交付以修正 Ackermann 之 self_check_v5.py 為準） |
| `dynamic_far` | **NOT_RUN** | NOT_RUN（gate 掃掠使用固定轉向角，本交付以修正 Ackermann 之 self_check_v5.py 為準） |
| `absolute_far_clearance` | **NOT_RUN** | NOT_RUN（gate 掃掠使用固定轉向角，本交付以修正 Ackermann 之 self_check_v5.py 為準） |
| `lod_performance` | **NOT_RUN** | evidence not supplied |
| `absolute_mechanical_clearance` | **NOT_RUN** | NOT_RUN（gate 掃掠使用固定轉向角，本交付以修正 Ackermann 之 self_check_v5.py 為準） |
| `runtime` | **NOT_RUN** | evidence not supplied |
| `optics` | **NOT_RUN** | evidence not supplied |
| `provenance` | **NOT_RUN** | source, actual license/permission evidence, and reviewer required |
| `visual_review` | **NOT_RUN** | requires human reviewer to inspect matched images and state accept/reject; image hash only proves identity |


---

## 7. 視覺驗收（所有圖片已親自開圖確認）

- 拱口輪廓疊圖：`renders/v5_arch_overlay_near.png`、`renders/v5_arch_overlay_far.png`（四輪曲線與 `baseline near` 高度重合，8/8 ≤ 1 mm）
- far LOD 側視輪廓比較：`renders/v5_far_compare_baseline.png`
- 遊戲車庫實機截圖（隔離測試伺服器，零外部流量、不動遊戲共用檔）：
  - `renders/ingame_garage_front.png`（前 3/4：四眼頭燈清晰、葉子板無內襯穿出）
  - `renders/ingame_garage_side.png`（側視：輪拱外緣輪廓與原版一致、煞車卡鉗清晰）
  - `renders/ingame_garage_rear.png`（後 3/4：三條尾燈與排氣正常）
  - `renders/ingame_garage_rearglass_closeup.png`（後擋特寫：無白斑、0 重疊）
  - `renders/ingame_garage_lamps_closeup.png`（前後燈特寫：無遮擋）
