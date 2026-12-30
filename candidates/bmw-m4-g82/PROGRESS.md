# BMW M4 G82 建模進度（candidate/bmw-m4-grok）

更新時間：2026-12-30 (UTC+8)

## 已完成
- v2（ca14edf）、v3（b5835de）與 v4（73a7a2c）已交付，保留原有檔案。
- v5 原廠版與寬體版已分開完成：寬體前氣簾避開灰色橫向飾條、銘牌恢復接近原廠尺寸與位置的金屬字、前氣簾加入明暗層次。
- 後保桿與葉子板保留分件，渲染中未見明顯接縫；判斷理由見各版報告。
- 各版報告、重跑腳本、數據與左右對照圖位於 `v5/stock/`、`v5/widebody/`。
- v5 .blend／GLB、SHA256SUMS 與 README 位於私人目錄 `/workspace/tianshi/private-handoff/bmw-m4-g82/v5/`，待 Grok Bot 轉交 Dot。

## v5 未完成處
- 頭燈透明外罩、輪圈雙色 CNC 銑面等待 GPT 回覆。
- 為節省 CPU，各版只建置一次，未做第二次重建逐位元比對。
- 第 3–6 項：改由 Dot 負責、未驗收。

## 續跑方式
```bash
cd /workspace/tianshi/bmw-m4/git-wt
nice -n 19 /home/box/.local/bin/blender -b -t 2 --python-exit-code 1 --python candidates/bmw-m4-g82/v5/tools/build_m4_v5.py -- stock
nice -n 19 /home/box/.local/bin/blender -b -t 2 --python-exit-code 1 --python candidates/bmw-m4-g82/v5/tools/build_m4_v5.py -- widebody
```
