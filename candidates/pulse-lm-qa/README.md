# PULSE LM QA 準備

執行完整驗收：

    bash candidates/pulse-lm-qa/accept_pulse_lm.sh

結果寫入 REPORT.md、data/ 與 renders/。詳細依賴與量測方式見 REPORT.md。

tools/ 內的 arch_sweep.py、caliper_body.py、reference_validate_v9.mjs、reference_export_bin_v9.py 是從 ORBIT Z v9 與共用輪拱報告複製的參考工具；acceptance 使用其中的 arch_sweep.clearance() 做交叉核對。舊版 caliper_body.py 轉向方向與 shader 相反，本目錄的主要分析已依 coach.vert 使用正確方向。

## 輕量修正候選檔

    /usr/bin/python3 candidates/pulse-lm-qa/tools/fix_light.py

腳本從保留不變的 `baseline/` 產生 `fixed/car8.bin` 與 `fixed/far8.bin`：依 group 與幾何逐面分類 role 12：旋轉輪組上的 role 12 改為 role 3；卡鉗及其他固定部件保留正式版的橘紅金屬漆 role 12。另刪除退化面並修正零或過短法線。保留頂點位置與索引，車牌法線資料不變；未重新封裝遊戲容器。前後統計見 `fixed/counts.json`。

`REPORT.md`、`data/` 與 `renders/` 是上一輪 baseline 的驗收紀錄；現有 `accept_pulse_lm.sh` 仍檢查 baseline，尚未更新或執行於 `fixed/`。

`tools/acceptance.py` 與上一輪報告仍使用舊的「不得使用 role 12」規則；下次驗收前須依新規則更新。
