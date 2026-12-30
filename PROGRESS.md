# P1 進度

- 2026-12-30（台北時間）：已建立 candidate/p1-grok，基底 main 7104ab9fa16b1f8a2e1c9ae71b407ffef2698b89。
- 已確認 P1 = McLaren P1，track.js carlist[19]（第 20 台），遊戲亦使用 track.js 的清單。
- near：Start-19.bin → media/car19.bin；far：Mesh-3.bin → media/far19.bin（依 manifests，並非 Mesh-1.bin，待再次核對）。
- 使用 /usr/bin/python3（numpy、PIL），不使用 Blender。
- 已寫入並驗證 candidates/p1/tools/extract.mjs；far 確認位於 Mesh-3.bin（Mesh-1.bin 只有 far5–far9）。
- 已寫入 candidates/p1/tools/qa.py 與 geom.c；輪胎圓柱間隙已和 arch-report 原工具交叉比對一致。開始完整低算力量測。
- 完整量測已完成（約 9 秒）並存於 candidates/p1/data/qa.json；已產生 CPU 預覽。下一步：真車對照、報告、CSV。
- 2026-12-30 14:05（台北時間）：第一階段 QA 完成，報告見 candidates/p1/REPORT.md，重跑指令 bash candidates/p1/accept_p1.sh。
- 驗收結果：1、6、7（現況紀錄）、8 通過；2、3、4、5 未通過，原因皆為現有車模問題。
- 完整驗收時第 6 項瀏覽器逾時；其後改用減少動態效果停用車庫自動旋轉，單獨重跑第 6 項，前、側、後三張截圖已在同一次執行完成，0 錯誤。
- 本輪未修改車模。下一階段需協調後修正輪胎穿模、卡鉗位置、role 12 與 far 零法線。

- 2026-12-30：已 merge origin/main 6f4e82f，P1 來源不變。輪心 role 12 改 role 9，卡鉗保留 role 12；far 10 個零法線已修復。交付檔在 candidates/p1/output/。等待大段建模排隊；本階段未跑完整驗收、未出圖。

- 2026-12-30：依更正將 near、far 輪心由發光的 role 9 改為各輪圈最多的 role 7；卡鉗保留。軸距維持 2,670 mm。未跑完整驗收、未出圖。

- 2026-12-30 16:22（台北時間）：完成 v1-appearance 外觀精修大段建模。已 merge origin/main b28a609（Start-19.bin / Mesh-3.bin 不變）。透過 candidates/p1/tools/build_appearance.py（Blender 5.3.1）產出 near（57,570v / 64,937t）與 far（13,678v / 17,164t），輪胎外徑對齊 header 350.0 mm、車高與輪心與輪拱線不變、輪心維持 role 7、卡鉗改為立體內縮 3D（role 12, groups 5–8）、補建左駕座艙內裝／V8 引擎室／鈦排氣／後擴散器鰭片／頭燈環與平滑車漆法線。.blend 與 .glb 放於 /workspace/tianshi/private-handoff/p1/v1-appearance/（附 SHA256SUMS 與 README.md）。已跑最低限度檢查（檔案開檔、可重跑、第 2 項格式、role 12 規則、第 8 項範圍）與出圖（v1_before_after.png、v1_blueprint_overlay.png）。續作步驟：交由 Dot 執行第 3–6 項工程驗收與封包整合。

- 2026-12-30 16:33（台北時間）：**v2 已中止、只是半成品、不替換正式版**。已依停工指示取消 v2-shell，現有半成品原檔（`.blend`、`.glb`、`SHA256SUMS` 與私人藍圖疊圖）移存至 `/workspace/tianshi/private-handoff/p1/v2-wip/`。中止前做到：已以 merge 同步 origin/main `5b5d6af`、寫妥 `build_appearance.py`（車頂平滑降 45 mm 至 1,188 mm、前保桿／葉子板／側門進氣口局部細分與 Taubin 光順、P1 10 輻鍛造輪圈 role 7 與煞車碟 role 11、匯出設定審核無叢集量化）與 `verify_v2_shell.py`，未更新 `REPORT.md` 與 `integration.json`，不替換正式版。
