## 第二階段：輪心材質、far 法線與軸距出處

以 merge（`513adb5`）同步 origin/main `6f4e82f`，未 rebase。Start-19.bin 與 Mesh-3.bin 整個檔案、P1 在 packages.js 的位置、壓縮紀錄及解碼後網格，均與原基底 `7104ab9` 相同。

輸出為 `candidates/p1/output/p1_near.bin` 與 `p1_far.bin`；原始網格保留在 `candidates/p1/baseline/`。整合時所需的來源與快取版本見 `candidates/p1/integration.json`。共用封包未修改，待 Dot 整合。

| LOD | 輪心 groups 1–4 role 12 面（前 → 後） | 卡鉗 groups 5–8 role 12 面（前 → 後） | 全部 role 12 面（前 → 後） | 零法線（前 → 後） |
| --- | --- | --- | --- | --- |
| near | 320 → 0 | 48 → 48 | 368 → 48 | 0 → 0 |
| far | 48 → 0 | 32 → 32 | 80 → 32 | 10 → 0 |

**材質選擇：role 7（輪圈合金），near 與 far 的四個輪組都相同。** 上一版的 role 9 會發光，已更正。每個 LOD、每個 group 1–4 都從自己的原始網格選擇輪圈面數最多的材質；統計時排除輪胎 role 10、原輪心誤用的 role 12，以及發光材質。

| LOD | Group | 原輪圈面數（排除上述材質） | role 3 | role 6 | role 7 | 選定 |
| --- | --- | --- | --- | --- | --- | --- |
| near | 1、2、3、4（各輪） | 2,840 | 688 | 563 | 1,069 | 7 |
| far | 1、2（各輪） | 545 | 137 | 86 | 250 | 7 |
| far | 3、4（各輪） | 409 | 108 | 45 | 182 | 7 |

| LOD | 原始輪心 | 上一版輪心 | 目前輪心 | 整個 LOD 的 role 7 面數（原始 → 目前） |
| --- | --- | --- | --- | --- |
| near | role 12：320 面 | role 9：320 面 | role 7：320 面 | 4,476 → 4,796 |
| far | role 12：48 面 | role 9：48 面 | role 7：48 面 | 914 → 962 |

- `coach.frag` 第 136、142 行：role 7 是合金材質，emission 為 0。賽車與攝影棚路徑中，role 7 也走金屬分支，不走 role 8、9、13 的發光分支。
- `game.js` 第 26 行：自訂輪圈支援的車型包含 P1（19）。`engine.js` 的 `buildCustomRimGeometry()` 對 P1 移除 groups 1–4 中 role 6、7、4、12 的面。P1 的剎車碟例外只保護指定的頂點紀錄。用這些實際判斷式檢查，near 320/320、far 48/48 個輪心面都會被標記移除，沒有混合材質面。
- 輪心顏色因此由原本的橘紅改為與輪圈相同的銀灰色。未新增全域材質；卡鉗及前一步修復的法線保持不變。

**法線：** far 的 10 個零法線都在車身，多數連接正反兩面的雙面三角形，直接相加會互相抵消。依相鄰三角形繞序計算面積加權法線，方向相反的面改用同位置的分離頂點。far 新增 12 個頂點（9,316 → 9,328），仍為 16-bit 索引；三角形數 15,738 不變，所有三角形的位置都不變。near 只改了輪心材質。

| 交付檔 | SHA256 |
| --- | --- |
| output/p1_near.bin | `00fb9246e27e58de24ec38aea80de6dbc69e9d62ecabe51f9ea52ec9150e4418` |
| output/p1_far.bin | `1ef245203ed59e546df497ab6d5816ae2b9bf155941c822e2e084187d1890ce0` |

只重建：`bash /workspace/tianshi/p1/candidates/p1/accept_p1.sh --build-only`，會寫入交付檔並再重建一次逐位元比對。完整驗收指令 `bash candidates/p1/accept_p1.sh` 會重建到暫存位置，與交付檔比對。隔離遊戲測試已改為載入候選網格，尚未執行。

### 軸距原始出處

1. **McLaren 官方媒體新聞資料（McLaren P1 Press Kit，2018 年存檔）**：<https://web.archive.org/web/20180513152352/https:/www.cars.mclaren.press/press-kits/mclaren-p1>
   - Technical Information 原文：`Length, mm (inches) | 4,588 (180.6)`；`Wheelbase, mm (inches) | 2,670 (105.1)`。
   - 這次直接開啟存檔失敗，原文取自該頁的搜尋索引內容。
2. **McLaren 編寫的車主手冊（ManualsLib 轉載）**：<https://www.manualslib.com/manual/1643049/Mclaren-P1.html?page=224>
   - 7.6 Vehicle Dimensions 原文：`A Vehicle length 4,588mm (15 ft.)`；`B Wheelbase 2,630mm (8 ft. 7in.)`。
   - [同一手冊第 225 頁](https://www.manualslib.com/manual/1643049/Mclaren-P1.html?page=225) 原文：`NOTE: All dimensions are approximate.`
3. **McLaren 現行官網規格**：<https://cars.mclaren.com/es-es/legacy/mclaren-p1/specification>，目前頁面未列出軸距。

**結論：** 兩個數字都能追溯到 McLaren 編寫的文件，所以不能說其中一個完全不是官方資料。McLaren 官方新聞資料的技術規格是 **2,670 mm**；車主手冊轉載頁是 **2,630 mm**，相差 40 mm。建議建模與技術規格採用 **2,670 mm**：它出自專門列出技術規格的官方新聞資料，並與 Wikipedia、Ultimatecarpage 及目前模型一致。手冊中的兩種寫法，英制換算與各自的公制數值相符（2,630 mm 約 8 ft 7 in，2,670 mm 約 105.1 in），因此不是單位換算造成。McLaren 沒有公開說明差異原因；手冊誤植只是可能的推測，無法證實。手冊本身只註明尺寸為近似值。

本階段未跑完整 ACCEPTANCE、未出圖。下方保留第一階段報告作為修改前紀錄。

---
