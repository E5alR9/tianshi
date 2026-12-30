# BRUTE GTX（車位 21）外觀精修里程碑報告（v1-appearance）

日期：2026-12-30（台北時間）。分支：`candidate/brute-gtx-grok`；基線：`origin/main 6f4e82f95481a1f1e4507478b2afa3917fc6cd7a`。

依 `ACCEPTANCE.md`「分工調整」與「私人原檔的交接」：本車 Bot 專責美觀建模、格式檢查（第 2 項）、role 12 規則、同鏡頭同光前後對照圖（第 7 項）與範圍檢查（第 8 項）；穿模／輪組掃掠、機械干涉、碰撞物理、LOD 效能、共用打包檔整合與正式發布交由 Dot 統一負責。

## 1. 本次外觀精修內容

從私人原檔 `BRUTE-GTX.glb` 起步，**修改既有網格（未從零 Sub-D 重鋪）**，保留原創長鼻寬體肌肉轎跑設計、header、輪心、車高與輪拱開口高度：

1. **板件分件（39 個獨立物件）**：將原本佔 70.3% 三角形的單一 `Body` 節點拆分為車殼、四個外擴輪拱、四個輪拱內襯、前後保險桿、前下擾流、後擴散器、排氣、引擎蓋細節、尾翼、四片玻璃、後窗百葉、前後燈組、側方向燈、外觀飾件、車牌底座、內裝與車牌；四輪與四卡鉗維持獨立節點。
2. **新增左駕座艙內裝（`BG21_Interior`）**：地板與中央傳動軸通道、斜切儀表台與駕駛側（引擎 +X）儀表罩、中控螢幕與鍍鉻框、排檔座、三輻運動方向盤、兩張桶型跑車座椅與頭枕、左右門飾板、後艙隔板與後照鏡。所有內裝件與前後側玻璃保持 ≥ 25–40 mm 實體間距，無重疊或共面。
3. **輪組與卡鉗細節**：
   - 四輪胎外半徑正規化為 **0.37525 m**（量化後四輪 near/far 皆 0.37529 m，誤差 0.04 mm），輪心、車高與 header 不動。
   - 保留原有五輻鍛造輪圈與打孔煞車碟盤，補齊輪心蓋與每輪 5 顆鍍鉻輪圈螺帽（role 6）。
   - 四個固定卡鉗新增活塞凸台（role 12）與鍍鉻橋接插銷（role 6），嚴格保留在固定群組 5–8；旋轉件（群組 1–4）role 12＝0。
4. **燈具、前後保桿與排氣細節**：前四燈補鍍鉻投射燈環、尾燈補上/下立體框條；前下擾流新增兩支金屬拉桿；後擴散器補厚 5 片碳纖鰭片，四出排氣補齊鍍鉻斜切外唇與深色內管。
5. **PBR 材質與乾淨 far 重建**：在 Blender 工作檔依 `coach.frag` 的 `filmProps` 校準材質，不新增任何全域遊戲材質（僅用既有 role，內裝使用既有 role 18/3/4/5/6/7）。`far.bin` 由新版 `near` 乾淨減面重建，四輪胎寬、輪心與外半徑與 `near` 一致。

## 2. 最低限度驗收結果

| 項目 | 結果 | 摘要 |
|---|---|---|
| 1. 可重跑重建 | 腳本可重跑 | `tools/build_appearance.py` + `tools/export_config.json` 從外部私人 GLB 輸出 `mesh/near.bin`、`mesh/far.bin`（附 SHA-256）；共用封裝檔未改 |
| 2. 格式 | **通過** | header `ax`、groups 0..8、車牌 role 28（8 頂點／4 面，與基線逐位元相同）、16 位元索引、零法線＝0、退化面＝0、壞索引＝0、混合群組面＝0、role 12 僅用於固定卡鉗 group 5–8 |
| 3. 輪胎對車身掃掠 | **未驗收（歸 Dot）** | 依分工調整，本次未跑轉向／懸吊穿模掃掠 |
| 4. 機械件干涉掃掠 | **未驗收（歸 Dot）** | 依分工調整，本次未跑旋轉件／卡鉗動態掃掠 |
| 5. 輪拱工程真實性 | **未驗收（歸 Dot）** | 未抬高亦未下壓拱口；實際行程與間隙工程評估歸 Dot |
| 6. 隔離實機檢查 | **通過（額外驗證）** | 本地記憶體補丁啟動隔離車庫（封鎖所有非本地請求與 `wss://tianshi-race-service.qiwai.chatgpt.site/ws`），載入 BRUTE GTX **0 錯誤**，附前／側／後截圖 |
| 7. 外觀前後對照 | **通過** | 4 組同鏡頭同光 Cycles 對照圖（前 3/4、後 3/4、側面、輪組特寫），並於第 5 節誠實列出不足 |
| 8. 變更範圍 | **通過** | 僅修改 `candidate/brute-gtx-grok` 下的 `candidates/brute-gtx/`；未動 main、gh-pages、共用物理或任何共用打包檔；私人 `.blend`/`.glb` 未進 repo |

## 3. 格式與碰撞破壞頂點餘量（第 2 項明細）

**碰撞破壞 3,000 頂點餘量程式碼依據**：
- `engine.js:610`（`DAMAGE_WORKER_SOURCE` 內的 `subdivideBodyMeshForDamage`）：預設 `{maxEdge:.25, maxAdded:3000, maxVertices:65535}`，且檢查 `n >= maxVertices` 與 `i >= maxVertices || i - n >= maxAdded`。
- `engine.js` 呼叫端（位元組位移 407495）：`options:{maxEdge:.25, maxAdded:3000, maxVertices:canWide ? base.vertexCount+3000 : 65535}`。
- 在不支援 `OES_element_index_uint` 的 16 位元環境中，`maxVertices = 65535`；為保留完整 3,000 頂點破壞細分預算，`near` 頂點數必須 **≤ 62,535**。

| 檢查項目 | 基線 near | 新版 near | 基線 far | 新版 far |
|---|---:|---:|---:|---:|
| 頂點數 | 41,985 | **47,985** | 9,893 | **20,905** |
| 三角形數 | 53,352 | **57,008** | 17,104 | **18,776** |
| 索引位元 | 16-bit | **16-bit** | 16-bit | **16-bit** |
| 距離 65,535 餘量 | 23,550 | **17,550（遠超 3,000）** | 55,642 | **44,630** |
| header ax (m) | 1.411 / 1.389 / 0.374 | **1.411 / 1.389 / 0.374** | 1.411 / 1.389 / 0.374 | **1.411 / 1.389 / 0.374** |
| groups | 0..8 | **0..8** | 0..8 | **0..8** |
| 車牌 role 28（頂點／面） | 8 / 4 | **8 / 4（座標零變動）** | 8 / 4 | **8 / 4（座標零變動）** |
| 零法線 / 退化面 / 壞索引 | 47 / 789 / 0 | **0 / 0 / 0** | 24 / 0 / 0 | **0 / 0 / 0** |
| role 12 旋轉件誤用（g1–4） | 0 | **0** | 0 | **0** |
| role 12 固定卡鉗頂點（g5–8） | 392 | **680** | 76 | **352** |
| 輪胎最大外半徑 (m) | 0.37570 | **0.37529**（目標 0.37525） | 0.37570 | **0.37529**（目標 0.37525） |
| bbox X × Y × Z (m) | 2.5476 × 5.2690 × 1.1893 | **2.5476 × 5.2690 × 1.1889** | 2.5446 × 5.2690 × 1.1893 | **2.5476 × 5.2690 × 1.1871** |

- 匯出時**未做頂點叢集量化或合併**（僅將座標直接量化為 int16 0.1 mm，並去重完全相同的 12-byte 頂點記錄）。
- 檔案雜湊：
  - `candidates/brute-gtx/mesh/near.bin`：`1bf391c1ff57a553c33da574a098bf7a579432cfd0e64ce894ae07a1069fff6e`
  - `candidates/brute-gtx/mesh/far.bin`：`365945b6e4359b342b25df26f0730f9850b6121e54f84931474cb96d31d7efb7`
  - 私人交接包 `/workspace/tianshi/private-handoff/brute-gtx/v1-appearance/`（不進 repo）：
    - `BRUTE-GTX-v1.blend`：`7285fc382609a2519d46fc2947d4006c45ead4d6cda1bf085a9323448ea3e7cc`
    - `BRUTE-GTX-v1.glb`：`ddbb11b565a9fbbfdc760486e2e0d43f0d73ac0dcc45ea425534eac66e42b2a9`

## 4. 前後對照圖與實機截圖

- 同鏡頭同光 Cycles 前後對照圖（`candidates/brute-gtx/renders/`）：
  - `compare_front34.png`（前 3/4）
  - `compare_rear34.png`（後 3/4）
  - `compare_side.png`（側面）
  - `compare_wheel.png`（輪組與卡鉗特寫）
- 隔離版遊戲內車庫截圖（0 錯誤，封鎖所有外部網路與 WebSocket）：
  - `ingame_garage_front.png`（前 3/4）
  - `ingame_garage_side.png`（側面）
  - `ingame_garage_rear.png`（後 3/4）

## 5. 誠實列出仍不像真車的地方與未完成處

1. **車身大面仍偏向硬邊折面**：本次沿用原檔車殼網格（未從零 Sub-D 重鋪），門板、前葉子板與 C 柱轉折的曲面漸變仍比現代高階實車稍硬；車門、引擎蓋、行李廂的實體板縫凹槽尚未在車殼網格上獨立切出。
2. **內裝屬基礎實車輪廓**：透過深色玻璃已可清楚辨識方向盤、儀表台、桶椅與中控，但尚未加入安全帶織帶、踏板組、縫線、儀表貼圖細節或 A/B 柱內飾包覆。
3. **車窗與燈罩無獨立折射層**：遊戲著色器採固定 role 材質（無 UV 貼圖與外部雙層玻璃），頭燈透明外罩與內部反光碗的層次仍受限於現有 role。
4. **輪拱動態間隙與卡鉗靜態重疊尚未在工程上重測**：本階段僅做外觀精修，原基線已知的壓縮穿模與卡鉗／碟盤細部幾何干涉需由 Dot 統一做工程掃掠與整合。
5. **far 頂點數（20,905）相對舊 far（9,893）略高**：雖遠低於 65,535 uint16 上限且無破面，若 Dot 希望更激進的遠景減面，可調整 `tools/export_config.json` 的 `farDecimate` 比例後一鍵重跑。

## 6. 重跑指令

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 /home/box/.local/bin/blender --background --threads 4 \
  --python candidates/brute-gtx/tools/build_appearance.py -- \
  --source-glb /workspace/tianshi/brute-gtx/source/BRUTE-GTX.glb \
  --baseline-near candidates/brute-gtx/extracted/near.bin \
  --private-dir /workspace/tianshi/private-handoff/brute-gtx/v1-appearance \
  --mesh-dir candidates/brute-gtx/mesh \
  --config candidates/brute-gtx/tools/export_config.json
```
