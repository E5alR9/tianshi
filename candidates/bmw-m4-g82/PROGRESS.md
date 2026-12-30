# BMW M4 G82 建模進度（candidate/bmw-m4-grok）

更新時間：2026-12-30 (UTC+8)

## 已完成
- v2（ca14edf）、v3（b5835de）、v4（73a7a2c）與 v5（b76d74f）已交付，保留原有檔案。
- v6 大段外觀與內裝（原廠版、寬體版分開交付）已完成：
  1. 尾燈降至原廠高度並改為 G82 LCI／CSL L 型雷射尾燈；M4 銘牌移至 BMW 圓標中心略下方。
  2. 銘牌補上 Competition 小字與三色 M 斜條（role 15／11／12）。
  3. 前氣簾改為開放式貫通通道直通輪拱內，寬體版氣簾長度補齊至 270 mm 並避開下移後的定風翼。
  4. 左駕（+X）內裝升級：M 碳纖桶椅、BMW Curved Display 曲面螢幕、M 方向盤（紅色 M1／M2 按鍵與 12 點鐘標記），保留 8AT 兩踏板與自排桿。
  5. 輪圈改為雙色 CNC 銑面（亮色 role 6＋暗色 role 3／7，旋轉件 group 1–4 零 role 12／9／13）。
- 各版報告、重跑腳本、數據與 7 組左右對照圖位於 `v6/stock/`、`v6/widebody/`。
- v6 .blend／GLB、SHA256SUMS 與 README.md 位於私人目錄 `/workspace/tianshi/private-handoff/bmw-m4-g82/v6/`，待 Grok Bot 轉交 Dot。

## v6 未完成處
- 頭燈透明外罩等待 GPT 回覆。
- 為節省 CPU，各版只建置一次，未做第二次重建逐位元比對。
- 第 3–6 項：改由 Dot 負責、未驗收。

## 續跑方式
```bash
cd /workspace/tianshi/bmw-m4/git-wt
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 nice -n 19 /home/box/.local/bin/blender -b -t 2 --python-exit-code 1 --python candidates/bmw-m4-g82/v6/tools/build_m4_v6.py -- stock
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 nice -n 19 /home/box/.local/bin/blender -b -t 2 --python-exit-code 1 --python candidates/bmw-m4-g82/v6/tools/build_m4_v6.py -- widebody
```
