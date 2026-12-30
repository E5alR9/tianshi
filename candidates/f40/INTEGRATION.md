# F40 整合說明（供 Dot 封裝用，里程碑二）

本分支 `candidate/f40-grok` 依 `ACCEPTANCE.md` **不改動** 任何共用封裝與索引檔（`Start-16.bin`、`Mesh-3.bin`、`packages.js`、`index.html`），全部維持與 `origin/main`（`6f4e82f`）完全相同。

里程碑二產出的精修檔位於：
- **near**：`candidates/f40/media/car16.bin`（**62,240 頂點、82,696 面、uint16**，`1243076` bytes，SHA256 `7cd37eee4b4bf7cd7c32db15b84bdac3746cf8afc54817d5626994bb89bb358c`）
- **far**：`candidates/f40/media/far16.bin`（**17,797 頂點、21,526 面、uint16**，`342740` bytes，SHA256 `b600628202aa2af78a30ab741a7b7333d09dff9b44ceaf1149f7c31e72ecb566`）

兩者皆維持 **uint16（≤ 65,535 頂點）**，因此 `near` 不需要 uint32 fallback。

---

## 1. `near` 寫回位置：`Start-16.bin`（未壓縮）

`Start-16.bin` 內條目為未壓縮直接串接，索引記錄於 `packages.js` 的 `manifest["Start-16.bin"]`。替換 `media/car16.bin`（原 `1343288` → 新 `1243076` bytes，`delta = -100212` bytes）後，其餘條目偏移一律位移 `-100212` bytes，內容位元組與 SHA256 完全不變。

| 條目 | 原偏移 | 原長度 | 新偏移 | 新長度 | 解壓後長度 |
|---|---:|---:|---:|---:|---:|
| `media/car16.bin` | 0 | 1343288 | 0 | 1243076 | 1343288 → 1243076 |
| `media/finish/016.webp` | 1343288 | 182128 | 1243076 | 182128 | 182128 → 182128 |
| `media/finish/116.webp` | 1525416 | 184188 | 1425204 | 184188 | 184188 → 184188 |
| `media/finish/216.webp` | 1709604 | 181236 | 1609392 | 181236 | 181236 → 181236 |
| `media/grid/016.mp4` | 1890840 | 467205 | 1790628 | 467205 | 467205 → 467205 |
| `media/grid/016s.bin` | 2358045 | 190301 | 2257833 | 190301 | 190301 → 190301 |
| `media/grid/116.mp4` | 2548346 | 461653 | 2448134 | 461653 | 461653 → 461653 |
| `media/grid/116s.bin` | 3009999 | 192579 | 2909787 | 192579 | 192579 → 192579 |
| `media/grid/216.mp4` | 3202578 | 461252 | 3102366 | 461252 | 461252 → 461252 |
| `media/grid/216s.bin` | 3663830 | 190206 | 3563618 | 190206 | 190206 → 190206 |
| `soundtrack/gemini16.mp3` | 3854036 | 1338235 | 3753824 | 1338235 | 1338235 → 1338235 |

- `Start-16.bin` 總長：**5192271 → 5092059** bytes
- 原 SHA256：`e5a58770fabf981bfc281ae8eae774653947f633fe71ab8af50002b30dbf40a6`
- 新 SHA256：`79250708ec60cd40e8531c3110db36ba5074ca4ea0eb3addef00164fa282317d`
- `meshRecord`：`null`（未壓縮，無需 `meshRecords` 紀錄）

---

## 2. `far` 寫回位置：`Mesh-3.bin`（lane 重排 + LZ4 壓縮）

`Mesh-3.bin` 內 5 個條目以遊戲自訂 lane 重排 + LZ4 壓縮後直接串接，索引記錄於 `packages.js` 的 `manifest["Mesh-3.bin"]` 與 `meshRecords["media/far16.bin"]`。替換 `media/far16.bin`（壓縮後原 `144204` → 新 `187713` bytes，`delta = +43509` bytes）後，`far17`～`far19`（含 P1 `far19`）偏移一律位移 `+43509` bytes，內容完全不變。

| 條目 | 原偏移 | 原壓縮長度 | 新偏移 | 新壓縮長度 | 解壓後長度 |
|---|---:|---:|---:|---:|---:|
| `media/far15.bin` | 0 | 143299 | 0 | 143299 | 244334 → 244334 |
| `media/far16.bin` | 143299 | 144204 | 143299 | 187713 | 260168 → 342740 |
| `media/far17.bin` | 287503 | 140278 | 331012 | 140278 | 232196 → 232196 |
| `media/far18.bin` | 427781 | 146389 | 471290 | 146389 | 228944 → 228944 |
| `media/far19.bin` | 574170 | 130858 | 617679 | 130858 | 206240 → 206240 |

- `Mesh-3.bin` 總長：**705028 → 748537** bytes
- 原 SHA256：`918428f66d155c591dce79b93082c7908f136b23f310a38e7baa2589c6c6fd84`
- 新 SHA256：`db26878f64875c7071d4e5bf40569ae30c8cd6893c25389a1f14c96a5c8e181b`
- 新壓縮片段 SHA256：`759e42a002b0ec106f183f1165f1bbbb5d8ecca22d4766587a6a3441a6ed5a82`
- `meshRecords["media/far16.bin"]`：**`[342740, 288113611]`**（`[decodedBytes, u32Check]`）

---

## 3. 壓縮格式與自動暫存腳本

```bash
/usr/bin/python3 -B candidates/f40/tools/package_fix.py --out /tmp/f40-stage
```
該腳本會寫到 repo 外的暫存目錄（不動 repo 共用檔），同步產出更新後的 `Start-16.bin`、`Mesh-3.bin`、`packages.js`、`index.html` 與 `integration.json`，並逐一驗證其他所有條目（含 `media/far19.bin` P1）位元組完全一致。

---

## 4. 物理、輪徑與 role 12 備註（給 Dot）

- **Bin header 與輪心／車高完全未動**：與 `6f4e82f` 完全一致（`frontAxle = 1.225000`、`rearAxle = 1.225000`、`wheelRadius = 0.335000 m`，header 輪徑 = **`670.00 mm`**）。
- **前後輪胎網格外徑**：皆對齊 header 輪徑 **`670.09 mm`**（半徑 `0.33505 m`，輪心 `cz = 0.3350 m`，接地 `z_min = 0.0000 m`）；胎寬維持原廠前 `245 mm`、後 `335 mm`。
- **輪拱開口線**：嚴格維持不抬高、不壓低（`max |dz| <= 1e-6 m`），拱口內側已補黑色防濺內襯（`role 3`）。
- **role 12**：僅存在於固定件（`group 5–8` 卡鉗各 43 面，`near group 0` 284 面、`far group 0` 98 面）；旋轉件 `group 1–4` 均為 **0 面 `role 12`**。
