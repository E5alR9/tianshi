# PULSE LM QA 準備

執行完整驗收：

    bash candidates/pulse-lm-qa/accept_pulse_lm.sh

結果寫入 REPORT.md、data/ 與 renders/。詳細依賴與量測方式見 REPORT.md。

tools/ 內的 arch_sweep.py、caliper_body.py、reference_validate_v9.mjs、reference_export_bin_v9.py 是從 ORBIT Z v9 與共用輪拱報告複製的參考工具；acceptance 使用其中的 arch_sweep.clearance() 做交叉核對。舊版 caliper_body.py 轉向方向與 shader 相反，本目錄的主要分析已依 coach.vert 使用正確方向。
