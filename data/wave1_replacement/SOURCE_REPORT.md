# 第一波替代批次報告（2026-11-01）

固定批次`wave1-replacement-20261101-r1`已完成兩個正式程序，共512筆trial。監控、CUDA、控制、結構與audit均無工程錯誤。A/C控制在兩程序皆64/64回傳N；B/D的non-N比例在兩程序差異很大，因此未達預先規定的雙程序候選門檻。這是協定路徑的描述性結果，不證明L2淘汰、同set、特定fence因果或可靠detector。

## 監控修改與理由

舊批次程序1在任何trial前，因一次`nvidia-smi`超過200ms而於0.422秒停止。舊ledger、header-only CSV、journal與兩筆45°C資料保持不變。替代批次沒有重試舊launch，而是使用新batch ID與ledger。

新監控以250ms為目標間隔、500ms query timeout、1秒freshness與75°C停止門檻。freshness從成功query開始計算，timeout不刷新；單次timeout在最後有效值仍fresh時可繼續。啟動前須在5秒內取得連續5筆成功值。sampling worker與20ms supervisor分離；supervisor獨立檢查stale、worker、child與90秒watchdog。query timeout會kill/reap查詢程序；所有停止訊號保留。詳細協定見`docs/WAVE1_MONITORING_REVISION.md`。

## 離線驗證

最終25項`unittest`全部通過，另通過`py_compile`與`git diff --check`。測試涵蓋：300ms成功query不誤停；單次timeout且舊值fresh時繼續；timeout不刷新freshness；sampling卡住時stale supervisor仍停止child；thermal、非數值、driver error、worker退出；watchdog不受sampling阻塞；child error停止整批；全N仍執行程序2；固定ledger拒絕重跑；正常／故障cleanup均回收worker與query。所有mock資料標示synthetic，未混入硬體CSV。

## 唯一一次純監控診斷

診斷使用正式`TelemetryMonitor`，沒有啟動CUDA binary或其他GPU workload。GPU為RTX 5070 Ti，UUID `GPU-c4445698-8ce8-1e2c-fe9a-b535b560e649`，driver `595.99.02`；開始42°C、free VRAM 15,042 MiB、power limit/default皆300 W。

- 5筆連續readiness約1.02秒取得。
- readiness後監控30.0046秒。
- 125次query全部成功，0 timeout、0 error、0 stale、0 thermal stop。
- query耗時最小19.10ms、平均21.65ms、中位21.62ms、p95 23.27ms、最大26.21ms。
- 最大有效資料年齡0.2716秒；worker正常退出，無殘留query process。

這只證明空閒主機上該次30秒診斷通過；不能保證CUDA啟動期間一定不會timeout。正式程序仍完整套用相同監控。

## 凍結與正式執行

replacement freeze SHA256為`51c66e17f45fcd660f2eecd40aa9c3b34bf163745302da66c777790b1d30c820`。它凍結新runner、telemetry、測試、設定與文件，引用原已審查v2 binary而未重建：

|項目|SHA256|
|---|---|
|v2 binary|`45726c40c8337d6e930ea477a171c4eca31e19ad2d56ada5a6eb79fdf13916da`|
|CUDA source|`6de9d03e628c42fee80392a9b2c86abd101a4843d5bda06f8c1d05a30147e703`|
|SASS|`391e848a6f06714508b4e8faec079ad3760ac4558f0f8774e01d84bf8856c1c3`|
|seed 4201 schedule|`f9da5704a43e702f06fad222cb0d0477a0640e7ab1c1eb9508ec3bc625e0ff58`|
|seed 4202 schedule|`30db8e932c7912af5e24d29b9aea8c976a02796ef27aadf01a51adcd505c23f5`|
|舊ledger|`79d5081b43e5631a88c7a59fdfe6b43c429a3a5b617b32b8ba5dd345052a4ff0`|

正式前置查詢再次確認同一UUID、driver、42°C、15,040 MiB free VRAM及300 W default power。兩程序各配置776 bytes，遠低於256 MiB及free VRAM四分之一。程序1於01:55:47 EDT launch、13.338秒完成；程序2於01:56:01 EDT launch、13.119秒完成。兩者皆含256筆與最後50ms pause，遠低於90秒。

程序1監控58次成功、0 timeout/error，42–44°C，最大有效年齡0.2922秒。程序2為57次成功、0 timeout/error，全為44°C，最大有效年齡0.2671秒。兩個worker與query皆正常清理。

## 硬體結果與獨立audit

每程序每條件分母64；O為寬度相符的舊值，N為`deadbeef`，其餘完整bit pattern保留為other。

|程序|條件|O|N|other|non-N|raw-bit histogram|
|---|---|---:|---:|---:|---:|---|
|1|A|0|64|0|0/64|`deadbeef`:64|
|1|B|0|62|2|2/64|`deadbeef`:62；`00000000`:2|
|1|C|0|64|0|0/64|`00000000deadbeef`:64|
|1|D|0|42|22|22/64|`00000000deadbeef`:42；`13579bdfdeadbeef`:19；`0000000000000000`:3|
|2|A|0|64|0|0/64|`deadbeef`:64|
|2|B|0|0|64|64/64|`00000000`:64|
|2|C|0|64|0|0/64|`00000000deadbeef`:64|
|2|D|0|0|64|64/64|`0000000000000000`:64|

程序1：B−A non-N差為0.03125，D−C為0.34375，兩路徑差中差為0.3125。程序2：B−A與D−C皆1.0，差中差為0。兩程序不合併當成獨立hardware replications。

production analyzer與獨立`scripts/audit.py`逐程序的counts、完整histogram與missing完全一致。每份CSV皆256 rows，無missing、duplicate、順序／label／width／初始化／控制錯誤；journal各有256個`row_saved`且無ERROR。A/C均64/64正確N。

預先候選規則要求兩個完整程序各自D至少60/64 non-N，且C皆64/64正確。C條件通過，但D在程序1只有22/64，因此**不構成exploratory candidate**。B同樣在程序1只有2/64、程序2為64/64，呈現明顯跨程序不一致。`13579bdfdeadbeef`不是64-bit O值`13579bdf13579bdf`，保持other而未重標。

## 能與不能支持的結論

可以確認：兩條discard路徑在這兩次完整程序中都出現過non-N，且程序2為全部non-N；相同程序的A/C控制全部正確N。也可以確認訊號跨fresh process不穩定，未達凍結候選規則。

不能據此宣稱raw N代表淘汰、non-N代表有效eviction detector、四節點同set，或差異由單一fence造成。程序1與程序2的差異來源未知；SASS只證明emitted instructions，不證明物理cache狀態或完整完成排序。程序2的穩定0值保留為other，不重新命名為O。

## 證據與實際命令

主要證據：

- diagnostic：`evidence/wave1_monitor_diagnostic_20261101_r1/`
- replacement freeze：`evidence/wave1_replacement_20261101_r1_frozen/`
- ledger：`runs/WAVE1_REPLACEMENT_20261101_R1_LEDGER.jsonl`
- raw與分析：`runs/wave1_replacement_20261101_r1/process_1/`、`process_2/`
- 衍生總結：`evidence/wave1_replacement_20261101_r1_summary.json`

本任務實際主要命令：

```text
pwd
git rev-parse --show-toplevel
git branch --show-current
git rev-parse HEAD
git status --short
sha256sum <v2 binary/source/SASS/freeze/schedules/old ledger>
python3 -m py_compile scripts/wave1.py scripts/telemetry.py scripts/audit.py tests/test_wave1.py tests/test_supervisor.py tests/test_telemetry.py
python3 -m unittest discover -s tests -v
git diff --check
python3 scripts/wave1.py diagnose-telemetry
python3 scripts/wave1.py freeze-replacement evidence/wave1_replacement_20261101_r1_frozen
env WAVE1_FACTORY_SETTINGS=confirmed python3 scripts/wave1.py replacement-run evidence/wave1_replacement_20261101_r1_frozen artifacts/wave1_20261031_v2_build
```

runner內另執行當下`nvidia-smi`環境查詢、原binary/source/SASS/schedule/freeze/diagnostic hash核對、production analyzer及凍結的獨立audit。沒有CUDA pilot、smoke、warmup、第三程序、重試、driver／firmware／clock／power／fan設定修改，也沒有直接執行binary繞過runner。

## 下一個單一研究決策

把本批次判定為「有discard相關non-N觀察，但跨程序不一致且未達候選規則」。下一步若繼續，應先提出並另行凍結確認設計，專門檢驗fresh-process／配置狀態造成的程序差異；本任務不執行任何追加量測。
