# BMW M4 G82（2020 後驅 Competition）原廠版 v9 交件報告

- 分支：`candidate/bmw-m4-grok`（僅修改 `candidates/bmw-m4-g82/`）
- 基準版：`v8`（`f43ac00`）
- 本版定位：整車四視藍圖比例疊圖校正 + BMW 官方低角度前 3/4 新聞照比對修正 + 排檔桿圓角 + 826M 輪圈分叉／輻條寬度照原廠照片修正 + 坐墊／靠墊改回 `role 5`

## 1. 官方規格與參考來源（第三方原圖與疊圖僅存私人區，未入公開 repo）
1. **BMW PressClub Global 官方規格（2020/09 起適用，M4 Competition Coupé RWD 8AT）**：
   - 來源：`https://www.press.bmwgroup.com/global/article/detail/T0321410EN/specifications-of-the-bmw-m4-coup%C3%A9-and-the-bmw-m4-competition-coup%C3%A9-valid-from-09/2020?language=en`
   - 來源（西語 PDF 規格附檔）：`https://www.press.bmwgroup.com/spain/article/attachment/T0317575ES/461234`
   - 來源（Bitauto G82 規格覆核）：`https://www.bitauto.com/wiki/100536468672/`
   - 官方數據：全長 **4794 mm**、車寬（不含後視鏡）**1887 mm**、車高 **1393 mm**、軸距 **2857 mm**、前輪距 **1617 mm**、後輪距 **1605 mm**、前懸 **860 mm**、後懸 **1077 mm**。
2. **四視尺寸藍圖（對位基準：地面線 + 軸距 2857 mm，含側／前／後／頂視）**：
   - 來源：`https://www.the-blueprints.com/vectordrawings/show/20804/bmw_m4_g82/`
   - 私人區疊圖：`/workspace/tianshi/private-handoff/bmw-m4-g82/v9/reference/overlay_v8_stock_4view.png`（修正前）、`overlay_v9_stock_4view.png`（修正後）。
3. **BMW 官方 UK PressClub 新聞照（低角度前 3/4，São Paulo Yellow M4 Competition）**：
   - 來源：`https://www.bmwblog.com/2021/03/09/bmw-m3-m4-competition-uk-photos/`
   - 私人區對照圖：`/workspace/tianshi/private-handoff/bmw-m4-g82/v9/reference/compare_v9_press_front34.png`。
4. **BMW 原廠 Style 826M 19"/20" 輪圈實拍**：
   - 來源：`https://api.store.baum-bmwshop24.de/media/catalog/product/3/6/36108093837_1.jpg`

## 2. 比例量測表（官方／藍圖量測 vs 模型 vs 偏差，修正前 v8 → 修正後 v9）

| 量測項目 | 官方／藍圖目標 | v8 修正前 | v8 偏差 | v9 修正後 | v9 偏差 | 說明 |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| 全長（mm） | 4794.0 | 4811.9 | +17.9 (+0.37%) | **4796.0** | **+2.0 (+0.04%)** | 縮回前保桿與尾端突出（含車牌微調 -2 mm 消除中柱穿模） |
| 車寬（不含後視鏡，mm） | 1887.0 | 1910.8 | +23.8 (+1.26%) | **1892.0** | **+5.0 (+0.26%)** | 收斂葉子板肩寬至目標 0.3% 內 |
| 車高（mm，含鯊魚鰭） | 1393.0 | 1398.2 | +5.2 (+0.37%) | **1391.8** | **−1.2 (−0.09%)** | 車頂弧線與鯊魚鰭對齊 1393 mm |
| 軸距（mm） | 2857.0 | 2857.0 | 0.0 (0.00%) | **2857.0** | **0.0 (0.00%)** | `YF=-1.537, YR=+1.320` 固定不變 |
| 前輪距 / 後輪距（mm） | 1617 / 1605 | 1617 / 1605 | 0 / 0 | **1617 / 1605** | **0 / 0** | 輪距與 rig 維持不變 |
| 前懸（mm，幾何設計／實測） | 860.0 | 870.6 | +10.6 (+1.23%) | **862.0**（幾何） | **+2.0 (+0.23%)** | `FRONT=-2.397` 對 `YF=-1.537` 為 860 mm；前車牌突出 2 mm |
| 後懸（mm，幾何設計） | 1077.0 | 1084.3 | +7.3 (+0.68%) | **1077.0** | **0.0 (0.00%)** | `REAR=+2.397` 對 `YR=+1.320` 為 1077 mm |
| 車頂弧線最高點高度（mm） | 1393.0 | 1391.6 | −1.4 (−0.10%) | **1391.8** | **−1.2 (−0.09%)** | 弧線順接快背斜面 |
| 車頂弧線最高點前後位置 y（mm） | ~+310 | +264 | −46 | **+296** | **−14** | 最高點後移對齊藍圖（+Y 為車尾方向） |
| A 柱底部位置 y / z（mm） | −850 / 974 | −620 / 952 | +230 / −22 | **−820 / 965** | **+30 / −9** | A 柱前移 200 mm，大幅縮短過長引擎蓋與過陡前檔 |
| A 柱頂部位置 y / z（mm） | −150 / 1353 | −20 / 1355 | +130 / +2 | **−140 / 1353** | **+10 / 0** | 前檔傾角與上緣對齊藍圖 |
| C 柱／快背後窗底端 y / z（mm） | +1820..1840 / 1055 | +1560 / 950 | −270 / −105 | **+1840 / 1045** | **+10 / −10** | 拉長快背車頂弧線並抬高行李廂上緣與尾燈位置 |
| 腰線高度（門中／後肩，mm） | 940..965 / 1020 | 945 / 966 | 0 / −54 | **950 / 1015** | **0 / −5** | 後輪肩線與行李廂折線抬高至接近實車 |

### 外輪拱線衝突回報（依規則未改動 `arch(y)`）
- 藍圖量測之前後外輪拱頂高度約 **720 mm**（±3 mm）；本模型既有固定函式 `arch(y)` 之前輪拱頂為 **796.5 mm**（+76.4 mm）、後輪拱頂為 **789.5 mm**（+69.4 mm）。
- 依規範「外輪拱線不准動，有衝突記下來回報、不要硬改」，`build_m4_v9.py` 之 `arch(y)` 與 `v8` AST 完全一致（驗收 `archFunctionUnchanged: true`）。此 69–76 mm 的輪拱高度差使前／後輪胎上方輪拱間隙視覺上大於實車。

## 3. 本版其餘修改項目
1. **低角度前 3/4 對照官方新聞照**：
   - 直立大雙腎：外廓略收窄並強化六角上折角與底部倒梯形切角，水平雙肋更俐落。
   - 頭燈：高度收薄並加入外側下切口與更細銳的雙 U 型 DRL 導光條。
   - 下氣壩：兩側進氣口改為較低斜的梯形輪廓，貼近實車前保桿下緣比例。
   - 引擎蓋稜線：加強從雙腎頂端向 A 柱延伸的雙 V 型 powerdome 隆起與中央凹槽。
2. **排檔桿加圓角**：M Steptronic 短方頭握把由銳角方塊改為圓角截錐曲面（`_shifter_pt`），頂面收口閉合無孔洞，兩側霧銀側飾條貼合圓弧側面。
3. **826M 輪圈（原廠版）**：依原廠實拍照片量測，將 Y 型分叉點由 `0.58 R` 內移至 **`0.43 R`**（19 吋約 104 mm 處），並將輻條寬度由約 32 mm 縮細為 **~15–16 mm**（單側半寬約 7.5–8 mm），保留 5 組 Y、共 10 輻交錯雙層＋亮面輻面（`role 6`）與深色側面（`role 3`）；旋轉件（group 1..4）零 `role 12 / 9 / 13`。
4. **坐墊、靠墊改回 `role 5`**：依遊戲著色器（`coach.frag`）表現改回霧面深色 `role 5`（不再使用 v8 的亮黑 `role 3`）。

## 4. 精簡驗收結果（原廠版 v9）

| 項目 | 結果 | 數據 |
| --- | --- | --- |
| Cinema 原檔 | PASS | 183,707 頂點 / 303,700 三角面 |
| Near 遊戲檔（uint16 ≤ 62,535） | **PASS** | **53,951 頂點**（餘量 11,584） / 99,294 三角面 / 1,243,196 bytes |
| Far 遊戲檔 | **PASS** | **12,041 頂點** / 20,837 三角面 / 269,534 bytes |
| Near SHA-256 | — | `d273dea45c160a14681577768b31e8d417b34da000b4c909726a1d6c9ed6988b` |
| Far SHA-256 | — | `a3f5358e8c7aacfc45a2c04d624097a94f7f5d3ca7f2831674da97d7a197b501` |
| `item2_format.pass` | **true** | 39 零件、`newGlobalRoles: []`、`headerMatchesRig: true`、`wheelRigUnchanged: true` |
| `archFunctionUnchanged` | **true** | 與 `v8/tools/build_m4_v8.py` AST 100% 一致 |
| 旋轉件（group 1..4）`role 12/9/13` | **0** | 全部為 0 |
| 檔案開檔驗證（`.blend` / `.glb`） | **PASS** | `.blend` 開啟渲染通過；`.glb` 匯入 26 網格物件通過 |
| 範圍檢查（`scopeOk`） | **true** | 僅 `candidates/bmw-m4-g82/` |

## 5. 可重跑驗收腳本與產出
- 建置：`OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 nice -n 19 /home/box/.local/bin/blender -b -t 2 --python-exit-code 1 --python candidates/bmw-m4-g82/v9/tools/build_m4_v9.py -- stock`
- 驗收：`bash candidates/bmw-m4-g82/v9/stock/accept_stock.sh --skip-rebuild`
- 對照圖（左 v8、右 v9）：`renders/compare_{side,front_34,low_front_34,rear_34,wheel,shifter,interior_driver,interior_passenger}.png`
- 私人原檔與疊圖：`/workspace/tianshi/private-handoff/bmw-m4-g82/v9/stock/` 及 `.../v9/reference/`

## 6. 仍不像真車的地方（誠實紀錄）
1. **外輪拱頂高度**：受限於固定 `arch(y)` 不得改動，前後輪拱頂仍比實車藍圖高約 69–76 mm，低角度看前輪拱上緣間隙仍偏大。
2. **頭燈透明外罩**：目前仍無外層透明燈殼，燈腔內元件直接外露，視覺較硬。
3. **雙腎與前保桿融合曲面**：雙腎外框與保桿烤漆間仍偏向分段摺面，缺少實車圓潤過渡的無框一體感。
4. **前保桿兩側氣簾與下擾流細節**：實車下進氣口具立體導風隔片與黑色蜂巢網，模型因頂點預算與純材質角色限制，為簡化深色進氣面。
5. **車側車門下折線與後輪拱肌理**：側裙上方腰線與後葉子板外鼓曲面比實車柔和，光影折線不如實車銳利。
6. **未完成處**：第 3–6 項由 Dot 負責；為節省 CPU 以 `--skip-rebuild` 執行精簡驗收；碳纖斜紋、按鍵字樣、頭燈外罩依既定範圍未做。
