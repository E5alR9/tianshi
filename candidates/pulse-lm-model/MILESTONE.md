# PULSE LM 主殼體重建與外觀精修里程碑報告

- **車款**：PULSE LM（遊戲編號 8，虛構耐力原型車 / LMH）
- **起點基準**：`candidates/pulse-lm-qa/fixed/car8.bin`（commit `838c862`，基於 main `7104ab9`），並延續前一外觀里程碑 `67f4c5a`
- **工作分支**：`candidate/pulse-lm-grok`（僅變更 `candidates/pulse-lm-model/` 與既有 `candidates/pulse-lm-qa/`，未動 main、gh-pages、共用物理或共用打包檔）
- **引擎座標**：+X 為駕駛左側、−Y 為車頭、+Z 向上；單位公尺

## 里程碑最低限度檢查結果（4 項全數通過）

| 檢查項目 | 結果 | 證據與數據 |
|---|---|---|
| 檔案可開啟與匯出 | **通過** | `pulse_lm_near.blend` 於 Blender 5.3.1 重開成功（59 個網格物件、18 種 PBR 材質）；`pulse_lm_near.glb` 為合法 glTF v2；`bin/car8.bin` 與 `bin/far8.bin` 皆可解析並逐位元 round-trip |
| 格式（第 2 項） | **通過** | header `ax=[1.465, 1.475, 0.360]`、groups `0..8` 齊全、車牌 role 28（8 頂點 / 4 面）逐位元保留；near（62585 頂點 / 87272 面，uint16）與 far（25173 頂點 / 29212 面，uint16 ≤ 65,535）皆為 uint16；零/過短法線 = 0、退化面 = 0、壞索引 = 0；bbox 變化 near `0% / 0% / 0%`、far `0.018% / 0.13% / 0%` |
| role 12 規則 | **通過** | role 12（正式版固定橘紅金屬漆／清漆）僅用於固定卡鉗 group 5–8（near 各 240 面共 960 面；far 各 108 面共 432 面）；旋轉輪組 group 1–4 零使用 role 12（輪心保留 role 3）；發光 role 13 = 0 |
| 範圍（第 8 項） | **通過** | 僅在 `candidate/pulse-lm-grok`，未改動 main、gh-pages、共用物理、`packages.js`、`index.html`、`Start-*.bin` 或 `Mesh-*.bin` |
| 外觀對照圖（第 7 項） | **已產出** | 同鏡頭、同光線對照圖（含對照原始 baseline 與 `67f4c5a`，以及側窗下緣、前輪拱頂部氣流線、座艙罩與 far 側面特寫）見 `renders/` |

## 交付檔案與雜湊

| 檔案 | 用途 | 大小 (Bytes) | SHA256 |
|---|---|---:|---|
| `candidates/pulse-lm-model/pulse_lm_near.blend` | Blender 5.3.1 主殼體重建與 Principled BSDF PBR 檔（壓縮） | 1551399 | `090c9878b26524e6a3ad51a42eec3e3e4fd9a4144b6fd965e4a1f2ebede1de8f` |
| `candidates/pulse-lm-model/pulse_lm_near.glb` | glTF 2.0 / GLB 交換檔（含 PBR 材質與命名零件） | 2003284 | `d00e01802bb0d7409bc52ffa7af24e40679fbc74e788891c6cb85f2094e95384` |
| `candidates/pulse-lm-model/bin/car8.bin` | 遊戲格式 near 網格（62585 頂點 / 87272 面，uint16） | 1274672 | `3007c93a450bc3725316bdf0830183d47d939af2ae84eec65e99b8aa19e69c75` |
| `candidates/pulse-lm-model/bin/far8.bin` | 遊戲格式 far 網格（25173 頂點 / 29212 面，uint16） | 477368 | `5045aa5f01efdaab4f2bfc8898665e07e4b3ebff3e672022180ff8af640ee9ea` |

重現指令（於 repo 根目錄執行）：
```bash
/home/box/.local/bin/blender -b -t 2 --python-exit-code 1 --python candidates/pulse-lm-model/tools/build_pulse_lm.py
/usr/bin/python3 candidates/pulse-lm-model/tools/check_milestone.py
/usr/bin/python3 candidates/pulse-lm-model/tools/render_before_after.py
```

## 本階段主殼體重建內容（near & far）

1. **主車身烤漆殼體重整與連續曲面化（`body_shell_paint_m1`）**：
   - 焊接原本分散的頂點、嚴格鎖定全部四輪輪拱口邊界頂點（半徑 < 0.445 m，不抬高也不擴大任何輪拱口）與外部 bbox 極值頂點（維持近景 0.0% / 0.0% / 0.0% 寬長高不變）。
   - 對前葉子板頂部、肩線、側箱與後輪拱肩部施作保體積 Taubin 曲率平順化（14 輪），並依 38° 特徵折線切分平滑法線，使曲面連續流暢且保留 LMH 空力折線。
2. **前輪拱頂部氣流線整理（`body_carbon_aero_m4`）**：
   - 移除原本突出在前葉子板頂部的鋸齒狀黑色散熱鰭尖刺，平順貼合至連續的葉子板頂弧線，使前輪拱上方呈現 LMH 連貫空力流線，同時完全保留原本輪拱開口線。
3. **LMH 水滴座艙罩與側窗下緣修正（`body_canopy_glass_m2` + `body_canopy_beltline_seal_m4`）**：
   - 將座艙玻璃焊接並進行 1 階 Catmull-Clark 細分與曲率平順化，消除原本大片三角折面，重建為連貫圓滑的 LMH 水滴座艙罩。
   - 將原先在側窗下緣與玻璃斜角穿插造成鋸齒的車漆與膠條微幅內收，並沿細分後玻璃的精確下緣邊界掃掠出服貼的碳纖膠條窗框（`body_canopy_beltline_seal_m4`），消除側窗下緣鋸齒。
4. **far LOD 主殼體從乾淨 near 直接重建（`bin/far8.bin`）**：
   - 捨棄原本材質嚴重互滲、側面皺折分面的舊 `far8.bin` 車身，改由重建後的 near 車身依各材質分件個別減面（`DECIMATE COLLAPSE`）並重算平滑法線，再搭配低面數 far 鍛造輪組與六活塞橘紅卡鉗。
   - 結果：far 頂點數 25173（遠低於 65,535 uint16 上限）、三角形 29212 面，材質邊界銳利無粉黑互滲，車側恢復平滑連續曲面。
5. **延續前階段外觀精修**：保留 5×2 Y 型鍛造中鎖輪圈（輪心 role 3）、兩片式通風煞車碟（role 11）、六活塞固定橘紅卡鉗（role 12，group 5–8）、LMH 內裝座艙、後擴散器直鰭、FIA 中置雨燈與 `m28` 車牌。

## 原始來源、比例參考與授權

- **基礎網格來源**：`E5alR9/tianshi` main `7104ab9` 公開打包資產 `Start-08.bin`（`media/car8.bin`）與 `Mesh-1.bin`（`media/far8.bin`），經 `candidates/pulse-lm-qa/tools/fix_light.py`（`838c862`）輕量修補後作為起點；所有重拓撲與新增幾何由 `tools/build_pulse_lm.py` 原創產生，授權同本專案 repo。
- **真車比例參考（僅供比例對照）**：Toyota GR010 HYBRID（2023 官方規格 4900 / 2000 / 1150 mm，https://toyotagazooracing.com/wec/cars/2023/）、Porsche 963（5100 / 2000 mm，https://en.wikipedia.org/wiki/Porsche_963）。依指示本階段維持 PULSE LM 原外框尺寸不縮放（等 GPT 決定是否縮比例）。

## 前後對照圖（同鏡頭、同光線）

- `candidates/pulse-lm-model/renders/before_after_near.png`：Original Baseline vs `67f4c5a` vs Rebuilt Main Shell（near 前 3/4、側視、後 3/4）
- `candidates/pulse-lm-model/renders/before_after_shell_closeups.png`：`67f4c5a` vs Rebuilt Shell 特寫（側窗下緣、前輪拱頂部氣流線、座艙罩）
- `candidates/pulse-lm-model/renders/before_after_far.png`：Original Far vs `67f4c5a` Far vs Rebuilt Far Shell（far 前 3/4、側視與車側特寫）
- `candidates/pulse-lm-model/renders/before_after_interior.png`：隱藏座艙玻璃之 LMH 內裝前後對照

## 誠實自評：距離真車品質的差距與仍顯不自然之處

- **明顯改善**：far LOD 車側與材質邊界從皺折破損提升至接近 near 水準；座艙罩由分面多邊形變成連續圓滑水滴罩；前葉子板頂部鋸齒尖刺已平順化；側窗下緣鋸齒大幅收斂；輪圈與六活塞卡鉗已達耐力賽視覺層級。
- **仍像遊戲模型／距離真車尚有差距處**：
  1. **整體寬高比例未縮放**：依指示維持原 bbox（寬 2269 mm × 高 1304 mm），仍比真實 FIA LMH（寬 2000 mm × 高 1150 mm）偏寬偏胖，且四輪同寬（282 mm）。
  2. **曲面等級仍受原底網拓撲限制**：本次主殼體是基於原 `car8.bin` 拓撲做焊接、曲率平順化與細分，而非從零以 NURBS/Sub-D 重新鋪設全車流線，因此在極近特寫下（如後引擎蓋進氣罩、車門下方折線與側窗 A 柱接角處的細小收邊）仍可看出原底網的多邊形節奏；側窗下緣封條在 A 柱正下方有一小段垂直細條殘留。
  3. **玻璃透明度受限於共用著色器**：`.blend` / `.glb` 玻璃為半透明，但遊戲共用 `coach.frag` 對 role 2 採不透明反射（本次不改共用著色器）。
  4. **前後車牌**：依遊戲格式保留前後 `m28` 車牌，非真實利曼原型車外觀。

## 零件清單（near，共 59 件 / 87272 面）

| 零件名稱 | Group | Role | 三角形數 |
|---|---:|---|---:|
| `body_aero_diffuser_strakes_m4` | 0 | m4 | 84 |
| `body_canopy_beltline_seal_m4` | 0 | m4 | 3960 |
| `body_canopy_glass_m2` | 0 | m2 | 14424 |
| `body_carbon_aero_m4` | 0 | m4 | 14406 |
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

## 未驗收項目（交由 Dot 統一負責）

依 `ACCEPTANCE.md` 分工調整，以下項目本里程碑未執行，交由 Dot 接手：
1. 第 3 項：輪胎對車身穿模與轉向壓縮掃掠（原四輪下部 m4 飾件穿模與轉向突出）。
2. 第 4 項：機械件動態干涉掃掠。
3. 第 5 項：實車輪拱間隙實測對照。
4. 第 6 項：實機隔離車庫載入、零錯誤檢查與近／遠景卡鉗同角度截圖驗證。
5. LOD 效能驗收、碰撞物理、細部工程修正與正式打包發布。
