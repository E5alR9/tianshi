# BMW M4 G82 候選進度紀錄

- 工作目錄：`/workspace/tianshi/bmw-m4/git-wt`
- 分支：`candidate/bmw-m4-grok`（只改動 `candidates/bmw-m4-g82/`，不動 `main`／`gh-pages`／共用檔）
- 最新完成里程碑：**v9**（整車藍圖四視比例疊圖校正 + 官方低角度前 3/4 新聞照比對修正 + 寬體疊圖量測 + 排檔桿圓角 + 826M 輪圈分叉／輻條修正 + 坐墊改回 `role 5`；原廠版與寬體版皆已建置、精簡驗收、逐張目視檢查，私人原檔與參考疊圖已備妥）

## v9 完成重點（對照基準 v8 `f43ac00`）
1. **原廠版整車四視比例疊圖校正**：以 BMW PressClub 官方 2020 RWD M4 Competition 規格（長 4794、寬 1887、高 1393、軸距 2857、前／後輪距 1617／1605、前／後懸 860／1077 mm）與四視藍圖（地面線 + 軸距 2857 mm 對位）校正整車比例：全長 4811.9 → **4796.0 mm**（+2.0 mm）、不含後視鏡車寬 1910.8 → **1892.0 mm**（+5.0 mm）、車高 1398.2 → **1391.8 mm**（−1.2 mm）、A 柱底／頂前移對齊藍圖（−820／−140 mm）、快背 C 柱後延並抬高（y=+1840, z=1045 mm）連帶抬高行李廂與尾燈。外輪拱線 `arch(y)` 完全不動（`archFunctionUnchanged: true`），並紀錄其較藍圖高 69–76 mm 之衝突。
2. **低角度前 3/4 比對官方新聞照**：修正直立大雙腎六角輪廓、收薄頭燈並加外側切口、收斂下進氣口、加強引擎蓋雙 V 稜線，並微調前車牌 -2 mm 消除中柱細線穿模。
3. **寬體版對照 v9 原廠版側視／前視疊圖**：量測不含後視鏡總寬 2115–2118 mm，每側外擴 **+111.5～113.0 mm**（前輪距 +77.5／後輪距 +92.5 mm／側），評估屬偏誇張（寬於 M4 GT3 的 2040 mm），於報告提出收斂至 +65–80 mm／側之建議。
4. **排檔桿加圓角 + 826M 輪圈修正**：短方頭排檔桿改圓角握把（頂面收口閉合、霧銀側條貼合）；原廠 826M 依實拍照片將 Y 型分叉內移至 `0.43 R`、輻條縮細至 ~15–16 mm。
5. **坐墊、靠墊改回 `role 5`**：依遊戲著色器（`coach.frag`）表現還原霧面黑色 `role 5`。
- 頂點數：原廠 near **53,951**（餘量 11,584）；寬體 near **57,660**（餘量 7,875），皆 ≤ 62,535、uint16 單檔；旋轉件無 `role 12/9/13`。
- 報告、驗收腳本、數據與對照圖（左 v8、右 v9）在 `v9/stock/`、`v9/widebody/`。
- 第三方藍圖、新聞照、實拍、含第三方圖的疊圖及私人原檔（`.blend`／`.glb`）全部僅存於 `/workspace/tianshi/private-handoff/bmw-m4-g82/v9/`，未入公開 repo。

## v9 未完成處
- 外輪拱 `arch(y)` 依規範未動（高於藍圖 69–76 mm）。
- 頭燈透明外罩、碳纖斜紋、按鍵字樣留待後續。
- 第 3–6 項由 Dot 負責；為節省 CPU 以 `--skip-rebuild` 執行精簡驗收。

## v8 完成重點（對照基準 v7 `fac097d`）
- 減面（原廠 near 54,440、寬體 near 57,412）、826M 初版改 5 組 Y、坐墊暫試 role 3、排檔桿縮短、儀表板後方補黑板零漏漆。

## 續跑方式
```bash
cd /workspace/tianshi/bmw-m4/git-wt
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 nice -n 19 /home/box/.local/bin/blender -b -t 2 --python-exit-code 1 --python candidates/bmw-m4-g82/v9/tools/build_m4_v9.py -- stock
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 nice -n 19 /home/box/.local/bin/blender -b -t 2 --python-exit-code 1 --python candidates/bmw-m4-g82/v9/tools/build_m4_v9.py -- widebody
```
