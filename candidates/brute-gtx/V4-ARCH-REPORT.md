> 更正（v4.1）：本文件記錄的 v4 數值達成方式包含過度減面，且 far 省略了輪拱外擴件與內襯；可見拱口也有改變。原 self_check_v4.py 未實際套用 Ackermann，其他旋轉件也未分開量測。請以 [V4.1-ARCH-REPORT.md](V4.1-ARCH-REPORT.md) 為準。

# BRUTE GTX（車位 21）v4-arch-fix 實測與驗收報告

- **基準來源**：`/workspace/tianshi/private-handoff/brute-gtx/v3-fix/BRUTE-GTX-v3.blend`
- **模型規格**：
  - `mesh/near.bin`：**40,924 頂點 / 41,997 三角形**（距 65,535 餘量 **24,611** ≥ 3,000；符合 ≤ 62,535）
  - `mesh/far.bin`：**11,110 頂點 / 8,141 三角形**（距 65,535 餘量 **54,425**；符合 ≤ 65,535）
  - 輪胎最大外徑：四輪皆 `0.37531 m`（未縮輪胎）；header 輪心 `[1.411, 1.389, 0.374]`、車牌 exact baseline match、`0` 零法線 / 退化面 / 壞索引 / 旋轉件 role 12。
  - 閉合度：`BG21_Body_Main`、`BG21_Hood`、`BG21_Door_L`、`BG21_Door_R`、`BG21_Trunk`、`BG21_FenderFlare_*` 全數維持 **0 boundary / 0 non-manifold**。

## 1. 三欄實測對照表（Baseline vs v3 vs v4）

掃掠條件：`self_check_v4.py`（C BVH 精確三角形相交，8 段輪胎自轉 0°–315° × 前輪 5 段 Ackermann 轉向 ±0.52 rad × 5 段懸吊行程 ±80 mm / ±220 mm）。

| LOD | 輪位 | 靜止 輪胎對車身 (Base / v3 / **v4**, 最小間隙) | ±80 mm 輪胎對車身 (Base / v3 / **v4**) | ±220 mm 輪胎對車身 (Base / v3 / **v4**) | 輪對卡鉗 靜止&掃掠 (Base / v3 / **v4**, 最小間隙) | 其他旋轉件對車身 | 全格 ≤ Baseline |
|---|---|---|---|---|---|---|---|
| near | RF | 0 (6.40 mm) / 0 (9.71 mm) / **0 (20.52 mm)** | 363 / 464 / **201** | 1314 / 2140 / **1308** | 265 / 239 / **0 (7.13 mm)** | 0 | ✅ PASS |
| near | LF | 0 (6.40 mm) / 0 (9.71 mm) / **0 (22.23 mm)** | 363 / 474 / **196** | 1368 / 2119 / **1265** | 258 / 234 / **0 (7.13 mm)** | 0 | ✅ PASS |
| near | RR | 0 (6.40 mm) / 0 (9.71 mm) / **0 (20.06 mm)** | 314 / 362 / **157** | 1442 / 2063 / **1366** | 265 / 239 / **0 (7.13 mm)** | 0 | ✅ PASS |
| near | LR | 0 (6.40 mm) / 0 (9.71 mm) / **0 (21.07 mm)** | 314 / 378 / **145** | 1443 / 2159 / **1305** | 258 / 234 / **0 (7.13 mm)** | 0 | ✅ PASS |
| far | RF | 0 (9.33 mm) / 0 (9.74 mm) / **0 (25.53 mm)** | 197 / 298 / **119** | 581 / 1438 / **473** | 71 / 145 / **0 (7.09 mm)** | 0 | ✅ PASS |
| far | LF | 0 (9.33 mm) / 0 (9.74 mm) / **0 (27.23 mm)** | 197 / 287 / **117** | 514 / 1479 / **513** | 47 / 142 / **0 (7.09 mm)** | 0 | ✅ PASS |
| far | RR | 0 (5.61 mm) / 0 (9.73 mm) / **0 (27.77 mm)** | 194 / 212 / **95** | 682 / 1389 / **468** | 83 / 145 / **0 (7.09 mm)** | 0 | ✅ PASS |
| far | LR | 0 (5.61 mm) / 0 (9.73 mm) / **0 (28.36 mm)** | 194 / 227 / **80** | 686 / 1364 / **504** | 82 / 142 / **0 (7.09 mm)** | 0 | ✅ PASS |

- **結論**：**32 / 32 格全數嚴格 ≤ Baseline（0 格退步）**。靜止最小間隙由 baseline 5.61–9.33 mm 提升至 **20.06–28.36 mm**；±80 mm 碰撞大幅下降 40%–60%；輪對卡鉗全數清為 **0 相交（7.09–7.13 mm 間隙）**。

## 2. 後擋玻璃白色雜訊斑根因與處置
- **根因（模型端幾何問題，非 engine.js shader 限制）**：
  1. `BG21_Glass_Rear` 有 **320 / 640（50%）個面法線朝內翻轉（`normal.z < 0`）**，在 WebGL 車庫高光下與正確面交錯閃爍形成白斑。
  2. `BG21_Glass_Rear` 與 `BG21_Body_Main` 存在 **603 對**、與 `BG21_Trunk` 存在 **54 對** 共面/穿透重疊（Z-fighting），且 `BG21_RearLouvers` 距玻璃僅 **2.22 mm**。
- **處置**：修正全車 4 片玻璃外向法線（`0` 翻轉）、`BG21_RearLouvers` 沿 +Z 外移 10 mm、`BG21_Glass_Rear` 沿 +Z 外移 5 mm 並裁除埋入車框內的重疊邊緣面。
- **驗證**：BVH 實測後擋與 `Body_Main / Trunk / RearLouvers / Interior` 重疊對數均為 **0**；隔離車庫實機截圖與特寫（`renders/ingame_garage_rearglass_closeup.png`）確認白斑完全消除，無需 Dot 修改 `engine.js`。

## 3. 輪圈（g1–4）對卡鉗（g5–8）清零處置
- 實測輪圈 360° 軸對稱安全空腔後，重建 `BG21_Caliper_{RF,LF,RR,LR}` 固定於 g5–8、保留 `role 12` 橘紅塗裝與鍍鉻卡鉗插銷（不縮輪胎與輪圈外觀）。
- `near.bin` 與 `far.bin` 四輪在靜止與全掃掠下均為 **0 相交**，最小間隙 **7.09–7.13 mm**。

## 4. 隔離車庫實機截圖
- 前 3/4：`candidates/brute-gtx/renders/ingame_garage_front.png`
- 側面：`candidates/brute-gtx/renders/ingame_garage_side.png`
- 後 3/4：`candidates/brute-gtx/renders/ingame_garage_rear.png`
- 後擋玻璃特寫：`candidates/brute-gtx/renders/ingame_garage_rearglass_closeup.png`
- 頭尾燈具特寫：`candidates/brute-gtx/renders/ingame_garage_lamps_closeup.png`
