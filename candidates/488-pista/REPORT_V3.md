# Ferrari 488 Pista (car17) v3 輪拱局部重建與 QA Gate v2 驗證報告

**狀態判定：`488 HOLD`（硬規則與官方車寬／零外傾／不抬輪拱線存在明確幾何規格衝突，詳見 §1、§2 與 §7）**
- 分支：`candidate/488-pista-grok`（基於 v2 `437a6f5` 與 gate 報告 `f1ff6b3`）
- 時間：2026-12-30（UTC+8）
- Near SHA256：`429a376500a0d09b4b405a63bbc4288d97a312367c59666192d6c4dbb0a3684a`（55,614 頂點 / 76,472 面，碰撞預留 +9,921 >= 3,000）
- Far SHA256：`f7e380bab2466cea721dc747d8d8037e6f1a384f4c62768ebc5e60505b1b71b2`（12,295 頂點 / 20,933 面，index ratio = 0.2737 <= 0.60）
- 私有備份（不在 repo）：`/workspace/tianshi/488-pista/private-handoff/`
  - `ferrari_488_pista_v3_near.blend`：`8116e33c6383197cba425e2411d8d580baed06117aa9186b7b1d2b84516613f5`
  - `ferrari_488_pista_v3_near.glb`：`6afbf651930c7c426d5ca5114f0c4a17a63fcebd12dd8269ead71af46cabf020`
  - `ferrari_488_pista_v3_far.glb`：`3afa9fbe39ca64f80b829f26c144620e1502446573f7e7c0372592876abc7410`
- QA Gate v2 套件驗證：`/workspace/tianshi/qa-gate-v2/vehicle-source-qa-gate-v2-source-only.zip` SHA256 = `84d907ad779634ef7d5ffba4abb26e3387fcab5d7812fe09c59defcc8903a0b9`（符合 `84d907ad...0b9`）。

---

## 1. 官方規格核對（Spec Check — 官方數據 vs 工程推算明確分列）

### 1.1 官方公布數據（Official Published Values，來源：Ferrari.com / Wheel-Size.com）
| 項目 | 前輪（Front） | 後輪（Rear） | 備註 |
|---|---|---|---|
| 原廠配胎 | **245/35 ZR20 95Y** | **305/30 ZR20 103Y** | 488 Pista 標準配胎 |
| 原廠輪圈規格與 ET | **9J × 20 ET44**（範圍 42–46 mm） | **11J × 20 ET38**（範圍 36–40 mm） | 註：原廠公布輪距已量至輪胎中心線（已含 ET） |
| 原廠輪距（Track） | **1679 mm**（半距 839.5 mm） | **1649 mm**（半距 824.5 mm） | 中心線間距 |
| 官方車寬（不含後視鏡） | **1975 mm**（半寬 **987.5 mm**） | **1975 mm**（半寬 **987.5 mm**） | 整體葉子板外緣上限 |

### 1.2 工程計算與模型對比（Engineering Estimates vs Model）
| 位置 | 真車胎面最外側 `|x|`（`track/2 + width/2`） | 真車葉子板剩餘餘裕（至 `987.5 mm`） | 模型胎面最外側 `|x|` | 原版 / v2 `role 1` 內折唇邊 `|x|` | v3 局部外滾後 `role 1` 唇邊 `|x|` |
|---|---|---|---|---|---|
| 前輪（245 mm） | `839.5 + 122.5 = 962.0 mm` | **+25.5 mm**（唇邊覆蓋胎面） | **959.0 mm**（`|hx|=836.45`） | 925.3–958.0 mm（**縮在胎面內側**） | **987.0 mm**（小於官方半寬 987.5 mm，拱高 +0.0 mm） |
| 後輪（305 mm） | `824.5 + 152.5 = 977.0 mm` | **+10.5 mm**（唇邊覆蓋胎面） | **974.0 mm**（`|hx|=821.45`） | 949.5–962.0 mm（**縮在胎面內側**） | **987.0 mm**（小於官方半寬 987.5 mm 與原後翼 994.5 mm，拱高 +0.0 mm） |

**規格核對結論**：
- 原車模型與 v2 之所以在壓縮時撞到 `role 1`，是因為模型的 `role 1` 輪拱內折翻邊（return flange）向內縮至 `925–958 mm`（前）與 `949–962 mm`（後），位於輪胎胎面（`959 / 974 mm`）正上方內側；而真車葉子板唇邊確實位於胎面外側且整體寬度在 `987.5 mm` 內。
- **將 `role 1` 內折唇邊局部滾邊外移至 `|x| = 987.0 mm`（不抬高輪拱線 `z`、不超寬、不誇張爆龜）完全符合 Ferrari 488 Pista 官方車寬 1975 mm 規格。**

---

## 2. 輪拱與內襯局部重建（v3 成果與幾何衝突證明）

- **已修復**：
  1. `role 1` 輪拱內折唇邊局部平滑外滾至 `|x| = 987.0 mm`（嚴格 <= 官方半寬 `987.5 mm`，可見輪拱上緣高度 `z` 變動 = **0.0 mm**）。
  2. `role 4 / role 5` 內輪罩內縮至 `x_in = 0.490 m`（前）/ `0.590 m`（後），並以局部 `role 1` 外皮高度減 `18 mm` 作為嚴格天花板（`z <= role1_z - 0.018 m`），**實機截圖確認 0 穿漆（無黑色內襯凸出白色葉子板）**。
  3. 靜態 rest clearance：前輪 `+13.52 → +19.12 mm`，後輪（305 mm）`+13.17 → +19.21 mm`；旋轉胎 vs 固定卡鉗干涉（`rotVsCal`）：原版 `122–127` → v3 **`0`**。
- **為何無法在不違反硬規則下達到 `±50 mm × 0.52 rad Ackermann = 0`（HOLD 規格衝突證明）**：
  - **衝突 A（外傾 0° + 34.95° Ackermann + +50 mm 壓縮 vs 官方 1975 mm 車寬）**：在固定輪心 `|hx| = 836.45 mm`、固定胎半徑 `R = 345.0 mm`、固定胎寬 `245 mm`、0° 外傾下，前輪於 `+50 mm` 壓縮（輪心 `z = 395 mm`）＋ `34.95°` 內輪 Ackermann 轉向時，胎肩外側在輪拱唇高度 `z = 702–724 mm` 處會掃出至 **`|x| = 1003.3–1017.5 mm`**，超出官方半寬 `987.5 mm` 達 **`15.8–30.0 mm`**。真車係靠動態負外傾（`-1.2° → -2.5°`）、圓弧胎肩與漸進限位塊避免擦撞。
  - **衝突 B（固定輪拱線高度 vs +50 mm 壓縮）**：原車前/後葉子板 `role 1` 頂面就在 `z = 740–765 mm`，而 `+50 mm` 壓縮時胎頂直達 `z = 740.0 mm`；若將 `role 4/5` 內襯硬抬至 `z >= 805 mm`，內襯會直接**穿透白色葉子板外皮**（已在實機截圖抓出並回退修正）。因此在不抬輪拱線、不穿漆、不改外傾、不超寬 1975 mm、不縮短行程的前提下，`+50 mm` 極端壓縮與內襯/唇邊的殘餘干涉屬**數學與幾何上的硬規格衝突**。

---

## 3. 自驗掃描實測表（Original vs v3，CSV：`qa/sweep_original_vs_candidate.csv`）

| 模型 / LOD | 輪組 | 胎寬 (mm) | Rest 間隙 (mm) | 寫實 `[-50, +50] mm` 最小間隙 | 寫實碰撞姿態數 | 通用 `[-220, +220] mm` 碰撞姿態數 | 轉動胎 vs 卡鉗 | 左右分離 |
|---|---|---:|---:|---:|---:|---:|---:|:---:|
| Original Near | g1/g2 (前) | 246.9 | +13.52 | -65.62 mm | 48 / 63 | 158 / 203 | 122 / 127 | True |
| Original Near | g3/g4 (後) | 246.9 | +13.17 | -36.77 mm | 4 / 9 | 14 / 29 | 122 / 127 | True |
| **v3 Near** | **g1/g2 (前)** | **245.0** | **+19.12** | **-41.27 mm** | **28 / 63** | **98 / 203** | **0** | **True** |
| **v3 Near** | **g3/g4 (後)** | **305.0** | **+19.21** | **-30.72 mm** | **4 / 9** | **14 / 29** | **0** | **True** |
| Original Far | g1/g2 (前) | 246.9 | +11.51 | -59.00 mm | 50 / 63 | 160 / 203 | 0 | True |
| Original Far | g3/g4 (後) | 243.9 | +11.15 | -38.78 mm | 4 / 9 | 14 / 29 | 0 | True |
| **v3 Far** | **g1/g2 (前)** | **245.0** | **+17.51** | **-41.90 mm** | **28 / 63** | **98 / 203** | **0** | **True** |
| **v3 Far** | **g3/g4 (後)** | **305.0** | **+17.41** | **-31.97 mm** | **4 / 9** | **14 / 29** | **0** | **True** |

---

## 4. 法線、六片獨立閉合鈑件與 Far `role 6` 修復

1. **`normal_regression`（項 3）**：針對移動過的 `role 1/4/5` 頂點重算面積加權平滑法線，並修正 `g0`（不含 `role 28`）反向繞序面；反向法線總數由 **原版 30（嚴重 30）/ v2 51（嚴重 39）→ v3 `0`（嚴重 `0`）**，**PASS**。
2. **六片獨立可拆鈑件真流形（項 4）**：於 `export_private_handoff.py` 改採單層 `role 1` 外皮去重、非流形邊與蝴蝶結頂點裁剪、BFS 一致繞序與嚴格封閉厚化，經 `qa-gate-v2` `gate.panel_check`（0.1 mm 焊接精度）驗證 **6/6 全部 `0 / 0 / 0 / 0`**（`boundary=0, nonmanifold=0, same_direction_twice=0, degenerate=0`）→ **`panels_closed: PASS`**。同時確認 `.bin` 內 `body` 非流形邊維持原版 `2`（**0 條新增非流形邊**）。
3. **Far `role 6` 慣例核對與修復（項 5）**：實測原版 `far17-far.bin` 四輪皆含 `role 6`（輪心蓋／螺絲：`[3, 6, 7, 10, 11, 16]`）；v2 因 55 mm 網格壓塌而遺失 `role 6`。v3 改以 `8 mm` 細網格保留 `g1..g4` 的 `role 6`，四輪均含 `[3, 6, 7, 10, 11]`，**`far` 與 `far_ratio (0.2737)` 皆 PASS**，且 manifest SHA256 與 format report 完全一致。

---

## 5. QA Gate v2 逐項結果表（對比 GPT `488-fresh-aggregate.json` v2 基線）

| Gate v2 項目 | v2 基線（`488-fresh-aggregate.json`） | **v3 結果** | v3 實測數據 |
|---|:---:|:---:|---|
| `near_integrity` | PASS | **PASS** | uint16，SHA256 驗證通過 |
| `damage_reserve` | PASS | **PASS** | 55,614 頂點，剩餘 +9,921（上限 62,535） |
| `near_format` | PASS | **PASS** | 0 錯誤，role 12 僅於固定卡鉗與引擎蓋裝飾 |
| `side_axle_mapping` | PASS | **PASS** | g1–g8 全數 0 錯邊、0 錯軸 |
| `header_plate` | PASS | **PASS** | header `[1.325, 1.325, 0.345]` 與 `role 28` 逐位元一致 |
| `topology_regression` | PASS | **PASS** | paint/body nonmanifold = 2（與原版一致，0 新增），glass = 0 |
| `normal_regression` | **FAIL** (51 / 39 severe) | **PASS** | **0 opposed / 0 severe**（優於原版 30 / 30） |
| `far` | **FAIL** (缺 role 6) | **PASS** | 0 錯誤，四輪皆含 `role 6`，`index_ratio = 0.2737` |
| `far_ratio` | PASS (0.2735) | **PASS** | `0.2737 <= 0.60` |
| `panels_closed` | **FAIL** (332–3,187 nonmanifold) | **PASS** | 6/6 鈑件全數 `boundary=0, nonmanifold=0, same_dir=0, degen=0` |
| `dynamic_near` | FAIL (200/320) | **FAIL** | 96/144（舊保底網格；`new_contact_poses=0`，卡鉗 0 撞；幾何衝突見 §2） |
| `absolute_clearance` | FAIL (200/320) | **FAIL** | 96/144（`tireKnuckle=0, bodyKnuckle=0, wheelKnuckle=0`） |
| `dynamic_far` | FAIL (200/320) | **FAIL** | 96/144（`new_contact_poses=0`，卡鉗 0 撞） |
| `absolute_far_clearance` | FAIL (200/320) | **FAIL** | 96/144（`tireKnuckle=0, bodyKnuckle=0, wheelKnuckle=0`） |
| `source_profile` | PASS | **NOT_RUN** | 本機無 `fleet-specs.json` / `fleet-racing.mjs` 檔案 |
| `mechanical_nonregression` / `far_mechanical` | PASS (0/144) | **NOT_RUN** | v2 gate 依賴 `source_profile`；自驗 24 步旋轉確認卡鉗 0 撞 |
| `lod_performance` (GPU) | NOT_RUN | **NOT_RUN** | 依指示標記（v2 無 collector） |
| `optics` | NOT_RUN | **NOT_RUN** | 依指示標記（v2 無 collector） |
| `far_runtime` (far-capture) | NOT_RUN | **NOT_RUN** | 依指示標記（v2 無 collector；已用隔離腳本實機截圖確認） |
| `runtime` / `visual_review` / `provenance` | NOT_RUN | **NOT_RUN** | 已附隔離車庫 Near & Far 實機截圖（0 錯誤、ws 已阻斷） |

---

## 6. 隔離實機載入與 Bit-Identical 重建驗證

- **`accept_488_pista.sh`**：**PASS**（`car17-near.bin` 與 `far17.bin` 100% bit-identical 重建，未觸碰任何共用／受保護檔案）。
- **隔離 Near 車庫載入**（`ws` 阻斷）：`errors: []`，`Start-17.bin: 200`；截圖：
  - `candidates/488-pista/images/garage_v3/ingame_rot1.png`（前 3/4，白漆葉子板乾淨無穿漆、LED 頭燈清晰、Pista 輪圈與紅卡鉗正常）
  - `candidates/488-pista/images/garage_v3/ingame_rot3.png`（後 3/4，雙圓尾燈、第三煞車燈、GTE 擴散器、`EW-4287` 車牌正常）
- **隔離 Far LOD 載入**（臨時複製站注入 `Mesh-3.bin` 並強制 Far LOD，`ws` 阻斷）：`errors: []`，`forcedFarLod: true`，`farFramesRendered: 8`；截圖：
  - `candidates/488-pista/images/garage_far_v3/far_rot4_sideL.png`

---

## 7. HOLD 結論與後續建議

本版 v3 已將所有可修結構性缺陷（**`normal_regression` 歸零、Far `role 6` 補齊、6 片獨立鈑件真流形 `0/0/0/0`、`role 1` 唇邊依官方 1975 mm 車寬外滾、實機 0 穿漆**）全數修復並通過 `accept_488_pista.sh`。唯因「固定輪拱高度＋0° 外傾＋官方 1975 mm 車寬上限＋`±50 mm × ±34.95°` 同步掃描」存在上述 §2 的**數學與幾何硬規格衝突**，`dynamic_near/far` 與 `absolute_clearance` 無法在不破壞硬規則下歸零，故本版明確標記為 **`488 HOLD`**，請 GPT／主控端確認是否允許（a）於物理/控制器端對壓縮行程導入真車動態負外傾（`-1.2° → -2.5°`）或漸進限位，或（b）核准寫實驗證行程上限。