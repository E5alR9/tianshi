# BMW M8 Competition Coupé (F92) 第二階段外觀精修交件報告

- **車型**：BMW M8 Competition Coupé (F92, 2019 前期款)
- **分支**：`candidate/bmw-m8-grok`（diff 僅限 `candidates/bmw-m8-f92/`）
- **階段與分工**：依 `ACCEPTANCE.md`（14:14 分工調整），本階段僅負責**外觀美觀建模**（車身比例與面型、燈具、玻璃、內裝左駕鏡像、輪拱恢復 18 mm、U 型藍色卡鉗外觀、PBR 材質分離、藍圖對位與前後對照圖）。穿模掃掠、輪組轉向/懸吊掃掠、碰撞壓測與進階 LOD 效能測試交由 Dot 執行。
- **日期**：2026-12-30 (UTC+8)

---

## 1. 主要改動摘要

1. **車身比例與面型（對齊 2019 F92 四視藍圖）**
   - 延續既有程式網格架構（修改自 `source/extracted/build.py`，未從零 Sub-D 重鋪），保留 header `[1.4835, 1.3435, 0.352]`、輪心、軸距 `2,827 mm`、輪胎外徑（前 `R=0.35025 m` / 後 `R=0.35375 m`）與車高上限 `1.362 m`。
   - 壓低前鼻鯊魚嘴輪廓（降低原本過高過鈍的前端）、收順 fastback 屋頂線與雙氣泡碳纖車頂（`role 4`）、補上 M8 雙橋式空氣力學後視鏡、M8 前葉子板側鰓、亮黑側裙、後鴨尾與碳纖尾翼、內凹後牌照框與四出 100 mm 黑鉻排氣尾管。
2. **燈具與玻璃**
   - 前燈改為窄長後掠 BMW Laserlight 光學玻璃罩（`role 15`）配雙 U 型日間行車燈（`role 8`）與雙條式六角黑化 M8 雙腎水箱罩；尾燈為 3D L 型雙層紅光 LED 條（`role 9`）含側包尾燈與倒車燈（`role 26`）。
   - 前後車牌（`Registration`，`role 28`）皆保留完整，固定 **8 頂點 / 4 三角面**，前牌法線 `y=-1`（置於雙腎下方保桿橫樑）、後牌法線 `y=+1`。
3. **左駕轉換（LHD）**
   - 將內裝物件（`Sports seats / dashboard / display / console`）整組對 `X=0` 鏡像（中控螢幕同步鏡像，方向盤中心由 `x=-0.370` 移至 `x=+0.370`），並反轉面繞序、重算向外法線。
   - 依規則不補踏板、儀表板、羊角、避震器或控制臂。
4. **輪拱（恢復 18 mm 版本）**
   - 前輪拱頂緣由原本抬高版 `0.461 m` 恢復降低 18 mm 至 `ARCH_RZ_F = 0.443 m`，後輪拱維持 `ARCH_RZ_R = 0.442 m`，維持貼近真車的輪拱弧線，不抬高輪拱線。
5. **藍色卡鉗外觀（U 型跨碟）**
   - 四輪卡鉗改為包覆 395 mm（前）/ 380 mm（後）通風碟的 U 型跨碟結構，保留藍色 `role 11`，維持 `group 5–8` 並掛在 `Steer knuckle` 之下。
6. **GLB 真實 PBR 材質分離**
   - 碳纖車頂（`Carbon roof`）：`metallic = 0.08`、`roughness = 0.24`、`coat = 0.85`（非金屬樹脂碳纖）。
   - 雙色鍛造輪圈亮面（`Diamond cut bicolour rim`）：`metallic = 0.90`、`roughness = 0.17`；複合煞車碟（`Machined compound rotor`）：`metallic = 0.85`、`roughness = 0.30`。碳纖與金屬完全分離。

---

## 2. 匯出設定（Export Settings）

- **絕不做頂點叢集量化（vertex-clustering grid quantization）或粗閾值頂點合併**（避免細窄幾何如燈條、格柵、車縫破碎）。
- **唯一合併規則**：僅在打包 `int16` 座標（解析度 `0.1 mm`）前，以完全一致的 `(pos_0.1mm, normal_i8, role, group)` 鍵值做精確去重（最大半步差 **`0.05 mm < 0.1 mm`**）。
- **LOD 簡化方式**：`near`（`ratio = 0.8641`）與 `far`（`ratio = 0.2682`）採用 Blender 拓撲保留型 `DECIMATE (COLLAPSE)`（`use_collapse_triangulate = True`），`Registration` 車牌物件完全免簡化（確保 8 頂點 / 4 三角面），卡鉗最低保護比例 `0.35`；簡化後針對 `Tyre *` 物件（`role 10`）執行徑向鉗制（`r <= nominal_r`），確保 `near`/`far` 輪胎外徑與 header 輪徑誤差 `<= 0.05 mm`、接地 `z_min = 0.0000`。
- **GLB 匯出**：`bpy.ops.export_scene.gltf(export_format='GLB', export_yup=True, export_apply=True, export_extras=True, export_materials='EXPORT', export_animations=False)`。

---

## 3. 藍圖出處與私密交接區

- **參考藍圖**：2019 BMW M8 Competition Coupé (F92) 原廠規格四視向量藍圖（標註 `4867 × 1907 × 1362 mm`、軸距 `2827 mm`、前/後懸 `950 / 1090 mm`、輪距 `1627 / 1632 mm`、含後視鏡寬 `2137 mm`）。
- **來源網址**：`https://www.the-blueprints.com/modules/vectordrawings/preview-wm/bmw_m8_competition_coupe_f92_2019.jpg`
- **對位基準**：以地面線 `z = 0` 與軸距 `2,827 mm`（`YF = -1.4835, YR = +1.3435`）為基準進行四視正交疊圖。
- **檔案位置（皆在 git 外部的 `private-handoff`，未進 repo）**：
  - 藍圖原檔：`/workspace/tianshi/private-handoff/bmw-m8-f92/blueprints/bmw_m8_f92_2019_blueprint.jpg`
  - 四視藍圖疊圖：`/workspace/tianshi/private-handoff/bmw-m8-f92/stage2/reference/overlay_stage2_4view.png`
  - 完整資產備份與校驗：`/workspace/tianshi/private-handoff/bmw-m8-f92/stage2/`（含 `.blend`、`.glb`、`SHA256SUMS`、`README.md`）
- **Repo 內對位圖（無第三方版權像素）**：`candidates/bmw-m8-f92/stage2/renders/ortho_dimensions_4view.png`

---

## 4. 最低限度檢查結果（可重跑腳本：`candidates/bmw-m8-f92/stage2/accept_m8_stage2.sh`）

### 4.1 LOD 格式與第 2 項檢查

| LOD | 頂點數 | 唯一頂點 | 三角面數 | 索引格式 | 車牌 (v/t) | role 12 | 零法線/退化/壞索引/混組 | Header 與來源一致 |
|---|---:|---:|---:|:---:|:---:|---:|:---:|:---:|
| cinema | 67,123 | 67,123 | 118,836 | uint32 | 8 / 4 | 0 | 0 / 0 / 0 / 0 | PASS |
| near | 58,623 | 58,623 | 103,859 | uint16 | 8 / 4 | 0 | 0 / 0 / 0 / 0 | PASS |
| far | 20,013 | 20,013 | 32,157 | uint16 | 8 / 4 | 0 | 0 / 0 / 0 / 0 | PASS |

### 4.2 專項檢查彙總

| 檢查項目 | 結果 | 數據說明 |
|---|---|---|
| 檔案開啟與匯出（.blend / .glb） | **PASS** | `.blend` 1.4 MB、`.glb` 2.3 MB（19 材質、36 節點） |
| PBR 碳纖與金屬分離 | **PASS** | `Carbon roof` metallic=0.05000000074505806；`Rim`=0.8799999952316284、`Rotor`=0.8500000238418579 |
| role 12 規則 | **PASS** | 來源與第二階段皆為 `0`（未新增 role 12，未新增全域材質）；卡鉗維持藍色 `role 11`（groups 5–8） |
| 左駕鏡像（LHD） | **PASS** | 方向盤位於 `+X`（`+X` 區域 568 頂點 vs `-X` 0 頂點），繞序已反轉 |
| 輪胎外徑 = header 輪徑 | **PASS** | `cinema`/`near`/`far` 四輪誤差皆 `<= 0.05 mm`（前 `0.35030 m` vs `0.35025 m`；後 `0.35380 m` vs `0.35375 m`） |
| 玻璃與內裝封板最小距離 | **PASS** | 最小歐氏距離 **128.86 mm**（`role 2` 玻璃與內裝物件無重疊、無共面、無 z-fighting） |
| 第 7 項前後對照圖（同鏡頭同燈光） | **PASS** | `candidates/bmw-m8-f92/stage2/renders/compare_before_after_4view.png`（Cycles CPU 850×540，同 `source/extracted/render.py` 鏡頭與四燈設定） |
| 第 8 項範圍檢查 | **PASS** | 分支 `candidate/bmw-m8-grok`，diff 僅在 `candidates/bmw-m8-f92/`，未動 `main` / `gh-pages` / 共用檔 |

---

## 5. 零件名稱表摘要（完整 JSON 見 `parts.json`，共 23 件網格）

| 零件名稱 | Group | Parent | Roles | 三角面數 (Cinema) |
|---|---:|---|---|---:|
| Carbon double-bubble roof / fastback glass / black mirrors | 0 | BMW M8 Competition F92 stage2 | 1, 2, 3, 4, 15 | 11104 |
| Nonspinning caliper FL | 5 | Steer knuckle FL | 11 | 276 |
| Bicolour star-spoke rim FL | 1 | Spin FL | 3, 6, 7 | 2968 |
| Compound ventilated rotor FL | 1 | Spin FL | 6 | 512 |
| Tyre FL | 1 | Spin FL | 10 | 2592 |
| Nonspinning caliper FR | 6 | Steer knuckle FR | 11 | 276 |
| Bicolour star-spoke rim FR | 2 | Spin FR | 3, 6, 7 | 2968 |
| Compound ventilated rotor FR | 2 | Spin FR | 6 | 512 |
| Tyre FR | 2 | Spin FR | 10 | 2592 |
| Nonspinning caliper RL | 7 | Steer knuckle RL | 11 | 276 |
| Bicolour star-spoke rim RL | 3 | Spin RL | 3, 6, 7 | 2968 |
| Compound ventilated rotor RL | 3 | Spin RL | 6 | 512 |
| Tyre RL | 3 | Spin RL | 10 | 2592 |
| Nonspinning caliper RR | 8 | Steer knuckle RR | 11 | 276 |
| Bicolour star-spoke rim RR | 4 | Spin RR | 3, 6, 7 | 2968 |
| Compound ventilated rotor RR | 4 | Spin RR | 6 | 512 |
| Tyre RR | 4 | Spin RR | 10 | 2592 |
| Rear fascia / dark L taillamps / quad black-chrome exhausts | 0 | BMW M8 Competition F92 stage2 | 1, 3, 9, 14, 16, 19, 26, 27 | 15552 |
| Registration | 0 | BMW M8 Competition F92 stage2 | 28 | 4 |
| Rounded front apron / dual black kidneys / narrow adaptive LEDs | 0 | BMW M8 Competition F92 stage2 | 1, 3, 8, 13, 14, 15, 16 | 18540 |
| Sculpted fenders / long bonnet / doors / rear haunches | 0 | BMW M8 Competition F92 stage2 | 1, 3, 16 | 41544 |
| Sports seats / dashboard / display / console | 0 | BMW M8 Competition F92 stage2 | 3, 15, 22 | 6660 |
| Undertray with steered-wheel cutouts | 0 | BMW M8 Competition F92 stage2 | 19 | 1920 |

---

## 6. 誠實列出：目前仍不像真車的地方

從四視藍圖疊圖（`overlay_stage2_4view.png`）與前後對照圖（`compare_before_after_4view.png`）直接比對，以下部位與真車仍有肉眼可見落差：

1. **前燈高度與前葉子板外肩**：前燈（`z ≈ 0.56–0.68 m`）比真車 F92 略低約 35–40 mm，且前保桿外角肩線偏方、未像真車那樣柔和向內收尖；前保桿下巴前伸銳利度略遜真車。
2. **尾燈高度與車尾立體雕塑感**：尾燈位置（`z ≈ 0.77–0.85 m`）比真車略低約 50–60 mm，外框偏矩形；後保桿轉角與後葉子板銜接仍偏平直，缺少真車寬體後輪拱向車尾內收的 S 型光影轉折。
3. **細部標誌與進氣蜂巢**：尚未建立前後 BMW 廠徽（roundel）、尾箱 M8 Competition 銘牌、前保桿下進氣蜂巢格網、雨刷與車頂鯊魚鰭天線。
4. **車窗邊角圓弧**：俯視可見前後檔風玻璃與車頂交界仍偏梯形直線，真車玻璃四角有更柔和的圓弧包邊。
5. **內裝細節**：依規則僅做整組左駕鏡像與防 z-fighting 退縮，尚無方向盤盤輻細節、門板內襯、A/B/C 柱內飾與儀表台罩（踏板與儀表依分工不補）。

---

## 7. 已知未驗收項目（交由 Dot 接手）

依 14:14 分工調整，以下項目本階段**未執行**，留待 Dot 驗收：
- 輪組全轉向（`±0.52 rad`）與懸吊上下行程掃掠（輪胎 vs 恢復 18 mm 後的前輪拱內襯、下底板）。
- U 型卡鉗 vs 輪圈內桶/輻條/煞車碟之幾何穿模掃掠。
- 遊戲引擎實跑碰撞壓測、遠近 LOD 切換視覺與 FPS 效能驗收。

## 私有檔案（2026-12-30 16:45 更新）
M8 來源來自交接包，不是從零自建，授權也不明，所以 `.blend` 和 `.glb` 已經移出公開分支（新 commit 用 `git rm`，沒有改寫歷史），存放在 `/workspace/tianshi/private-handoff/bmw-m8-f92/stage2/`，同一資料夾裡有 README 和 SHA256SUMS：
- `BMW-M8-F92-stage2.blend`：`00bf0eca5cd8fc85299d32cb2ffbdd8a002d8eb86f348e1d6684d0731dab72ed`
- `BMW-M8-F92-stage2.glb`：`d3044e993cb4adc4470101adc347cf7a60970c92f7961fb9ba2ceeebed65640e`

`accept_m8_stage2.sh` 會先核對這兩個私有檔的 SHA256，再從私有路徑讀 GLB 做檢查。換路徑時用環境變數 `M8_PRIVATE` 指定。`build_m8_stage2.py` 重建時仍會把 .blend/.glb 輸出到本資料夾，`.gitignore` 會擋住它們進 git。
