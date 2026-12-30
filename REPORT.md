# 天駛 Ferrari F40（carlist[16]）外觀精修里程碑一報告

- 基準版本：`origin/main`（`6f4e82f95481a1f1e4507478b2afa3917fc6cd7a`）
- 候選分支：`candidate/f40-grok`
- 產出檔案：
  - `candidates/f40/media/car16.bin`（near：**60,675 頂點、82,694 面、uint16**，`1,224,284` bytes，SHA256 `26b89c4cdb419a1a21d83a82d336d5ae56c3e5473c4add072ccb914c353d6f3d`）
  - `candidates/f40/media/far16.bin`（far：**17,344 頂點、21,456 面、uint16**，`336,884` bytes，SHA256 `d0ee8c53de31fb0d98c43eb3eb2b4ac21f23276705d08d81bce1c5bc2639b6bd`）
- 重建腳本：`candidates/f40/tools/build_fix.py`（呼叫 `build_f40.py` 與 `build_far_blender.py`，位元組可重現）

---

## 一、里程碑一完成項目（外觀 1–8）

1. **車身比例與面型**：總長由 `4493.5 mm` 精準收斂至 Ferrari Classiche 原廠規格 **`4358.0 mm`**（寬 **`1970.0 mm`**、高 **`1124.0 mm`**、軸距 **`2450.0 mm`**）；輪拱開口高度嚴格維持不抬高（程式斷言確認 `dz <= 0`）。重塑前後輪拱隆起肩線、車門中段收腰與前後保險桿輪廓，並補上貫穿車側的黑色水平腰線飾條（`role 5`）。
2. **彈出式頭燈與下方燈組**：移除原模型突出的頭燈隆起，改為收合狀態平整車漆燈蓋（`role 1` + 細黑縫線 `role 5`）；前鼻斜面上配置內縮方形駕駛／霧燈（`role 8`）與外側琥珀方向燈（`role 13`），外覆斜向平整透明罩（`role 2`），前保桿兩側加上煞車冷卻進氣口。
3. **真實深度 NACA 進氣口**：車頭蓋 2 處、車側上方 2 處與後輪前方車側下方 2 處，皆建立具真實內凹深度的立體 NACA 進氣槽與深色進氣喉。
4. **Lexan 後窗百葉**：重製為雙排各 11 片階梯狀 Lexan 百葉槽，透過百葉可見下方雙 Behr 中冷器（`role 7`）、V8 進氣歧管（`role 11`）與紅色汽門室蓋（`role 12`）。
5. **一體式寬尾翼**：兩端外角圓弧包覆與側面收順，維持與後葉子板一體化寬體比例。
6. **可見內裝與外露車架**：座艙內新增 2 張 F40 碳纖殼（`role 4`）＋紅布桶椅（`role 12`）、儀表台與指針遮光罩、裸露金屬排檔座、駕駛側（`+X` 左駕）三輻 Momo 方向盤、後方外露管狀鋼管車架（`role 7`）與碳纖門檻（`role 4`）。
7. **五輻中心鎖加深唇輪圈與原廠胎徑**：完全重建 `group 1–4` 17 吋 Speedline 五輻深唇輪圈（亮銀深唇與 20 顆周邊螺絲 `role 6`、星形五輻 `role 7`、中心鎖六角螺帽與 330 mm 煞車碟盤 `role 11`、輪胎 `role 10`，旋轉件 **0 面 `role 12`**）。前胎校正至 **245/40 ZR17**（直徑 `627.8 mm`、半徑 `0.3139 m`、寬 `245 mm`）；後胎校正至 **335/35 ZR17**（直徑 `666.3 mm`、半徑 `0.33315 m`、寬 `335 mm`），四顆固定卡鉗（`group 5–8`）同步對齊新碟盤中心。
8. **材質分件與 far 破面修復**：沿用現有全域 role、未新增材質；移除歐規後保桿表面 180 面不正確反光件（保留上方雙圓尾燈內紅圈 `role 12`）。使用 Blender 5.3.1 由精修後的 `near` 重新逐 `(group, role)` 減面並重算法線重建 `far16.bin`（17,344 頂點、21,456 面），徹底消除原 `far` 車門／車頂破面，且維持 `uint16` 與 0 零法線、0 退化面。

---

## 二、里程碑四項檢查結果（`candidates/f40/tools/accept_f40.sh`）

| 檢查項目 | 結果 | 詳細數據 |
|---|---|---|
| 1. 檔案可開可匯出／可重現重建 | **PASS** | `build_fix.py` 重建 `car16.bin` 與 `far16.bin` 與版本庫檔案 SHA256 位元組完全一致 |
| 2. 格式檢查 | **PASS** | `near`（60,675v / 82,694t，`uint16`）與 `far`（17,344v / 21,456t，`uint16`）：`header=True`、`groups=0..8`、`plate=8v/4t`、`zeroN=0`、`degen=0`、`badIdx=0` |
| 3. role 12 規則 | **PASS** | 旋轉件 `group 1–4` 皆為 **0 面 `role 12`**；固定件保留卡鉗（`group 5–8` 各 43 面）與車身固定橘紅件（`near group 0` 284 面、`far group 0` 98 面）；未新增全域材質 |
| 4. 範圍與共用檔保護 | **PASS** | 分支 `candidate/f40-grok`，異動僅在 `candidates/f40/` 內；`Mesh-3.bin`、`Start-16.bin`、`packages.js`、`index.html`、`track.js`、`practice-worker.js`、`coach.vert`、`coach.frag` 與 `6f4e82f` 位元組完全一致；質量維持 `1240 kg` |

> 另已完成共用封裝暫存驗證（`package_fix.py`），詳見 `candidates/f40/INTEGRATION.md`。碰撞、穿模與轉向掃掠依分工交由 Dot 執行，本次未跑掃掠。

---

## 三、對照圖與藍圖／實車疊圖

所有圖片位於 `candidates/f40/renders/`（以相同鏡頭、相同打光渲染 `6f4e82f` 基準 vs M1 精修）：

- 前後對照（同鏡頭同打光）：
  - `candidates/f40/renders/compare_front.png`（正面）
  - `candidates/f40/renders/compare_rear.png`（背面）
  - `candidates/f40/renders/compare_side.png`（側面）
  - `candidates/f40/renders/compare_front34.png`（前 3/4）
  - `candidates/f40/renders/compare_rear34.png`（後 3/4）
  - `candidates/f40/renders/compare_far.png`（`far` 破面修復前後對照）
- 原廠藍圖與實車照片對照：
  - `candidates/f40/renders/overlay_blueprint_side.png`（側面藍圖疊圖）
  - `candidates/f40/renders/overlay_blueprint_front.png`（正面藍圖疊圖）
  - `candidates/f40/renders/overlay_blueprint_top.png`（上視藍圖疊圖）
  - `candidates/f40/renders/overlay_photo_compare.png`（實車前後 3/4 照片並排對照）

**藍圖與照片來源**：
- 藍圖：**US Design Patent D306,274**（Ferrari S.p.A. / Pininfarina，Leonardo Fioravanti，1990-02-27，Fig. 1 側視、Fig. 2 正視、Fig. 6 上視），取自 Silodrome 公開專利圖檔（`https://silodrome.com/ferrari-f40-patent-drawings/`）。
- 實車照片：Wikimedia Commons（`Ferrari_F40_front.jpg`、`Ferrari_F40_rear.jpg`）。

---

## 四、誠實檢討：目前仍不像真車的地方（待下一輪精修）

從三視專利藍圖疊圖與實車照片比對，我們誠實列出以下差距：

1. **前鼻上視收尖與座艙／尾翼寬度輪廓**：受限於保留原網格拓樸，`overlay_blueprint_top.png` 與 `overlay_blueprint_front.png` 顯示原殼體前角仍比 Pininfarina 專利圖方正、略寬，車頂與前擋弧度略高於 Fig. 1，且尾翼兩側直立端板外緣仍略厚直。
2. **彈出式頭燈蓋與引擎蓋 NACA 交界**：由於原車頭蓋與葉子板是連續曲面三角網格，未做布林挖孔直接貼合平整燈蓋與 NACA 凹槽，近看在前 3/4 角度仍有少許與原曲面交錯的鋸齒陰影。
3. **原網格左右半邊玻璃法線／繞序不對稱**：原版 `6f4e82f` 的前擋與後窗有一側三角面繞序反轉，導致正面渲染出現左右明暗分界（M1 尚未重整原玻璃繞序，應於下一階段統一修法線）。
4. **車門側面曲率與細節**：原車門側面多邊形密度較低，雖已加入輪拱肩線、收腰與立體 NACA 槽，但門把手凹槽、後葉子板五格散熱鰭片立體度與高光折線仍不及狂野飆車／地平線等級的掃描曲面。
5. **前胎縮小後與單一 `uAxle.z` 的離地互動**：前胎校正為原廠 245/40 ZR17（半徑 `0.3139 m`，較後胎 `0.33315 m` 小 `19.25 mm`）且輪拱嚴格未抬高，實機中需由 Dot 確認單一 `uAxle.z` 下前輪視覺離地高與轉向掃掠餘裕。
