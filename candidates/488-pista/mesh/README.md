# far17 零法線修正

- 修正檔：`candidates/488-pista/mesh/far17.bin`（與解壓後的 far17 相同格式）
- 快取版本：`488-pista-far17-normal-3e5da2cc0637`
- 只改頂點 2235 的法線：int8 (0, 0, 0) → (-59, -90, 68)。相鄰 4 個面皆非退化，採面積加權。
- 重建（在 repo 根目錄）：`python3 candidates/488-pista/fix_far17_normal.py`
- 驗證：`cd candidates/488-pista/mesh && sha256sum -c SHA256SUMS`

| 檔案 | SHA256 |
|---|---|
| 原始解壓 far17（唯讀取自 Mesh-3.bin） | `06099ceac9e4c2f2507421ed8f4bb18a5ec2ed406297cd271e547ef8a432387b` |
| 修正後 `mesh/far17.bin` | `3e5da2cc0637bbbb3fdb8b46005f721be2ec4a7d3e2814803ba95f966d0eefb4` |

共用打包檔未修改，由 Dot 整合。`qa/meshes/` 與 REPORT.md 保留為原始基準紀錄。
