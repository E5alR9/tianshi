# KAIRO S6 TA（車位 20）v1 外觀精修報告

日期：2026-12-30（Asia/Taipei）。分支：`candidate/kairo-s6-ta-grok`。車輛維持 **KAIRO S6 TA、車位 20**（非一般 S6 車位 1），ID 未變。

依 `ACCEPTANCE.md` 最新分工，本里程碑專注於**外觀精修**（車身光順與板縫、燈具、玻璃、原創競速內裝、輪圈與碟盤、材質、板件分件與重建乾淨的 far LOD）。輪組掃掠、碰撞物理、LOD 效能與正式封包發布交由 Dot 負責，本次不重跑掃掠與物理。

## 1. 產出檔案與數據

- **遊戲用二進位（公開候選分支）**：
  - near：`candidates/kairo-s6-ta/v1-appearance/car20.bin` — **43,861 頂點 / 49,408 三角形**，uint16，822,800 bytes，SHA256 `4f4949ab7566b20e1d42239dd531e293741b1ac6cea595f757ec2dddbdfa0610`
  - far：`candidates/kairo-s6-ta/v1-appearance/far20.bin` — **23,288 頂點 / 21,394 三角形**，uint16，407,924 bytes，SHA256 `8509ae3009101bb210d1a0c17bef907e41154d85d20bec89d044de3a62f0ee8f`
  - 匯出設定與驗證：`export_settings.json`、`v1_verify.json`、`v1_game_test.json`
  - 建模與驗證腳本：`candidates/kairo-s6-ta/tools/build_kairo_s6_ta_v1.py`、`verify_v1.py`、`v1_game_test.cjs`
- **私人原檔交接（不進公開 repo）**：`/workspace/tianshi/private-handoff/kairo-s6-ta/v1-appearance/`
  - `KAIRO-S6-TA-v1.blend`：SHA256 `f1a8a0e11dccf1e3f9c2e14ba8e19be700ab62ba519a734890b8eb7eaa7ade59`
  - `KAIRO-S6-TA-v1.glb`：SHA256 `f153bdb0f6dc48fbc3c24edc2268a65a24f996ea665d9469faabd3dddec5e04f`
  - 授權註記：「私人原檔，未確認公開授權」

## 2. 主要外觀精修內容（基於原 GLB 網格修改，未從頭重建）

1. **板件分件與座標對正**：於 Blender 內將原 Body 拆分為 19 個具名語意板件（主車殼、引擎蓋、車頂、前後保桿、側裙、前分流板、尾翼、後擴散器、各塊玻璃、燈具與飾件），匯出遊戲二進位時對回 `g0`。僅改左右節點標籤（GLB FL/RL → 引擎 FR/RR；GLB FR/RR → 引擎 FL/RL），未鏡像幾何。
2. **車身光順與板縫**：保留原寬體輪廓與輪拱線，重新計算平滑與銳邊法線，並沿既有車身表面投影新增引擎蓋、車門及車尾板縫（`role 5`）。
3. **輪圈、輪胎與碟盤**：將四輪輪胎外徑由原 691.2 mm 微調至 **688.0 mm**（與 header 半徑 0.344 m 一致），輪心與車高完全不變；修正左側輪組反面繞序；新增五孔鉻色輪圈螺帽、鍛造鋁輪心蓋、輪緣亮邊及拉絲金屬煞車碟盤（`role 11`）。四個卡鉗保留 `role 12` 於固定 `g5–g8`。
4. **燈具精修**：頭燈新增內投射鏡鉻色飾環（`role 6`）與外側琥珀色方向燈條（`role 13`）；尾燈新增雙圓內環飾圈與後擴散器中置計時賽雨燈（`role 9` / `role 14`）。
5. **原創競速內裝與玻璃**：於座艙內新增底板、車門內飾板、雙桶型賽車椅（`role 18` + `role 4` 碳纖椅背）、固定橘紅色四點式賽車安全帶（`role 12`）、儀表台、平底賽車方向盤（含 12 點鐘紅色定位標）、碳纖中控與序列式排檔／手煞車、數位儀表（`role 8`）及管狀防滾架（`role 7`）。
6. **由新版 near 重建乾淨的 far LOD**：取代原本折面嚴重且含 65 個零法線的舊 far，恢復平順寬體輪拱、葉子板散熱槽、五輻輪圈與碟盤、頭尾燈及前下橘紅飾件。

## 3. 五項防呆與輪組／輪拱／Header 規則確認

| 檢查項目 | 結果 | 證據 |
|---|---|---|
| 防呆 1：匯出不做頂點叢集量化或大於 0.1 mm 合併 | **通過** | `merge_threshold_mm = 0.0`，無頂點叢集量化 |
| 防呆 2：玻璃與內裝封閉板不重疊、不共面 | **通過** | 內裝與主玻璃最小歐氏距離 **167.8 mm**，0 重疊、0 共面 |
| 防呆 3：far 由新版 near 乾淨重建 | **通過** | 由新版 near 分件針對性減面重建，0 零法線、0 退化面 |
| 防呆 4：車牌 role 28 座標不動 | **通過** | near 與 far 的 8 頂點／4 面與原 `Start-20.bin` 逐位元完全一致 |
| 防呆 5：near 至少 3,000 頂點供碰撞變形 | **通過** | near 為 **43,861** 頂點（uint16） |
| 輪胎外徑＝header 輪徑；輪心／車高／header 不變 | **通過** | header `(1.315, 1.305, 0.344)` 不變；near 輪徑 **688.02 mm**、far **688.04 mm**（header 688.00 mm） |
| 輪拱線不抬高、拱口不壓低 | **通過** | near 四輪中央拱頂 z＝**710.0 mm**，與原版完全相同 |
| role 12 規則與不新增全域材質 | **通過** | 旋轉件 `g1–g4` 皆為 **0**；僅用於固定前下飾件、內裝紅色安全帶（g0）及四個卡鉗（g5–g8）；未使用任何新全域材質 |

## 4. ACCEPTANCE.md 適用項目結果

| # | 項目 | 結果 | 說明 |
|---|---|---|---|
| 1 | 可重跑 | **通過（私有來源可重現）** | 執行 `blender --background --python candidates/kairo-s6-ta/tools/build_kairo_s6_ta_v1.py` 可由私有原檔重建 near/far bin 與私人 `.blend/.glb` |
| 2 | 格式 | **通過** | near（43,861 頂點 uint16）與 far（23,288 頂點 uint16）皆為 0 壞索引、0 退化面、0 零法線、0 混組／混材質面、groups 0..8 完整、車牌 role 28 為 8 頂點／4 面、role 12 旋轉件 0 誤用 |
| 3 | 輪胎對車身掃掠 | **未執行（交由 Dot）** | 依最新分工由 Dot 負責 |
| 4 | 機械件干涉 | **未執行（交由 Dot）** | 依最新分工由 Dot 負責 |
| 5 | 輪拱真實性 | **保留原拱線（細部工程交由 Dot）** | 維持原拱頂 z＝710.0 mm 與寬體低姿態，未抬高或壓低拱口 |
| 6 | 實機 | **通過** | 隔離車庫（封鎖外部 WebSocket）載入新版 near 與 far，**0 錯誤、0 HTTP 錯誤**，完成前／側／後與卡鉗變色＋旋轉 90° 截圖（12 張） |
| 7 | 外觀 | **通過（附前後對照圖）** | 見下方圖片清單與仍不像真車處 |
| 8 | 範圍 | **通過** | 僅推送至 `candidate/kairo-s6-ta-grok`；未動 `main`、`gh-pages`、共用物理及共用封包（`Start-20.bin`、`Mesh-4.bin`、`packages.js`） |

## 5. 截圖與對照圖

- 修改前後 near 對照（前／側／後）：`candidates/kairo-s6-ta/v1-appearance/renders/v1_before_after_near.jpg`
- 修改前後 far 對照＋藍漆／輪轉 90° 卡鉗驗證：`candidates/kairo-s6-ta/v1-appearance/renders/v1_before_after_far_and_calipers.jpg`
- 原創競速內裝剖視圖：`candidates/kairo-s6-ta/v1-appearance/renders/v1_interior_cutaway.jpg`
- 實機獨立截圖：`v1_ingame_near_front.png`、`v1_ingame_near_side.png`、`v1_ingame_near_rear.png`

### 誠實列出仍不像真車的地方

1. 舊版二進位著色路徑中 `role 2` 玻璃為深色不透明，因此在車庫預設視角下看不到剛建好的競速內裝（內裝可在私人 `.blend/.glb` 及外部 PBR 透明玻璃路徑下呈現）。
2. 原始車身在窗線下方有一層封閉車漆平台，為避免破壞原有外殼拓樸，本次未挖穿外殼底板；後續若需從透明玻璃向下直視完整腳踏區，需配合 Dot 在整合時決定是否開孔。
3. 前後輪維持原設計相同胎寬與尺寸；輪拱內部仍無獨立避震筒與控制臂連桿（此部分與輪拱干涉修正由 Dot 統籌）。
4. 輪胎胎紋仍為光滑賽道胎／簡化曲面，未加入細部立體胎紋。
