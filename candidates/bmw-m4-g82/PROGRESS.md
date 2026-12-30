# BMW M4 G82 建模進度（candidate/bmw-m4-grok）

更新時間：2026-12-30 (UTC+8)

## 已完成
- v2（ca14edf）與 v3（b5835de）已交付，保留原有檔案。
- v4 輕量外觀修正原始腳本完成：後保桿／葉子板連續曲面、前氣簾實心內凹導風槽、放大凸起的高對比 M4 車尾銘牌。

## v4 下一步
- 以 nice -n 19、Blender headless 2 執行緒重建 stock 與 widebody。
- 分開交付兩版；.blend／GLB 僅放私人目錄 /workspace/tianshi/private-handoff/bmw-m4-g82/v4/。
- 做最低限度檢查及低取樣 v3／v4 對照圖。
- 第 3–6 項：改由 Dot 負責、未驗收。

## 續跑方式
```bash
cd /workspace/tianshi/bmw-m4/git-wt
nice -n 19 /home/box/.local/bin/blender -b -t 2 --python-exit-code 1 --python candidates/bmw-m4-g82/v4/tools/build_m4_v4.py -- stock
nice -n 19 /home/box/.local/bin/blender -b -t 2 --python-exit-code 1 --python candidates/bmw-m4-g82/v4/tools/build_m4_v4.py -- widebody
```
