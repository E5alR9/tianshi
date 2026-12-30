# 488 Pista 資料來源

## 官方規格
- Ferrari 488 Pista 官方頁：https://www.ferrari.com/en-EN/auto/ferrari-488-pista
  - 長 4605 mm、寬 1975 mm、高 1206 mm、軸距 2650 mm、前輪距 1679 mm、後輪距 1649 mm
  - 整備質量 1385 kg、乾重 1280 kg（皆註明含選配輕量化）
  - 輪胎：前 245/35 ZR20 J9.0、後 305/30 ZR20 J11.0
  - 特徵：F1 啟發的前 S-Duct、前擴散器（488 GTE 斜坡角）、後擴散器雙折線（double kink）、更高更長的後擾流（blown spoiler）、引擎進氣從側邊移到後擾流區
- 輪圈：Ferrari Genuine 20" forged wheels https://www.ferrari.com/en-US/auto/genuine/ferrari-488-pista-spider/20-forged-wheels ；選配 20" carbon fibre wheels https://www.ferrari.com/en-EN/auto/genuine/ferrari-488-pista-spider/20-carbon-fibre-wheels

## 遊戲資料（origin/main 6f4e82f，唯讀）
- track.js / practice-worker.js 第 24 行 carlist[17]
- packages.js：media/car17.bin → Start-17.bin offset 0；media/far17.bin → Mesh-3.bin offset 287503
- physics0（bmw-m2/v3 內的唯讀副本，僅讀取 fleet[17]）：mass 1385
