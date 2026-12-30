# ORBIT Z v9 — 車身曲面重製候選版報告

## 1. 重製摘要
v8 只保留原頂點並外加零組件，與原版幾乎看不出差別；v9 針對 **車身本體（`g == 0`）** 進行真正的 Class-A 曲面重製，同時完整保留 ORBIT Z 原創設計語彙、輪組與卡鉗（`g = 1..8`，確保自訂輪圈 100% 相容）以及前後動態車牌（`m = 28`）。

主要重製內容：
- **主烤漆車殼（`m1_paint`）**：由原三角網格還原四邊形拓撲（4,508 四邊形）、建立 X 軸完全對稱、修補引擎蓋後方兩處破洞、將四個輪拱邊緣圓滑化、以保特徵 Taubin 平滑（無縮水）消除引擎蓋/葉子板/車門/後肩波浪與凹陷，再做 Catmull-Clark Level 1 細分與細分後平滑。
- **真實內凹板件接縫（Shutlines）**：刪除原本浮貼在引擎蓋與車門上的灰色條狀物（`m5_sidewall`），改為在細分後的烤漆車殼上直接雕出平滑 V 型內凹溝槽，並在溝槽底部內嵌連續的深色底條（`m16_black_plastic`），涵蓋引擎蓋左右縫、前車門垂直縫與車門下緣縫。
- **無縫捲邊輪拱與內襯**：刪除原本鋸齒狀的輪拱外條碎片（`m4_trim_4`）與粗糙低面輪拱井（`m5_sidewall`），改以沿新車殼輪拱邊緣掃掠的漸消式同色烤漆捲邊（`m1_paint`）搭配深邃霧黑內襯（`m16_black_plastic`）。
- **曲面車窗（`m2_glass`）與膠條（`m5_sidewall`）**：四邊形還原 + X 對稱 + Taubin 平滑 + Catmull-Clark 細分，消除側窗上緣多邊形折角，呈現流暢曲面玻璃反光。
- **燈具（`m8_headlamp` / `m9_taillamp` / `m14_dark_gloss_14`）**：建立 X 軸完全對稱並平滑細分，修復尾燈紅色導光條中央接縫錯位與轉角折痕。
- **雙層倒角六角尾管（`m7_alloy` + `m16_black_plastic`）**：重製為 12 邊圓角雙層金屬外唇 + 深黑排氣喉管。
- **空力件（`m4_trim_4`）與側進氣防穿模**：平滑與微倒角處理前後下擾流、側進氣鰭片、雙尾翼與分流器，並將側進氣口後方車殼內縮消除烤漆穿模。
- **遠景 LOD（`far9_v9_far.bin`）**：由新版平滑車身乾淨簡面至 18,613 三角形（遠離原版 `far9.bin` 的皺爛破碎感）。

## 2. 驗證數據表

| 項目 | 近景原版 (`car9.bin`) | 近景 v9 (`car9_v9_near.bin`) | 遠景原版 (`far9.bin`) | 遠景 v9 (`far9_v9_far.bin`) |
|---|---:|---:|---:|---:|
| 頂點數 | 38,509 | 63,640 | 9,698 | 14,781 |
| 三角形數 | 44,692 | **89,875** (≤90k) | 16,192 | **18,613** (12k–21k) |
| 索引格式 | uint16 | **uint16** (`wide=false`) | uint16 | **uint16** (`wide=false`) |
| 檔案大小 | 730,280 B | 1,302,950 B | 213,548 B | 289,070 B |
| Header `ax` | [1.446, 1.436, 0.372] | **完全一致** | [1.446, 1.436, 0.372] | **完全一致** |
| 邊界框誤差 (X/Y/Z) | — | **0.000% / 0.035% / 0.032%** | — | **0.000% / 0.251% / 0.024%** |
| 輪組/卡鉗 (`g=1..8`) | 原版 | **100% 位元一致** | 原版 | **100% 位元一致** |
| 車牌 (`m=28`) | 原版 | **100% 位元一致** | 原版 | **100% 位元一致** |
| 未知材質 / 壞索引 / 退化面 / 零法線 | — | **0 / 0 / 0 / 0** | — | **0 / 0 / 0 / 0** |
| 驗證結果 | — | **PASS** | — | **PASS** |

## 3. 本機遊戲實測結果
- 於 `/workspace/tianshi/orbit-z/v9/local-site/` 複製網站、替換 `Start-09.bin` 開頭的 `media/car9.bin` 並平移 `packages.js` 內其餘 10 筆位移。
- 透過本機 `127.0.0.1` 啟動並完全封鎖所有非本機 HTTP 與 WebSocket（含 `wss://tianshi-race-service.qiwai.chatgpt.site`）。
- 成功進入車庫切換至第 10 台 **ORBIT Z**：`Start-09.bin` 回傳 200、0 筆 JS/Console 錯誤、前後動態車牌 `GQ-3023` 正常顯示、車漆清漆反光平順、日行燈與紅尾燈光效正常、輪拱與六角尾管清晰無破面。
- 實機截圖：`/workspace/tianshi/orbit-z/v9/ingame_orbitz_garage.png`、`/workspace/tianshi/orbit-z/v9/ingame_orbitz_garage_rear.png`。

## 4. 檔案路徑（`/workspace/tianshi/orbit-z/v9/`）
- 遊戲二進位檔：`car9_v9_near.bin`、`far9_v9_far.bin`
- 模型檔：`orbit-z_v9_near.blend`、`orbit-z_v9_near.glb`、`orbit-z_v9_far.blend`、`orbit-z_v9_far.glb`（GLB 已移到私人交接資料夾 /workspace/tianshi/private-handoff/orbit-z/v9/，不在公開 repo；rebuild_v9.py 可重新匯出）
- 前後對照圖：`compare_front34.png`、`compare_rear34.png`、`compare_side.png`、`compare_nose.png`、`compare_arch_front.png`、`compare_tail.png`、`compare_door.png`、`compare_far_front34.png`
- 遊戲內截圖：`ingame_orbitz_garage.png`、`ingame_orbitz_garage_rear.png`
- 驗證 JSON：`validate_near.json`、`validate_far.json`
- 工具腳本：`tools/rebuild_v9.py`、`tools/export_bin_v9.py`、`tools/validate_v9.mjs`、`tools/render_v9.py`、`tools/test_local_game.cjs`
