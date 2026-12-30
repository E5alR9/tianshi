# ORBIT Z（car 9）美觀建模里程碑二（m2）交件包

- **車輛**：ORBIT Z（car 9，原創超跑）
- **分支**：`candidate/orbit-z-grok`（不碰 `main`、`gh-pages`、共用物理與封包腳本，不上線）
- **公開交件目錄**：`candidates/orbit-z-m2/`（不含任何 `.blend` 或 `.glb`）
- **私人原檔目錄**：`/workspace/tianshi/private-handoff/orbit-z/m2/`（標註：私人原檔，未確認公開授權）
- **建置確定性**：`PYTHONHASHSEED=0 /home/box/.local/bin/blender -t 1 -b --python candidates/orbit-z-m2/tools/build_m2.py`，`accept_m2.sh` 重建 near 與 far 皆與交件檔 **byte-identical**。

---

## 1. 頂點 / 三角面數對照（原檔 → m1 → m2）

| LOD | 指標 | 原始（original） | m1（v10b） | m2 候選 | 說明 |
|---|---|---:|---:|---:|---|
| **near**（`car9_m2_near.bin`） | 頂點（stored） | 60,729 | 65,256 | **57,459** | uint16 餘量 **8,077**（≥ 3,000 門檻，相較 m1 減 7,797） |
| **near**（`car9_m2_near.bin`） | 三角面 | 86,257 | 91,777 | **76,317** | 降面同時保留輪拱、鈑件線、立體卡鉗、內裝、多層燈組與車牌框 |
| **far**（`far9_m2_far.bin`） | 頂點（stored） | 14,915 | 16,255 | **17,631** | 由新 near 直接重建，≤ 20k 目標內，uint16 餘量 **47,905** |
| **far**（`far9_m2_far.bin`） | 三角面 | 17,448 | 18,378 | **25,299** | 輪胎圓滑、五輻鋁圈與紅色卡鉗遠距仍清楚可辨 |

### 公開 `.bin` SHA256
- `car9_m2_near.bin`：`0dfb7eade7aad32c01e544a68b452e47fd54d269eed92fa820f3d367bb463cd4`
- `far9_m2_far.bin`：`2ac734526d5124956f83a190140a5244de88b22cc661cf241402f9f126ec59cc`

---

## 2. 本階段美觀與結構改動摘要

1. **車身曲面平順與頂點餘量**：在鎖定輪拱開口、邊界、車高、軸距的前提下，對低曲率內側 `g0_m1` 減面並做輕量 Taubin 平順化，`new_me.validate(verbose=False)` 零警告；near 頂點降至 57,459（餘量 8,077）。
2. **固定煞車卡鉗（`g5–g8`，唯一使用 `role 12`）**：重建弧形 6 活塞單體卡鉗（near 每組 240v，far 每組 74v），與輪圈及碟盤 360° 旋轉無干涉。
3. **玻璃與實體內裝**：私人 `.blend`/`.glb` 的 `m2` 玻璃設為透明深色玻璃，車艙內含中控台、雙環儀表、平底三輻方向盤、中船排檔、雙筒形賽車座椅、後視鏡，以及後玻璃下的 V10 引擎進氣歧管與 X-brace；實測內裝與玻璃最小間隙 **29.77 mm**（零重疊、零共面）。
4. **鈑件分縫**：遊戲 `.bin` 以 BVH 貼合 `m3` 分縫線呈現車門、前蓋、後引擎蓋分縫；**私人 `.blend`/`.glb`** 另外將左門、右門、前蓋、後引擎蓋拆為 4 件各自封閉（watertight，`0` 開放邊、`0` 非流形邊、與車身 `0` 重疊）的獨立零件，供後續拆件／損傷研究。
5. **多層頭尾燈與車牌框**：頭燈增設凹陷 `m14` 燈杯、`m6` 鍍鉻投射燈框與眉脊、`m8` LED 核心、`m13` 琥珀角燈；尾燈增設 `m14` 燈殼、`m6` 導光飾條、3D `m9` 燈鰭與 `m13` 方向燈條；車牌外圍增設 `m25`/`m27`/`m6` 固定件與後牌照燈座，**`role 28` 維持 100% 原封不動（8 頂點 / 4 三角面）**。
6. **Far LOD 由新 Near 直接重建**：保留圓形輪胎、五輻鋁圈、輪轂蓋與紅色卡鉗可辨度，頂點控制在 17,631。

---

## 3. 驗收項目結果表

| 項目 | 結果 | 關鍵證據 / 數值 |
|---|---|---|
| **項目 1：`accept_m2.sh` 重建一致性** | **通過** | `NEAR_REBUILD_IDENTICAL: PASS`、`FAR_REBUILD_IDENTICAL: PASS`、`NO_PRIVATE_FILES_IN_PUBLIC: PASS`（詳見 `accept_run.log`） |
| **項目 2：`check_m2.mjs` 結構 / 五大坑** | **通過** | header `ax=[1.446, 1.436, 0.372]` 一致、groups `0..8` 齊全、`plate28` 8v/4f 完全一致、bbox 偏差 ≤ 0.097%、零法線/退化面/越界索引/混用材質皆為 0、`role 12` 僅 `g5–g8`、無 >0.1 mm 焊接、near 餘量 8,077、far uint16（詳見 `check_m2.json`） |
| **交件自驗：私人分件封閉與重疊** | **通過** | near & far 的 `door_L` / `door_R` / `front_lid` / `engine_cover` 皆 `open_edges=0`、`non_manifold_edges=0`、`overlap_with_body=0`（詳見私人目錄 `panels_report.json`） |
| **交件自驗：動態掃描（原檔 vs m2）** | **通過** | `ALL_NO_WORSE: True`；全部 8 組（near/far × g1..g4）碰撞姿態數皆 ≤ 原檔，360° 輪胎旋轉對卡鉗 0 干涉，左右對稱（輪心 X 差 0.0 mm、卡鉗 L/R 對稱）（詳見 `sweep_orig_vs_m2.csv`） |
| **項目 6 + 交件自驗：實機隔離車庫 3D WebGL（near & far）** | **通過** | `webglReady=true`、`Start-09.bin` & `Mesh-1.bin` 200 OK、外部 WS/HTTP 隔離 0 漏連、**0 console error / 0 warning**、燈罩未遮燈、無重疊/開放邊、材質正確；near & far 皆完成前/側/後三視角截圖（詳見 `ingame/ingame_report.json`） |
| **項目 7：Blender 前後對照渲染（m1 vs m2）** | **通過** | 同相機同打光 24 張原圖 + 12 張左右拼接對照圖（`renders/compare_*.png`） |
| **項目 8：私人原檔分離與標註** | **通過** | `.blend`/`.glb` 僅存於 `/workspace/tianshi/private-handoff/orbit-z/m2/`，附 `README.md` 與 `SHA256SUMS`，公開 repo 零 `.blend`/`.glb` |

---

## 4. 原檔 vs 候選（m2）動態掃描量測摘要

掃描條件：依 `physics0.js` 前輪轉向極限 `±0.52 rad`（含內輪 Ackermann 最大 `±42.22°`）、懸吊行程 `-40..+60 mm`（含靜態 `0 mm`）、360° 輪胎旋轉對固定卡鉗間隙檢查。完整逐列資料見 `sweep_orig_vs_m2.csv`。

| LOD / 輪組 | 靜態轉向碰撞姿態（原 → m2） | 靜態最小間隙 mm（原 → m2） | 全行程碰撞姿態（原 → m2） | 全行程最小間隙 mm（原 → m2） | 360° 卡鉗干涉 | 結論 |
|---|---:|---:|---:|---:|---|---|
| near `g1` (FL) | 9/9 → **1/9** | -129.73 → **-13.07** | 54/54 → **43/54** | -164.41 → **-55.66** | 0（通過） | 通過（優於原檔） |
| near `g2` (FR) | 9/9 → **1/9** | -129.73 → **-14.22** | 54/54 → **41/54** | -164.41 → **-56.63** | 0（通過） | 通過（優於原檔） |
| near `g3` (RL) | 1/1 → **0/1** | -13.07 → **+0.00** | 6/6 → **5/6** | -43.75 → **-37.25** | 0（通過） | 通過（優於原檔） |
| near `g4` (RR) | 1/1 → **0/1** | -13.07 → **+0.00** | 6/6 → **5/6** | -43.75 → **-37.26** | 0（通過） | 通過（優於原檔） |
| far `g1` (FL) | 9/9 → **9/9** | -129.73 → **-21.94** | 54/54 → **54/54** | -164.41 → **-64.54** | 0（通過） | 通過（無惡化，深度減小） |
| far `g2` (FR) | 9/9 → **9/9** | -129.73 → **-22.19** | 54/54 → **53/54** | -164.41 → **-64.81** | 0（通過） | 通過（優於原檔） |
| far `g3` (RL) | 1/1 → **1/1** | -12.21 → **-6.01** | 6/6 → **6/6** | -45.30 → **-43.28** | 0（通過） | 通過（無惡化，深度減小） |
| far `g4` (RR) | 1/1 → **1/1** | -12.21 → **-6.01** | 6/6 → **6/6** | -45.30 → **-43.29** | 0（通過） | 通過（無惡化，深度減小） |

---

## 5. 可重跑腳本

- 完整重建與一致性驗收：`bash candidates/orbit-z-m2/tools/accept_m2.sh`
- 結構與五大坑檢查：`node candidates/orbit-z-m2/tools/check_m2.mjs`
- 原檔 vs m2 動態掃描：`PYTHONHASHSEED=0 /home/box/.local/bin/blender -t 1 -b --python candidates/orbit-z-m2/tools/sweep_selfcheck_m2.py`
- 實機隔離車庫 3D WebGL 驗證（near + far）：`node candidates/orbit-z-m2/tools/test_ingame_m2.cjs`
- Blender 前後對照渲染與拼接：`/home/box/.local/bin/blender -t 1 -b --python candidates/orbit-z-m2/tools/render_compare_m2.py`

---

## 6. 仍未到位之處（誠實盤點）

1. **私人 `.blend`/`.glb` 獨立鈑件切線鋸齒**：4 片可拆鈑件（`door_L`、`door_R`、`front_lid`、`engine_cover`）以包圍盒從既有三角網格切分並封口，雖達 0 開放邊 / 0 非流形邊 / 0 重疊，但邊緣沿葉子板／車門交界有輕微三角鋸齒（遊戲 `.bin` 維持一體化車身無鋸齒）；後續如需遊戲內動態拆件，建議改用平滑刀切（knife-project）重整邊緣迴圈。
2. **遊戲內前蓋分縫線在極低仰角略呈虛線感**：`m3` BVH 貼合分縫帶在部分高曲率前蓋弧面與車漆距離極近，實機正面近拍偶見細微斷續，m3 可略微增加法向微偏移（~0.8 mm）或改為幾何凹槽。
3. **滿行程懸吊（`+60 mm`）下輪胎與輪拱內襯仍有既有接觸**：相較原檔已大幅改善（如 near 前輪靜態碰撞由 9/9 降至 1/9、後輪由 1/1 降至 0/1，最大侵入深度由 -164.41 mm 改善至 -55.66 mm），但在鎖定輪拱外開口與胎徑前提下，極限壓縮仍會碰到內部 `m4`/`m5` 內襯，須待共用物理／輪拱規範定案。
4. **遊戲內 `.bin` 玻璃著色器為反射暗色玻璃**：`coach.frag` 對 `m2` 未開 alpha blend，因此車艙內裝與 V10 引擎室目前在 Blender `.blend`/`.glb` 清晰可見，在遊戲車庫 WebGL 下仍呈現深色反射玻璃（屬引擎共用 shader 行為，本階段不改共用程式）。

---

## 7. 待 Dot / 上游協助事項

1. **m1 公開 repo 舊檔清理評估**：`candidates/orbit-z-m1/` 目前仍留有舊階段的 `.blend`/`.glb`；依規則本階段不改寫歷史亦不動 m1 目錄，請 Dot 評估後續是否清理。
2. **遊戲內鈑件脫落機制**：私人 `.blend`/`.glb` 已備妥 4 片封閉獨立鈑件（`door_L`、`door_R`、`front_lid`、`engine_cover`），遊戲內拆件與綁定接口屬 Dot 範疇。
3. **遠景包壓縮（`Mesh-1.bin` + `meshRecords`）**：正式合入主線封包時，`far9_m2_far.bin` 須走既有封包流程重新壓縮並更新 `packages.js` 的 `meshRecords`（本階段不碰共用封包檔）。
