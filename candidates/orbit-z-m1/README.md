# ORBIT Z 美觀建模里程碑一（m1）：role 12 修正，near + far

分支 `candidate/orbit-z-grok`，只新增 `candidates/orbit-z-m1/`。沒有動 main、gh-pages、共用物理或共用打包檔，沒有上線。
依分工調整，這次只做美觀；穿模、輪組掃掠、碰撞、LOD 效能都沒有跑，交給 Dot。

## 交付檔

| 檔案 | 來源 | sha256 |
|---|---|---|
| `car9_m1_near.bin` | v10 近景 `candidates/orbit-z-v10/car9_v10_near.bin`（614631d，sha256 `c5ae6fb5…42592`） | `7015c1e39f0bcea3f0e357a9485fef81dab3238095a489b8f3eeae10403305fd` |
> **備註（私人原檔移出）**：m1 的 `.blend` 與 `.glb` 已移至 `/workspace/tianshi/private-handoff/orbit-z/m1/`（標註：私人原檔，未確認公開授權），並以新 commit 自公開分支移除（未改寫歷史）；`accept_m1.sh` 已改為讀取 `PRIV_M1` 私人路徑。

| `orbit-z_m1_near.glb`（已移至私人目錄） | 由上面的 bin 以 `tools/bin2glb.mjs` 匯出 | `c83bc88fab2b0a358a4089bcff31230b55a7a49af64084dca64f9c11321c2ada` |
| `orbit-z_m1_near.blend` | 由 GLB 匯入 Blender 5.3.1 存檔（`tools/glb2blend.py`） | `bc61609de15768db5e5b23f459d4836f5669634504097a2b4192f02c0e53c231` |
| `far9_m1_far.bin` | v10b 遠景 `candidates/orbit-z-v10b/far/far9_v10_far.bin`（d0e2a6f，sha256 `7ba1edd2…ef449`） | `00b60c9c746761d97b556f27c7ed11075c8b84b0151f757f138c279b1b0b8201` |
| `orbit-z_m1_far.glb` | 由上面的 bin 匯出 | `ee9b8b473a7c3b76739ef3faa5a5a5ac2c2be19a86c2109c9d21bb5e1928553e` |
| `orbit-z_m1_far.blend` | 由 GLB 匯入 Blender 存檔 | `a5cfdff0354e7c2dc625479cfa4ab218bfe858e394aae4120db59cb7c4f0e74d` |

.blend 由 Blender 寫入，內含時間資訊，重存不會逐位元相同；bin 與 GLB 可由 `accept_m1.sh` 逐位元重建。

## role 12 修正內容

role 12 是固定的橘紅金屬漆，本身合法。只改旋轉輪組 group 1–4 上誤用的 role 12（輪心蓋），改成該輪圈本體最常用的現有材質。輪圈本體的統計排除輪胎 m10、胎側 m5 和 role 12 本身；near 與 far 每個輪組最多的都是 m7（alloy）。沒有用 role 9 或 role 13，沒有新增材質，主車漆 role 1 不變。固定卡鉗 group 5–8 的 role 12 保留。只改頂點的材質 byte（每頂點第 9 byte），位置、法線、群組、索引都沒動。

| LOD | 群組 | 修正前 role 12 頂點 / 三角形 | 處理 | 修正後 |
|---|---|---|---|---|
| near | g1 前左輪（旋轉） | 60 / 80，輪心半徑 0.0004–0.0423 m | m12 → m7 | 0 |
| near | g2 前右輪（旋轉） | 60 / 80 | m12 → m7 | 0 |
| near | g3 後左輪（旋轉） | 60 / 80 | m12 → m7 | 0 |
| near | g4 後右輪（旋轉） | 60 / 80 | m12 → m7 | 0 |
| near | g5–g8 固定卡鉗 | 各 24 / 12 | 保留 | 各 24 / 12 |
| near | g0 車身 | 0 | — | 0 |
| far | g1 前左輪（旋轉） | 8 / 12，輪心半徑 0.0085–0.0396 m | m12 → m7 | 0 |
| far | g2 前右輪（旋轉） | 8 / 12 | m12 → m7 | 0 |
| far | g3 後左輪（旋轉） | 4 / 2，輪心半徑 0.0120–0.0429 m | m12 → m7 | 0 |
| far | g4 後右輪（旋轉） | 4 / 2 | m12 → m7 | 0 |
| far | g5、g6 前固定卡鉗 | 各 4 / 4 | 保留 | 各 4 / 4 |
| far | g7、g8 後固定卡鉗 | 各 8 / 12 | 保留 | 各 8 / 12 |
| far | g0 車身 | 0 | — | 0 |

near 共改 240 個頂點（240 bytes），far 共改 24 個頂點（24 bytes）。這些 role 12 頂點沒有和其他材質的三角形共用。
遊戲的自訂輪圈會換掉 group 1–4 上材質 6、7、4、12 的三角形（`engine.js` `buildCustomRimGeometry`），所以改成 m7 後輪心蓋仍會跟著自訂輪圈一起被換掉。
原色紅色安全帶等沒有 role 12，未動。

### 遠景稽核紀錄
- 614631d 已提交的舊遠景 `candidates/orbit-z-v10/far9_v10_far.bin`（sha256 `2bafbc27…be49`，與 v9 遠景相同）：role 12 分布和 v10b 遠景相同（g1/g2 各 8、g3/g4 各 4、g5/g6 各 4、g7/g8 各 8，共 48 頂點）。見 `audit_far_committed.json`。這份已被 v10b 取代，沒有修改。
- d0e2a6f 的 v10b 遠景：同樣 48 個 role 12 頂點，見 `audit_far_v10b.json`。v10b 的 NOTES 寫「role 12 只出現在旋轉件 groups 1–8」，但 group 5–8 是固定卡鉗，不是旋轉件；其中 24 個在 g1–g4 旋轉輪組，屬誤用，另外 24 個在 g5–g8 固定卡鉗，屬合法。

## 最低限度檢查（`bash accept_m1.sh`，輸出見 `accept_run.log`）

| 項目 | near | far |
|---|---|---|
| 1 可重跑：從來源重建 bin | NEAR_REBUILD_IDENTICAL | FAR_REBUILD_IDENTICAL |
| 1b GLB 重新匯出逐位元相同 | 相同 | 相同 |
| 檔案能開：.blend 在 Blender 開啟 | 48 個網格物件，wheel_*__m12 物件 0，caliper_*__m12 物件 4 | 44 個網格物件，wheel_*__m12 物件 0，caliper_*__m12 物件 4 |
| 2 header ax | [1.446, 1.436, 0.372] 相同 | [1.446, 1.436, 0.372] 相同 |
| 2 groups | 0..8 | 0..8 |
| 2 車牌 role 28 | 8 頂點 / 4 面，與來源相同 | 8 頂點 / 4 面，與來源相同 |
| 2 bbox 變化 | 0% | 0% |
| 2 頂點 / 三角形 | 65,256 / 91,777 | 16,255 / 18,378 |
| 2 索引 | uint16，最大索引 65,255，距 65,535 還有 280 | uint16，最大索引 16,254，≤ 65,535 |
| 2 零法線 / 退化面 / 壞索引 | 0 / 0 / 0 | 0 / 0 / 0 |
| role 12 規則 | 通過 | 通過 |
| 8 範圍 | 只新增 candidates/orbit-z-m1/ | 同左 |

near 的 65,256 個儲存頂點中，位置唯一的有 55,630 個，完整頂點紀錄唯一的有 64,819 個；數量沒有增加，仍在 uint16 範圍內，不需要 uint32 fallback。
3–6 項（穿模與掃掠、機械件、輪拱真實性、實機）依分工不在這裡做。

## 第 7 項：前後對照圖（同鏡頭、同燈光）

`renders/` 內，左＝修改前、右＝修改後。near 的修改前是 v10 近景，far 的修改前是 v10b 遠景。
- near：`compare_front34.png`、`compare_rear34.png`、`compare_side.png`、`compare_wheel_front.png`、`compare_wheel_rear.png`、`compare_wheel_front_left.png`、`compare_hub_front.png`、`compare_hubaxial_FL.png`、`compare_hubaxial_FR.png`、`compare_hubaxial_RL.png`
- far：同上各視角，檔名加 `far_`，例如 `compare_far_hubaxial_RL.png`
- 另外有單張 `before_*.png`、`after_*.png`。

看到的結果：near 輪心外圈原本的橘色環改成銀色輪圈材質，四個固定卡鉗仍是橘色。far 的輪心蓋很小，而且被輪輻擋住，只有左後輪正面特寫 `compare_far_hubaxial_RL.png` 看得到原本的橘色小點消失；其他 far 視角幾乎看不出差別（像素差只有個位數到一百多個像素）。

### 仍不像或不理想的地方（外觀觀察，不是驗收結論）
- far 輪組非常破碎：輪輻、輪圈外緣、輪胎都是大塊三角面，左前輪正面幾乎看不到輪心，和 near 差距很大。
- far 的卡鉗只剩幾片橘色面，形狀和 near 不同。
- 前後車牌是空白白色，沒有字（遊戲中由動態車牌處理，未在這裡確認）。
- 玻璃是不透明的深色，看不到內裝。
- 早期報告寫「紅色卡鉗」，實際 role 12 是橘紅色；依規則保留。

## 原始來源與授權
- ORBIT Z 是《天駛》內建的原創車（car index 9，第 10 台），原始資料是遊戲打包網格 `media/car9.bin`、`media/far9.bin`，不是外部下載的模型。
- 本候選由 repo 內的 v10 近景與 v10b 遠景延伸而來，v10 由 v9 而來，v9 由原版重製。
- 在既有報告（`candidates/orbit-z-v9/REPORT.md`、`candidate/export/REPORT.md`、`arch-report/REPORT.md`）中沒有找到另外的授權聲明；這裡不另外推定授權。

## 零件名稱
見 `PARTS.md`。

## 未驗收（交 Dot）
- 穿模、輪胎對車身掃掠、機械件干涉、碰撞。
- near v10 原本的問題仍在：後輪靜止間隙 0.00 mm，大轉向時前輪壓縮餘裕約 1 mm（v10 README）。
- v10b 遠景的靜止間隙是 Grok Bot 的說法：前 +0.01 / +0.48 mm，後 +0.98 / +0.65 mm；18,378 三角形；2° limited dissolve；被移除頂點最大偏離約 5.4 mm。這裡沒有重測。
- v10b 遠景的壓縮對轉向、渲染、遊戲內載入、最終重建，Grok Bot 也列為未驗證。
- LOD 效能、遊戲內車庫載入與 role 12 在遊戲中換色／旋轉的確認，都沒有做。
- 正式整合與發布。
