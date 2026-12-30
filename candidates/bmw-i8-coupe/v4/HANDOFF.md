# BMW i8 Coupé (2014) v4 車身主要板件重建 — 交接

- 分支：`candidate/bmw-i8-grok`；公開目錄：`candidates/bmw-i8-coupe/v4/`（不含任何 `.blend` 或 `.glb`）。
- 私人原檔目錄：`/workspace/tianshi/private-handoff/bmw-i8-coupe/v4/`（含 `.blend`、三級 PBR GLB、`SHA256SUMS`、`README.md`，以及僅供參考的 `ref/` 與 `ref_compare/`）。
- 授權狀態：私人原檔，未確認公開授權。
- 車隊 ID：待分配。
- 範圍：只做外觀車身主要板件重建，沿用 v3 輪組與外輪拱線。穿模、輪組掃掠、碰撞、LOD 效能與正式發布交給 Dot，本版沒有跑這些。
- 座標系：引擎慣例 +X 駕駛左、−Y 前方、+Z 上。原廠尺寸 4.689 × 1.942 × 1.293 m（含後照鏡寬 2.080 m），軸距 2.800 m。
- 來源：`/workspace/tianshi/private-handoff/bmw-i8-coupe/v1-source/BMW-i8-original-v1-editable.glb`。

## 1. 檔案與 SHA256

### 公開分支（`candidates/bmw-i8-coupe/v4/`）

| 檔案 | SHA256 |
|---|---|
| out/BMW-i8-v4-near.bin | a57a0cb99c2641d6080da408d85d5e268f1768a5fa88800162a28816fe7f4d50 |
| out/BMW-i8-v4-mid.bin | 4ba5bf7131593397bdb6ed6ad641f694c8383ffeff77347b605e83e1b0940531 |
| out/BMW-i8-v4-far.bin | d2f5d9d0fa578059a83e06ac453f8e5571da1deb5b756b2abf21441e4bd2a419 |
| accept_v4.sh | a9699f8a612e476eaf24ca6af9aa35e8c7921640f83fbd62930bb9e8d113bb08 |
| tools/build_v4.py | ed61b02885ef906500d25f4f4ce2e91e37750496543df4b2eaa7234ef3c91f90 |
| tools/v4_panels.py | 479947e5a9ca2d486c3dca5b241cae54685bdfae049aba1c96e9ccce8576557a |
| tools/export_bin.py | e1356e923b77c3729eb42927178b9e71c4a6167e2a1951905d5f10769ae21011 |
| tools/check_v4.py | 4122d8993083e4fadbdb306dd45b4129eb7aab9155dd5b110133da93d7bc0617 |
| tools/make_blend_v4.py | 9f5859d5da9ccc782f60781a9c409cbb7b26bb9942646c30f61bedcdf9e27e76 |
| tools/render_compare_v4.py | 086d8f10cca3c6b8ffe69623937403a0757c3acae56f7603f6fdb5fce126efcd |
| data/binary-qa.json | 4772685badd4f6ff615c93a11a1362cdd148fa78d03c534a06622bf2571fc529 |
| data/check_v4.json | daf114fded6902ed11ae890df43684eca6f85a339eb8fbdd6bc2606434ef3e6f |
| data/lod-stats.csv | bac9363d3e0811a81b1b04c282d0b5e7f616cb45be81f61a791795990daa4bd7 |

### 私人交接（`/workspace/tianshi/private-handoff/bmw-i8-coupe/v4/`）

| 檔案 | SHA256 |
|---|---|
| BMW-i8-v4-near.glb | 11c56fef3b06c3d1e97da689599d31ea95650f9d2b602088f441ef73dd50108c |
| BMW-i8-v4-mid.glb | e16c5d3101e58f3cea00253625fa6dbe0cb16477554cf12d2af2653d7531dc47 |
| BMW-i8-v4-far.glb | 7b35f65b0bf075f8ba92aa600b234496d6ab4216be9df5a2b9cbc4ef2e736cfc |
| BMW-i8-v4.blend | b84eff097a2fb65ffd4e09c9a9ab157e658b73aadc187637fb6014ee3df371e4 |

### 對照圖（左 v3、右 v4，同鏡頭同光源，Workbench studio）

- `candidates/bmw-i8-coupe/v4/images/v4_compare_34_front.png`
- `candidates/bmw-i8-coupe/v4/images/v4_compare_side.png`
- `candidates/bmw-i8-coupe/v4/images/v4_compare_34_rear.png`
- `candidates/bmw-i8-coupe/v4/images/v4_compare_front.png`
- `candidates/bmw-i8-coupe/v4/images/v4_compare_rear.png`
- `candidates/bmw-i8-coupe/v4/images/v4_compare_far_34_rear.png`

含原廠參考圖之三格並排對照僅存放於 `/workspace/tianshi/private-handoff/bmw-i8-coupe/v4/ref_compare/`（未 commit 到公開 repo）。

重跑：`candidates/bmw-i8-coupe/v4/accept_v4.sh`。

## 2. 主要板件重建內容（三個 LOD 皆套用，保留 14 組既有 PBR 材質與 role）

1. **引擎蓋與 U 型前臉、雙腎護罩與藍色飾條**：前懸（`y < -1.86`，鎖定前輪拱）往內收弧並加入下巴內縮，引擎蓋平滑前傾壓低鼻尖高度；重建貼合引擎蓋曲面的 U 型黑色對比飾板（`BONNET black central contrast panel`，role 3）；重建寬扁六角圓潤雙腎護罩（`Kidney closed grille -1/1`，role 16）與立體藍色飾框（`Kidney electric trim -1/1`，role 15）；重建斜向掃掠黑色前氣簾與藍色下唇（role 16 / role 15）。
2. **細長雷射頭燈**：緊鄰雙腎外側重建細長後掠頭燈燈座（`Headlamp dark housing -1/1`，role 16）、U 型白色日行燈條（`Headlamp U LED -1/1`，role 8）與雷射藍燈眉飾條（`Headlamp laser blue brow -1/1`，role 15）。
3. **浮動式 C 柱翼片與車頂分層**：移除 v3 高拱半圓提把狀翼片，改為由車頂 C 柱（`z = 1.235`）一路單調下掠至尾燈上方（`z = 0.795`）的低伏空氣力學翼片（`Flying buttress top/outer/inner/underside -1/1`），下方保留黑色導流通道，並於車頂交界加上 `Roof layered rail -1/1`（role 3）。
4. **側面淚滴型凹面與下緣藍色飾條**：前後輪拱間的門板與側裙區雕塑出淚滴型內凹曲面；重做貼合車身的下緣藍色飾條（`blue lower sill accent -1/1`，role 15），在後輪拱前俐落上揚。
5. **車尾分層 U 型尾燈與擴散器**：後懸（`y > 1.86`，鎖定後輪拱與 v3 的 0.970 m 後葉子板半寬）加入尾角圓弧收斂與下部內縮；在浮動 C 柱尾端下方重建分層 U 型紅色尾燈（`Tail black glass housing -1/1` + `Tail signature red blade -1/1`，role 9）、全寬四鰭片黑色下擴散器（`Rear bumper lower dark insert -1` + `Rear diffuser fin 0..3`）與後保桿 U 型藍色飾條（role 15）。
6. **蝶翼門分縫線**：依原廠蝶翼門走向重建連續貼合車身的分縫線（`Butterfly door shutline -1/1`，`Painted panel gap`，role 3）。

## 3. 最低限度檢查結果

| 項目 | 結果 |
|---|---|
| 檔案能開、能匯出 | 通過。三個 GLB（private-handoff）皆可讀；`BMW-i8-v4.blend` 可開（28 個 mesh）並可匯出 GLB |
| 可重跑 | 通過。`accept_v4.sh` 重建之 3 個 GLB（比對 private-handoff）與 3 個 `.bin`（比對 `v4/out/`）SHA256 逐位元一致 |
| 第 2 項格式 | 通過。三級皆 `uint16`（near 51,741、mid 38,074、far 27,124 頂點）；header 1.4 / 1.4 / 0.351125；groups 0..8；車牌 role 28 為 8 頂點 / 4 面；零法線、退化面、壞索引皆為 0；外框 4.689 × 2.080 × 1.293 m |
| role 12 | 通過。只出現在 g5–g8 四個卡鉗，旋轉件上為 0 |
| 第 8 項範圍與原檔隔離 | 通過。只推 `candidate/bmw-i8-grok`，不動 main / gh-pages / 共用打包檔 / 共用物理；公開分支 0 個 `.glb` 或 `.blend` |
| 外輪拱與後葉子板限制 | 通過。前／後輪拱區頂點與高度維持 v3 原樣；後葉子板維持 v3 半寬（肩線 0.971 m、拱唇 0.970 m） |
| PBR | near/mid 14/14、far 12/12 材質保留 `pbrMetallicRoughness`，無新增全域材質 |

## 4. 仍不像原廠的地方

- `A_SIDE` 在極端前角與後角（`|x| ≈ 0.65–0.80`）仍有一道窄銀色立面貼在頭燈／尾燈外緣附近，正前與正後視角仍看得出接縫線，要徹底消除需將 `A_SIDE` 與 `FRONT/REAR fascia` 重新拓樸焊合為單一連續殼面。
- 前葉子板靠近前輪拱前緣的轉折仍略硬，與真車流暢的雙曲面前保桿頰面還有差距。
- 浮動式 C 柱翼片外緣在車尾上方的收邊較直，真車該處有更細緻的曲面扭轉並與尾燈上緣無縫包覆。
- 後窗玻璃與後引擎蓋仍沿用原版 `H_CABIN` 幾何，未重做真車的階梯式黑玻璃散熱百葉細節。
- 側面淚滴凹面的光影層次受原 `A_SIDE`／`BUTTERFLY DOOR` 網格密度限制，細節折線不如高面數真車 NURBS 銳利。

## 5. 交給 Dot 的項目（本版未跑）

- 第 3–6 項：四輪全轉向與懸吊行程掃掠、機械件干涉、輪拱間隙實測、隔離車庫實機截圖與 LOD 效能。
- v4 新重建的前／後保桿下緣、側裙與擴散器是否與車底板／輪胎有穿插。
- v4 未重建碰撞殼（v2 碰撞殼僅作參考）。
- 共用打包檔整合與正式發布。
