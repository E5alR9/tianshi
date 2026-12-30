# KAIRO S6 TA（車位 20）v4-lamps-seams 燈罩與板縫精修暨獨立板件重切報告

- **車位 / 車名**：正式版車位 `20` — `KAIRO S6 TA`（寬體計時賽版，非普通 S6；ID 不變）
- **候選分支**：`candidate/kairo-s6-ta-grok`（未動 `main`、`gh-pages`、共用物理或共用封包檔 `Start-20.bin` / `Mesh-4.bin` / `packages.js` / `index.html`）
- **對照基準**：`main` `0cea55e2c957999dff603e2108a027ef23e24508`（已核對 `origin/main` `a642bbec9eaf416fc0724ccfe9566509e1285e50` 之 `Start-20.bin` blob `647c4b1f7220...` 與 `Mesh-4.bin` blob `04b2087a54fc...` 100% 相同）
- **執行日期**：2026-12-30（UTC+8）

---

## 1. 本版核心變更與自驗一致性

1. **100% 完整保留 `0cea55e` 精修車身與既有機件（絕不使用舊 source GLB 車身）**：
   - `v4-lamps-seams/car20.bin` 前段 `42,197` 頂點 / `46,192` 面與 `0cea55e near.bin` **逐位元一致**（`base_prefix_byte_identical = true`），完整保留 `0cea55e` 的 21 件 `role 18` 原生座艙內裝、`g1–g8` 輪組／卡鉗、`role 28` 車牌，並於 `g0` 僅附加 **+3,504 個零交疊精修三角形**（總計 `52,709` 頂點 / `49,696` 三角形，`uint16`，保留 `> 12,800` 頂點車損空間）。
   - `far20.bin` 與 `0cea55e far.bin` **100% 逐位元一致**。
2. **實質可見外觀精修（多層燈罩／燈殼 + 貼面式板件接縫）**：
   - **前大燈多層燈組**（絕不遮擋 `role 8` LED 與 `role 13` 琥珀燈）：外框分層燈殼與光學隔片（`role 14` +96t）、雙圓投射燈中空鍍鉻外環（`role 6` +768t）、位於 LED 光束上方 `Z ≥ 0.534 m` 之燻黑上眉燈罩（`role 2` +24t）。
   - **後尾燈多層燈組**（絕不遮擋 `role 9` 尾燈）：貫穿式上下分層外框與雙圓光學隔片（`role 14` +84t）、廠徽兩側雙層鍍鉻光學飾條（`role 6` +48t）、位於尾燈上方 `Z ≥ 0.776 m` 之燻黑上眉燈罩（`role 2` +24t）。
   - **貼面式車身板縫（Panel Gaps / Shutlines）**：直接投影於 `0cea55e` `role 1` 漆面並沿外法線淨偏移 2.8 mm，建立零交疊深色接縫飾條——引擎蓋左右及前緣縫（`role 3` +708t）、左右車門前後直縫與門檻縫（`role 3` +1,032t）、後行李廂蓋接縫（`role 3` +480t）、前後保桿與葉子板分件縫（`role 5` +240t）。
3. **6 件私人可脫落板件直接自 `0cea55e` 精修車身重新切割並通過新版 `ACCEPTANCE.md` 逐片檢查**：
   - 每片獨立匯出為 `panels/<PanelName>.glb`，全數達成：**頂點包絡越界 = 0、異常長邊（> 0.35 m）= 0、非相鄰三角形自交 = 0、開邊 = 0、非流形邊 = 0、退化面 = 0**，並附完整 `pivot` 與 `debris` 元資料（`panels_metadata.json`）。

---

## 2. 逐組與 `g0` 逐 role 比較（`0cea55e` 基準 vs `v4-lamps-seams`）

### 2.1 逐組比較（near）

| 組別 | `0cea55e` 基準（頂點 / 三角形） | `v4-lamps-seams`（頂點 / 三角形） | 差值（頂點 / 三角形） |
|---|---:|---:|---:|
| `g0` | 25,817 / 29,684 | 36,329 / 33,188 | +10,512 / +3,504 |
| `g1` | 3,901 / 3,875 | 3,901 / 3,875 | +0 / +0 |
| `g2` | 3,901 / 3,875 | 3,901 / 3,875 | +0 / +0 |
| `g3` | 3,901 / 3,875 | 3,901 / 3,875 | +0 / +0 |
| `g4` | 3,901 / 3,875 | 3,901 / 3,875 | +0 / +0 |
| `g5` | 194 / 252 | 194 / 252 | +0 / +0 |
| `g6` | 194 / 252 | 194 / 252 | +0 / +0 |
| `g7` | 194 / 252 | 194 / 252 | +0 / +0 |
| `g8` | 194 / 252 | 194 / 252 | +0 / +0 |
| **合計** | **42,197 / 46,192** | **52,709 / 49,696** | **+10,512 / +3,504** |

### 2.2 `g0` 逐 role 比較（驗證為純「基準 + 新增」）

| role | `0cea55e` 基準（頂點 / 三角形） | `v4-lamps-seams`（頂點 / 三角形） | 差值（頂點 / 三角形） |
|---|---:|---:|---:|
| `role 1` | 5,743 / 8,914 | 5,743 / 8,914 | +0 / +0 |
| `role 2` | 1,398 / 1,824 | 1,542 / 1,872 | +144 / +48 |
| `role 3` | 1,124 / 880 | 7,784 / 3,100 | +6,660 / +2,220 |
| `role 4` | 3,550 / 2,840 | 3,550 / 2,840 | +0 / +0 |
| `role 5` | 4,689 / 5,952 | 5,409 / 6,192 | +720 / +240 |
| `role 6` | 1,884 / 2,386 | 4,332 / 3,202 | +2,448 / +816 |
| `role 7` | 2,516 / 2,224 | 2,516 / 2,224 | +0 / +0 |
| `role 8` | 940 / 760 | 940 / 760 | +0 / +0 |
| `role 9` | 1,472 / 1,156 | 1,472 / 1,156 | +0 / +0 |
| `role 12` | 112 / 152 | 112 / 152 | +0 / +0 |
| `role 13` | 16 / 24 | 16 / 24 | +0 / +0 |
| `role 14` | 136 / 114 | 676 / 294 | +540 / +180 |
| `role 16` | 772 / 532 | 772 / 532 | +0 / +0 |
| `role 18` | 712 / 1,340 | 712 / 1,340 | +0 / +0 |
| `role 19` | 210 / 112 | 210 / 112 | +0 / +0 |
| `role 25` | 276 / 260 | 276 / 260 | +0 / +0 |
| `role 27` | 259 / 210 | 259 / 210 | +0 / +0 |
| `role 28` | 8 / 4 | 8 / 4 | +0 / +0 |

### 2.3 新增精修零件清單（BVH 驗證 vs `0cea55e` = 0 交疊、零件互檢 = 0 交疊）

| 新增零件名稱 | 材質 role | 新增三角形數 |
|---|---|---:|
| `Lamp_Front_Housing_Bezel` | role 14 | +96 |
| `Lamp_Front_Chrome_Rings` | role 6 | +768 |
| `Lamp_Front_Smoked_Visor` | role 2 | +24 |
| `Lamp_Rear_Housing_Frame` | role 14 | +84 |
| `Lamp_Rear_Chrome_Trim` | role 6 | +48 |
| `Lamp_Rear_Smoked_Visor` | role 2 | +24 |
| `Seams_Hood` | role 3 | +708 |
| `Seams_Doors` | role 3 | +1,032 |
| `Seams_Trunk` | role 3 | +480 |
| `Seams_Bumpers` | role 5 | +240 |

---

## 3. 6 件獨立板件逐片檢查結果（新版 `ACCEPTANCE.md` 2026-12-30 20:50 + `qa-gate-v2`）

所有板件皆直接切自 `0cea55e` `Body_Main`（`role 1`），單獨匯出至私人目錄 `panels/*.glb` 並由 `panel_check_v4.py` 逐片驗證（完整元資料見 `panels_metadata.json` 與 `v4_panel_check.json`）：

| 板件名稱 | 頂點 / 三角形 | 包絡越界頂點 | 最大邊長（異常數） | 非相鄰自交 | 開邊 / 非流形 / 退化 | Pivot / Debris 質量 | 判定 |
|---|---:|---:|---:|---:|---|---|---|
| `Panel_Door_L` | 398 / 792 | 0 | 0.2276 m (0) | 0 | 0 / 0 / 0 | `[0.96,-0.74,0.52]` / 22 kg | **PASS** |
| `Panel_Door_R` | 398 / 792 | 0 | 0.2276 m (0) | 0 | 0 / 0 / 0 | `[-0.96,-0.74,0.52]` / 22 kg | **PASS** |
| `Panel_Front_Bumper` | 86 / 168 | 0 | 0.237 m (0) | 0 | 0 / 0 / 0 | `[0,-2.18,0.32]` / 9.5 kg | **PASS** |
| `Panel_Hood` | 494 / 984 | 0 | 0.2296 m (0) | 0 | 0 / 0 / 0 | `[0,-0.62,0.8]` / 14.5 kg | **PASS** |
| `Panel_Rear_Bumper` | 110 / 216 | 0 | 0.2375 m (0) | 0 | 0 / 0 / 0 | `[0,2.18,0.42]` / 10.5 kg | **PASS** |
| `Panel_Trunk` | 238 / 472 | 0 | 0.2347 m (0) | 0 | 0 / 0 / 0 | `[0,1.4,0.96]` / 11 kg | **PASS** |

---

## 4. 權威逐姿態動態掃描（7,616 姿態，`0cea55e` vs `v4-lamps-seams`）

- **逐姿態退步數（`v4_hits > orig_hits`）**：**0 / 7,616**
- **16 列彙總退步數**：**0 / 16**
- **玻璃（role 2）vs 內裝（role 18）相交**：**0**
- **新增零件交疊（vs 基準 / 互檢）**：**0 / 0**

| LOD / 模式 / 配對 | 姿態數 | 碰撞姿態數（基準 → v4） | 交錯三角對（基準 → v4） | 逐姿態退步 |
|---|---:|---:|---:|---:|
| `far_classic_caliper_body` | 400 | 94 → **94** | 462 → **462** | **0** |
| `far_classic_rotating_rim_body` | 448 | 448 → **448** | 6,489 → **6,489** | **0** |
| `far_classic_rotating_wheel_caliper` | 448 | 448 → **448** | 12,855 → **12,855** | **0** |
| `far_classic_tire_body` | 448 | 448 → **448** | 123,199 → **123,199** | **0** |
| `far_rigid_caliper_body` | 480 | 64 → **64** | 334 → **334** | **0** |
| `far_rigid_rotating_rim_body` | 528 | 528 → **528** | 70,099 → **70,099** | **0** |
| `far_rigid_rotating_wheel_caliper` | 528 | 528 → **528** | 15,207 → **15,207** | **0** |
| `far_rigid_tire_body` | 528 | 528 → **528** | 183,588 → **183,588** | **0** |
| `near_classic_caliper_body` | 400 | 118 → **118** | 2,926 → **2,926** | **0** |
| `near_classic_rotating_rim_body` | 448 | 448 → **448** | 28,062 → **28,062** | **0** |
| `near_classic_rotating_wheel_caliper` | 448 | 448 → **448** | 93,288 → **93,288** | **0** |
| `near_classic_tire_body` | 448 | 448 → **448** | 202,329 → **202,329** | **0** |
| `near_rigid_caliper_body` | 480 | 104 → **104** | 2,374 → **2,374** | **0** |
| `near_rigid_rotating_rim_body` | 528 | 528 → **528** | 176,179 → **176,179** | **0** |
| `near_rigid_rotating_wheel_caliper` | 528 | 528 → **528** | 110,088 → **110,088** | **0** |
| `near_rigid_tire_body` | 528 | 528 → **528** | 297,696 → **297,696** | **0** |

---

## 5. 共用 QA Gate v2（`/workspace/tianshi/qa-gate-v2/gate.py`，`scope: "body-only"`）

- **統計**：**PASS = 12｜FAIL = 0｜NOT_RUN = 14**
- **已知問題註記**：共用 gate 動態掃描採固定轉向格點，動態驗證權威依據為第 4 節 7,616 姿態完整掃描（±0.52 rad Ackermann、rigid + classic、輪轉 0°/45°/90°，0 退步）；gate 動態掃描項因本機未附鎖定雜湊之 `fleet-specs.json` / `fleet-racing.mjs` 而誠實維持 `NOT_RUN`。

| QA Gate v2 項目 | 結果 | 說明 |
|---|---|---|
| `near_integrity` | **PASS** | actual bytes hash and index layout validated; ordinary near/far remain uint16 |
| `damage_reserve` | **PASS** | near + 3000 <= 65535 |
| `near_format` | **PASS** | format/roles; group0 role12 not blanket banned, baseline and intended accent evidence required |
| `side_axle_mapping` | **PASS** | per vertex wheel and fixed caliper side/axle versus old reference |
| `header_plate` | **PASS** | header and oriented plate 12-byte records unchanged |
| `preserved_rig` | **PASS** | exact oriented nonbody 12-byte geometry, incl. rotors and calipers; full scope may replace assembly, evaluated separately |
| `topology_regression` | **PASS** | position-welded boundary diagnostics; boundary edges may reflect deliberate separate parts |
| `normal_regression` | **PASS** | opposed average normal count; severe separately reported, threshold changes require visual review |
| `panels_closed` | **PASS** | named panel local mesh position-welded topology (0.1mm), not whole-car watertight expectation |
| `far` | **PASS** | body-only exact old far; full semantic baseline roles/ratio, not measured performance |
| `glb` | **NOT_RUN** | runtime_glb not supplied; editable source_glb is not the package contract |
| `source_profile` | **NOT_RUN** | provide reviewed controller and fleet-spec refs; mesh-derived centers are diagnostic only |
| `dynamic_near` | **NOT_RUN** | evidence not supplied |
| `mechanical_nonregression` | **PASS** | all rotating/fixed assembly oriented records exact old; no new internal wheel mechanism; baseline defects remain |
| `absolute_clearance` | **NOT_RUN** | sampled collision evidence missing |
| `dynamic_far` | **NOT_RUN** | evidence not supplied |
| `absolute_far_clearance` | **NOT_RUN** | evidence not supplied |
| `lod_performance` | **NOT_RUN** | evidence not supplied |
| `absolute_mechanical_clearance` | **NOT_RUN** | full scope requires separate complete mechanical data |
| `far_mechanical` | **NOT_RUN** | evidence not supplied |
| `runtime` | **NOT_RUN** | evidence not supplied |
| `far_runtime` | **NOT_RUN** | evidence not supplied |
| `optics` | **NOT_RUN** | evidence not supplied |
| `provenance` | **NOT_RUN** | source, actual license/permission evidence, and reviewer required |
| `visual_review` | **NOT_RUN** | requires human reviewer to inspect matched images and state accept/reject; image hash only proves identity |
| `far_ratio` | **PASS** | far index count / near index count; independent of semantic role failures |

---

## 6. 隔離實機驗證與截圖雜湊 1-to-1 對應（`v4_game_test.cjs`）

- **`pass`**：`true`｜**JS Errors**：`0`｜**HTTP Errors**：`0`｜**WebSocket 阻斷自測（`blockSelfTest`）**：`true`

| 實機對照圖路徑 | 截圖 SHA256 | 拍攝當下實際載入之車模檔案 SHA256 |
|---|---|---|
| `candidates/kairo-s6-ta/v4-lamps-seams/renders/compare_near_v4.png` | `0a071dce3f3dbb36d54bf1c840aefd895deb0bb2ad69037231b973ea5607f2af` | 基準 near: `7f03e8b6634a560e6c3145c65bc90bdbbd242e758a6e475db5d97a90966c18da`<br>候選 near: `3c69ff9d2de0ddc34a9af4686ae66f95b8c346fd88d456054672eefa593402a7` |
| `candidates/kairo-s6-ta/v4-lamps-seams/renders/compare_far_v4.png` | `845af3da5d1e8ab5358cff2cfbf225107f5d8797c8b0142ad0a4ff2eed2fea98` | 基準 far: `2a5b8cecca2e246a772e97622fed26c72a9d785d0f743e8b86f90b8ead8a8fea`<br>候選 far: `2a5b8cecca2e246a772e97622fed26c72a9d785d0f743e8b86f90b8ead8a8fea` |
| `candidates/kairo-s6-ta/v4-lamps-seams/renders/caliper_verify_v4.png` | `96785058188b08c8dff3cec0205cad70f9317bbc39922603436733612d4458cb` | 候選 near: `3c69ff9d2de0ddc34a9af4686ae66f95b8c346fd88d456054672eefa593402a7`<br>候選 far: `2a5b8cecca2e246a772e97622fed26c72a9d785d0f743e8b86f90b8ead8a8fea` |

---

## 7. 尚未解決與誠實揭露事項

1. **`qa-gate-v2` `NOT_RUN` 項目（14 項）**：本機未附帶 `fleet-specs.json` / `fleet-racing.mjs`、`runtime_glb` 封裝合約檔、光學射線證據、LOD 幀率實測與人工審查簽核檔，故上述 14 項誠實維持 `NOT_RUN`（可執行之 12 項全數 **PASS**，**0 FAIL**）。
2. **`far20.bin` 維持與 `0cea55e` 逐位元一致**：遵守 `body-only` 規範並保留 `0cea55e far.bin` 既有 65 個零法線與遠景外觀（遠景燈組於遠距離視覺差異極微，不需改動遠景網格即可維持 0 姿態退步）。
3. **貼面式板縫做法**：在不破壞 `0cea55e` 原車身拓撲的前提下，板縫以 2.8 mm 外法線淨偏移深色飾條呈現，極近距離（< 15 cm）可見微浮起；若未來改為整車重拓撲可再內凹成真溝槽。
4. **原車既有底盤碰撞與板件脫落系統**：`0cea55e` 既有輪組與輪拱極限行程交錯維持不變（v4 與原版 7,616 姿態完全持平，0 退步）；引擎尚無板件脫落系統（屬 Dot 範圍），6 件獨立板件僅存於私人備份。

---

## 8. 私人原檔備份 SHA256（未提交至 Git，位於 `/workspace/tianshi/private-handoff/kairo-s6-ta/v4-lamps-seams/`）

> **私人原檔，未確認公開授權。**

| 檔案 | SHA256 |
|---|---|
| `KAIRO-S6-TA-v4.blend` | `35a61379ea6d8beba5aa38e1adce9fc6ee138b7a55f8e55eb56f4ea584bb5ba8` |
| `KAIRO-S6-TA-v4.glb` | `09c74cf940ceeace124406a2a6cbf99c9ae1c593e1f9128871585e3edfde7019` |
| `README.md` | `448dc203e0b7d44bcb5631bce2e6b04d2b34936634e8f1bbb6e6b9507e19d8f7` |
| `panels/Panel_Hood.glb` | `0a7d6cb07820bdfdb2714cf4cd22d8139a9ca55df0adcbeeb908aab27546802b` |
| `panels/Panel_Door_L.glb` | `f1f7083bf87783575e4591c271216be50b0dcff38bf2120891e0c46168e1b4e9` |
| `panels/Panel_Door_R.glb` | `d47b14c9649292f3312e163d8e541e115dfdd6ab74a2b1413dc08e723616575d` |
| `panels/Panel_Trunk.glb` | `3c666d7b6e44fbdaa9666d8894ced79cba20203e83e4e5aa5640ef4ccbfa1742` |
| `panels/Panel_Front_Bumper.glb` | `78584f0e3f2771d4784083d2af1b443d24c0941dbb9c1dd10a10b103c32733c1` |
| `panels/Panel_Rear_Bumper.glb` | `5c899ef2a6d06700a7d8f93752b7e4c49bf5294aa3ef5e76795177261a3a1672` |

---

## 9. 公開交付檔案完整 SHA256 清單（同 `SHA256SUMS`）

| 檔案（相對儲存庫） | SHA256 |
|---|---|
| `candidates/kairo-s6-ta/tools/build_kairo_s6_ta_v4.py` | `37cc6067c3b44918a14bc1329f5be578190eed50ae34b47c29a8a76c6c712143` |
| `candidates/kairo-s6-ta/tools/panel_check_v4.py` | `c0d653c1e1f64d805cf2959def4c9a236255c4eb9f3138bc80d01ea4b4f3fd5b` |
| `candidates/kairo-s6-ta/tools/v4_game_test.cjs` | `552f518fba8feab60a120d4f9ef227bc4f5346692c83ea73ce3569367cdb7c16` |
| `candidates/kairo-s6-ta/tools/v4_make_sheets.py` | `3f6ea8111a2b74630bc118d8bcd3596f1aa8abccea8ce72966343a15c6f46fb9` |
| `candidates/kairo-s6-ta/tools/verify_v4.py` | `6807e0186af6ae3b017d64e12a0c434403997bd5c80c289be55fcd6d254af42d` |
| `candidates/kairo-s6-ta/v4-lamps-seams/car20.bin` | `3c69ff9d2de0ddc34a9af4686ae66f95b8c346fd88d456054672eefa593402a7` |
| `candidates/kairo-s6-ta/v4-lamps-seams/export_settings.json` | `7eee42b20d26cccbf8803fbd7f69bd978c9b051b16a2dde8962e14215e79dab2` |
| `candidates/kairo-s6-ta/v4-lamps-seams/far20.bin` | `2a5b8cecca2e246a772e97622fed26c72a9d785d0f743e8b86f90b8ead8a8fea` |
| `candidates/kairo-s6-ta/v4-lamps-seams/panels_metadata.json` | `dab157e644b380953142905965af80b4d9f746e6ff2d581d43c0eeb938cb91b2` |
| `candidates/kairo-s6-ta/v4-lamps-seams/qa_gate_v2_manifest.json` | `d49120dc85743b9d826fb2cf2f17b95fa45cf22b404cfe09eb164f7f4158869a` |
| `candidates/kairo-s6-ta/v4-lamps-seams/qa_gate_v2_result.json` | `37a24883b77a7f70708cb05ae8a4efa9dcb177b4647aa6f2a00aa1bc4015f946` |
| `candidates/kairo-s6-ta/v4-lamps-seams/renders/caliper_verify_v4.png` | `96785058188b08c8dff3cec0205cad70f9317bbc39922603436733612d4458cb` |
| `candidates/kairo-s6-ta/v4-lamps-seams/renders/compare_far_v4.png` | `845af3da5d1e8ab5358cff2cfbf225107f5d8797c8b0142ad0a4ff2eed2fea98` |
| `candidates/kairo-s6-ta/v4-lamps-seams/renders/compare_near_v4.png` | `0a071dce3f3dbb36d54bf1c840aefd895deb0bb2ad69037231b973ea5607f2af` |
| `candidates/kairo-s6-ta/v4-lamps-seams/v4_game_test.json` | `8f4907efd0aab7d9beb2601b8e282e088c8f5897b01fd4cd5ad76a70bddff24c` |
| `candidates/kairo-s6-ta/v4-lamps-seams/v4_group_compare.json` | `cc6274eb3cc4700723c926474bad9c8559503a8afe2dffdeea4361efe3d07d9a` |
| `candidates/kairo-s6-ta/v4-lamps-seams/v4_panel_check.json` | `b2271edcb8cb41d19703239ef0c75818e3f2316924b1e430ed0117552cfaf028` |
| `candidates/kairo-s6-ta/v4-lamps-seams/v4_sweep_compare.csv` | `f25f2b8af66e33c7acae34927754bdb87bb93b0b2d78dbc1e8f7aee88507237c` |
| `candidates/kairo-s6-ta/v4-lamps-seams/v4_verify.json` | `3e3734793a8e4b673e95b0911020d504ed1b29f5ce7eafe4710fa4a7ea64d6dc` |
