# BMW M4 G82 準備階段自我驗收

執行目錄：`/workspace/tianshi/bmw-m4/git-wt/candidates/bmw-m4-g82/baseline`。依據 `/workspace/tianshi/ACCEPTANCE.md`。

| 項目 | 指令 | 結果 通過/失敗/N/A | 原因 |
|---|---|---|---|
| 1. 可重跑 | `bash accept_baseline.sh`；`sha256sum {stock,widebody}/input/*-g82.bin` | N/A | 本輪不建模、限制 Blender 使用，因此未從 build.py 重建 near/far bin；完整重建留待建模階段。現有 4 個 bin 與 GPT 交接 SHA-256 全部一致。補充重跑：23 個量測／報告檔案，0 個差異；逐位元相同。 |
| 2. 格式 | `bash accept_baseline.sh` | 失敗 | stock near：車牌 4 頂點/2 面（要求 8/4）、零法線 2；stock far：車牌 4 頂點/2 面（要求 8/4）；widebody near：車牌 4 頂點/2 面（要求 8/4）、零法線 2；widebody far：車牌 4 頂點/2 面（要求 8/4）。其他格式明細見下表；本輪保留原交接檔，未修改幾何。 |
| 3. 輪胎對車身 | `bash accept_baseline.sh` | 通過 | stock：3540 姿態、0 碰撞；最小間隙 9.95 mm，near RR，轉向 0.0°、壓縮 97.0 mm，位置 [-874.8, 1387.3, 784.67] mm；widebody：3752 姿態、0 碰撞；最小間隙 10.19 mm，near RR，轉向 0.0°、壓縮 111.0 mm，位置 [-993.47, 1337.63, 824.13] mm。範圍為建議行程（−70 mm 至各軸硬限位），near/far、四輪、左右轉向至內輪 Ackermann 上限。只代表建議物理限位下的幾何結果；現有 116.6 mm 落地仍會干涉，詳見兩份報告。 |
| 4. 機械件 | `bash accept_baseline.sh` | N/A | 完整旋轉件對避震器、控制臂、座椅等驗收屬建模階段，本輪避免大量 Blender。已做補充檢查，群組 5–8 對車身：stock：72 姿態、0 個碰撞姿態；widebody：72 姿態、0 個碰撞姿態。GPT 交接的輪胎／輪圈／碟盤對卡鉗檢查兩版各 192/192 通過，非本輪重跑。 |
| 5. 輪拱真實性 | `bash accept_baseline.sh` | 通過 | 報告分開列出附來源的官方規格與工程估計，並與 M2 同類車比較；輸入幾何與交接檔一致，未抬高拱口。BMW 未公布輪拱間隙，尚無真車 M4 實測，此通過僅指準備階段的測量與標示。 |
| 6. 實機 | `bash accept_baseline.sh`（未執行瀏覽器） | N/A | 本輪為低算力準備，兩個交接模型尚未分配遊戲 ID 或整合；未載入隔離遊戲、未拍遊戲截圖。整合後須封鎖 wss://tianshi-race-service.qiwai.chatgpt.site/ws 並補前／後／側截圖。 |
| 7. 外觀 | `sha256sum {stock,widebody}/input/*-g82.bin` | N/A | 本輪沒有幾何或外觀修改，因此沒有修改前後對照。交接側面圖可見輪拱間隙偏大；GPT 交接也列出引擎蓋、肩線、輪拱接縫、頭尾燈與擴散器仍待精修。 |
| 8. 範圍 | `git branch --show-current`；`git diff --name-only 7104ab9`；`git ls-files --others --exclude-standard` | 通過 | 目前分支 candidate/bmw-m4-grok；相對於基線的變更全部位於 candidates/bmw-m4-g82/。未修改 main、gh-pages 或共用物理，未部署。此腳本本身不推送。 |

## 交付輸入 SHA-256

| 模型 | SHA-256 | 與 GPT 交接 |
|---|---|---|
| stock near | 76c60299165c893ac021551577397703cd35f550d8015909c505a9701262f68a | 一致 |
| stock far | e428b216eef97dc1821e6ffa587d63e75e037bc2502eab9cf8e168d1c7cb169e | 一致 |
| widebody near | b93e9f70eb89fe97da6d8a03ba6bf3be3e93a8974b7bf94edef32c3b4f9509be | 一致 |
| widebody far | 13c876baaecfd10325db1ccac865219d17030fd1715d612882f2806cd98dab82 | 一致 |

## 格式明細

| 模型 | header ax（m） | 四輪半徑（mm，g1–g4） | 頂點 | 唯一頂點位元組 | 索引位元 | bbox 變化（mm） | 零法線 | 退化面 | 壞索引 | role 12 |
|---|---|---|---|---|---|---|---|---|---|---|
| stock near | 1.537000 / 1.320000 / 0.338525 | 337.60 / 337.60 / 339.55 / 339.55 | 55059 | 55059 | 16 | 0 | 2 | 0 | 0 | 0 |
| stock far | 1.537000 / 1.320000 / 0.338525 | 337.58 / 337.58 / 339.55 / 339.55 | 11018 | 11018 | 16 | 0 | 0 | 0 | 0 | 0 |
| widebody near | 1.537000 / 1.320000 / 0.348500 | 345.55 / 345.55 / 351.54 / 351.54 | 58295 | 58295 | 16 | 0 | 2 | 0 | 0 | 0 |
| widebody far | 1.537000 / 1.320000 / 0.348500 | 345.55 / 345.55 / 351.52 / 351.52 | 11420 | 11420 | 16 | 0 | 0 | 0 | 0 | 0 |

車牌 UV 按格式使用部分法線欄位，因此車牌頂點不列入零法線計算。
