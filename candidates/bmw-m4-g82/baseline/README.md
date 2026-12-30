# BMW M4 G82 原廠版與寬體版：準備階段盤點

基線為 origin/main 7104ab9。本輪只做準備與測量；所有新增檔案都在 candidates/bmw-m4-g82/baseline/。

- [原廠版測量報告](stock/REPORT.md)
- [寬體版測量報告](widebody/REPORT.md)
- [自我驗收](ACCEPTANCE-RESULT.md)
- [規格比較 CSV](spec_comparison.csv)、[Markdown](spec_comparison.md)
- [現有遊戲盤點 JSON](repo-inventory.json)

## 交接檔

Slack #ai 討論串 1798592814.879619，檔案 BMW-G82-stock-widebody-Grok-share.zip（26.5 MB，54 個檔案），SHA-256 c96a2c7e7363a13a900a9ff7bb3c293247a82cd4beffec3f64fe36588c4e2532。完整原檔保存在本機 /workspace/tianshi/bmw-m4/handoff/。倉庫內保存 near/far bin、rig、GPT 掃掠與二進位檢查，以及 handoff-README.md、handoff-manifest.json。

GPT 自述兩版皆為獨立原創底模。每版有 Blender、GLB、cinema/near/far bin、rig、暫定碰撞殼、物理候選、四角度圖片與檢查資料。兩版均未分配遊戲 ID。

## 現有遊戲中的 M4

| 類別 | 路徑與行號 | 內容 |
|---|---|---|
| 選車列表 | track.js:4–5、16、22、33–34；practice-worker.js:22 | car id **15**，M4 COMP，BMW · G82，RWD；speed 328、acc 3.1、grip 88、r .344、driftBias 1.175、pitch .945；聖保羅黃 #c6dd32 |
| 寬體 | track.js:5–34；packages.js:4–5 | 現有遊戲沒有 M4 寬體 ID 或寬體資源。KAIRO S6 TA（track.js:27）是另一台車 |
| 近景模型 | packages.js:4；Start-15.bin offset 0, length 1,238,600 | media/car15.bin，64,440 頂點、77,550 三角形；已使用頂點中有 884 個 role 12 |
| 遠景模型 | packages.js:4–5；Mesh-3.bin offset 0, length 143,299 | media/far15.bin，以 packages.js 解碼；11,160 頂點、18,399 三角形；84 個已使用的 role 12 頂點 |
| 縮圖與其他素材 | card15.webp、show15.webp；packages.js:4 | finish、grid、tint、車燈等，完整清單見 repo-inventory.json |
| 物理與碰撞 | packages.js:4 → Start-00.bin，media/physics0.bin，offset 6066402, length 6452541 | 解出內容第 1 行第 4501278 欄起為 id 15；mass 1725 kg，frontWeight .52，cgHeight .55；3 個凸碰撞殼 |
| 共用排檔 | track.js:297、353–358 | 共用 7 檔速度比例，不是 M4 專屬八速齒比 |
| 輪組與座標 | coach.vert:77–126；engine.js:1280–1293、1624–1633 | +X 駕駛者左側、−Y 前方、+Z 上方 |
| 自訂輪圈 | engine.js:1101–1160，特別是 1108–1111 | id 15 替換材質 6、7；GPT 新模型的碟盤也使用材質 6，整合自訂輪圈前須確認相容 |
| 材質 | coach.frag:147、167、350–354 | role 1 車漆；role 12 為橘紅點綴，禁止在新模型使用 |
| 影像解碼 | packages.js:5、141–145 | packed mesh 紀錄 |

現有遊戲模型是舊模型，GPT 交接明確說未使用舊模型。現有遊戲與 GPT 模型的數值差異見規格比較表。

## 協調規劃摘要

- /workspace/tianshi/arch-report/REPORT.md：既有 M2／ORBIT Z 測量方法。保留真實輪拱，以單車物理行程和漸進式緩衝塊限制壓縮。
- /workspace/tianshi/realism/repo/candidates/realism/README.md：共用引擎寫實度調查，未指定 M4 專屬分工。指出預設畫質材質偏塑膠、role 12 為紅色，並提供隔離 shader A/B。
- /workspace/tianshi/customization/spec.md:74、88、211、424–427、456、513、524：寬體應為原子套件或獨立車體變體；尚未決定 M4 兩版是否為同一車。寬體輪組外移初值每側 0–50 mm；第 456 行的外擴防錯初值（寬體每側 ≤0.08 m）小於本交接的 0.100／0.119 m，需協調。
- Slack：另一組 GPT 正在修改共用物理，模型端只交獨立候選。M4 整合前須確認以 2020 後驅或 2021 xDrive 為準。

## 建議下一步

1. 與協調方確認驅動版本、寬體 ID，以及各車物理限位。涉及 Start-00.bin 內的 physics0、track.js、practice-worker.js 的變更必須先確認。
2. 修正交接模型格式：前後車牌補成 role 28 的 8 頂點／4 面；修正兩個 near 模型各 2 個零法線；記錄交接檔左右名稱相反。保留輪拱線。
3. 精修引擎蓋、肩線、輪拱接縫、頭尾燈、擴散器；封閉輪拱內側可見的空缺時，不移動外側拱線。
4. 由打包負責人整合 packages.js、Start-*／Mesh-* 與專屬碰撞殼；在隔離遊戲中載入並截圖。
5. 完整機械檢查及遊戲實機驗收後，才提交協調方驗收。不上線。

## 重跑

~~~bash
cd /workspace/tianshi/bmw-m4/git-wt/candidates/bmw-m4-g82/baseline
bash accept_baseline.sh
~~~

只讀取現有遊戲並輸出盤點：
~~~bash
/usr/bin/python3 tools/inventory_repo.py
~~~

備註：本輪進行期間，遠端 main 已由其他工作者更新至 6f4e82f（新增 BMW M3 E30）。本基線仍以 7104ab9 為準，未合併；整合前應重新核對現有車隊 ID 與打包位置。
