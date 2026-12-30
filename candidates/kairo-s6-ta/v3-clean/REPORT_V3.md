# KAIRO S6 TA（車位 20）v3-clean 基準對齊、零退步與共用 QA Gate v2 報告

- **車位 / 車名**：正式版車位 `20` — `KAIRO S6 TA`（寬體計時賽版，非普通 S6；ID 不變）
- **候選分支**：`candidate/kairo-s6-ta-grok`（未動 `main`、`gh-pages`、共用物理或共用封包檔 `Start-20.bin` / `Mesh-4.bin` / `packages.js` / `index.html`）
- **對照基準**：`main` commit `0cea55e2c957999dff603e2108a027ef23e24508`（已重新擷取 `Start-20.bin` 7,262,936 bytes 與 `Mesh-4.bin`）
- **執行日期**：2026-12-30（UTC+8）

---

## 1. 依 GPT 四點意見之修正總覽

1. **對齊新基準 `main 0cea55e`**：重新自 `0cea55e` 擷取基準 `near.bin`（42,197 頂點 / 46,192 面，SHA256 `7f03e8b6634a560e6c3145c65bc90bdbbd242e758a6e475db5d97a90966c18da`）與 `far.bin`（7,258 頂點 / 12,425 面，SHA256 `2a5b8cecca2e246a772e97622fed26c72a9d785d0f743e8b86f90b8ead8a8fea`），並以該基準重跑全部原版量測。
2. **全部 7,616 筆逐姿態零退步（0 poses worse than original）**：
   - `car20.bin` 完整保留 `0cea55e` 原版 `g1–g8` 輪組（輪胎、輪圈、煞車盤、卡鉗）與車牌 `role 28` 12-byte 紀錄**逐位元一致**，僅對 `g0` 套用位於座艙淨空帶內、絕不進入輪拱掃描包絡之零交疊原創賽車內裝（BVH 全對交疊數 = **0**；玻璃 vs 內裝 = **0**）。
   - `far20.bin` 與 `0cea55e` `far.bin` **100% 逐位元一致**（SHA256 `2a5b8cecca2e246a772e97622fed26c72a9d785d0f743e8b86f90b8ead8a8fea`）。
3. **修復 6 件私人獨立板件之非流形邊（0 non-manifold, closed）**：於 Solidify（4 mm）前針對私人板件 patch 執行接縫焊接、移除退化與多面共邊並重算一致法線；匯出後以 `/workspace/tianshi/qa-gate-v2/gate.py` `panel_check`（0.1 mm 焊接）驗證，全部 6 件均為 `boundary=0, nonmanifold=0, same_direction_twice=0, degenerate=0`（**PASS**）。
4. **檔案、報告與實機截圖雜湊 1-to-1 對應**：實機測試腳本 `v3_game_test.cjs` 於載入時直接計算並寫入 `v3_game_test.json` 的 `loadedSha256`，每張實機截圖皆以該雜湊檔案現場拍攝並於標題及下表標註。

---

## 2. 資產頂點／面數與 SHA256（1-to-1 對應）

### 2.1 遊戲二進位檔（基準 `0cea55e` vs 候選 `v3-clean`）

| 資產 | 大小 (bytes) | 頂點數 | 三角形數 | 索引型別 | SHA256 |
|---|---:|---:|---:|---|---|
| 基準 `0cea55e near.bin` | 783,536 | 42,197 | 46,192 | `uint16` | `7f03e8b6634a560e6c3145c65bc90bdbbd242e758a6e475db5d97a90966c18da` |
| **候選 `v3-clean/car20.bin`** | **770,756** | **42,238** | **43,980** | `uint16` | `fd3669006579d887cd8dbe73f7b4dd48008207fd0c9b34b342914e30fef8af38` |
| 基準 `0cea55e far.bin` | 161,666 | 7,258 | 12,425 | `uint16` | `2a5b8cecca2e246a772e97622fed26c72a9d785d0f743e8b86f90b8ead8a8fea` |
| **候選 `v3-clean/far20.bin`** | **161,666** | **7,258** | **12,425** | `uint16` | `2a5b8cecca2e246a772e97622fed26c72a9d785d0f743e8b86f90b8ead8a8fea` |

### 2.2 私人原檔備份（未提交至 Git，位於 `/workspace/tianshi/private-handoff/kairo-s6-ta/v3-clean/`）

> **私人原檔，未確認公開授權。**

| 檔案名稱 | SHA256 |
|---|---|
| `KAIRO-S6-TA-v3.blend` | `5e92b66343bd55d6695dfc0d290ca9a4822c1b2825997cb8fc75c974fdc0aa55` |
| `KAIRO-S6-TA-v3.glb` | `292e9276958f93eb9ca079f4d18f77d854ed93b0ec26fe395b7d9998f548ba95` |
| `README.md` | `035ab5885bd63008e0f080cf12461bfee9bf087967e1daf23fa8c93773669b95` |

### 2.3 6 件私人獨立板件流形檢測（`qa-gate-v2` `panel_check` 0.1 mm 焊接）

| 板件名稱 | 三角面數 | boundary | nonmanifold | same_direction_twice | degenerate | 判定 |
|---|---:|---:|---:|---:|---:|---|
| `Panel_Door_L` | 552 | 0 | 0 | 0 | 0 | **PASS** |
| `Panel_Door_R` | 552 | 0 | 0 | 0 | 0 | **PASS** |
| `Panel_Front_Bumper` | 572 | 0 | 0 | 0 | 0 | **PASS** |
| `Panel_Hood` | 1084 | 0 | 0 | 0 | 0 | **PASS** |
| `Panel_Rear_Bumper` | 976 | 0 | 0 | 0 | 0 | **PASS** |
| `Panel_Trunk` | 612 | 0 | 0 | 0 | 0 | **PASS** |

---

## 3. 權威逐姿態動態掃描對照（`0cea55e` vs `v3-clean`，共 7,616 姿態）

使用 `candidates/kairo-s6-ta/tools/sweep.py` + `geometry.c` 實測轉向（±0.52 rad Ackermann）、懸吊行程（`rigid` + `classic`）與輪胎旋轉（0°/45°/90°）；完整逐姿態資料見 `v3_sweep_compare.csv`。

- **逐姿態退步數（`v3_hits > orig_hits`）**：**0 / 7,616**（0%）
- **16 列彙總退步數**：**0 / 16**

| LOD / 模式 / 配對 | 測試姿態數 | 碰撞姿態數（原版 → v3） | 交錯三角對總數（原版 → v3） | 逐姿態退步數 |
|---|---:|---:|---:|---:|
| `near / classic / tire_body` | 448 | 448 → **448** | 202,329 → **202,329** | **0** |
| `near / classic / rotating_rim_body` | 448 | 448 → **448** | 28,062 → **28,062** | **0** |
| `near / classic / rotating_wheel_caliper` | 448 | 448 → **448** | 93,288 → **93,288** | **0** |
| `near / classic / caliper_body` | 400 | 118 → **118** | 2,926 → **2,926** | **0** |
| `near / rigid / tire_body` | 528 | 528 → **528** | 297,696 → **297,696** | **0** |
| `near / rigid / rotating_rim_body` | 528 | 528 → **528** | 176,179 → **176,179** | **0** |
| `near / rigid / rotating_wheel_caliper` | 528 | 528 → **528** | 110,088 → **110,088** | **0** |
| `near / rigid / caliper_body` | 480 | 104 → **104** | 2,374 → **2,374** | **0** |
| `far / classic / tire_body` | 448 | 448 → **448** | 123,199 → **123,199** | **0** |
| `far / classic / rotating_rim_body` | 448 | 448 → **448** | 6,489 → **6,489** | **0** |
| `far / classic / rotating_wheel_caliper` | 448 | 448 → **448** | 12,855 → **12,855** | **0** |
| `far / classic / caliper_body` | 400 | 94 → **94** | 462 → **462** | **0** |
| `far / rigid / tire_body` | 528 | 528 → **528** | 183,588 → **183,588** | **0** |
| `far / rigid / rotating_rim_body` | 528 | 528 → **528** | 70,099 → **70,099** | **0** |
| `far / rigid / rotating_wheel_caliper` | 528 | 528 → **528** | 15,207 → **15,207** | **0** |
| `far / rigid / caliper_body` | 480 | 64 → **64** | 334 → **334** | **0** |

---

## 4. 共用 QA Gate v2（`/workspace/tianshi/qa-gate-v2/gate.py`）實測結果

- **Manifest**：`candidates/kairo-s6-ta/v3-clean/qa_gate_v2_manifest.json`（`scope: "body-only"`）
- **原始輸出**：`candidates/kairo-s6-ta/v3-clean/qa_gate_v2_result.json`
- **統計**：**PASS = 12｜FAIL = 0｜NOT_RUN = 14**（總結狀態為 `NOT_RUN`，因本機環境未附帶該 gate 鎖定雜湊之 `fleet-specs.json` / `fleet-racing.mjs`、`runtime_glb` 與人工審查簽核檔）
- **已知問題註記**：共用 gate 的動態掃描採用固定轉向格點，動態掃描權威依據為第 3 節逐姿態掃描（±0.52 rad、rigid + classic、輪轉 0°/45°/90°，7,616 姿態 0 退步）；gate 本身掃描項因缺少 `fleet-specs.json` / `fleet-racing.mjs` 誠實標記為 `NOT_RUN`。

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

## 5. 遊戲實景隔離驗證與截圖雜湊對應（`v3_game_test.cjs`）

於本機隔離車庫載入 `0cea55e` 基準與 `v3-clean` 候選二進位檔，阻斷所有外部網路與 WebSocket（`blockSelfTest: true`）：
- **JS Errors**：`0`｜**HTTP Errors**：`0`｜**`pass`**：`true`

| 實機對照圖路徑 | 截圖圖片 SHA256 | 拍攝當下實際載入之車模檔案 SHA256 |
|---|---|---|
| `candidates/kairo-s6-ta/v3-clean/renders/compare_near_v3.png` | `787b712a61be12cec89763eacbb4a632a4e88fc4c7ef9ee46aaa3227a5998e6f` | 基準 near: `7f03e8b6634a560e6c3145c65bc90bdbbd242e758a6e475db5d97a90966c18da`<br>候選 near: `fd3669006579d887cd8dbe73f7b4dd48008207fd0c9b34b342914e30fef8af38` |
| `candidates/kairo-s6-ta/v3-clean/renders/compare_far_v3.png` | `0f826e1857d0c02f662ae342575fa18267e830c85ad3a5999b715c71ec0745fb` | 基準 far: `2a5b8cecca2e246a772e97622fed26c72a9d785d0f743e8b86f90b8ead8a8fea`<br>候選 far: `2a5b8cecca2e246a772e97622fed26c72a9d785d0f743e8b86f90b8ead8a8fea` |
| `candidates/kairo-s6-ta/v3-clean/renders/caliper_verify_v3.png` | `888bd5c372b15d00f3d5e917519b795bfbb0fb5470df206b5524aa035416a656` | 候選 near: `fd3669006579d887cd8dbe73f7b4dd48008207fd0c9b34b342914e30fef8af38`<br>候選 far: `2a5b8cecca2e246a772e97622fed26c72a9d785d0f743e8b86f90b8ead8a8fea` |

---

## 6. 尚未解決與誠實揭露事項

1. **`qa-gate-v2` `NOT_RUN` 項目（14 項）**：本機未附帶該 gate 鎖定雜湊之 `fleet-specs.json` 與 `fleet-racing.mjs`、`runtime_glb` 10-child 封裝合約檔、光學前向射線證據、LOD 幀率實測與人工視覺／授權簽核檔，故上述 14 項誠實維持 `NOT_RUN`（12 項可執行檢查全數 **PASS**，**0 FAIL**）。
2. **`0cea55e far.bin` 既有 65 零法線**：為遵守 `body-only` 範疇下 `far20.bin` 與 `0cea55e` `far.bin` 逐位元一致（`qa-gate-v2` `far` 檢查要求 `same_far == true`）且保證遠景 0 姿態退步，`v3-clean/far20.bin` 完整沿用 `0cea55e` 原版 `far.bin`，故保留原版既有的 65 個零法線（若日後改走 `full` 範疇可再替換為僅修法線版本）。
3. **原車既有底盤碰撞**：`0cea55e` 原車輪組與輪拱內襯在極限行程下既有交錯未刻意改變原車機械件；v3 確保全部 7,616 姿態與 `0cea55e` 完全持平（0 退步）。
4. **獨立板件脫落機制**：引擎尚無脫落系統（屬 Dot 範圍），6 件 0-nonmanifold 封閉獨立板件僅存於私人 `.blend` / `.glb`。

---

## 7. 公開交付檔案完整 SHA256 清單（同 `SHA256SUMS`）

| 檔案（相對儲存庫） | SHA256 |
|---|---|
| `candidates/kairo-s6-ta/tools/build_kairo_s6_ta_v3.py` | `b278018600eedb37baeb6ac7fbd6895d2a73cb0c35f5de56bbfbbff40fef17c5` |
| `candidates/kairo-s6-ta/tools/v3_game_test.cjs` | `a16cbff7b27ccf33f252ddb9bca3aa5d428d75e7a35bd350282a4a00202fd2bb` |
| `candidates/kairo-s6-ta/tools/verify_v3.py` | `fd49850c0cd8ad071f7572482d1f7229cd8c7fb1f673910e6f8b6cc49bb7cbe8` |
| `candidates/kairo-s6-ta/v3-clean/car20.bin` | `fd3669006579d887cd8dbe73f7b4dd48008207fd0c9b34b342914e30fef8af38` |
| `candidates/kairo-s6-ta/v3-clean/export_settings.json` | `fadac61bae9d2d8b44e2a0b374a76bcd35dba993d5e4ef4382571a0c51e74b67` |
| `candidates/kairo-s6-ta/v3-clean/far20.bin` | `2a5b8cecca2e246a772e97622fed26c72a9d785d0f743e8b86f90b8ead8a8fea` |
| `candidates/kairo-s6-ta/v3-clean/qa_gate_v2_manifest.json` | `bebd18c8d5aeda1105d6ac426ea81176bcdd434691d97708691cdb1762f40e9d` |
| `candidates/kairo-s6-ta/v3-clean/qa_gate_v2_result.json` | `2c4e210593581bae9db9e26273e959ce9e5c48f97a3a406048196e148785c16b` |
| `candidates/kairo-s6-ta/v3-clean/renders/caliper_verify_v3.png` | `888bd5c372b15d00f3d5e917519b795bfbb0fb5470df206b5524aa035416a656` |
| `candidates/kairo-s6-ta/v3-clean/renders/compare_far_v3.png` | `0f826e1857d0c02f662ae342575fa18267e830c85ad3a5999b715c71ec0745fb` |
| `candidates/kairo-s6-ta/v3-clean/renders/compare_near_v3.png` | `787b712a61be12cec89763eacbb4a632a4e88fc4c7ef9ee46aaa3227a5998e6f` |
| `candidates/kairo-s6-ta/v3-clean/v3_game_test.json` | `a6b375c6f8674c0a2bc044eeced559766e8b44657cdaaa5565c9e6cf8d943ada` |
| `candidates/kairo-s6-ta/v3-clean/v3_sweep_compare.csv` | `7b09830863b78b791bf7ebdb265c0b9cc988fc796ad69d3cf13abb4ded25976d` |
| `candidates/kairo-s6-ta/v3-clean/v3_verify.json` | `d916accd7c329495096e300a2730027649416552de7b0ae72823f1a45e6d94f3` |
