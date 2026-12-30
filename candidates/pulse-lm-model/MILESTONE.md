# PULSE LM 外觀建模里程碑（從零 Sub-D 主殼體重鋪）

- **候選分支**：`candidate/pulse-lm-grok`（僅含 `candidates/pulse-lm-model/` 與 `candidates/pulse-lm-qa/`，不動 `main` / `gh-pages` / 共用打包檔 / 共用物理）
- **座標系**：沿用遊戲引擎原座標（`+X` 駕駛座左、`-Y` 車頭前、`+Z` 向上，單位公尺）
- **預設交付比例**：`SCALE_TO_LMH = OFF`（維持現行外部邊界盒 `2269.4 × 4925.8 × 1304.0 mm`，四輪拱開口邊界完全鎖死）

---

## 本次重做內容（從零建立 Sub-D 四邊形控制籠）

前次 `230427a` 為在原拓樸上做平滑，仍保留原 mesh 節奏。本次改為在 Blender 5.3.1 中**從零建立純四邊形（all-quad）Sub-D 控制籠**，以即時 `MIRROR (+X -> -X)` + `SUBSURF`（near = level 2，far = level 1）搭配 edge crease 重鋪整台車的主殼體與座艙輪廓，並由同一份 Sub-D 原始檔一鍵匯出 `.blend` / `.glb` / `bin/car8.bin` / `bin/far8.bin`：

1. **主車身殼體（`subd_main_body_shell_m1`）**：24 縱向斷面 × 10 橫向控制點的純四邊形 Sub-D 籠，重塑低扁 LMH 車頭、完整包覆頭燈的前葉子板拱起、連續側箱腰線與飽滿後葉子板；**四個輪拱開口邊界完全鎖死於原 `r = 0.3920 m` 外緣（`body_wheelarch_collar_locked_m1`，不放大、不抬高）**。
2. **車門下緣折線（Door Lower Crease）**：在側箱下緣控制線加上 `crease = 0.88` 銳利 Sub-D 折線，並移除舊版與新側箱打架的粗糙黑色格柵，改配貼合折線內縮的碳纖側箱下翼片（`subd_sidepod_blade_m4`）。
3. **座艙罩與 A 柱下方（`subd_canopy_bubble_m2` + `subd_canopy_beltline_m4`）**：從零建立純四邊形 LMH 水滴型座艙罩並向下嵌入車門肩線（消除側視透光縫），改為連續水平窗框膠條與流線斜 A 柱，**徹底消除原版 A 柱下方的細豎條**。
4. **車尾引擎蓋進氣口與背鰭（`subd_rear_intake_scoop_m1` / `subd_rear_intake_fin_m4` / `subd_rear_intake_duct_m16`）**：從零建立無縫銜接座艙後緣與後引擎蓋的 Sub-D 車頂進氣罩、寬體 B 柱扶壁、碳纖進氣口唇緣與中央 LMH 鯊魚背鰭，取代原本粗糙的開槽方塊。
5. **Far LOD（`bin/far8.bin`）**：直接由同一份 Sub-D 籠以 `SUBSURF level 1` 衍生並套用精簡輪圈／卡鉗／內裝，頂點數 `16,443`、三角面 `19,665`（比原版 `far8.bin` 的 `20,915` 面更輕，且 0 退化面、0 異常法線）。
6. **保留項**：
   - `role 28` 車牌完全逐位元保留（8 verts / 4 tris）。
   - `role 12` 僅留在固定式煞車卡鉗 `groups 5–8`（near 每顆 240 tris，far 每顆 108 tris；不使用自發光 `role 13`），旋轉輪轂維持 `role 3`。
   - 沿用前階段精修之 5×2 Y 輻中鎖輪圈、通風煞車盤、六活塞固定卡鉗、LMH 駕駛艙內裝、後擴散器與 FIA 雨燈。
   - 玻璃透明度屬共用 shader 限制，不在本階段範圍內。

---

## `SCALE_TO_LMH` 比例切換開關（供 GPT 決策後一鍵切換）

建置腳本 `tools/build_pulse_lm.py` 內建 `SCALE_TO_LMH` 參數，一條指令即可同時重建 `near` / `far` 二進位檔、`.blend`、`.glb` 與 `parts.json`：

```bash
# 預設 OFF（本次正式交付，維持現行 bbox 2269 × 4926 × 1304 mm）：
/home/box/.local/bin/blender -b -t 2 --python-exit-code 1 --python candidates/pulse-lm-model/tools/build_pulse_lm.py

# 切換為 ON（真實 LMH 比例 ~2000 × 4926 × 1150 mm，僅待 GPT 拍板後啟用）：
/home/box/.local/bin/blender -b -t 2 --python-exit-code 1 --python candidates/pulse-lm-model/tools/build_pulse_lm.py -- --scale-to-lmh
# 或使用環境變數：SCALE_TO_LMH=1 ...
```

- **重要提醒（給 Dot）**：`SCALE_TO_LMH = ON` 會將車寬由 `2269.4 mm` 縮至 `2000.0 mm`（`sx = 0.8813`）、車高由 `1304.0 mm` 降至 `1150.0 mm`（`sz = 0.8819`），這會**直接改變車寬與碰撞盒足跡（collision footprint）及輪距視覺對位**，若 GPT 決定啟用 ON，必須交由 **Dot** 重新驗證碰撞體積、輪胎穿插與賽道視覺比例。本次交付主檔案均為 **default OFF**；ON 僅另存預覽對照圖 `renders/preview_scale_to_lmh.png` 供審閱，未覆寫主 `bin/`。

---

## 四項里程碑硬指標驗收表（`tools/check_milestone.py`）

| 檢查項目 | 結果 | 關鍵數據 |
|---|---|---|
| 1. 檔案可開啟與正常匯出 (`filesOpenAndExport`) | **PASS** | `pulse_lm_near.blend` (598 KB)、`pulse_lm_near.glb` (1.29 MB)、`bin/car8.bin`、`bin/far8.bin`、`data/parts.json` 皆存在且無錯誤 |
| 2. 格式檢查 (`formatCheck`) | **PASS** | **NEAR**: `40,435 verts / 56,365 tris` (`uint16`), `deg=0`, `badNor=0`, `bboxPct=[0.0%, 0.0%, 0.0%]`, `role 28` 逐位元一致 (8v/4t)<br>**FAR**: `16,443 verts / 19,665 tris` (`uint16`), `deg=0`, `badNor=0`, `bboxPct=[0.0%, 0.13%, 0.0%]` |
| 3. `role 12` 規則 (`role12Rule`) | **PASS** | `role 12` 僅出現在固定卡鉗 `groups 5–8`（NEAR: 各 240 tris；FAR: 各 108 tris）；旋轉輪轂為 `role 3`；0 個 `role 13` |
| 4. 範圍檢查 (`scopeCheck`) | **PASS** | 所有變更僅在 `candidates/pulse-lm-model/` 與 `candidates/pulse-lm-qa/`，未動共用打包檔、`main`、`gh-pages` 或共用物理 |

---

## 前後對照渲染圖（同相機、同光照）

- 三欄主視角（Original Baseline / `230427a` / New Sub-D Shell）：`candidates/pulse-lm-model/renders/before_after_near.png`（Front 3/4、Driver-left Side、Rear 3/4）
- 局部特寫（`230427a` vs New Sub-D Shell）：`candidates/pulse-lm-model/renders/before_after_shell_closeups.png`（Rear Engine-Cover Intake Scoop & Dorsal Fin、Door Lower Aero Crease & Sidepod、A-Pillar & Side-Window Sill）
- Far LOD 三欄對照：`candidates/pulse-lm-model/renders/before_after_far.png`
- `SCALE_TO_LMH` OFF vs ON 比例預覽（未取代主 bin）：`candidates/pulse-lm-model/renders/preview_scale_to_lmh.png`

---

## 誠實自評與未完成處（Open Items）

- **已達成**：
  - 徹底擺脫原低面數 mesh 節奏，以純四邊形 Sub-D 籠從零重鋪主車身殼體、水滴座艙罩、車頂進氣罩與後引擎蓋扶壁，曲面光順連續，且 Near 面數反而由 `230427a` 的 `87,272 tris` 精簡至 `56,365 tris`，Far 精簡至 `19,665 tris`（均在 `uint16` 安全範圍內）。
  - 四輪拱開口邊界完全鎖死未放大／抬高；車門下折線、A 柱下方細豎條、車尾進氣口皆已從幾何層面根除原缺陷。
- **誠實自評之殘留小瑕疵（外觀可再微調）**：
  1. 在 `before_after_shell_closeups.png` 的車頂進氣口特寫中，新 Sub-D 進氣罩上方仍隱約露出兩小點原車 `role 5/16` 舊飾件殘留；車門最底緣（`z ≈ 0.092 m`）處新 Sub-D 側裙與舊版 `role 4` 底板交界有一排細微鋸齒接縫（遠看不明顯，特寫可見）。
  2. 前頭燈（`body_headlights_m8`）、後尾燈與後擾流翼仍沿用原車獨立配件與新 Sub-D 殼體套合，若後續需更高精度，可在下一輪將燈座凹槽也納入 Sub-D 籠體一體成型。
- **待辦與交接**：
  1. **待 GPT 拍板**：是否啟用 `SCALE_TO_LMH = ON`（真實 LMH 寬高比）。
  2. **待 Dot 驗收**（外觀建模不越界代跑）：實機打包進遊戲瀏覽器檢視實車材質／光照效果、輪胎轉向與懸吊跳動穿插掃描、LOD 效能測試；若改為 `SCALE_TO_LMH = ON`，亦需由 Dot 驗證新車寬與碰撞盒足跡。
