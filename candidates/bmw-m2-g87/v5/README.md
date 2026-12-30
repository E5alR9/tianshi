# BMW M2 G87 v5

v4（d80acdb）保持不變。v5 由 v4 延伸：

1. 左駕：方向盤皮圈、三根輪輻、氣囊，以及駕駛側曲面雙螢幕與外框，沿 X=0 鏡射到 +X（引擎座標 +X = 駕駛左側），並反轉面繞向以保持外法線。鏡射 7 件，其餘零件與 v4 逐位元相同。far 沒有內裝。沒有另外的轉向柱零件。儀表台、中央鞍座、排檔桿左右對稱；前座左右對稱。左右零件名稱對應檢查不符 0。
2. 碰撞改為多塊凸分解，見下。

## 重跑
```
bash candidates/bmw-m2-g87/v5/accept_v5.sh [output_dir]
```
從 sources/v2、sources/v3 重建 v4 幾何，再做左駕鏡射、匯出、輪胎掃描、移動件對固定件、碰撞分解。

## 碰撞分解 M2-collision.bin
來源：near LOD group 0 外觀，排除後照鏡、內裝、懸吊、引擎、底盤、車輪與煞車。
分區：中央車體沿 Y 分成鼻端、引擎蓋、座艙、車尾上部、尾端；外側鼻端左右、尾端左右、門檻與車門左右；前後輪拱翼子板各沿 Y 切成 7 片，使凸塊停在拱口上方。拱內靠內側的低矮底板條（z<0.22 且 |x|<0.52）不放進翼子板塊。每塊取凸包後，只保留一組方向上的支撐點，因此是原凸包的內近似，不會向外長進車輪。

格式 little-endian，M2CH version 2：
- char[4] magic `M2CH`
- uint32 version = 2
- uint32 npieces
- npieces × (uint32 nverts, uint32 ntris)
- 依序每塊：nverts × 3 × float32 xyz（公尺），再 ntris × 3 × uint16 索引，索引只對該塊

M2-collision.json 列出每塊名稱、頂點數、三角面數、邊界與車輪包絡命中數。

車輪包絡：前輪上下 ±75 mm，齒條 ±0.52 rad 並按 Ackermann；後輪上下 ±70 mm。
