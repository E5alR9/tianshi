# BMW M4 G82 原廠版（Stock 2020 M4 Competition RWD v3） 里程碑交接報告

- **分支**：`candidate/bmw-m4-grok`
- **工作範圍**：僅修改 `candidates/bmw-m4-g82/`（不動 `main`、`gh-pages`、共用物理與共用打包檔）
- **分工基準**：依 `ACCEPTANCE.md`「role 12 規則（2026-12-30 14:01）」與「分工調整（2026-12-30 14:14）」執行。第 3–6 項（穿模掃掠、機械件 BVH、輪拱行程工程、隔離實機測試）改由 Dot 統一負責。

## 1. 車型與變速箱／踏板核對結論

| 對照項目 | 遊戲 `car id 15` 現有數值 | BMW M4 Coupé 標準版（6MT） | BMW M4 Competition Coupé（8AT） |
|---|---|---|---|
| 車名／驅動 | `M4 COMP / BMW · G82 / RWD`（`track.js`） | M4 Coupé / RWD | **M4 Competition Coupé / RWD** |
| DIN 空車重 | **1,725 kg**（`practice-worker.js` `onlineContactSpecs[15]`） | 1,700 kg（EU 1,775 kg） | **1,725 kg**（EU 1,800 kg） |
| 最大馬力／扭力 | 遊戲調校（極速 328 km/h，0–100 3.1 s） | 353 kW (480 hp) / 550 Nm / 0–100 4.2 s | **375 kW (510 hp) / 650 Nm / 0–100 3.9 s** |
| 變速箱與踏板 | — | 6 速手排（三踏板） | **8 速 M Steptronic 自排（兩踏板＋休息踏板＋自排排檔桿＋換檔撥片）** |

- **核對結論**：遊戲 `car id 15` 的名稱（`M4 COMP`）、驅動方式（`RWD`）與質量（**1,725 kg**）與官方 **2020 BMW M4 Competition Coupé（RWD，8 速 M Steptronic 自排）** 完全吻合。
- **v3 內裝修正**：移除離合器踏板，改為 **兩踏板（寬版煞車踏板 + 地板式油門踏板）＋左側休息踏板（dead pedal）**，中央鞍座換成 **M Steptronic 短握把自排排檔桿**，並於左駕方向盤（`+X`）後方新增 **雙換檔撥片**。
- **官方來源連結**：
  - BMW PressClub Global 09/2020 規格表：[T0321410EN](https://www.press.bmwgroup.com/global/article/detail/T0321410EN/specifications-of-the-bmw-m4-coup%C3%A9-and-the-bmw-m4-competition-coup%C3%A9-valid-from-09/2020?language=en)
  - BMW PressClub Global 發表新聞稿：[T0316649EN](https://www.press.bmwgroup.com/global/article/detail/T0316649EN/the-new-bmw-m3-sedan-and-bmw-m3-competition-sedan-the-new-bmw-m4-coup%C3%A9-and-bmw-m4-competition-coup%C3%A9)
  - BMW PressClub France 官方技術表：[T0317563FR/461206](https://www.press.bmwgroup.com/france/article/attachment/T0317563FR/461206)

## 2. 原始來源、授權與規格定位
- **模型屬性**：`original_project_replica`（全參數化 Blender Python 建構，無第三方外部 3D 網格；授權同 `E5alR9/tianshi` 儲存庫）。
- **對應車型**：2020 BMW M4 Competition Coupé（RWD，8 速 M Steptronic 自排，遊戲內 `car id 15`）。
- **官方尺寸**：長 4,794 × 寬 1,887 × 高 1,393 mm；軸距 2,857 mm；輪距 1,617 / 1,605 mm；離地高 120 mm。
- **原廠胎圈規格**：前 275/35 ZR19（9.5J×19，半徑 0.33755 m）、後 285/30 ZR20（10.5J×20，半徑 0.33950 m）。
- **遊戲極速／加速**：`track.js` 中極速 328 km/h、0–100 km/h 3.1 s 屬遊戲調校值（`tuned`，原廠電子限速為 250 km/h 或 M Driver's Package 290 km/h，原廠 0–100 km/h 3.9 s）。

## 3. 本版（v3）外觀精修重點（嚴格保留原輪拱線 `arch(y)` 不抬高）
1. **保桿轉角柔和收邊與前氣簾導風凹槽**：加強 `warp(y, x, t)` 前後端 3D 環繞弧度與端部微收邊，並於前保桿外側雕刻直立式前氣簾（air-curtain）凹槽與亮黑導流框，後保桿兩側新增直立反光片與收邊凹槽。
2. **C 柱 Hofmeister 折角與溜背張力**：重寫後三角窗後緣曲線 `y_kink(t)` 與 Shadowline 亮黑窗框做出經典 BMW 向前勾折的 Hofmeister kink，收緊車頂溜背弧度（維持 1,393 mm 原廠車高），並補上車頂鯊魚鰭天線。
3. **M 雙肋空力後視鏡**：取代 v2 簡化橢球，改為上下雙肋支撐臂＋向內延伸空力耳翼外殼＋外側細長 LED 方向燈條。
4. **BMW 前後廠徽與車尾 M4 銘牌（僅用現有全域材質）**：車頭鼻尖與車尾箱蓋建置 4 象限幾何 BMW 廠徽（`mat=3/7/11/26`），車尾右側（`-X`）建置黑化銀邊 M4 Competition 幾何銘牌（`mat=3/7`），不佔用 `role 28` 且不新增全域材質。
5. **頭燈內部層次與斜角倒角水箱護罩**：頭燈保留深黑燈碗、階梯內飾板、雙 L 型銳利 DRL、金屬外環＋光學核心雙層投射模組與外側琥珀側燈（不覆蓋不透明深色 `mat=2` 窗玻以免遮擋內部層次）；雙腎水箱護罩改為內傾 3D 斜角倒角框與前傾雙層橫柵。
6. **對照圖構圖修正**：側面（`x=-6.90, 38mm`）與俯視（`z=9.60, 34mm`）皆拉遠至完整涵蓋前後保桿且留有邊距，無裁切。

## 4. 精簡驗收結果表（依 2026-12-30 14:14 分工調整）

| 項目 | 狀態 | 數據／說明 |
|---|---|---|
| 1. 檔案可開可匯出 & 可重跑 | **通過** | `accept_stock.sh` 重建 `.blend`/`.glb`/`near`/`far`，`near` 與 `far` SHA-256 逐位元相同 |
| 2. 格式 & role 12 規則 | **通過** | near: 55,900 verts / 104,268 tris；far: 11,204 verts / 19,960 tris（皆 ≤ 65,535 uint16）；groups 0..8 完整；車牌 role 28 前＋後共 8 verts / 4 tris；zero normals = 0、degenerate = 0、bad indices = 0；bbox delta (near vs far) = 24.8 / 0 / 0.4 mm；通過：全車 role 12 為 0（旋轉件 group 1–4 為 0；固定卡鉗 group 5–8 使用 role 11 金屬卡鉗） |
| 3. 輪胎對車身掃掠 | **改由 Dot 負責、未驗收** | 依 14:14 分工調整，由 Dot 統一負責 |
| 4. 機械件干涉 | **改由 Dot 負責、未驗收** | 依 14:14 分工調整，由 Dot 統一負責 |
| 5. 輪拱真實性與行程工程 | **改由 Dot 負責、未驗收** | 依 14:14 分工調整（註：建模時嚴格保留原 `arch(y)` 曲線未抬高） |
| 6. 隔離版實機遊戲測試 | **改由 Dot 負責、未驗收** | 依 14:14 分工調整，由 Dot 統一負責 |
| 7. 外觀前後對照圖（v2 vs v3） | **通過（附誠實缺口）** | 同鏡頭同光 4 視角無裁切並排對照（左：v2，右：v3），見下方圖片路徑 |
| 8. 分支與範圍 | **通過** | 僅修改 `candidate/bmw-m4-grok` 下 `candidates/bmw-m4-g82/`，未動 `main` / `gh-pages` / 共用檔 |

## 5. 交付檔案清單（交接給 Dot）

| 檔案 | 路徑 | 大小 | SHA-256 |
|---|---|---|---|
| Blender 原始檔 | `candidates/bmw-m4-g82/v3/stock/G82-v3.blend` | 3.79 MB | `9694b8fba2b2ac907b8d4b21e23e27dcfd74b0b8c17eca79376268aded4a5bb2` |
| GLB 交換檔 | `candidates/bmw-m4-g82/v3/stock/G82-v3.glb` | 6.14 MB | `552cf0f59e7df02271c555fe4497b400862445265d29fa26476fb2a114d1211e` |
| Near LOD | `candidates/bmw-m4-g82/v3/stock/near-g82.bin` | 1266.0 KB | `d16bee107e286d55a98f5b41d94878218c49abc919d5b9bd9399f6aea42aece6` |
| Far LOD | `candidates/bmw-m4-g82/v3/stock/far-g82.bin` | 248.3 KB | `d39c56f8637e5a05552693bb742aa834717fc3737988c7f1aa84995d6c20f50c` |
| 輪組 Rig 描述 | `candidates/bmw-m4-g82/v3/stock/rig-g82.json` | — | 含 `+X = left`、8AT 車型註記 |
| 零件名稱清單 | `candidates/bmw-m4-g82/v3/stock/parts-list.json` | — | 共 37 個物件 |
| 可重跑驗證腳本 | `candidates/bmw-m4-g82/v3/stock/accept_stock.sh` | — | 驗證第 1、2、8 項與 role 12 規則 |

## 6. 前後對照圖路徑（左：v2｜右：v3，全車無裁切）
- 前 3/4：`candidates/bmw-m4-g82/v3/stock/renders/compare_front.png`
- 後 3/4：`candidates/bmw-m4-g82/v3/stock/renders/compare_rear.png`
- 側面：`candidates/bmw-m4-g82/v3/stock/renders/compare_side.png`
- 俯視：`candidates/bmw-m4-g82/v3/stock/renders/compare_top.png`

## 7. 零件名稱清單（Mesh 物件）

| gameGroup | 物件名稱 | 頂點數 | 三角面數 | 使用材質 |
|---|---|---:|---:|---|
| `g0` | BMW front and rear roundels / M4 rear emblem | 804 | 1,048 | High-gloss black trim, Forged wheel, Brake caliper, Reverse lamp |
| `g0` | Carbon roof / Hofmeister kink glazing / M twin-stalk mirrors | 24,636 | 46,776 | Deep metallic green, Tinted glass, High-gloss black trim, Carbon roof and aero, Shadowline LED, Optical projector |
| `g2` | Compound ventilated rotor FL | 4,096 | 6,288 | High-gloss black trim, Compound brake rotor |
| `g1` | Compound ventilated rotor FR | 4,096 | 6,288 | High-gloss black trim, Compound brake rotor |
| `g4` | Compound ventilated rotor RL | 4,096 | 6,288 | High-gloss black trim, Compound brake rotor |
| `g3` | Compound ventilated rotor RR | 4,096 | 6,288 | High-gloss black trim, Compound brake rotor |
| `g2` | Forged twin-spoke rim FL | 2,406 | 4,440 | High-gloss black trim, Compound brake rotor, Forged wheel |
| `g1` | Forged twin-spoke rim FR | 2,406 | 4,440 | High-gloss black trim, Compound brake rotor, Forged wheel |
| `g4` | Forged twin-spoke rim RL | 2,406 | 4,440 | High-gloss black trim, Compound brake rotor, Forged wheel |
| `g3` | Forged twin-spoke rim RR | 2,406 | 4,440 | High-gloss black trim, Compound brake rotor, Forged wheel |
| `g0` | G82 beveled kidney / layered headlamps / air-curtain apron | 76,374 | 53,646 | Deep metallic green, High-gloss black trim, Forged wheel, Shadowline LED, Amber lens, Lamp housing, Optical projector, Inlet mesh, Plate frame |
| `g0` | G82 panel shell / creased bonnet / door / flared haunch | 49,880 | 94,524 | Deep metallic green, High-gloss black trim, Inlet mesh |
| `g0` | G82 sculpted rear fascia / L tails / diffuser / quad exhaust | 50,436 | 38,304 | Deep metallic green, High-gloss black trim, Forged wheel, Tail LED, Lamp housing, Inlet mesh, Black diffuser, Reverse lamp, Plate frame |
| `g6` | Nonspinning caliper FL | 4,743 | 8,640 | Brake caliper |
| `g5` | Nonspinning caliper FR | 4,743 | 8,640 | Brake caliper |
| `g8` | Nonspinning caliper RL | 1,581 | 2,880 | Brake caliper |
| `g7` | Nonspinning caliper RR | 1,581 | 2,880 | Brake caliper |
| `g0` | Registration | 8 | 4 | Registration |
| `g0` | Sport seats / LHD 8AT cockpit / 2 pedals / M Steptronic selector | 7,362 | 13,224 | High-gloss black trim, Forged wheel, Optical projector, Cabin leather |
| `g2` | Tyre FL | 3,632 | 6,384 | Rubber gasket, Tire |
| `g1` | Tyre FR | 3,632 | 6,384 | Rubber gasket, Tire |
| `g4` | Tyre RL | 3,632 | 6,384 | Rubber gasket, Tire |
| `g3` | Tyre RR | 3,632 | 6,384 | Rubber gasket, Tire |
| `g0` | Undertray genuine swept-tire notches | 2,093 | 3,960 | Black diffuser |

## 8. 誠實列出仍不像真車處 & 已知未驗收部分
### 仍不像真車 M4 G82 的外觀缺口
1. **後保桿側角與葉子板交界仍有幾何折面感**：雖然 v3 加強了 `warp()` 弧度，但因車側板與後保桿端面仍是兩段獨立參數網格銜接，後輪後方轉角在斜側面仍較真車 G82 的圓潤肌肉感略偏銳利。
2. **前氣簾外框與下氣壩接縫**：前保桿外側直立氣簾框以管狀描邊呈現，近看仍有輕微細管外露感，未做成一體成型的內凹沖壓導風通道。
3. **車尾 M4 銘牌遠景辨識度有限**：受限於真實尺寸比例與黑化 Shadowline 風格（`mat=3/7`），在後 3/4 遠景對照圖中細節偏小，需近看車尾右側才可辨識。
4. **頭燈無透明玻璃外罩**：因共用材質表 `mat=2` 為深色不透明／半透窗玻，覆蓋於頭燈會遮蔽內部 DRL 與投射模組，故 v3 改採深框外露層次呈現（不新增全域材質）。
5. **輪圈造型細節**：原廠 5 雙輻與寬體 7 雙輻鍛造圈為參數化多邊形，尚未做出真車 M 826M 雙色 CNC 銑面與細部螺絲孔沉頭倒角。

### 已知未驗收項目（移交 Dot）
- 第 3–6 項（輪胎對車身掃掠、機械件 BVH 干涉、輪拱與懸吊行程工程、隔離版實機遊戲測試與 near/far 同角度確認）皆**改由 Dot 負責、未驗收**。
