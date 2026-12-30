# KAIRO S6 TA（車位 20）v3-clean 報告 — 以 main 0cea55e 車身重建

- 車位 / 車名：正式版車位 20 — KAIRO S6 TA（寬體計時賽版，非普通 S6；ID 不變）
- 候選分支：candidate/kairo-s6-ta-grok（未動 main、gh-pages、共用物理或共用封包檔）
- 對照基準：main 0cea55e2c957999dff603e2108a027ef23e24508
- 本版取代：41f11a6 的 v3-clean（car20.bin SHA256 fd3669006579d887cd8dbe73f7b4dd48008207fd0c9b34b342914e30fef8af38）

## 1. 41f11a6 版哪裡錯了

41f11a6 的報告寫「保留 0cea55e g1–g8 與車牌、只在 g0 加入內裝」，但實際不是這樣：

- 41f11a6 的 car20.bin 有 43,980 個三角形，和 v2 相同，比 0cea55e 的 46,192 少 2,212。
- 逐組比對：41f11a6 的 g0 是 27,472 個三角形，和 v2 的 g0 逐三角形位置完全相同（27,472/27,472）；0cea55e 的 g0 是 29,684 個三角形。
- 原因：build_kairo_s6_ta_v3.py 的 g0 是從舊的 source/KAIRO-S6-TA.glb 車身加上自建內裝產生，只把 0cea55e 的 g1–g8 和 role 28 車牌接回去。0cea55e 的車身精修因此遺失，包括 0cea55e 自帶的 role 18 座艙內裝（1,340 個三角形）和 role 13（24 個三角形）等。
- g1–g8 與 role 28 車牌確實和 0cea55e 逐位元一致，far20.bin 也一致。
- verify_v3.py 讀的是正確的檔案：audit/baseline_0cea55e/*.bin 與 v3-clean/*.bin（JSON 內記錄的 SHA 為 7f03e8b6… 與 fd366900…）。問題只是沿用了 v2 的鍵名（v2_near、v2_far、glass_vs_interior_v2_near）。但因為候選檔的 g0 本身錯了，當時的「0 退步」不能代表正確的 v3。鍵名現已改為 v3_near、v3_far、glass_vs_interior_v3_near，並已在重建後的檔案上重跑。

## 2. 重建方式

- 0cea55e 的 g0 已經有完整的座艙內裝（role 18：座椅、方向盤、儀表台、內裝底板等，共 21 個連通元件）。
- 把 41f11a6 自建內裝中不在基準內的 1,544 個三角形加到 0cea55e 上，其中 673 個會和基準三角形相交（基準 role 18 內裝 1,340、role 4 626、role 7 343、role 12 32 次相交），所以不能疊加。
- 因此 v3-clean/car20.bin 直接採用 0cea55e near.bin，逐位元一致；far20.bin 採用 0cea55e far.bin，逐位元一致。這保留了 0cea55e 的車身精修與內裝，也保證每個姿態都和原版相同。
- 私人 .blend/.glb 也重建了：Body_Main 換成 0cea55e g0（29,680 個三角形，另加車牌 4 個），移除舊的自建 Interior_* 物件，保留輪組、卡鉗、車牌與 6 件已修好的板件。

## 3. 逐組比較（頂點 / 三角形，near）

| 組 | 0cea55e 基準 | v2-clean | 41f11a6 v3（g0 錯誤） | 重建後 v3-clean |
|---|---|---|---|---|
| g0 | 25,817 / 29,684 | 24,231 / 27,472 | 25,858 / 27,472 | 25,817 / 29,684 |
| g1 | 3,901 / 3,875 | 3,901 / 3,875 | 3,901 / 3,875 | 3,901 / 3,875 |
| g2 | 3,901 / 3,875 | 3,901 / 3,875 | 3,901 / 3,875 | 3,901 / 3,875 |
| g3 | 3,901 / 3,875 | 3,901 / 3,875 | 3,901 / 3,875 | 3,901 / 3,875 |
| g4 | 3,901 / 3,875 | 3,901 / 3,875 | 3,901 / 3,875 | 3,901 / 3,875 |
| g5 | 194 / 252 | 194 / 252 | 194 / 252 | 194 / 252 |
| g6 | 194 / 252 | 194 / 252 | 194 / 252 | 194 / 252 |
| g7 | 194 / 252 | 194 / 252 | 194 / 252 | 194 / 252 |
| g8 | 194 / 252 | 194 / 252 | 194 / 252 | 194 / 252 |
| 合計 | 42,197 / 46,192 | 40,611 / 43,980 | 42,238 / 43,980 | 42,197 / 46,192 |

### g0 逐 role（頂點 / 三角形）

| role | 0cea55e 基準 | v2-clean | 41f11a6 v3（g0 錯誤） | 重建後 v3-clean |
|---|---|---|---|---|
| role 1 | 5,743 / 8,914 | 5,565 / 8,914 | 5,565 / 8,914 | 5,743 / 8,914 |
| role 2 | 1,398 / 1,824 | 1,274 / 1,824 | 1,274 / 1,824 | 1,398 / 1,824 |
| role 3 | 1,124 / 880 | 1,124 / 880 | 1,124 / 880 | 1,124 / 880 |
| role 4 | 3,550 / 2,840 | 3,490 / 2,780 | 3,754 / 2,780 | 3,550 / 2,840 |
| role 5 | 4,689 / 5,952 | 4,489 / 5,768 | 4,489 / 5,768 | 4,689 / 5,952 |
| role 6 | 1,884 / 2,386 | 1,244 / 1,106 | 1,244 / 1,106 | 1,884 / 2,386 |
| role 7 | 2,516 / 2,224 | 2,412 / 2,040 | 2,575 / 2,040 | 2,516 / 2,224 |
| role 8 | 940 / 760 | 940 / 760 | 956 / 760 | 940 / 760 |
| role 9 | 1,472 / 1,156 | 1,440 / 1,096 | 1,440 / 1,096 | 1,472 / 1,156 |
| role 12 | 112 / 152 | 72 / 92 | 168 / 92 | 112 / 152 |
| role 13 | 16 / 24 | 0 / 0 | 0 / 0 | 16 / 24 |
| role 14 | 136 / 114 | 104 / 54 | 104 / 54 | 136 / 114 |
| role 16 | 772 / 532 | 772 / 532 | 772 / 532 | 772 / 532 |
| role 18 | 712 / 1,340 | 552 / 1,040 | 1,640 / 1,040 | 712 / 1,340 |
| role 19 | 210 / 112 | 210 / 112 | 210 / 112 | 210 / 112 |
| role 25 | 276 / 260 | 276 / 260 | 276 / 260 | 276 / 260 |
| role 27 | 259 / 210 | 259 / 210 | 259 / 210 | 259 / 210 |
| role 28 | 8 / 4 | 8 / 4 | 8 / 4 | 8 / 4 |

重建後 v3 與 0cea55e：g0–g8 及 role 28 的頂點與三角形紀錄全部一致；near 與 far 整個檔案逐位元一致。詳細資料見 v3_group_compare.json。

## 4. 檔案 SHA256

| 檔案 | 大小 | 頂點 | 三角形 | SHA256 |
|---|---:|---:|---:|---|
| 0cea55e near.bin | 783,536 | 42,197 | 46,192 | 7f03e8b6634a560e6c3145c65bc90bdbbd242e758a6e475db5d97a90966c18da |
| v3-clean/car20.bin | 783,536 | 42,197 | 46,192 | 7f03e8b6634a560e6c3145c65bc90bdbbd242e758a6e475db5d97a90966c18da |
| 0cea55e far.bin | 161,666 | 7,258 | 12,425 | 2a5b8cecca2e246a772e97622fed26c72a9d785d0f743e8b86f90b8ead8a8fea |
| v3-clean/far20.bin | 161,666 | 7,258 | 12,425 | 2a5b8cecca2e246a772e97622fed26c72a9d785d0f743e8b86f90b8ead8a8fea |

私人原檔（未提交 Git，位於 /workspace/tianshi/private-handoff/kairo-s6-ta/v3-clean/；私人原檔，未確認公開授權）：

| 檔案 | SHA256 |
|---|---|
| KAIRO-S6-TA-v3.blend | 85ef79a4ab1b220d7d0f1687095c768d3621b2dec751a4ece3fdd250ee9370c6 |
| KAIRO-S6-TA-v3.glb | a43fe6d3cb1c40398503000ecef41e7724a22ce92c739ef32f9fb75d4e50ea47 |
| README.md | 28e823dc59e405d173868c9490ed1ba5c2ae61a302d5ff05eea9cd0b6c587e72 |

## 5. 逐姿態動態掃描（verify_v3.py，7,616 姿態）

- 輸入：基準 7f03e8b6634a560e6c3145c65bc90bdbbd242e758a6e475db5d97a90966c18da / 2a5b8cecca2e246a772e97622fed26c72a9d785d0f743e8b86f90b8ead8a8fea；候選 7f03e8b6634a560e6c3145c65bc90bdbbd242e758a6e475db5d97a90966c18da / 2a5b8cecca2e246a772e97622fed26c72a9d785d0f743e8b86f90b8ead8a8fea
- 逐姿態退步數：**0 / 7,616**
- 玻璃 vs 內裝相交：0
- 新增零件：無（沒有加入任何幾何），所以新增零件交疊為 0。

| LOD / 模式 / 配對 | 姿態數 | 碰撞姿態數（基準 → v3） | 交錯三角對（基準 → v3） | 逐姿態退步 |
|---|---:|---:|---:|---:|
| far_classic_caliper_body | 400 | 94 → 94 | 462 → 462 | 0 |
| far_classic_rotating_rim_body | 448 | 448 → 448 | 6,489 → 6,489 | 0 |
| far_classic_rotating_wheel_caliper | 448 | 448 → 448 | 12,855 → 12,855 | 0 |
| far_classic_tire_body | 448 | 448 → 448 | 123,199 → 123,199 | 0 |
| far_rigid_caliper_body | 480 | 64 → 64 | 334 → 334 | 0 |
| far_rigid_rotating_rim_body | 528 | 528 → 528 | 70,099 → 70,099 | 0 |
| far_rigid_rotating_wheel_caliper | 528 | 528 → 528 | 15,207 → 15,207 | 0 |
| far_rigid_tire_body | 528 | 528 → 528 | 183,588 → 183,588 | 0 |
| near_classic_caliper_body | 400 | 118 → 118 | 2,926 → 2,926 | 0 |
| near_classic_rotating_rim_body | 448 | 448 → 448 | 28,062 → 28,062 | 0 |
| near_classic_rotating_wheel_caliper | 448 | 448 → 448 | 93,288 → 93,288 | 0 |
| near_classic_tire_body | 448 | 448 → 448 | 202,329 → 202,329 | 0 |
| near_rigid_caliper_body | 480 | 104 → 104 | 2,374 → 2,374 | 0 |
| near_rigid_rotating_rim_body | 528 | 528 → 528 | 176,179 → 176,179 | 0 |
| near_rigid_rotating_wheel_caliper | 528 | 528 → 528 | 110,088 → 110,088 | 0 |
| near_rigid_tire_body | 528 | 528 → 528 | 297,696 → 297,696 | 0 |

## 6. 共用 QA Gate v2（scope: body-only）

PASS = 12｜FAIL = 0｜NOT_RUN = 14

| 項目 | 結果 | 說明 |
|---|---|---|
| near_integrity | PASS | actual bytes hash and index layout validated; ordinary near/far remain uint16 |
| damage_reserve | PASS | near + 3000 <= 65535 |
| near_format | PASS | format/roles; group0 role12 not blanket banned, baseline and intended accent evidence required |
| side_axle_mapping | PASS | per vertex wheel and fixed caliper side/axle versus old reference |
| header_plate | PASS | header and oriented plate 12-byte records unchanged |
| preserved_rig | PASS | exact oriented nonbody 12-byte geometry, incl. rotors and calipers; full scope may replace assembly, evaluated separately |
| topology_regression | PASS | position-welded boundary diagnostics; boundary edges may reflect deliberate separate parts |
| normal_regression | PASS | opposed average normal count; severe separately reported, threshold changes require visual review |
| panels_closed | PASS | named panel local mesh position-welded topology (0.1mm), not whole-car watertight expectation |
| far | PASS | body-only exact old far; full semantic baseline roles/ratio, not measured performance |
| glb | NOT_RUN | runtime_glb not supplied; editable source_glb is not the package contract |
| source_profile | NOT_RUN | provide reviewed controller and fleet-spec refs; mesh-derived centers are diagnostic only |
| dynamic_near | NOT_RUN | evidence not supplied |
| mechanical_nonregression | PASS | all rotating/fixed assembly oriented records exact old; no new internal wheel mechanism; baseline defects remain |
| absolute_clearance | NOT_RUN | sampled collision evidence missing |
| dynamic_far | NOT_RUN | evidence not supplied |
| absolute_far_clearance | NOT_RUN | evidence not supplied |
| lod_performance | NOT_RUN | evidence not supplied |
| absolute_mechanical_clearance | NOT_RUN | full scope requires separate complete mechanical data |
| far_mechanical | NOT_RUN | evidence not supplied |
| runtime | NOT_RUN | evidence not supplied |
| far_runtime | NOT_RUN | evidence not supplied |
| optics | NOT_RUN | evidence not supplied |
| provenance | NOT_RUN | source, actual license/permission evidence, and reviewer required |
| visual_review | NOT_RUN | requires human reviewer to inspect matched images and state accept/reject; image hash only proves identity |
| far_ratio | PASS | far index count / near index count; independent of semantic role failures |

已知問題：共用 gate 的動態掃描使用固定轉向格點；動態部分以第 5 節的逐姿態掃描為準。gate 的動態掃描項因缺少 fleet-specs.json / fleet-racing.mjs 而為 NOT_RUN。

### 6 件私人獨立板件（panel_check，0.1 mm 焊接）

| 板件 | 面數 | boundary | nonmanifold | same_direction_twice | degenerate | 判定 |
|---|---:|---:|---:|---:|---:|---|
| Panel_Door_L | 552 | 0 | 0 | 0 | 0 | PASS |
| Panel_Door_R | 552 | 0 | 0 | 0 | 0 | PASS |
| Panel_Front_Bumper | 572 | 0 | 0 | 0 | 0 | PASS |
| Panel_Hood | 1084 | 0 | 0 | 0 | 0 | PASS |
| Panel_Rear_Bumper | 976 | 0 | 0 | 0 | 0 | PASS |
| Panel_Trunk | 612 | 0 | 0 | 0 | 0 | PASS |

## 7. 實機隔離截圖與雜湊對應

v3_game_test.cjs：pass = True，JS errors = 0，HTTP errors = 0，blockSelfTest = True。載入時記錄的 SHA256：候選 near 7f03e8b6634a560e6c3145c65bc90bdbbd242e758a6e475db5d97a90966c18da、候選 far 2a5b8cecca2e246a772e97622fed26c72a9d785d0f743e8b86f90b8ead8a8fea。

| 截圖 | 截圖 SHA256 | 載入的車模 SHA256 |
|---|---|---|
| renders/compare_near_v3.png | f30613dc03312cda4556fb2d1cea0567a8bd7599ced7ec3709dfcc38033dd826 | 基準 near 7f03e8b6634a560e6c3145c65bc90bdbbd242e758a6e475db5d97a90966c18da；候選 near 7f03e8b6634a560e6c3145c65bc90bdbbd242e758a6e475db5d97a90966c18da |
| renders/compare_far_v3.png | 7ab6d0e30bf51b8351d6f9218c498536b8a8e9495ba870f28997d89c087b1819 | 基準 far 2a5b8cecca2e246a772e97622fed26c72a9d785d0f743e8b86f90b8ead8a8fea；候選 far 2a5b8cecca2e246a772e97622fed26c72a9d785d0f743e8b86f90b8ead8a8fea |
| renders/caliper_verify_v3.png | 158bc6020990b329b36bea034544a0d91968a96a3874a51cb33eb31536092b1b | 候選 near 7f03e8b6634a560e6c3145c65bc90bdbbd242e758a6e475db5d97a90966c18da；候選 far 2a5b8cecca2e246a772e97622fed26c72a9d785d0f743e8b86f90b8ead8a8fea |

## 8. 誠實揭露

1. 重建後的 v3-clean 遊戲檔與 0cea55e 完全相同，沒有新增外觀內容。0cea55e 已自帶內裝，舊的自建內裝會和它相交。如果需要在 0cea55e 之上再做外觀精修，必須另外設計不與 0cea55e 內裝重疊的零件。
2. 6 件私人板件是從舊 source GLB 車身切出，不是從 0cea55e 精修車身重新切出；封閉性已通過，但與 0cea55e 精修處的外形可能不完全一致。板件不進入遊戲 bin。
3. NOT_RUN 的 14 項是因為本機缺少 gate 所需的 fleet-specs、runtime_glb、光學、LOD 效能與人工審查資料。
4. 0cea55e far.bin 原有的 65 個零法線保留不變。
5. 0cea55e 原有的輪組與輪拱交錯保留不變；v3 與原版逐姿態完全相同。
6. 舊的 build_kairo_s6_ta_v3.py 仍會產生錯誤的 g0，檔頭已加註不要再用它產生交付檔。

## 9. 公開交付檔案 SHA256（同 SHA256SUMS）

| 檔案 | SHA256 |
|---|---|
| candidates/kairo-s6-ta/tools/build_kairo_s6_ta_v3.py | 4009f08a08f7d338b68953be54e526c48cfc32dc8eeeee962287f67ecfa728a8 |
| candidates/kairo-s6-ta/tools/rebuild_private_v3_on_0cea55e.py | 4507be6e30999b311886e150f28a1a396ff355a4804799eb6ee94d852aeca572 |
| candidates/kairo-s6-ta/tools/v3_game_test.cjs | a16cbff7b27ccf33f252ddb9bca3aa5d428d75e7a35bd350282a4a00202fd2bb |
| candidates/kairo-s6-ta/tools/v3_group_compare.py | 208b13c3138fe787ccb86aa78d9264680d0a8aba3cebd2a34451a8e1df31447c |
| candidates/kairo-s6-ta/tools/v3_make_sheets.py | f03b6e2b703f9ae91a88f904599292e5142d97c9d9071ef8f524b4a576cf7591 |
| candidates/kairo-s6-ta/tools/verify_v3.py | 40af7fc546573af83e6d32bf641791f2f032e124fbede9b8ebcd8d28eca2c97b |
| candidates/kairo-s6-ta/v3-clean/car20.bin | 7f03e8b6634a560e6c3145c65bc90bdbbd242e758a6e475db5d97a90966c18da |
| candidates/kairo-s6-ta/v3-clean/export_settings.json | 159733b04957ba4695b1125721d9e9786f8513037bcc66240412bd1300b20291 |
| candidates/kairo-s6-ta/v3-clean/far20.bin | 2a5b8cecca2e246a772e97622fed26c72a9d785d0f743e8b86f90b8ead8a8fea |
| candidates/kairo-s6-ta/v3-clean/qa_gate_v2_manifest.json | e559febc8b2768a531b41e6ee6c87c5f968ce49399bab19f9b7f91648a097513 |
| candidates/kairo-s6-ta/v3-clean/qa_gate_v2_result.json | 590e435e2f6dbf72471d02860133fe028472831b5cd2117698553de36da013ea |
| candidates/kairo-s6-ta/v3-clean/renders/caliper_verify_v3.png | 158bc6020990b329b36bea034544a0d91968a96a3874a51cb33eb31536092b1b |
| candidates/kairo-s6-ta/v3-clean/renders/compare_far_v3.png | 7ab6d0e30bf51b8351d6f9218c498536b8a8e9495ba870f28997d89c087b1819 |
| candidates/kairo-s6-ta/v3-clean/renders/compare_near_v3.png | f30613dc03312cda4556fb2d1cea0567a8bd7599ced7ec3709dfcc38033dd826 |
| candidates/kairo-s6-ta/v3-clean/v3_game_test.json | d6d93f2217ac5a4cdc6326a5bb010b234fa6c77c7a5d8570b430d990b20dcdf7 |
| candidates/kairo-s6-ta/v3-clean/v3_group_compare.json | e151786db5e4179db3481751c372c1debcc2509b602c4f5ffe24e504f4d4af04 |
| candidates/kairo-s6-ta/v3-clean/v3_sweep_compare.csv | 26955d6ae452993402eec26639654de2c04bd8774e2a6ee27bb907ff8e9886e8 |
| candidates/kairo-s6-ta/v3-clean/v3_verify.json | 895679dd81d4bc39d30434a36801a7abecd2a5d95cacf749f4759fb2844fa124 |
