# BMW M4 G82 v5 原廠版（stock） 交件報告

- 分支：`candidate/bmw-m4-grok`；對照基準：v4 `73a7a2c`。
- 對應 2020 BMW M4 Competition Coupé RWD 8AT（遊戲 car id 15）。輪胎 275/35 ZR19（前）、285/30 ZR20（後）。
- 來源：本專案參數化 Blender 腳本 `../tools/build_m4_v5.py`，無第三方外部 3D 網格。私人原檔，未確認公開授權。
- 私人 .blend／GLB：`/workspace/tianshi/private-handoff/bmw-m4-g82/v5/stock/`。
- 零件清單：[parts-list.json](parts-list.json)（39 項）；輪組：[rig-g82.json](rig-g82.json)。

## 修改內容
1. 原廠版前氣簾原本沒有與此飾條交疊，保留原位置與外輪廓。
2. M4 銘牌改為直接貼在後行李箱蓋上的獨立金屬字，移除 v4 的 238×70 mm 黑底大銘牌。模型尺寸約 105×30 mm，凸出約 3.5 mm。中心 x=−370 mm、z=823 mm，位於從車尾看右側尾燈上方。距車牌外框約 213 mm（v4 兩者非常接近）。字樣使用既有 role 6，三道 M 斜條使用既有 role 6、7；role 6 是 `coach.frag` 中最接近鍍鉻的高亮金屬。
3. 前氣簾內壁分成較亮的金屬斜面、較暗的金屬面及深色底槽；導風片改成有棱線的斜面，以 role 6、7 與深色 role 3、4、16 形成明暗層次。仍保留實心內凹結構，沒有恢復管狀描邊。
4. **後保桿與葉子板不焊接，保留兩個物件。** 兩者共用已對齊的邊界曲線，並在接縫兩側平滑法線。v5 後 3/4 渲染中，反光連續越過交界，正常觀看看不到接縫。兩片網格的垂直分段不同，焊接需要額外重切邊界；保留分件則維持既有零件名稱與分組，方便 Dot 後續整合。輪拱線未改。

### 銘牌查證
- 尺寸：[BMW 正規零件經銷商 BMモーターパーツ的 G82 M4 Competition 車尾銘牌](https://item.rakuten.co.jp/bmp/10007951/)標示寬 10.5 cm、高 3.1 cm，字元可分離。這是經銷商資料，非 BMW 工程圖。
- 鍍鉻款：[BMW G82/G83 M4 原廠鍍鉻車尾銘牌 51148084164](https://paddleshifterz.com/oem-bmw-g82-g83-m4-chrome-trunk-badge-51148084164/)。
- 位置：實車照片顯示銘牌在後行李箱蓋右側、中央 BMW 圓標右邊，緊貼右側尾燈內端上方，明顯高於車牌。[2021 BMW M4 Competition](https://commons.wikimedia.org/wiki/File:2021_BMW_M4_Competition_G82_rear.jpg)、[黑色 G82 M4 車尾](https://commons.wikimedia.org/wiki/File:G82M4-Rear_Black.jpg)。水平位置依照片比例估算，未找到原廠定位座標。

頭燈外罩及輪圈 CNC 銑面未改，等待 GPT 回覆。未新增全域材質。

## 精簡驗收
| 項目 | 結果 |
|---|---|
| 檔案開啟／匯出 | 通過：.blend 可開啟並渲染；GLB 已匯出並重新匯入（26 個網格物件，含車牌）。 |
| 1 可重跑 | 為節省 CPU，本版每款只建置一次，已記錄 SHA256；未做第二次重建逐位元比對。 |
| 2 格式 | 通過。near 56,373 頂點／104,742 面；far 11,262 頂點／20,000 面，皆在 uint16 上限內。header ax=[1.537, 1.32, 0.338525]，與 rig 一致；groups 0–8；前後車牌 role 28 共 8 頂點／4 面。零法線、退化面、壞索引皆為 0。 |
| 包圍盒 | near 與 v4 的 X／Y／Z 尺寸差為 0.0／0.0／0.0 mm；v5 near 與 far 為 24.8／0.0／0.4 mm。 |
| role 12 | 通過：沿用原廠藍色卡鉗 role 11；near／far 無 role 12。 主車漆為 role 1。 |
| 3–6 | 改由 Dot 負責、未驗收。 |
| 7 外觀對照 | 同鏡頭、同光線，左 v4、右 v5；Cycles 3 samples，另做去噪。 |
| 8 範圍 | 通過：僅修改 `candidates/bmw-m4-g82/`，推送至 `candidate/bmw-m4-grok`；未改舊版、main、gh-pages、共用物理或共用打包檔，未上線。 |

## SHA256
| 檔案 | SHA256 |
|---|---|
| near-g82.bin | `4e454c9bef3b3be8718920d29c3fc2457c5db7d980d0a3868ad6beff17add6ca` |
| far-g82.bin | `e40c1afcc5aaeb5c322f8998dde066a8a3515b04df0a8626557f38fbc4e3d8a7` |
| G82-v5.blend（私人） | `fde0546ac960ee2f36d5345507788074f9d88ae55a524ade4c7009e3e370dbe0` |
| G82-v5.glb（私人） | `595fce5b2755a0058374c05c630e6771505f37085038259abb9a744453c18032` |

## 左右對照圖（左 v4、右 v5）
- [後 3/4](renders/compare_rear.png)
- [銘牌特寫](renders/compare_badge.png)
- [前氣簾特寫](renders/compare_air_curtain.png)

## 重跑
```bash
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 nice -n 19 bash candidates/bmw-m4-g82/v5/stock/accept_stock.sh --skip-rebuild
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 nice -n 19 /home/box/.local/bin/blender -b -t 2 --python-exit-code 1 --python candidates/bmw-m4-g82/v5/tools/build_m4_v5.py -- stock
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 nice -n 19 /home/box/.local/bin/blender -b -t 2 --python-exit-code 1 --python candidates/bmw-m4-g82/v5/tools/render_m4_v5.py -- stock
```
不加 `--skip-rebuild` 執行驗收腳本會額外重建並比對 SHA256。

## 仍不像真車的地方
- 銘牌筆畫仍是簡化幾何，沒有真車 Competition 字樣下方的小字；M 斜條全為金屬色，沒有原廠三色漆。Blender 中的 role 6 比遊戲內的亮鉻色偏灰。
- 本模型尾燈相對位置較高，因此銘牌略高於中央 BMW 圓標中心；真車銘牌略低於圓標中心。
- 前氣簾仍是封閉的視覺凹槽，沒有通往輪拱的真實通道；內壁不同材質的分界略為明顯，真車通常以深色塑料為主。
- 原廠版後保桿與下擴散器的材質分界仍有細小鋸齒。
- 頭燈外罩、輪圈雙色 CNC 銑面等待 GPT 回覆。
