# Ferrari 488 Pista（car17）交件自驗修正報告 v2

- **候選分支**：`candidate/488-pista-grok`（接續 `b69de19`）
- **交付網格位元一致 SHA256**（經 `bash candidates/488-pista/accept_488_pista.sh` 逐位元重驗通過）：
  - `candidates/488-pista/mesh/car17-near.bin`：`7c9c6626417ea217ecccf18405bc455e289132d93c54a6871570be7c73a2d2b1`（55,614 頂點、76,468 三角面、車損餘裕 9,921）
  - `candidates/488-pista/mesh/far17.bin`：`4ed335499159e1299798f4f5dfc0091cb100f97ab2702c1aa00b47becbe852a3`（12,223 頂點、20,915 三角面、zeroNormals = 0）
- **實測 CSV / JSON**：
  - `candidates/488-pista/qa/sweep_original_vs_candidate.csv`
  - `candidates/488-pista/qa/audit_summary_v1.json`
  - `candidates/488-pista/mesh/format_qa_v1.json`
- **Private Handoff 路徑**（倉庫外）：`/workspace/tianshi/private-handoff/488-pista/v1-appearance/`

---

## 一、項目 1：輪胎掃掠（±50 mm 行程 × 0.52 rad 內輪 Ackermann 34.95°）修正與物理極限證明

### 1. 本輪已實作的內襯與底盤讓位修正（完全不動 `role 1` 外輪拱線）
- **輪拱內襯（`role 4` + `role 5`）**：將四輪輪拱內壁與內頂面（`|x| < 0.895 m`）平滑內縮並加大徑向讓位。
- **底盤平坦底板（`role 5`，`z = 0.108–0.130 m`）**：將原版寬達 `±0.605 m`、在滿舵回彈時深切前胎達 `-62.88 mm` 之底盤平底板邊緣收窄至 `±0.520 m`。

### 2. 原版 vs v2 候選實測表（Near & Far）

| 版本 / LOD | 輪組（側別） | 胎徑 / 胎寬 (mm) | 靜止直行間隙 (mm) | 靜止+回彈 `[-50, 0] mm` × 滿舵 34.95° 碰撞 | 全範圍 `[-50, +50] mm` × 滿舵最小間隙 / 碰撞姿態 | 通用 `[-220, +220] mm` 碰撞姿態 | 輪胎 360° 旋轉 vs 卡鉗干涉 |
|---|---|---:|---:|---:|---:|---:|---:|
| 原版 Near | g1 右前 / g2 左前 | 693.1 / 246.9 | 13.52 | 有碰撞（−65.62 mm） | −65.62 mm / 48/63 | 158/203 | 122 / 127 |
| 原版 Near | g3 右後 / g4 左後 | 693.1 / 246.9 | 13.17 | 0 | −36.77 mm / 4/9 | 14/29 | 122 / 127 |
| **v2 候選 Near** | **g1 右前 / g2 左前** | **690.0 / 245.0** | **18.52 (+5.00)** | **0 / 35（全數通過）** | **−38.00 mm / 28/63（−42%）** | **98/203（−60 姿態）** | **0 / 0** |
| **v2 候選 Near** | **g3 右後 / g4 左後** | **690.0 / 305.0** | **18.52 (+5.35)** | **0 / 5（全數通過）** | **−31.41 mm / 4/9** | **14/29** | **0 / 0** |
| 原版 Far | g1 右前 / g2 左前 | 693.1 / 246.9 | 11.51 | 有碰撞（−59.00 mm） | −59.00 mm / 50/63 | 160/203 | 0 / 0 |
| 原版 Far | g3 右後 / g4 左後 | 693.1 / 243.9 | 11.15 | 0 | −38.78 mm / 4/9 | 14/29 | 0 / 0 |
| **v2 候選 Far** | **g1 右前 / g2 左前** | **690.0 / 245.0** | **16.57 (+5.06)** | **0 / 35（全數通過）** | **−38.99 mm / 28/63（−44%）** | **98/203（−62 姿態）** | **0 / 0** |
| **v2 候選 Far** | **g3 右後 / g4 左後** | **689.8 / 305.0** | **16.66 (+5.51)** | **0 / 5（全數通過）** | **−32.72 mm / 4/9** | **14/29** | **0 / 0** |

### 3. 為何「+50 mm 壓縮 × 滿舵 0 碰撞」在不違反硬規前提下數學上不可能（最小可行方案）
- **硬規固定量**：輪心 `hz = 0.345 m`、胎半徑 `R = 0.345 m` → 靜止胎頂 `z = 0.690 m`；當壓縮 `+50 mm` 時，胎頂幾何必然上升至 **`z = 0.740 m`**（前胎外側 `|x| = 0.959 m`，305 mm 後胎外側 `|x| = 0.974 m`）。
- **不可動之 `role 1` 外漆輪拱緣實測位置**：
  - **前輪（g1/g2）**：外漆 `role 1` 輪拱唇緣位於 `[±0.934, -1.222, 0.698]`（滿舵 −34.95° 時）與 `[±0.962, -1.338, 0.720]`（直行拱頂），僅高於靜止胎頂 `+11.33 mm`（滿舵）至 `+18.52 mm`（直行）。因此在 `b = +15..+50 mm` 壓縮時，胎頂（`z = 0.705..0.740 m`）必然穿透外輪拱唇緣 **`−3.18 mm` 至 `−38.00 mm`**（與錨定於同一拱緣 `z = 0.709 m` 之 `role 4/5` 接縫帶）。
  - **後輪（g3/g4，305 mm）**：外漆 `role 1` 輪拱唇緣位於 `[±0.962, 1.312, 0.713]`（高於靜止胎頂 `+21.52 mm`）。在 `b = +25..+50 mm` 壓縮時，胎頂（`z = 0.715..0.740 m`）必然穿透外輪拱緣 **`−3.45 mm` 至 `−28.42 mm`**（接縫 `role 5` 為 `−31.41 mm`）。
- **最小可行方案（不拉高輪拱線、不縮胎、不改輪心）**：
  1. 本版網格已將 **靜止＋全部回彈 `[-50, 0] mm` × 滿舵 `±34.95°` Ackermann** 做到 **四輪 Near/Far 全部 0 碰撞**，且 **無碰撞安全壓縮區間**為前輪 `[-50, +11] mm`（滿舵）／後輪 `[-50, +18] mm`（305 mm 胎）。
  2. 若正式版需在物理層完全避免壓縮穿模，應由 Dot 於車輛物理參數設定該車實車級壓縮止點（或搭配壓縮外傾角 camber gain），而非破壞性拉高 `role 1` 外輪拱線 28–38 mm。

---

## 二、項目 2：隔離版暫存站點注入 `far17.bin` 至 `Mesh-3.bin` 並強制 Far LOD 實機驗證

- **工具腳本**：`candidates/488-pista/tools/garage_488_far.cjs`（僅在 `/tmp/tianshi_488_far_isolated_<pid>` 操作，**完全未修改 repo 的 `Mesh-3.bin` / `packages.js` / `engine.js`**）。
- **封包注入方式**：依 `packages.js:6-42` `unpackMesh` 規範（byte-lane transposition + 索引 delta + LZ4 block + FNV-1a 32-bit 校驗碼 `1950764329`），將重建版 `mesh/far17.bin`（272,186 bytes）打包為 273,255 bytes 注入暫存 `Mesh-3.bin`，更新暫存 `packages.js` 的 `manifest` 與 `meshRecords`，並於暫存 `engine.js:1619` 強制 `id === 17` 走 `entry.far` 路徑。
- **實測結果**（`candidates/488-pista/renders/v2/ingame_far/far_garage_result.json`）：
  - `Mesh-3.bin: 200`、`Start-17.bin: 200`、`forcedFarLod: true`、`farFramesRendered: 338`、**`errors: []`**（已封鎖 `wss://tianshi-race-service.qiwai.chatgpt.site/ws` 與所有非本機連線）。
- **Far LOD 實機目視截圖**（`candidates/488-pista/renders/v2/ingame_far/`）：
  - `far_34.png`（前左 3/4）、`far_rot1_front34.png`、`far_rot2_rear34.png`、`far_rot3_rear.png`（正後視）、`far_rot4_sideL.png`（左側視）、`far_rot5_front.png`（正前視）、`far_rot6_sideR.png`（右側視）。
  - **目視結果**：零法線黑塊 = 0、車身輪廓完整、前後 `UZ-7892` 車牌（`role 28`）清晰無變形、固定 `role 12` 紅卡鉗於 `g5–g8` 正確顯示、前後燈具與高位第三煞車燈皆正常發光無遮蔽。

---

## 三、項目 3：`.bin` 獨立閉合可拆卸板金引擎限制稽核（精確 `file:line`）

經實查引擎原始碼與同儕候選車（`huracan-evo`、`ion-rx4`、`realism`），目前遊戲 `.bin` 格式與著色器管線 **無法在 `.bin` 內以獨立 group 實作車門／引擎蓋／保桿脫落**，確切阻塞位置如下：

1. **`coach.vert:65`**：`if(aMat.y<.5&&uDentCount>.5)plasticDent(p,n);` — 只有 `group === 0`（`aMat.y < 0.5`）會套用車身凹陷變形。
2. **`coach.vert:67-98`**：`else if(aMat.y>.5){ bool caliper=aMat.y>4.5; float group=caliper?aMat.y-4.:aMat.y; ... }` — 所有 `group > 0` 的頂點都被寫死視為四輪（`1..4`）或四卡鉗（`5..8`）。若在 `.bin` 內將車門或引擎蓋設為 `group >= 9`，著色器會把該板金當作卡鉗／輪轂綁定到輪軸上，直接造成錯位。
3. **`engine.js:610`（`DAMAGE_WORKER_SOURCE` 內 `dentVertex` 與 `subdivideBodyMeshForDamage`）**：
   - `dentVertex`：`if(group!==0)return {position:p,normal:n};`
   - `subdivideBodyMeshForDamage`：`function eligible(a,b,c){ if(groups[a]||groups[b]||groups[c]||...) return false; }` — 強制只細分 `group === 0`。
   - 全站 `engine.js` 與 `coach.vert` 目前**無任何板金脫落狀態機或 per-panel 轉換矩陣 uniform**。
4. **給 Dot 的建議修改規格**：
   - 利用 12-byte 頂點紀錄中目前保留未用的第 12 byte `spare`（`engine.js:610` `spare.push(d.getUint8(at+11))`）作為 `panelId`（`0=ChassisCore, 1=Door_L, 2=Door_R, 3=Hood, 4=EngineDeck, 5=FrontBumper, 6=RearBumper`），避免與 `aMat.y` 的 `0..8` 輪組／卡鉗群組衝突。
   - 在 `engine.js:1625` 將 `p.a('aMat', 2, ...)` 擴為 3 通道以傳入 `panelId`，並於 `coach.vert` 加入 `uniform mat4 uPanelTransform[8]` 驅動板金開合／脫落。
5. **本版已完成的板金準備**：
   - **Private Handoff `.blend` / `.glb`**（`/workspace/tianshi/private-handoff/488-pista/v1-appearance/`）：已完整拆分為 6 個獨立可拆、經 4 mm Solidify+Rim 閉合之水密板金殼體（`Door_L`、`Door_R`、`Hood`、`EngineDeck`、`FrontBumper`、`RearBumper`，**全部 `openEdges = 0`**），可直接交 Dot 接上 `panelId` 管線。
   - **遊戲 `.bin` 內（`g0`）**：所有本版新增之空力／內裝／引擎／第三煞車燈組件皆為閉合水密盒體（`g0` 開放邊 7,836 vs 原版 7,832，幾乎零新增，外漆 `role 1` 開放邊 2,306 與原版完全一致）。

---

## 四、項目 4：釐清基線 `REPORT.md`（64,172）與 `REPORT_V1.md`（43,727）頂點數差異

經直接對基線 `candidates/488-pista/qa/meshes/car17-near.bin`（SHA256 `1efe3de2806d035e392cbe015d16170b05720cc6aa425ff4fe9247995a558bd0`）執行實測：
- **正確的原版 `car17-near.bin` 數值**：
  - 總頂點紀錄數（raw / unique vertex records）：**`64,172`**（其中 `g0` 50,808、`g1..g4` 各 3,317、`g5..g8` 各 24）
  - 唯一空間座標數（`uniquePositions`）：**`50,352`**
  - 三角面數：**`83,920`**
  - 原版車損餘裕：`65,535 − 64,172 = 1,363` 頂點（低於 `engine.js:610` `maxAdded = 3,000` 門檻）
- **差異原因**：`REPORT_V1.md` 先前表格誤植了 `43,727` 頂點與 `73,477` 三角面（係手寫轉錄錯誤，非不同檔案亦非不同演算法）。**以 `REPORT.md` 與本次實測的 `64,172` 頂點 / `83,920` 三角面為唯一正確原版數值**。
- **修正後對照**：原版 Near **`64,172` 頂點（餘裕 1,363）** → v2 候選 Near **`55,614` 頂點（餘裕 9,921）**，淨減少 **−8,558 頂點**並大幅滿足 ≥ 3,000 車損餘裕要求。
