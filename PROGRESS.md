# F40 進度

- 2026-12-30 13:54（台北時間）：已建立 /workspace/tianshi/f40/，本機分支 candidate/f40-grok，基底 origin/main 6f4e82f95481a1f1e4507478b2afa3917fc6cd7a。
- F40 = Ferrari F40，track.js 與 practice-worker.js 的 carlist[16]（第 17 台）。
- near：Start-16.bin → media/car16.bin；far：Mesh-3.bin → media/far16.bin。
- 已複製 P1 工具至 candidates/f40/tools/，並保存未修改的 baseline。
- 本階段只做低運算 QA 與量測，不建模；重度建模需等待名額通知。
- 更新需求：掃掠使用轉向 0.52 rad（內輪 Ackermann）、懸吊行程上限 0.22 m；產出 REPORT.md 與 CSV。
- 座標：+X＝駕駛者左、前方 −Y、z 朝上；不使用 role 12，深色用 role 3。
- $(date '+%Y-%m-%d %H:%M')（台北時間）：已完成未修改 near/far 的 ACCEPTANCE 2–5 基準量測，資料在 candidates/f40/data/；CPU 預覽在 candidates/f40/renders/。第 2–4 項有未通過項，車模未改。官方規格已查證：Ferrari Classiche 列明乾重 1100 kg。下一步：真車照片比對與 REPORT.md。
- 2026-12-30 14:00（台北時間）：基準調查完成，報告為 REPORT.md，CSV 為 candidates/f40/data/*.csv。第 2、3、4 項未通過，第 5 項已記錄官方規格與工程估計。
- 下一步：等待 Grok Bot 通知建模名額。第一大段建議為輪拱、前後保險桿、四輪組，同時修正中央底板與 role 12；目前未建模。
- 一鍵重跑：candidates/f40/tools/accept_f40.sh。game_test.cjs 已改成 F40 參數，但本階段未執行瀏覽器測試。
