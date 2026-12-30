# PULSE LM 外觀精修里程碑交接報告

- **車款**：PULSE LM（遊戲編號 8，虛構耐力原型車 / LMH）
- **起點基準**：`candidates/pulse-lm-qa/fixed/car8.bin` 與 `far8.bin`（commit `838c862`，基於 main `7104ab9`）
- **工作分支**：`candidate/pulse-lm-grok`（僅變更 `candidates/pulse-lm-model/` 與既有的 `candidates/pulse-lm-qa/`，未動 main、gh-pages、共用物理或共用打包檔）
- **引擎座標**：+X 為駕駛左側、−Y 為車頭、+Z 向上；單位公尺

## 里程碑最低限度檢查結果（依 ACCEPTANCE.md 分工調整）

| 檢查項目 | 結果 | 證據與數據 |
|---|---|---|
| 檔案可開啟與匯出 | **通過** | `pulse_lm_near.blend` 在 Blender 5.3.1 重開成功（58 個網格物件、18 種 PBR 材質）；`pulse_lm_near.glb` 為合法 glTF v2；`bin/car8.bin` 與 `bin/far8.bin` 皆可解析並逐位元 round-trip |
| 格式（第 2 項） | **通過** | header `ax=[1.465, 1.475, 0.360]`、groups `0..8` 齊全、車牌 role 28（8 頂點 / 4 面）逐位元保留、near/far 皆為 uint16（far 頂點 17353 ≤ 65,535）、零/過短法線 = 0、退化面 = 0、壞索引 = 0、bbox 變化 near `0% / 0% / 0%` / far `0% / 0.047% / 0%` |
| role 12 規則 | **通過** | role 12（正式版固定橘紅金屬漆／清漆）僅用於固定卡鉗 group 5–8（near 各 240 面共 960 面；far 各 108 面共 432 面）；旋轉輪組 group 1–4 零使用 role 12（輪心保留 role 3）；已移除原本卡鉗使用的發光 role 13（group 5–8 role 13 = 0） |
| 範圍（第 8 項） | **通過** | 僅在 `candidate/pulse-lm-grok`，未改動 main、gh-pages、共用物理、`packages.js`、`index.html`、`Start-*.bin` 或 `Mesh-*.bin` |
| 外觀對照圖（第 7 項） | **已產出** | 同鏡頭、同光線前後對照圖見 `renders/`（含 near 外部三視角、輪組/座艙/車尾特寫、座艙透視、far LOD 對照） |

## 交付檔案與雜湊

| 檔案 | 用途 | 大小 (Bytes) | SHA256 |
|---|---|---:|---|
| `candidates/pulse-lm-model/pulse_lm_near.blend` | Blender 5.3.1 完整分件與 Principled BSDF PBR 原始檔（壓縮） | 1180852 | `ffb8c337f3b7581cefe54c9fa51f7d41d0513a701dd7f4be0d72a0aaa30a839a` |
| `candidates/pulse-lm-model/pulse_lm_near.glb` | glTF 2.0 / GLB 交換檔（含完整 PBR 材質與命名節點） | 1587596 | `3d70e91d93a70de1aeea629672e313103ee8dd2e8ee77264db745448d1e3d83e` |
| `candidates/pulse-lm-model/bin/car8.bin` | 遊戲格式 near 網格（49528 頂點 / 71312 面，uint16） | 1022228 | `2b6b79979e71f341c12ad508847cdef549407500907e65ac0cc98148286818ec` |
| `candidates/pulse-lm-model/bin/far8.bin` | 遊戲格式 far 網格（17353 頂點 / 25103 面，uint16） | 358874 | `5161e241e5ee37e2294c73687cf58425a5e15c9df873f4a23838db018e033fd3` |

重現指令（於 repo 根目錄執行）：
```bash
/home/box/.local/bin/blender -b -t 2 --python-exit-code 1 --python candidates/pulse-lm-model/tools/build_pulse_lm.py
/usr/bin/python3 candidates/pulse-lm-model/tools/check_milestone.py
/usr/bin/python3 candidates/pulse-lm-model/tools/render_before_after.py
```

## 原始來源、比例參考與授權

1. **基礎網格來源**：《天駛》repo `E5alR9/tianshi` main `7104ab9` 公開打包資產 `Start-08.bin`（`media/car8.bin`）與 `Mesh-1.bin`（`media/far8.bin`），經 `candidates/pulse-lm-qa/tools/fix_light.py`（commit `838c862`）輕量修補後作為起點。授權同本專案 repo。
2. **新增外觀幾何**：所有新增之鍛造輪圈、兩片式煞車碟、六活塞單體卡鉗、LMH 內裝座艙（單體式底盤、賽車桶椅、碳纖維儀表台、蝴蝶方向盤、防滾籠）、後下擾流直鰭、FIA 中置雨燈與板件分縫皆由 `tools/build_pulse_lm.py` 原創程式建模產生，授權同本專案 repo，未引用任何第三方未授權 3D 資產。
3. **真車比例參考（僅供比例對照，非抄模）**：
   - Toyota GR010 HYBRID（2023 LMH 官方規格：長 4900 / 寬 2000 / 高 1150 mm，輪胎 Michelin 前 29/71-18、後 34/71-18）：https://toyotagazooracing.com/wec/cars/2023/
   - Porsche 963（LMDh 次要參考：長 5100 / 寬 2000 mm）：https://en.wikipedia.org/wiki/Porsche_963
   - PULSE LM 本體為遊戲內虛構耐力原型車（長 4926 / 寬 2269 / 高 1304 mm，軸距 2940 mm，輪半徑 360 mm）；本里程碑完整保留原車輪拱線與輪胎外徑，未為了工程測試抬高任何輪拱口。

## 本里程碑外觀精修內容

1. **輪組與鍛造輪圈（group 1–4，near 與 far）**：重製為耐力賽風格 5×2 Y 型鍛造鋁圈（role 7）、深色緞面輪桶與中鎖輪心（role 3，不使用 role 12）、亮面切削外唇與浮動碟浮動銷（role 6），以及平整法線的兩片式通風煞車碟（role 11）與碟帽（role 3）。完整保留原輪胎胎面（role 10）與胎側（role 5）外徑。
2. **煞車卡鉗（group 5–8，near 與 far）**：將原本 12 面發光橘色方塊（role 13）重製為弧形六活塞單體式耐力賽卡鉗，使用正式版固定橘紅金屬漆／清漆（role 12）搭配金屬橋螺栓（role 6），固定於 group 5–8 不隨輪組旋轉。
3. **LMH 座艙內裝（group 0）**：在透明座艙罩內部新建完整耐力賽座艙，包含碳纖維單體浴盆與後隔板（role 16）、駕駛側（+X 左駕）包覆式賽車桶椅與 HANS 頭靠（role 5）、碳纖維儀表台與右側 FIA 電控箱（role 4）、蝴蝶型耐力賽方向盤與轉向柱（role 3）、以及管狀防滾籠（role 7，near）。
4. **車尾燈具、空力與板件分縫（group 0）**：新增車尾中置 FIA 耐力賽雨燈（role 9）與碳纖維燈座（role 4）、後擴散器垂直導流鰭片（role 4）、以及車側車門板件分縫（role 5，near）；完整保留前後 `m28` 車牌。
5. **PBR 材質與零件分件**：於 `.blend` 與 `.glb` 中為所有 18 種材質建立對應 `coach.frag` 的 Principled BSDF PBR 材質（含清漆層、金屬度、粗糙度與座艙玻璃半透明設定），並將整車拆分為 58 個清晰命名的零件物件。

## 零件清單（near，共 58 件 / 71312 面）

| 零件名稱 | Group | Role | 三角形數 |
|---|---:|---|---:|
| `body_aero_diffuser_strakes_m4` | 0 | m4 | 84 |
| `body_canopy_glass_m2` | 0 | m2 | 2404 |
| `body_carbon_aero_m4` | 0 | m4 | 14426 |
| `body_front_grille_metal_m7` | 0 | m7 | 20 |
| `body_headlights_m8` | 0 | m8 | 1188 |
| `body_license_plate_m28` | 0 | m28 | 4 |
| `body_livery_white_m26` | 0 | m26 | 1436 |
| `body_metal_trim_m6` | 0 | m6 | 820 |
| `body_panel_shutlines_m5` | 0 | m5 | 80 |
| `body_plate_bezel_m27` | 0 | m27 | 210 |
| `body_plate_frame_m25` | 0 | m25 | 260 |
| `body_rear_diffuser_trim_m19` | 0 | m19 | 344 |
| `body_rubber_trim_m5` | 0 | m5 | 2392 |
| `body_shell_paint_m1` | 0 | m1 | 29024 |
| `body_taillights_m9` | 0 | m9 | 1032 |
| `body_wheelwell_liner_m16` | 0 | m16 | 1220 |
| `caliper_FL_hardware_m6` | 6 | m6 | 36 |
| `caliper_FL_monoblock_m12` | 6 | m12 | 240 |
| `caliper_FR_hardware_m6` | 5 | m6 | 36 |
| `caliper_FR_monoblock_m12` | 5 | m12 | 240 |
| `caliper_RL_hardware_m6` | 8 | m6 | 36 |
| `caliper_RL_monoblock_m12` | 8 | m12 | 240 |
| `caliper_RR_hardware_m6` | 7 | m6 | 36 |
| `caliper_RR_monoblock_m12` | 7 | m12 | 240 |
| `interior_bucket_seat_m5` | 0 | m5 | 108 |
| `interior_dashboard_console_m4` | 0 | m4 | 48 |
| `interior_monocoque_tub_m16` | 0 | m16 | 48 |
| `interior_rollcage_m7` | 0 | m7 | 252 |
| `interior_steering_wheel_m3` | 0 | m3 | 64 |
| `lights_fia_rain_light_m9` | 0 | m9 | 12 |
| `wheel_FL_barrel_hub_m3` | 2 | m3 | 880 |
| `wheel_FL_brake_disc_m11` | 2 | m11 | 288 |
| `wheel_FL_forged_spokes_m7` | 2 | m7 | 432 |
| `wheel_FL_lip_hardware_m6` | 2 | m6 | 632 |
| `wheel_FL_rotor_hat_m3` | 2 | m3 | 192 |
| `wheel_FL_tire_sidewall_m5` | 2 | m5 | 432 |
| `wheel_FL_tire_tread_m10` | 2 | m10 | 827 |
| `wheel_FR_barrel_hub_m3` | 1 | m3 | 880 |
| `wheel_FR_brake_disc_m11` | 1 | m11 | 288 |
| `wheel_FR_forged_spokes_m7` | 1 | m7 | 432 |
| `wheel_FR_lip_hardware_m6` | 1 | m6 | 632 |
| `wheel_FR_rotor_hat_m3` | 1 | m3 | 192 |
| `wheel_FR_tire_sidewall_m5` | 1 | m5 | 432 |
| `wheel_FR_tire_tread_m10` | 1 | m10 | 827 |
| `wheel_RL_barrel_hub_m3` | 4 | m3 | 880 |
| `wheel_RL_brake_disc_m11` | 4 | m11 | 288 |
| `wheel_RL_forged_spokes_m7` | 4 | m7 | 432 |
| `wheel_RL_lip_hardware_m6` | 4 | m6 | 632 |
| `wheel_RL_rotor_hat_m3` | 4 | m3 | 192 |
| `wheel_RL_tire_sidewall_m5` | 4 | m5 | 432 |
| `wheel_RL_tire_tread_m10` | 4 | m10 | 827 |
| `wheel_RR_barrel_hub_m3` | 3 | m3 | 880 |
| `wheel_RR_brake_disc_m11` | 3 | m11 | 288 |
| `wheel_RR_forged_spokes_m7` | 3 | m7 | 432 |
| `wheel_RR_lip_hardware_m6` | 3 | m6 | 632 |
| `wheel_RR_rotor_hat_m3` | 3 | m3 | 192 |
| `wheel_RR_tire_sidewall_m5` | 3 | m5 | 432 |
| `wheel_RR_tire_tread_m10` | 3 | m10 | 827 |

## 前後對照圖

- `candidates/pulse-lm-model/renders/before_after_near.png`：near 前 3/4、駕駛左側、後 3/4 同鏡頭同光前後對照
- `candidates/pulse-lm-model/renders/before_after_details.png`：左前輪與六活塞卡鉗、座艙側窗、車尾擴散器與 FIA 雨燈特寫對照
- `candidates/pulse-lm-model/renders/before_after_interior.png`：隱藏座艙玻璃之內裝前後對照
- `candidates/pulse-lm-model/renders/before_after_far.png`：far LOD 前 3/4 與側面前後對照

## 誠實列出仍不像真車的地方

1. **車身寬高比例**：PULSE LM 維持原遊戲車身寬度（2269 mm）與車高（1304 mm），比真實 FIA LMH 規則上限（寬 2000 mm、高 1150 mm）更寬且略高；且前後四輪胎寬相同（282 mm），未改成真車前窄後寬配置（因需保留原輪拱與軸距設定）。
2. **座艙側窗下緣與 far 車身折面**：原 `body_shell_paint_m1` 與 `body_canopy_glass_m2` 交界處的鋸齒狀多邊形邊界、以及 far 車身側面的大三角折面源自原車身主網格，尚未重拓撲整個車身外殼。
3. **遊戲內玻璃透明度**：`.blend` / `.glb` 的座艙玻璃已設為半透明可看見新內裝，但遊戲現有 `coach.frag` 對 role 2 採不透明深色反射著色，遊戲內實際是否透視內裝取決於 Dot 後續著色器／整合設定。
4. **前後車牌**：依遊戲格式規格保留前後 `m28` 車牌，但真實 Le Mans 原型賽車沒有街道車牌。

## 未驗收項目（交由 Dot 統一負責）

依 `ACCEPTANCE.md` 分工調整，本里程碑**未執行**以下項目，交由 Dot 接手處理：
1. **第 3 項（輪胎對車身穿模／轉向壓縮掃掠）**：原車四輪下部飾件 m4 與輪胎靜止穿模、最大轉向側向突出仍留待 Dot 統一做工程修正與掃掠驗收。
2. **第 4 項（機械件動態干涉掃掠）**：新輪圈／兩片式煞車碟／六活塞卡鉗與車身的動態壓縮轉向干涉未重跑掃掠。
3. **第 5 項（實車輪拱間隙實測對照）**：尚未取得真實 LMH 車側可量測實照。
4. **第 6 項（實機隔離車庫載入與同角度卡鉗驗證截圖）**：尚未打包進遊戲容器或跑實機瀏覽器截圖，須由 Dot 整合後在車庫驗證近／遠景卡鉗不隨車漆變色、不隨輪組旋轉。
5. **LOD 效能驗收、碰撞物理調整與正式發布**：全數交由 Dot。
