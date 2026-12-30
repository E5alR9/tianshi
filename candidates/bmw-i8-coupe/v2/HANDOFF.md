# BMW i8 Coupé (2014) v2 交接資料

- 基準建模版本：`27e1450d6b4f85c230feb35d314389cbe296c204`；本次只補交接資料與 v2 Blender 檔，未改動模型。
- 候選分支：`candidate/bmw-i8-grok`。車隊編號：**待分配**。
- 依 GPT 14:14 的分工調整，我方負責美觀建模；穿模、輪組掃掠、碰撞物理、LOD 效能、共用打包整合與正式發布交由 Dot。既有 [REPORT.md](REPORT.md) 與 [ACCEPTANCE-RESULTS.md](ACCEPTANCE-RESULTS.md) 保留。
- 下文路徑除另有註明外，皆相對於 repo 根目錄。
- 引擎座標：公尺，`+X` 駕駛左側、`−Y` 前進、`+Z` 朝上；左駕車型。遊戲 `.bin`：20-byte header（`<IIfff`，頂點數、索引數、前軸、後軸、半徑）＋每頂點 12 bytes＋索引，位置單位 0.0001 m。

## 1. 交付檔案清單

| 檔案 | Bytes | SHA256 |
| --- | ---: | --- |
| `/workspace/tianshi/private-handoff/bmw-i8-coupe/v2/BMW-i8-v2-near.glb` | 2245500 | `ca22fc1c3c2e69fdf97a9a7d77e4e6914e5ef880ab7e5064d97d158919c07da7` |
| `candidates/bmw-i8-coupe/v2/out/BMW-i8-v2-near.bin` | 1290344 | `49f8b7dfe0fd826695cc506450ae42a9ad115fc47815374a3957d17dbc9a9cfc` |
| `/workspace/tianshi/private-handoff/bmw-i8-coupe/v2/BMW-i8-v2-mid.glb` | 1403100 | `3b0cca26d0b5bb28859831fd64092f3b4bba7afc9d9d224652303708dfdf42d3` |
| `candidates/bmw-i8-coupe/v2/out/BMW-i8-v2-mid.bin` | 791828 | `a182caf46d03e3cb27b9a580878fc8c8e9cda176b763ddbc12298241a3db7c09` |
| `/workspace/tianshi/private-handoff/bmw-i8-coupe/v2/BMW-i8-v2-far.glb` | 848208 | `5092f4e602eba570a5babb51f6a211a082aeb6d8f4ad6535eec1280769757e27` |
| `candidates/bmw-i8-coupe/v2/out/BMW-i8-v2-far.bin` | 513824 | `5af33d15a80a27254767d72ca2adb259035873694f5f8ff1a278364189629f90` |
| `/workspace/tianshi/private-handoff/bmw-i8-coupe/v2/BMW-i8-v2.blend` | 2054552 | `9386d8e3dc83baa41e6a30e6798baad36d3210a8822f2e5ce208064c587d723d` |

`BMW-i8-v2.blend` 低於 100 MB，由 v2 near GLB 匯入 Blender 5.3.1 後直接壓縮存檔，未渲染。它保留 near GLB 的 28 個合併網格物件；分件前的個別板件名稱保留在 `v2/out/<lod>/parts.json`，原始可編輯分件在原始 `.blend`。車牌 role 28 只加入遊戲 `.bin`，GLB 與由此產生的 `.blend` 沒有這兩片車牌。

### 原始來源檔

| 原始檔案 | 說明 | SHA256 |
| --- | --- | --- |
| `/workspace/tianshi/private-handoff/bmw-i8-coupe/v1-source/BMW-i8-original-v1.blend` | 原始可編輯 Blender 檔 | `b93788e8a7f58c78677809a9cf910d144603e5f7c88d9e54887042bb583eab86` |
| `/workspace/tianshi/private-handoff/bmw-i8-coupe/v1-source/BMW-i8-original-v1-editable.glb` | 原始可編輯 GLB；v2 三個 LOD 均由此建立 | `827a4199e729a4e76617267669323adb3e8ba6d86105013fd63b1167f4540898` |
| `/workspace/tianshi/private-handoff/bmw-i8-coupe/v1-source/BMW-i8-original-v1.glb` | 原始 near GLB | `c9ed4b47a752472227bae7e7b6c40c97e73030df2ad830343f3563d3a9d9a23b` |
| `/workspace/tianshi/private-handoff/bmw-i8-coupe/v1-source/BMW-i8-original-v1-LOD.glb` | 原始 mid GLB | `d9c16cd0e55a235636c915c49d617b83db433c8d57f7daf9493cfc3ecd96c172` |
| `/workspace/tianshi/private-handoff/bmw-i8-coupe/v1-source/BMW-i8-original-v1-LOD2.glb` | 原始 far GLB | `0d617cf79e304943f25af06bb533db408b86d0b6821ce175675aca82b07fa25b` |

原始檔的建模座標依交接 README：X 為縱向（車頭 `−X`），Y 為橫向，Z 朝上，單位公尺；v2 已繞 Z 軸轉 +90°。原始建置腳本為 `/workspace/tianshi/private-handoff/bmw-i8-coupe/v1-source/build_i8.py`；v2 建置與 `.bin` 匯出分別為 `candidates/bmw-i8-coupe/v2/tools/build_v2.py`、`export_bin.py`（同目錄）。

## 2. 原始來源與授權

- 來源：GPT 在 Slack #ai 提供的 `i8-Coupe-original-Grok-handoff.zip`，SHA256 `c87acef857c33eb39e2a218b2338e822fb09c8a2bfc4a41338d14be3f657b60a`。Google Drive 的 `04_Original-BMW-classic-and-i8_5-models.zip`（SHA256 `5830c62e550f73b2b1bbef61697427ee9e1d94e7161e10dadcdbc19bbc553d0d`）用作對照；兩邊上列原始模型檔 SHA256 相同。
- 說明文件：`/workspace/tianshi/private-handoff/bmw-i8-coupe/v1-source/README-source.md`，與交接包內 README.md 內容相同。
- 交接檔標示為 **私人原型（Private prototype only）**，標題為 “BMW i8 2014 — original private mesh candidate (revision 2)”。README 稱其為在 Blender 以手工數學方式建立的原創幾何，沒有第三方素材、貼圖或標誌。
- README 寫明：這是受量產車啟發的近似模型，**不是原廠 CAD，也不是取得授權的製造商資產**；尚未整合進遊戲、未發布，且不主張對 BMW 車輛外觀擁有商業使用權（“No game integration, no publication, no claim of commercial-use rights to BMW vehicle appearance.”）。
- 同一份 README 稱其為 “a private original geometry base, NOT a finished or deployable vehicle”，並要求 “Do not publish without separate review.”。Drive 04 的 `MANIFEST.json` 標示 “Private backup only; original authored candidate model bases, not published or OEM licensed replicas.”。
- **授權：未知，需 Dot/E5 確認。** 查閱的交接包與說明文件未附授權條款或授權檔，具體作者／權利人也未具名。
- 未使用 `09_Licensed-Artec-BMW-i8-Roadster-rigged.zip`（車型為 Roadster）。
- 上列壓縮包的本機副本位於工作目錄的 `handoff/`，未納入 Git；所需原始模型已保存在 `/workspace/tianshi/private-handoff/bmw-i8-coupe/v1-source/`。

## 3. 零件名稱表

分組：`0` 車身與固定件；`1` FR 右前輪、`2` FL 左前輪、`3` RR 右後輪、`4` RL 左後輪（旋轉）；`5` FR、`6` FL、`7` RR、`8` RL 卡鉗（不隨車輪滾動）。

零件數（依材質拆分後，含車牌）：near 151、mid 151、far 109。三個 LOD 共有的零件合為一列；「—」表示該 LOD 沒有此件。

| 零件／板件名稱（`parts.json`） | Group | Role | 材質 | Near | Mid | Far |
| --- | ---: | ---: | --- | :---: | :---: | :---: |
| `A_BODY sculpted connected upper shell` | 0 | 1 | Ionic silver white | ✓ | ✓ | ✓ |
| `A_SIDE shoulder and fixed rocker -1` | 0 | 1 | Ionic silver white | ✓ | ✓ | ✓ |
| `A_SIDE shoulder and fixed rocker 1` | 0 | 1 | Ionic silver white | ✓ | ✓ | ✓ |
| `Air curtain blue lower lip -1` | 0 | 15 | Electric blue accent | ✓ | ✓ | ✓ |
| `Air curtain blue lower lip 1` | 0 | 15 | Electric blue accent | ✓ | ✓ | ✓ |
| `B_ARCH inner return -1` | 0 | 3 | Satin exposed carbon | ✓ | ✓ | ✓ |
| `B_ARCH inner return 1` | 0 | 3 | Satin exposed carbon | ✓ | ✓ | ✓ |
| `blue lower sill accent -1` | 0 | 15 | Electric blue accent | ✓ | ✓ | ✓ |
| `blue lower sill accent 1` | 0 | 15 | Electric blue accent | ✓ | ✓ | ✓ |
| `BONNET black central contrast panel` | 0 | 3 | Satin exposed carbon | ✓ | ✓ | ✓ |
| `BUTTERFLY DOOR independent closed outer surface -1` | 0 | 1 | Ionic silver white | ✓ | ✓ | ✓ |
| `BUTTERFLY DOOR independent closed outer surface 1` | 0 | 1 | Ionic silver white | ✓ | ✓ | ✓ |
| `Butterfly door shutline -1` | 0 | 3 | Painted panel gap | ✓ | ✓ | ✓ |
| `Butterfly door shutline 1` | 0 | 3 | Painted panel gap | ✓ | ✓ | ✓ |
| `C_Undertray swept-wheel-clearance shaped floor` | 0 | 3 | Satin exposed carbon | ✓ | ✓ | ✓ |
| `Door flush handle -1` | 0 | 3 | Satin exposed carbon | ✓ | ✓ | — |
| `Door flush handle 1` | 0 | 3 | Satin exposed carbon | ✓ | ✓ | — |
| `Flying buttress inner -1` | 0 | 3 | Satin exposed carbon | ✓ | ✓ | ✓ |
| `Flying buttress inner 1` | 0 | 3 | Satin exposed carbon | ✓ | ✓ | ✓ |
| `Flying buttress outer -1` | 0 | 1 | Ionic silver white | ✓ | ✓ | ✓ |
| `Flying buttress outer 1` | 0 | 1 | Ionic silver white | ✓ | ✓ | ✓ |
| `Flying buttress top -1` | 0 | 1 | Ionic silver white | ✓ | ✓ | ✓ |
| `Flying buttress top 1` | 0 | 1 | Ionic silver white | ✓ | ✓ | ✓ |
| `Flying buttress underside -1` | 0 | 3 | Satin exposed carbon | ✓ | ✓ | ✓ |
| `Flying buttress underside 1` | 0 | 3 | Satin exposed carbon | ✓ | ✓ | ✓ |
| `FRONT bonnet-to-fascia lip` | 0 | 1 | Ionic silver white | ✓ | ✓ | ✓ |
| `Front bumper air curtain -1` | 0 | 16 | Recessed intake | ✓ | ✓ | ✓ |
| `Front bumper air curtain 1` | 0 | 16 | Recessed intake | ✓ | ✓ | ✓ |
| `FRONT fascia continuous` | 0 | 1 | Ionic silver white | ✓ | ✓ | ✓ |
| `Front lower central cooling section` | 0 | 16 | Recessed intake | ✓ | ✓ | ✓ |
| `Front registration UV` | 0 | 28 | Registration plate | ✓ | ✓ | ✓ |
| `H_Cabin body shell seal -1` | 0 | 3 | Satin exposed carbon | ✓ | ✓ | ✓ |
| `H_Cabin body shell seal 1` | 0 | 3 | Satin exposed carbon | ✓ | ✓ | ✓ |
| `H_CABIN lofted windscreen roof and side glass__Dark laminated glass` | 0 | 2 | Dark laminated glass | ✓ | ✓ | ✓ |
| `H_CABIN lofted windscreen roof and side glass__Satin exposed carbon` | 0 | 3 | Satin exposed carbon | ✓ | ✓ | ✓ |
| `H_Window structural side pillar -1` | 0 | 3 | Satin exposed carbon | ✓ | ✓ | ✓ |
| `H_Window structural side pillar -1.001` | 0 | 3 | Satin exposed carbon | ✓ | ✓ | ✓ |
| `H_Window structural side pillar -1.002` | 0 | 3 | Satin exposed carbon | ✓ | ✓ | ✓ |
| `H_Window structural side pillar 1` | 0 | 3 | Satin exposed carbon | ✓ | ✓ | ✓ |
| `H_Window structural side pillar 1.001` | 0 | 3 | Satin exposed carbon | ✓ | ✓ | ✓ |
| `H_Window structural side pillar 1.002` | 0 | 3 | Satin exposed carbon | ✓ | ✓ | ✓ |
| `Headlamp dark housing -1` | 0 | 16 | Recessed intake | ✓ | ✓ | ✓ |
| `Headlamp dark housing 1` | 0 | 16 | Recessed intake | ✓ | ✓ | ✓ |
| `Headlamp U LED -1` | 0 | 8 | Cool white LED | ✓ | ✓ | ✓ |
| `Headlamp U LED -1.001` | 0 | 8 | Cool white LED | ✓ | ✓ | ✓ |
| `Headlamp U LED 1` | 0 | 8 | Cool white LED | ✓ | ✓ | ✓ |
| `Headlamp U LED 1.001` | 0 | 8 | Cool white LED | ✓ | ✓ | ✓ |
| `i8 black side air curtain -1` | 0 | 3 | Satin exposed carbon | ✓ | ✓ | ✓ |
| `i8 black side air curtain 1` | 0 | 3 | Satin exposed carbon | ✓ | ✓ | ✓ |
| `INTERIOR centre tunnel` | 0 | 3 | Satin exposed carbon | ✓ | ✓ | — |
| `INTERIOR CFRP sill` | 0 | 3 | Satin exposed carbon | ✓ | ✓ | — |
| `INTERIOR CFRP sill.001` | 0 | 3 | Satin exposed carbon | ✓ | ✓ | — |
| `INTERIOR cockpit floor` | 0 | 3 | Cockpit charcoal upholstery | ✓ | ✓ | — |
| `INTERIOR console panel` | 0 | 15 | Electric blue accent | ✓ | ✓ | — |
| `INTERIOR dashboard` | 0 | 3 | Cockpit charcoal upholstery | ✓ | ✓ | — |
| `INTERIOR front firewall` | 0 | 3 | Cockpit charcoal upholstery | ✓ | ✓ | — |
| `INTERIOR headrest` | 0 | 3 | Cockpit charcoal upholstery | ✓ | ✓ | — |
| `INTERIOR headrest.001` | 0 | 3 | Cockpit charcoal upholstery | ✓ | ✓ | — |
| `INTERIOR headrest.002` | 0 | 3 | Cockpit charcoal upholstery | ✓ | ✓ | — |
| `INTERIOR headrest.003` | 0 | 3 | Cockpit charcoal upholstery | ✓ | ✓ | — |
| `INTERIOR inclined back` | 0 | 3 | Cockpit seat inserts | ✓ | ✓ | — |
| `INTERIOR inclined back.001` | 0 | 3 | Cockpit seat inserts | ✓ | ✓ | — |
| `INTERIOR inclined back.002` | 0 | 3 | Cockpit seat inserts | ✓ | ✓ | — |
| `INTERIOR inclined back.003` | 0 | 3 | Cockpit seat inserts | ✓ | ✓ | — |
| `INTERIOR infotainment display` | 0 | 2 | Dark laminated glass | ✓ | ✓ | — |
| `INTERIOR rear passenger bulkhead` | 0 | 3 | Cockpit charcoal upholstery | ✓ | ✓ | — |
| `INTERIOR seat base` | 0 | 3 | Cockpit seat inserts | ✓ | ✓ | — |
| `INTERIOR seat base.001` | 0 | 3 | Cockpit seat inserts | ✓ | ✓ | — |
| `INTERIOR seat base.002` | 0 | 3 | Cockpit seat inserts | ✓ | ✓ | — |
| `INTERIOR seat base.003` | 0 | 3 | Cockpit seat inserts | ✓ | ✓ | — |
| `INTERIOR seat bolster` | 0 | 3 | Cockpit charcoal upholstery | ✓ | ✓ | — |
| `INTERIOR seat bolster.001` | 0 | 3 | Cockpit charcoal upholstery | ✓ | ✓ | — |
| `INTERIOR seat bolster.002` | 0 | 3 | Cockpit charcoal upholstery | ✓ | ✓ | — |
| `INTERIOR seat bolster.003` | 0 | 3 | Cockpit charcoal upholstery | ✓ | ✓ | — |
| `INTERIOR seat bolster.004` | 0 | 3 | Cockpit charcoal upholstery | ✓ | ✓ | — |
| `INTERIOR seat bolster.005` | 0 | 3 | Cockpit charcoal upholstery | ✓ | ✓ | — |
| `INTERIOR seat bolster.006` | 0 | 3 | Cockpit charcoal upholstery | ✓ | ✓ | — |
| `INTERIOR seat bolster.007` | 0 | 3 | Cockpit charcoal upholstery | ✓ | ✓ | — |
| `INTERIOR steering hub` | 0 | 3 | Cockpit charcoal upholstery | ✓ | ✓ | — |
| `INTERIOR steering ring` | 0 | 3 | Cockpit charcoal upholstery | ✓ | ✓ | — |
| `INTERIOR steering spokes` | 0 | 7 | Machined metal | ✓ | ✓ | — |
| `INTERIOR steering spokes.001` | 0 | 7 | Machined metal | ✓ | ✓ | — |
| `INTERIOR steering spokes.002` | 0 | 7 | Machined metal | ✓ | ✓ | — |
| `Kidney closed grille -1` | 0 | 16 | Recessed intake | ✓ | ✓ | ✓ |
| `Kidney closed grille 1` | 0 | 16 | Recessed intake | ✓ | ✓ | ✓ |
| `Kidney electric trim -1` | 0 | 15 | Electric blue accent | ✓ | ✓ | ✓ |
| `Kidney electric trim 1` | 0 | 15 | Electric blue accent | ✓ | ✓ | ✓ |
| `Mirror glass -1` | 0 | 7 | Machined metal | ✓ | ✓ | — |
| `Mirror glass 1` | 0 | 7 | Machined metal | ✓ | ✓ | — |
| `Mirror housing -1` | 0 | 1 | Ionic silver white | ✓ | ✓ | — |
| `Mirror housing 1` | 0 | 1 | Ionic silver white | ✓ | ✓ | — |
| `Mirror support -1` | 0 | 3 | Satin exposed carbon | ✓ | ✓ | — |
| `Mirror support 1` | 0 | 3 | Satin exposed carbon | ✓ | ✓ | — |
| `REAR bonnet-to-fascia lip` | 0 | 1 | Ionic silver white | ✓ | ✓ | ✓ |
| `Rear bumper lower dark insert -1` | 0 | 16 | Recessed intake | ✓ | ✓ | ✓ |
| `Rear bumper lower dark insert 1` | 0 | 16 | Recessed intake | ✓ | ✓ | ✓ |
| `Rear dark license plate recess` | 0 | 16 | Recessed intake | ✓ | ✓ | ✓ |
| `REAR fascia continuous` | 0 | 1 | Ionic silver white | ✓ | ✓ | ✓ |
| `Rear lower blue accent -1` | 0 | 15 | Electric blue accent | ✓ | ✓ | ✓ |
| `Rear lower blue accent 1` | 0 | 15 | Electric blue accent | ✓ | ✓ | ✓ |
| `Rear registration UV` | 0 | 28 | Registration plate | ✓ | ✓ | ✓ |
| `Shoulder fine body line -1` | 0 | 3 | Painted panel gap | ✓ | ✓ | ✓ |
| `Shoulder fine body line 1` | 0 | 3 | Painted panel gap | ✓ | ✓ | ✓ |
| `Tail black glass housing -1` | 0 | 3 | Satin exposed carbon | ✓ | ✓ | ✓ |
| `Tail black glass housing 1` | 0 | 3 | Satin exposed carbon | ✓ | ✓ | ✓ |
| `Tail signature red blade -1` | 0 | 9 | Brake & rear light | ✓ | ✓ | ✓ |
| `Tail signature red blade 1` | 0 | 9 | Brake & rear light | ✓ | ✓ | ✓ |
| `K_Tire_FR` | 1 | 10 | Tyre rubber | ✓ | ✓ | ✓ |
| `L_Lug_FR_0` | 1 | 7 | Machined metal | ✓ | ✓ | ✓ |
| `L_Lug_FR_1` | 1 | 7 | Machined metal | ✓ | ✓ | ✓ |
| `L_Lug_FR_2` | 1 | 7 | Machined metal | ✓ | ✓ | ✓ |
| `L_Lug_FR_3` | 1 | 7 | Machined metal | ✓ | ✓ | ✓ |
| `L_Lug_FR_4` | 1 | 7 | Machined metal | ✓ | ✓ | ✓ |
| `L_Rim_FR` | 1 | 7 | Machined metal | ✓ | ✓ | ✓ |
| `L_Spoke_FR` | 1 | 7 | Machined metal | ✓ | ✓ | ✓ |
| `M_Disc_FR` | 1 | 11 | Ceramic brake | ✓ | ✓ | ✓ |
| `M_Hub_FR` | 1 | 7 | Machined metal | ✓ | ✓ | ✓ |
| `K_Tire_FL` | 2 | 10 | Tyre rubber | ✓ | ✓ | ✓ |
| `L_Lug_FL_0` | 2 | 7 | Machined metal | ✓ | ✓ | ✓ |
| `L_Lug_FL_1` | 2 | 7 | Machined metal | ✓ | ✓ | ✓ |
| `L_Lug_FL_2` | 2 | 7 | Machined metal | ✓ | ✓ | ✓ |
| `L_Lug_FL_3` | 2 | 7 | Machined metal | ✓ | ✓ | ✓ |
| `L_Lug_FL_4` | 2 | 7 | Machined metal | ✓ | ✓ | ✓ |
| `L_Rim_FL` | 2 | 7 | Machined metal | ✓ | ✓ | ✓ |
| `L_Spoke_FL` | 2 | 7 | Machined metal | ✓ | ✓ | ✓ |
| `M_Disc_FL` | 2 | 11 | Ceramic brake | ✓ | ✓ | ✓ |
| `M_Hub_FL` | 2 | 7 | Machined metal | ✓ | ✓ | ✓ |
| `K_Tire_RR` | 3 | 10 | Tyre rubber | ✓ | ✓ | ✓ |
| `L_Lug_RR_0` | 3 | 7 | Machined metal | ✓ | ✓ | ✓ |
| `L_Lug_RR_1` | 3 | 7 | Machined metal | ✓ | ✓ | ✓ |
| `L_Lug_RR_2` | 3 | 7 | Machined metal | ✓ | ✓ | ✓ |
| `L_Lug_RR_3` | 3 | 7 | Machined metal | ✓ | ✓ | ✓ |
| `L_Lug_RR_4` | 3 | 7 | Machined metal | ✓ | ✓ | ✓ |
| `L_Rim_RR` | 3 | 7 | Machined metal | ✓ | ✓ | ✓ |
| `L_Spoke_RR` | 3 | 7 | Machined metal | ✓ | ✓ | ✓ |
| `M_Disc_RR` | 3 | 11 | Ceramic brake | ✓ | ✓ | ✓ |
| `M_Hub_RR` | 3 | 7 | Machined metal | ✓ | ✓ | ✓ |
| `K_Tire_RL` | 4 | 10 | Tyre rubber | ✓ | ✓ | ✓ |
| `L_Lug_RL_0` | 4 | 7 | Machined metal | ✓ | ✓ | ✓ |
| `L_Lug_RL_1` | 4 | 7 | Machined metal | ✓ | ✓ | ✓ |
| `L_Lug_RL_2` | 4 | 7 | Machined metal | ✓ | ✓ | ✓ |
| `L_Lug_RL_3` | 4 | 7 | Machined metal | ✓ | ✓ | ✓ |
| `L_Lug_RL_4` | 4 | 7 | Machined metal | ✓ | ✓ | ✓ |
| `L_Rim_RL` | 4 | 7 | Machined metal | ✓ | ✓ | ✓ |
| `L_Spoke_RL` | 4 | 7 | Machined metal | ✓ | ✓ | ✓ |
| `M_Disc_RL` | 4 | 11 | Ceramic brake | ✓ | ✓ | ✓ |
| `M_Hub_RL` | 4 | 7 | Machined metal | ✓ | ✓ | ✓ |
| `M_Caliper_FR` | 5 | 12 | Caliper orange | ✓ | ✓ | ✓ |
| `M_Caliper_FL` | 6 | 12 | Caliper orange | ✓ | ✓ | ✓ |
| `M_Caliper_RR` | 7 | 12 | Caliper orange | ✓ | ✓ | ✓ |
| `M_Caliper_RL` | 8 | 12 | Caliper orange | ✓ | ✓ | ✓ |

### GLB 實際物件名稱

GLB 匯出時依父節點與材質合併網格，因此物件名稱與上表的個別板件不同。`BMW-i8-v2.blend` 使用 near 的物件。

| GLB 物件 | Group | Role | PBR 材質 | 所在 LOD |
| --- | ---: | ---: | --- | --- |
| `BATCH_BODY_Brake & rear light` | 0 | 9 | Brake & rear light | near, mid |
| `BATCH_BODY_Cockpit charcoal upholstery` | 0 | 3 | Cockpit charcoal upholstery | near, mid |
| `BATCH_BODY_Cockpit seat inserts` | 0 | 3 | Cockpit seat inserts | near, mid |
| `BATCH_BODY_Cool white LED` | 0 | 8 | Cool white LED | near, mid |
| `BATCH_BODY_Electric blue accent` | 0 | 15 | Electric blue accent | near, mid |
| `BATCH_BODY_Ionic silver white` | 0 | 1 | Ionic silver white | near, mid |
| `BATCH_BODY_Machined metal` | 0 | 7 | Machined metal | near, mid |
| `BATCH_BODY_Painted panel gap` | 0 | 3 | Painted panel gap | near, mid |
| `BATCH_BODY_Recessed intake` | 0 | 16 | Recessed intake | near, mid |
| `BATCH_BODY_Satin exposed carbon` | 0 | 3 | Satin exposed carbon | near, mid |
| `H_CABIN lofted windscreen roof and side glass` | 0 | 2 | Dark laminated glass | near, mid, far |
| `H_CABIN lofted windscreen roof and side glass` | 0 | 3 | Satin exposed carbon | near, mid, far |
| `INTERIOR infotainment display` | 0 | 2 | Dark laminated glass | near, mid |
| `LOD2_BODY_Brake & rear light` | 0 | 9 | Brake & rear light | far |
| `LOD2_BODY_Cool white LED` | 0 | 8 | Cool white LED | far |
| `LOD2_BODY_Electric blue accent` | 0 | 15 | Electric blue accent | far |
| `LOD2_BODY_Ionic silver white` | 0 | 1 | Ionic silver white | far |
| `LOD2_BODY_Painted panel gap` | 0 | 3 | Painted panel gap | far |
| `LOD2_BODY_Recessed intake` | 0 | 16 | Recessed intake | far |
| `LOD2_BODY_Satin exposed carbon` | 0 | 3 | Satin exposed carbon | far |
| `BATCH_WHEEL_FR_Machined metal` | 1 | 7 | Machined metal | near, mid |
| `K_Tire_FR` | 1 | 10 | Tyre rubber | near, mid, far |
| `LOD2_WHEEL_FR_Machined metal` | 1 | 7 | Machined metal | far |
| `M_Disc_FR` | 1 | 11 | Ceramic brake | near, mid, far |
| `BATCH_WHEEL_FL_Machined metal` | 2 | 7 | Machined metal | near, mid |
| `K_Tire_FL` | 2 | 10 | Tyre rubber | near, mid, far |
| `LOD2_WHEEL_FL_Machined metal` | 2 | 7 | Machined metal | far |
| `M_Disc_FL` | 2 | 11 | Ceramic brake | near, mid, far |
| `BATCH_WHEEL_RR_Machined metal` | 3 | 7 | Machined metal | near, mid |
| `K_Tire_RR` | 3 | 10 | Tyre rubber | near, mid, far |
| `LOD2_WHEEL_RR_Machined metal` | 3 | 7 | Machined metal | far |
| `M_Disc_RR` | 3 | 11 | Ceramic brake | near, mid, far |
| `BATCH_WHEEL_RL_Machined metal` | 4 | 7 | Machined metal | near, mid |
| `K_Tire_RL` | 4 | 10 | Tyre rubber | near, mid, far |
| `LOD2_WHEEL_RL_Machined metal` | 4 | 7 | Machined metal | far |
| `M_Disc_RL` | 4 | 11 | Ceramic brake | near, mid, far |
| `M_Caliper_FR` | 5 | 12 | Caliper orange | near, mid, far |
| `M_Caliper_FL` | 6 | 12 | Caliper orange | near, mid, far |
| `M_Caliper_RR` | 7 | 12 | Caliper orange | near, mid, far |
| `M_Caliper_RL` | 8 | 12 | Caliper orange | near, mid, far |

## 4. Role 12 使用位置

Role 12（固定橘紅金屬漆）**只在 g5–g8 的卡鉗**，材質為 `Caliper orange`。g0 車身及 g1–g4 旋轉件均為 0 面；深色材質使用 role 3。

| LOD | g0 | g1–g4 | g5 M_Caliper_FR | g6 M_Caliper_FL | g7 M_Caliper_RR | g8 M_Caliper_RL | 合計（三角形） |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| near | 0 | 0 | 140 | 140 | 140 | 140 | 560 |
| mid | 0 | 0 | 108 | 108 | 108 | 108 | 432 |
| far | 0 | 0 | 76 | 76 | 76 | 76 | 304 |

## 5. 已知未驗收或交由 Dot 負責的項目

- **碰撞外殼**：`candidates/bmw-i8-coupe/v2/out/BMW-i8-v2-collision.bin`（47 件，自訂 `I8CH` v2 格式；說明檔為同目錄的 `BMW-i8-v2-collision.json`），**僅供參考**，未整合進共用物理，也未經 Dot 獨立驗收。
- **行程掃掠數據**：先前數據保留於 `candidates/bmw-i8-coupe/v2/data/v2_envelope_comparison.csv`。三個 LOD 前軸首次接觸為 64.30 mm、後軸為 44.94 mm；這些是首次幾何接觸位置，不是實際懸吊行程。後軸 44.94 mm 受限於模型後葉子板外唇比真車窄 26–30 mm（外唇約 `|x|=0.938 m`，後輪胎外側約 `0.964–0.968 m`）。穿模與完整輪組掃掠交由 Dot，本次未重跑。
- **共用打包整合**：未改 `packages.js`、`index.html`、`Start-*.bin`、`Mesh-*.bin` 或共用物理。尚無正式車隊編號；由 Dot 整合網格並處理封裝及快取版本。先前本機車庫測試只是暫時把模型放入既有車位，介面仍顯示該車位原本的車名與資料。
- **Far 寬度與後照鏡**：是，v2 far **沒有後照鏡**。far 零件清單中沒有 `Mirror glass`、`Mirror housing`、`Mirror support`；near、mid 各保留左右共 6 件後照鏡零件。這沿用原始 far 的取捨，`build_v2.py` 也會移除這些物件；far 另外移除內裝零件及隱藏式門把。因此 near／mid 寬 2.080 m（含後照鏡），far 寬 1.942 m（不含後照鏡）。far 是否要保留後照鏡，交由 Dot 決定。
- **其他**：LOD 效能、正式遊戲內的動態行為與正式發布，均未由本次交接驗收。原始 README 另註明只有關閉的蝶翼門外板可單獨編輯，沒有開門骨架。

## 6. v3 外觀待修

1. **後葉子板寬度**：後葉子板外唇比真車窄，應依原廠比例修整，同時保留外觀輪拱線，不把拱口開高。
2. **前保桿外角**：兩側過於方正垂直，需調整為真車的流線收束造型。
3. **C 柱翼片**：懸浮翼片與相接的後車頂線條過於簡化，需精修。
4. **Far 側裙交界鋸齒**：深色側裙與車漆交界在減面後有鋸齒，需修整。

## 7. 本次最低限度檢查

本次只做以下檢查，未重跑穿模、輪組掃掠、碰撞或效能測試。

- **檔案開啟與匯出：通過。** 三個交付 GLB 均能解析並展開網格，材質含 `pbrMetallicRoughness` 的數量：near 14/14、mid 14/14、far 12/12。三個 `.bin` 均能依 header 完整解析。v2 `.blend` 重新開啟成功（28 個網格），並從 Blender 另行匯出 GLB 到暫存目錄成功；交付檔未被覆蓋。
- **Role 12：通過。** 從三個 `.bin` 實際讀取，role 12 只在 g5–g8；對應零件名稱皆為卡鉗。
- **範圍（第 8 項）：通過。** 本次變更只涉及 `candidates/bmw-i8-coupe/v2/`，只推送到 `candidate/bmw-i8-grok`；未改 main、gh-pages、共用打包檔與共用物理。

**格式（第 2 項）：通過。**

| LOD | Header 前軸／後軸／半徑 (m) | Groups | 車牌 role 28 頂點／面 | 唯一頂點（索引） | 零法線／退化面／壞索引 | 長×寬×高 (m) |
| --- | --- | --- | --- | --- | --- | --- |
| near | 1.4 / 1.4 / 0.351125 | 0–8 | 8 / 4 | 62,123（uint16） | 0 / 0 / 0 | 4.689 × 2.080 × 1.293 |
| mid | 1.4 / 1.4 / 0.351125 | 0–8 | 8 / 4 | 40,070（uint16） | 0 / 0 / 0 | 4.689 × 2.080 × 1.293 |
| far | 1.4 / 1.4 / 0.351125 | 0–8 | 8 / 4 | 25,924（uint16） | 0 / 0 / 0 | 4.689 × 1.942 × 1.293 |

包圍盒與交接 README 記錄的原始外廓一致（4.689 × 含後照鏡 2.080／不含後照鏡 1.942 × 1.293 m）。三個 LOD 都不超過 uint16 上限，near 不需要其他索引格式。
