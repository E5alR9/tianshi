# BMW M4 G82 v6 寬體版（widebody） 交件報告

- 分支：`candidate/bmw-m4-grok`；對照基準：v5 `b76d74f`。
- 寬體版以 2020 BMW M4 Competition Coupé RWD 8AT 為基底，carId 為 null。輪胎 305/30 ZR20（前）、325/30 ZR20（後）：工程選定值，無實際改裝件來源，待 GPT 指定。
- 來源：本專案參數化 Blender 腳本 `../tools/build_m4_v6.py`，無第三方外部 3D 網格。私人原檔，未確認公開授權。
- 私人 .blend／GLB：`/workspace/tianshi/private-handoff/bmw-m4-g82/v6/widebody/`（附 README.md 與 SHA256SUMS，不提交至公開 repo）。
- 零件清單：[parts-list.json](parts-list.json)（40 項）；輪組：[rig-g82.json](rig-g82.json)。

## 本段（v6）大段修改內容
1. **尾燈降回原廠高度＋L 型雷射尾燈**：尾燈下緣降至 z = 0.634–0.684 m（高於車牌凹槽 z = 0.595 m、低於中央 BMW 圓標中心 z = 0.808 m），車側包覆尾燈同步下移對齊。燈內改為 G82 LCI／CSL 風格的下方 L 型主光條（role 9）＋3 層懸浮雷射光纖絲（role 9）＋內側倒車燈條（role 26）＋亮黑外框（role 3）。
2. **M4 Competition 銘牌補全與真車位置**：移至中央 BMW 圓標中心略下方（銘牌區 z = 0.769–0.805 m，中心 z = 0.787 m，低於圓標中心 z = 0.808 m 約 21 mm，距右側尾燈上緣約 39 mm、距車牌外框逾 168 mm）。整體尺寸約 105.1 × 36.2 mm；三色 M 斜條改用既有最接近之非發光材質（淺藍 role 15、深藍 role 11、紅 role 12），金屬字 M4 用 role 6，下方補上 `COMPETITION` 小字與細黑底軌（role 3 + role 6）。
3. **前氣簾開放式通道**：寬體前氣簾長度補齊至 270 mm（z = 0.270–0.540 m，接近原廠 274 mm），原本與其相鄰的前保桿碳纖定風翼下移至 z = 0.196–0.244 m，保持約 26 mm 淨空不交疊，並改成開放式貫通通道直通前輪拱內。
4. **左駕（+X）內裝大升級**：換裝 M 碳纖桶椅（外露碳纖椅背與側翼 role 4、中央碳纖腿托、雙安全帶穿孔與金屬飾框、頭枕 M 標誌）、單片貫穿式 BMW Curved Display 曲面寬螢幕（向 +X 駕駛側微傾，含儀表弧線與碳纖飾條）、M 三輻方向盤（含紅色 12 點鐘標記與紅色 M1／M2 按鍵 role 12、碳纖下輻與換檔撥片）；保留 v3 驗證之 8AT 兩踏板＋休息踏板與 M Steptronic 自排桿（中央鞍座加碳纖面板、紅色啟動鍵與 iDrive 旋鈕）。
5. **輪圈雙色 CNC 銑面**：寬體 7 雙輻內凹鍛造圈改為雙色 CNC 銑面：外圈唇緣與輻條正面以既有亮色金屬 role 6 呈現鑽石切削面，輻條側面、凹槽與輪桶採暗色 role 7／role 3，中心蓋加亮色金屬環。旋轉件 group 1–4 嚴格 0 使用 role 12、9、13。
- **不變項目**：後保桿與葉子板依核准維持分件共享平滑法線；輪拱線 `arch(y)` 0 mm 變更；頭燈透明外罩等 GPT 回覆，本段不動；不新增全域材質。

## 精簡驗收結果表
| 項目 | 結果 |
|---|---|
| 檔案開啟／匯出 | 通過：.blend 可開啟並渲染；GLB 已匯出並重新匯入（27 個網格物件，含車牌）。 |
| 1 可重跑 | 為配合輕量模式節省 CPU，每版僅建置一次並記錄 SHA256；未執行第二次重建逐位元比對。 |
| 2 格式 | 通過。near 62,572 頂點／116,299 面；far 12,569 頂點／22,311 面（皆 ≤ 65,535 uint16 上限）。header ax=[1.537,1.32,0.3485] 與 rig 一致；groups 0–8 齊全；前後車牌 role 28 共 8 頂點／4 面；零法線、退化面、壞索引皆為 0。 |
| 包圍盒 | near 與 v5 的 X／Y／Z 尺寸差為 0／0／0 mm；v6 near 與 far 尺寸差為 0.2／31.9／0.4 mm。 |
| role 12 | 通過：旋轉輪組 group 1–4 為 0（role 9／13 亦為 0）；固定卡鉗 group 5–8 保留 role 12（near 68／68／47／47、far 各 8 頂點）；group 0 僅非旋轉紅色點綴（M 紅斜條、M1／M2 方向盤按鍵、12 點鐘標記、啟動鍵，near 32、far 4 頂點）。 主車漆保留 role 1。 |
| 3–6 | 改由 Dot 負責、未驗收。 |
| 7 外觀對照 | 通過：7 組同鏡頭同光左右對照圖（左 v5、右 v6），Cycles 3 samples + 去噪。 |
| 8 範圍 | 通過：僅修改 `candidates/bmw-m4-g82/` 並推送至 `candidate/bmw-m4-grok`；未動舊版、main、gh-pages、共用物理或共用打包檔，未上線。 |

## SHA256
| 檔案 | SHA256 |
|---|---|
| near-g82.bin | `1f0ffa59d7ddfbda1e0c968d92edd5ced4858371daf614546f2a6c741a3e9a9b` |
| far-g82.bin | `00416d48d11961cfbb32a1a53550dbc75b5b4853b185216acea1362ca6e4a7e4` |
| G82-v6.blend（私人） | `f1aa5b8412b543ef68f316af7580ce839ddb3baf17c436915c1e9c57fec43360` |
| G82-v6.glb（私人） | `e9f509d7964a010b414656454ccdd1b232ea0414b0c1d01e4b45e7c6e24cfc34` |

## 左右對照圖（左 v5、右 v6）
- [前 3/4](renders/compare_front_34.png)
- [後 3/4](renders/compare_rear_34.png)
- [側面](renders/compare_side.png)
- [尾燈加銘牌特寫](renders/compare_tail_badge.png)
- [前氣簾特寫](renders/compare_air_curtain.png)
- [內裝（左駕 +X 視角）](renders/compare_interior.png)
- [輪圈特寫](renders/compare_wheel.png)

## 可重跑命令
```bash
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 nice -n 19 bash candidates/bmw-m4-g82/v6/widebody/accept_widebody.sh --skip-rebuild
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 nice -n 19 /home/box/.local/bin/blender -b -t 2 --python-exit-code 1 --python candidates/bmw-m4-g82/v6/tools/build_m4_v6.py -- widebody
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 nice -n 19 /home/box/.local/bin/blender -b -t 2 --python-exit-code 1 --python candidates/bmw-m4-g82/v6/tools/render_m4_v6.py -- widebody
```

## 仍不像真車的地方
- **頭燈無透明外罩**：等待 GPT 決定材質方案，本段維持深框外露層次。
- **尾燈外罩與細節**：L 型雷射尾燈改為多層發光管與黑框，尚無透明紅燻黑燈殼折射層；`COMPETITION` 微型字母在遠景與 far LOD 仍會簡化為一條金屬細線，且 `coach.frag` 中 role 11 在遊戲實機偏深鋼灰、role 15 偏深藍，三色 M 條在遊戲內的色差會比 Blender 渲染略收斂。
- **前氣簾通道與輪拱內襯**：通道已開放直通輪拱前側，但未與輪拱內塑膠護板做完整沖壓收邊；內壁金屬飾條與深色通道的分界仍較真車全黑塑料顯眼。
- **內裝幾何精度**：M 碳纖桶椅與曲面螢幕為參數化低多邊形（以兼顧 near ≤ 65,535 頂點預算），椅面縫線、門板扶手、中控實體按鍵群與車內後視鏡尚未細雕；曲面螢幕目前為簡化線條而非真實 UI 貼圖。
- **輪圈細部**：雙色 CNC 銑面已做出亮面／暗槽對比，但尚未做出 826M 實車的雙層交錯鏤空倒角與中心鎖孔凹槽細部。
- **未驗收項**：第 3–6 項（穿模掃掠、機械件干涉、輪拱行程工程、隔離版實機測試）改由 Dot 負責、未驗收。
