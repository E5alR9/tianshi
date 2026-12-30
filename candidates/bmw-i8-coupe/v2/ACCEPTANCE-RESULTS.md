# BMW i8 Coupé (2014) v2 自驗收結果（依 /workspace/tianshi/ACCEPTANCE.md）

- **車隊編號**：待分配
- **候選分支**：`candidate/bmw-i8-grok`
- **重跑指令**：`bash candidates/bmw-i8-coupe/v2/accept_v2.sh`

| # | 驗收項目 | 狀態 | 實測結果與證據 |
|---|---|---|---|
| 1 | 可重跑（`accept_v2.sh` 重建與交付檔逐位元相同） | **PASS** | `accept_v2.sh` 從 `BMW-i8-original-v1-editable.glb` 重建至暫存目錄並逐位元比對：`near.bin` (`49f8b7dfe0fd8266...`)、`mid.bin` (`a182caf46d03e3cb...`)、`far.bin` (`5af33d15a80a2725...`)、`collision.bin` (`16b23080d6f31430...`) 全數 SHA256 一致。 |
| 2 | 格式（header、groups 0–8、車牌 role 28、uint16、零退化、role 12 規則） | **PASS** | 三級皆 `uint16`（`near` 62,123v / `mid` 40,070v / `far` 25,924v ≤ 65,535）；`groups = [0..8]`；車牌 `role 28` 皆 `8v / 4t`；零法線/退化面/壞索引皆 **0**；`role 12` 僅保留於固定卡鉗 `groups 5–8`（`near` 560t / `mid` 432t / `far` 304t），旋轉件 `groups 1–4` 為 **0**；bbox `4.689 × 2.080(far 1.942) × 1.293 m` 無漂移。 |
| 3 | 輪胎對車身（near/mid/far 四輪，靜止 + `±0.52 rad` Ackermann 掃掠） | **PASS** | 全三級 LOD 一致：前軸可達壓縮 **`64.30 mm`**（較 v1 `+13.30~15.39 mm`）、後軸可達壓縮 **`44.94 mm`**（較 v1 `+8.00~9.12 mm`），全四輪伸展至 `−220.00 mm` 無接觸。詳見 `v2/data/v2_envelope_comparison.csv`。 |
| 4 | 機械件（旋轉件對固定件 0 干涉） | **PASS** | 三級 LOD × 四輪：U 型卡鉗對碟盤最小淨空 **`+3.00 mm`**（0 貫穿頂點，修復 v1 `far` `-3.00 mm` 貫穿）；卡鉗對輪圈徑向淨空前 **`+42.00 mm`** / 後 **`+47.00 mm`**（3D 最小間隙 `44.95–49.79 mm`）；47 件 `I8CH` v2 碰撞外殼對四輪包絡侵入數 = **0**。 |
| 5 | 輪拱真實性（官方規格與工程估計分開、不開高拱口） | **PASS** | `REPORT.md` 第 1 節分開標示官方規格與工程估計並附來源；外觀可見輪拱線最大漂移 **`0.005 mm`**（前 90° 維持 `65.00 mm`、後 90° 維持 `45.00 mm`），僅修整不可見的 `B_ARCH inner return` 與 `C_Undertray`。 |
| 6 | 實機（隔離版遊戲封鎖外部 WS、車庫載入 0 錯誤、前/後/側 + near/far 截圖） | **PASS** | `v2/tools/garage_test_v2.cjs` 在 `/tmp/i8-garage-site` 封鎖所有外部連線與 `wss://tianshi-race-service.qiwai.chatgpt.site/ws`，`near` 與 `far` 皆 **0 error**；截圖確認 `role 12` 橘紅卡鉗不隨車漆變色、不隨輪轉、車牌清晰。見 `v2/images/garage_near_{front,side,rear}.png` 與 `garage_far_front.png`。 |
| 7 | 外觀（同鏡頭同光前後對照圖 ＋ 誠實列舉仍不像真車之處） | **PASS** | 已產出同鏡頭同光前後對照圖 `v2/images/v2_compare_{34_front,side,wheel_closeup}.png` 與包絡圖 `v2_envelope_comparison.png`，並於 `REPORT.md` 第 6 節誠實列出 4 項待 v3 外觀精修之處。 |
| 8 | 範圍（僅推至 `candidate/bmw-i8-grok`，不動 `main`、`gh-pages`、共用物理） | **PASS** | `git status` 與 `git diff main --stat` 僅包含 `candidates/bmw-i8-coupe/` 下檔案，未動任何共用物理、主程式或部署分支。 |
