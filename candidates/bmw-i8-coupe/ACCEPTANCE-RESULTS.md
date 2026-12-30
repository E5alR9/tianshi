# BMW i8 Coupé 自我驗收結果

第一階段：測量報告。依共用 8 項清單檢查；最終車模尚未通過驗收。

| # | 項目 | 指令 | 輸出摘要 | 結果 |
|---|---|---|---|---|
| 1 | 可重跑 | `bash candidates/bmw-i8-coupe/measure/accept_measure.sh` | 未產生遊戲 .bin，因為本階段是測量報告。替代檢查：重建 near／mid／far 引擎座標 GLB，與交付檔逐位元相同；測量 CSV、建議行程及機械檢查 JSON 也相同。SHA256：near `40ecce3c7cd37620825d7547cc62425be6332ca787b91120406c8b7d93e89b09`；mid `d01e33d3ebb8e3a383111d847ff178a3170eeb0c65c94a79a8e8f378d04ee9c1`；far `e726414b40285ceb6da1fcc7c964884143b96f273f9e84a87fd9156944195dcc` | **未通過** |
| 2 | 格式 | `python3 candidates/bmw-i8-coupe/measure/tools/verify.py；`ls candidates/bmw-i8-coupe/measure/engine`` | `python3 candidates/bmw-i8-coupe/measure/tools/verify.py`；`ls candidates/bmw-i8-coupe/measure/engine` | **未通過** |
| 3 | 輪胎對車身 | `python3 candidates/bmw-i8-coupe/measure/tools/verify.py` | 三個 LOD、四輪共 18912 姿態，碰撞 0；齒條 ±0.52 rad，內輪 34.54°，前行程 −72～+40 mm、後 −72～+28 mm，步距 1 mm。最小徑向間隙 7.81 mm，位於 mid RL、壓縮 28 mm、轉向 0.0°，輪拱碳纖維內折邊，三角面中心 [0.9204, 1.367, 0.7396] m。此結果以尚未套用的建議行程為前提；現有共用物理行程仍會穿模。每輪數據見 data/proposed_sweep.csv。 | 通過（限建議行程） |
| 4 | 機械件 | `blender -b --disable-autoexec --factory-startup -t 4 --python-exit-code 1 --python candidates/bmw-i8-coupe/measure/tools/mechanical.py -- candidates/bmw-i8-coupe/measure/source candidates/bmw-i8-coupe/measure/accept-out/data` | 建議範圍內，各 LOD 60 姿態：輪圈、碟盤、卡鉗對車身為 0。卡鉗對碟盤：near／mid／far 各 60／60。卡鉗對輪圈：near 0、mid 60、far 10。原始模型沒有獨立羊角、避震器、控制臂。 | **未通過** |
| 5 | 輪拱真實性 | `git diff --check 7104ab9 -- candidates/bmw-i8-coupe/measure/source；`bash candidates/bmw-i8-coupe/measure/accept_measure.sh 內含來源雜湊驗證`` | `cd candidates/bmw-i8-coupe/measure && python3 tools/verify.py` | **未通過** |
| 6 | 實機 | ``ls candidates/bmw-i8-coupe/measure/engine candidates/bmw-i8-coupe/measure/renders`` | `ls candidates/bmw-i8-coupe/measure/engine candidates/bmw-i8-coupe/measure/renders` | **未通過** |
| 7 | 外觀 | ``blender -b --disable-autoexec --factory-startup -t 4 --python-exit-code 1 --python candidates/bmw-i8-coupe/measure/tools/render.py -- candidates/bmw-i8-coupe/measure`` | `blender -b --disable-autoexec --factory-startup -t 4 --python-exit-code 1 --python candidates/bmw-i8-coupe/measure/tools/render.py -- candidates/bmw-i8-coupe/measure` | **未通過** |
| 8 | 範圍 | `git diff --cached --name-only；git ls-remote --heads origin main gh-pages` | 本次交付只新增 candidates/bmw-i8-coupe/，未改 main、gh-pages 或共用物理，未部署。推送目標僅為 candidate/bmw-i8-grok。 | 通過 |

詳細報告：[measure/REPORT.md](measure/REPORT.md)。
