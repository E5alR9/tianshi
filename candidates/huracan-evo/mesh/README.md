# Huracán EVO 輪心材質與 far 法線修正

- `car13-near.bin`、`far13-far.bin`：待整合的修正網格，分別對應 `media/car13.bin`、`media/far13.bin`。
- 輪心蓋（旋轉 group 1–4）由 role 12 改為既有 role 4（深色飾條，接近原車黑色輪心蓋）。role 4 也在自訂輪圈的替換清單內。卡鉗（固定 group 5–8）保留 role 12。
- far 車身中線 16 個零／短法線，改為相鄰三角形依面積加權的主法線方向。這些頂點由正反兩面共用，直接平均會互相抵消；`coach.frag:519` 會把法線翻向視角。
- 位置、頂點數、面數、索引、header 都沒有變。未修改共用打包檔，由 Dot 整合；整合時需更新相關快取版本。
- 逐點資料與 SHA256：`fix-report.json`。

重跑（從 repo 根目錄）：
```
/usr/bin/python3 candidates/huracan-evo/mesh/fix_hub_normals.py
```
腳本一律從 `candidates/huracan-evo/qa/meshes/` 的原始基準重建，並附最低限度自查。

原有 `candidates/huracan-evo/qa/accept_huracan-evo.sh` 仍檢查原始基準，尚未改成檢查這裡的修正檔。
