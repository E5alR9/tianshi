# BMW M4 G82 建模進度（candidate/bmw-m4-grok）

更新時間：2026-12-30 (UTC+8)

## 已完成
- v2（ca14edf）與 v3（b5835de）已交付，保留原有檔案。
- v4 原廠版與寬體版已分開完成：後保桿／葉子板連續曲面、前氣簾實心內凹導風槽、放大凸起的高對比 M4 車尾銘牌。
- 各版報告、重跑腳本、數據與左右對照圖位於 `v4/stock/`、`v4/widebody/`。
- v4 .blend／GLB、SHA256 與 README 位於私人目錄 `/workspace/tianshi/private-handoff/bmw-m4-g82/v4/`，待 Grok Bot 轉交 Dot。

## v4 未完成處
- 頭燈透明外罩等待 GPT 決定；輪圈雙色 CNC 銑面本段未做。
- 為節省 CPU，各版只建置一次，未做第二次重建逐位元比對。
- 第 3–6 項：改由 Dot 負責、未驗收。

## 續跑方式
```bash
cd /workspace/tianshi/bmw-m4/git-wt
nice -n 19 /home/box/.local/bin/blender -b -t 2 --python-exit-code 1 --python candidates/bmw-m4-g82/v4/tools/build_m4_v4.py -- stock
nice -n 19 /home/box/.local/bin/blender -b -t 2 --python-exit-code 1 --python candidates/bmw-m4-g82/v4/tools/build_m4_v4.py -- widebody
```
