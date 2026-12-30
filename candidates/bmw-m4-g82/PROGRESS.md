# BMW M4 G82 建模進度（candidate/bmw-m4-grok）

更新時間：2026-12-30 (UTC+8)

## 已完成
- [x] MG-1 基線量測與掃掠報告（commit `33c458b`）
- [x] MG-2 輕量二進位修復 v1（commit `8a257fa`）
- [x] MG-3 合併 `origin/main`（commit `27bc27b`）並讀完新版 `ACCEPTANCE.md`（含 role 12 新規則）
- [x] MG-3 重度建模生成器 `v2/tools/build_m4_v2.py` 完成，已於無頭 Blender 5.3.1 建出 `stock` 與 `widebody` 的 `.blend`、`.glb`、`cinema-g82.bin`、`near-g82.bin`、`far-g82.bin`、`rig-g82.json`
  - `stock`: near 55,211 verts / 103,903 tris，far 11,060 verts / 19,930 tris
  - `widebody`: near 58,385 verts / 110,852 tris，far 11,455 verts / 20,688 tris

## 下一步
- [ ] 執行 `ACCEPTANCE.md` 全 8 項驗收腳本（重跑 SHA-256 比對、格式與 role 12 檢查、動態輪拱與轉向掃掠、煞車 BVH 與卡鉗/轉向節掃掠、輪拱真實感比對、獨立本機遊戲車庫測試與 near/far 同角度截圖、前後對比渲染、範圍檢查）
- [ ] 產出兩份獨立報告（`v2/stock/REPORT.md`、`v2/widebody/REPORT.md`）與驗收結果表並 push

## 續跑方式
```bash
cd /workspace/tianshi/bmw-m4/git-wt
git checkout candidate/bmw-m4-grok
nice -n 10 /home/box/.local/bin/blender -b -t 4 --python candidates/bmw-m4-g82/v2/tools/build_m4_v2.py -- stock
nice -n 10 /home/box/.local/bin/blender -b -t 4 --python candidates/bmw-m4-g82/v2/tools/build_m4_v2.py -- widebody
```
