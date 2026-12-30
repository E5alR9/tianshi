## 第二階段：輪心材質、far 法線與軸距出處

以 merge（`513adb5`）同步 origin/main `6f4e82f`，未 rebase。Start-19.bin 與 Mesh-3.bin 整個檔案、P1 在 packages.js 的位置、壓縮紀錄及解碼後網格，均與原基底 `7104ab9` 相同。

輸出為 `candidates/p1/output/p1_near.bin` 與 `p1_far.bin`；原始網格保留在 `candidates/p1/baseline/`。整合時所需的來源與快取版本見 `candidates/p1/integration.json`。共用封包未修改，待 Dot 整合。

| LOD | 輪心 groups 1–4 role 12 面（前 → 後） | 卡鉗 groups 5–8 role 12 面（前 → 後） | 全部 role 12 面（前 → 後） | 零法線（前 → 後） |
| --- | --- | --- | --- | --- |
| near | 320 → 0 | 48 → 48 | 368 → 48 | 0 → 0 |
| far | 48 → 0 | 32 → 32 | 80 → 32 | 10 → 0 |

**材質選擇：role 9。** `coach.frag` 中 role 12 是固定橘紅金屬漆／清漆，base 為 `vec3(1.,.056,.005)`。role 9 的 base 為 `vec3(1.,.012,.002)`，粗糙度 .18、清漆 .4；role 13 的 base 為 `vec3(1.,.18,.014)`，顏色偏橘且沒有清漆。role 12 與 role 9 在 `engine.js` 的反射材質中也是相同的紅色。role 1 會隨自訂車漆變色，其餘既有輪圈材質是灰、銀或黑色。因此 role 9 是 P1 現有材質中顏色最接近原輪心的固定色，且不跟隨車漆變色。未新增全域材質。卡鉗逐位元組不變。

role 9 的限制：它原本是尾燈材質，會發光，並隨剎車狀態略變亮。另外，`engine.js` 的自訂輪圈替換集合原本包含 role 12，不包含 role 9，使用自訂輪圈時可能留下原輪心飾件。若協調方更重視不發光及自訂輪圈相容性，可改用金屬 role 6，但會失去原有紅色。

**法線：** far 的 10 個零法線都在車身，多數連接正反兩面的雙面三角形，直接相加會互相抵消。依相鄰三角形繞序計算面積加權法線，方向相反的面改用同位置的分離頂點。far 新增 12 個頂點（9,316 → 9,328），仍為 16-bit 索引；三角形數 15,738 不變，所有三角形的位置都不變。near 只改了輪心材質。

| 交付檔 | SHA256 |
| --- | --- |
| output/p1_near.bin | `9995a27a9df5bf9fb46a389f116c4d61dd191c79b250d3af790a8d06b4cbbbfd` |
| output/p1_far.bin | `163cad805916f9610fd3d0f064105bc7fd51b3d279d6c7ef802fe839858e005c` |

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
