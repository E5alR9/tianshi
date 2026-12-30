# BMW i8 Coupé (2014) v6 第一段（車身外殼）交接報告

## 1. 版本定位與工作方式
- **交接基準**：維持 v4（不沿用 v5 失敗分支）。
- **本段範圍**：**第一段——從零建車身外殼**（乾淨四邊形拓撲、完全不沿用舊車殼網格），搭配一個符合藍圖輪廓的**暫時封閉式座艙佔位**（車身 `V6_BODY_*` 與座艙 `V6_CABIN_*` 為分離物件）。座艙細節與內裝留待第二段。
- **對齊基準**：
  - 官方尺寸：車長 4,689 mm（Y ∈ [-2.3445, +2.3445] m）、車寬 1,942 mm（後葉子板半寬 0.9705 m，對齊 v4 之 0.970–0.971 m）、車高 1,293 mm（Z ≤ 1.2929 m）、軸距 2,800 mm（前軸 -1.400、後軸 +1.400 m）。
  - 輪組與外輪拱：完全對齊 v4 輪心（FL/FR `(±0.8220, -1.4000, 0.3515)` R=0.35150；RL/RR `(±0.8605, +1.4000, 0.35075)` R=0.35075）與四個外輪拱圓弧（前拱 R=0.4165 m，後拱 R=0.3958 m），拱口不開高，內折邊朝上收折以保留輪胎空間。
  - 材質與座標：沿用 v4 既有 14 個 PBR 材質，不新增全域材質；座標 +X 駕駛左側、−Y 前方、+Z 朝上，左駕方向盤佔位位於 +X。

## 2. 最低限度檢查結果（`./accept_v6.sh`）
| 檢查項目 | 結果 | 關鍵數據 |
|---|---|---|
| 1. 可開／可匯出／可重跑 | **通過** | `accept_v6.sh` 從零重建 near/mid/far `.bin`，SHA256 逐位元一致 |
| 2. 格式（ACCEPTANCE #2） | **通過** | header `[1.4, 1.4, 0.351125]`；groups `0..8` 齊全；車牌 role 28 為 8 頂點／4 面（g0）；near/mid/far 皆為 `uint16`（far=11,270 頂點 ≤ 65,535）；零法線／退化面／壞索引皆為 0 |
| 3. role 12 規則 | **通過** | role 12 僅出現在固定卡鉗 groups `5..8`（旋轉輪組 g1..g4 為 0） |
| 4. 尺寸與後葉子板對齊 | **通過** | L×W(含鏡)×H = `4.689 × 2.070 × 1.2929 m`；後葉子板半寬 `0.9705 m` |
| 5. 範圍與原檔隔離（#8） | **通過** | 僅修改 `candidates/bmw-i8-coupe/v6/`，不動 `main`／`gh-pages`／共用打包檔／共用物理；公開分支 `.blend` 與 `.glb` 數量 = 0 |

### 遊戲 `.bin` 數據與 SHA256
| LOD | 頂點數 | 三角面數 | 索引格式 | 檔案大小 (bytes) | SHA256 |
|---|---:|---:|---|---:|---|
| near | 19,329 | 21,858 | uint16 | 363,116 | `49582a0fcaa4dbb8d62c9fc25a3b1015c0505b890f17174bf326511223405630` |
| mid | 13,493 | 13,990 | uint16 | 245,876 | `3f6d21818a41cf78f5ee0bc7aadb9148de2faad3f9cac0e990065fa9c17076f5` |
| far | 11,270 | 10,934 | uint16 | 200,864 | `e2baebc9a8ebba7370ea256d5c7cae5c8b46a9e3b434934bc060dc87d9d01d9f` |

## 3. 主要部件清單（`BMW-i8-v6.blend`）
- **車身外殼（`V6_BODY_*`）**：`V6_BODY_MainShell`（焊合前鼻／前輪拱／車門淚滴凹面／後輪拱／後葉子板／銀色引擎蓋外緣）、`V6_BODY_Hood_BlackCenter`（黑帶 U 型引擎蓋與散熱凹槽）、`V6_BODY_Kidney_BlueFrame`／`Intake`、`V6_BODY_Headlight_Housing`／`LED`／`Lens`、`V6_BODY_Front_LowerIntake`／`Splitter`／`AirCurtain`、`V6_BODY_Side_BlackCurtain`／`BlueSill`、`V6_BODY_Shutline_FrontDoor`／`RearDoor`、`V6_BODY_FlyingButtress_Wing`／`V6_BODY_Buttress_AeroChannel`、`V6_BODY_Rear_DeckLid`／`RearFascia_BlackCenter`、`V6_BODY_Taillight_Housing`／`ULedLower`／`ULedUpper`、`V6_BODY_Rear_BlueCBracket`、`V6_BODY_Rear_Diffuser`／`DiffuserFin_0..2`、`V6_BODY_Undertray`、`V6_BODY_SideMirrors`、前後輪拱內折邊與輪罩桶。
- **分離座艙佔位（`V6_CABIN_*`）**：`V6_CABIN_ClosedRoof`、`V6_CABIN_WindshieldGlass`、`V6_CABIN_RearHatchGlass`、`V6_CABIN_SideGlass`、`V6_CABIN_APillar`、`V6_CABIN_InteriorTub`、`V6_CABIN_SteeringPlaceholder_LHD`（+X 左駕）。
- **輪組與卡鉗**：`WHEEL_FL/FR/RL/RR`（g1..g4）與 `SUSP_FL/FR/RL/RR` 固定橘紅 U 型卡鉗（g5..g8，role 12）。

## 4. 對照圖路徑
- 公開分支（2 格 `v4 | v6`）：`candidates/bmw-i8-coupe/v6/images/v6_compare_{side,front,rear,34_front,34_rear}.png`
- 私人交接（3 格 `v4 | v6 | Real i8`）：`/workspace/tianshi/private-handoff/bmw-i8-coupe/v6/ref_compare/v6_compare_{side,front,rear,34_front,34_rear}_3panel.png`
- 私人原檔（`.blend`、near/mid/far `.glb`、`SHA256SUMS`、`README.md`、`ref/`）：`/workspace/tianshi/private-handoff/bmw-i8-coupe/v6/`

## 5. 誠實自評：仍不像原廠的地方
1. **前保桿下緣與側進氣口立體深度**：前臉 U 型下進氣口與兩側垂直氣簾目前是貼附於曲面上的薄殼分色，缺少實車深凹進去的 3D 立體下擾流翼片與雙層前下巴造型。
2. **頭燈與雙腎內構**：頭燈與雙腎目前呈現乾淨輪廓與 U 型 LED 燈條，但尚未做成真車內凹透明燈殼內的雙透鏡雷射模組與直瀑式雙腎格柵葉片。
3. **前後輪拱周邊微弱的接縫陰影**：雖然已焊合 `V6_BODY_MainShell`，但在徑向輪拱環與前／後包覆區交界處仍有輕微的平滑法線曲率折線（特別在前 3/4 與後 3/4 光影下可見）。
4. **座艙與細節尚屬佔位**：目前車頂、側窗（尚未分出 B 柱與 Hofmeister 折角後三角窗飾條）、後引擎蓋（尚未做成階梯式黑玻璃百葉與雨刷／鯊魚鰭天線）、後視鏡支架與完整內裝皆屬第一段佔位。

## 6. 未完成項目與第二段（座艙與細節）建議
- **交給 Dot 驗收（本段不重跑）**：ACCEPTANCE 第 3–6 項（全轉向／行程輪拱掃掠、機械件干涉、實機隔離車庫載入、LOD 效能、碰撞殼重建、共用打包整合）。
- **第二段建議做法**：
  1. 保留本段 `V6_BODY_*` 外殼並細修前下巴氣簾凹槽與輪拱周邊曲率過渡。
  2. 正式重建 `V6_CABIN_*`：分離前擋／側窗／Hofmeister 後三角窗／B 柱與窗框黑飾條、雙氣泡車頂與鯊魚鰭天線、階梯式後引擎蓋黑玻璃百葉與散熱柵。
  3. 補齊細部外觀與內裝：3D 內凹頭尾燈模組、雙腎直瀑格柵與廠徽佔位、門把凹槽、後視鏡雙柱底座，以及完整左駕座艙（儀表台、中控螢幕、雙桶椅、方向盤）。
