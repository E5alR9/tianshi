# KAIRO S6 TA（車位 20）v2-clean 零交疊精修與完整自驗報告

- **車位 / 車名**：正式版車位 `20` — `KAIRO S6 TA`（寬體計時賽版，非普通 S6；ID 不變）
- **候選分支**：`candidate/kairo-s6-ta-grok`（未動 `main`、`gh-pages`、共用物理或共用封包 `Start-20.bin` / `Mesh-4.bin` / `packages.js` / `index.html`）
- **執行日期**：2026-12-30（UTC+8）
- **對應驗收標準**：`/workspace/tianshi/ACCEPTANCE.md`（含 2026-12-30 18:03 新增「交件自驗標準」全項）

---

## 1. v1 交疊根因定位與 v2 修正摘要

在 v1（commit `4b5119a9`）中，GPT / Dot 抽查發現新增零件與既有幾何互相交疊。我們使用 `candidates/kairo-s6-ta/tools/geometry.c` 對 v1 進行全物件對 BVH 三角形交錯檢測，定位出全部 95 組交疊根因並於 v2 徹底清除：

1. **輪組多餘新增件（v1 錯誤）**：原車輪網格本身已含完整 `Chrome`、`Forged alloy` 輻條與 `Satin black` 煞車盤；v1 額外塞入 `Wheel_*_Brake_Rotor`、`Wheel_*_Lugs_Lip`、`Wheel_*_Center_Cap` 直接穿透既有輪組。**v2 修正**：移除所有重複新增輪組零件，僅保留既有輪組、平滑修正胎面外徑至 header 輪徑（`≤ 688.00 mm`）並修復左側車輪法線繞序。
2. **燈組多餘新增件（v1 錯誤）**：原車頭燈反光杯／LED 與車尾中置雨燈（`Tail LED` at `Y=2.44..2.46, Z=0.132..0.150`）空間緊密，v1 疊加透鏡框、定位燈與雨燈座導致穿插。**v2 修正**：移除穿插外加燈件，完整保留原車頭尾燈與雨燈且零遮擋。
3. **車身接縫條與強制拆件（v1 錯誤）**：v1 額外疊加 `Body_Panel_Seams` 穿透車殼並將 `Body` 沿共邊拆開產生共邊接觸對。**v2 修正**：遊戲 `.bin` 保留完整乾淨的 `Body_Main`（`g0`），不疊加穿透接縫條；另因引擎尚無車身板件脫落機制（屬於 Dot 範圍），獨立封閉可拆板件**僅建立於私人 `.blend` / `.glb`**。
4. **內裝與車身底板／腰線平台交疊（v1 錯誤）**：實測原車 `Body_Main` 在座艙區內於 `Z = 0.272 m` 有平坦底板（2 面 `role 3`），於 `Z = 0.7923..0.825 m` 有水平腰線平台，玻璃與車頂則均高於 `Z = 1.0849 m`。**v2 修正**：將原創賽車內裝（浴盆、碳纖中控與椅背、雙桶椅、`role 12` 固定橘紅四點式安全帶、儀表台、方向盤與方向機柱、排檔／手煞／踏板、數位遙測 `role 8`、上防滾架與頭枕）嚴格建置於已驗證的淨空帶（下艙 `Z = 0.278..0.750 m`、上艙 `Z = 0.855..1.005 m`），各子件間距 `≥ 3 mm`，距車身底板 `≥ 6 mm`、距腰線 `≥ 15 mm`、距玻璃 `≥ 75 mm`。

**v2 BVH 全件交疊檢測結果**：
- 新增零件 vs 既有零件：**0 組交疊（0 三角形交錯）**
- 新增零件 vs 新增零件：**0 組交疊（0 三角形交錯）**
- 玻璃（`role 2`，1,824 面）vs 內裝（`role 18`，1,040 面）：**0 交錯、0 共面**

### 1.1 遠景輪圈碰撞回歸修正

前一版（5855d7b）的 far rotating_rim_body 交錯三角對總數高於原版（classic 6,489 → 12,451；rigid 70,099 → 70,529）。依本次允許的方式，far 的 g1–g4 僅輪圈（非輪胎 role 10）改用原版遠景輪圈（取自 candidates/kairo-s6-ta/fixed/far20.bin，其中輪圈與原版逐位元相同），保留原有圓形輪圈與輻條。為了與重建後的遠景車身及卡鉗取得足夠間隙，這 4 個遠景輪圈以各自輪心為中心，將 Y／Z 向半徑縮小 3%，並向車外側平移 8 mm。直接套用未調整的原版遠景輪圈仍會超標，因此加入此小幅調整。

其餘遠景車身、輪胎與卡鉗仍由新 near 重建，與前一版相同；near 完全不變。私人 .blend / .glb 保存近景主模型與 6 件獨立板件，本次未變更；遠景轉換設定記錄於建置腳本及 export_settings.json 的 far_rim_source。

**修正後全部 16 列的碰撞姿態數與交錯三角對總數均 ≤ 原版。**

---

## 2. 產出檔案、頂點／面數與 SHA256 清單

### 2.1 公開候選檔案（已提交至 `candidate/kairo-s6-ta-grok`）

| 檔案路徑 | 大小 (bytes) | 頂點數 | 三角形數 | 索引型別 | SHA256 |
|---|---:|---:|---:|---|---|
| `candidates/kairo-s6-ta/v2-clean/car20.bin` | 751,232 | 40,611 | 43,980 | `uint16` | `2665db8958bee1f8c1727c5bd877a7518391c08cf1406f87c04209aec57308e9` |
| `candidates/kairo-s6-ta/v2-clean/far20.bin` | 177,608 | 10,142 | 9,314 | `uint16` | `bbc10067db1a9bb6465ab54122c6f3dff80e45c9952492cf59cd2a37c760ad13` |
| 原版對照 `audit/extracted/near.bin` | 731,996 | 39,771 | 42,454 | `uint16` | `43307021a29febb14df6442cf55cfc2c9ef4a9d906a922150771afe58ea1f904` |
| 原版對照 `audit/extracted/far.bin` | 161,666 | 7,258 | 12,425 | `uint16` | `2a5b8cecca2e246a772e97622fed26c72a9d785d0f743e8b86f90b8ead8a8fea` |

### 2.2 私人原檔備份（未提交至 Git，位於 `/workspace/tianshi/private-handoff/kairo-s6-ta/v2-clean/`）

> **私人原檔，未確認公開授權。**

| 檔案名稱 | SHA256 |
|---|---|
| `KAIRO-S6-TA-v2.blend` | `4095decbee0bf9465703cc3120f722732c29d7a884abdd0e85c5b585688cc587` |
| `KAIRO-S6-TA-v2.glb` | `478f55af69ec93bee0d1cb57d6b65049a76ff0b8377b470ba52121150648d28a` |
| `README.md` | `ccf6b74e8b3640a83723f246e04b28741ca94c0760532139e71455203f5c21b3` |

### 2.3 私人原檔限定之 6 件封閉獨立板件（`04_Detachable_Panels_Private`）

因《天駛》引擎目前尚無板件脫落機制（屬 Dot 範圍），此 6 件獨立板件**僅存在於私人 `.blend` / `.glb`**，並已以 `Solidify (4 mm, filled rim)` 實測為完全封閉流形（`open_boundary_edges = 0`）：

| 板件名稱 | 頂點數 | 面數 | 開放邊數 (open edges) | 封閉判定 |
|---|---:|---:|---:|---|
| `Panel_Hood` | 636 | 1,096 | 0 | 通過（封閉） |
| `Panel_Door_L` | 322 | 535 | 0 | 通過（封閉） |
| `Panel_Door_R` | 322 | 535 | 0 | 通過（封閉） |
| `Panel_Trunk` | 368 | 600 | 0 | 通過（封閉） |
| `Panel_Front_Bumper` | 332 | 526 | 0 | 通過（封閉） |
| `Panel_Rear_Bumper` | 660 | 978 | 0 | 通過（封閉） |

---

## 3. 幾何、格式與 5 大踩坑項目自驗表

| 檢核項目 | 標準 | v2 NEAR 實測 | v2 FAR 實測 | 判定 |
|---|---|---|---|---|
| 座標與左右對映 | `+X` 左、`-Y` 前、`+Z` 上，僅重映標籤不鏡射 | `lr_asym = 0.00 mm`，`g1/g3/g5/g7` 於 `-X`、`g2/g4/g6/g8` 於 `+X` | `lr_asym = 0.00 mm`，分組一致 | 通過 |
| Header 參數 | `(1.315, 1.305, 0.344)` 不變 | `(1.315, 1.305, 0.344)` | `(1.315, 1.305, 0.344)` | 通過 |
| 輪胎外徑（`role 10`） | `≤ 688.00 mm`（貼齊 header 688.00 mm） | `687.94 mm`（g1~g4 全一致） | `687.89 mm`（g1~g4 全一致） | 通過 |
| 輪拱開口高度 | 不得上抬輪拱頂（原 710.0 mm）且不得壓低開口 | 前 `691.0 mm` / 後 `691.5 mm`（與原版 bit-exact 一致） | 前 `691.0 mm` / 後 `691.5 mm`（與原版 bit-exact 一致） | 通過 |
| 索引 / 零法線 / 退化面 / 填補位 | 均須為 0 | `bad=0, zeroN=0, degen=0, pad=0` | `bad=0, zeroN=0, degen=0, pad=0`（修復原版 far 65 零法線） | 通過 |
| `role 12` 旋轉零件禁用 | `g1~g4` 必須為 0 | `0`（僅固定件 `g0` 裝飾／安全帶與 `g5~g8` 卡鉗） | `0`（僅 `g0` 與 `g5~g8` 卡鉗） | 通過 |
| 坑 1：禁止頂點群聚量化／合併 | `merge_threshold_mm = 0.0`（`< 0.1 mm`） | `0.0 mm`（未啟用群聚量化） | `0.0 mm` | 通過 |
| 坑 2：玻璃與內裝不可交疊共面 | `0` 交錯 | `0` 交錯（玻璃 1,824 面 vs 內裝 1,040 面） | FAR 不含內裝，`0` 交錯 | 通過 |
| 坑 3：`far` 由新 `near` 重建 | 乾淨 `uint16` | — | 車身、輪胎與卡鉗由 v2 near 重建；僅遠景輪圈依本次允許沿用並微調原版遠景輪圈，10,142 頂點 uint16 | 通過（具說明之例外） |
| 坑 4：車牌 `role 28` | 與原版 bit-identical | `True`（8 verts / 4 tris 完全逐位元相同） | `True`（完全逐位元相同） | 通過 |
| 坑 5：`near` 頂點下限 | `≥ 3,000` 頂點 | `40,611` 頂點（`uint16`） | `10,142` 頂點（`uint16`） | 通過 |
| 新增零件交疊數 | 必須為 `0` | `0`（BVH 全對驗證） | `0` | 通過 |
| 全域材質與共用封包 | 不新增全域材質，不動共用檔 | 僅使用既有 `coach.frag` roles；共用檔未改 | 同左 | 通過 |

---

## 4. 原版 vs v2 動態掃描實測對照表（NEAR 與 FAR 全測）

使用既有工具 `candidates/kairo-s6-ta/tools/sweep.py` + `geometry.c`，針對**轉向（±0.52 rad Ackermann）、懸吊行程（`rigid` 前 -46.81..+173.19 mm / 後 -42.95..+177.05 mm 與 `classic` -72..+105 mm）、輪胎旋轉（0°/45°/90°）**進行全姿態掃描；完整逐姿態資料存於 `candidates/kairo-s6-ta/v2-clean/v2_sweep_compare.csv`。

### 4.1 NEAR 動態掃描對照（原版 vs v2）

| 測試模式與配對 | 測試姿態數 | 原版碰撞姿態數 | v2 碰撞姿態數 | 原版交錯三角對總數 | v2 交錯三角對總數 | 比較結果 |
|---|---:|---:|---:|---:|---:|---|
| `near / classic / tire_body` | 448 | 448 | **448** | 202,329 | **196,703** | **下降（-2.8%）** |
| `near / classic / rotating_rim_body` | 448 | 448 | **448** | 28,062 | **28,062** | **持平（通過）** |
| `near / classic / rotating_wheel_caliper` | 448 | 448 | **448** | 93,288 | **93,288** | **持平（通過）** |
| `near / classic / caliper_body` | 400 | 118 | **118** | 2,926 | **2,926** | **持平（通過）** |
| `near / rigid / tire_body` | 528 | 528 | **528** | 297,698 | **291,865** | **下降（-2.0%）** |
| `near / rigid / rotating_rim_body` | 528 | 528 | **528** | 176,179 | **176,179** | **持平（通過）** |
| `near / rigid / rotating_wheel_caliper` | 528 | 528 | **528** | 110,088 | **110,088** | **持平（通過）** |
| `near / rigid / caliper_body` | 480 | 104 | **104** | 2,374 | **2,374** | **持平（通過）** |

### 4.2 FAR 動態掃描對照（原版 vs v2）

| 測試模式與配對 | 測試姿態數 | 原版碰撞姿態數 | v2 碰撞姿態數 | 原版交錯三角對總數 | v2 交錯三角對總數 | 比較結果 |
|---|---:|---:|---:|---:|---:|---|
| `far / classic / tire_body` | 448 | 448 | **448** | 123,199 | **101,632** | **下降（-17.5%）** |
| `far / classic / rotating_rim_body` | 448 | 448 | **430** | 6,489 | **6,326** | **下降（-2.5%）** |
| `far / classic / rotating_wheel_caliper` | 448 | 448 | **448** | 12,855 | **11,749** | **下降（-8.6%）** |
| `far / classic / caliper_body` | 400 | 94 | **50** | 462 | **454** | **下降（-1.7%）** |
| `far / rigid / tire_body` | 528 | 528 | **528** | 183,588 | **148,935** | **下降（-18.9%）** |
| `far / rigid / rotating_rim_body` | 528 | 528 | **510** | 70,099 | **59,678** | **下降（-14.9%）** |
| `far / rigid / rotating_wheel_caliper` | 528 | 528 | **528** | 15,207 | **13,941** | **下降（-8.3%）** |
| `far / rigid / caliper_body` | 480 | 64 | **26** | 334 | **232** | **下降（-30.5%）** |

### 4.3 卡鉗與左右對稱檢查
- `g5`（右前 `-X`）、`g6`（左前 `+X`）、`g7`（右後 `-X`）、`g8`（左後 `+X`）全部位於正確側別，`near` 與 `far` 均保留 `role 12` 固定橘紅塗裝。
- 隔離車庫實機將車漆切換為藍色並強制輪胎旋轉 90°（`v2_near_blue_spin90.png` / `v2_far_blue_spin90.png`），實眼確認卡鉗**不隨車輪旋轉、不隨車漆變色**。
- 左右對稱度：`g0` 車身烤漆左右邊界差 `0.00 mm`，四輪軸心與外徑左右完全一致。

---

## 5. 遊戲實景隔離驗證（`v2_game_test.cjs`）

於本機隔離靜態伺服器載入真實遊戲車庫頁面，封鎖所有外部網路與 WebSocket（`blocked` 僅紀錄外部連線並阻斷），動態掛載 v2 `car20.bin`（`40,611` 頂點）與 `far20.bin`（`10,142` 頂點）：
- **JS Console Errors / Page Errors**：`0`
- **HTTP Errors (`≥ 400`)**：`0`
- **實機截圖目視檢查**（存於 `candidates/kairo-s6-ta/v2-clean/renders/`）：
  - `compare_near_v2.png`：前 3/4、正側、後 3/4 畫面乾淨；頭尾燈亮度正常無透鏡遮擋；車牌 `LV-7619` 與原版一致；透過深色玻璃可見乾淨無交疊的賽車內裝。
  - `compare_far_v2.png`：v2 `far` 輪胎保持圓潤、銀色鋁圈清晰，且前葉子板三道通風槽較原版 `far` 更乾淨無破面。
  - `caliper_verify_v2.png`：藍漆 + 輪轉 90° 下，`near` 與 `far` 卡鉗均維持固定橘紅且位置不動。

---

## 6. 尚未解決與誠實揭露事項

1. **原車既有底盤幾何碰撞**：原車在極端轉向／懸吊行程下即存在輪胎、輪圈與內輪拱襯板的交錯。v2 沒有變更 header、輪心、車高或輪拱，因此這些既有干涉仍未完全消除。
2. **個別姿態的交錯三角對增加**：本次以 16 列各分類的碰撞姿態數與交錯三角對總數判定，16 列全部通過。但 7,616 筆逐姿態紀錄中，仍有 1,615 筆候選的交錯三角對數高於原版，其中 0 筆是原版無交錯、候選有交錯的紀錄；細節見 v2_sweep_compare.csv 的 regression 欄。若要求每一個姿態都不得增加，則尚未完全滿足。
3. **遠景輪圈的小幅調整**：遠景輪圈半徑縮小 3%、向外平移 8 mm，與近景輪圈並非完全同尺寸；遊戲截圖中輪圈仍圓潤，輻條與卡鉗可見。遠景卡鉗沿用前一版 v2 的縮小版本。
4. **車身獨立板件脫落機制**：引擎目前尚無板件脫落系統（屬 Dot 範圍），遊戲 .bin 維持整體 g0 車身；6 件封閉獨立板件僅存於私人 .blend / .glb。原車遊戲網格本體並非每一片板件都封閉。
5. **驗收範圍**：隔離車庫載入無誤不等於最終驗收，仍待 Dot 抽驗與整合。未新增共用封包或全域材質。

---

## 7. 其他交付檔案 SHA256

匯出設定見 export_settings.json。下列清單另存於同目錄 SHA256SUMS（不含報告本身，避免循環相依）。

| 檔案（相對儲存庫） | SHA256 |
|---|---|
| candidates/kairo-s6-ta/tools/build_kairo_s6_ta_v2.py | a3724eb48a0a383042ae672d5bd97f11195e10151e9aeead16112f167a445907 |
| candidates/kairo-s6-ta/tools/v2_game_test.cjs | 1e13010c545f08dcbaa363aabb66e0dbcfc5f3d6e895ca9ea56f7cafaf722de0 |
| candidates/kairo-s6-ta/tools/verify_v2.py | 23cdd9a07c218d7aff0a6823b4bf7d8c1a1ce28a38123c792551cd3eab3d61aa |
| candidates/kairo-s6-ta/v2-clean/car20.bin | 2665db8958bee1f8c1727c5bd877a7518391c08cf1406f87c04209aec57308e9 |
| candidates/kairo-s6-ta/v2-clean/export_settings.json | dd05ed853ca63c07cef45a163e8a7637e9f082049f3bdf7f15bd088837e04101 |
| candidates/kairo-s6-ta/v2-clean/far20.bin | bbc10067db1a9bb6465ab54122c6f3dff80e45c9952492cf59cd2a37c760ad13 |
| candidates/kairo-s6-ta/v2-clean/renders/caliper_verify_v2.png | 43291cebe45b14d0c563ba969ad114ffed61c23c2129ea53a3805464a173a770 |
| candidates/kairo-s6-ta/v2-clean/renders/compare_far_v2.png | 73fd8a188124b60216a4580eecd00d57d22edb77a21b26486f126afbce0a945f |
| candidates/kairo-s6-ta/v2-clean/renders/compare_near_v2.png | bb6d1413ccf55e798527a3a16fd59a4e7e0d71f011ad645508f9b28dfae7adf8 |
| candidates/kairo-s6-ta/v2-clean/v2_game_test.json | 48913f227c8a4b5a5b76b5a568ffbc7289fcbbb957b49ee30a48985f807fd43d |
| candidates/kairo-s6-ta/v2-clean/v2_sweep_compare.csv | 9d7fb359984770d820f15040b69a111e06a8f1f2fd5b639d6c7d6ebcc99d9daf |
| candidates/kairo-s6-ta/v2-clean/v2_verify.json | 7a00a53c6bf617804a75ad44ea43ff8c498877fdf13f50c43bf60454c64d1d81 |
