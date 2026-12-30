# ION RX4（車位 22）整合說明

基準：候選分支 candidate/ion-rx4-grok，commit 8a594b5a17739373cc17dace40c630a5827b4ab8；正式版 main 6f4e82f95481a1f1e4507478b2afa3917fc6cd7a。本次檔案以 8a594b5 已清理的 RX4 為來源。

## 材質處理

依 /workspace/tianshi/ACCEPTANCE.md 的「role 12 規則」，role 12 是正式版固定橘紅金屬漆。只修正旋轉輪圈、輪心、輪桶上誤用的 role 12；車身與原設計為橘紅的固定卡鉗保留 role 12。
檢查結果：near 與 far 的旋轉件 groups 1–4 都沒有 role 12，因此沒有任何部件需要轉換。獨立交付的 rx4_near.bin、rx4_far.bin 與 8a594b5 中解出的模型逐位元相同。本候選分支與 main 都沒有 ACCEPTANCE.md，故以共用的 /workspace/tianshi/ACCEPTANCE.md 為準。

| role 12 面數 | near 修改前 | near 修改後 | far 修改前 | far 修改後 |
|---|---:|---:|---:|---:|
| 車身 group 0 | 1512 | 1512 | 287 | 287 |
| 旋轉輪組 groups 1–4 | 0 | 0 | 0 | 0 |
| 固定卡鉗 groups 5–8 | 656 | 656 | 84 | 84 |

兩級退化面、零法線、壞索引皆為 0；groups 0–8 完整；header ax 前／後／半徑為 1.285／1.265／0.341 m。near 保留先前清理後的 4 個未引用頂點，不影響繪製。

## 各 role 面數

| role | near 修改前 | near 修改後 | far 修改前 | far 修改後 |
|---|---|---|---|---|
| 1 | 11980 | 11980 | 5116 | 5116 |
| 2 | 2076 | 2076 | 1762 | 1762 |
| 3 | 7202 | 7202 | 1503 | 1503 |
| 4 | 6232 | 6232 | 2559 | 2559 |
| 5 | 6200 | 6200 | 1955 | 1955 |
| 6 | 4616 | 4616 | 511 | 511 |
| 7 | 5864 | 5864 | 1372 | 1372 |
| 8 | 1092 | 1092 | 81 | 81 |
| 9 | 500 | 500 | 118 | 118 |
| 10 | 3308 | 3308 | 1274 | 1274 |
| 12 | 2168 | 2168 | 371 | 371 |
| 14 | 44 | 44 | 32 | 32 |
| 15 | 1312 | 1312 | 141 | 141 |
| 16 | 664 | 664 | 241 | 241 |
| 19 | 244 | 244 | 166 | 166 |
| 25 | 260 | 260 | 97 | 97 |
| 27 | 210 | 210 | 15 | 15 |
| 28 | 4 | 4 | 4 | 4 |
| 合計 | 53976 | 53976 | 17318 | 17318 |

## Dot 寫回位置

所有偏移與長度單位均為 bytes，偏移從 0 開始。交付的 rx4_near.bin、rx4_far.bin 是解碼後的獨立網格。

| 共用封包 | packages.js 的 manifest 鍵 | 寫入偏移 | main 原長度 | 目前及本次寫入長度 | 寫入內容 |
|---|---|---|---|---|---|
| Start-22.bin | media/car22.bin | 0 | 856460 | 854504 | rx4_near.bin 原樣寫入 |
| Mesh-4.bin | media/far22.bin | 224117 | 132765 | 123848 | rx4_far.packed.bin 寫入；或將 rx4_far.bin 壓縮後寫入 |

### 寫入步驟

1. 先確認整合目標中的上述偏移與相鄰資產；若其他車的整合已改變這些共用封包，以整合當時的 packages.js 重新定位 RX4，不要直接覆蓋舊偏移。
2. near：把本目錄的 rx4_near.bin 寫入 Start-22.bin。near 不壓縮。
3. far：把本目錄的 rx4_far.packed.bin 寫入 Mesh-4.bin。這是 rx4_far.bin 的壓縮版本，可直接使用。若由其他工具重新壓縮 rx4_far.bin，須依實際輸出更新壓縮長度與快取版本。
4. 每段寫入原 RX4 保留區段。下表的尾端填充區只位於 RX4 自己的原區段內，可用零填滿；不要移動或覆寫其他資產。

| 共用封包 | RX4 起始偏移 |  RX4 保留區段長度 | 填充開始偏移 | 填充長度 |
|---|---|---|---|---|
| Start-22.bin | 0 | 856460 | 854504 | 1956 |
| Mesh-4.bin | 224117 | 132765 | 347965 | 8917 |

### 解碼資料與校驗值

| LOD | 解碼 bytes | meshRecords 的 FNV-1a 32 位元校驗值 | 解碼資料 SHA256 | 寫入封包的資料 SHA256 |
|---|---|---|---|---|
| near | 854504 | 不適用（未壓縮） | 084c3eb9880318cd97fbb2ec39f4531493212131bdf3d048a853730ea0f162a9 | 084c3eb9880318cd97fbb2ec39f4531493212131bdf3d048a853730ea0f162a9 |
| far | 226364 | 4048415371 | 1eef1316c60a677ee79df3c7228582587f0b492cc0585a84e3e29b06b461eebd | 1ee03b0c7391b082c8e0a421872939b486546992d15eb81525f208e5d46d5251 |

packages.js 設定：

- manifest["media/car22.bin"] = ["Start-22.bin",0,854504]；不需要 meshRecords。
- manifest["media/far22.bin"] = ["Mesh-4.bin",224117,123848]。
- meshRecords["media/far22.bin"] = [226364,4048415371]，即 [解碼長度, FNV-1a]。
- FNV-1a 作用於解碼後的網格：初值 2166136261，逐位元組執行 hash = ((hash XOR byte) × 16777619) mod 2³²。
- far 壓縮格式：先取前 20 bytes 標頭；頂點資料按 12 個位元組欄位分欄；uint16 索引的兩個位元組欄位分別做逐項差分，再排列各欄。最後以 packages.js 中 unpackMesh 可讀的 LZ 格式編碼。rx4_far.packed.bin 已完成這些步驟。

## 快取版本

| 設定 | main 6f4e82f | 目前候選分支 8a594b5 | 寫入本次檔案後 |
|---|---|---|---|
| Start-22.bin | Start-22.bin?v=2a9f8d863054ef91 | Start-22.bin?v=c33f3490dbf78cb3 | Start-22.bin?v=c33f3490dbf78cb3 |
| Mesh-4.bin | Mesh-4.bin?v=52099aba72005432 | Mesh-4.bin?v=cd3f67db47cf358b | Mesh-4.bin?v=cd3f67db47cf358b |
| packages.js（index.html 內的引用） | packages.js?v=dea3153f078af55f | packages.js?v=ae679527c74befd3 | packages.js?v=ae679527c74befd3 |

快取版本為整個檔案 SHA256 的前 16 個十六進位字元。先整合封包，再更新 packages.js 的 versions，最後更新 index.html 所引用的 packages.js 版本。

若 Dot 從目前候選分支整合，這些值在 8a594b5 已更新，重複寫入相同內容不會再改變它們。若從 main 整合，需寫入 RX4 資料並套用上表所有設定。若整合時共用封包還包含其他車的變更，必須依合併後的整個檔案重新計算快取版本。

預期整合後完整封包 SHA256（以目前候選分支的其他內容不變為前提）：

- Start-22.bin：7094016 bytes，c33f3490dbf78cb308f49d37c5f547c9ca60d3781cb3f3b5b321bf8de18339aa
- Mesh-4.bin：738168 bytes，cd3f67db47cf358b6f03ca9650d36e46854553f3fd14d45db93c611a2a468124

車身與卡鉗的實機同角度截圖驗證尚未執行；本次為離線格式與材質檢查。
