# Lamborghini Huracán EVO（car 13）外觀精修里程碑報告（v1-appearance）

日期：2026-12-30（台北時間）｜分支：`candidate/huracan-evo-grok`  
重建腳本：`candidates/huracan-evo/tools/build_huracan_evo.py`｜匯出設定：`candidates/huracan-evo/tools/export_config.json`  
驗收腳本：`bash candidates/huracan-evo/qa/accept_huracan-evo.sh`

## 1. 本次精修內容（基於原網格修改，不重鋪 Sub-D）

- **含後視鏡寬度**：將左右後視鏡支架與鏡殼平滑外推至 `|X| = 1.1180 m`，總寬由 `2134.4 mm` 修正為官方 **`2236.0 mm`**（誤差 0.0 mm）。
- **原廠 20 吋 Aesir 輪圈與 OEM 胎寬**：
  - 依官方 Huracán EVO 新聞稿（`8.5J × 20` 前 / `11J × 20` 後、`245/30 R20` 前 / `305/30 R20` 後），改為原廠 5 組雙 Y 切削面 **Aesir** 造型（`role 7` 合金主體與輪心蓋 + `role 6` 鑽石切削面與外唇 + `role 3` 深色內桶）。
  - 胎寬依 OEM 設為前 `245 mm`、後 `305 mm`；前後輪距對齊官方 `1668 mm / 1620 mm`。
  - **外徑差異說明**：header 僅提供單一輪半徑 `0.34 m`（外徑 `680.0 mm`），因此前後胎外徑一律嚴格鎖定為 **`680.0 mm`**，與官方輪胎規格計算值（前 `655.0 mm`、後 `691.0 mm`）分別相差 **`+25.0 mm`（前）** 與 **`-11.0 mm`（後）**。
  - 完整保留 `engine.js` 記錄的 520 個 car 13 原廠碟盤保護頂點，確保自訂輪圈相容。
  - 煞車卡鉗（固定 `group 5–8`）保留 `role 12` 並升級為弧形多活塞卡鉗造型。
- **後保桿、擴散器、排氣管與尾燈**：移除原本生硬的粗排氣管與鋸齒舊尾燈，改為 Huracán EVO 標誌性的高位雙出圓形金屬尾管（`role 6/7/16`）、3D 多鰭片碳纖擴散器（`role 4/16`）、整合式 EVO 鴨尾擾流唇（`role 1`）、俐落橫向 Y 字 LED 尾燈與高位第三煞車燈（`role 9`）。
- **擋風玻璃上緣與輪拱唇**：拉順擋風玻璃上緣與車頂交界並補上 `role 3` 頂部密封壓條消除鋸齒；平滑化輪拱唇分段刻痕與下緣端點，**嚴格不抬高輪拱線、不壓低拱口**。
- **內裝與 V10 引擎室**：補建儀表台、8.4 吋中控螢幕、平底方向盤與換檔撥片、雙桶形跑車椅，以及後窗可見的 V10 雙進氣歧管與 X 型拉桿；所有內裝均嚴格內縮於玻璃後方（0 共面重疊）。
- **far 重建**：直接由精修後 `near` 在 Blender 內依分件比例重算減面，不殘留舊 far 破面。

## 2. 頂點與面數前後比較

| LOD | 基準頂點 | v1 頂點 | 基準面數 | v1 面數 | 索引格式 | SHA256（v1） |
|---|---:|---:|---:|---:|---|---|
| near | 48,223 | 50,027 | 57,717 | 50,381 | uint16 | `da0651dcfc8d2171e507841d6ae12cedbc4c360ca3ad0c09f9587ff688cfd404` |
| far | 8,925 | 22,400 | 15,681 | 15,206 | uint16 | `a1e629bc23c7887b340b60397b02de21359c31524da214cbe3823268d9c80cb6` |

## 3. 最低限度檢查 + 5 個坑逐項結果

| 檢查項目 | 結果 | 實測數據 |
|---|---|---|
| 1. 可重跑／開啟／匯出 | 通過 | Blender 重建兩次 SHA256 逐位元相同；near/far 皆可開啟並匯出有效 GLB |
| 2. 格式（第 2 項） | 通過 | header `ax=[1.31, 1.31, 0.34]`、groups `0..8`、far 22,400 ≤ 65,535 uint16、零法線=0、退化面=0、壞索引=0；bbox 寬 2236.0 mm、長 4523.7 mm、高 1164.9 mm |
| role 12 規則 | 通過 | 旋轉 group 1–4 的 role 12 = 0（輪心蓋改 role 7）；卡鉗固定 group 5–8 保留 role 12（near 528 / far 348 頂點）；無新增全域材質 |
| 8. 範圍（第 8 項） | 通過 | 只推 `candidate/huracan-evo-grok`，僅改動 `candidates/huracan-evo/`，無私人原檔進 repo，未動 main/gh-pages/共用物理/共用打包檔 |
| 坑 1：無頂點叢集量化 | 通過 | 直接按引擎 0.1 mm int16 網格寫出，無 >0.1 mm 頂點合併（見 `export_config.json`） |
| 坑 2：玻璃與內裝不共面 | 通過 | 玻璃後方 8 mm 內共面／重疊頂點數 near = 0、far = 0 |
| 坑 3：far 從 near 重建 | 通過 | 由精修 near 依分件減面重建，0 零法線、0 退化面、0 壞索引、無舊破面 |
| 坑 4：車牌 role 28 逐位元不動 | 通過 | near 與 far 之 8 個車牌頂點（4 面）與原始基準逐位元 100% 相同 |
| 坑 5：near ≥3,000 頂點與 group 0..8 | 通過 | near = 50,027 頂點（≥ 3,000），完整維持 groups 0..8 |
| 隔離車庫實機截圖 | 通過 | 封鎖外部連線與 `wss://tianshi-race-service.qiwai.chatgpt.site/ws`，車庫載入 0 錯誤，成功顯示精修模型 |

## 4. 圖片路徑

- 前後對照（同鏡頭同光）：`candidates/huracan-evo/renders/compare_front34.png`、`compare_rear34.png`、`compare_side.png`
- 正前與正後：`candidates/huracan-evo/renders/v1_front.png`、`v1_rear.png`
- 藍圖疊圖（地面線 Z=0、軸距 2620 mm）：`candidates/huracan-evo/renders/blueprint_overlay_side.png`
- 隔離版實機車庫截圖：`candidates/huracan-evo/renders/ingame_v1/ingame_v1_front34.png`、`ingame_v1_side.png`、`ingame_v1_rear34.png`

## 5. 誠實列出仍不像真車的地方與未驗收部分

**仍不像真車的地方：**
1. **A 柱側邊接縫**：實機前 3/4 截圖中，左側 A 柱綠色漆面與擋風玻璃側邊交界仍可見輕微階梯鋸齒（本次已清頂部接縫，側邊 A 柱留待 v2 精修）。
2. **輪圈內側碟盤視覺**：為保持 `engine.js` 換輪圈的 520 個原廠碟盤保護頂點逐位元相容，Aesir 輪輻後方可見偏亮的灰色實心碟盤面，不如真車碳陶打孔碟盤通透。
3. **前後輪胎外徑一致**：受限於 header 單一半徑 `0.34 m`，前輪外徑比真車大 25 mm、後輪小 11 mm，無法呈現真車前小後大的姿態差。
4. **引擎蓋折線與後百葉窗細節**：保留既有車身網格拓樸微調，未重新 Sub-D 雕刻深層進氣細節。

**未驗收部分（依分工交由 Dot 處理）：**
- 輪胎對車身完整轉向 × 懸吊行程掃掠穿模（第 3 項）
- 機械件動態干涉（第 4 項）
- 輪拱間隙工程驗證（第 5 項）
- LOD 效能測試與共用打包檔（`Start-13.bin`、`Mesh-2.bin`、`packages.js`）整合發布
