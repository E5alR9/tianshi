# KAIRO S6 TA（車位 20）far 零法線修正

- 輸出：`candidates/kairo-s6-ta/fixed/far20.bin`，161,666 bytes，已解碼的遊戲網格格式（20-byte header、每頂點 12 bytes、uint16 索引），用於取代 `media/far20.bin`。
- 原檔取自 `Mesh-4.bin` offset 0。只修正 x＝0 中線上的 65 個零法線：64 個 role 1、1 個 role 5，全部屬於 g0。
- 這些頂點由同一薄片正反兩面共用，直接平均相鄰面法線會互相抵消。因此依相鄰面面積，以不區分正負號的方向平均（外積總和的主要特徵向量）計算，中央線 x 分量設為 0，並統一朝向車體外側的大約方向，再編碼為 ±127 的有號位元組。`coach.frag` 會把著色法線翻向視線。
- 限制：為保留所有索引，沒有拆分共用頂點。near 對這些位置使用分離的正反頂點；far 的單一頂點無法同時儲存兩個方向，其中一面的插值仍可能有細微差異。找回原始來源後可再檢查。
- 驗證：零法線 **65 → 0**；只有這 65 個頂點的法線欄位改變，共 104 bytes。其他位元組完全相同，包含 header、位置、索引、既有法線、車牌 UV、材質 role 及 group。卡鉗、輪組與輪拱均未修改。
- 原檔 SHA256：`2a5b8cecca2e246a772e97622fed26c72a9d785d0f743e8b86f90b8ead8a8fea`
- 修正檔 SHA256：`3b4d2bb6dfd5e4ebde01efc8a9182c75a7172afc65af2fdf09702159bfa91e66`
- 明細：`far20_normals.csv`、`verification.json`。

由 Dot 整合：目前 `Mesh-4.bin?v=52099aba72005432`。重新封裝後，須以新的 `Mesh-4.bin` SHA256 前 16 碼更新快取版本，並同步更新 `packages.js` 的 manifest、`media/far20.bin` 的 meshRecords（解碼長度及 checksum）與後續資料位移；若改存未壓縮資料，則移除該網格的 meshRecords。本分支沒有修改共用封包。

從 repo 根目錄重跑生成或只做驗證：

```bash
PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 candidates/kairo-s6-ta/tools/fix_far_normals.py
PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 candidates/kairo-s6-ta/tools/fix_far_normals.py --verify
```

本次依指示未重跑完整驗收或行程掃掠。`REPORT.md` 仍記錄修正前的基準稽核。
