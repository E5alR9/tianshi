# 《天駛》引擎材質與寫實度獨立調查（隔離候選版）

本目錄為純隔離候選分支 `candidate/realism-grok`，**未修改 `main` 或 `gh-pages` 的任何正式檔案**。

## 1. 原始碼比對：為何同一台車在 Blender 正常、進遊戲像塑膠？

以 `origin/main` (`dac6cb4`) 的 `engine.js`、`coach.vert`、`coach.frag`、`world.js` 對照 Blender 5.3.1 Principled BSDF（`render_m2.py`）：

| 面向 | 目前遊戲引擎（`engine.js` / `coach.frag`） | Blender Principled BSDF（`render_m2.py`） | 造成「塑膠感」的具體缺漏 |
|---|---|---|---|
| 預設畫質與 PBR 路徑 | `game.js:29` 預設 `quality: 1`（中）；`engine.js:1251` `uPhysical = pref.quality >= 3 ? 1 : 0`；`engine.js:1127` `uCinema = (id === 0)` | 一律完整 Principled BSDF + GGX + 清漆 | 賽道預設畫質（0/1/2）**直接跳過** `coach.frag:421-450` 的 GGX PBR 與 `filmProps()`，退回 `343-417` 的舊式 `pow(alignment, 44/340)` Phong 近似與粗糙 role 合併 |
| Tone Mapping / Gamma | 賽道 `quality < 3` 走 `coach.frag:458` `sqrt(max(linearColor, 0.))`（僅簡易 gamma 2.0 + `0.87` 截頂），跳過 `studioTone()` ACES | AgX / Filmic + 精確 sRGB 轉換 | 高光壓扁發白、暗部反差不足，車身失去金屬漆的階調層次 |
| 車庫 AO 與接觸陰影 | `coach.frag:227` `studioFinish()` 環境漫射為 `base*(.15+.12*max(n.z,0.))`，**完全沒算 `ao`、朝下表面 `occ` 與 `specOcc()`**（僅輪胎 `264` 有微弱高度衰減） | 物理光線反彈自然在輪拱、下巴、裙腳、車底形成深接觸陰影 | 車身下緣、輪拱內側、分流器與胎壁失去暗部支撐，看起來懸空像塑膠玩具 |
| 車庫光色與對比 | `coach.frag:249-252` 四盞區域光**全部偏冷藍白**（`.84,.915,1` / `.8,.91,1` / `.62,.86,1` / `.20,.46,1`） | 暖主光 + 冷補光 + 明確暗面 | 缺乏冷暖色溫對比與「敢於留住陰影」的雕塑感 |
| 清漆與區域光粗糙度 | `coach.frag:195` 車漆 `rough=.22+.13*macro`、`coat=.70`；`257,259` 強制夾高 `ar >= .18`、`clearcoat >= .16`；`230` `sharpTex` mip `.45+1.2*macro` | 車漆 `rough=0.13`、`Coat Weight=1.0`、`Coat Roughness=0.05` | 清漆高光過寬過糊，呈現「蠟質／厚塑膠」而非汽車鏡面金油層 |
| 環境反射動態範圍（IBL） | `engine.js:323` `rgbm = pref.quality >= 3`，`quality=1` 的 `uLocalEnv` 為 8-bit LDR cubemap + box mipmap（`coach.frag:231-232`） | 高動態範圍 HDRI 柔光箱反射 | 柔光箱高光在 cubemap 先被截在 1.0，車身肩線與玻璃缺乏銳利高動態反射帶 |
| 漫射能量守恆 | `coach.frag:227` 未乘 `(1. - metal)`，金屬件仍吃到額外漫射環境光 | 金屬 `diffuse = 0` | 鋁圈與鍍鉻件暗面發灰，不夠像真金屬 |
| Per-Role 材質細分 | `uCinema` 只對 `id===0`（VANTA）開啟；`studioFinish()` `220-223` 與賽道舊路徑 `412-417` 把 `role 3/4/5/14/16/19` 全丟進單一 `else` 塑膠分支；`role=12` 硬編碼成亮紅漆（`186,190`） | 每個部位獨立金屬度、粗糙度、清漆參數 | 碳纖、亮黑飾條、霧黑膠條、門縫凹槽、水箱網、下擾流全部糊成同一種深灰塑膠 |
| 法線人工彎曲 | `coach.frag:282-291` `opticalCorrection` 在舊網格上人工彎曲門板/引擎蓋/玻璃法線 | 真實拓撲法線 | 容易把車身銳利折線（character lines）抹圓 |

## 2. 參考影片三桶拆解與獨立判斷

- **來源**：`https://www.bilibili.com/video/BV1HSSszSEeg/`（標題：《Vibecoding的3D作品为啥一股AI味？》，2026-12-24）
- **驗證範圍誠實說明**：Bilibili 對本機 `yt-dlp` 與 `curl` 回傳 `HTTP 412` 安全風控，無法在本機直接下載影片抽幀或跑語音轉錄；目前僅能透過網頁擷取確認標題、發布時間與作者簡介（「模型，一个面都没加」「真实世界留下的痕迹，和敢于留住阴影的光」「两处源码改动」），並結合使用者轉述之技術要點進行獨立工程拆解。

| 分桶 | 技術項目 | 對《天駛》的獨立判斷與優先級 |
|---|---|---|
| **模型（Model）** | 不加面數前提下的分區拓撲、銳利折線（crease/bevel）、正確法線與零件分色（`role` / GLB 材質槽分開） | **中優先（針對車身方正車款如 M2）**：現行 ORBIT Z 幾何已夠用，但 shader 沒把材質拉開；真正像塑膠的主因不在面數不夠 |
| **材質（Material）** | Per-part PBR（車漆/碳纖/金屬/橡膠/玻璃/燈具分開）、真實尺度磨損/接縫暗化/輪胎肩部胎痕（非均勻全車噪點） | **高優先（立竿見影）**：目前 `role 3/4/5/14/16/19` 全混成一種深灰塑膠，分開 PBR 參數就能立刻拉出零件層次 |
| **引擎（Engine / Shader）** | 預設畫質即啟用線性空間 + ACES Filmic、GGX + Schlick Fresnel + 銳利清漆、物理接觸暗化/AO（敢留陰影）、暖主光/冷補光對比、HDR 環境反射峰值 | **最高優先（第一瓶頸）**：不改任何車模即可讓全車隊脫離塑膠感，且 WebGL1 額外開銷極低 |

## 3. 隔離 A/B 實測結果（ORBIT Z / Car 9，預設畫質 `quality=1`）

- **A（原版）**：`main` (`dac6cb4`) 的 `coach.frag`
- **B（候選版）**：`candidates/realism/coach.frag`（僅修改 `coach.frag` 複本，不動 `engine.js` 與任何幾何/鏡頭/HUD）
  - 新增 `candidateRolePBR()` 供全車系使用（車漆、玻璃、碳纖 `role=3`、複材 `4`、膠條 `5`、拋光鋁 `6`、鑄鋁 `7/27`、輪胎 `10`、卡鉗 `11`、門縫/水箱網/擴散器 `14/16/19`、飾徽 `20/26`）。
  - `studioFinish()` 補上垂直 AO + 朝下接觸暗化 `occ` + `specOcc()`、金屬漫射歸零 `(1.-metal)`、暖主光/冷補光色溫對比、銳利清漆（`coatR >= 0.055`、`sharpTex` mip `0.08`）與 8-bit LDR cubemap 柔光箱峰值補償。
  - 賽道 `onRoad` 不再對 `quality < 3` 跳過 GGX + 清漆 + `studioTone()` ACES。
- **重現方式**：`node candidates/realism/ab_capture.mjs`（本機啟動臨時 HTTP 伺服器，攔截 `/coach.frag` 切換 A/B，封鎖 `wss://tianshi-race-service.qiwai.chatgpt.site/ws`，鎖定 `car=9, quality=1, plate="ORBIT-Z"` 與相同 `yaw`/`garageZoom`）。
- **對照圖**：
  - `candidates/realism/renders/orbitz_q1_front34_AB.png`
  - `candidates/realism/renders/orbitz_q1_rear34_AB.png`
  - `candidates/realism/renders/orbitz_q1_closeup_AB.png`

## 4. 建議的 Per-Part PBR 材質清單（GLB 獨立保存 ↔ 遊戲 `role` 相容對照）

| GLB 獨立材質名 | 對應相容 `role` | Base Color (sRGB) | Metallic | Roughness | Clearcoat / Coat Rough | 備註 |
|---|---|---|---|---|---|---|
| `mat_paint_body` | `1` | 使用者選色（線性化） | `0.35–0.40` | `0.14–0.18` | `0.95 / 0.05` | 車漆金油層；僅下裙腳加微幅路面灰塵 |
| `mat_carbon_weave` | `3` | `#181b1f`（含斜紋微調） | `0.14` | `0.22–0.28` | `0.68 / 0.08` | GLB 內與亮黑飾條分開保存，匯出暫映 `role=3` |
| `mat_gloss_black_trim` | `3` | `#121417` | `0.10` | `0.14` | `0.85 / 0.06` | 窗框/Shadowline 亮黑件 |
| `mat_composite_matte` | `4` | `#22252a` | `0.10` | `0.42` | `0.0` | 結構件、進氣導片 |
| `mat_rubber_seal` | `5` | `#121315` | `0.00` | `0.74` | `0.0` | 窗框膠條、輪拱內襯 |
| `mat_chrome_polished` | `6` | `#c2c8cf` | `0.96` | `0.12` | `0.0` | 鍍鉻排氣尾管、鑽石切削輪圈面 |
| `mat_alloy_cast` | `7` / `27` | `#6e737a` | `0.88` | `0.22` | `0.12 / 0.15` | 鑄鋁輪圈、煞車碟盤（含車削紋） |
| `mat_glass_tinted` | `2` / `15` / `22` | `#0a1018` | `0.00` | `0.055` | `0.85 / 0.04` | IOR 1.5 雙介面 `paneFresnel`；有內裝時用 `uExtBlend` |
| `mat_tire_rubber` | `10` | `#17191c` | `0.00` | `0.76` | `0.0` | `F0=0.022`，胎肩/胎紋微幅粗糙度與色調差 |
| `mat_caliper_paint` | `11` | 依車款（如 M 藍/銀灰） | `0.72` | `0.28` | `0.60 / 0.08` | 避免誤用 `role=12`（引擎內舊車紅漆相容位） |
| `mat_recess_grille` | `14` / `16` / `19` | `#0c0e11`–`#171a1e` | `0.06–0.10` | `0.52–0.62` | `0.0` | 門縫、水箱護罩、下擾流，負責留住深陰影 |
| `mat_light_drl / tail / amber` | `8` / `9` / `13` | 燈色 | `0.05` | `0.10–0.16` | `0.60 / 0.06` | 獨立自發光（煞車連動 `uWheel.y`） |
