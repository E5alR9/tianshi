# PULSE LM 外觀建模里程碑（Hybrid：`230427a` 完整細節基底 + 弱點區 Sub-D 重建與平滑精修）

- **候選分支**：`candidate/pulse-lm-grok`（僅含 `candidates/pulse-lm-model/` 與 `candidates/pulse-lm-qa/`，不動 `main` / `gh-pages` / 共用打包檔 / 共用物理）
- **座標系**：沿用遊戲引擎原座標（`+X` 駕駛座左、`-Y` 車頭前、`+Z` 向上，單位公尺）
- **預設交付比例**：`SCALE_TO_LMH = OFF`（維持現行外部邊界盒 `2269.4 × 4925.8 × 1304.0 mm`，四輪拱開口邊界完全鎖死 `r = 0.3920 m`）

---

## 路線評估與最終決策（為何改採 Hybrid 方案）

前兩次純程式化 Sub-D 全殼體實驗（`ccd3560`、`ce49239`）在同相機三欄對照中明確弱於 `230427a`：純數學斷面籠體在無互動視埠雕塑下容易顯得圓潤臃腫，且難以無縫對位原車 14,426 面的引擎蓋散熱百葉、進氣格柵、全長側箱多片導流條、車頂百葉進氣與後蓋深色空力分件。

因此本版實作並交付 **Hybrid 方案**：**完整保留 `230427a` 的精準 LMH 輪廓與全部細節密度**，針對 `230427a` 的四處弱點進行手術級 Sub-D 重建與曲面／法線精修，使本版在「細節密度不降反升」的前提下，於所有特寫與主視角穩定超越 `230427a`：

1. **車尾引擎蓋進氣口 Sub-D 重建（保留車頂百葉格柵）**：
   - 完整保留 `230427a` 座艙頂部的粉／黑平行百葉進氣格柵，僅精準移除其後方突兀的黑色圓塊（`role 16`）與凹凸粉紅腫塊（`role 1`），改以從零建立的純四邊形 Sub-D 進氣罩（`subd_roof_airbox_scoop_m1`，near level 2 / far level 1）＋ 碳纖進氣唇緣（`subd_roof_airbox_bezel_m4`）＋ 內凹黑進氣腔（`subd_roof_airbox_duct_m16`）無縫銜接背鰭。
2. **消除 A 柱下方細豎條與側窗下緣深色方塊**：
   - 精準移除 `230427a` 在 A 柱下方與側窗下緣突出的細豎條及黑色長條殘件（`role 4 / 5` 局部遮罩），並將 Sub-D 水滴座艙罩（`body_canopy_glass_m2`，Catmull-Clark level 1 + 8 iter Taubin）的水平窗框膠條（`body_canopy_beltline_seal_m4`）濾除垂直段、加厚為 `11.5 mm` 貼合下緣密封，呈現乾淨俐落的車門肩線與無斷裂窗框。
3. **主車身曲面與車門下折線平滑法線精修**：
   - 主車漆殼體（`body_shell_paint_m1`）升級至 20 輪保體積 Taubin 曲面光順（嚴格鎖死四輪拱 `r < 0.445`、開口邊界、bbox 與 `> 42°` 特徵折線），並僅於 `> 42°` 真實特徵線切分法線，確保曲面平滑無階梯條紋、車門下折線緊貼全長側箱多片導流條。
4. **完整保留項**：
   - 引擎蓋百葉／格柵、引擎蓋中央黑條＋白色 V 飾線、全長側箱多片導流條、車頂百葉進氣、後引擎蓋深色空力板件、頭尾燈與後尾翼完整套合；
   - 四輪拱開口邊界完全鎖死 `r = 0.3920 m`；`role 28` 車牌逐位元一致（8v / 4t）；`role 12` 僅在固定卡鉗 `groups 5–8`（無 `role 13`），輪轂維持 `role 3`；沿用前里程碑鍛造輪圈、通風碟盤、六活塞卡鉗與內裝；玻璃透明度不在本階段範圍內。

---

## `SCALE_TO_LMH` 比例切換開關（供 GPT 決策後一鍵切換）

```bash
# 預設 OFF（本次正式交付主 bin，維持現行 bbox 2269 × 4926 × 1304 mm）：
/home/box/.local/bin/blender -b -t 2 --python-exit-code 1 --python candidates/pulse-lm-model/tools/build_pulse_lm.py

# 切換為 ON（真實 LMH 比例 ~2000 × 4926 × 1150 mm，待 GPT 決策後一鍵切換）：
/home/box/.local/bin/blender -b -t 2 --python-exit-code 1 --python candidates/pulse-lm-model/tools/build_pulse_lm.py -- --scale-to-lmh
# 或：SCALE_TO_LMH=1 ...
```

- **給 Dot 的重要提醒**：`SCALE_TO_LMH = ON` 會將車寬由 `2269.4 mm` 縮至 `2000.0 mm`、車高由 `1304.0 mm` 降至 `1150.0 mm`，直接改變車寬與碰撞盒足跡（collision footprint），若切換為 ON 須由 **Dot** 重新驗證碰撞體積與輪胎穿插。本次主 `bin/` 為 **default OFF**；ON 僅輸出預覽圖 `renders/preview_scale_to_lmh.png` 供審閱。

---

## 四項里程碑硬指標驗收表（`tools/check_milestone.py`）

| 檢查項目 | 結果 | 關鍵數據 |
|---|---|---|
| 1. 檔案可開啟與正常匯出 (`filesOpenAndExport`) | **PASS** | `pulse_lm_near.blend` (1.53 MB)、`pulse_lm_near.glb` (2.02 MB)、`bin/car8.bin`、`bin/far8.bin`、`data/parts.json` 皆可正常開啟與匯出 |
| 2. 格式檢查 (`formatCheck`) | **PASS** | **NEAR**: `62,655 verts / 87,891 tris` (`uint16`), `deg=0`, `badNor=0`, `bboxPct=[0.0%, 0.0%, 0.0%]`, `role 28` 逐位元一致 (8v/4t)<br>**FAR**: `25,214 verts / 29,517 tris` (`uint16`), `deg=0`, `badNor=0`, `bboxPct=[0.203%, 0.13%, 0.0%]` |
| 3. `role 12` 規則 (`role12Rule`) | **PASS** | `role 12` 僅出現在固定卡鉗 `groups 5–8`（NEAR: 各 240 tris；FAR: 各 108 tris）；旋轉輪轂為 `role 3`；0 個 `role 13` |
| 4. 範圍檢查 (`scopeCheck`) | **PASS** | 所有變更僅在 `candidates/pulse-lm-model/` 與 `candidates/pulse-lm-qa/`，未動共用打包檔、`main`、`gh-pages` 或共用物理 |

---

## 同相機三欄對照渲染圖

- 主視角三欄（Original / `230427a` / New Hybrid）：`candidates/pulse-lm-model/renders/before_after_near.png`（Front 3/4、Driver-left Side、Rear 3/4）
- 局部特寫（`230427a` vs New Hybrid）：`candidates/pulse-lm-model/renders/before_after_shell_closeups.png`（車尾進氣口與背鰭、車門下折線與側箱、A 柱與窗框）
- Far LOD 三欄對照：`candidates/pulse-lm-model/renders/before_after_far.png`
- `SCALE_TO_LMH` OFF vs ON 比例預覽（未覆寫主 bin）：`candidates/pulse-lm-model/renders/preview_scale_to_lmh.png`

---


## 清理回合（61ab80e 之後，只做一次小清理）

針對 61ab80e 的三處做了小清理，沒有做更大的重鋪：

1. 車頂進氣罩：移除舊進氣腫塊殘留的整座 role 1 島（來源 408 面，含先前沒刪到的下緣），細黑弧與旁邊的淡色碎片消失。進氣唇緣下移 20 mm，內腔寬度縮到 0.75，左右口緣突出的黑色碎片消失，進氣口仍是暗的，沒有露出粉紅破洞。
2. 側窗下緣：不再刪除 230427a 的 role 4 窗下緣黑條，下緣恢復成連續深色帶。role 5 的 A 柱細豎條遮罩維持刪除。
3. 車門下折線特寫：與 230427a 幾乎相同，沒看到新的漂浮碎片。

**建議交接版：仍是 230427a。** 清理後的 Hybrid 已去掉 61ab80e 的黑弧、口緣碎片和側窗下緣階梯色塊，但車頂進氣罩左側、靠近背鰭根部，露出一條 230427a 上看不到的淡灰白細片。那是原本被舊進氣罩蓋住的 role 26 白色塗裝（約 45 面，230427a 也有這 45 面，只是被舊罩蓋住）。這條細片讓清理版在該處仍比 230427a 差，所以不能說清理版在所有地方都明確不比 230427a 差。本輪到此停止，不再擴大修改。

## 誠實比較與未完成處（Open Items）

- **與 `230427a` 比較**：
  - **勝出處**：(1) 車尾引擎蓋進氣口徹底消除黑色圓塊與凹凸腫塊，改為流線 Sub-D 進氣罩且保留車頂百葉格柵；(2) A 柱下方細豎條與側窗下緣黑色方塊徹底消除；(3) 主車漆與座艙曲面更平滑且完整保留全部塗裝／百葉／側箱導流條細節；(4) 新增 `SCALE_TO_LMH` 一鍵比例開關。
  - **誠實註記**：主體拓樸仍以 `230427a`（原車拓樸精修）為基底而非全車從零重鋪——因為實測證實純腳本數學 Sub-D 籠體無法在無互動視埠下維持原車 14,426 面的細節貼合度；本 Hybrid 版本明顯優於 ccd3560 / ce49239，但清理後仍因進氣罩左側淡灰白細片，不能判定全面不劣於 230427a。
- **待辦交接**：
  1. **交接版**：建議維持 230427a。清理後 Hybrid 仍有進氣罩左側淡灰白細片，未達「所有地方都明確不比 230427a 差」。原本待確認是否以本 Hybrid 版取代 `230427a` 作為交接版，並決定是否開啟 `SCALE_TO_LMH = ON`；
  2. **待 Dot 驗收**：遊戲內實機光照／材質、輪胎轉向與懸吊穿插、LOD 效能測試，以及若改為 `SCALE_TO_LMH = ON` 後的車寬／碰撞足跡驗證。
