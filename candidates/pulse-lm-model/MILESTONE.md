# PULSE LM 外觀建模里程碑（從零 Sub-D 主殼體重鋪 — Class-A 修正版）

- **候選分支**：`candidate/pulse-lm-grok`（僅含 `candidates/pulse-lm-model/` 與 `candidates/pulse-lm-qa/`，不動 `main` / `gh-pages` / 共用打包檔 / 共用物理）
- **座標系**：沿用遊戲引擎原座標（`+X` 駕駛座左、`-Y` 車頭前、`+Z` 向上，單位公尺）
- **預設交付比例**：`SCALE_TO_LMH = OFF`（維持現行外部邊界盒 `2269.4 × 4925.8 × 1304.0 mm`，四輪拱開口邊界完全鎖死 `r = 0.3920 m`）

---

## 本次 Class-A 修正版重做重點（解決 `ccd3560` 退步項並全面超越 `230427a`）

針對 `ccd3560` 實驗版出現的「車身偏圓潤臃腫、車側起伏、黑色塗裝與進氣格柵遺失、座艙玻璃縮小、底緣鋸齒與舊飾件殘點」等問題，本次將主殼體 Sub-D 籠體重寫為**多材質平直緊繃（taut）Class-A 純四邊形控制籠**：

1. **緊繃平直 LMH 車側曲面（消除臃腫與波浪起伏）**：
   - 收斂前後輪拱拱起範圍（`sigma = 0.34 m`），使車門中段（`y ∈ [-0.98, +0.98]`）呈現完全平直緊繃的 LMH 平面腰線（加設中段平面控制迴圈消除三角面扭轉條紋），並以 `crease = 0.96` 劃出由前輪拱下緣斜升至後輪拱進氣口的銳利車門折線。
   - 車門最底緣直接整合為 `z = 0.068 m` 平直碳纖側裙刀片（`crease = 1.0`），徹底消除 `ccd3560` 在 `z ≈ 0.092 m` 處的鋸齒接縫。
2. **完整還原並銳化黑／粉／白塗裝與空力分件（多材質 Sub-D 直出）**：
   - 擴充 `export_game_bin()` 支援單一 Sub-D 物件之**逐面多材質匯出**（`role 1` 粉紅車漆 / `role 4` 消光碳纖黑 / `role 16` 深黑進氣腔 / `role 26` 白飾條），沿 `crease = 0.85..1.0` 邊界直接切出零重疊、零 Z-fighting 的俐落色塊：
     - 車頭引擎蓋兩側黑色空力導流頰與中央黑條＋白色 V 字飾線；
     - 內凹式碳纖頭燈燈座（`role 8` LED 頭燈平貼嵌入）；
     - 側箱下緣斜楔形黑色進氣通道＋三片依車身外擴曲線貼合的碳纖導流翼片（`subd_sidepod_vanes_m4`）；
     - 後引擎蓋黑色散熱開孔區、內凹碳纖尾燈面板（`role 9` 尾燈平貼）與雙柱碳纖後尾翼支架整合。
3. **全尺寸水滴型座艙罩與無縫 B 柱（`subd_canopy_bubble_m2`）**：
   - 玻璃範圍擴大至 `y ∈ [-1.24, +0.84]`、`|x| = 0.562 m`、`z_max = 1.115 m`，面積達標且更流線；A 柱順勢延伸銜接車頂進氣罩（徹底消除原 A 柱下方細豎條），B 柱扶壁向下密封至車身甲板（側視零透光縫）。
4. **清除所有舊飾件殘留**：
   - 徹底移除尾翼旁多餘白細線（過濾 `role 26` 後段殘件）、車頂進氣口舊版黑點（過濾 `role 5 / 16` 舊車頂蓋）以及舊版衝突側箱格柵。
5. **保留項**：
   - 四輪拱開口邊界完全鎖死於原 `r = 0.3920 m`（不放大、不抬高）；`role 28` 車牌逐位元一致（8v / 4t）；`role 12` 僅在固定式卡鉗 `groups 5–8`（無 `role 13`），旋轉輪轂維持 `role 3`；沿用前里程碑鍛造輪圈、通風碟盤、六活塞卡鉗與內裝；玻璃透明度不在本階段範圍內。

---

## `SCALE_TO_LMH` 比例切換開關（供 GPT 決策後一鍵切換）

```bash
# 預設 OFF（本次正式交付，維持現行 bbox 2269 × 4926 × 1304 mm）：
/home/box/.local/bin/blender -b -t 2 --python-exit-code 1 --python candidates/pulse-lm-model/tools/build_pulse_lm.py

# 切換為 ON（真實 LMH 比例 ~2000 × 4926 × 1150 mm，待 GPT 決策後一鍵切換）：
/home/box/.local/bin/blender -b -t 2 --python-exit-code 1 --python candidates/pulse-lm-model/tools/build_pulse_lm.py -- --scale-to-lmh
# 或：SCALE_TO_LMH=1 ...
```

- **給 Dot 的重要提醒**：`SCALE_TO_LMH = ON` 會將車寬由 `2269.4 mm` 縮至 `2000.0 mm`、車高由 `1304.0 mm` 降至 `1150.0 mm`，直接改變車寬與碰撞足跡（collision footprint），若切換為 ON 須由 **Dot** 重新驗證碰撞盒與輪胎穿插。本次主 `bin/` 為 **default OFF**；ON 僅輸出預覽圖 `renders/preview_scale_to_lmh.png` 供審閱。

---

## 四項里程碑硬指標驗收表（`tools/check_milestone.py`）

| 檢查項目 | 結果 | 關鍵數據 |
|---|---|---|
| 1. 檔案可開啟與正常匯出 (`filesOpenAndExport`) | **PASS** | `pulse_lm_near.blend` (521 KB)、`pulse_lm_near.glb` (1.31 MB)、`bin/car8.bin`、`bin/far8.bin`、`data/parts.json` 皆可正常開啟與匯出 |
| 2. 格式檢查 (`formatCheck`) | **PASS** | **NEAR**: `41,296 verts / 56,666 tris` (`uint16`), `deg=0`, `badNor=0`, `bboxPct=[0.0%, 0.0%, 0.0%]`, `role 28` 逐位元一致 (8v/4t)<br>**FAR**: `17,008 verts / 19,690 tris` (`uint16`), `deg=0`, `badNor=0`, `bboxPct=[0.0%, 0.13%, 0.0%]` |
| 3. `role 12` 規則 (`role12Rule`) | **PASS** | `role 12` 僅出現在固定卡鉗 `groups 5–8`（NEAR: 各 240 tris；FAR: 各 108 tris）；旋轉輪轂為 `role 3`；0 個 `role 13` |
| 4. 範圍檢查 (`scopeCheck`) | **PASS** | 所有變更僅在 `candidates/pulse-lm-model/` 與 `candidates/pulse-lm-qa/`，未動共用打包檔、`main`、`gh-pages` 或共用物理 |

---

## 同相機三欄對照渲染圖

- 主視角三欄（Original / `230427a` / New Sub-D Shell）：`candidates/pulse-lm-model/renders/before_after_near.png`（Front 3/4、Driver-left Side、Rear 3/4）
- 局部特寫（`230427a` vs New Sub-D Shell）：`candidates/pulse-lm-model/renders/before_after_shell_closeups.png`（車尾進氣口與背鰭、車門下緣折線與側箱、A 柱與窗框）
- Far LOD 三欄對照：`candidates/pulse-lm-model/renders/before_after_far.png`
- `SCALE_TO_LMH` OFF vs ON 比例預覽（未覆寫主 bin）：`candidates/pulse-lm-model/renders/preview_scale_to_lmh.png`

---

## 與 `230427a` 的誠實比較與未完成處（Open Items）

- **優於 `230427a` 之處**：
  - **曲面品質與面數效率**：全面脫離原低面數拓樸節奏，車頭引擎蓋、前後葉子板、車門平面與車尾扶壁皆為純四邊形 Sub-D 曲面，無多邊形稜線與鋸齒；同時 Near 面數由 `87,272 tris` 精簡至 `56,666 tris`（-35%），Far 由 `29,212 tris` 精簡至 `19,690 tris`（-33%）。
  - **三大缺陷根治**：車尾引擎蓋進氣口由粗糙開槽方塊重造為流線 Sub-D 進氣罩＋碳纖唇緣＋鯊魚背鰭；A 柱下方細豎條徹底消除；車門下緣斜楔折線與三片碳纖導流片更銳利俐落。
  - **塗裝與細節還原**：完整還原車頭黑色空力頰、中央黑條＋白飾線、內凹黑燈座、側箱斜楔黑進氣通道與後蓋黑色散熱區，無 `ccd3560` 的全粉退步問題。
- **誠實註記之細微可再精修處**：
  1. 在車尾進氣口特寫右上角，B 柱扶壁與側窗後緣交接處仍有一小塊深色內凹陰影角（屬幾何交接處，遠看不明顯）；
  2. 前後燈組（`role 8 / 9`）與後尾翼主翼面已以內凹黑燈座與雙柱支架銜接，但燈組內部的細部 LED 幾何仍沿用原車件。
- **待辦交接**：
  1. **待 GPT 審閱**：確認本版是否取代 `230427a` 作為新交接版，並拍板是否開啟 `SCALE_TO_LMH = ON`；
  2. **待 Dot 驗收**：遊戲內實機光照／材質、輪胎轉向／懸吊穿插、LOD 效能測試，以及若改為 `SCALE_TO_LMH = ON` 後的車寬／碰撞足跡驗證。
