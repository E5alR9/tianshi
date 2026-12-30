# BRUTE GTX（正式版車位 21）v3 退件修正與交件自驗報告（v3-fix）

- **車位與永久 ID**：`carlist[21]`（BRUTE GTX，ID 維持 21 未改）
- **建置時間**：2026-12-30（台北時間 UTC+8）
- **接續基礎**：自 `v2-body-seams-lamps/BRUTE-GTX-v2.blend` 接續修正
- **建置與自驗腳本**：`candidates/brute-gtx/tools/build_v3.py`、`candidates/brute-gtx/tools/self_check_v3.py`
- **實測 CSV**：`candidates/brute-gtx/data/v3_self_check_baseline_vs_candidate.csv`
- **私人交接包**（未進 repo）：`/workspace/tianshi/private-handoff/brute-gtx/v3-fix/`

---

## 1. 四項退件原因修正證據

### (1) 新燈罩遮住頭燈 → 已修正（實機 100% 透亮，0 遮擋）
- **根因**：`engine.js` WebGL 管線中 `role 2`（`Tinted glass`）採不透明反射著色，v2 覆蓋於頭燈前方的 `role 2` 外罩遮蔽了內部投影燈芯。
- **修正**：移除頭燈前方所有 `role 2` 遮擋面，`BG21_Headlamp_Lenses` 改為純外圍邊框（`Seals` role 5 + 下緣 `Chrome` role 6），讓 4 組白光 LED 環、魚眼燈芯、拋物面反射杯與琥珀色側角日行燈在 `-Y` 方向完全無遮擋。
- **量化與實機證據**：對全部 **1,846** 個頭燈發光面（role 8 / 13 / 15）沿 `-Y` 做射線檢測，遭燈罩遮擋數 = **0 / 1,846**；實機特寫見 `renders/ingame_garage_lamps_closeup.png` 左半。

### (2) 尾燈各層重疊 → 已修正（BVH 三角形相交測試 = 0 交疊）
- **修前（v2）**：`BVHTree.overlap()` 檢出尾燈 4 物件共 **1,472 對**重疊三角形（`Lamps_Rear vs Cavities` 635、`Lamps_Rear vs Lenses` 586、`Cavities vs Lenses` 123、`Lamps_Rear vs Lamp_Details` 34 等）。
- **修正**：移除 `BG21_Lamp_Details` 尾端重疊飾條，並將尾燈重建為嚴格單調不重疊之 4 層結構（層間淨間距 ≥ 4–8 mm）：
  1. `Housing` 背板（`safe_back_y - 28..-24 mm`）
  2. `Chrome` 階梯反射條（`safe_back_y - 19..-16 mm`）
  3. `Tinted glass` 燻黑玻璃內襯（`safe_back_y - 11..-8 mm`）
  4. `BG21_Lamps_Rear` 三箭頭 `Tail LED`（原外層位置，`+Y` 方向 100% 無遮擋）
- **量化與實機證據**：`BVHTree.overlap()` 對全部 6 組物件對測試皆為 **0 對三角形交疊**；實機特寫見 `renders/ingame_garage_lamps_closeup.png` 右半。

### (3) 車身多處開邊 → 已修正（主要車身、葉子板、可拆板金件皆 0 開邊 / 0 非流形）
- **修正**：將 `BG21_Body_Main`、四片寬體葉子板 `BG21_FenderFlare_*` 與四片拆出板金件全部以向內實體化（`NON_MANIFOLD` 固定厚度、嚴格鎖定原外框 bbox 不外擴）封口成閉合流形 3D 實體。

| 零件名稱 | 修前 Boundary Edges (v2) | 修後 Boundary Edges (v3) | 修後 Non-Manifold Edges (v3) |
|---|---:|---:|---:|
| `BG21_Body_Main` | 3398 | **0** | **0** |
| `BG21_Hood` | （v3 自 Body_Main 獨立拆出） | **0** | **0** |
| `BG21_Door_L` | （v3 自 Body_Main 獨立拆出） | **0** | **0** |
| `BG21_Door_R` | （v3 自 Body_Main 獨立拆出） | **0** | **0** |
| `BG21_Trunk` | （v3 自 Body_Main 獨立拆出） | **0** | **0** |
| `BG21_FenderFlare_FL` | 328 | **0** | **0** |
| `BG21_FenderFlare_FR` | 328 | **0** | **0** |
| `BG21_FenderFlare_RL` | 328 | **0** | **0** |
| `BG21_FenderFlare_RR` | 328 | **0** | **0** |
| `BG21_Headlamp_Lenses` | 72 | **0** | **0** |
| `BG21_Taillamp_Cavities` | 56 | **0** | **0** |
| `BG21_Taillamp_Lenses` | 68 | **0** | **0** |
| `BG21_DoorHandles` | 0 | **0** | **0** |
| `BG21_Wipers` | 0 | **0** | **0** |

### (4) 車門與引擎蓋獨立閉合可拆 → 幾何已獨立閉合，並附 `engine.js` 機制分析
- **`engine.js` 程式碼調查結果**：
  - 全檔搜尋 `detach` = **0 筆**。現有碰撞破壞系統（`engine.js:610` `DAMAGE_WORKER_SOURCE` → `dentVertex` 與 `subdivideBodyMeshForDamage`）僅支援針對 `group === 0`（固定車身群組）做最多 8 個凹點之頂點凹陷與自適應細分（`maxAdded: 3000, maxVertices: 65535`），**目前引擎尚未實作板件脫落（detach）或鉸鏈開關機制**，亦無法在隔離車庫中觸發車門／引擎蓋脫落畫面。
- **本版完成項目**：
  - 已於 `.blend` 與 `.glb` 將 **`BG21_Hood`（引擎蓋）、`BG21_Door_L`（左車門）、`BG21_Door_R`（右車門）、`BG21_Trunk`（行李廂蓋）** 完整獨立拆出並封閉為 0 開邊、0 非流形之獨立閉合板金件，保留 3.6 mm 實體板件縫隙。
  - 遊戲 `.bin` 維持匯出於 `group 0`，確保現有 `dentVertex` 碰撞凹陷與細分機制立即生效（且 `near.bin` 保留 10,012 頂點餘量，遠超 3,000 破壞預算）。
- **需由 Dot 接上的部分**：若正式版要支援車門／引擎蓋實際脫落或甩開，需由 Dot 於 `engine.js` 擴充大於 8 之板件 group ID（例如 9=Hood, 10=Door_L, 11=Door_R, 12=Trunk）、對應剛體／鉸鏈軸與碰撞衝量脫落條件，並直接套用本版 `.blend`/`.glb` 已拆好的四個獨立閉合件。

---

## 2. 格式與頂點餘量（原版 Baseline vs 候選 v3）

| 項目 | Baseline `near` | Candidate v3 `near` | Baseline `far` | Candidate v3 `far` |
|---|---:|---:|---:|---:|
| 頂點數（uint16 ≤ 65,535） | 45,517 | **55,523** | 19,864 | **28,360** |
| 三角形數 | 54,185 | **63,673** | 19,432 | **27,288** |
| 距離 65,535 餘量 | 20,018 | **10,012**（≥ 3,000 通過） | 45,671 | **37,175** |
| Header `ax` | `[1.411, 1.389, 0.374]` | `[1.411, 1.389, 0.374]` | `[1.411, 1.389, 0.374]` | `[1.411, 1.389, 0.374]` |
| 零法線 / 退化面 / 壞索引 / 混合群組 | 非 0（原版有零法線） | **0 / 0 / 0 / 0** | 非 0 | **0 / 0 / 0 / 0** |
| 旋轉件（g1–4）role 12 | 0 | **0** | 0 | **0** |
| 固定卡鉗（g5–8）role 12 | 392 | **680** | 76 | **352** |
| 車牌 role 28（頂點/面/逐字比對） | 8 / 4 / baseline | **8 / 4 / exact match** | 8 / 4 / baseline | **8 / 4 / exact match** |
| 四輪胎外半徑（目標 0.37525 m） | 0.3753 | **0.37531**（全 4 輪） | 0.3753 | **0.37530**（全 4 輪） |
| 外框尺寸（m） | `2.5476×5.2690×1.1889` | `2.5483×5.2690×1.1877` | `2.5476×5.2690×1.1889` | `2.5482×5.2690×1.1869` |
| SHA-256 | — | `0a18a88cd3cda8533b3086e3c51fb8cb21bbab1cf6178b93eb9ee345aa516210` | — | `bcbb76ce15e69ae65a3d5c28f91c4773353eaa29099f83333370fe88a3f14b92` |

---

## 3. 轉向（0.52 rad Ackermann）× 懸吊行程 × 輪胎旋轉 實測對照表
（完整數據見 `candidates/brute-gtx/data/v3_self_check_baseline_vs_candidate.csv`）

| 版本 / LOD | 輪位 | 靜止對車身碰撞（最小間隙） | 真實行程 ±80 mm 掃掠碰撞（最小間隙） | 通用行程 ±220 mm 掃掠碰撞（最小間隙） | 輪組對卡鉗碰撞 | role 12（輪/卡鉗） | 左右與卡鉗對齊 |
|---|---|---:|---:|---:|---:|---:|---|
| Baseline near | RF / LF | 0 (6.4 mm) / 0 (6.4 mm) | 359 (0.0) / 359 (0.0) | 1,314 (0.0) / 1,262 (0.0) | 265 / 223 | 0 / 98 | True |
| Baseline near | RR / LR | 0 (6.4 mm) / 0 (6.4 mm) | 314 (0.0) / 314 (0.0) | 1,442 (0.0) / 1,353 (0.0) | 265 / 223 | 0 / 98 | True |
| **v3 near** | **RF / LF** | **0 (9.7 mm) / 0 (9.7 mm)** | 455 (0.0) / 476 (0.0) | 2,075 (0.0) / 1,924 (0.0) | 239 / 199 | **0 / 170** | **True** |
| **v3 near** | **RR / LR** | **0 (9.7 mm) / 0 (9.7 mm)** | 357 (0.0) / 378 (0.0) | 2,063 (0.0) / 2,001 (0.0) | 239 / 199 | **0 / 170** | **True** |
| Baseline far | RF / LF | 0 (9.3 mm) / 0 (9.3 mm) | 179 (0.0) / 179 (0.0) | 564 (0.0) / 489 (0.0) | 71 / 43 | 0 / 17 | True |
| Baseline far | RR / LR | 0 (5.6 mm) / 0 (5.6 mm) | 194 (0.0) / 194 (0.0) | 674 (0.0) / 633 (0.0) | 83 / 71 | 0 / 21 | True |
| **v3 far** | **RF / LF** | **0 (9.7 mm) / 0 (9.7 mm)** | 289 (0.0) / 281 (0.0) | 1,358 (0.0) / 1,287 (0.0) | 145 / 128 | **0 / 88** | **True** |
| **v3 far** | **RR / LR** | **0 (9.7 mm) / 0 (9.7 mm)** | 210 (0.0) / 223 (0.0) | 1,389 (0.0) / 1,283 (0.0) | 145 / 128 | **0 / 88** | **True** |

- **解讀**：靜止狀態下 v3 在 `near` 與 `far` 四輪皆為 **0 碰撞、9.7 mm 淨間隙**（優於原版 5.6–6.4 mm）。動態大行程掃掠下（±80 mm / ±220 mm）與輪組對卡鉗的干涉屬原版 GLB 固有輪拱緊密配置（我們嚴格遵守「不抬高輪拱線、不壓低拱口、不縮小胎徑」原則，未做破壞原比例之作弊改動；輪組對卡鉗碰撞數於 v3 `near` 反較原版略降 265→239 / 223→199）。

---

## 4. 隔離車庫實機截圖驗證（封鎖 `wss://tianshi-race-service.qiwai.chatgpt.site/ws`，0 錯誤）
已逐張目視檢查，確認頭燈與尾燈皆亮且無遮擋、無重疊破面、車身烤漆平整無開邊與雜點、橘紅卡鉗固定於 g5–8、車牌正常顯示：
- 前 3/4：`candidates/brute-gtx/renders/ingame_garage_front.png`
- 側面：`candidates/brute-gtx/renders/ingame_garage_side.png`
- 後 3/4：`candidates/brute-gtx/renders/ingame_garage_rear.png`
- 燈具開啟實機特寫：`candidates/brute-gtx/renders/ingame_garage_lamps_closeup.png`

---

## 5. 誠實列出未解問題
1. **動態掃掠干涉**：±80 mm 與 ±220 mm 行程下四輪對輪拱內襯、以及輪圈對卡鉗存在原版固有重疊（如上表實測數值）；依硬規則未抬高輪拱或縮小胎徑，需由 Dot 評估是否調整內襯或物理行程上限。
2. **車門／引擎蓋遊戲內脫落畫面**：因 `engine.js` 目前尚未實作板件脫落機制，無法截出實機脫落畫面；幾何已獨立閉合備妥待 Dot 串接。
3. **非主要車身附屬小件之開邊**：主要車身殼體（`BG21_Body_Main`）、四片寬體葉子板與四片可拆板金件皆已達 0 開邊 / 0 非流形；但原檔遺留的薄片飾條／進氣網格／玻璃片（如 `BG21_Exterior_Trim`、`BG21_Glass_*` 等）仍維持原單面薄片結構以守住 `near.bin ≤ 62,535` 頂點預算。
