# Huracán EVO 輪心材質與 far 法線修正

- `car13-near.bin`、`far13-far.bin`：待整合的修正網格，分別對應 `media/car13.bin`、`media/far13.bin`。
- 輪心蓋（旋轉 group 1–4）由 role 12 改為既有 role 7（合金輪圈主材質）。卡鉗（固定 group 5–8）保留 role 12。afdf372 曾使用 role 4，現依新規則改為 role 7。
- far 車身中線 16 個零／短法線，改為相鄰三角形依面積加權的主法線方向。這些頂點由正反兩面共用，直接平均會互相抵消；`coach.frag:519` 會把法線翻向視角。
- 位置、頂點數、面數、索引、header 都沒有變。未修改共用打包檔，由 Dot 整合；整合時需更新相關快取版本。
- 逐點資料與 SHA256：`fix-report.json`。

## 原始基準：旋轉 group 1–4 的材質

自訂輪圈替換清單為 `engine.js` 的 `replace`：4、6、7、12；其中指定的 role 7 碟盤頂點受保護。

| role | 用途 | near 頂點 | near 面 | far 頂點 | far 面 | 自訂輪圈會替換 |
|---|---|---:|---:|---:|---:|---|
| 7 | 合金輪圈本體：輪輻、輪圈邊緣、輪轂 | 3029 | 3780 | 424 | 826 | 是 |
| 7 | 碟盤（engine.js 記錄的碟盤頂點） | 520 | 496 | 192 | 368 | 否 |
| 6 | 輪圈亮面金屬：輪唇等 | 2269 | 2252 | 270 | 346 | 是 |
| 4 | 輪圈外側少量深色飾件 | 384 | 192 | 12 | 4 | 是 |
| 3 | 深色塑膠：內側輪桶、輪轂周圍與螺絲等細節 | 3088 | 2752 | 300 | 528 | 否 |
| 16 | 輪圈上的黑色飾件 | 960 | 640 | 28 | 14 | 否 |
| 10 | 輪胎橡膠 | 7168 | 11776 | 1137 | 2350 | 否 |
| 5 | 胎側深色條紋 | 2048 | 2048 | 0 | 0 | 否 |
| 12 | 原輪心蓋（本次修正） | 168 | 320 | 32 | 48 | 是 |

role 7 是輪輻使用的材質，也是替換清單內最常用的輪圈材質；near 與 far 皆以三角面數為最多。near 若只看頂點數，role 3（3088）比 role 7 的輪圈部分（3029）多 59 個，但 role 3 不在自訂輪圈替換清單內，engine.js 註解也把它歸為碟盤／深色輪桶等保留部位。

重跑（從 repo 根目錄）：
```
/usr/bin/python3 candidates/huracan-evo/mesh/fix_hub_normals.py
bash candidates/huracan-evo/qa/accept_huracan-evo.sh
```
修正腳本一律從 `candidates/huracan-evo/qa/meshes/` 的原始基準重建。
驗收腳本檢查這裡的修正檔：重建比對、開啟與匯出、格式、role 12、修改範圍。舊的基準驗收腳本保留在 `candidates/huracan-evo/qa/legacy/accept_huracan-evo_baseline.sh`，原有掃掠腳本仍在 `candidates/huracan-evo/qa/tools/`。
