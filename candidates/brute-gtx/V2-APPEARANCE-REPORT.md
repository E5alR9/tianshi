# BRUTE GTX（正式版車位 21）外觀精修 v2 報告（v2-body-seams-lamps）

- **車位與永久 ID**：`carlist[21]`（BRUTE GTX，ID 維持 21 未改）
- **建置時間**：2026-12-30（台北時間 UTC+8）
- **接續基礎**：自 `v1-appearance` 之 `BRUTE-GTX-v1.blend` 接續精修（不回舊原檔重做、不從零 Sub-D 重鋪）
- **建置腳本**：`candidates/brute-gtx/tools/build_v2.py`、對照渲染腳本：`candidates/brute-gtx/tools/render_compare_v2.py`
- **私人交接包**（未進 repo）：`/workspace/tianshi/private-handoff/brute-gtx/v2-body-seams-lamps/`

---

## 1. v2 三大精修重點
1. **車身面型與稜線**：
   - 對 `BG21_Body_Main` 與四片寬體葉子板內部頂點執行體積守恆 Taubin 平順（鎖定所有邊界、中線、輪拱緣與外框尺寸，總尺寸維持 `2.5476 × 5.2690 × 1.1889 m` 零變動）。
   - 於肩線、引擎蓋稜線、門檻折線標記銳邊並套用 `WeightedNormal`，遊戲 `.bin` 匯出器升級為直接讀取評估後之逐角分割法線（`corner_normals`），使反射過渡與折線在 Cycles 與 WebGL 車庫同步變俐落；同步修正擋風玻璃半側翻轉法線。
2. **實體 3D 板件縫線、兩側門把、前擋雨刷**：
   - 直接於 `BG21_Body_Main` 以 `bmesh.ops.bisect_plane` 切出 **3.6 mm 寬 × 4.5 mm 深** 之實體 3D 凹槽（暗色側壁 `Satin black` role 3 + 銳化烤漆唇邊）：引擎蓋四邊、兩側車門前/後/下門檻、行李廂蓋四邊、駕駛側後葉子板加油蓋（`+X` 後輪拱後方）、前後保桿與葉子板接縫。
   - 移除原檔扁平黑條，新增兩側立體門把（`BG21_DoorHandles`，車身同色拉柄 + 鍍鉻飾條 + 暗色指槽）與前擋雙雨刷（`BG21_Wipers`，貼合前擋下緣並保留 3.5 mm 淨間距）。
3. **多層頭燈與尾燈（外罩／內腔／燈芯分離無共面）**：
   - **頭燈**：深凹燻黑燈殼 + 拋物面鍍鉻反射杯 + 魚眼燈芯 + LED 光環 + 琥珀側角日行燈 + 曲面透明外罩（role 2 `Tinted glass`）與膠條外框（role 5 `Seals`），各層淨間距 7–12 mm。
   - **尾燈**：深凹燻黑內腔 + 階梯鍍鉻反射條 + 艙室隔板 + 內嵌紅光燈刃 + 曲面燻黑玻璃內罩（role 2）與膠條外框，與外層三箭頭紅光 `Tail LED`（role 9）分層無共面，兼顧 Cycles 透明折射與遊戲 WebGL 實機三箭頭 100% 亮度。

---

## 2. 公開網格規格與第 2 項格式檢查結果

| 檢查項目 | `near.bin` (v2) | `far.bin` (v2) | 規範／狀態 |
|---|---:|---:|---|
| 頂點數（uint16 ≤ 65,535） | **54,889** | **23,063** | 通過（16-bit） |
| 三角形數 | **62,916** | **20,631** | 通過 |
| 距離 65,535 頂點餘量 | **10,646** | **42,472** | `near` 遠超 3,000 碰撞破壞餘量（尙餘 7,646 緩衝） |
| Header `ax` | `[1.411, 1.389, 0.374]` | `[1.411, 1.389, 0.374]` | 未動，通過 |
| 外框尺寸（m） | `2.5476 × 5.2690 × 1.1889` | `2.5476 × 5.2690 × 1.1871` | 與 v1 零變動，通過 |
| 四輪胎外半徑（m） | `0.37529`（全 4 輪） | `0.37529`（全 4 輪） | 對齊 `0.37525 m`（量化誤差 0.04 mm），通過 |
| 零法線 / 退化面 / 壞索引 / 混合群組面 | `0 / 0 / 0 / 0` | `0 / 0 / 0 / 0` | 全 0，通過 |
| 旋轉件（g1–4）role 12 | **0** | **0** | 通過 |
| 固定卡鉗（g5–8）role 12 | **680** | **352** | 保留橘紅卡鉗，通過 |
| 車牌 role 28（頂點/面/逐字比對） | `8 / 4 / exact match` | `8 / 4 / exact match` | 座標零變動，通過 |
| SHA-256 | `32c94fd22b7bd7683f8d8fbcc4b956ddbdcaa42b9eee318ef9079d8d6b927cd6` | `57031000d4b23488543eefc32547df2d65f1beb10b3ee25a9396d62b567933bf` | `sha256sum -c` 通過 |

- **3,000 破壞餘量程式碼依據**：`engine.js:610` `DAMAGE_WORKER_SOURCE` → `subdivideBodyMeshForDamage`（`maxAdded: 3000, maxVertices: 65535`）及 `engine.js` 位移 407495 呼叫端（`canWide ? base.vertexCount + 3000 : 65535`）。16-bit 環境下 `near` 上限為 `62,535`，本版 `54,889` 完全合規。
- **第 8 項範圍**：僅修改 `candidates/brute-gtx/`，未動 `main`、`gh-pages`、共用物理或任何共用打包檔。

---

## 3. 前後對照圖、特寫與隔離車庫截圖
- **v1 對 v2（同鏡頭同光 Cycles）**：
  - `candidates/brute-gtx/renders/v2_compare_v1_front34.png`
  - `candidates/brute-gtx/renders/v2_compare_v1_rear34.png`
  - `candidates/brute-gtx/renders/v2_compare_v1_side.png`
- **Baseline 對 v2（同鏡頭同光 Cycles）**：
  - `candidates/brute-gtx/renders/v2_compare_baseline_front34.png`
  - `candidates/brute-gtx/renders/v2_compare_baseline_rear34.png`
- **縫線與多層燈具特寫對照（v1 對 v2，3×2 格）**：
  - `candidates/brute-gtx/renders/v2_closeup_seams_lamps.png`
- **隔離版遊戲車庫實機截圖**（記憶體修補本地副本載入 `near.bin`，封鎖 `wss://tianshi-race-service.qiwai.chatgpt.site/ws` 與所有外部請求，載入 0 錯誤）：
  - `candidates/brute-gtx/renders/ingame_garage_front.png`
  - `candidates/brute-gtx/renders/ingame_garage_side.png`
  - `candidates/brute-gtx/renders/ingame_garage_rear.png`

---

## 4. 誠實列出仍不足之處與未驗收項目
- **外觀仍不足之處**：
  1. 遊戲引擎採全域平坦 PBR role 材質（無 UV 貼圖），近距離觀察輪胎側壁、碳纖套件與內裝仍缺少紋理微結構。
  2. 原檔車頭前緣與後葉子板局部三角面佈線偏疏，雖經 Taubin 平順與 `WeightedNormal` 改善，近距高光轉折仍偶見細微折面感；若要完全消除需在局部高曲率區做定向細分（須兼顧 62,535 頂點預算）。
  3. 引擎蓋與後蓋縫線目前以正交平面切割完成，部分轉角處（如引擎蓋前角）仍偏直角幾何，尚可再做圓角收邊；側後視鏡鏡面與燈殼內部螺絲／導光紋路亦可再細化。
  4. 隔離車庫 WebGL 對 `role 2` 玻璃為不透明反射著色，因此車尾燈採「燻黑內罩在後、三箭頭 LED 在前」的兼顧做法以維持實機亮度，在極側角度下的外罩包覆感略遜於純透明物理折射。
- **未驗收項目（依分工交由 Dot）**：
  - 第 3 項（轉向與懸吊動態掃掠／穿模）
  - 第 4 項（輪胎接地與懸吊物理對齊）
  - 第 5 項（LOD 切換與幀率效能）
  - 第 6 項（共用封裝檔 `Start-21.bin` / `Mesh-*.bin` / `packages.js` 整合與發佈）
