# F40 外觀精修進度紀錄（PROGRESS.md）

## 目前狀態：里程碑一（外觀 1–8）全部完成，已通過四項檢查並出圖

- **Checkpoint 1**（`35a085e`）：完成 `near` 外觀 1–8 項精修腳本 `build_f40.py` 與 `car16.bin`。
- **Checkpoint 2**（`b284a4e`）：完成 Blender Headless `far` 重建（`build_far_blender.py`）、更新 `build_fix.py` / `check_fix.py` / `package_fix.py`，通過 `accept_f40.sh` 全部四項檢查。
- **Milestone 1 定稿（本次 commit）**：
  - 修正目檢發現的 3 處細節（前腰線收尾貼齊前鼻、下方霧燈／方向燈與頭燈蓋貼合葉子板曲面、渲染器停用單面剔除避免鏡像玻璃缺半）。
  - 重跑 `build_fix.py`、`accept_f40.sh`（4/4 PASS）與 `package_fix.py` 暫存驗證。
  - 產出全部 10 張前後對照圖與 US Patent D306,274 藍圖／實車疊圖（`candidates/f40/renders/`）。
  - 更新 `candidates/f40/INTEGRATION.md`（完整列出 `Start-16.bin` 與 `Mesh-3.bin` 寫回位置與 SHA256）與 `REPORT.md`。

## 下一步（Milestone 2 候選項目，待 GPT 驗收回饋後啟動）
1. 統一修正原車玻璃與車殼左右半邊鏡像三角面繞序／法線不對稱問題。
2. 以布林挖孔或局部重鋪方式消除頭燈蓋與引擎蓋 NACA 凹槽的微幅交錯鋸齒。
3. 依 US Patent D306,274 進一步修順前鼻圓角、車頂弧線、尾翼端板厚度與車門把手／後葉子板散熱鰭片立體度。
