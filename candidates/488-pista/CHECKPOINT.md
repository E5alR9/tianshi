# 488 Pista CHECKPOINT (v2)

- 狀態：**v2 四項修正全數完成並推送 `candidate/488-pista-grok`**
- 更新時間：2026-12-30 18:32 (UTC+8)
- 交付 SHA256：
  - `mesh/car17-near.bin`: `7c9c6626417ea217ecccf18405bc455e289132d93c54a6871570be7c73a2d2b1`（55,614 頂點、車損餘裕 9,921）
  - `mesh/far17.bin`: `4ed335499159e1299798f4f5dfc0091cb100f97ab2702c1aa00b47becbe852a3`（12,223 頂點、zeroNormals = 0）
- 關鍵進度：
  1. 輪胎掃掠：內縮 `role 4/5` 內襯＋收窄 `role 5` 平底板，靜止＋回彈 `[-50, 0] mm` × 滿舵 `34.95°` Ackermann 四輪 Near/Far **全部 0 碰撞**；`[-50, +50] mm` 前輪碰撞由 48/63 → 28/63（Far 50/63 → 28/63），並附上 `+15..+50 mm` 受限於不可拉高 `role 1` 外拱緣（`z=0.698..0.720` vs 胎頂 `0.740`）之完整幾何證明。
  2. Far LOD 實機驗證：成功打包注入暫存 `Mesh-3.bin`（FNV-1a 通過），強制渲染 338 幀、0 錯誤，附 7 角度實機截圖。
  3. 獨立可拆板金：已定位引擎阻塞 `coach.vert:65,67-98` 與 `engine.js:610`，提出 `spare` byte `panelId` 方案；`private-handoff` `.blend`/`.glb` 已含 6 個 `openEdges=0` 獨立閉合可拆板金件。
  4. 頂點數勘誤：確認原版 `car17-near.bin` 正確值為 `64,172` 頂點 / `83,920` 面（`REPORT_V1.md` 的 `43,727` 為轉錄誤植）。
