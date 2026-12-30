# E92 車牌與退化面修正

輕量腳本，只使用 Python 標準函式庫直接處理打包網格，不使用 Blender。這是交給後續整合的獨立本機候選；正式整合順序見 ../arch-report/MODELING_PLAN.md。

## 重跑

    cd /workspace/tianshi/bmw-e92/candidates/bmw-e92-m3/mesh-fixes
    bash run_fixes.sh /workspace/tianshi/bmw-e92/BMW-E92-original-Grok-handoff.zip

輸入可以是交接 ZIP 或解壓目錄，省略時使用上述 ZIP。預設 /usr/bin/python3，可用 PYTHON 指定。單獨執行：

    /usr/bin/python3 fix_degenerate.py --input /path/to/handoff --output /workspace/tianshi/bmw-e92/local-fixed/intermediate
    /usr/bin/python3 fix_plate.py --input /path/to/handoff --output /workspace/tianshi/bmw-e92/local-fixed/plate-only

## 做法

- fix_degenerate.py 移除叉積為零或索引重複的三角面，只移除因刪面而變得未使用的頂點，並重映射 uint16 索引與零件表。其餘頂點的座標、法線、role、group 逐位元組保留。
- fix_plate.py 將前後 role 25 車牌改為 role 28，放在原車牌朝外的表面。每個 LOD 前後合計 8 頂點、4 三角面，每片車牌 4 頂點、2 三角面。座標及編碼依 coach.vert 與 M2：local.xz＝aNor.xz×0.5＋0.5，前牌朝 −Y，後牌朝 +Y。
- 不使用 role 12。summarize.py 核對保留面的頂點資料、纏繞方向及屬性。

## 結果

| 指標 | near 前 | near 後 | far 前 | far 後 |
|---|---:|---:|---:|---:|
| 頂點 | 54992 | 54808 | 31202 | 31018 |
| 三角面 | 105424 | 104860 | 60340 | 59776 |
| 退化面 | 256 | 0 | 256 | 0 |
| role 25 頂點／三角面 | 192／376 | 0／0 | 192／376 | 0／0 |
| role 28 頂點／三角面 | 0／0 | 8／4 | 0／0 | 8／4 |
| role 12 頂點 | 0 | 0 | 0 | 0 |
| 最大索引 | 54991 | 54807 | 31201 | 31017 |

先清理退化面：每個 LOD 刪除 256 面，其中 64 面屬於舊車牌；這些面的頂點仍被其他面使用，所以單獨清理時頂點數不變。隨後替換車牌，再刪除舊車牌剩餘的 312 面和 192 頂點，新增 8 頂點、4 面。中繼數據在 counts-degenerate.json、counts-plate.json；完整及逐零件統計在 counts.json、counts.csv。

新車牌的 role 28 頂點使用引擎所需的 UV 編碼，不再是一般表面法線；其他保留頂點的法線不變。纏繞依組件名稱判斷：X 增加、Z 增加時，(0,1,2) 朝 −Y。

## 保存與限制

交接模型屬私人資料，repo 為公開。輸出網格及零件表只存於本機 /workspace/tianshi/bmw-e92/local-fixed/，該目錄自行忽略全部內容。只提交腳本、計數與本說明。

.blend 與 .glb 未更新。若先完成其他建模，輸出仍須附有相同格式的 near.bin、far.bin 及對應 components JSON，才能再套用這兩個腳本。本次未在遊戲中渲染車牌，未跑整體驗收。
