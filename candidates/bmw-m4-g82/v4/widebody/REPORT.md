# BMW M4 G82 v4 寬體版（widebody） 交件報告

- 分支：`candidate/bmw-m4-grok`；對照基準：v3 `b5835de`。
- 寬體版以 2020 BMW M4 Competition Coupé RWD 8AT 為基底，carId 為 null。輪胎 305/30 ZR20（前）、325/30 ZR20（後）：工程選定值，無實際改裝件來源，待 GPT 指定。 左駕，兩踏板加休息踏板及換檔撥片。
- 來源：本專案參數化 Blender 腳本 `../tools/build_m4_v4.py`，無第三方外部 3D 網格。私人原檔，未確認公開授權。
- 私人 .blend／GLB：`/workspace/tianshi/private-handoff/bmw-m4-g82/v4/widebody/`，不提交至公開 repo。
- 零件清單：[parts-list.json](parts-list.json)（40 項）；輪組與座標：[rig-g82.json](rig-g82.json)。

## 修改內容
1. 後保桿與後葉子板：從後輪拱後方 y=2.00 m 開始，側板與後保桿共用一條平滑曲線，端點位置一致，並平滑跨接縫的法線。輪拱 `arch(y)` 與輪組 rig 不變。
2. 前氣簾：移除管狀描邊，在前側板開孔，嵌入封閉的內凹導風槽，含同色平齊外緣、約 43 mm 深的深色槽底及內部導風片。
3. 車尾 M4 銘牌：移至尾燈與車牌之間，使用 238×70 mm 黑色底板（role 3），白色凸字（既有 role 20）凸出 13 mm，附三道 M 斜條。

頭燈維持現況，等待 GPT 決定透明外罩。輪圈雙色 CNC 銑面本段未做。未新增全域材質；role 20 是 `coach.frag` 既有的不發光白色。

## 精簡驗收
| 項目 | 結果 |
|---|---|
| 檔案開啟／匯出 | 通過：.blend 可開啟並渲染；已匯出 GLB 並重新匯入（27 個網格物件，含車牌）。 |
| 1 可重跑 | 本版每款為節省 CPU 只建置一次；已匯出並記錄 SHA256。第二次重建逐位元比對未執行。 |
| 2 格式 | 通過。near 59,275 頂點／111,813 面；far 11,637 頂點／20,856 面，皆在 uint16 上限內。header ax=[1.537, 1.32, 0.3485]，與 rig 一致；groups 0–8；前後車牌 role 28 共 8 頂點／4 面。零法線、退化面、壞索引皆為 0。 |
| 包圍盒 | near 與 v3 的 X／Y／Z 尺寸差為 0／0／0 mm；v4 near 與 far 尺寸差為 X 0.2、Y 31.9、Z 0.4 mm。 |
| role 12 | 通過：role 12 只在固定卡鉗 group 5–8，near 68／68／47／47 頂點，far 各 8 頂點；旋轉輪組 group 1–4 為 0。 主車漆為 role 1。 |
| 3–6 | 改由 Dot 負責、未驗收。 |
| 7 外觀對照 | 同鏡頭、同光線，左 v3、右 v4；Cycles 3 samples，另做去噪。 |
| 8 範圍 | 通過：僅修改 `candidates/bmw-m4-g82/` 並推送至 `candidate/bmw-m4-grok`；未改舊版、main、gh-pages、共用物理或共用打包檔，未上線。 |

## SHA256
| 檔案 | SHA256 |
|---|---|
| near-g82.bin | `ae14eee63d3707aa381b12ad7ef8c02fa8356b054824168b35df0333515cbc49` |
| far-g82.bin | `1865b93bdaee48fd56e1f70f63e63ad205882fcfe7d0e17895db88518c37d7a6` |
| G82-v4.blend（私人） | `03f2895defb2b4206442687a25158287605321fcc9626fb43e7aef281a06c8f3` |
| G82-v4.glb（私人） | `add69c2380fd3514a1d85200824790bc4f8f6fff02ec14a41eeaa992aa19bf01` |

## 左右對照圖（左 v3、右 v4）
- [後 3/4](renders/compare_rear.png)
- [前氣簾特寫](renders/compare_air_curtain.png)
- [車尾 M4 銘牌特寫](renders/compare_badge.png)

## 重跑
從 repo 根目錄執行。為配合輕量限制，只檢查現有交件可加 `--skip-rebuild`；不加此參數會重建並比對 SHA256。
```bash
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 nice -n 19 bash candidates/bmw-m4-g82/v4/widebody/accept_widebody.sh --skip-rebuild
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 nice -n 19 /home/box/.local/bin/blender -b -t 2 --python-exit-code 1 --python candidates/bmw-m4-g82/v4/tools/build_m4_v4.py -- widebody
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 nice -n 19 /home/box/.local/bin/blender -b -t 2 --python-exit-code 1 --python candidates/bmw-m4-g82/v4/tools/render_m4_v4.py -- widebody
```
渲染腳本的 v3 來源為 repo 內既有的 `candidates/bmw-m4-g82/v3/widebody/G82-v3.blend`。

## 仍不像真車的地方
- 後保桿與葉子板仍是兩個獨立物件，邊界對齊後以共享法線修正光影；不是一整片焊接網格。寬體版前氣簾底部緊鄰既有的灰色橫向飾條，局部有交疊；寬體後角放大仍可見非常淡的反光過渡。
- 前氣簾是封閉的視覺凹槽，沒有通往輪拱的真實通風道；內壁偏暗，導風片辨識度不高。
- M4 銘牌為了遠看辨識而放大，黑底銘牌比原廠獨立鍍鉻字樣更大，且位置偏向車牌右上方，距離車牌較近。遠景遊戲網格可能簡化筆畫。
- 頭燈仍無透明外罩，等待 GPT 決定。
- 輪圈尚未做雙色 CNC 銑面，本段依指示暫不做。
