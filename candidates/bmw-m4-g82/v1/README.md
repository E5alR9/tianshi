# BMW M4 G82 v1：車牌、法線與左右標籤修正

依協調方決定，參考車型改為 **2020 BMW M4 Competition Coupé 後驅版**，對應現有 car id 15。寬體 ID 保留為待定佔位，由 GPT 決定，本分支不指定數字。未合併 main，未修改 physics0、track.js、practice-worker.js。

來源：[BMW 2020 M4 Competition Coupé](https://www.press.bmwgroup.com/france/article/attachment/T0317563FR/461206)。官方尺寸 4794 × 1887 × 1393 mm，軸距 2857 mm，輪距前／後 1617／1605 mm，離地高 120 mm，DIN／EU 質量 1725／1800 kg，375 kW、650 Nm。GPT 兩版模型高度為 1393.3 mm，相較 2020 後驅官方值多 0.3 mm。

原交接資料保留在 ../baseline/。先前懸吊建議只作為[原廠報告](../baseline/stock/REPORT.md)與[寬體報告](../baseline/widebody/REPORT.md)中的工程建議，未套用到物理。官方 2020 後驅規格取代先前報告中以 xDrive 為主要參考的選擇。

## 修正

1. **車牌**：原模型只有後車牌。保留原後車牌，依 M2 與現有遊戲 ID 15 的 UV 編碼，在前保桿中央新增一片 role 28 車牌。四個 near/far 檔現在各有 8 個車牌頂點、4 個三角面。前車牌 x = ±0.257 m、y = −2.400 m、z = 0.273～0.387 m。原廠 near／far 的前端包圍盒因此分別向前 2.5／3.3 mm；寬體包圍盒不變。
2. **法線**：兩個後輪上的頂點，其相鄰兩個面的法線互相抵消，原本因此為零。改用相鄰同材質、同群組頂點的平均法線。原廠頂點 5669、50228 → [21, 0, −125]；寬體頂點 3875、54801 → [16, 0, −126]。
3. **左右標籤**：比照 M2，+X 為左側、−X 為右側。g1 FR、g2 FL、g3 RR、g4 RL；同步更新 hub、knuckle、spin 標籤。群組編號與所有既有頂點位置不變。
4. **方向盤**：兩版方向盤都在 **X = −0.35 m**，即駕駛者右側，不符合 +X 左側駕駛。來源為 GPT 交接 build.py 第 240 行附近，並已查看兩版 GLB 內裝資料。保留原狀，等待後續建模修正。

| 檔案 | 車牌頂點／面 | 非車牌零法線 | 總頂點 | SHA-256 |
|---|---:|---:|---:|---|
| stock/near-g82.bin | 8／4 | 0 | 55063 | 13863e88ef98d323ad122935ad7144bac1ac38be74dd55bd4e8faad8e9af9680 |
| stock/far-g82.bin | 8／4 | 0 | 11022 | 00bbf56a9a6a58a500dae7f6fcc98773b75b213921fd61877c8e83a37d222158 |
| widebody/near-g82.bin | 8／4 | 0 | 58299 | dd5397ae38ae80edee55ed34d71c7836038a5b0fe7b1bb3786a23f13b81c7b23 |
| widebody/far-g82.bin | 8／4 | 0 | 11424 | 9f381f5925ad30018c45239c7a76fa0aaf2bffa6aa2362c45842ea2326f5430f |

所有四個檔案均無 role 12。本輪依指示只存檔並做上述簡單確認，未執行完整驗收、未出圖、未使用 Blender。

## 重現

~~~bash
/usr/bin/python3 candidates/bmw-m4-g82/v1/tools/fix_m4.py all
~~~

all 也會把只修正標籤的 GLB 副本寫入本目錄；為避免重複提交大型檔案，GLB 副本未納入倉庫。該 GLB、原 .blend 與 cinema 檔未加入本次新增的前車牌；本次修正後的遊戲模型以 near／far bin 為準。
