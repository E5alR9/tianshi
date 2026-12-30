# BMW M4 G82 候選進度紀錄

- 工作目錄：`/workspace/tianshi/bmw-m4/git-wt`
- 分支：`candidate/bmw-m4-grok`（只改動 `candidates/bmw-m4-g82/`，不動 `main`／`gh-pages`／共用檔）
- 最新完成里程碑：**v8**（減面與輪圈、內裝修正；原廠版與寬體版皆已建置、精簡驗收、對照圖逐張目視複核，私人原檔交接包已備妥）

## v8 完成重點（對照基準 v7 fac097d）
1. **減面**：只減看不到的幾何（輪拱內襯與內側、底盤護板、輪胎內側環向與胎紋、煞車碟、卡鉗、內裝地板／隔板／內襯／門板／柱內側）。near 叢集格距維持 0.024 m，未拆檔，索引維持 uint16。原廠版 near 61,517 → 54,440（餘量 11,095）；寬體版 near 64,766 → 57,412（餘量 8,123），皆 ≤ 62,535。逐物件表見各版 REPORT.md。
2. **原廠輪圈 826M**：原廠版改為 5 組 Y、共 10 根粗輻，亮銀倒角邊（role 6）加黑色輻面（role 3）；寬體版輪圈未改。
3. **坐墊與靠墊**：同光源色票比較後選最黑的 role 3 亮黑飾條（俯視亮度 0.5631，v7 的 role 5 為 0.7638）。
4. **排檔桿**：縮小為短桿比例，桿頂約在中控台上方 59 mm。
5. **儀表板後方漏漆**：兩端與擋風玻璃底部補黑色封板；駕駛座視角的車漆色像素原廠版 2,766 → 4。
- 碳纖斜紋、按鍵字樣、頭燈外罩本段不做。arch(y) 未變。旋轉件 group 1..4 無 role 12/9/13。
- 報告、驗收腳本、數據與對照圖（左 v7、右 v8）在 v8/stock/、v8/widebody/。
- 私人原檔在 /workspace/tianshi/private-handoff/bmw-m4-g82/v8/，待 Grok Bot 上傳轉交 Dot。

## v8 未完成處
- 第 3–6 項：改由 Dot 負責、未驗收。
- 頭燈外罩、碳纖斜紋、按鍵字樣依指示留待後續。
- 坐墊 role 3 的判定來自 Blender 預覽；遊戲著色器內 role 5／16 基礎色較暗，需 Dot 在遊戲內確認。

## v7 完成重點（對照基準 v6 `3152f72`）
1. **座艙內側零車身漆外露**：完整補齊左右門板內飾（扶手、碳纖飾條、金屬門把、防刮門檻）、A/B/C 柱內飾板、車頂內襯、地毯與前後隔板；駕駛座與副駕兩側對照圖皆確認零車身漆外露。
2. **M 碳纖桶椅辨識度**：前後座坐墊、靠墊改為霧面黑色（`role 5`，取代 v6 棕色 `role 22`）；椅背一體式外殼、外側護翼與中央碳纖腿托維持亮面碳纖（`role 4`）加細金屬底環。
3. **原廠 G82 M Steptronic 短方頭排檔桿**：移除圓頭，改為短方頭梯形手槍握把造型，具金屬側飾框、頂部方形 P 鍵、Drivelogic 撥鍵與駕駛側（`+X`）解鎖按鍵。
4. **尾燈燻黑燈殼層次 + 前氣簾與輪拱內襯收邊**：
   - 尾燈採深色燻黑光學燈室（`role 16`）＋ 既有 `role 2` 深色玻璃階梯外框、上下燈眉、燻黑背板與分隔層板（保留浮空 `role 9` 燈絲不被不透明 `role 2` 遮擋）。
   - 前氣簾出口新增成型翻邊與前輪拱內襯隔板收口，維持導風貫通且無懸空縫隙。
5. **輪圈倒角與中心沉頭細節**：原廠版 Style 826M 雙層交錯 Y 輻 + 45° 倒角過渡 + 中心沉頭 5 孔螺栓凹槽；寬體版維持 7 雙輻設計並補上 45° 倒角、雙層交錯肋與中心沉頭 5 孔凹槽；旋轉件（group 1..4）零 `role 12 / 9 / 13`。
- 頭燈透明外罩繼續等 GPT，本段未動；輪拱線 `arch(y)` 0 mm 變動。
- 原廠版／寬體版交件報告、驗收腳本、數據與 6 組左右對照圖（左 v6、右 v7）位於 `v7/stock/`、`v7/widebody/`。
- 私人原檔（`.blend`、`.glb`、`README.md`、`SHA256SUMS`）位於 `/workspace/tianshi/private-handoff/bmw-m4-g82/v7/`，待 Grok Bot 上傳轉交 Dot。

## v7 未完成處
- 頭燈透明外罩等待 GPT 回覆。
- 第 3–6 項：改由 Dot 負責、未驗收。
- 為節省 CPU，各版單次建置並以 `--skip-rebuild` 執行精簡驗收。

## 續跑方式
```bash
cd /workspace/tianshi/bmw-m4/git-wt
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 nice -n 19 /home/box/.local/bin/blender -b -t 2 --python-exit-code 1 --python candidates/bmw-m4-g82/v8/tools/build_m4_v8.py -- stock
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 nice -n 19 /home/box/.local/bin/blender -b -t 2 --python-exit-code 1 --python candidates/bmw-m4-g82/v8/tools/build_m4_v8.py -- widebody
```
