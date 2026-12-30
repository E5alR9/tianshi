# BMW M4 G82 寬體版（Widebody v2） 里程碑交接報告

- **分支**：`candidate/bmw-m4-grok`
- **工作範圍**：僅修改 `candidates/bmw-m4-g82/`（不動 `main`、`gh-pages`、共用物理與共用打包檔）
- **分工基準**：依 `ACCEPTANCE.md`「role 12 規則（2026-12-30 14:01）」與「分工調整（2026-12-30 14:14）」執行。本階段專責美觀建模、比例、內裝、燈具、材質與基本格式交接；第 3–6 項（輪胎穿模掃掠、機械件 BVH、輪拱行程工程、隔離實機測試）改由 Dot 統一負責。

## 1. 原始來源與授權
- **模型屬性**：`original_project_replica`（全參數化 Blender Python 建構，無第三方外部 3D 網格資產）
- **來源衍生**：基於 GPT 移交之 `BMW-G82-stock-widebody-Grok-share.zip`（SHA-256 `c96a2c7e7363a13a900a9ff7bb3c293247a82cd4beffec3f64fe36588c4e2532`）內 `build.py` + `mesh_format.py`，改寫為 `candidates/bmw-m4-g82/v2/tools/build_m4_v2.py`
- **授權**：專案內部自建原創資產（同 `E5alR9/tianshi` 儲存庫授權）
- **車型定位**：原創寬體版（非遊戲現有 2020 原廠車，遊戲內 carId 暫留空 `null`，由 Dot 整合時指派）
- **尺寸基準**：軸距 2,857 mm（與 2020 G82 原廠相同）；輪距 1,772 / 1,790 mm；前/後寬體外擴 +100 / +119 mm；高 1,393 mm
- **胎圈規格**：前 305/30 ZR20（半徑 0.3455 m）、後 325/30 ZR20（半徑 0.3515 m）、20 吋 7 雙輻深凹鍛造圈
- **極速標記**：328 km/h（`tuned`，非原廠 250/290 km/h 限速）

## 2. 本版（v2）美觀與結構修正摘要
1. **左駕內裝修正（+X = 駕駛座左側）**：將方向盤、轉向柱、儀表罩移至 `X = +0.35 m`，中控螢幕依左駕鏡像，並補上駕駛側三踏板；車身外觀維持不鏡像。
2. **雙車牌補齊（role 28）**：於 `Registration` 物件內同時建置前車牌（`y = -2.400` + 深色底框 `mat=27`）與後車牌（`y = +2.411`），確保 `.blend`、`.glb`、`near-g82.bin`、`far-g82.bin` 皆為 **8 頂點 / 4 面**。
3. **外觀細部雕刻（嚴格保留原輪拱線 `arch(y)` 不開高）**：引擎蓋雙凹槽與雙隆起、車門至後葉子板肩線折線、頭燈雙 U/L 型 DRL 與外側琥珀側燈（`mat=13`）、尾燈加厚 L 型光條與獨立白色倒車燈條（`mat=26`）、加深後下分流器鰭片、平滑輪拱捲邊。
4. **輪組命名與材質修正**：依 `+X = 左` 修正 `rig-g82.json` 與階層標籤（`g1=FR, g2=FL, g3=RR, g4=RL`，固定卡鉗 `g5..g8`）；匯出內建零法線修復（zero normals = 0）；寬體卡鉗依 role 12 新規則保留橘紅金屬漆於固定 group 5–8，旋轉件 0 誤用。

## 3. 精簡驗收結果表（依 2026-12-30 14:14 分工調整）

| 項目 | 狀態 | 數據／說明 |
|---|---|---|
| 1. 檔案可開可匯出 & 可重跑 | **通過** | `accept_widebody.sh` 重建 `.blend`/`.glb`/`near`/`far`，`near` 與 `far` SHA-256 逐位元相同 |
| 2. 格式 & role 12 規則 | **通過** | near: 58,385 verts / 110,852 tris；far: 11,455 verts / 20,688 tris（皆 ≤ 65,535 uint16）；groups 0..8 完整；車牌 role 28 前後共 8 verts / 4 tris；zero normals = 0、degenerate = 0、bad indices = 0；bbox delta (near vs far) = 5.4 / 31.9 / 2.4 mm；通過：旋轉件 group 1–4 為 0，車身 group 0 為 0；固定卡鉗 group 5–8 保留橘紅 role 12（near: `{"5":68,"6":68,"7":47,"8":47}` / far: `{"5":8,"6":8,"7":8,"8":8}`） |
| 3. 輪胎對車身掃掠 | **改由 Dot 負責、未驗收** | 依 14:14 分工調整，由 Dot 統一執行 |
| 4. 機械件干涉 | **改由 Dot 負責、未驗收** | 依 14:14 分工調整，由 Dot 統一執行 |
| 5. 輪拱真實性與行程工程 | **改由 Dot 負責、未驗收** | 依 14:14 分工調整（註：建模時嚴格保留原 `arch(y)` 曲線未抬高） |
| 6. 隔離版實機遊戲測試 | **改由 Dot 負責、未驗收** | 依 14:14 分工調整，由 Dot 統一於實機驗證（含 near/far 車庫同角度卡鉗確認） |
| 7. 外觀前後對照圖 | **通過（附誠實缺口）** | 同鏡頭同光 4 視角並排對照（左：GPT 基線，右：v2），見下方圖片路徑與缺口清單 |
| 8. 分支與範圍 | **通過** | 僅修改 `candidate/bmw-m4-grok` 下 `candidates/bmw-m4-g82/`，未動 `main` / `gh-pages` / 共用檔 |

## 4. 交付檔案清單（交接給 Dot）

| 檔案 | 路徑 | 大小 | SHA-256 |
|---|---|---|---|
| Blender 原始檔 | `candidates/bmw-m4-g82/v2/widebody/G82-v2.blend` | 4.13 MB | `1fb15339fd69a6cfe38633a871d383af43fa1fe785530f7191908cbb114ecf01` |
| GLB 交換檔 | `candidates/bmw-m4-g82/v2/widebody/G82-v2.glb` | 6.57 MB | `6a3ac3c9e8f714cfaf6ae894517a851831b67523e4a928b4626ee2ba41fe3aff` |
| Near LOD | `candidates/bmw-m4-g82/v2/widebody/near-g82.bin` | 1333.7 KB | `20a81dd84384c5a11c041789c8eec44b0fcaf7b08f4e54b2b1248ade3fd934ef` |
| Far LOD | `candidates/bmw-m4-g82/v2/widebody/far-g82.bin` | 255.5 KB | `44fc13092205112676e2ecb3d89e3f7947f9436c1cf64608bf1bc4a479c2ad9b` |
| 輪組 Rig 描述 | `candidates/bmw-m4-g82/v2/widebody/rig-g82.json` | — | 含 `+X = left` 座標系與 `FR/FL/RR/RL` 對應 |
| 零件名稱清單 | `candidates/bmw-m4-g82/v2/widebody/parts-list.json` | — | 共 37 個物件（含階層 Empty 與所有 Mesh） |
| 可重跑驗證腳本 | `candidates/bmw-m4-g82/v2/widebody/accept_widebody.sh` | — | 驗證第 1、2、8 項與 role 12 規則 |

## 5. 前後對照圖路徑（左：修改前基線｜右：v2）
- 前 3/4：`candidates/bmw-m4-g82/v2/widebody/renders/compare_front.png`
- 後 3/4：`candidates/bmw-m4-g82/v2/widebody/renders/compare_rear.png`
- 側面：`candidates/bmw-m4-g82/v2/widebody/renders/compare_side.png`
- 俯視：`candidates/bmw-m4-g82/v2/widebody/renders/compare_top.png`

## 6. 零件名稱清單（Mesh 物件）

| gameGroup | 物件名稱 | 頂點數 | 三角面數 | 使用材質 |
|---|---|---:|---:|---|
| `g0` | Carbon roof and fins / coupe glazing / M mirrors | 24,678 | 46,836 | Original widebody red, Tinted glass, High-gloss black trim, Carbon roof and aero, Optical projector |
| `g2` | Compound ventilated rotor FL | 4,096 | 6,288 | High-gloss black trim, Compound brake rotor |
| `g1` | Compound ventilated rotor FR | 4,096 | 6,288 | High-gloss black trim, Compound brake rotor |
| `g4` | Compound ventilated rotor RL | 4,096 | 6,288 | High-gloss black trim, Compound brake rotor |
| `g3` | Compound ventilated rotor RR | 4,096 | 6,288 | High-gloss black trim, Compound brake rotor |
| `g2` | Custom concave rim FL | 2,454 | 4,520 | High-gloss black trim, Compound brake rotor, Forged wheel |
| `g1` | Custom concave rim FR | 2,454 | 4,520 | High-gloss black trim, Compound brake rotor, Forged wheel |
| `g4` | Custom concave rim RL | 2,454 | 4,520 | High-gloss black trim, Compound brake rotor, Forged wheel |
| `g3` | Custom concave rim RR | 2,454 | 4,520 | High-gloss black trim, Compound brake rotor, Forged wheel |
| `g0` | G82 panel shell / creased bonnet / door / flared haunch | 47,690 | 90,196 | Original widebody red, High-gloss black trim, Inlet mesh |
| `g0` | G82 rear fascia / L tails / black diffuser / quad exhaust | 47,192 | 36,024 | Original widebody red, High-gloss black trim, Carbon roof and aero, Tail LED, Lamp housing, Inlet mesh, Black diffuser, Reverse lamp, Plate frame |
| `g0` | G82 tall kidney cooling / shadowline lamps / front apron | 81,125 | 69,626 | Original widebody red, High-gloss black trim, Carbon roof and aero, Shadowline LED, Amber lens, Lamp housing, Optical projector, Inlet mesh, Plate frame |
| `g6` | Nonspinning caliper FL | 4,743 | 8,640 | Orange-red caliper |
| `g5` | Nonspinning caliper FR | 4,743 | 8,640 | Orange-red caliper |
| `g8` | Nonspinning caliper RL | 1,581 | 2,880 | Orange-red caliper |
| `g7` | Nonspinning caliper RR | 1,581 | 2,880 | Orange-red caliper |
| `g0` | Original widebody panel kit / fasteners / carbon sill | 10,284 | 18,356 | Original widebody red, High-gloss black trim, Carbon roof and aero, Compound brake rotor |
| `g0` | Registration | 8 | 4 | Registration |
| `g0` | Sport seats / dashboard / LHD cockpit / pedals | 7,137 | 12,840 | High-gloss black trim, Forged wheel, Optical projector, Cabin leather |
| `g2` | Tyre FL | 3,632 | 6,384 | Rubber gasket, Tire |
| `g1` | Tyre FR | 3,632 | 6,384 | Rubber gasket, Tire |
| `g4` | Tyre RL | 3,632 | 6,384 | Rubber gasket, Tire |
| `g3` | Tyre RR | 3,632 | 6,384 | Rubber gasket, Tire |
| `g0` | Undertray genuine swept-tire notches | 2,093 | 3,960 | Black diffuser |

## 7. 誠實列出仍不像真車處 & 已知未驗收部分
### 仍不像真車 M4 G82 的外觀缺口
1. **前後保桿轉角仍偏方正**：車側與前/後保桿交界處仍呈較硬的直角平面，缺少真車 G82 的柔和立體收邊與前氣簾導風凹槽。
2. **溫室與 Hofmeister 折角簡化**：C 柱與後三角窗收尾偏單純，車頂線條弧度較圓，尚未達到真車 M4 Coupé 的俐落溜背張力。
3. **M 後視鏡造型簡化**：目前為橢球加單支撐桿，尚未做出真車 M 雙肋空力耳鏡造型。
4. **細節標誌與水箱護罩層次**：雙腎橫柵與下氣壩仍缺深層斜角倒角，亦未做 BMW 藍白廠徽、M4 車尾銘牌與頭燈內部細節紋理。
5. **對照圖側面／俯視構圖**：`compare_side.png` 與 `compare_top.png` 鏡頭焦段偏長（50mm / 46mm），前後保桿端點略有裁切，不影響車門折線、引擎蓋凹槽與卡鉗判讀。

### 已知未驗收項目（移交 Dot）
- 第 3 項（輪胎對車身靜態／滿舵動態包絡掃掠）、第 4 項（煞車旋轉與固定件 BVH 干涉）、第 5 項（輪拱間隙與懸吊行程工程調校）、第 6 項（隔離實機遊戲車庫載入與 near/far 同角度卡鉗視覺確認）皆**改由 Dot 負責、未驗收**。
- 寬體版遊戲內 `carId` 與 `packages.js` / `Start-*.bin` 封裝整合由 Dot 決定並處理。
