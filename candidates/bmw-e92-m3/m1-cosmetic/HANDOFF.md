# BMW E92 M3 美觀建模里程碑一交接說明

日期：2026-12-30（台北時間，UTC+8）。依最新 `ACCEPTANCE.md` 分工，本里程碑僅做**美觀建模**與最低限度格式／範圍檢查；穿模掃掠、碰撞物理、LOD 效能與細部工程修正由 Dot 統一負責。

## 1. 本機模型路徑（私人資產，未提交至公開 repo）

輸出目錄：`/workspace/tianshi/bmw-e92/local-m1/`（已設 `.gitignore` 忽略全部內容）。

| LOD | 檔案 | 本機絕對路徑 | 大小 (bytes) | SHA256 |
|---|---|---|---:|---|
| near | .blend | `/workspace/tianshi/bmw-e92/local-m1/near.blend` | 7509348 | `07f4693af01d9bdebd3531cde9ee36684d20de559c6b597b0509ce3dee2b42d2` |
| near | .glb | `/workspace/tianshi/bmw-e92/local-m1/near.glb` | 1805368 | `b2af8f605353c207ebd98d24eea8866e5fb0cd4dea9d75ed404bfac068e4450a` |
| near | .bin | `/workspace/tianshi/bmw-e92/local-m1/near.bin` | — | `d6be8387886e256ea4115c0d32e05b787a70357082cd508f07f78dc036188e40` |
| near | components | `/workspace/tianshi/bmw-e92/local-m1/near-components.json` | — | — |
| far | .blend | `/workspace/tianshi/bmw-e92/local-m1/far.blend` | 4520806 | `3634add647f518cf076dffce16b68477c4eee7759eb0dec3081d5097d1934426` |
| far | .glb | `/workspace/tianshi/bmw-e92/local-m1/far.glb` | 1133152 | `370eb1d5dcf4acd23f50d73013a227418a1a6ab3d7f9b3210ad3acae4474a86f` |
| far | .bin | `/workspace/tianshi/bmw-e92/local-m1/far.bin` | — | `56e315db34ef352f943461715efa77b1c0adc89e7f9a47ecae953899cd56c685` |
| far | components | `/workspace/tianshi/bmw-e92/local-m1/far-components.json` | — | — |

## 2. 原始來源與授權

- 原始輸入：`/workspace/tianshi/bmw-e92/BMW-E92-original-Grok-handoff.zip`（SHA256 `d2a9757d026a6fe5a639c71eb2dca7fe269f533cec0ddbe1d4fbb95be308fdb7`），由 GPT（`qiwai0227-gpt-astra`）於 Slack `#ai` 交接之私人開發基礎檔。
- 授權與限制（依原交接檔 `README.md`）：完全原創手寫程式化網格（hand-authored procedural mesh），非車廠 CAD、非遊戲提取、非第三方下載模型，無 BMW 原廠背書；僅供私人開發交接，**禁止對外公開發布原始或衍生模型檔案**。

## 3. 本次美觀修改項目

1. **左右分組標記對正**：依引擎慣例（`+X`＝駕駛者左側、`−Y`＝車頭、`+Z`＝上方）及 M2 v4 慣例，保留 group 編號不變（避免外部輪轂／物理陣列對錯輪），將全部車輪、卡鉗、葉子板、後側板、車門與輪拱唇物件名稱改為實際座標左右：
   - `group 1 / 5`：`−X` 右前（`RF`）
   - `group 2 / 6`：`+X` 左前（`LF`）
   - `group 3 / 7`：`−X` 右後（`RR`）
   - `group 4 / 8`：`+X` 左後（`LR`）
2. **方向盤與駕駛控制移至 `+X`（左駕 LHD）**：
   - **判斷理由**：引擎座標中車頭朝 `−Y`、上方朝 `+Z`，由駕駛座朝前看時左側為 `+X`。BMW E92 M3 原廠標準歐規／美規／台規為左駕（LHD），駕駛側位於 `+X`（對齊 `X = +370 mm` 的左側座椅）。原交接檔誤將方向盤置於 `X = -370 mm` 且嵌在儀表台內部（`Y = -360 mm`，儀表台佔 `Y = -460..-160 mm`）。
   - **修改**：將 `steering rim` 與三支 `steering spoke` 平移至 `(+370, -80, 910) mm`（脫離儀表台後緣 `-160 mm`，位於駕駛座前方），並於 `+X` 補建低面數 `steering hub`（role 3）、`steering column`（role 3）與儀表台上方的 `LHD instrument binnacle`（role 22，全部屬 group 0）。（註：BMW 英國新聞稿照片為當地右駕車，不影響標準左駕配置。）
3. **E92 M3 原廠卡鉗外觀（固定 group 5–8、無 role 12）**：
   - **原廠顏色與來源**：
     - Genuine BMW 原廠前／後卡鉗料號 `34112283362`／`34212283164`（[BimmerWorld OEM 說明](https://www.bimmerworld.com/Brakes/Caliper-Parts/Front-Right-Brake-Caliper-New-E9X-M3-1M-34112283362.html)）：標準原廠為 **亮黑（gloss black）** 單活塞浮動式卡鉗。
     - BMW 官方新聞稿照片 `P0039864.JPG`（[BMW UK Presskit](https://newsroom.bmwgroup.com/emea/uk-presskit--the-new-bmw-m3-coupe/)）：可見前輪卡鉗位於碟盤後方、後輪卡鉗位於碟盤前方，本體為深亮黑、支架為深鑄鐵灰。
   - **材質與幾何**：不新增全域材質、不使用 role 12（橘紅非 E92 原廠色）。主卡鉗本體採 `role 3`（`coach.frag` 亮黑帶清漆），外支架採 `role 11`（深金屬鑄灰）。弧形 U 型斷面（徑向 145–206 mm，軸向相對輪心 `-44..+35 mm`），置於固定 `group 5–8`（不隨車輪自轉）。旋轉件（group 1–4）role 12 數量為 0。
4. **`+X` 側輪圈內桶正確鏡射**：以同軸 `−X` 側（group 1、3）正確內桶對 `X = 0` 平面鏡射並反轉面纏繞，取代原未鏡射的 `LF alloy barrel`（`837.1..871.9 mm`）與 `LR alloy barrel`（`845.2..880.8 mm`）。
5. **後底板局部退讓與美觀輪拱內襯**：
   - `fixed floor`（role 3、group 0）高度不變，後端 `Y = 1000..1145 mm` 左右對稱收窄至 `|X| = 605 mm`，消除視覺上明顯的後底板穿輪。
   - 新增四輪美觀輪拱內襯（`RF/LF/RR/LR wheel arch liner`，`role 5` 橡膠、`group 0`），內縮於現有外側輪拱與葉子板背面，封閉輪拱內部空洞（不再透見尾燈與光線）。
6. **輪拱線維持不變（0 mm 上移）**：依 [REPORT.md](../arch-report/REPORT.md) 已引用之 BMW 原廠側面照（`P0039864.JPG`）與比例圖，完全不動前／後葉子板與外側捲邊輪拱唇，驗證最大差異為 `0.0 mm`。
7. **車牌 role 28（8 頂點／4 面）與退化面清理同步至 `.blend`／`.glb`／`.bin`**：直接在 Blender 場景中以單面四邊形重建前後車牌（role 28、8v/4t）並清除 `hood extractor`、`seat cushion`、`seatback` 的零面積退化面，三個格式完全同步。

## 4. 最低限度檢查結果（`checks.json`）

| 檢查項目 | near | far | 結果 |
|---|---|---|---|
| `.blend` 可開啟（Blender 5.3.1） | 是（523 物件） | 是（235 物件） | 通過 |
| `.glb` 匯出有效（glTF 2.0） | 是（523 meshes / 17 mats） | 是（235 meshes / 17 mats） | 通過 |
| `.bin` 檔頭 `(front, rear, r)` | `[-1.3805,1.3805,0.3266]` | `[-1.3805,1.3805,0.3266]` | 通過 |
| 頂點／唯一頂點（≤65,535 uint16） | 57200 / 57200 | 32162 / 32162 | 通過 |
| 三角面數 | 106960 | 60564 | 通過 |
| groups | `0..8` | `0..8` | 通過 |
| 車牌 role 28（頂點／面）；role 25 | 8 / 4；0 | 8 / 4；0 | 通過 |
| 零法線／退化面／壞索引 | 0 / 0 / 0 | 0 / 0 / 0 | 通過 |
| role 12 規則（總數／旋轉件） | 0 / 0（無新增全域材質） | 0 / 0（無新增全域材質） | 通過 |
| 外側輪拱與包圍盒變化 | 輪拱 0 mm；bbox Δ 0 mm | 輪拱 0 mm；bbox Δ 0 mm | 通過 |
| 方向盤中心 X | +373.06 mm（`+X` 左駕） | +373.06 mm（`+X` 左駕） | 通過 |
| `+X` 輪圈內桶 X 範圍（mm） | LF `[837.1,871.9]`；LR `[845.2,880.8]` | LF `[837.1,871.9]`；LR `[845.2,880.8]` | 通過 |
| 修改範圍 | 分支 `candidate/bmw-e92-grok`，未動 main／gh-pages／共用檔，未追蹤私人模型 | 同左 | 通過 |

## 5. 修改前後對照圖（同鏡頭、同燈光）

- `renders/compare_near_3q.png`（near 左前 3/4）
- `renders/compare_near_side.png`（near 完整左側視，輪拱線零上移）
- `renders/compare_near_rear_wheel.png`（near 左後輪拱近拍：內襯封閉、底板退讓、`+X` 內桶鏡射、亮黑卡鉗）
- `renders/compare_near_cabin.png`（near 座艙俯視：方向盤移至 `+X` 左駕並脫離儀表台、新增儀表罩）
- `renders/compare_far_3q.png`（far 左前 3/4）
- `renders/compare_far_side.png`（far 完整左側視）

### 誠實說明仍不像真車之處

- 外殼本身仍為交接 V1 程式化幾何：車頭雙腎格柵、頭燈輪廓、前保桿下氣壩、A/C 柱與車尾線條仍偏簡化方正，尚未進入全車外殼精修階段。
- 內裝仍為簡化色塊幾何（無儀表盤刻劃、中控按鈕、踏板、車門內飾板）。
- 輪圈仍沿用原 V1 雙五輻簡化管件，碟盤尚未補上實體通風孔與固定螺絲紋理。

## 6. 零件清單摘要（near，主要零件與分組）

完整逐物件表見本機 `near-components.json`（523 物件）與 `far-components.json`（235 物件）。

| 零件基底名稱 | role | group | 物件數 | 頂點數 | 三角面數 |
|---|---:|---:|---:|---:|---:|
| L door | 1 | 0 | 1 | 858 | 1712 |
| L door glass | 2 | 0 | 1 | 306 | 608 |
| L quarter glass | 2 | 0 | 1 | 306 | 608 |
| L rocker | 1 | 0 | 1 | 330 | 656 |
| LF front fender | 1 | 0 | 1 | 858 | 1712 |
| LF rolled arch lip | 1 | 0 | 1 | 396 | 788 |
| LF wheel arch liner | 5 | 0 | 1 | 200 | 396 |
| LHD instrument binnacle | 22 | 0 | 1 | 32 | 60 |
| LR rear quarter | 1 | 0 | 1 | 858 | 1712 |
| LR rolled arch lip | 1 | 0 | 1 | 396 | 788 |
| LR wheel arch liner | 5 | 0 | 1 | 200 | 396 |
| R door | 1 | 0 | 1 | 858 | 1712 |
| R door glass | 2 | 0 | 1 | 306 | 608 |
| R quarter glass | 2 | 0 | 1 | 306 | 608 |
| R rocker | 1 | 0 | 1 | 330 | 656 |
| RF front fender | 1 | 0 | 1 | 858 | 1712 |
| RF rolled arch lip | 1 | 0 | 1 | 396 | 788 |
| RF wheel arch liner | 5 | 0 | 1 | 200 | 396 |
| RR rear quarter | 1 | 0 | 1 | 858 | 1712 |
| RR rolled arch lip | 1 | 0 | 1 | 396 | 788 |
| RR wheel arch liner | 5 | 0 | 1 | 200 | 396 |
| carbon roof | 4 | 0 | 1 | 850 | 1696 |
| dash | 22 | 0 | 1 | 96 | 188 |
| exhaust dark bore | 16 | 0 | 4 | 1064 | 2112 |
| exhaust tip | 6 | 0 | 4 | 256 | 496 |
| fender gill | 16 | 0 | 2 | 192 | 376 |
| fixed floor | 3 | 0 | 1 | 48 | 28 |
| flush door handle | 6 | 0 | 2 | 532 | 1056 |
| front plate | 28 | 0 | 1 | 4 | 2 |
| headlamp dark cavity | 14 | 0 | 2 | 10 | 6 |
| hood | 1 | 0 | 1 | 1650 | 3296 |
| hood extractor | 16 | 0 | 2 | 192 | 312 |
| hood vent fins | 3 | 0 | 6 | 144 | 264 |
| kidney cavity | 16 | 0 | 2 | 532 | 1056 |
| kidney slat | 3 | 0 | 22 | 528 | 968 |
| kidney surround | 6 | 0 | 2 | 1128 | 2248 |
| mirror glass | 6 | 0 | 2 | 532 | 1056 |
| mirror housing | 1 | 0 | 2 | 532 | 1056 |
| mirror stalk | 3 | 0 | 4 | 96 | 176 |
| rear diffuser | 19 | 0 | 1 | 104 | 188 |
| rear plate | 28 | 0 | 1 | 4 | 2 |
| rear seat | 22 | 0 | 2 | 192 | 376 |
| roof edge | 3 | 0 | 2 | 792 | 1576 |
| seat cushion | 22 | 0 | 2 | 192 | 312 |
| seatback | 22 | 0 | 2 | 192 | 312 |
| steering column | 3 | 0 | 1 | 32 | 60 |
| steering hub | 3 | 0 | 1 | 40 | 76 |
| steering rim | 22 | 0 | 1 | 588 | 1172 |
| steering spoke | 6 | 0 | 3 | 72 | 132 |
| tail illuminated bar | 9 | 0 | 4 | 144 | 272 |
| tail lens | 9 | 0 | 2 | 14 | 10 |
| trunk lip | 1 | 0 | 1 | 372 | 740 |
| RF alloy barrel | 7 | 1 | 1 | 576 | 960 |
| RF forged split spoke | 7 | 1 | 10 | 240 | 440 |
| RF hub | 7 | 1 | 1 | 266 | 528 |
| RF lug bolt | 6 | 1 | 5 | 1330 | 2640 |
| RF tread groove | 5 | 1 | 72 | 2160 | 4032 |
| RF tyre carcass G1 | 10 | 1 | 1 | 960 | 1728 |
| RF ventilated brake rotor | 6 | 1 | 1 | 480 | 768 |
| LF alloy barrel | 7 | 2 | 1 | 576 | 960 |
| LF forged split spoke | 7 | 2 | 10 | 240 | 440 |
| LF hub | 7 | 2 | 1 | 266 | 528 |
| LF lug bolt | 6 | 2 | 5 | 1330 | 2640 |
| LF tread groove | 5 | 2 | 72 | 2160 | 4032 |
| LF tyre carcass G2 | 10 | 2 | 1 | 960 | 1728 |
| LF ventilated brake rotor | 6 | 2 | 1 | 480 | 768 |
| RR alloy barrel | 7 | 3 | 1 | 576 | 960 |
| RR forged split spoke | 7 | 3 | 10 | 240 | 440 |
| RR hub | 7 | 3 | 1 | 266 | 528 |
| RR lug bolt | 6 | 3 | 5 | 1330 | 2640 |
| RR tread groove | 5 | 3 | 72 | 2160 | 4032 |
| RR tyre carcass G3 | 10 | 3 | 1 | 960 | 1728 |
| RR ventilated brake rotor | 6 | 3 | 1 | 480 | 768 |
| LR alloy barrel | 7 | 4 | 1 | 576 | 960 |
| LR forged split spoke | 7 | 4 | 10 | 240 | 440 |
| LR hub | 7 | 4 | 1 | 266 | 528 |
| LR lug bolt | 6 | 4 | 5 | 1330 | 2640 |
| LR tread groove | 5 | 4 | 72 | 2160 | 4032 |
| LR tyre carcass G4 | 10 | 4 | 1 | 960 | 1728 |
| LR ventilated brake rotor | 6 | 4 | 1 | 480 | 768 |
| RF brake caliper | 3 | 5 | 1 | 412 | 256 |
| RF caliper carrier | 11 | 5 | 1 | 84 | 52 |
| LF brake caliper | 3 | 6 | 1 | 412 | 256 |
| LF caliper carrier | 11 | 6 | 1 | 84 | 52 |
| RR brake caliper | 3 | 7 | 1 | 412 | 256 |
| RR caliper carrier | 11 | 7 | 1 | 84 | 52 |
| LR brake caliper | 3 | 8 | 1 | 412 | 256 |
| LR caliper carrier | 11 | 8 | 1 | 84 | 52 |

## 7. 重跑方式

```bash
cd /workspace/tianshi/bmw-e92/candidates/bmw-e92-m3/m1-cosmetic
bash run_m1.sh --render
```

## 8. 尚未驗收項目（全數留待 Dot 負責）

- 輪胎對車身動態轉向與行程掃掠（原第 3 項）。
- 旋轉件對固定件（卡鉗、內襯、底板、內裝）機械間隙掃掠（原第 4 項）。
- 碰撞外殼與共用物理／懸吊行程／緩衝塊驗證（原報告之暫定工程候選值待 Dot 獨立驗證）。
- 隔離版遊戲車庫實機載入、車牌實際貼圖渲染、卡鉗於遊戲內不隨車漆變色／不自轉截圖（原第 6 項）。
- LOD 效能測試與共用打包檔（`packages.js`、`index.html`、`Start-*.bin`、`Mesh-*.bin`）整合發布。
- 前後羊角、避震器、控制臂尚未建置（詳見 `../arch-report/REAR_COLLISIONS_AND_SUSPENSION.md`）。
