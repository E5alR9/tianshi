# BMW M4 G82 寬體版 v9 交件報告

- 分支：`candidate/bmw-m4-grok`（僅修改 `candidates/bmw-m4-g82/`）
- 基準版：`v8`（`f43ac00`），並以本段修正後的 **v9 原廠版** 作為寬體疊圖基準
- 本版定位：繼承 v9 原廠版整車比例校正（車頂快背弧線、A/C 柱、腰線、前臉、排檔桿圓角、坐墊改回 `role 5`），完成寬體 vs 原廠側視／前視疊圖並量測每側外擴量，提出寬度合理性建議；寬體輪圈造型未改。

## 1. 寬體版 vs v9 原廠版疊圖量測（私人區疊圖）
- 私人區疊圖路徑：`/workspace/tianshi/private-handoff/bmw-m4-g82/v9/reference/overlay_v9_widebody_vs_stock.png`（上：側視疊圖，下：前視疊圖；青色線為 v9 原廠、洋紅線為 v9 寬體）。

| 項目 | v9 原廠版 | v9 寬體版 | 差異（總計） | 每側外擴量 |
| --- | ---: | ---: | ---: | ---: |
| 車寬（不含後視鏡，Cinema／Near，mm） | 1892.0 / 1892.0 | **2118.0 / 2115.0** | **+226.0 / +223.0 mm** | **+113.0 / +111.5 mm／側** |
| 全長（mm，含寬體前唇） | 4796.0 | **4839.0** | +43.0 mm（前唇伸出） | — |
| 車高（mm） | 1391.8 | **1391.8** | 0.0 mm | — |
| 前輪距（mm） | 1617.0 | **1772.0** | +155.0 mm | **+77.5 mm／側** |
| 後輪距（mm） | 1605.0 | **1790.0** | +185.0 mm | **+92.5 mm／側** |
| 軸距（mm） | 2857.0 | **2857.0** | 0.0 mm | — |

### 寬度合理性評估與建議
- **結論：偏誇張（屬極限寬體／賽道風格）**。
- 參照數據：
  - BMW 原廠 **M4 GT3** 廠車總寬約 **2040 mm**（比原廠 1887 mm 總計寬 +153 mm，約 **+76.5 mm／側**）。
  - 市面主流街車寬體套件（如 Adro / Vorsteiner / Liberty Walk 風格）多落在 **+50～85 mm／側**（總寬約 1990–2060 mm）。
  - 本版寬體總寬 **2115–2118 mm（+111.5～113.0 mm／側）**，比 M4 GT3 還寬約 75 mm（每側多 ~37 mm），前視疊圖可見前後輪拱外擴量明顯大於一般街道寬體。
- **建議**：
  - 若定位為「誇張展示／遊戲辨識度優先」，目前 +111–113 mm／側視覺張力很強、可維持；
  - 若希望貼近 **M4 GT3／實車寬體比例**，建議下版將葉子板外擴收斂至 **+65～80 mm／側**（總寬約 **2020–2050 mm**），前／後輪距同步收斂約 25–30 mm／側，整體會更緊實協調。

### 外輪拱線衝突回報
- 與原廠版相同，`arch(y)` 依規範完全未動（`archFunctionUnchanged: true`），輪拱頂較藍圖高約 69–76 mm。

## 2. 精簡驗收結果（寬體版 v9）

| 項目 | 結果 | 數據 |
| --- | --- | --- |
| Cinema 原檔 | PASS | 197,421 頂點 / 325,114 三角面 |
| Near 遊戲檔（uint16 ≤ 62,535） | **PASS** | **57,660 頂點**（餘量 7,875） / 106,580 三角面 / 1,331,420 bytes |
| Far 遊戲檔 | **PASS** | **12,777 頂點** / 22,091 三角面 / 285,890 bytes |
| Near SHA-256 | — | `0717ccffb32d4d46487c0ec91ac02622da18f7b27bed990929235fb2b37749cb` |
| Far SHA-256 | — | `17a0b046dd0b47a620a151e3b8bd886c2a8de546a8425c22c223bc78c0e6492e` |
| `item2_format.pass` | **true** | 40 零件、`newGlobalRoles: []`、`headerMatchesRig: true`、`wheelRigUnchanged: true` |
| `archFunctionUnchanged` | **true** | 與 `v8/tools/build_m4_v8.py` AST 100% 一致 |
| 旋轉件（group 1..4）`role 12/9/13` | **0** | 全部為 0 |
| 檔案開檔驗證（`.blend` / `.glb`） | **PASS** | `.blend` 開啟渲染通過；`.glb` 匯入 27 網格物件通過 |
| 範圍檢查（`scopeOk`） | **true** | 僅 `candidates/bmw-m4-g82/` |

## 3. 可重跑驗收腳本與產出
- 建置：`OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 nice -n 19 /home/box/.local/bin/blender -b -t 2 --python-exit-code 1 --python candidates/bmw-m4-g82/v9/tools/build_m4_v9.py -- widebody`
- 驗收：`bash candidates/bmw-m4-g82/v9/widebody/accept_widebody.sh --skip-rebuild`
- 對照圖（左 v8、右 v9）：`renders/compare_{side,front_34,low_front_34,rear_34,wheel,shifter,interior_driver,interior_passenger}.png`
- 私人原檔與疊圖：`/workspace/tianshi/private-handoff/bmw-m4-g82/v9/widebody/` 及 `.../v9/reference/`

## 4. 仍不像真車的地方與未完成處
1. **寬體每側外擴 +111.5–113 mm 偏誇張**（已於上節提出收斂至 +65–80 mm／側之建議）。
2. **外輪拱頂高度**：因 `arch(y)` 固定不動，仍比實車藍圖高 69–76 mm。
3. **寬體葉子板前後接縫過渡**：寬體外擴段與原廠車門／後保桿交接處偏方正，缺乏實車套件常見的流線倒角與後導風口。
4. **頭燈透明外罩、雙腎無框過渡、碳纖斜紋、按鍵字樣**：同原廠版限制，留待後續。
5. **未完成處**：第 3–6 項由 Dot 負責；以 `--skip-rebuild` 執行精簡驗收。
