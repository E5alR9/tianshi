# P1 進度

- 2026-12-30（台北時間）：已建立 candidate/p1-grok，基底 main 7104ab9fa16b1f8a2e1c9ae71b407ffef2698b89。
- 已確認 P1 = McLaren P1，track.js carlist[19]（第 20 台），遊戲亦使用 track.js 的清單。
- near：Start-19.bin → media/car19.bin；far：Mesh-3.bin → media/far19.bin（依 manifests，並非 Mesh-1.bin，待再次核對）。
- 使用 /usr/bin/python3（numpy、PIL），不使用 Blender。
- 已寫入並驗證 candidates/p1/tools/extract.mjs；far 確認位於 Mesh-3.bin（Mesh-1.bin 只有 far5–far9）。
- 已寫入 candidates/p1/tools/qa.py 與 geom.c；輪胎圓柱間隙已和 arch-report 原工具交叉比對一致。開始完整低算力量測。
- 完整量測已完成（約 9 秒）並存於 candidates/p1/data/qa.json；已產生 CPU 預覽。下一步：真車對照、報告、CSV。
