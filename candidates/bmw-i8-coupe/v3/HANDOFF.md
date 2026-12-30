# BMW i8 Coupé (2014) v3 外觀修正 — 交接

- 分支：`candidate/bmw-i8-grok`；目錄：`candidates/bmw-i8-coupe/v3/`。v2 保留不動。
- 車隊 ID：待分配。
- 範圍：只做外觀。穿模、輪組掃掠、碰撞、LOD 效能與正式發布交給 Dot，本版沒有跑這些。
- 座標系：引擎慣例 +X 駕駛左、−Y 前方、+Z 上。
- 來源：`/workspace/tianshi/private-handoff/bmw-i8-coupe/v1-source/BMW-i8-original-v1-editable.glb`（私人原檔，公開授權未確認）。依 ACCEPTANCE.md「私人原檔的交接」規則，.blend 與 GLB 皆存放在 `/workspace/tianshi/private-handoff/bmw-i8-coupe/`，不放公開 repo。

## 1. 檔案與 SHA256

| 檔案 | SHA256 |
|---|---|
| /workspace/tianshi/private-handoff/bmw-i8-coupe/v3/BMW-i8-v3-near.glb | d63ba6cb788c78fe5a7df90d0d8508f46e37b6f4bdeb2e7633964908d780a451 |
| /workspace/tianshi/private-handoff/bmw-i8-coupe/v3/BMW-i8-v3-mid.glb | 3e521cbe11ded3c138cfc73e4c2d5e185a7b949337d317868ce295965f55b5b3 |
| /workspace/tianshi/private-handoff/bmw-i8-coupe/v3/BMW-i8-v3-far.glb | f9691ecf7d100269d3ec74e63e11001f6b431b26f97e5fe782ad58159d16328c |
| out/BMW-i8-v3-near.bin | 934dcbeaa089f6162ae9d9a90c7fef7250db365415a8f9c31301b20aab6cbf86 |
| out/BMW-i8-v3-mid.bin | 19827eab5d8e47750dcd1b44c9c1ceaf2b6d852aa24f6f1668406dce68c60c86 |
| out/BMW-i8-v3-far.bin | 63a2bed24a0e6a6e5d0f7c95d70f9228f987e989793abb49a9d54935191636d2 |
| /workspace/tianshi/private-handoff/bmw-i8-coupe/v3/BMW-i8-v3.blend | 1281f8eddc8f81521be3e6497fa83d94c4e5be6da3377571755455894414b2ab |
| out/near/parts.json | 5d83c5189e112064c531d29765a70416f7697aba291d22604cd27c4a0d7824ba |
| out/mid/parts.json | 252fdf2a8204d967ddee9a0c448f723fb6ee529675c9708f8cf9cea6b1b96fe6 |
| out/far/parts.json | eb274cd5cc391847f543bb97332030a504fae29e2e5db118100e9e79f83d9d65 |
| accept_v3.sh | aed4ef45adfccb2bc9086c190943019f3fb3db005d81f0d4be382176930d97d6 |
| tools/build_v3.py | 0e3ba58f98534926e0e89327cae07932abdf2376a820b22b58a3445d6d29ff1b |
| tools/export_bin.py | 2c5326869413cf7a9ee1a1317e23e5911f83cb82da6dde2975af09c31ce90ee4 |
| tools/check_v3.py | 1f7d36f52acfafb74737a1a9c5642a4efed318537e9c74506373d0f80a0deec6 |
| tools/make_blend_v3.py | 0cbdd3341f9a7f0e561aa4c9c3514fec6edf19f7d0581869761649835fd25900 |
| tools/render_compare_v3.py | ad0fbda73c6273944c9f83cf6fd341d29e66cbd72fc5c5df0d9e0bfb39e56f0c |

對照圖（左 v2、右 v3，同鏡頭同光源，Workbench studio）：

- images/v3_compare_34_front.png
- images/v3_compare_side.png
- images/v3_compare_rear.png
- images/v3_compare_far_34_rear.png
- images/v3_compare_far_side.png

重跑：`candidates/bmw-i8-coupe/v3/accept_v3.sh`。從來源重建三個 LOD 的 GLB 與 .bin，和交付檔逐位元比對 SHA256，再跑最低限度檢查。

## 2. 零件名稱

GLB 物件是依父層與材質打包的（near/mid 為 `BATCH_*`，far 為 `LOD2_*`）。分件名稱在 `out/<lod>/parts.json`。

- 後葉子板：`A_SIDE shoulder and fixed rocker -1`、`A_SIDE shoulder and fixed rocker 1`
- 側裙黑色簾：`i8 black side air curtain -1/1`、`Air curtain blue lower lip -1/1`
- 前保桿：`FRONT fascia continuous`、`FRONT bonnet-to-fascia lip`、`Front bumper air curtain -1/1`
- C 柱翼片：`Flying buttress inner/outer/top/underside -1/1`（每側四片）
- 後照鏡：`Mirror housing -1/1`、`Mirror glass -1/1`、`Mirror support -1/1`
- 車門：`BUTTERFLY DOOR independent closed outer surface -1/1`
- 卡鉗（role 12）：`M_Caliper_FR` g5、`M_Caliper_FL` g6、`M_Caliper_RR` g7、`M_Caliper_RL` g8
- 車牌（role 28）：`Front registration UV`、`Rear registration UV`，group 0

## 3. 改了哪些

三個 LOD 都套用同一組修正（`apply_v3`），PBR 材質沿用 v2。

1. 後葉子板：`A_SIDE` 側向曲面在後輪拱一帶（約 y 0.62–2.00 m）往外推，拱唇附近由約 0.938 m 推到約 0.970 m，接近原廠半寬 0.971 m。肩線本來就是 0.971 m，沒有動。輪拱口沒有開高，外觀拱線高度維持原樣。位移用平滑權重在前後與上下漸消，避免鼓包。為了不讓加寬的車身蓋住黑色側裙，輪拱前方、側裙頂端高度以下的車身少推一些；側裙後端上緣（y 0.90–1.12、z > 0.47）往外帶到車身外約 2 mm，側裙下緣不動。
2. 前保桿外角：前角外側（y < −2.02、|x| > 0.66、z < 0.72）往後收最多 85 mm、往內收最多 30 mm，權重平滑，讓方角變圓。
3. C 柱翼片：每側四片重新放樣，沿長度 29 個斷面、每個斷面 6 個取樣點，頂面加輕微拱起、底面加輕微內凹、外側加輕微鼓起，比 v2 的平面分面順。斷面數從 61 降到 29，是為了讓 near 的 .bin 維持 uint16。
4. 側裙交界鋸齒：把側裙一帶（−0.95 < y < 1.12、0.12 < z < 0.42）穿出黑色側裙的車身長邊切開，新頂點收到側裙後面。只有兩端都在 z < 0.40 的邊才切，避免車門後下角被切出鋸齒。三個 LOD 都做。
5. far 後照鏡：far 不再移除後照鏡，沿用 near 的鏡殼、鏡片、支架與材質。far 仍不放內裝與 `Door flush handle`。

## 4. 還不像原廠的地方

- 前保桿外角比 v2 圓一些，但改善幅度小，從三四分之三前視看仍偏方，和原廠的圓滑轉角還有差距。
- C 柱翼片比 v2 順，但整體仍是一片較單純的翼片，根部與尾端的原廠收邊、斷面變化不夠。
- 後葉子板拱唇已接近 0.971 m；輪拱前方為了保留側裙，低處外推較少，該處寬度仍接近 v2。
- mid/far 側裙後端上緣還有一個小缺口。
- 沒有和原廠照片做逐點輪廓比對。

## 5. 最低限度檢查

| 項目 | 結果 |
|---|---|
| 檔案能開、能匯出 | 三個 GLB 可讀；.blend 可開（28 個 mesh）並可匯出 GLB |
| 可重跑 | accept_v3.sh 重建的 6 個 GLB/.bin 與交付檔 SHA256 相同 |
| 第 2 項格式 | 三個 LOD 都是 uint16；header 1.4 / 1.4 / 0.351125；groups 0..8；車牌 role 28 為 8 頂點 / 4 面；零法線、退化面、壞索引都是 0；外框長寬高 4.689 × 2.080 × 1.293 m |
| role 12 | 只在 g5–g8 的四個卡鉗；旋轉件上的 role 12 為 0 |
| 第 8 項範圍 | 只新增 v3/，只推 candidate/bmw-i8-grok；v2、main、gh-pages、共用打包檔、共用物理都沒動 |
| PBR | near/mid 14/14、far 12/12 材質有 pbrMetallicRoughness |

沒做：第 3–6 項（輪胎掃掠、機械件干涉、輪拱間隙、實機車庫），依分工交給 Dot。

## 6. 交給 Dot 的項目

- 後葉子板外推後，後輪與車身、輪拱內側的間隙與轉向／行程掃掠。
- 側裙收到側裙後面的頂點，以及側裙後端外移，是否造成穿插。
- far 加上後照鏡後的效能與外框（far 含後照鏡寬度 2.080 m）。
- v3 沒有重新產生碰撞殼；v2 的 `BMW-i8-v2-collision.bin` 只作參考。
- 整合進共用打包檔與正式發布。
