# BMW i8 Coupé (2014) v5 車殼拓樸焊合與封閉座艙重建 — 交接

- 分支：`candidate/bmw-i8-grok`；公開目錄：`candidates/bmw-i8-coupe/v5/`（0 個 `.blend` 或 `.glb`）。v4 保留不動。
- 私人原檔目錄：`/workspace/tianshi/private-handoff/bmw-i8-coupe/v5/`（含 `.blend`、三級 PBR GLB、`SHA256SUMS`、`README.md`，以及僅供對照、未 commit 的 `ref/` 與 `ref_compare/`）。
- 授權狀態：私人原檔，未確認公開授權。
- 車隊 ID：待分配。
- 座標系：引擎慣例 +X 駕駛左、−Y 前方、+Z 上；方向盤維持在 +X（LHD）。
- 原廠尺寸：4.689 × 1.942 × 1.293 m（含後照鏡寬 2.080 m），軸距 2.800 m。
- 來源：`/workspace/tianshi/private-handoff/bmw-i8-coupe/v1-source/BMW-i8-original-v1-editable.glb`。

## 1. 比例底圖來源（存於 `private-handoff/bmw-i8-coupe/v5/ref/`，未 commit）

BMW PressClub（`press.bmwgroup.com`）舊版 2013–2014 BMW i8 單張照片網址（例如 `P90130610`、`P90130611`）經實測皆已 301 轉址至 `https://newsroom.bmwgroup.com/global/` 首頁，無法直接抓取原圖。因此改採 Wikimedia Commons 上最接近正側、正前、正後視角的高解析 BMW i8 Coupé 實車照片，並輔以 2014 BMW i8 側面正投影藍圖作軸距與外輪廓校準。實拍照片含鏡頭透視誤差（中距／廣角造成前後保桿邊緣略收縮、輪胎與車頂透視高度略有偏移），僅作比例與造型對照。完整清單見 `/workspace/tianshi/private-handoff/bmw-i8-coupe/v5/ref/SOURCES.md`：

- 正側：`https://commons.wikimedia.org/wiki/File:BMW_i8_Side-view.JPG`（輔以正投影藍圖 `https://getoutlines.com/blueprints/23027/2014-bmw-i8-coupe-blueprints`）
- 正前：`https://commons.wikimedia.org/wiki/File:BMW_i8_Coup%C3%A9_front_view_(April_6,_2025).jpg`
- 正後：`https://commons.wikimedia.org/wiki/File:2015-11-05_BMW_i8_hinten.JPG`

## 2. 檔案與 SHA256

### 公開分支（`candidates/bmw-i8-coupe/v5/`）

| 檔案 | SHA256 |
|---|---|
| out/BMW-i8-v5-near.bin | 0957bdc1c79ee56eb29271e3362123613da3a06f94bfcebc4d4940ba0738226d |
| out/BMW-i8-v5-mid.bin | 162681a83b1c9e0d84d6d90e3b862f96c3cfb1878143dc99f92894a5edd13c89 |
| out/BMW-i8-v5-far.bin | b8ea6994096e5bfc0113563a7fbc3da0cc15f9b8d83290948ceb41b766ef4c86 |
| accept_v5.sh | bd61a4528def22173b8393f4135a611f3841e06a5d987147e621ef374d31297a |
| tools/build_v5.py | 0044d1421cd0e60c580bb97421d5c458c0e0a078381f0f4a9070dc212c5e2c42 |
| tools/v5_panels.py | 482548c1070ba79d0b619cdc08d09b3300e03665261fb1338aaef833bf742472 |
| tools/export_bin.py | e3157510953561c5ac4f1569e61696b9bcdb547e6e3c12ab2599c3c5200fc08c |
| tools/check_v5.py | c5907927f1a5f8823c6e46774b0313991837e202cb08a2ede86900fb688afdf9 |
| tools/make_blend_v5.py | 955d08a04602f0b26c7b36d337a7c3d35f9a431b79c51b420c747c6402c31de2 |
| data/binary-qa.json | 32a360a02be70b1166aadac033d7d29606c06260f03ef5910c0f2abf55be2eb5 |
| data/check_v5.json | c74269215ebb3da89922b4e5b8bff9419deaeaa17a52a88668caf69582cd770f |
| data/lod-stats.csv | 5c71b515af5ab3500179892d6342f7f23551f7668ee536f265eead03450600de |

### 私人交接（`/workspace/tianshi/private-handoff/bmw-i8-coupe/v5/`）

| 檔案 | SHA256 |
|---|---|
| BMW-i8-v5-near.glb | b8b4efa499cc158e25fde562e833c677dac38ffb54bdbc6387a63dccac243532 |
| BMW-i8-v5-mid.glb | 5183f129096b5b8f46a2d852e93116d1979a520d8bcd7134fabb947b118303a8 |
| BMW-i8-v5-far.glb | f69564074cec9228fba67aa8cc9e96e47b98ca3059373a54123ebc2a786456cb |
| BMW-i8-v5.blend | fec415308f390b6d64f56afc3cba3d2b44a3d1de8cc51ce278dd151c57f09918 |

### 對照圖（左 v4、右 v5，同鏡頭同光源）

- `candidates/bmw-i8-coupe/v5/images/v5_compare_34_front.png`
- `candidates/bmw-i8-coupe/v5/images/v5_compare_side.png`
- `candidates/bmw-i8-coupe/v5/images/v5_compare_34_rear.png`
- `candidates/bmw-i8-coupe/v5/images/v5_compare_front.png`
- `candidates/bmw-i8-coupe/v5/images/v5_compare_rear.png`
- `candidates/bmw-i8-coupe/v5/images/v5_compare_far_34_rear.png`

三格並排對照（`v4｜v5｜官方／實車底圖`，未 commit）：
- `/workspace/tianshi/private-handoff/bmw-i8-coupe/v5/ref_compare/v5_compare_side_with_ref.png`
- `/workspace/tianshi/private-handoff/bmw-i8-coupe/v5/ref_compare/v5_compare_front_with_ref.png`
- `/workspace/tianshi/private-handoff/bmw-i8-coupe/v5/ref_compare/v5_compare_rear_with_ref.png`

## 3. v5 重建內容

1. **車身外殼重新拓撲焊合（`A_BODY_WELDED_SHELL`）**：在前後輪拱外側（`y = ±1.86`，完整鎖定前後外輪拱線與 v3 的 0.970 m 後葉子板半寬）截斷舊重疊 `A_SIDE` 與 `FRONT/REAR fascia`，沿實測斷面放樣連續前鼻與後尾封閉曲面並以 `bmesh.ops.remove_doubles` 焊成單一外殼，徹底消除 v4 正前與正後的垂直銀色接縫；柔化前葉子板上緣轉折；在側面淚滴凹面（`y ∈ [-0.74, +0.76]`）細分加密度並平滑法線。
2. **浮動式 C 柱翼片尾端弧度包覆**：翼片由新座艙車頂側樑連續延伸，尾端加入內收弧度與扭轉，包覆銜接至 U 型紅色尾燈上緣。
3. **封閉座艙、車頂、側窗與階梯式黑玻璃後引擎蓋百葉**：移除原版 `H_CABIN`，以既有材質重建封閉碳纖車頂（`V5_CABIN_ROOF_CARBON`，role 3）、車身色 A 柱與車頂側樑（`V5_CABIN_A_PILLAR_RAIL -1/1`，role 1）、曲面擋風玻璃（`V5_CABIN_WINDSHIELD`，role 2）、含 Hofmeister 折角之側窗與 B 柱飾條（`V5_CABIN_SIDE_GLASS`、`V5_CABIN_WINDOW_TRIM`、`V5_CABIN_B_PILLAR`）、後窗玻璃（`V5_CABIN_REAR_GLASS`）及 6 層階梯式黑玻璃後引擎蓋百葉（`V5_REAR_LOUVER_0..5`，far 為 4 層）。

## 4. 最低限度檢查結果

| 項目 | 結果 |
|---|---|
| 檔案能開、能匯出 | 通過。三級 GLB（private-handoff）皆可讀；`BMW-i8-v5.blend` 可開（27 mesh）並成功匯出 GLB |
| 可重跑（`accept_v5.sh`） | 通過。重建之 3 個 GLB（比對 private-handoff）與 3 個 `.bin`（比對 `v5/out/`）6/6 SHA256 逐位元一致 |
| 第 2 項格式 | 通過。三級皆 `uint16`（near 38,060 / mid 32,158 / far 22,056 頂點）；header 1.4 / 1.4 / 0.351125；groups 0..8；車牌 role 28 為 8 頂點 / 4 面；零法線、退化面、壞索引皆為 0；外框 4.689 × 2.080 × 1.293 m |
| role 12 規則 | 通過。僅出現在 g5–g8 四個卡鉗，旋轉件上為 0 |
| 外輪拱、後葉子板與方向盤 | 通過。前後外輪拱與後葉子板 0.970 m 維持原樣；方向盤維持 +X |
| PBR 材質 | 通過。near/mid 14/14、far 12/12 保留 `pbrMetallicRoughness`，無新增全域材質 |
| 第 8 項範圍與原檔隔離 | 通過。只推 `candidate/bmw-i8-grok`，不動 main/gh-pages/共用打包檔/共用物理；公開分支 0 個 `.blend` 或 `.glb` |

## 5. 仍不像原廠的地方

- 前保桿大燈上方（`FRONT fascia continuous` 與 `FRONT fascia cap` 交界處）在正前視角仍有一條較深的橫向折線陰影，鼻頭上緣曲面過渡不如真車柔順。
- 前／後保桿下緣在 3/4 視角看得出下巴底邊與底盤之間仍有輕微階差，尚未完全做成一體式下擾流唇。
- 側面中段車門腰線與淚滴凹面的折線仍受原版 `A_SIDE` 輪拱間拓樸限制，側面輪廓在前後輪拱旁仍有原檔留下的垂直陰影線。
- 新建的 A 柱側樑在正前與正後視角看來稍微立體凸出，與前擋風玻璃的平順埋入感仍有進步空間。
- 側窗後下角與座艙下緣的密封線在正側視角略高於原版門腰線，座艙比例偏輕快。

## 6. 未完成項目（交給 Dot）

- ACCEPTANCE 第 3–6 項：四輪全轉向與懸吊行程掃掠、機械件干涉、輪拱間隙實測、隔離車庫實機截圖與 LOD 效能。
- 新焊合前／後外殼與底盤／輪胎的穿插驗證。
- 碰撞殼重建（v2 碰撞殼僅供參考）。
- 共用打包檔整合與正式發布。
