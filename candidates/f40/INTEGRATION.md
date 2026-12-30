# F40 整合說明（供 Dot 封裝用）

本分支 `candidate/f40-grok` 依 `ACCEPTANCE.md` **不改動** 任何共用封裝與索引檔（`Start-16.bin`、`Mesh-3.bin`、`packages.js`、`index.html`），全部維持與 `origin/main`（`6f4e82f`）完全相同。

里程碑一（外觀精修）產出的精修檔位於：
- **near**：`candidates/f40/media/car16.bin`（**60,675 頂點、82,694 面、uint16**，`1,224,284` bytes，SHA256 `26b89c4cdb419a1a21d83a82d336d5ae56c3e5473c4add072ccb914c353d6f3d`）
- **far**：`candidates/f40/media/far16.bin`（**17,344 頂點、21,456 面、uint16**，`336,884` bytes，SHA256 `d0ee8c53de31fb0d98c43eb3eb2b4ac21f23276705d08d81bce1c5bc2639b6bd`）

兩者皆維持 **uint16（≤ 65,535 頂點）**，因此 `near` 不需要 uint32 fallback。

---

## 1. `near` 寫回位置：`Start-16.bin`（未壓縮）

`Start-16.bin` 內條目為未壓縮直接串接，索引記錄於 `packages.js` 的 `manifest["Start-16.bin"]`。替換 `media/car16.bin`（原 `1343288` → 新 `1224284` bytes，`delta = -119004` bytes）後，其餘條目偏移一律位移 `-119004` bytes，內容位元組與 SHA256 完全不變。

| 條目 | 原偏移 | 原長度 | 新偏移 | 新長度 | 解壓後長度 |
|---|---:|---:|---:|---:|---:|
| `media/car16.bin` | 0 | 1343288 | 0 | 1224284 | 1343288 → 1224284 |
| `media/finish/016.webp` | 1343288 | 182128 | 1224284 | 182128 | 182128 → 182128 |
| `media/finish/116.webp` | 1525416 | 184188 | 1406412 | 184188 | 184188 → 184188 |
| `media/finish/216.webp` | 1709604 | 181236 | 1590600 | 181236 | 181236 → 181236 |
| `media/grid/016.mp4` | 1890840 | 467205 | 1771836 | 467205 | 467205 → 467205 |
| `media/grid/016s.bin` | 2358045 | 190301 | 2239041 | 190301 | 190301 → 190301 |
| `media/grid/116.mp4` | 2548346 | 461653 | 2429342 | 461653 | 461653 → 461653 |
| `media/grid/116s.bin` | 3009999 | 192579 | 2890995 | 192579 | 192579 → 192579 |
| `media/grid/216.mp4` | 3202578 | 461252 | 3083574 | 461252 | 461252 → 461252 |
| `media/grid/216s.bin` | 3663830 | 190206 | 3544826 | 190206 | 190206 → 190206 |
| `soundtrack/gemini16.mp3` | 3854036 | 1338235 | 3735032 | 1338235 | 1338235 → 1338235 |

- `Start-16.bin` 總長：**5192271 → 5073267** bytes
- 原 SHA256：`e5a58770fabf981bfc281ae8eae774653947f633fe71ab8af50002b30dbf40a6`
- 新 SHA256：`c0c62f2432102e7c5f51b1d12c01b18629bc44a1a3ce4b6935de432aa5a0ee0a`
- `meshRecord`：`null`（未壓縮，無需 `meshRecords` 紀錄）

---

## 2. `far` 寫回位置：`Mesh-3.bin`（lane 重排 + LZ4 壓縮）

`Mesh-3.bin` 內 5 個條目以遊戲自訂 lane 重排 + LZ4 壓縮後直接串接，索引記錄於 `packages.js` 的 `manifest["Mesh-3.bin"]` 與 `meshRecords["media/far16.bin"]`。替換 `media/far16.bin`（壓縮後原 `144204` → 新 `188951` bytes，`delta = +44747` bytes）後，`far17`～`far19`（含 P1 `far19`）偏移一律位移 `+44747` bytes，內容完全不變。

| 條目 | 原偏移 | 原壓縮長度 | 新偏移 | 新壓縮長度 | 解壓後長度 |
|---|---:|---:|---:|---:|---:|
| `media/far15.bin` | 0 | 143299 | 0 | 143299 | 244334 → 244334 |
| `media/far16.bin` | 143299 | 144204 | 143299 | 188951 | 260168 → 336884 |
| `media/far17.bin` | 287503 | 140278 | 332250 | 140278 | 232196 → 232196 |
| `media/far18.bin` | 427781 | 146389 | 472528 | 146389 | 228944 → 228944 |
| `media/far19.bin` | 574170 | 130858 | 618917 | 130858 | 206240 → 206240 |

- `Mesh-3.bin` 總長：**705028 → 749775** bytes
- 原 SHA256：`918428f66d155c591dce79b93082c7908f136b23f310a38e7baa2589c6c6fd84`
- 新 SHA256：`8c19b9c35dccc07e19c3c6a8f5173c299876752e3e3b09600a5eb94c016b766c`
- 新壓縮片段 SHA256：`68c656ef6859a5cf68907b1a99b751b26a0263216347a3212a70973a1ae26634`
- `meshRecords["media/far16.bin"]`：**`[336884, 1374049795]`**（`[decodedBytes, u32Check]`）

---

## 3. 壓縮格式與自動暫存腳本

- 壓縮格式：遊戲自訂 lane 重排 + LZ4 區塊壓縮（對應 `packages.js` 的 `unpackMesh(block, size, checksum)` 與 `candidates/f40/tools/package_fix.py` 的 `pack()`）。
- 驗證與暫存腳本（寫到 repo 外的暫存目錄，不動 repo 共用檔）：
```bash
/usr/bin/python3 -B candidates/f40/tools/package_fix.py --out /tmp/f40-stage
```
該腳本會同時產出更新後的 `Start-16.bin`、`Mesh-3.bin`、`packages.js`（已同步更新 `manifest` 與 `meshRecords`）、`index.html`（同步更新 cache version 查詢參數）與完整 `integration.json`，並逐一驗證其他所有條目（含 `media/far19.bin` P1 與 `Start-16.bin` 其餘媒體檔）位元組完全一致。

---

## 4. 給 Dot 的碰撞與掃掠備註

- 輪拱開口高度依規則 **未抬高**（`dz <= 0`）。
- 前胎直徑校正為原廠 245/40 ZR17（`627.8 mm`，半徑 `0.3139 m`），後胎為 335/35 ZR17（`666.3 mm`，半徑 `0.33315 m`）。由於遊戲目前僅有單一 `uAxle.z = 0.340 m`，請於實機整合與轉向／壓縮掃掠時確認前輪接地間隙與輪拱餘裕。
- 固定件 `role 12` 僅存在於 `group 0`（尾燈內圈與賽車桶椅／引擎室紅蓋）與 `group 5–8`（四顆固定卡鉗，各 43 面）；旋轉件 `group 1–4` 均為 **0 面 `role 12`**。
