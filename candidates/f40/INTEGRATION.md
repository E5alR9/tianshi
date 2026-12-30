# F40 far16 整合說明（給 Dot）

狀態：**far 修正待封裝**。依 ACCEPTANCE.md 第 8 項，`candidate/f40-grok` 的共用打包檔 `Mesh-3.bin`、`Start-16.bin`、`packages.js`、`index.html` 均已還原為 `6f4e82f`。修正後的 far16 只放在 `candidates/f40/media/far16.bin`，由負責統一封裝的 Dot 寫入。

near `candidates/f40/media/car16.bin` 與原版完全相同，**Start-16.bin 不需要更新**。far16 保留原版全部 44 面 role 12，並修正 10 個零法線。

## 1. 目標封裝與位置

目標是共用封裝 **`Mesh-3.bin`**。此檔沒有檔頭或內建索引，是五個壓縮片段直接串接。索引在 `packages.js`。下表以 `6f4e82f` 為準，偏移皆為 **從 0 開始的位元組**。

| 條目 | `packages.js` 第 4 行 `manifest` 欄位起始欄（從 1 起） | 原偏移 | 原壓縮長度 | 新偏移 | 新壓縮長度 | 解壓後長度 |
|---|---:|---:|---:|---:|---:|---:|
| `media/far15.bin` | 8175 | 0 | 143299 | 0 | 143299 | 244334 → 244334 |
| `media/far16.bin`（F40） | 8217 | 143299 | 144204 | 143299 | 143890 | 260168 → 260192 |
| `media/far17.bin` | 8264 | 287503 | 140278 | 287189 | 140278 | 232196 → 232196 |
| `media/far18.bin` | 8311 | 427781 | 146389 | 427467 | 146389 | 228944 → 228944 |
| `media/far19.bin`（P1） | 8358 | 574170 | 130858 | 573856 | 130858 | 206240 → 206240 |

原 far16 區間為 `[143299, 287503)`；新區間為 `[143299, 287189)`。原／新 `Mesh-3.bin` 總長為 **705028 → 704714** bytes。

## 2. 壓縮格式

使用遊戲自訂的 **lane 重排 + LZ4 區塊式壓縮**，不是 gzip、zlib 或標準 LZ4 檔，沒有外部檔頭。實作為 `packages.js` 的 `unpackMesh(block,size,checksum)`；壓縮程式是 `candidates/f40/tools/package_fix.py` 的 `pack()`。

1. 保留網格前 20 bytes 檔頭（頂點數 uint32、索引數 uint32、前軸、後軸、半徑）。
2. 後面的每個頂點 12 bytes，依位元組欄轉置存放。最後的索引區也依位元組欄轉置，且每個欄做逐位元組差分（後值減前值，模 256）。far 索引為 little-endian uint16。
3. 對上述資料做 LZ 壓縮：每個 token 高 4 bits 是字面資料長度、低 4 bits 是匹配長度減 4；值為 15 時接著讀取 255 累加的延伸長度。字面資料之後是 little-endian uint16 往回偏移。
4. `meshRecords[key] = [解壓後長度, FNV-1a 32-bit]`。FNV-1a 計算**解壓後**資料，初值 2166136261，乘數 16777619。

解壓後原始 far16：260168 bytes；新 far16：260192 bytes（+24 bytes）。壓縮後原版 144204 bytes；新版 **143890** bytes（**−314** bytes）。

## 3. SHA256

| 檔案／片段 | 長度 bytes | SHA256 |
|---|---:|---|
| 原版 `Mesh-3.bin`（`6f4e82f`） | 705028 | `918428f66d155c591dce79b93082c7908f136b23f310a38e7baa2589c6c6fd84` |
| 原版 far16 壓縮片段 | 144204 | `55aa6b70e6b34022008a5ddf5ca4b44cc15ce55cf56f7473656f61f4bc5f50bb` |
| 原版 far16 解壓後（參考） | 260168 | `6a4485ef4f61d709f2cce1cb4386653e15abe7a4e541412768f12e8fa2f263f2` |
| 新 far16 壓縮前：`candidates/f40/media/far16.bin` | 260192 | `1340a5ed0d02c647b5c2e2e9ad57a456a40d6e4ea2c9f885aba571494fae320f` |
| 新 far16 壓縮後 | 143890 | `ac8ffe5865a3bf5eafe620236d946542326613e116ef74ef3008e50d0445f4d7` |
| 整合後的 `Mesh-3.bin`（僅在基準上整合 F40 時） | 704714 | `d3216047f5ecae8b833318560bbc0180861f4d38432f7a59ae0eec91f4aaeb8d` |

## 4. 需要更新的索引與快取欄位

以下位置以 `6f4e82f` 為準；若其他車已先整合，請用鍵名搜尋，不要依固定字元位置修改。

| 位置 | 欄位 | 原值 | 新值 |
|---|---|---|---|
| `packages.js` 第 4 行，第 8217 欄（檔案 byte 8392） | `manifest["media/far16.bin"]` = `[封裝檔, 偏移, 壓縮長度]` | `["Mesh-3.bin",143299,144204]` | `["Mesh-3.bin",143299,143890]` |
| `packages.js` 第 4 行 | `manifest["media/far17.bin"]`、`far18`、`far19` | 見第 1 節 | 偏移各減 314，長度不變 |
| `packages.js` 第 5 行，第 400 欄（檔案 byte 42241） | `meshRecords["media/far16.bin"]` = `[解壓後長度, FNV-1a]` | `[260168,3964228418]` | `[260192,1029837552]` |
| `packages.js` 第 4 行，第 41530 欄（檔案 byte 41705） | `versions["Mesh-3.bin"]` | `Mesh-3.bin?v=918428f66d155c59` | `Mesh-3.bin?v=d3216047f5ecae8b` |
| `index.html` 第 76 行 | `<script src="packages.js?v=…">` | `packages.js?v=dea3153f078af55f` | `packages.js?v=24c6a4fa2742dd6c` |

快取版本是對應檔案 SHA256 的前 16 個十六進位字元。遊戲會用 manifest 算出的最大結束位置當作整個封裝長度，偏移或最後長度不一致會導致 `Partial bundle` 或範圍讀取錯誤。

**偏移調整：** 令 `delta = 新壓縮長度 − 原壓縮長度 = 143890 − 144204 = −314`。

- far16 本身的偏移不變，只改長度。
- 同一 `Mesh-3.bin` 中，起始偏移小於 far16 的條目（far15）不變。
- 起始偏移大於 far16 的**所有**條目（far17、far18、P1 的 far19），新偏移 = 原偏移 + delta。內容和壓縮長度原樣保留，因此直接移動原本的壓縮位元組即可。
- 其他封裝檔的條目不調整。

## 5. 寫回步驟

在 repo 根目錄執行：

```bash
/usr/bin/python3 -B candidates/f40/tools/build_fix.py --out /tmp/f40-rebuild
cmp /tmp/f40-rebuild/far16.bin candidates/f40/media/far16.bin

# 以基準 6f4e82f 產生並驗證暫存封裝
/usr/bin/python3 -B candidates/f40/tools/package_fix.py --out /tmp/f40-integration

# 若統一封裝時其他車已更新同一封裝，改讀取整合者目前的目錄
/usr/bin/python3 -B candidates/f40/tools/package_fix.py --source /path/to/integration-repo --out /tmp/f40-integration-current
```

`--out` 必須是 repo 以外、尚不存在或空的目錄；省略時會自動建立暫存目錄。腳本拒絕寫入 repo，**不會覆寫 repo 裡的 `Mesh-3.bin` 或其他共用檔**。輸出：

- `staged/Mesh-3.bin`、`staged/packages.js`、`staged/index.html`：已驗證的待整合檔。
- `staged/far16.packed.bin`：單獨的新 far16 壓縮片段。
- `source/`：本次讀取的來源副本。
- `integration.json`：整合前後每個條目的偏移與 SHA256。

手動整合的等效步驟：

1. 確認來源 `Mesh-3.bin` 為上表原版 SHA256。若已整合其他車輛，保留那些修改，改用 `--source` 從來源目錄自己的 manifest 讀取位置。腳本只要求來源內的 far16 仍是原版。
2. 確認候選 far16 的 SHA256，壓縮成 `far16.packed.bin`。
3. 在暫存檔串接：`原檔[:far16起點] + 新壓縮片段 + 原檔[far16起點+原壓縮長度:]`。
4. 依第 4 節更新暫存的 `packages.js`，以新 `Mesh-3.bin` 的 SHA256 更新 `versions`，再以新 `packages.js` 的 SHA256 更新暫存 `index.html`。
5. 完成第 6 節驗證後，由 Dot 將三個暫存檔一起放入整合分支並提交。若使用自己的壓縮結果，所有長度、偏移、檢查碼與快取版本都要重新計算。不要直接使用只以舊基準產生的整包檔覆蓋已含其他車輛更新的封裝。

## 6. 寫回後驗證

1. 使用遊戲的 `packages.js` 解碼器逐條解壓 `Mesh-3.bin` 的每個條目，確認 FNV-1a 通過。
2. 解出的 far16 必須與 `candidates/f40/media/far16.bin` **逐位元相同**，SHA256 為 `1340a5ed0d02c647b5c2e2e9ad57a456a40d6e4ea2c9f885aba571494fae320f`。
3. **其他車的 far 條目必須逐位元不變**，包括 P1 的 `media/far19.bin`。比較整合前後各條目的壓縮片段，並確認 `meshRecords` 不變。基準內容如下；若整合前其他車已更新，應與整合前的最新內容比較。

| 條目 | 基準壓縮片段 SHA256 |
|---|---|
| `media/far15.bin` | `c7de157a394e307d7c1fa50694feca2b738c0c47f98e5cdb90638cf3b50dec35` |
| `media/far17.bin` | `369bdd52248f5e7724e4776751a86839a53acf3208157dc46938d1725aa432f6` |
| `media/far18.bin` | `a3ff8302c3f43a493b63fe9b58b442dad59665cb384c67d356a680d11ce80475` |
| `media/far19.bin` | `56dbfcf59e86745fdafacedcfd8143789924703ecf052ed607823b3efe10c4bf` |

4. 依偏移排序後，第一條從 0 開始，各條目連續、不重疊，最後一條結束於 `Mesh-3.bin` 結尾。
5. 確認 `versions["Mesh-3.bin"]` 與 `index.html` 的 `packages.js` 快取版本正確。
6. 可用隔離版遊戲載入暫存封裝（不會寫入 repo）：
   ```bash
   F40_STAGED=/tmp/f40-integration/staged node candidates/f40/tools/garage_role12.cjs
   ```
   此車庫測試會更新 `candidates/f40/renders/garage_*.png` 與對應紀錄。

`candidates/f40/tools/accept_f40.sh` 會從來源重建 near／far、與交付檔逐位元比較，並在暫存目錄重新產生及驗證整合封裝。
