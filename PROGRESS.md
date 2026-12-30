# F40 進度

- 2026-12-30 13:54（台北時間）：已建立 /workspace/tianshi/f40/，本機分支 candidate/f40-grok，基底 origin/main 6f4e82f95481a1f1e4507478b2afa3917fc6cd7a。
- F40 = Ferrari F40，track.js 與 practice-worker.js 的 carlist[16]（第 17 台）。
- near：Start-16.bin → media/car16.bin；far：Mesh-3.bin → media/far16.bin。
- 已複製 P1 工具至 candidates/f40/tools/，並保存未修改的 baseline。
- 本階段只做低運算 QA 與量測，不建模；重度建模需等待名額通知。
- 更新需求：掃掠使用轉向 0.52 rad（內輪 Ackermann）、懸吊行程上限 0.22 m；產出 REPORT.md 與 CSV。
- 座標：+X＝駕駛者左、前方 −Y、z 朝上；不使用 role 12，深色用 role 3。
- 2026-12-30（台北時間）：已完成未修改 near/far 的 ACCEPTANCE 2–5 基準量測，資料在 candidates/f40/data/；CPU 預覽在 candidates/f40/renders/。第 2–4 項有未通過項，車模未改。官方規格已查證：Ferrari Classiche 列明乾重 1100 kg。下一步：真車照片比對與 REPORT.md。
- 2026-12-30 14:00（台北時間）：基準調查完成，報告為 REPORT.md，CSV 為 candidates/f40/data/*.csv。第 2、3、4 項未通過，第 5 項已記錄官方規格與工程估計。
- 下一步：等待 Grok Bot 通知建模名額。第一大段建議為輪拱、前後保險桿、四輪組，同時修正中央底板與 role 12；目前未建模。
- 一鍵重跑：candidates/f40/tools/accept_f40.sh。game_test.cjs 已改成 F40 參數，但本階段未執行瀏覽器測試。
- 2026-12-30 14:03（台北時間）：完成輕量修正。candidates/f40/tools/build_fix.py 重建 candidates/f40/media/car16.bin、far16.bin；near 500 面與 far 44 面由 role 12 改 role 3，far 10 個零法線已修復。輕量確認 role 12、零法線、壞索引均為 0。未改幾何、輪拱、尺寸、1240 kg 質量或物理。REPORT.md 已補質量說明與後續建模約束。本次未跑驗收、未出圖；候選檔尚未寫回遊戲封裝。下一步仍等待建模名額。
- 2026-12-30 14:11（台北時間）：依 ACCEPTANCE.md 的 role 12 更正規則收回全改 role 3。原版 role 12 全部位於固定件，已全部保留；far 法線修正保留。far 已寫回 candidate 分支的 Mesh-3.bin，重建檢查通過。待完成車庫截圖與質量、懸吊報告。

- 2026-12-30 14:17（台北時間）：role 12 更正完成。near 500 面、far 44 面全部保留原材質與分組；旋轉件 group 1–4 沒有 role 12。far 10 個零法線修正保留。重建結果與交付檔、遊戲封裝一致。
- 隔離版車庫測試通過，截圖為 candidates/f40/renders/garage_{near,far}_{original,blue_rotated}.png；卡鉗不隨車漆變色、不隨輪組旋轉。far 車身破面在原版 6f4e82f 已存在，留待建模修正。
- REPORT.md 第 9–12 節已記錄材質判斷、質量、懸吊行程與建模順序。practice-worker.js 的 1240 kg 與共用物理未改。
- 現行規則：固定橘紅件保留 role 12；真正深色件才使用 role 3。下一步依 REPORT.md 第 12 節順序建模，仍等待 Grok Bot 通知建模名額。

- 2026-12-30 14:20（台北時間）：依 ACCEPTANCE.md 第 8 項，以新 commit 還原共用打包檔 Mesh-3.bin，並一併還原 packages.js、index.html；連同 Start-16.bin 均與 6f4e82f 逐位元相同。
- far 修正改為**待封裝**，修正檔保留在 candidates/f40/media/far16.bin。交接說明為 candidates/f40/INTEGRATION.md；package_fix.py 只會輸出到 repo 以外的暫存目錄。accept_f40.sh 最低限度檢查通過。
- 分工調整：F40 之後只負責美觀建模；碰撞、穿模和輪組掃掠由 Dot 負責。本次未跑掃掠或壓測。仍等待建模名額。
- 2026-12-30 15:44（台北時間）：外觀精修里程碑 1 checkpoint 1（near 完成）：build_f40.py 已從基準 6f4e82f 精修車身比例至官方 4358×1970×1124 mm（軸距 2450 mm、輪拱高度未上移），完成側面肌肉雕塑與黑腰線、平整彈出頭燈蓋＋方形霧燈方向燈、車頭與車側深凹 NACA 進氣口、2×11 Lexan 後窗百葉與引擎細節、尾翼圓弧包覆、雙桶椅／儀表／+X 方向盤／外露管架內裝、17 吋五輻中心鎖深唇輪圈與前 627.8／後 666.3 mm 校正胎徑，並移除歐規後保桿正面不應有的反光片。near 維持 uint16（≤65,535 頂點）。下一步：由精修 near 透過 Blender 重建零破面 far，更新 build_fix.py／accept_f40.sh／INTEGRATION.md，跑四項檢查與出圖。
- 2026-12-30 15:46（台北時間）：外觀精修里程碑 1 checkpoint 2（far 重建與四項檢查通過）：build_far_blender.py 由精修 near 透過 Blender 重建零破面 far（17,348 頂點 uint16，21,445 面，逐位元確定性）；accept_f40.sh 四項檢查（檔案重建、格式、role 12、範圍）與暫存封裝驗證全部通過。下一步：產出同鏡頭同光前後對照圖、原廠照片與美國設計專利 D306,274 藍圖疊圖，更新 INTEGRATION.md 與 REPORT.md。
