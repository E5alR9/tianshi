# ORBIT Z m1 零件名稱

bin 內沒有零件名稱，只有 group 與材質編號。GLB／.blend 依 group＋材質拆成物件，命名為 `<群組>__m<材質>_<材質名>`。

## 群組

| group | 名稱 | 性質 |
|---|---|---|
| 0 | body | 車身、玻璃、燈具、內裝、底板、車牌 |
| 1 | wheel_FL | 前左輪，旋轉 |
| 2 | wheel_FR | 前右輪，旋轉 |
| 3 | wheel_RL | 後左輪，旋轉 |
| 4 | wheel_RR | 後右輪，旋轉 |
| 5 | caliper_FL | 前左卡鉗，固定 |
| 6 | caliper_FR | 前右卡鉗，固定 |
| 7 | caliper_RL | 後左卡鉗，固定 |
| 8 | caliper_RR | 後右卡鉗，固定 |

## 材質編號

| role | 名稱 |
|---|---|
| 1 | paint 主車漆（可自訂） |
| 2 | glass |
| 3 | dark_trim_3 |
| 4 | trim_4 |
| 5 | sidewall 胎側 |
| 6 | chrome |
| 7 | alloy |
| 8 | headlamp |
| 9 | taillamp（發光，不可拿來取代輪圈 role 12） |
| 10 | tyre |
| 12 | 固定橘紅金屬漆（卡鉗） |
| 13 | indicator（發光，不可拿來取代輪圈 role 12） |
| 14 | dark_gloss_14 |
| 16 | black_plastic |
| 19 | underbody |
| 25 | plate_bg |
| 27 | plate_frame |
| 28 | plate 車牌 |

## m1 物件清單

near（48 個）：body 16 個（m1、m2、m3、m4、m5、m6、m7、m8、m9、m13、m14、m16、m19、m25、m27、m28）；每個 wheel_FL/FR/RL/RR 各 7 個（m3、m4、m5、m6、m7、m10、m16）；caliper_FL/FR/RL/RR 各 1 個（m12）。

far（44 個）：body 同上 16 個；wheel_FL、wheel_FR 各 7 個（m3、m4、m5、m6、m7、m10、m16）；wheel_RL、wheel_RR 各 5 個（m3、m4、m6、m7、m10）；caliper 4 個（m12）。

修改前 near 與 far 各多 4 個 `wheel_*__m12_caliper` 物件（輪心蓋），m1 後已併入 `wheel_*__m7_alloy`。
