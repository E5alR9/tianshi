# 488 Pista v2：共用 QA gate v1 試跑

- 受測候選：`437a6f5cd4825d7364262cb15d6abfb4e15f57f4`（`candidate/488-pista-grok`）。本次沒有修改任何網格，也沒有修改 gate 原始碼。
- ZIP：`vehicle-source-qa-gate-v1-source-only.zip`，SHA256 `f3833f1add647f36127df6a3d46ef8616d7d54fd75cfc5ae1f0eb92bf76d116e`，符合開頭 `f3833f1a`、結尾 `116e`。解壓檔與 ZIP 內 12 個檔案逐位元組相同。
- 主測試使用 `scope: full`，因為 v2 重建了輪組、卡鉗與 far。另跑 `body-only` 作對照。
- 總結果：兩者皆 **FAIL**，exit code 2；`release_ready: false`。
- v2 開放授權未確認；私人 GLB 仍留在倉庫外的 private-handoff。

| 網格 | 路徑 | SHA256 |
|---|---|---|
| 原版 near | `candidates/488-pista/qa/meshes/car17-near.bin` | `1efe3de2806d035e392cbe015d16170b05720cc6aa425ff4fe9247995a558bd0` |
| v2 near | `candidates/488-pista/mesh/car17-near.bin` | `7c9c6626417ea217ecccf18405bc455e289132d93c54a6871570be7c73a2d2b1` |
| 原版 far | `candidates/488-pista/qa/meshes/far17-far.bin` | `06099ceac9e4c2f2507421ed8f4bb18a5ec2ed406297cd271e547ef8a432387b` |
| v2 far | `candidates/488-pista/mesh/far17.bin` | `4ed335499159e1299798f4f5dfc0091cb100f97ab2702c1aa00b47becbe852a3` |

## 閘門自測

| 項目 | 結果 | 說明 |
|---|---|---|
| `test_gate.py` | PASS | 10 項全過，測試本身 0.007 秒，exit code 0。見 `logs/test_gate.log`。 |
| `replay_fixtures.py` 完整重播 | NOT_RUN | ZIP 依設計不含實車資料。本機找不到 KAIRO 的 `comparison/near.bin`、`hybrid-sweep.json` 等檔案，也找不到 BRUTE 的 `candidate-body-plus-exact-stock-rig.bin`、`optics-independent.json`。不帶參數時 exit code 2；指定現有車型目錄時在第一個 KAIRO 檔案停止，exit code 1。 |
| F40 補充檢查 | PASS（僅補充） | 用未修改的 `gate.py` 重現 F40 63,514 頂點、餘裕 2,021 而被判 FAIL；62,535 邊界通過，62,536 失敗。這不是完整 replay。見 `logs/replay_fixtures.log`。 |

## 488 v2 逐項結果

| 項目 | full | body-only | 關鍵數據／原因 |
|---|---|---|---|
| near_integrity | PASS | PASS | 原版與 v2 的 SHA256、uint16 二進位配置皆正確。 |
| damage_reserve | PASS | PASS | near 55,614 頂點，上限 62,535；車損餘裕 9,921（原版 64,172，餘裕 1,363）。 |
| near_format | PASS | PASS | g0–g8 完整；零法線、退化面、混合屬性面皆為 0；旋轉組 role 12 為 0；車牌 8 頂點／4 面。 |
| side_axle_mapping | PASS | PASS | 八個輪組／卡鉗組沒有左右或前後軸錯置頂點。 |
| header_plate | PASS | PASS | header 與 role 28 車牌完整紀錄不變。 |
| preserved_rig | NOT_RUN | FAIL | full 模式在輪組被刻意重做時只回報 NOT_RUN（`exact:false`）；body-only 因輪組變更判 FAIL。 |
| topology_regression | PASS | PASS | 僅檢查非流形邊與重複面是否增加。g0 非流形邊維持 2、重複面 0；g0 開放邊 7,832 → 7,836，閘門只把它當診斷值。 |
| normal_regression | FAIL | FAIL | 反向法線面 30 → 51；嚴重反向 30 → 39。新增 21 面皆為 g0、role 5；原有 30 面為 g0、role 1。 |
| panels_closed | FAIL | FAIL | 私人 GLB 六片板金開放邊皆為 0，但以 0.1 mm 焊接位置後皆非封閉流形：非流形邊分別為左門 332、右門 332、引擎蓋 423、後引擎蓋 627、前保桿 3,187、後保桿 2,954。此 GLB 也不代表遊戲 .bin 內已拆成可脫落板件。 |
| far | FAIL | FAIL | full：候選 far 四輪只有 role 3、7、10、11，缺少閘門固定要求的 role 6（輪心與螺栓）。遠景索引 62,745／近景 229,404 = 27.35%，低於 60%，此比例符合要求。body-only：far 與原版不同。 |
| glb | FAIL | FAIL | 私人可編輯 GLB 不符合封裝用 GLB 契約：缺根節點 extras、10 個子節點的命名輪組結構及 Registration UV；索引 490,659，對照 near 229,404（私人 GLB 含加厚板件）。 |
| dynamic_near | FAIL | FAIL | 144 姿態中 66 個姿態的某些相交計數增加；新接觸姿態 0。車身對輪組相交對總數 60,161 → 43,541。 |
| mechanical_nonregression | PASS | PASS | near 四輪每 10° 旋轉共 144 姿態，輪組對卡鉗相交姿態 144 → 0。 |
| absolute_clearance | FAIL | FAIL | 候選 near 96/144 姿態仍有車身對輪胎／輪組相交；輪胎對卡鉗、車身對卡鉗、輪組對卡鉗皆為 0。 |
| dynamic_far | FAIL | FAIL | 144 姿態中 74 個姿態的某些相交計數增加；新接觸姿態 0。 |
| absolute_far_clearance | FAIL | FAIL | 候選 far 96/144 姿態仍有車身對輪胎／輪組相交。 |
| lod_performance | PASS | PASS | 各 120 幀，SwiftShader 車庫 near 渲染 p95：原版 562.58 ms、候選 568.39 ms（+1.03%，容許 5%）。中位數 491.35 → 505.20 ms。僅代表軟體渲染車庫，不代表實機賽道。 |
| absolute_mechanical_clearance | PASS | PASS | near 完整旋轉 144 姿態中，輪組對固定卡鉗相交 0。閘門沒有獨立的 far 機械項；補充收集的 far 結果也是 144 姿態 0 相交。 |
| runtime | PASS | PASS | 原版 near 64,172、候選 55,614 頂點；GL 錯誤 0、JS 錯誤 0；前／側／後同鏡頭同光源截圖齊全。補充 far 載入資料的 SHA256 也與原版／候選 far 相符。 |
| optics | NOT_RUN | NOT_RUN | 閘門沒有附光學光線產生器，也沒有既有的 v2 燈具光學證據檔（應為 `triangle_bvh_and_forward_ray`）；未以截圖代替。 |
| provenance | NOT_RUN | NOT_RUN | 如實填入 `redistribution_permission: unverified`；私人原檔未確認公開授權。 |
| visual_review | NOT_RUN | NOT_RUN | 閘門要求人工審查者決定 accept／reject。來源端 AI 的看圖筆記另存於 `visual-observations-agent.json`，未冒充人工核准。 |

掃掠分布：near 與 far 候選版在 −60 mm、0 mm（48/144 姿態）均無車身對輪組相交；+40、+80、+120、+150 mm 的 96 個姿態全部相交。

## 執行方式與替代處理

1. `collect_sweep.py` 依 README 以 Blender 5.3.1 原樣執行；README 的 far 範例未帶 `--mechanical`，本次額外加上以收集 far 旋轉資料，不影響 `far-sweep.json` 的內容。
2. 原版 `capture_runtime.py` 因 `/usr/bin/python3` 沒有 Playwright 而無法啟動（`logs/capture_original_attempt.log`）。改用本機既有 Puppeteer 撰寫 `capture_runtime_puppeteer.cjs`，沿用相同鏡頭（0.785、1.57、3.9）、畫質 1、車漆 `#E8E8E8` 與輸出結構，並額外明確封鎖外部 WebSocket。此替代檔只供 488 使用。
3. Puppeteer 沒有取得 206 分段回應的瀏覽器端內容，因此改存本機暫存伺服器實際回應該次瀏覽器請求的位元組；同時記錄頁面內已載入 near 的雜湊。`runtime-proof.json` 的 `capture_source` 標明此來源。這比瀏覽器端直接擷取稍弱。
4. 原版與候選版都在 `/tmp/tianshi_488_gate_v2/` 建立完整複本，只修改候選暫存複本的 Start-17、Mesh-3 與 packages.js。兩個頁面都沒有對外 HTTP 請求被放行；本次載入未觸發 WebSocket 連線。兩邊各有一個內嵌 `data:` JPEG 也被攔截，這與原 `capture_runtime.py` 只允許本機網址的規則一致；提交的 `isolation.json` 僅縮短了這段內嵌資料。
5. 閘門輸出原始結果見 `result-full.json`、`result-body-only.json`。

## 使用回饋

- **二進位格式相容**：20 bytes 標頭 `<IIfff`、每頂點 12 bytes、位置 ×0.0001、uint16 索引，與 488 的 .bin 一致。只支援 uint16，無法讀引擎允許的 uint32 索引版本。
- **路徑容易弄錯**：`capture_runtime.py:15-16` 產生相對輸出目錄的路徑，但 README 要求參照檔內路徑相對 manifest 目錄（`gate.py:14-20`）。README 雖提到要把 manifest 放在適當位置，仍需手動改寫。若用之前的符號連結暫存站，`capture_runtime.py:28-29` 會因 resolve 後位於根目錄外而回 404，必須完整複製。
- **缺少收集器**：只有掃掠與 near 截圖收集器；沒有 optics、LOD 效能、far 實機截圖或 component-aware 接觸收集器。manifest 對這些 JSON 的內容沒有細部 schema。
- **GLB 契約不清楚**：`source_glb` 與 `candidate_glb` 的差異在 README 中未說清楚；`gate.py:105-137` 對候選 GLB 要求封裝用的 10 子節點結構，一般 Blender 匯出的私人可編輯 GLB 必然 FAIL，即使二進位本身正確。
- **far 材質要求過嚴**：`gate.py:291-292,307` 對 far 套用與 near 相同的 role 6/7/10 必要清單，失敗訊息也沒有指出缺少哪個 role。
- **視覺截圖與授權依賴人工**：合理，但應提供專用範本。
- **掃掠範圍不同**：`collect_sweep.py:29` 使用固定 ±0.665／±0.4 rad，沒有按車輛計算內輪 Ackermann；懸吊為 −60、0、+40、+80、+120、+150 mm，沒有本車先前使用的 ±50 mm。README 也未提供 488 專用設定。輪心由原版輪胎外框推算，原版 far 後輪中心因此比 near 差 1.5 mm（`|x|` 0.81995 vs 0.82145）。
- **相交計數會放大細微差異**：只要任一同姿態的某個 role-pair 相交面數增加就判 FAIL，即使有相交的姿態總數下降。閘門沒有回報穿透深度。
- **板金判定較嚴**：Blender 中開放邊為 0 不等於閘門的封閉流形；建議在匯出說明中寫明要同時檢查非流形邊與方向一致性。
- **狀態用語**：full 模式下輪組已改變，`preserved_rig` 卻標 NOT_RUN（`gate.py:296`）。
- **網路隔離**：`capture_runtime.py:52` 會攔截 HTTP 等請求，但未見明確的 WebSocket 封鎖。範例預設車輛為 20。
- **重播缺少資料**：推廣前建議提供可獨立執行的小型重播資料，或讓三組 fixture 可分開執行。
- **整合提醒**：候選暫存頁請求 Start-17 時仍帶原版套件的版本參數 `v=23a52b523e037816`，因為只更新了暫存 manifest 的位移與長度。正式整合時 Dot 需更新快取版本；本次瀏覽器已停用快取，未影響截圖。

## 執行時間

| 步驟 | 時間 |
|---|---|
| 單元測試 | 0.17 秒（測試本身 0.007 秒） |
| near 掃掠＋機械旋轉 | 3.884 秒 |
| far 掃掠＋機械旋轉 | 1.449 秒 |
| 實機截圖＋效能取樣 | 約 4 分鐘 |
| gate full／body-only | 1.246 秒／1.224 秒 |

完整工作約從 19:33 開始（台灣時間，UTC+8），大部分時間花在閱讀規格、尋找重播資料及準備沒有 Playwright 時的截圖替代流程。
